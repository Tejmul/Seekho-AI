"use client";

import { useRef, useState } from "react";
import type { PlugResult, PlugWidget, Summary, TutorEvent, UI } from "@/lib/api";
import { pretty } from "@/lib/math";
import { Arrow, Flask, Pencil, Swap, Tap } from "./Icons";

interface Props {
  ui: UI;
  steps: string[];
  busy: boolean;
  onEvent: (ev: TutorEvent, echo?: string) => void;
  onRestart: () => void;
}

const KEYS: [string, string][] = [["x²", "^2"], ["^", "^"], ["√", "sqrt("], ["±", "±"], ["(", "("], [")", ")"], ["=", " = "], ["or", " or "]];

function MathKeys({ onKey }: { onKey: (s: string) => void }) {
  return (
    <div className="keys" aria-label="Maths keys">
      {KEYS.map(([label, ins]) => (
        <button key={label} type="button" className="key" onClick={() => onKey(ins)} aria-label={`Insert ${label}`}>{label}</button>
      ))}
    </div>
  );
}

function Compose({ placeholder, initial = "", maths, submitLabel, onSubmit, busy, multiline }: {
  placeholder: string; initial?: string; maths?: boolean; submitLabel: string; busy: boolean; multiline?: boolean;
  onSubmit: (t: string) => void;
}) {
  const [text, setText] = useState(initial);
  const ref = useRef<HTMLInputElement & HTMLTextAreaElement>(null);
  const insert = (s: string) => {
    const el = ref.current;
    if (!el) return setText((t) => t + s);
    const [a, b] = [el.selectionStart ?? text.length, el.selectionEnd ?? text.length];
    const next = text.slice(0, a) + s + text.slice(b);
    setText(next);
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(a + s.length, a + s.length); });
  };
  const submit = () => { const t = text.trim(); if (t && !busy) { onSubmit(t); setText(""); } };
  return (
    <form className="lab" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      {maths && <MathKeys onKey={insert} />}
      <div className="compose">
        {multiline ? (
          <textarea ref={ref} className="textarea" value={text} placeholder={placeholder} rows={2}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
        ) : (
          <input ref={ref} className={`input${maths ? " handin" : ""}`} value={text} placeholder={placeholder}
            onChange={(e) => setText(e.target.value)} autoComplete="off" autoCapitalize="off" spellCheck={!maths} />
        )}
        <button className="btn send" type="submit" disabled={busy || !text.trim()}><span className="send-label">{submitLabel}</span> <Arrow size={16} /></button>
      </div>
    </form>
  );
}

function PlugLab({ w, result, busy, onPlug }: { w: PlugWidget; result?: PlugResult; busy: boolean; onPlug: (v: Record<string, number>) => void }) {
  const [vals, setVals] = useState<Record<string, string>>(() => Object.fromEntries(Object.entries(w.vars).map(([k, v]) => [k, String(v)])));
  const names = Object.keys(w.vars);
  const ready = names.every((k) => vals[k] !== "" && !Number.isNaN(Number(vals[k])));
  return (
    <div className="lab">
      <div className="lab-sides" aria-live="polite">
        <div className="side"><span className="hand">{pretty(w.left)}</span><span className="val">{result ? result.left : "?"}</span></div>
        <span className={`vs ${result ? (result.same ? "eq" : "ne") : ""}`} aria-label={result ? (result.same ? "equal" : "not equal") : "compare"}>
          {result ? (result.same ? "=" : "≠") : "vs"}
        </span>
        <div className="side"><span className="hand">{pretty(w.right)}</span><span className="val">{result ? result.right : "?"}</span></div>
      </div>
      {names.length > 0 && (
        <div className="vars">
          {names.map((k) => (
            <label key={k} className="var">{k} =
              <input className="input handin" inputMode="decimal" value={vals[k]} aria-label={`value of ${k}`}
                onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />
            </label>
          ))}
        </div>
      )}
      <div className="btn-row">
        <button className="btn" type="button" disabled={busy || !ready}
          onClick={() => onPlug(Object.fromEntries(names.map((k) => [k, Number(vals[k])])))}>
          {result ? "Check again" : "Check"}
        </button>
      </div>
    </div>
  );
}

function SummaryCard({ s, onRestart }: { s: Summary; onRestart: () => void }) {
  const kind: Record<string, string> = { slip: "Careless slip", procedural: "Method mix-up", conceptual: "Wrong rule in the head", misread: "Misread the question" };
  return (
    <div className="summary">
      <span className="badge">{s.found_it_themselves ? "Found it yourself" : "Solved together"}</span>
      <h3>{s.found_it_themselves ? "Sharp eyes. You caught your own mistake." : "Sorted. You fixed it and taught it back."}</h3>
      <dl>
        {s.broken_step && <><dt>Where it broke</dt><dd>Step {s.broken_step}: <span className="hand">{pretty(s.broken_text || "")}</span></dd></>}
        <dt>Type of mistake</dt><dd>{kind[s.error_kind] || s.error_kind}</dd>
        <dt>What it was</dt><dd>{s.misconception}</dd>
        <dt>Answer</dt><dd className="hand">{pretty(s.correct_answer)}</dd>
        <dt>Hints used</dt><dd>{s.scaffolds_used.length ? s.scaffolds_used.join(", ").replaceAll("_", " ") : "none"}</dd>
      </dl>
      <div className="rule">{pretty(s.rule)}</div>
      <div className="btn-row"><button className="btn" type="button" onClick={onRestart}>Try another question</button></div>
    </div>
  );
}

export default function Dock({ ui, steps, busy, onEvent, onRestart }: Props) {
  const idk = (
    <button className="chip" type="button" disabled={busy} onClick={() => onEvent({ type: "idk" }, "Pata nahi")}>
      Pata nahi, hint do
    </button>
  );
  const fixIdx = ui.fix_step ?? ui.highlight ?? null;

  let body: React.ReactNode = null;
  switch (ui.mode) {
    case "locate":
      body = (
        <>
          <p className="dock-label"><Tap /> Which line went wrong? Tap it in your copy, or pick it here</p>
          <div className="quick" role="group" aria-label="Pick a step">
            {steps.map((s, i) => (
              <button key={i} type="button" className="quick-step" disabled={busy}
                onClick={() => onEvent({ type: "tap_step", index: i }, `Step ${i + 1}?`)}>
                <span className="qn">{i + 1}</span><span className="hand">{pretty(s)}</span>
              </button>
            ))}
          </div>
          <div className="btn-row">{idk}</div>
        </>
      );
      break;
    case "explain":
      body = (
        <>
          <p className="dock-label">Explain in your own words. Hindi, English, Hinglish, anything.</p>
          <Compose placeholder="Mujhe lagta hai…" submitLabel="Send" busy={busy} multiline
            onSubmit={(t) => onEvent({ type: "message", text: t }, t)} />
          <div className="btn-row">{idk}</div>
        </>
      );
      break;
    case "plug":
      body = ui.widget ? (
        <>
          <p className="dock-label"><Flask /> Try it with numbers</p>
          <PlugLab w={ui.widget} busy={busy} onPlug={(v) => onEvent({ type: "plug", values: v },
            `Trying ${Object.entries(v).map(([k, x]) => `${k} = ${x}`).join(", ")}`)} />
          <div className="btn-row">{idk}</div>
        </>
      ) : null;
      break;
    case "twin":
      body = (
        <>
          <p className="dock-label">Warm-up question</p>
          <p className="twin-q">{pretty(ui.twin?.question || "")}</p>
          <Compose placeholder="x = …" maths submitLabel="Check" busy={busy}
            onSubmit={(t) => onEvent({ type: "submit_twin", text: t }, t)} />
          <div className="btn-row">{idk}</div>
        </>
      );
      break;
    case "fix":
      body = (
        <>
          {ui.widget && ui.plug_result && <PlugLab w={ui.widget} result={ui.plug_result} busy={busy}
            onPlug={(v) => onEvent({ type: "plug", values: v })} />}
          <p className="dock-label"><Pencil size={18} /> Rewrite step {fixIdx !== null ? fixIdx + 1 : ""} correctly by editing your own line</p>
          {ui.rule && <div className="rule">{pretty(ui.rule)}</div>}
          <Compose key={`fix-${fixIdx}`} placeholder="Corrected step" initial={fixIdx !== null ? steps[fixIdx] ?? "" : ""} maths
            submitLabel="Check" busy={busy} onSubmit={(t) => onEvent({ type: "submit_fix", text: t }, t)} />
          <div className="btn-row">{idk}</div>
        </>
      );
      break;
    case "final":
      body = (
        <>
          <p className="dock-label">Now finish it. Write the next step or your final answer.</p>
          {ui.rule && <div className="rule">{pretty(ui.rule)}</div>}
          <Compose placeholder="x = … or x = …" maths submitLabel="Check" busy={busy}
            onSubmit={(t) => onEvent({ type: "submit_final", text: t }, t)} />
          <div className="btn-row">{idk}</div>
        </>
      );
      break;
    case "teach_back":
      body = (
        <>
          <p className="dock-label"><Swap size={18} /> Roles flipped. Bhaiya is the student now. Is he right?</p>
          {ui.claim && <div className="card-claim">{pretty(ui.claim)}</div>}
          <Compose placeholder="Nahi bhaiya, kyunki…" submitLabel="Correct him" busy={busy} multiline
            onSubmit={(t) => onEvent({ type: "message", text: t }, t)} />
        </>
      );
      break;
    case "done":
      body = ui.summary ? <SummaryCard s={ui.summary} onRestart={onRestart} /> : null;
      break;
  }
  return (
    <div className="dock">
      <div className="dock-inner composer" aria-busy={busy}>{body}</div>
    </div>
  );
}
