from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import checker, config, rag, tutor, understand
from .checker import MathParseError, Problem
from .llm import LLMUnavailable

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("tutor.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        rag.ensure_ready()  # index the knowledge base into Qdrant if the collection is empty
    except Exception as e:  # noqa: BLE001 - photo reading still works; log loudly
        log.error("knowledge base not ready: %s", e)
    yield


app = FastAPI(title="Galti Kahan Hui? — maths mistake tutor", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_origin_regex=r"https://.*\.vercel\.app|http://(localhost|127\.0\.0\.1)(:\d+)?",
                   allow_methods=["*"], allow_headers=["*"])

MAX_IMAGE_BYTES = 8 * 1024 * 1024


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "offline": config.OFFLINE, "model": config.GEMINI_MODEL,
            "qdrant": "cloud" if config.QDRANT_URL else "local"}


class ProblemIn(BaseModel):
    equations: list[str]
    unknowns: list[str]
    target: list[str]


class StartIn(BaseModel):
    question: str
    chapter: str = "other"
    steps: list[str]
    problem: ProblemIn
    lang: str = "auto"  # auto | en | hinglish | hi
    name: str = ""


class TextIn(BaseModel):
    question: str
    steps: list[str]


class EventIn(BaseModel):
    type: str
    text: str | None = None
    index: int | None = None
    values: dict[str, float] | None = None
    option: str | None = None
    lang: str | None = None


def _read_result(t: understand.Transcription) -> dict:
    problem = understand.problem_from(t)
    try:
        truth = checker.solve_problem(problem)
        consistent = understand.cross_check(truth, t.independent_answer)
        answer_known = bool(truth.solutions)
    except MathParseError as e:
        log.warning("formalisation unparseable: %s", e)
        consistent, answer_known = False, False
    return {
        "question": t.question_text, "chapter": t.chapter, "legibility": t.legibility,
        "steps": [s.math for s in t.student_steps], "raw_steps": [s.raw for s in t.student_steps],
        "problem": {"equations": t.problem_equations, "unknowns": t.unknowns, "target": t.target},
        # If SymPy's answer (from the LLM's formalisation) disagrees with the LLM's own
        # answer, the question was probably misread: the UI asks the student to confirm.
        "formalisation_consistent": consistent, "solvable": answer_known,
    }


@app.post("/api/read")
async def read_photo(image: UploadFile = File(...), question: str = Form("")) -> dict:
    data = await image.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Photo is too large (max 8 MB)")
    mime = image.content_type or "image/jpeg"
    if not mime.startswith("image/"):
        raise HTTPException(415, "Please upload an image")
    try:
        t = understand.transcribe_photo(data, mime, question)
    except LLMUnavailable as e:
        raise HTTPException(503, f"Photo reading needs the Gemini API ({e}). Try a sample question instead.")
    if t.legibility == "unreadable" or not t.student_steps:
        raise HTTPException(422, "Couldn't read the working in this photo. Try a clearer, well-lit photo.")
    return _read_result(t)


@app.post("/api/read_text")
def read_text(body: TextIn) -> dict:
    try:
        t = understand.formalise_text(body.question, body.steps)
    except LLMUnavailable as e:
        raise HTTPException(503, f"Needs the Gemini API ({e}). Try a sample question instead.")
    return _read_result(t)


@app.get("/api/examples")
def examples() -> list[dict]:
    import json

    return [e for e in json.loads((config.DATA_DIR / "examples.json").read_text()) if not e.get("hidden")]


@app.post("/api/session")
def start_session(body: StartIn) -> dict:
    steps = [s for s in (x.strip() for x in body.steps) if s]
    if not steps:
        raise HTTPException(400, "No steps to check")
    problem = Problem(body.problem.equations, body.problem.unknowns, body.problem.target)
    try:
        diag = understand.diagnose(body.question, body.chapter, steps, problem)
    except MathParseError as e:
        raise HTTPException(422, f"I couldn't understand some maths here: {e}. Please edit that line.")
    s = tutor.create_session(body.question, body.chapter, steps, problem, diag, body.lang, body.name)
    return tutor.start(s)


@app.post("/api/session/{sid}/event")
def session_event(sid: str, ev: EventIn) -> dict:
    s = tutor.SESSIONS.get(sid)
    if s is None:
        raise HTTPException(404, "Session expired — please start again")
    return tutor.handle(s, ev.model_dump(exclude_none=True))


@app.get("/api/session/{sid}/transcript")
def transcript(sid: str) -> dict:
    s = tutor.SESSIONS.get(sid)
    if s is None:
        raise HTTPException(404, "Session expired")
    return {"transcript": s.transcript, "state": tutor.public_state(s)}
