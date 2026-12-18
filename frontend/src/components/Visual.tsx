"use client";

import type { Visual as V } from "@/lib/api";
import { pretty } from "@/lib/math";

/** Pictures, not paragraphs. Every picture is built from verified data sent by the tutor. */
export default function Visual({ v }: { v: V }) {
  switch (v.kind) {
    case "chain": return <Chain v={v} />;
    case "area": return <Area v={v} />;
    case "pm": return <PlusMinus v={v} />;
    case "zero": return <Zero v={v} />;
    case "jumps": return <Jumps v={v} />;
    default: return null;
  }
}

/** The student's working as lines joined by arrows: ticks, then the cross where it broke. */
function Chain({ v }: { v: Extract<V, { kind: "chain" }> }) {
  const tag = (m: string) =>
    m === "ok" ? "✓ correct" : m === "bad" ? `✗ ${v.label}` : m === "carried" ? "follows, but carries the mistake" : m === "?" ? "check this step" : "";
  return (
    <figure className="vis vis-chain" aria-label={v.mode === "reveal" ? "Your working, with the broken step marked" : "Your working, with the steps to check"}>
      <figcaption className="vis-title">{v.mode === "reveal" ? "Your working, step by step" : "Look between these steps"}</figcaption>
      <ol className="chain">
        {v.lines.map((line, i) => {
          const into = i > 0 ? v.marks[i - 1] : "";
          const state = into === "bad" ? "bad" : into === "carried" ? "carried" : into === "?" ? "suspect" : into === "ok" ? "ok" : "";
          const no = v.first_line_no + i;
          return (
            <li key={i} className="chain-item">
              {i > 0 && (
                <div className={`chain-arrow m-${into || "none"}`} aria-hidden={!into}>
                  <span className="chain-shaft" />
                  {into && <span className="chain-tag">{tag(into)}</span>}
                </div>
              )}
              <div className={`chain-line ${state}`}>
                <span className="chain-no">{no > 0 ? no : "Q"}</span>
                <span className="hand">{pretty(line)}</span>
                {state === "bad" && <span className="chain-flag">Here is the mistake</span>}
              </div>
            </li>
          );
        })}
      </ol>
    </figure>
  );
}

const isNum = (s: string) => /^-?\d+(\.\d+)?$/.test(s);

/** (a + b)² as a square cut into four pieces: the two the student kept, and the two they dropped. */
function Area({ v }: { v: Extract<V, { kind: "area" }> }) {
  const { a, b, sign } = v;
  const sq = (t: string) => (isNum(t) ? String(Number(t) ** 2) : `${t}²`);
  const ab = isNum(b) && !isNum(a) ? `${b}${a}` : isNum(a) && !isNum(b) ? `${a}${b}` : `${a}${b}`;
  const s = sign === "-" ? "−" : "+";
  const A = 150, B = 62, P = 28; // big side, small side, padding for labels
  return (
    <figure className="vis vis-area">
      <figcaption className="vis-title">Why ({a} {s} {b})² has four pieces</figcaption>
      <div className="area-row">
        <svg viewBox={`0 0 ${A + B + P + 8} ${A + B + P + 8}`} role="img"
          aria-label={`A square of side ${a} ${s} ${b}, split into ${sq(a)}, ${ab}, ${ab} and ${sq(b)}`}>
          {/* side labels */}
          <text x={P + A / 2} y={18} className="area-side">{a}</text>
          <text x={P + A + B / 2} y={18} className="area-side">{b}</text>
          <text x={12} y={P + A / 2} className="area-side">{a}</text>
          <text x={12} y={P + A + B / 2} className="area-side">{b}</text>
          <rect x={P} y={P} width={A} height={A} className="cell kept" />
          <rect x={P + A} y={P} width={B} height={A} className="cell missed" />
          <rect x={P} y={P + A} width={A} height={B} className="cell missed" />
          <rect x={P + A} y={P + A} width={B} height={B} className="cell kept" />
          <text x={P + A / 2} y={P + A / 2} className="cell-label">{sq(a)}</text>
          <text x={P + A + B / 2} y={P + A / 2} className="cell-label miss">{sign === "-" ? "−" : ""}{ab}</text>
          <text x={P + A / 2} y={P + A + B / 2} className="cell-label miss">{sign === "-" ? "−" : ""}{ab}</text>
          <text x={P + A + B / 2} y={P + A + B / 2} className="cell-label">{sq(b)}</text>
        </svg>
        <div className="area-legend">
          <p><span className="sw kept" /> You kept these: <b className="hand">{sq(a)}</b> and <b className="hand">{sq(b)}</b></p>
          <p><span className="sw missed" /> You dropped these: <b className="hand">{ab}</b> and <b className="hand">{ab}</b></p>
          <p className="area-eq hand">({a} {s} {b})² = {sq(a)} {s} {ab} {s} {ab} + {sq(b)}</p>
        </div>
      </div>
      <p className="vis-cap">{v.caption}</p>
    </figure>
  );
}

/** Two numbers square to k: a number line with both of them marked. */
function PlusMinus({ v }: { v: Extract<V, { kind: "pm" }> }) {
  const r = v.root, span = r + 1, W = 300, x = (n: number) => 20 + ((n + span) / (2 * span)) * (W - 40);
  const ticks = Array.from({ length: 2 * span + 1 }, (_, i) => i - span);
  return (
    <figure className="vis vis-pm">
      <figcaption className="vis-title">Which numbers square to {v.k}?</figcaption>
      <svg viewBox={`0 0 ${W} 110`} role="img" aria-label={`Number line: both ${r} and minus ${r} square to ${v.k}`}>
        <line x1={10} y1={70} x2={W - 10} y2={70} className="nl-axis" />
        {ticks.map((n) => (
          <g key={n}><line x1={x(n)} y1={64} x2={x(n)} y2={76} className="nl-tick" /><text x={x(n)} y={95} className="nl-num">{n}</text></g>
        ))}
        {[-r, r].map((n) => (
          <g key={n}>
            <circle cx={x(n)} cy={70} r={7} className="nl-dot" />
            <text x={x(n)} y={44} className="nl-lab">{n < 0 ? `(${n})² = ${v.k}` : `${n}² = ${v.k}`}</text>
          </g>
        ))}
        <circle cx={x(0)} cy={70} r={3} className="nl-zero" />
      </svg>
      <p className="vis-cap">{v.caption}</p>
    </figure>
  );
}

/** Put numbers into a factor: the one that makes it zero is the root. */
function Zero({ v }: { v: Extract<V, { kind: "zero" }> }) {
  const val = (n: number) => n - v.good;
  return (
    <figure className="vis vis-zero">
      <figcaption className="vis-title">When is {pretty(v.factor)} equal to 0?</figcaption>
      <div className="zero-rows">
        {[v.good, v.bad].map((n) => (
          <div key={n} className={`zero-row ${val(n) === 0 ? "yes" : "no"}`}>
            <span className="hand">x = {n}</span><span className="zero-arrow">→</span>
            <span className="hand">{n} − {v.good} = {val(n)}</span>
            <span className="zero-res">{val(n) === 0 ? "✓ zero" : "✗ not zero"}</span>
          </div>
        ))}
      </div>
      <p className="vis-cap">{v.caption}</p>
    </figure>
  );
}

/** An AP as jumps of d: term 4 is 3 jumps from term 1. */
function Jumps({ v }: { v: Extract<V, { kind: "jumps" }> }) {
  const W = 330, gap = (W - 60) / 3, x = (i: number) => 30 + i * gap;
  return (
    <figure className="vis vis-jumps">
      <figcaption className="vis-title">Counting the jumps</figcaption>
      <svg viewBox={`0 0 ${W} 120`} role="img" aria-label={`Terms ${v.terms.join(", ")}: three jumps of ${v.d} from term 1 to term 4`}>
        {v.terms.map((t, i) => (
          <g key={i}>
            {i > 0 && (
              <>
                <path d={`M ${x(i - 1) + 10} 58 Q ${(x(i - 1) + x(i)) / 2} 18 ${x(i) - 10} 58`} className="jump" markerEnd="url(#ah)" />
                <text x={(x(i - 1) + x(i)) / 2} y={26} className="jump-lab">{v.d > 0 ? `+${v.d}` : v.d}</text>
              </>
            )}
            <rect x={x(i) - 22} y={60} width={44} height={30} rx={8} className="term" />
            <text x={x(i)} y={80} className="term-val">{t}</text>
            <text x={x(i)} y={110} className="term-no">term {i + 1}</text>
          </g>
        ))}
        <defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" className="jump-head" /></marker></defs>
      </svg>
      <p className="vis-cap">{v.caption}</p>
    </figure>
  );
}
