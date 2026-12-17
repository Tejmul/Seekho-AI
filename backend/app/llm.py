"""Thin wrapper around Gemini so the rest of the code never touches the SDK directly.

Every call has a deterministic fallback path, because a tutor that crashes mid-lesson
on a flaky network is worse than a tutor that speaks in templates for one turn.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from typing import TypeVar

from pydantic import BaseModel

from . import config

log = logging.getLogger("tutor.llm")
T = TypeVar("T", bound=BaseModel)


class LLMUnavailable(RuntimeError):
    pass


class LLM:
    def __init__(self) -> None:
        self.offline = config.OFFLINE
        self._client = None
        self._cooldown: dict[str, float] = {}
        self.last_model: str | None = None
        if not self.offline:
            from google import genai

            self._client = genai.Client(api_key=config.GEMINI_API_KEY)

    # ------------------------------------------------------------ generate
    def _generate(self, contents, *, system: str | None, schema: type[BaseModel] | None,
                  temperature: float, timeout_s: float = 25.0, tier: str = "fast", budget_s: float = 60.0):
        """Try the primary model, then fall back down the chain on overload / quota / timeout.
        A model that just failed is skipped for three minutes so later turns don't pay the timeout again."""
        if self.offline or self._client is None:
            raise LLMUnavailable("offline mode")
        from google.genai import types

        cfg = types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            response_mime_type="application/json" if schema else None,
            response_schema=schema,
            http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
        )
        last: Exception | None = None
        now = time.time()
        full = config.MODEL_CHAINS[tier]
        chain = [m for m in full if self._cooldown.get(m, 0) < now] or full[-1:]
        for model in chain:
            if time.time() - now > budget_s:
                break
            try:
                resp = self._client.models.generate_content(model=model, contents=contents, config=cfg)
                self.last_model = model
                return resp
            except Exception as e:  # noqa: BLE001 - network / quota / 5xx / timeout
                last = e
                self._cooldown[model] = time.time() + 180
                log.warning("gemini %s failed, falling back: %s", model, str(e)[:160])
        raise LLMUnavailable(str(last))

    def json(self, prompt: str, schema: type[T], *, system: str | None = None, image: bytes | None = None,
             mime_type: str = "image/jpeg", temperature: float = 0.2, tier: str = "fast") -> T:
        contents: list = [prompt]
        if image is not None:
            from google.genai import types

            contents = [types.Part.from_bytes(data=image, mime_type=mime_type), prompt]
        resp = self._generate(contents, system=system, schema=schema, temperature=temperature, tier=tier,
                              timeout_s=15.0 if image is not None else 12.0,
                              budget_s=45.0 if tier == "smart" else 25.0)
        if getattr(resp, "parsed", None) is not None:
            return resp.parsed  # type: ignore[return-value]
        text = (resp.text or "").strip()
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
        return schema.model_validate(json.loads(text))

    def text(self, prompt: str, *, system: str | None = None, temperature: float = 0.6, tier: str = "fast") -> str:
        resp = self._generate([prompt], system=system, schema=None, temperature=temperature, tier=tier,
                              timeout_s=12.0, budget_s=20.0)
        return (resp.text or "").strip()

    # --------------------------------------------------------------- embed
    def embed(self, texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
        if self.offline or self._client is None:
            return [hashed_embedding(t) for t in texts]
        from concurrent.futures import ThreadPoolExecutor

        from google.genai import types

        # One request per text: gemini-embedding-2 is multimodal and treats a list of strings
        # as the parts of ONE document (it returns a single vector for the whole list).
        def one(text: str) -> list[float]:
            for attempt in range(3):
                try:
                    resp = self._client.models.embed_content(
                        model=config.GEMINI_EMBED_MODEL, contents=text,
                        config=types.EmbedContentConfig(task_type=task, output_dimensionality=config.EMBED_DIM))
                    return _l2(resp.embeddings[0].values)
                except Exception as e:  # noqa: BLE001
                    log.warning("embed failed (attempt %s): %s", attempt + 1, str(e)[:120])
                    time.sleep(1.5 * (attempt + 1))
            raise LLMUnavailable("embedding failed")

        with ThreadPoolExecutor(max_workers=6) as pool:
            out = list(pool.map(one, texts))
        if len(out) != len(texts):
            raise RuntimeError(f"embedding count mismatch: {len(out)} != {len(texts)}")
        return out


def _l2(v) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def hashed_embedding(text: str, dim: int | None = None) -> list[float]:
    """Offline stand-in for a dense embedding: hashed bag of word uni/bi-grams."""
    dim = dim or config.EMBED_DIM
    vec = [0.0] * dim
    toks = re.findall(r"[a-z0-9_^+\-*/()=]+", text.lower())
    grams = toks + [f"{a} {b}" for a, b in zip(toks, toks[1:])]
    for g in grams:
        h = int(hashlib.md5(g.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0 if (h >> 64) & 1 else -1.0
    return _l2(vec)


_llm: LLM | None = None


def get_llm() -> LLM:
    global _llm
    if _llm is None:
        _llm = LLM()
    return _llm
