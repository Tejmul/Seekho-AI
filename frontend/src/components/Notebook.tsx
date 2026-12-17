"use client";

import { useId } from "react";
import type { StepState } from "@/lib/api";
import { pretty } from "@/lib/math";
import { Tap } from "./Icons";

interface Props {
  question: string;
  steps: string[];
  states?: StepState[];
  highlight?: number | null;
  region?: [number, number] | null;
  tappable?: boolean;
  onTap?: (i: number) => void;
  chapter?: string;
}

const CHAPTER: Record<string, string> = { quadratics: "Quadratic equations", ap: "Arithmetic progressions", linear: "Linear equations" };

function Tick() {
  return (
    <svg width="22" height="18" viewBox="0 0 26 22" aria-hidden>
      <path d="M2 12 L9 19 L24 2" stroke="var(--ok)" strokeWidth="3.2" />
    </svg>
  );
}

function Cross() {
  return (
    <svg width="18" height="18" viewBox="0 0 22 22" aria-hidden>
      <path d="M3 3 L19 19 M19 3 L3 19" stroke="var(--bad)" strokeWidth="3" />
    </svg>
  );
}

/** A loose, hand-drawn loop around the broken line, in the brand gradient. */
function PenCircle() {
  const id = useId();
  return (
    <svg className="circle" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#FF4FB0" />
          <stop offset="1" stopColor="#9D3BFF" />
        </linearGradient>
      </defs>
      <path d="M8 22 C 6 8, 40 3, 70 5 C 96 7, 99 22, 88 31 C 74 40, 24 39, 9 30 C 2 25, 6 17, 14 12"
        stroke={`url(#${id})`} strokeWidth="2.2" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export default function Notebook({ question, steps, states, highlight, region, tappable, onTap, chapter }: Props) {
  return (
    <section className="copy" aria-label="Your working">
      <header className="copy-head">
        <span className="copy-title">Your copy</span>
        <span className="tag">{CHAPTER[chapter || ""] || "Class 10 maths"}</span>
      </header>
      {tappable && <p className="copy-hint"><Tap /> Tap the line where you think it went wrong</p>}
      <div className="page">
        <p className="question">Q. {pretty(question)}</p>
        <ol className={`lines${tappable ? " tappable" : ""}`}>
          {steps.map((s, i) => {
            const st = states?.[i] ?? "unknown";
            const inRegion = region && i >= region[0] && i <= region[1] && st === "unknown";
            const isWrong = st === "wrong" || st === "fixed" || highlight === i;
            const cls = ["line", isWrong ? "wrong" : "", st === "fixed" ? "fixed" : "", st === "carried" ? "dim" : "", inRegion ? "region" : ""].join(" ");
            const label = `Step ${i + 1}: ${pretty(s)}${st === "ok" ? " (checked: correct)" : isWrong ? " (this is where it broke)" : ""}`;
            return (
              <li key={i} className={cls}>
                <span className="line-no" aria-hidden>{i + 1}</span>
                <span className="mark" aria-hidden>
                  {st === "ok" && <Tick />}
                  {isWrong && st !== "fixed" && <Cross />}
                  {st === "fixed" && <Tick />}
                </span>
                <button type="button" className="line-btn" aria-label={label} disabled={!tappable} onClick={() => tappable && onTap?.(i)}>
                  {isWrong && <PenCircle />}
                  <span>{pretty(s)}</span>
                </button>
                {st === "carried" && <span className="carried-note">follows from above</span>}
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
