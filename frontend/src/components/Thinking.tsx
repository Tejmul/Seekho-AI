"use client";

import { useEffect, useState } from "react";
import { Mark } from "./Logo";

/** A loader that says what is happening, step by step, so a slow network never looks like a frozen app. */
export default function Thinking({ stages, every = 1600 }: { stages: string[]; every?: number }) {
  const [at, setAt] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setAt((i) => Math.min(i + 1, stages.length - 1)), every);
    return () => clearInterval(id);
  }, [stages.length, every]);
  return (
    <div className="msg tutor typing-row" role="status" aria-live="polite" aria-label={stages[at]}>
      <span className="avatar" aria-hidden><Mark size={16} /></span>
      <div className="bubble thinking">
        <ol className="think-steps">
          {stages.slice(0, at + 1).map((s, i) => (
            <li key={s} className={i < at ? "done" : "now"}>
              <span className="think-icon" aria-hidden>{i < at ? "✓" : <span className="think-spin" />}</span>
              {s}{i === at ? "…" : ""}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
