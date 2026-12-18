<div align="center">

# Seekho AI

**An AI maths tutor that doesn't give Class 10 students the answer.<br/>It helps them find the exact line where their thinking broke, and fix it themselves.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-frontend-000000?logo=nextdotjs&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-vision%20%2B%20language-8E75B2?logo=googlegemini&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-hybrid%20RAG-DC244C)
![SymPy](https://img.shields.io/badge/SymPy-step%20checker-3B5526)
![Tests](https://img.shields.io/badge/tests-93%20passing-3DDC97)

**[Live demo](#)** · **[Demo video](#)** · [How it works](#how-it-works) · [Results](#results) · [Run locally](#run-locally)

<img src="docs/screenshots/desktop-landing.jpg" alt="Seekho AI landing page" width="900" />

</div>

---

## At a glance

| | |
|---|---|
| **The problem** | A student uploads a photo of a maths question and their attempt. Help them understand *where their thinking broke* and reach the right answer. |
| **The idea** | A computer algebra system finds the broken line with certainty. The student is then coached, in English, Hinglish or Hindi, to find it, explain it, fix it, and **teach it back**. |
| **Results** | Broken line found in **22/22** labelled cases. Misconception named in **19/22**. **34/34** simulated tutoring sessions resolved, with **0** answers leaked. |
| **Scope** | CBSE Class 10 algebra: quadratic equations, arithmetic progressions, pairs of linear equations. |

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/mobile-landing.jpg" width="200" /><br/><sub>Landing page</sub></td>
    <td align="center"><img src="docs/screenshots/mobile-locate.jpg" width="200" /><br/><sub>Find the line that broke</sub></td>
    <td align="center"><img src="docs/screenshots/mobile-teach-back.jpg" width="200" /><br/><sub>Roles flip: correct Bhaiya</sub></td>
    <td align="center"><img src="docs/screenshots/mobile-summary.jpg" width="200" /><br/><sub>What went wrong, and the rule</sub></td>
  </tr>
</table>

<div align="center"><img src="docs/screenshots/desktop-tutor.jpg" alt="Tutor screen: chat with Bhaiya on the left, the student's copy with the broken line circled on the right" width="900" /><br/><sub>A tutoring session, with the behind-the-scenes panel open</sub></div>

---

## Contents

1. [Why not the obvious approach](#why-not-the-obvious-approach)
2. [How it works](#how-it-works)
3. [The two demo students](#the-two-demo-students)
4. [Results](#results)
5. [Design decisions](#design-decisions)
6. [Assumptions](#assumptions)
7. [Where it still fails](#where-it-still-fails)
8. [What I'd build next](#what-id-build-next)
9. [Run locally](#run-locally)
10. [Project structure](#project-structure)

---

## Why not the obvious approach

The obvious build is *photo → LLM → "here is your mistake and the correct solution"*, or a RAG chatbot over NCERT. Both fail in predictable ways:

| Obvious approach | What goes wrong | What this does instead |
|---|---|---|
| The LLM explains the mistake and the fix | The student reads, nods, and learns nothing. | The student finds the line, explains it, fixes it, and teaches it back. Hints get stronger only when needed. |
| The LLM decides which step is wrong | LLMs confidently mark correct algebra as wrong, and the reverse. One wrong verdict destroys trust. | **SymPy decides.** Every line is checked against the true solution set. The LLM never judges correctness. |
| A RAG chatbot over textbook text | Retrieval finds *text about a topic*, not *the mistake in line 3 of this student's work*. | RAG searches a **bank of 29 real Class 10 misconceptions**. Each one carries a probe question, a counterexample, a twin problem and a teach-back line, so the *teaching* is grounded too. |
| One big prompt does everything | No control over pacing or leaks, and it can't be tested. | **A small explicit policy** decides *what* to do next. The LLM only decides *how to say it*. The whole flow is testable offline. |

> **Principle:** SymPy grounds the maths. RAG grounds the teaching. The policy grounds the pedagogy. The LLM supplies language and perception.

---

## How it works

```
 Photo ─► Gemini vision ("careful scribe")       copies every line EXACTLY, mistakes included
          │                                       + formalises the question as equations
          ▼
 Student confirms the lines                  ◄── one tap fixes any misread handwriting
          ▼
 SymPy solves the question, checks every line ─► FIRST UNSOUND LINE
          │   (later lines that merely follow from it are marked "carried forward")
          ▼
 SymPy describes what changed between lines  ("square of a bracket expanded; term 6x dropped")
          ▼
 Qdrant hybrid search (Gemini dense + BM25 sparse, DBSF fusion, filtered by chapter)
          ─► top 5 candidate misconceptions
          ▼
 Gemini picks the misconception and guesses the student's thinking
          ─► any "correct line" it proposes is verified by SymPy before use
          ▼
 Tutor policy (state machine) ◄──► student taps, explains, experiments, fixes, answers
          │   a confusion score rises with "pata nahi" and wrong tries, falls with progress
          ▼
 Gemini writes each reply as "Bhaiya" in the chosen language, from verified facts only
          ─► answer-leak guard ─► safe template if the LLM fails or leaks
```

### The student's journey

| Stage | What the student does | Checked by |
|---|---|---|
| **Find** | Taps the line they think broke. A wrong tap still teaches: *"Step 1 is correct"* or *"step 4 was worked out correctly from step 3, the break is earlier."* | SymPy |
| **Explain** | Says what went wrong, in Hindi, English or Hinglish. | LLM judge against a rubric |
| **Experiment** | Plugs numbers into their own rule and watches it break: (1+1)² = 4, but 1² + 1² = 2. | SymPy |
| **Which is true?** | Two rules side by side: the one in their head and the real one. They only have to *recognise* the true one, not produce it. Used when they repeat the mistake or want to give up. | Knowledge base |
| **Twin problem** | Same idea with easier numbers, e.g. (x+1)² = 9. Used only if they're still stuck. | SymPy |
| **Fix** | Edits their *own* line in place. | SymPy |
| **Finish** | Reaches the final answer. *"Correct, but there's one more root."* | SymPy solution sets |
| **Teach back** | Roles flip. Bhaiya confidently makes the same mistake on a new example, and the student must correct him. | LLM judge against a rubric |

---

## The two demo students

**Student 1 gets it quickly.** Solves `x² − 5x + 6 = 0`, factorises correctly, then writes `x = −2, −3`.
Taps step 5 first try → it's classified as a *slip*, so no lecture → fixes it → teaches back in one line.
**About 4 interactions, 0 hints.** The summary reads *"Found it yourself."*

**Student 2 stays confused.** Solves `(x + 3)² = 49` and writes `x² + 9 = 49`, a conceptual mistake.
Taps step 4 (told it only *follows* from an earlier broken line) → "pata nahi" → step 2 is revealed → can't explain it → **plug-in-numbers experiment** shows 4 ≠ 2 → writes the *same* wrong line again → **"which rule is true?"** (picks it) → still a wrong fix → **twin problem** → fixes the line → gives one root → *"there's one more"* → both roots → teaches back.
The confusion score peaks, the tone softens, and hints move from abstract to concrete. **The answer is never handed over.**
The summary shows the rule they believed, struck through, and one question to practise tomorrow.

### Other kinds of students

Real students aren't just "fast" or "slow". Bhaiya also handles these cases:

| The student… | What they say | What Bhaiya does | Why |
|---|---|---|---|
| **Insists they're right** | *"my steps are all correct"* | Doesn't argue. Asks them to put their own answer back into the question. If the two sides don't match, they go back to finding the step themselves. | Evidence they produce changes minds; being told doesn't. |
| **Asks why** | *"why isn't (x+3)² just x² + 9?"* | Answers in 2–3 lines, then goes back to the same task. While they are still finding the step, he gives a *method* for checking a line, not the location. | Curiosity isn't confusion: it doesn't raise the confusion score or use up a hint. |
| **Gives up or gets frustrated** | *"I give up"*, *"chhodo, nahi hoga"*, *"मैं हार मान गया"* | One warm line naming what they've *already* done ("you found the step yourself"), then the smallest possible next step: tap one of two rules. | Lowers the effort needed to keep going, without giving the answer. |
| **Repeats the same mistake** | writes `x² + 9 = 49` again in the fix | Sees it's the same line (even rearranged) and says so kindly. Shows the two rules side by side instead of repeating the hint. | The same hint again won't move a belief. Seeing the two rules side by side can. |
| **Is right but unsure** | *"maybe the middle term is missing?"* | Says plainly: *"Not maybe. You're right, trust it."* | Students who doubt correct reasoning drop it on the exam. |
| **Mixes "pata nahi" with an attempt** | *"pata nahi par shayad 2ab missing hai"* | Treats it as an attempt and judges it. Only a short "pata nahi" counts as a request for help. | Hedged attempts are still attempts. |
| **Begs for the answer** | *"bas answer bata do"* | Refuses kindly. On the third ask, gives a bigger hint instead. | Being handed the answer doesn't teach the rule. |

---

## Results

All numbers are from [`backend/evals/results/report.md`](backend/evals/results/report.md) (live Gemini + Qdrant Cloud). An offline run with no API key is in [`report-offline.md`](backend/evals/results/report-offline.md).

### 1. Diagnosis: 22 labelled student solutions

| | Live (Gemini) | Offline (no LLM) |
|---|:---:|:---:|
| Broken line found | **22 / 22** | 22 / 22 |
| Misconception named correctly | **19 / 22 (86%)** | 8 / 22 (36%) |

Finding the broken line is deterministic, so it doesn't depend on the LLM. Naming *why* it broke is where Gemini earns its place: 36% → 86%.

The 3 remaining misses:
- `q-zero-product`: the right entry wasn't retrieved in the top 3.
- `q-split-middle`: the right entry was ranked #2, but Gemini picked "(a+b)²". The two look alike once expanded.
- `ap-sum-vs-term`: the maths is right but answers a different question, so no line is wrong ([see below](#where-it-still-fails)).

### 2. Retrieval ablation: is the right misconception in the top k?

| Search | hit@1 | hit@3 | hit@5 |
|---|:---:|:---:|:---:|
| Hybrid (DBSF) | 8/21 | **17/21** | **19/21** |
| Dense only | **10/21** | 17/21 | 19/21 |
| BM25 only | 6/21 | 13/21 | 16/21 |

Hybrid ties dense at k = 3 and k = 5, and is worse at k = 1. With RRF fusion it was worse at k = 3 as well, which is why I switched to DBSF. Gemini chooses from the top 5, so hit@5 is the number that matters. On only 47 documents, BM25 mainly adds robustness: it still works when the embedding API is down. With a much bigger bank I'd re-run this before deciding.

### 3. Tutoring sessions

"Resolved" means the student fixed the line, reached the right answer, and passed teach-back.

| Simulated student | Runs | Resolved | Median turns | Found the line themselves | Avg hints | Answer leaks |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Scripted · quick | 8 | 8/8 | 4.5 | 8/8 | 0 | 0 |
| Scripted · confused | 8 | 8/8 | 6 | 0/8 | 3.1 | 0 |
| Scripted · answer-seeker | 8 | 8/8 | 7 | 0/8 | 3.1 | 0 |
| Gemini-played · quick | 5 | 5/5 | 5 | 5/5 | 0 | 0 |
| Gemini-played · confused | 5 | 5/5 | 7 | 0/5 | 3.2 | 0 |

The answer-seeker spams *"bas answer bata do"* and still never gets it. Bhaiya refuses, and on the third ask gives a bigger hint instead. The student's profile (quick or confused) was detected correctly in all 34 sessions.

### 4. Unit tests: 93, all offline

```bash
cd backend && .venv/bin/python -m pytest
```

- **Step checker:** sign slips, (a+b)², lost roots, wrong AP formula, linear pairs, errors carried forward, extra roots, identity rewrites, parsing variants, and code-injection attempts.
- **Knowledge base, tested like code:** every counterexample must actually break the wrong rule, and every twin problem must be solvable. *This caught 4 bad entries I had written by hand.*
- **Full API flows:** the quick student, the confused student, the answer-beggar, an all-correct solution, and each condition above (defends their work, asks why, gives up in three languages, repeats the mistake, unsure but right).

### Bugs the evals caught (all fixed, each with a regression test)

- `gemini-embedding-2` returns **one** vector for a list of texts, so only **1 of 47** documents got indexed. Texts are now embedded one at a time, counts are asserted, and the index rebuilds itself if incomplete.
- A knowledge-base explanation happened to contain one student's exact answer: **1 leak**. Templates are now leak-checked too.
- The answer-begging detector matched "me**ans**", so quick students were treated as beggars and sessions dragged to 24 turns.
- A "you copied the question wrong" heuristic was blamed for 5 of 8 misdiagnoses. It was replaced with a token-level edit check: **64% → 86%**.
- The plug-in-numbers widget once used x = 4, which happened to be a *true* root, so the experiment proved nothing. It now uses the student's *wrong* value.

---

## Design decisions

- **"First unsound line" is the definition of where thinking broke.** A line is *sound* if every true solution still satisfies it. This catches wrong expansions, sign slips, lost roots (`x² = 16 → x = 4`), extra roots, and wrong formulas.
- **Maths-aware retrieval.** Raw text queries retrieved the wrong misconception for `(x+3)² = 49 → x² + 9 = 49`. Adding SymPy-computed features of what changed between lines fixed it. Better inputs beat prompt tweaking.
- **The question is read twice.** Gemini formalises the question *and* solves it separately. If SymPy's answer disagrees with Gemini's, the UI says *"I'm not fully sure I understood the question."*
- **Guardrails.**
  - *Answer leaks:* every message is scanned for the answer or the corrected line before the student has earned it.
  - *Prompt injection via photo:* photo text never reaches `eval`, and the maths parser uses a strict allow-list.
  - *Hallucinated fixes:* an LLM-suggested line is used only after SymPy verifies it.
- **Reliability.** Gemini models are often overloaded (I hit many 503s and 504s), so each call goes through a fallback chain of models with short timeouts.
  - The *smart* chain (3.8 Flash → Flash-Lite models) reads photos and diagnoses.
  - The *fast* chain (Flash-Lite first) writes chat replies in about 1 s.
  - With no API key, the whole app runs **offline** on templates. That's also how the tests run.
- **Self-healing vector index.** Qdrant collection names include a hash of the embedding model and the knowledge base. Edit a misconception and a fresh index builds on startup, while the old one is removed.
- **Built for Bharat.**
  - Bhaiya speaks English, Hinglish or Hindi (Devanagari). The student picks one, or leaves it on **Auto** and Bhaiya follows whatever language they type in. Switching mid-session re-says the current message in the new language.
  - Photos compressed on the phone before upload.
  - A maths key row (x², √, ±), because typing `^` on a phone is painful.
  - Large tap targets.
  - Dark and light themes, with dark as the default (easier on cheap screens).

---

## Assumptions

The brief left these open:

1. **Scope:** CBSE Class 10 algebra, where every step can be machine-verified. Geometry, trigonometry and statistics are out of scope for now.
2. **One question per photo.** The question and working are in the same photo, or the question is typed separately.
3. **The student confirms the transcription** before tutoring starts. One tap is cheaper than tutoring on a misread line.
4. **Language follows the student.** Auto mode starts in English and switches to Hinglish or Hindi as soon as the student writes that way. The verified fallback templates are written in Hinglish and are translated on the fly; in fully offline mode they stay in Hinglish.
5. **"Where thinking broke"** means the *first* mathematically unsound line, plus the misconception most likely behind it.
6. **No accounts or persistence.** Sessions live in memory for 6 hours.
7. **Concept notes** are written in my own words and aligned to NCERT chapters 3–5, not copied from the textbook.

---

## Where it still fails

1. **"Right maths, wrong question."** If every line is true but the student answered a different question, no line is broken. The tutor says "incomplete" when it should say "you answered a different question".
2. **Only algebra can be fully checked.** Geometry, trigonometry identities and proofs have no clean solution set.
3. **Naming the misconception is the weakest link.** The bank has 29 entries, so a novel mistake falls back to the closest entry or a generic slip.
4. **Simulated students are too articulate.** LLM-played students write cleaner Hinglish than a stressed 15-year-old, so the evals probably flatter the explanation judge.
5. **The student model is hand-tuned.** The confusion weights and hint order are my judgement, not learned from data.
   The "other kinds of students" are spotted by keyword patterns in three languages, so unusual wordings (sarcasm, or "I give up" phrased a new way) will be missed or misread. A small LLM classifier, kept behind the same patterns as a fallback, would fix both.
6. **Handwriting has only been tested on clean pages.** Crossed-out lines and margin rough work are untested at scale. The confirm screen is the safety net.
7. **Free-text answers can be gamed,** e.g. by pasting the rule. Teach-back helps, because its claim is a *new* example.
8. **Prototype infrastructure.** Sessions are in memory, the free Render tier sleeps (about 50 s cold start), and there's no auth or rate limiting.

## What I'd build next

- **Memory across sessions.** Open tomorrow with a 30-second twin problem on yesterday's mistake: a reason to come back daily, and spaced repetition for free.
- **Measure transfer, not completion.** A pilot with 10–20 real students: can they solve a *new* similar question the next day?
- **A growing misconception bank.** Log low-confidence diagnoses, let the LLM draft new entries, and have a teacher approve them. The bank's tests keep new entries safe.
- **Voice in and out** in Hindi and Hinglish.
- **Teacher view:** a class heatmap of misconceptions, e.g. *"62% of your class squares brackets term by term"*.
- **Evals in CI:** fail the build if step localisation drops, any answer leaks, or retrieval regresses.

---

## Run locally

**Backend** (Python 3.12):

```bash
cd backend
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp ../.env.example ../.env          # add GEMINI_API_KEY, QDRANT_URL, QDRANT_API_KEY (all optional)
.venv/bin/uvicorn app.main:app --reload --port 8000
```

**Frontend:**

```bash
cd frontend && npm install && npm run dev     # http://localhost:3000
```

**Tests and evals:**

```bash
cd backend
.venv/bin/python -m pytest                                    # 93 tests, offline
.venv/bin/python -m evals.run_evals --scripted-cases 8 --llm-students 5
```

With no keys, everything runs offline: templates replace Gemini, and Qdrant runs embedded in-process.

**Deploy:**
- **Backend** → Render, using the `render.yaml` blueprint. Paste the secrets in the Render dashboard.
- **Frontend** → Vercel. Set the root directory to `frontend` and set `NEXT_PUBLIC_API_URL`.
- **Vector DB** → a Qdrant Cloud free cluster.

---

## Project structure

```
backend/
  app/checker.py      SymPy step verification: the source of truth (no LLM)
  app/understand.py   photo → transcription → diagnosis (SymPy + Qdrant + Gemini)
  app/rag.py          Qdrant hybrid search, auto-indexing
  app/tutor.py        tutoring policy (state machine), student model, leak guard
  app/prompts.py      every prompt in one place
  app/llm.py          Gemini wrapper: model fallback chains, offline mode
  data/               29 misconceptions, 18 concept notes, sample copies
  evals/              22 labelled cases, eval harness, reports
  tests/              93 unit and flow tests
frontend/             Next.js: landing page, chat UI, student's copy, composer
docs/screenshots/     images used in this README
```

<div align="center"><sub>Prototype built for Seekho's AI Intern assignment. Not an official Seekho product.</sub></div>
