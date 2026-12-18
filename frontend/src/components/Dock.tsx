"use client";

import { useRef, useState } from "react";
import type { PlugResult, PlugWidget, Summary, TutorEvent, UI } from "@/lib/api";
import type { Strings } from "@/lib/lang";
import { pretty, prettyEdit } from "@/lib/math";
import { Arrow, Flask, Image, Pencil, Swap, Tap } from "./Icons";

interface Props {
  ui: UI;
  steps: string[];
  busy: boolean;
  t: Strings;
  onEvent: (ev: TutorEvent, echo?: string) => void;
  onRestart: () => void;
  onReport: () => void;
}

const KEYS: [string, string][] = [["x²", "²"], ["^", "^"], ["√", "√"], ["±", "±"], ["(", "("], [")", ")"], ["=", " = "], ["or", " or "]];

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
    <form className="compose-form" onSubmit={(e) => { e.preventDefault(); submit(); }}>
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
      {maths && <MathKeys onKey={insert} />}
    </form>
  );
}

function PlugLab({ w, result, busy, onPlug }: { w: PlugWidget; result?: PlugResult; busy: boolean; onPlug: (v: Record<string, number>) => void }) {
  const [vals, setVals] = useState<Record<string, string>>(() =>
    Object.fromEntries(Object.entries({ ...w.vars, ...result?.values }).map(([k, v]) => [k, String(v)])));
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
      <div className="vars">
        {names.map((k) => (
          <label key={k} className="var">{k} =
            <input className="input handin" inputMode="decimal" value={vals[k]} aria-label={`value of ${k}`}
              onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />
          </label>
        ))}
        <button className="btn" type="button" disabled={busy || !ready}
          onClick={() => onPlug(Object.fromEntries(names.map((k) => [k, Number(vals[k])])))}>
          {result ? "Try again" : "Calculate"}
        </button>
      </div>
    </div>
  );
}

/** The result of the student's own experiment, kept in view while they fix the line. */
function Evidence({ w, r, label }: { w: PlugWidget; r: PlugResult; label: string }) {
  const vals = Object.entries(r.values).map(([k, v]) => `${k} = ${v}`).join(", ");
  return (
    <div className="evidence" aria-label={`Your test with ${vals}: ${r.same ? "both sides are equal" : "the two sides differ"}`}>
      {vals && <span className="ev-when">{label} · {vals}</span>}
      <span className="ev-eq">
        <span><span className="ev-expr">{pretty(w.left)}</span> = <b>{r.left}</b></span>
        <span className={`ev-op ${r.same ? "eq" : "ne"}`} aria-hidden>{r.same ? "=" : "≠"}</span>
        <span><span className="ev-expr">{pretty(w.right)}</span> = <b>{r.right}</b></span>
      </span>
    </div>
  );
}

function SummaryCard({ s, onRestart, onReport }: { s: Summary; onRestart: () => void; onReport: () => void }) {
  const kind: Record<string, string> = { slip: "Careless slip", procedural: "Method mix-up", conceptual: "Wrong rule in the head", misread: "Misread the question" };
  return (
    <div className="summary">
      <span className="badge">{s.found_it_themselves ? "Found it yourself" : "Solved together"}</span>
      <h3>{s.found_it_themselves ? "Sharp eyes. You caught your own mistake." : "Sorted. You fixed it and taught it back."}</h3>
      <dl>
        {s.broken_step && <><dt>Where it broke</dt><dd>Step {s.broken_step}: <span className="hand">{pretty(s.broken_text || "")}</span></dd></>}
        <dt>Type of mistake</dt><dd>{kind[s.error_kind] || s.error_kind}</dd>
        <dt>What it was</dt><dd>{s.misconception}</dd>
        {s.believed && <><dt>You believed</dt><dd><span className="hand struck">{pretty(s.believed)}</span></dd></>}
        <dt>Answer</dt><dd className="hand">{pretty(s.correct_answer)}</dd>
        <dt>Hints used</dt><dd>{s.scaffolds_used.length ? s.scaffolds_used.join(", ").replaceAll("_", " ") : "none"}</dd>
      </dl>
      <div className="rule">{pretty(s.rule)}</div>
      {s.practice && <p className="practice"><b>Practice tomorrow</b> {pretty(s.practice)}</p>}
      <div className="btn-row">
        {s.report && <button className="btn" type="button" onClick={onReport}>See my full report</button>}
        <button className={s.report ? "btn ghost" : "btn"} type="button" onClick={onRestart}>Try another question</button>
      </div>
    </div>
  );
}

export default function Dock({ ui, steps, busy, t, onEvent, onRestart, onReport }: Props) {
  const fixIdx = ui.fix_step ?? ui.highlight ?? null;
  // Tap-only modes still need a way to talk: a student who is lost must be able to say so.
  const [askIn, setAskIn] = useState<string | null>(null);
  const tapOnly = ui.mode === "locate" || ui.mode === "plug" || ui.mode === "choice";

  // Every mode is the same shape: a one-line instruction (with the hint button beside it) and one control.
  let label: React.ReactNode = null;
  let hint = true;
  let content: React.ReactNode = null;
  switch (ui.mode) {
    case "locate":
      label = <><Tap /> {t.locate}</>;
      content = (
        <div className="quick" role="group" aria-label="Pick a step">
          {steps.map((s, i) => (
            <button key={i} type="button" className="quick-step" disabled={busy}
              onClick={() => onEvent({ type: "tap_step", index: i }, t.stepEcho(i + 1))}>
              <span className="qn">{i + 1}</span><span className="hand">{pretty(s)}</span>
            </button>
          ))}
        </div>
      );
      break;
    case "explain":
      label = t.explain;
      content = <Compose placeholder={t.explainPh} submitLabel={t.send} busy={busy} multiline
        onSubmit={(t) => onEvent({ type: "message", text: t }, t)} />;
      break;
    case "plug":
      if (!ui.widget) break;
      label = <><Flask /> {t.plug}</>;
      content = <PlugLab w={ui.widget} result={ui.plug_result} busy={busy} onPlug={(v) => onEvent({ type: "plug", values: v },
        t.trying(Object.entries(v).map(([k, x]) => `${k} = ${x}`).join(", ")))} />;
      break;
    case "choice":
      label = t.choice;
      content = (
        <div className="choices" role="group" aria-label={t.choice}>
          {(ui.options || []).map((o) => (
            <button key={o.id} type="button" className="choice" disabled={busy}
              onClick={() => onEvent({ type: "choose", option: o.id }, t.picked(pretty(o.text)))}>
              <span className="choice-id" aria-hidden>{o.id.toUpperCase()}</span><span className="hand">{pretty(o.text)}</span>
            </button>
          ))}
        </div>
      );
      break;
    case "twin":
      label = t.twin;
      content = (
        <>
          <p className="twin-q">{pretty(ui.twin?.question || "")}</p>
          <Compose placeholder="x = …" maths submitLabel={t.check} busy={busy}
            onSubmit={(t) => onEvent({ type: "submit_twin", text: t }, t)} />
        </>
      );
      break;
    case "fix":
      label = <><Pencil size={16} /> {t.fix(fixIdx !== null ? String(fixIdx + 1) : "")}</>;
      content = (
        <>
          {ui.widget && ui.plug_result && <Evidence w={ui.widget} r={ui.plug_result} label={t.testWith} />}
          {ui.rule && <div className="rule">{pretty(ui.rule)}</div>}
          <Compose key={`fix-${fixIdx}`} placeholder="Corrected step" initial={fixIdx !== null ? prettyEdit(steps[fixIdx] ?? "") : ""} maths
            submitLabel={t.check} busy={busy} onSubmit={(t) => onEvent({ type: "submit_fix", text: t }, t)} />
        </>
      );
      break;
    case "final":
      label = t.final;
      content = (
        <>
          {ui.rule && <div className="rule">{pretty(ui.rule)}</div>}
          <Compose placeholder="x = … or x = …" maths submitLabel={t.check} busy={busy}
            onSubmit={(t) => onEvent({ type: "submit_final", text: t }, t)} />
        </>
      );
      break;
    case "teach_back":
      hint = false;
      label = <><Swap size={16} /> {t.teach}</>;
      content = (
        <>
          {ui.claim && <div className="card-claim">{pretty(ui.claim)}</div>}
          <Compose placeholder={t.teachPh} submitLabel={t.correctHim} busy={busy} multiline
            onSubmit={(t) => onEvent({ type: "message", text: t }, t)} />
        </>
      );
      break;
    case "done":
      content = ui.summary ? (
        <>
          <SummaryCard s={ui.summary} onRestart={onRestart} onReport={onReport} />
          <Compose placeholder={t.doubtPh} submitLabel={t.send} busy={busy} multiline
            onSubmit={(x) => onEvent({ type: "message", text: x }, x)} />
        </>
      ) : null;
      break;
  }
  if (!content) return null;
  return (
    <div className="dock">
      <div className="dock-card" aria-busy={busy}>
        {label && (
          <div className="dock-head">
            <p className="dock-label">{label}</p>
            <span className="dock-chips">
              {ui.visual_available && (
                <button className="chip hint-chip pic-chip" type="button" disabled={busy} onClick={() => onEvent({ type: "visual" }, t.pictureEcho)}>
                  <Image size={14} /> {t.picture}
                </button>
              )}
              {hint && (
                <button className="chip hint-chip" type="button" disabled={busy} onClick={() => onEvent({ type: "idk" }, t.hintEcho)}>
                  {t.hint}
                </button>
              )}
            </span>
          </div>
        )}
        {content}
        {tapOnly && (askIn === ui.mode ? (
          <div className="ask-row">
            <Compose placeholder={t.askPh} submitLabel={t.send} busy={busy}
              onSubmit={(x) => { setAskIn(null); onEvent({ type: "message", text: x }, x); }} />
          </div>
        ) : (
          <button type="button" className="ask-link" disabled={busy} onClick={() => setAskIn(ui.mode)}>
            <Pencil size={14} /> {t.askDoubt}
          </button>
        ))}
      </div>
    </div>
  );
}
