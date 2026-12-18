<div align="center">

# Seekho AI

**An AI maths tutor that helps a Class 10 student find the exact line where their thinking broke,<br/>and fix it themselves, instead of handing them the answer.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-frontend-000000?logo=nextdotjs&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-vision%20%2B%20language-8E75B2?logo=googlegemini&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-hybrid%20RAG-DC244C)
![SymPy](https://img.shields.io/badge/SymPy-step%20checker-3B5526)
![Tests](https://img.shields.io/badge/tests-105%20passing-3DDC97)

**[Live demo](https://seekho-wine.vercel.app)** · **[Demo video](#)** · [Approach](#1-how-i-approached-the-problem) · [Test cases](#4-test-cases-i-tried) · [Where it fails](#5-where-it-still-fails) · [What's next](#6-what-id-do-next)

<img src="docs/screenshots/desktop-landing.jpg" alt="Seekho AI landing page" width="900" />

</div>

> [!NOTE]
> **This is a one-day prototype.** It was built in about a day for Seekho's AI Intern assignment, so the scope is deliberately narrow: Class 10 algebra, done properly. Section 7 says what I would do differently if this were a real product.

---

## Summary

| | |
|---|---|
| **The brief** | A student uploads a photo of a maths question and their attempt. Help them understand *where their thinking broke* and reach the correct answer. |
| **My approach** | A maths engine (SymPy) finds the first line that is mathematically wrong, with certainty. A tutor called "Bhaiya" then coaches the student to find that line, explain it, test it, fix it, and finally **teach it back**. Bhaiya speaks English, Hinglish or Hindi. |
| **Two streams** | A student who *knows the idea but rushed* and a student with a *real concept gap* are different problems, so they take different paths: a **speed track** (find → fix → finish → teach back) and a **concept track** (find → explain → understand with pictures and experiments → fix → finish → teach back). Each ends in a personal report and a learning profile that builds up over sessions. |
| **Results** | The broken line was found in **22/22** test solutions, and the misconception was named correctly in **19/22**. **34/34** simulated tutoring sessions ended with the right answer, and **0** leaked it early. All 105 automated tests pass. |
| **Scope** | CBSE Class 10 algebra: quadratic equations, arithmetic progressions, pairs of linear equations. |

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/mobile-landing.jpg" width="200" /><br/><sub>Landing page</sub></td>
    <td align="center"><img src="docs/screenshots/mobile-locate.jpg" width="200" /><br/><sub>Find the line that broke</sub></td>
    <td align="center"><img src="docs/screenshots/mobile-teach-back.jpg" width="200" /><br/><sub>Roles flip: correct Bhaiya</sub></td>
    <td align="center"><img src="docs/screenshots/mobile-summary.jpg" width="200" /><br/><sub>What went wrong, and the rule</sub></td>
  </tr>
</table>

---

## Contents

1. [How I approached the problem](#1-how-i-approached-the-problem)
2. [Why this approach, and not the obvious one](#2-why-this-approach-and-not-the-obvious-one)
3. [How it works](#3-how-it-works) · [Tech stack, maths engine and behaviour detection](#36-tech-stack-maths-engine-and-behaviour-detection)
4. [Test cases I tried](#4-test-cases-i-tried)
5. [Where it still fails](#5-where-it-still-fails)
6. [What I'd do next](#6-what-id-do-next)
7. [A one-day build: what a real product would need](#7-a-one-day-build-what-a-real-product-would-need)
8. [Assumptions](#8-assumptions)
9. [Run it locally](#9-run-it-locally)

---

## 1. How I approached the problem

I started from the words in the brief, *"where their thinking broke down"*, and worked out what it would take to answer that reliably.

**Step 1: Define "where thinking broke" precisely.**
I defined it as **the first line that is mathematically unsound**: the first line that a true solution of the question no longer satisfies. Under this definition, finding the broken line is a calculation, not a guess. A computer algebra system can check it every time. It covers wrong expansions, sign slips, lost roots (`x² = 16 → x = 4`), extra roots and wrong formulas.

**Step 2: Separate the four jobs, and give each one to the right tool.**

| Job | Who does it | Why |
|---|---|---|
| *What* is wrong: which line broke | **SymPy** | It has to be certain. One wrong verdict and the student stops trusting the tutor. |
| *Why* it broke: which misconception | **Hybrid search over 29 misconceptions + Gemini** | Needs judgement, but grounded in a curated list of real Class 10 mistakes. |
| *What to do next* | **A small, explicit teaching policy** | Pacing and "never give the answer" must be guaranteed and testable, not left to a prompt. |
| *How to say it* | **Gemini, as "Bhaiya"** | Language, warmth and Hinglish are what LLMs are best at. |

**Step 3: Make the student do the thinking.**
The student finds the line, explains it, tests their own rule with numbers, fixes the line in their own copy, and finally teaches the idea back. Help only gets stronger when there is evidence they are stuck: hints, an experiment, an easier twin question, a worked step. The final answer is never simply handed over.

**Step 4: Adapt to the student, not just "fast" or "slow".**
Real students also defend their work, ask "why?", give up, repeat the same mistake, or get it right but sound unsure. Each of these has its own response (see [3.3](#33-the-two-streams-side-by-side) and [3.5](#35-how-bhaiya-adapts-to-different-students)).

**Step 5: Two streams, decided by evidence.**
Every student starts on the path their mistake suggests, then moves track based on what they actually do. If a mistake first diagnosed as conceptual is found and explained straight away, the student moves to the **speed track**: they knew the idea and rushed. The report's advice follows the track: *"slow down, check each step, substitute back"* for a speed slip, or *"learn the rule first, then practise"* for a concept gap.

**Step 6: Show, don't tell.**
Every hint and explanation comes with a picture built from verified data, never drawn by the LLM. Their working appears as a chain of lines with ✓ on each correct step and ✗ with **"Here is the mistake"** where it broke. Further pictures include an area model of (a+b)², a number line for ± roots, and AP terms as jumps.

**Step 7: Measure before polishing.**
I wrote 22 labelled student solutions and a simulated-student harness *before* tuning anything. They caught real bugs (listed in [4.5](#45-bugs-the-tests-caught)).

**Step 8: Narrow the scope so quality could be high.**
With one day, I chose algebra, where every step can be verified by machine, over covering the whole syllabus badly.

---

## 2. Why this approach, and not the obvious one

The obvious build is **photo → LLM → "here is your mistake and the correct solution"**, or a chatbot over the NCERT textbook. Both fail in predictable ways:

| The obvious approach | What goes wrong | What Seekho AI does instead |
|---|---|---|
| The LLM explains the mistake and the full solution | The student reads, nods, and forgets. Being told isn't learning. | The **student** finds, explains, fixes and teaches back. Help gets stronger only when they're stuck. |
| The LLM decides which step is wrong | LLMs confidently mark correct algebra as wrong, and the reverse. | **SymPy decides.** Every line is checked against the true solution set. The LLM never judges correctness. |
| A chatbot over textbook text (plain RAG) | It finds *text about the topic*, not *the mistake in line 3 of this student's work*. | It searches a **bank of 29 real Class 10 misconceptions**. Each entry has a probe question, a counterexample, an easier twin question and a teach-back example, so the *teaching* is grounded too. |
| One large prompt does everything | No control over pacing or answer leaks, and nothing can be tested. | **A state machine decides what to do next; the LLM only words it.** The whole flow runs and is tested offline. |
| "Wrong, try again" | Gives no information about *why* it's wrong. | The student runs an experiment on their own rule, e.g. (1+1)² = 4 but 1² + 1² = 2, and *sees* it break. |

> **The principle:** SymPy grounds the maths. Retrieval grounds the teaching. The policy grounds the pedagogy. The LLM supplies language and reads the photo.

---

## 3. How it works

### 3.1 Pipeline

```
 Photo ─► Gemini vision ("careful scribe")       copies every line EXACTLY, mistakes included
          ▼
 Student confirms the lines                  ◄── one tap fixes any misread handwriting
          ▼
 SymPy solves the question, checks every line ─► FIRST UNSOUND LINE
          │   (later lines that only follow from it are marked "carried forward")
          ▼
 SymPy describes what changed between lines  ("square of a bracket expanded; term 6x dropped")
          ▼
 Qdrant hybrid search (dense + BM25, filtered by chapter) ─► top 5 candidate misconceptions
          ▼
 Gemini picks the misconception; any corrected line it proposes is verified by SymPy
          ▼
 Teaching policy (state machine) ◄──► the student taps, explains, experiments, fixes, answers
          │   a confusion score rises with "pata nahi" and wrong tries, falls with progress
          ▼
 Gemini writes each reply as "Bhaiya", in the student's language, from verified facts only
          ─► answer-leak guard ─► safe template if the LLM fails or leaks
```

### 3.2 The student's journey

| Stage | What the student does | Checked by |
|---|---|---|
| **Find** | Taps the line they think broke. A wrong tap still teaches: *"step 4 was worked out correctly from step 3; the break is earlier."* | SymPy |
| **Explain** | Says what went wrong, in English, Hinglish or Hindi. | LLM judge, against a rubric |
| **Experiment** | Puts numbers into their own rule and watches it fail: (1+1)² = 4, but 1² + 1² = 2. | SymPy |
| **Which is true?** | Picks between the rule in their head and the real one. Recognising is easier than recalling. | Knowledge base |
| **Twin question** | Same idea with easier numbers, e.g. (x+1)² = 9. Only if still stuck. | SymPy |
| **Fix** | Edits their *own* line. | SymPy |
| **Finish** | Reaches the final answer: *"Correct, but there's one more root."* | SymPy |
| **Teach back** | Roles flip. Bhaiya makes the same mistake on a new example, and the student corrects him. | LLM judge, against a rubric |
| **Summary** | Sees where it broke, the rule they believed (struck through), and, if they needed help, one question to practise tomorrow. | — |

### 3.3 The two streams, side by side

| | Speed track: *"knows it, rushed"* | Concept track: *"the rule in their head is wrong"* |
|---|---|---|
| **Example** (the **same** working for both: `x² + 4x − 5 = 0` → `(x + 5)(x − 1) = 0` → `x = 5, −1`; the right answer is x = 1 or −5) | Tejmul taps line 5 at once and says *"I forgot to flip the signs"* | Pukal can't find the line, says "pata nahi", wants to give up, and repeats `x = 5, −1` |
| **How the track is chosen** | By behaviour, not by the mistake: the student finds the line and explains it at once, with no help | The student can't find or explain the line, or needs real help (hints, experiment, "which is true?") |
| **Path** | Find → Fix → Finish → Teach back → Report | Find → Explain → **Understand** (step-chain picture, area model, number experiment, "which rule is true?", easier twin question) → Fix → Finish → Teach back → Report |
| **Tone** | Quick, no lectures | Patient: names their progress, makes each next step smaller |
| **Report verdict** | *"Tejmul, you know quadratic equations. This was a speed slip, not a concept gap."* Advice: think each step through, slow down on the last lines, substitute back. | *"Pukal, your arithmetic is fine. The gap is a concept: wrong sign when reading roots from factors."* Advice: learn the rule, test it with numbers, do the practice set in order. |

A **path bar** above the answer box shows which track the student is on and where they are in it, and it updates if the student moves track.

### 3.4 After the problem is solved: the report and the learning profile

When the problem is solved, Bhaiya says *"✅ Problem solved, Pukal! Your report is ready"*, and the conversation stays open for doubts. **See my full report** opens the report as its own page (`/report/<session>`) in a new tab, with a contents sidebar and a print / PDF button:

1. **Summary:** the verdict (a speed slip or a concept gap), the correct answer, which line broke and who found it, help used, answers right.
2. **Your working:** every line, the first broken line marked, the student's own fix right under it, later lines marked "carried forward".
3. **What went wrong:** the rule they used next to the true rule, where the knowledge base has it, in the student's own numbers. Then a plain explanation written for their exact lines: *what happened*, *why it's wrong* (with a number check computed by SymPy, never by the model), *remember*.
4. **How the session went:** every answer, marked right, partly right, not yet, or asked for help.
5. **Skills:** finding your own mistake, explaining it, the rule, finishing and checking. Each is rated *strong*, *developing* or *weak*, with the evidence.
6. **What to do next:** steps for this student, a practice set (the same idea with easier numbers, the closest related traps, the original question to redo tomorrow) and the NCERT chapter link.
7. **Revision sheet for the chapter:** every formula, the patterns for spotting which method to use, all the chapter's common traps (wrong next to right, theirs highlighted), and concept notes.

Reports are saved on the device, so "My progress" links back to every past report.

The **learning profile** ("My progress") is kept per student name on the device. It shows sessions, a day streak, the share of mistakes found yourself, answers right, skill per chapter, and each mistake marked *mastered*, *getting there* or *revise*.

While the tutor works, a step-by-step loader says what's happening (*"Reading your question → Checking each of your lines → Finding where your thinking broke"*), so a slow network never looks like a frozen app.

### 3.5 How Bhaiya adapts to different students

**The two students in the demo video** hand in the **same** working for `x² + 4x − 5 = 0`: they factorise correctly to `(x + 5)(x − 1) = 0`, then write `x = 5, −1` (the signs are flipped; the answer is x = 1 or x = −5). Only their behaviour differs:

- **Gets it quickly (Tejmul).** Taps line 5 first try, explains *"I forgot to flip the signs: x + 5 = 0 gives x = −5"*, writes `x = −5 or x = 1`, teaches back. Speed track. **About 4 turns, no hints, "Found it yourself".** Report: *"Tejmul, you know quadratic equations. This was a speed slip, not a concept gap."*
- **Stays confused (Pukal).** Taps the wrong line → line 2 is correct, so the suspect lines are circled → says "pata nahi" → line 5 is shown → "pata nahi" again → puts his own x = 5 back into the question: **40, not 0** → writes `x = 5, −1` again → "Which is true?" *x − 4 = 0 means x = −4* or *x = 4* → picks the true one → writes `x = −5 or x = 1` → teaches back. Concept track. **Several kinds of help; the answer is never handed over.** Report: *"Pukal, your arithmetic is fine. The gap is a concept: wrong sign when reading roots from factors."*

**Other kinds of students:**

| The student… | Example | What Bhaiya does | Why |
|---|---|---|---|
| Insists they're right | *"my steps are all correct"* | Doesn't argue. Asks them to put their answer back into the question; when the sides don't match, they find the step themselves. | Evidence they produce changes minds. Being told doesn't. |
| Asks why | *"why isn't (x+2)² just x² + 4?"* | Answers in 2–3 lines, then returns to the same task. While they're still searching, he gives a *method*, not the location. | Curiosity isn't confusion: no penalty, no hint used up. |
| Gives up | *"I give up"*, *"chhodo, nahi hoga"*, *"मैं हार मान गया"* | One warm line naming what they've already achieved, then the smallest possible next step. | Lowers the effort needed to keep going, without giving the answer. |
| Repeats the same mistake | writes `x = 5, −1` again | Recognises the same line, even rearranged, and puts the two rules side by side instead of repeating the hint. | The same hint twice won't move a belief. |
| Is right but unsure | *"maybe the middle term is missing?"* | *"Not maybe. You're right, trust it."* | Students who doubt correct reasoning abandon it in the exam. |
| Begs for the answer | *"bas answer bata do"* | Refuses kindly. On the third ask, gives a bigger hint instead. | Being handed the answer doesn't teach the rule. |
| Gets lost mid-task | *"which line do I fix?"*, *"i mean the main problem"* | Replies in context: names the question, quotes the exact line to work on, and restates the task. A sentence typed in a maths box is never counted as a wrong attempt, and every stage, even the tap-only ones, has a "Type a question" box. | Being lost isn't being wrong. A canned "I didn't understand" makes a student give up. |
| Writes in another language | Hinglish or Devanagari | **Auto** mode follows the student's language. A switch mid-session re-says the current message. | Students think in the language they're comfortable in. |


### 3.6 Tech stack, maths engine and behaviour detection

**Stack**

| Layer | What it uses |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, plain CSS. Hosted on Vercel. |
| Backend | Python, FastAPI, Uvicorn, Pydantic. Hosted on Render. |
| AI model | Google Gemini (`gemini-3.8-flash`, with fallback models) via the `google-genai` SDK. It reads the photo, grades the student's explanations and writes Bhaiya's messages. It never decides whether the maths is right. |
| Retrieval | Qdrant Cloud. Hybrid search: Gemini embeddings (meaning) plus BM25 from `fastembed` (exact maths tokens such as `(x+3)^2`), fused, and filtered by chapter. |
| Maths engine | **SymPy**, the source of truth for every maths decision. |
| Tests | pytest, 105 tests, all offline. |

**What SymPy does**

| Job | How |
|---|---|
| Read the student's maths | `parse_expr` with implicit multiplication (`2x`) and `^` for powers. Input is cleaned first, because the parser uses `eval` internally. |
| Know the right answer | Solves the original question. |
| Find where the thinking broke | A line is *sound* if every true solution still satisfies it. The **first unsound line** is the mistake; the lines after it are marked "carried forward". |
| Check fixes and answers | Compares with the true roots, and tells apart a missing root, an extra value, and a correct but unfinished step. |
| Number checks | For example, x = 5 in x² + 4x − 5 gives 40, not 0. The number tests, the experiments and the report's explanation all use SymPy's numbers; the model never does arithmetic. |
| Describe what changed between two lines | Labels such as "square of a bracket expanded", "middle term missing", "roots read from factors", "factor set equal to a non-zero number". These sharpen the knowledge base search. |
| Spot a repeated mistake | The same line again, even rearranged, counts as the same equation. |

**How behaviours are detected**

| Behaviour | Signal |
|---|---|
| Found the mistake themselves | Tapped the broken line before any hint |
| Explained it | Gemini grades the explanation against a rubric: right, partly right, or wrong |
| Fixed it | SymPy checks the corrected line |
| Doesn't know ("pata nahi") | Pattern match in English, Hinglish and Hindi, only for short messages; a long message that starts with "pata nahi" is judged as an attempt |
| Wants to give up | "chhodo", "I give up", "नहीं होगा", … |
| Asks for the answer | "answer bata do", "just tell me", … |
| Asks why | Question patterns: why, kyun, kaise, … |
| Insists the working is right | "my steps are right", "sab sahi hai", … (not when it's a question) |
| Repeats the same mistake | Same text, or the same equation rearranged (SymPy) |
| Lost or confused about the task | A sentence typed where maths was expected, or "which line…", "i mean…" |
| Unsure but right | Hedge words (maybe, shayad) together with a correct explanation |
| Language | Script and word detection: English, Hinglish, Hindi |

**How the stream is chosen.** Every hint, wrong answer or "pata nahi" raises a **confusion score** (0–3). A student who finds the line, explains it at once, needs no help and keeps the score low is on the **speed track**. A student who needs hints or help, or can't explain the line, is on the **concept track**. The more stuck the student, the more concrete the next help: a picture, a number test, "which is true?", then an easier twin question. The same working can send two students down different streams.

---

## 4. Test cases I tried

All tests run offline with `pytest`. The evaluation reports are in [`backend/evals/results/`](backend/evals/results/), from runs with live Gemini and Qdrant Cloud, plus a run with no API key.

### 4.1 Diagnosis: 22 labelled student solutions

Each case is a realistic student attempt with one known mistake (plus one fully correct solution). Two checks: is the **broken line** found, and is the **misconception** named correctly?

| # | Chapter | Question | What the student wrote | Expected misconception | Line found | Named |
|---|---|---|---|---|:---:|:---:|
| 1 | Quadratics | x² - 5x + 6 = 0 | Line 5: `x = -2, -3` | Wrong sign when reading roots from factors | ✅ | ✅ |
| 2 | Quadratics | (x + 3)² = 49 | Line 2: `x² + 9 = 49` | Squaring a sum term by term | ✅ | ✅ |
| 3 | Quadratics | x² - 16 = 0 | Line 3: `x = 4` | Forgetting the negative square root | ✅ | ✅ |
| 4 | Quadratics | x² = 3x | Line 2: `x = 3` | Dividing both sides by the variable | ✅ | ✅ |
| 5 | Quadratics | (x - 2)(x - 3) = 2 | Line 2: `x - 2 = 2 or x - 3 = 2` | Using the zero-product rule when the product is not zero | ✅ | ❌ |
| 6 | Quadratics | Solve using the quadratic formula: x² - 6x + 8 = 0 | Line 3: `x = 6 ± √4/2` | Dividing only the square root by 2a | ✅ | ✅ |
| 7 | Quadratics | Find the discriminant of x² - 5x + 6 = 0 | Line 2: `D = -5² - 4·1·6` | Squaring a negative gives a negative | ✅ | ✅ |
| 8 | Quadratics | Solve using the formula: x² + 3x = 10 | Line 1: `a = 1, b = 3, c = 10` | Reading a, b, c before making the equation = 0 | ✅ | ✅ |
| 9 | Quadratics | 2x² + 7x + 3 = 0 | Line 3: `(2x + 3)(x + 1) = 0` | Splitting the middle term with the wrong product | ✅ | ❌ |
| 10 | AP | Find the 10th term of the AP 2, 7, 12, ... | Line 2: `a_10 = a + 10d` | Using a + nd for the nth term | ✅ | ✅ |
| 11 | AP | Find the 6th term of the AP 10, 7, 4, ... | Line 1: `a = 10, d = 10 - 7 = 3` | Subtracting terms in the wrong order | ✅ | ✅ |
| 12 | AP | Find the sum of the first 10 terms of 2, 5, 8, ... | Line 2: `S_10 = (10/2)[2 + 9·3]` | Using a instead of 2a in the sum formula | ✅ | ✅ |
| 13 | AP | How many terms are there in the AP 4, 7, 10, ..., 31? | Line 1: `n = (31 - 4)/3` | Counting terms without the +1 | ✅ | ✅ |
| 14 | AP | Find the sum of the first 5 terms of the AP 3, 6, 9, ... | `a_5 = 15`: right maths, but the question asked for the sum | Finding a term when the sum was asked (or vice versa) | ✅ | ❌ |
| 15 | Linear | x + y = 5 and 2x + 3y = 12 | Line 3: `10 - y + 3y = 12` | Multiplying only the first term inside a bracket | ✅ | ✅ |
| 16 | Linear | 2x + 5 = 11 | Line 1: `2x = 11 + 5` | Moving a term across = without changing its sign | ✅ | ✅ |
| 17 | Linear | 5 - (x - 2) = 4 | Line 1: `5 - x - 2 = 4` | Minus sign not distributed over a bracket | ✅ | ✅ |
| 18 | Linear | 3x + 6 = 15 | Line 1: `x + 6 = 5` | Dividing only one term by the coefficient | ✅ | ✅ |
| 19 | Linear | x + 2y = 8 and x - y = 2 | Line 2: `2y - y = 6` | Subtracting equations term by term with sign errors | ✅ | ✅ |
| 20 | Linear | x/2 + x/3 = 5 | Line 1: `x/5 = 5` | Adding fractions by adding denominators | ✅ | ✅ |
| 21 | Linear | 3x - 7 = 11 | Line 2: `x = 9` | Arithmetic slip | ✅ | ✅ |
| 22 | Quadratics | x² - 9 = 0 | `x = 3 or x = -3` (every line correct) | No mistake | ✅ | ✅ |

| | Live (Gemini) | Offline (no LLM) |
|---|:---:|:---:|
| Broken line found | **22 / 22** | 22 / 22 |
| Misconception named correctly | **19 / 22 (86%)** | 8 / 22 (36%) |

Finding the line is deterministic, so it doesn't need the LLM. Naming *why* is where Gemini adds value (36% → 86%). The three misses are explained in [section 5](#5-where-it-still-fails).

### 4.2 Retrieval: is the right misconception in the top k?

| Search | hit@1 | hit@3 | hit@5 |
|---|:---:|:---:|:---:|
| Hybrid (dense + BM25, DBSF fusion) | 8/21 | **17/21** | **19/21** |
| Dense only | **10/21** | 17/21 | 19/21 |
| BM25 only | 6/21 | 13/21 | 16/21 |

Gemini chooses from the top 5, so hit@5 is the number that matters. Hybrid ties dense there. BM25 mainly adds robustness: retrieval still works if the embedding API is down.

### 4.3 Tutoring sessions with simulated students

Each of the labelled cases was tutored from start to finish by simulated students. Scripted students follow fixed rules; Gemini-played students improvise as a real 15-year-old would. "Resolved" means the student fixed the line, reached the right answer, and passed teach-back.

| Simulated student | Runs | Resolved | Median turns | Found the line themselves | Avg hints | Answer leaked |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Scripted · quick | 8 | 8/8 | 4.5 | 8/8 | 0 | 0 |
| Scripted · confused | 8 | 8/8 | 6 | 0/8 | 3.1 | 0 |
| Scripted · answer-seeker | 8 | 8/8 | 7 | 0/8 | 3.1 | 0 |
| Gemini-played · quick | 5 | 5/5 | 5 | 5/5 | 0 | 0 |
| Gemini-played · confused | 5 | 5/5 | 7 | 0/5 | 3.2 | 0 |

The answer-seeker spams *"bas answer bata do"* and still never gets it. The student's profile (quick or needed support) was detected correctly in all 34 sessions. These sessions were run before the "other kinds of students" in 3.3 were added; those cases are covered by the flow tests below and were checked by hand against live Gemini.

### 4.4 Automated tests: 105, all offline

| Area | What is tested |
|---|---|
| **Step checker** | Sign slips, (a+b)², lost and extra roots, wrong AP formulas, linear pairs, errors carried forward, rewrites that are still correct, different ways of writing the same line, and code-injection attempts. |
| **Knowledge base** | Every counterexample really breaks its wrong rule, and every twin question is solvable. *This caught 4 entries I had written wrongly by hand.* |
| **Full tutoring flows** | Quick student, confused student, answer-beggar, all-correct solution, a tap on a later line that only carries the error forward, and the answer never leaking (including from templates). |
| **Student behaviours** | Defends their work, asks why (without the location being given away), gives up in English, Hinglish and Hindi, repeats the same mistake, unsure but right, "pata nahi" followed by a real attempt. |
| **Language** | Detecting English, Hinglish and Hindi, Auto mode following the student, and switching language mid-session. |
| **Two streams, pictures and report** | The speed-track verdict for a named quick student and the concept-track verdict for a named confused one; the step-chain picture with the suspect region and the broken arrow; the area-model picture on request; the report (answer log, skills, practice set, revision sheet with the student's trap first); doubts answered after the session. |

### 4.5 Bugs the tests caught

All are fixed, each with a regression test.

- The embedding API returned **one** vector for a list of texts, so only **1 of 47** documents was indexed. Texts are now embedded one at a time, counts are asserted, and an incomplete index rebuilds itself.
- A knowledge-base explanation contained one student's exact answer: **1 leak**. Templates are now leak-checked too.
- The answer-begging detector matched "me**ans**", so quick students were treated as beggars and sessions dragged on to 24 turns.
- A "you copied the question wrong" heuristic caused 5 of 8 misdiagnoses. Replacing it with a token-level check raised accuracy from **64% to 86%**.
- The numbers experiment once used x = 4, which happened to be a *true* root, so it proved nothing. It now uses the student's *wrong* value.

---

## 5. Where it still fails

| # | Failure | Example | Why |
|---|---|---|---|
| 1 | **Right maths, wrong question** | Case 14: asked for a sum, computed a term (`a_5 = 15`). | Every line is true, so no line is "broken". The tutor says "incomplete" instead of "you answered a different question". |
| 2 | **The misconception is sometimes misnamed** (3 of 22) | Case 5 retrieved the wrong entry. In case 9 the right entry was 2nd, but Gemini picked "(a+b)²". | 29 entries can't cover every mistake. Similar mistakes look alike once expanded. |
| 3 | **Only algebra can be fully checked** | Geometry, trigonometric identities, proofs. | These have no clean solution set to check each line against. |
| 4 | **Messy handwriting is untested** | Crossed-out lines, rough work in the margin. | Tested on clean pages only. The confirm screen is the safety net. |
| 5 | **Student behaviour is detected by keyword patterns** | Sarcasm, or "I give up" phrased in a new way. | Fast and testable, but brittle with unusual wording. |
| 6 | **The teaching policy is hand-tuned** | The confusion weights and the order of hints. | My judgement, not learned from real students. |
| 7 | **The explanation judge may be too lenient** | A student pastes the rule without understanding it. | The simulated students write cleaner than a stressed 15-year-old, so the evals probably flatter the judge. Teach-back partly protects against this, because its example is new. |
| 8 | **Speed and model availability** | A reply sometimes takes several seconds. | Gemini often returned 503/504 errors under load. A reply in the wrong language costs a second call to translate. A few fixed system messages exist only in Hinglish. |
| 9 | **Prototype infrastructure** | A server restart loses sessions. | Sessions are in memory. The free hosting tier sleeps (about 50 s cold start). No accounts or rate limiting. |
| 10 | **Pictures exist for the most common mistakes only** | (a+b)², (a−b)², ± roots, root signs and AP terms have their own picture. Other mistakes get only the step-chain picture. | Each picture is hand-built and tested, not generated, so the maths in it can be trusted. |
| 11 | **The learning profile lives on one device** | Clearing the browser loses it, and a student can't see it on another phone. | There are no accounts in the prototype. |

---

## 6. What I'd do next

Each fix below matches the failure with the same number in section 5:

| # | Fix |
|---|---|
| 1 | Formalise *what quantity was asked* (sum, term, number of terms) and check the final line answers it. Add a dedicated "you answered a different question" path. |
| 2 | Log every low-confidence diagnosis. Let the LLM draft new misconception entries and have a teacher approve them; the knowledge-base tests keep new entries safe. When the top two candidates are close, ask the student one question to decide between them. |
| 3 | Add a checker per chapter: random-value testing for trigonometric identities, coordinate checks for geometry, and a rubric-based LLM judge plus teacher review for proofs. |
| 4 | Collect a few hundred real notebook photos, measure accuracy line by line, and re-read low-confidence lines from a cropped image. |
| 5 | Add a small LLM classifier for student intent, with the current patterns kept as a fast, tested fallback, and evaluate it on real chat logs. |
| 6 | Log every session and learn the hint order from what actually works, measured by whether the student solves a *new* similar question the next day. |
| 7 | Ask a short numeric follow-up the student must *solve*, not just explain. Calibrate the judge on real student answers labelled by teachers. |
| 8 | Stream replies, write all templates in all three languages, cache translations, and keep a faster fallback model. |
| 9 | Store sessions in a database, add accounts and rate limiting, use an always-on server, and add monitoring. |
| 10 | Add a picture for each misconception family (balance scales for moving terms across =, fraction bars, factor trees), each with a test that the picture's maths is correct. |
| 11 | Store the profile on the server with accounts, so it follows the student across devices and teachers can see their class. |

---

## 7. A one-day build: what a real product would need

This prototype was built in about a day. I spent the time on the core loop (find → explain → test → fix → teach back) and on making it **correct and measurable**, rather than on breadth. If this were a real Seekho product, I would approach it differently:

- **Start with students and teachers, not code.** Watch how Class 10 students actually write in their copies, what they type when stuck, and which mistakes teachers see most. The misconception bank should come from real data, not from my memory of the syllabus.
- **Measure learning, not completion.** The north-star metric would be *next-day transfer*: can the student solve a new, similar question tomorrow without help? Sessions completed or time spent can look good while nothing is learned.
- **Connect it to Seekho's content.** Each misconception could link to a short Seekho video on exactly that idea, shown when the student needs it rather than as a generic lesson.
- **Memory across sessions.** Tomorrow's session would open with a 30-second question on yesterday's mistake. That is spaced repetition, and a reason to come back daily.
- **Cover the full syllabus,** one chapter at a time, each with its own checker and its own tested misconception bank.
- **Voice input and output** in Hindi and Hinglish, for students who find typing maths on a phone hard.
- **A teacher and parent view,** e.g. *"62% of your class squares brackets term by term"*.
- **Safety and privacy for minors:** consent, no photos stored by default, data kept in India, and content checks on every reply.
- **Cost and scale:** a cost per session, cheaper models wherever the maths engine already does the hard work, and caching of common replies.
- **Evaluation in CI:** the build fails if line-finding accuracy drops, any answer leaks, or retrieval gets worse.

---

## 8. Assumptions

The brief left these open, so I made the following calls:

1. **Scope:** CBSE Class 10 algebra (quadratics, arithmetic progressions, linear equations), because every step there can be verified by machine.
2. **"Where thinking broke"** means the *first* mathematically unsound line, plus the misconception most likely behind it.
3. **One question per photo.** The question can be in the photo or typed separately.
4. **The student confirms the transcription** before tutoring starts. One tap is cheaper than tutoring on a misread line.
5. **Language follows the student.** Auto mode starts in English and switches when the student writes in Hinglish or Hindi. The student can also choose a language.
6. **No accounts or saved history.** Sessions live in memory for 6 hours.
7. **Concept notes** are written in my own words and aligned to NCERT chapters, not copied from the textbook.

---

## 9. Run it locally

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

**Tests and evaluations:**

```bash
cd backend
.venv/bin/python -m pytest                                    # 105 tests, offline
.venv/bin/python -m evals.run_evals --scripted-cases 8 --llm-students 5
```

With no API keys, everything runs offline: templates replace Gemini, and Qdrant runs in-process.

**Deploy:** backend on Render (`render.yaml` blueprint; secrets set in the Render dashboard), frontend on Vercel (root directory `frontend`, set `NEXT_PUBLIC_API_URL`), vector database on a Qdrant Cloud free cluster.

<details>
<summary><b>Project structure</b></summary>

```
backend/
  app/checker.py      SymPy step verification: the source of truth (no LLM)
  app/understand.py   photo → transcription → diagnosis (SymPy + Qdrant + Gemini)
  app/rag.py          Qdrant hybrid search, auto-indexing
  app/tutor.py        teaching policy (state machine), student model, answer-leak guard
  app/prompts.py      every prompt in one place
  app/llm.py          Gemini wrapper: model fallback chains, offline mode
  data/               29 misconceptions, 18 concept notes, sample copies
  evals/              22 labelled cases, evaluation harness, reports
  tests/              105 unit and flow tests
frontend/             Next.js: landing page, chat, the student's copy, answer box
docs/screenshots/     images used in this README
```

</details>

<details>
<summary><b>Other design decisions</b></summary>

- **Maths-aware retrieval.** Plain text queries retrieved the wrong misconception for `(x+3)² = 49 → x² + 9 = 49`. Adding SymPy-computed features of what changed between lines fixed it.
- **The question is read twice.** Gemini formalises the question *and* solves it separately. If SymPy's answer disagrees, the app says it isn't sure it understood the question.
- **Guardrails.** Every message is scanned for the answer before the student has earned it. Text from the photo never reaches `eval`, and the maths parser uses a strict allow-list. A corrected line suggested by the LLM is used only after SymPy verifies it.
- **Reliability.** Each Gemini call goes through a fallback chain of models with short timeouts. With no key, the whole app runs on verified templates.
- **Self-healing vector index.** The collection name includes a hash of the knowledge base, so editing a misconception rebuilds the index on startup.
- **Built for Indian students.** English, Hinglish and Hindi; photos compressed on the phone; a maths key row (x², √, ±); large tap targets; dark and light themes.

</details>

<div align="center"><sub>Prototype built for Seekho's AI Intern assignment. Not an official Seekho product.</sub></div>
