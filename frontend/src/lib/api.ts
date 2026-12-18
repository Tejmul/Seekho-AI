export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export type StepState = "unknown" | "ok" | "wrong" | "carried" | "fixed";
export type Mode = "locate" | "explain" | "plug" | "twin" | "fix" | "final" | "teach_back" | "done" | "choice";

export interface ProblemSpec { equations: string[]; unknowns: string[]; target: string[] }

export interface ReadResult {
  question: string;
  chapter: string;
  steps: string[];
  raw_steps?: string[];
  problem: ProblemSpec;
  formalisation_consistent?: boolean | null;
  solvable?: boolean;
  legibility?: string;
}

export interface Example extends ReadResult { id: string; label: string; tag?: string }

export interface PlugWidget {
  left: string; right: string; vars: Record<string, number>; prompt: string;
  expect: "differ" | "equal"; source: string;
}
export interface PlugResult { left: string; right: string; values: Record<string, number>; same: boolean }

export type Visual =
  | { kind: "chain"; lines: string[]; marks: ("ok" | "bad" | "carried" | "?" | "")[]; first_line_no: number; label: string; mode: "region" | "reveal" }
  | { kind: "area"; a: string; b: string; sign: "+" | "-"; caption: string }
  | { kind: "pm"; k: number; root: number; caption: string }
  | { kind: "zero"; factor: string; good: number; bad: number; caption: string }
  | { kind: "jumps"; a: number; d: number; terms: number[]; caption: string };

export type Verdict = "correct" | "partial" | "wrong" | "help" | "question" | "tried";
export interface Answer { stage: string; what: string; verdict: Verdict }
export interface Skill { skill: string; level: "strong" | "developing" | "weak"; evidence: string }

export interface Report {
  name?: string;
  question?: string;
  steps?: string[];
  track?: "speed" | "concept";
  /** The correct final answer (the session is over, so it may be shown). */
  answer?: string;
  /** The student's own corrected version of the broken line. */
  corrected?: string;
  /** Plain explanation of this student's mistake, written for their exact lines. */
  explain?: { what_happened: string; why_wrong: string; remember: string };
  coach: { type: "speed" | "concept" | "reading"; headline: string; advice: string[]; lagging: string[] };
  resources: { title: string; text: string; kind: "note" | "book"; url?: string }[];
  misconception: { title: string; believed: string; rule: string; why: string; kind: string;
    where: { line: number; text: string; before: string | null } | null };
  responses: Answer[];
  tally: Record<"correct" | "partial" | "wrong" | "help" | "question", number>;
  skills: Skill[];
  upskill: string[];
  grind: { question: string; why: string }[];
  revision: {
    chapter: string;
    formulas: { name: string; formula: string }[];
    patterns: string[];
    notes: { title: string; text: string }[];
    traps: { title: string; wrong: string; right: string; yours: boolean }[];
  };
}

export interface Summary {
  broken_step: number | null; broken_text: string | null; error_kind: string; misconception: string;
  rule: string; correct_answer: string; found_it_themselves: boolean; scaffolds_used: string[];
  teach_back_mastered: boolean; peak_confusion: number; student_turns: number; profile: string;
  /** The rule that was in their head, e.g. "(a+b)^2 = a^2 + b^2". */
  believed?: string | null;
  /** One thing to practise tomorrow, for anyone who needed help. */
  practice?: string | null;
  chapter?: string;
  misconception_id?: string;
  report?: Report;
}

export interface UI {
  mode: Mode;
  step_states: StepState[];
  highlight: number | null;
  region?: [number, number];
  widget?: PlugWidget;
  plug_result?: PlugResult;
  twin?: { question: string };
  fix_step?: number | null;
  claim?: string;
  rule?: string;
  options?: { id: string; text: string }[];
  /** A picture explanation exists for this mistake and hasn't been shown yet. */
  visual_available?: boolean;
  summary?: Summary;
}

export interface TutorState {
  stage: string; track?: "speed" | "concept"; confusion: number; peak_confusion: number; hint_level: number;
  scaffolds_used: string[]; path: string[]; attempts: Record<string, number>;
  diagnosis: {
    first_wrong_step: number | null; status: string; reason: string; error_kind: string;
    misconception: string; misconception_title: string; student_thinking: string;
    retrieved: { id: string; score: number }[];
    verdicts: { step: number; status: string; reason: string; follows_from_previous: boolean | null }[];
    correct_answer: string;
  };
}

export interface TurnResponse {
  session_id: string;
  messages: { role: "tutor"; text: string; visual?: Visual }[];
  ui: UI;
  /** The language Bhaiya is speaking now (resolved from "auto" if needed). */
  lang?: "en" | "hinglish" | "hi";
  /** Set when the student switched language: the new message replaces the last one. */
  replace_last?: boolean;
  state: TutorState;
  plug_result?: PlugResult;
}

export interface TutorEvent { type: string; text?: string; index?: number; values?: Record<string, number>; option?: string; lang?: string }

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, init);
  } catch {
    throw new Error("Can't reach the tutor server. Check your internet and try again.");
  }
  if (!res.ok) {
    let detail = `Something went wrong (${res.status}).`;
    try { detail = (await res.json()).detail || detail; } catch { /* keep default */ }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

export const api = {
  examples: () => call<Example[]>("/api/examples"),
  readPhoto: (file: Blob, question: string) => {
    const fd = new FormData();
    fd.append("image", file, "photo.jpg");
    fd.append("question", question);
    return call<ReadResult>("/api/read", { method: "POST", body: fd });
  },
  readText: (question: string, steps: string[]) => call<ReadResult>("/api/read_text", json({ question, steps })),
  start: (r: ReadResult, lang: string, name = "") =>
    call<TurnResponse>("/api/session", json({ question: r.question, chapter: r.chapter, steps: r.steps, problem: r.problem, lang, name })),
  send: (sid: string, ev: TutorEvent) => call<TurnResponse>(`/api/session/${sid}/event`, json(ev)),
};

/** Shrink phone photos before upload: faster on slow networks, cheaper to process. */
export async function compressImage(file: File, maxSide = 1600): Promise<Blob> {
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bmp.width * scale);
    canvas.height = Math.round(bmp.height * scale);
    canvas.getContext("2d")!.drawImage(bmp, 0, 0, canvas.width, canvas.height);
    return await new Promise((resolve) => canvas.toBlob((b) => resolve(b || file), "image/jpeg", 0.85));
  } catch {
    return file;
  }
}
