"use client";

import { useEffect, useState } from "react";
import { Mark } from "./Logo";

/** A loader that says what is happening, step by step, so a slow network never looks like a frozen app. */
export default function Thinking({ stages, every = 1600, delay = 500 }: { stages: string[]; every?: number; delay?: number }) {
  const [at, setAt] = useState(0);
  // Only for a request that is actually taking time: a quick reply never flashes a loader.
  const [shown, setShown] = useState(delay <= 0);
  useEffect(() => {
    const show = setTimeout(() => setShown(true), delay);
    const id = setInterval(() => setAt((i) => Math.min(i + 1, stages.length - 1)), every);
    return () => { clearTimeout(show); clearInterval(id); };
  }, [stages.length, every, delay]);
  if (!shown) return null;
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
