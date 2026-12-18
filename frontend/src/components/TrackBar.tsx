"use client";

import type { Mode } from "@/lib/api";

/** The two streams. A speed slip and a concept gap are different problems, so they get different paths. */
const PATHS = {
  speed: { name: "Speed track", why: "knows the idea, slipped while rushing", steps: ["Find", "Fix", "Finish", "Teach back", "Report"],
    at: { locate: 0, explain: 1, plug: 1, choice: 1, twin: 1, fix: 1, final: 2, teach_back: 3, done: 4 } },
  concept: { name: "Concept track", why: "learn the rule first, then solve", steps: ["Find", "Explain", "Understand", "Fix", "Finish", "Teach back", "Report"],
    at: { locate: 0, explain: 1, plug: 2, choice: 2, twin: 2, fix: 3, final: 4, teach_back: 5, done: 6 } },
} as const;

export default function TrackBar({ track, mode }: { track: "speed" | "concept"; mode: Mode }) {
  const p = PATHS[track] ?? PATHS.concept;
  const at = p.at[mode] ?? 0;
  return (
    <div className={`trackbar t-${track}`} aria-label={`${p.name}: step ${at + 1} of ${p.steps.length}, ${p.steps[at]}`}>
      <span className="track-name"><b>{p.name}</b><span className="hide-sm"> · {p.why}</span></span>
      <ol className="track-steps" aria-hidden>
        {p.steps.map((s, i) => <li key={s} className={i < at ? "done" : i === at ? "now" : ""}>{s}</li>)}
      </ol>
    </div>
  );
}
