"use client";

import type { TutorState } from "@/lib/api";

/** What the tutor knows but the student doesn't see. Built for the demo and for debugging. */
export default function BehindScenes({ state }: { state: TutorState }) {
  const d = state.diagnosis;
  return (
    <aside className="bts" aria-label="Behind the scenes">
      <h4>SymPy step check</h4>
      <ul>
        {d.verdicts.map((v) => (
          <li key={v.step}>
            <span className={v.status === "ok" ? "ok" : v.status === "wrong" ? "bad" : "muted"}>
              {v.status === "ok" ? "✓" : v.status === "wrong" ? "✗" : "?"} step {v.step}
            </span>{" "}
            <span className="muted">{v.reason}{v.follows_from_previous ? " · follows from previous" : ""}</span>
          </li>
        ))}
      </ul>
      <h4>Diagnosis</h4>
      <div>first wrong step: <span className="bad">{d.first_wrong_step ?? "—"}</span> · type: {d.error_kind}</div>
      <div>misconception: {d.misconception} <span className="muted">({d.misconception_title})</span></div>
      {d.student_thinking && <div className="muted">thinking: {d.student_thinking}</div>}
      <div className="muted">hidden answer: {d.correct_answer}</div>
      <h4>Qdrant hybrid retrieval (dense + BM25, DBSF fusion)</h4>
      <div>{(d.retrieved || []).map((r) => `${r.id} (${r.score})`).join(" · ") || "—"}</div>
      <h4>Student model</h4>
      <div>confusion {state.confusion.toFixed(2)} / 3 · peak {state.peak_confusion.toFixed(2)}</div>
      <div className="meter" aria-hidden><i style={{ width: `${(state.confusion / 3) * 100}%` }} /></div>
      <div>stage: {state.stage} · hint level {state.hint_level}</div>
      <div>scaffolds: {state.scaffolds_used.join(" → ") || "—"}</div>
      <div className="muted">path: {state.path.join(" → ")}</div>
    </aside>
  );
}
