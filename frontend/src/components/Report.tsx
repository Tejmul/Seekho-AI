"use client";

import { useEffect } from "react";
import type { Report as R, Summary, Verdict } from "@/lib/api";
import { pretty } from "@/lib/math";
import { Close } from "./Icons";

export function Sheet({ title, sub, onClose, children }: { title: string; sub?: string; onClose: () => void; children: React.ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  }, [onClose]);
  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <section className="sheet" role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <header className="sheet-head">
          <div><h2>{title}</h2>{sub && <p className="sheet-sub">{sub}</p>}</div>
          <button className="chip-btn icon-only" onClick={onClose} aria-label="Close"><Close /></button>
        </header>
        <div className="sheet-body">{children}</div>
      </section>
    </div>
  );
}

const V: Record<Verdict, { icon: string; label: string }> = {
  correct: { icon: "✓", label: "Right" }, partial: { icon: "~", label: "Partly right" }, wrong: { icon: "✗", label: "Not yet" },
  help: { icon: "?", label: "Asked for help" }, question: { icon: "…", label: "Asked a question" }, tried: { icon: "→", label: "Tried it" },
};
const LEVEL = { strong: 3, developing: 2, weak: 1 } as const;
const KIND: Record<string, string> = { slip: "Careless slip", procedural: "Method mix-up", conceptual: "Wrong rule in the head", misread: "Misread the question" };

export default function Report({ s, question, name, onClose }: { s: Summary; question: string; name: string; onClose: () => void }) {
  const r: R | undefined = s.report;
  if (!r) return null;
  const m = r.misconception;
  const answered = r.tally.correct + r.tally.partial + r.tally.wrong;
  return (
    <Sheet title={name ? `${name}'s report` : "Your session report"} sub={pretty(question)} onClose={onClose}>
      <div className="coach">
        <h3>{r.coach.headline}</h3>
        <ul className="res-list">{r.coach.advice.map((a) => <li key={a}>{pretty(a)}</li>)}</ul>
      </div>
      <div className="rep-score" style={{ marginTop: 14 }}>
        <div><b>{r.tally.correct}</b><span>right</span></div>
        <div><b>{r.tally.partial}</b><span>partly right</span></div>
        <div><b>{r.tally.wrong}</b><span>not yet</span></div>
        <div><b>{r.tally.help}</b><span>asked for help</span></div>
        <div><b>{answered ? Math.round((100 * r.tally.correct) / answered) : 0}%</b><span>answers right</span></div>
      </div>

      <section className="rep-sec">
        <h3>1 · Where your thinking broke</h3>
        {m.where && (
          <div className="rep-where">
            {m.where.before && <div className="rep-line ok"><span className="hand">{pretty(m.where.before)}</span></div>}
            <div className="rep-arrow">↓ <em>{KIND[m.kind] || m.kind}</em></div>
            <div className="rep-line bad"><span className="chain-no">{m.where.line}</span><span className="hand">{pretty(m.where.text)}</span><span className="chain-flag">Here is the mistake</span></div>
          </div>
        )}
        <dl className="rep-dl">
          <dt>The misconception</dt><dd>{m.title}</dd>
          <dt>You believed</dt><dd><span className="hand struck">{pretty(m.believed)}</span></dd>
          <dt>The true rule</dt><dd className="hand">{pretty(m.rule)}</dd>
          <dt>Why it happens</dt><dd>{m.why}</dd>
        </dl>
      </section>

      <section className="rep-sec">
        <h3>2 · How you answered</h3>
        <ol className="rep-timeline">
          {r.responses.map((x, i) => (
            <li key={i} className={`v-${x.verdict}`}>
              <span className="rep-dot" aria-hidden>{V[x.verdict].icon}</span>
              <span className="rep-what">{x.what}</span>
              <span className="rep-verdict">{V[x.verdict].label}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className="rep-sec">
        <h3>3 · Your skills from this session</h3>
        <ul className="rep-skills">
          {r.skills.map((k) => (
            <li key={k.skill}>
              <div className="sk-top"><span>{k.skill}</span><span className={`sk-lvl ${k.level}`}>{k.level}</span></div>
              <div className="sk-bar" aria-hidden>{[1, 2, 3].map((n) => <span key={n} className={n <= LEVEL[k.level] ? `on ${k.level}` : ""} />)}</div>
              <p className="sk-ev">{k.evidence}</p>
            </li>
          ))}
        </ul>
        {r.upskill.length > 0 && (
          <div className="rep-upskill">
            <b>Where to upskill</b>
            <ul>{r.upskill.map((u) => <li key={u}>{u}</li>)}</ul>
          </div>
        )}
      </section>

      <section className="rep-sec">
        <h3>4 · Read this</h3>
        <ul className="res-list">
          {r.resources.map((x) => (
            <li key={x.title}>
              {x.url ? <a href={x.url} target="_blank" rel="noreferrer">{x.title} ↗</a> : <b>{x.title}</b>}
              <span className="grind-why">{pretty(x.text)}</span>
            </li>
          ))}
          <li><b>Your revision sheet</b><span className="grind-why">Formulas, patterns and traps for this chapter: section 6 below.</span></li>
        </ul>
      </section>

      <section className="rep-sec">
        <h3>5 · Your practice set</h3>
        <ol className="rep-grind">
          {r.grind.map((g, i) => (
            <li key={i}><span className="hand">{pretty(g.question)}</span><span className="grind-why">{g.why}</span></li>
          ))}
        </ol>
      </section>

      <section className="rep-sec">
        <h3>6 · Revision sheet: {r.revision.chapter}</h3>
        <h4>Formulas</h4>
        <div className="rev-formulas">
          {r.revision.formulas.map((f) => (
            <div key={f.name} className="rev-f"><span className="rev-name">{f.name}</span><span className="hand">{pretty(f.formula)}</span></div>
          ))}
        </div>
        <h4>Patterns: how to spot the method</h4>
        <ul className="rev-patterns">{r.revision.patterns.map((p) => <li key={p}>{pretty(p)}</li>)}</ul>
        <h4>Common traps in this chapter</h4>
        <div className="rev-traps">
          {r.revision.traps.map((t) => (
            <div key={t.title} className={`trap${t.yours ? " yours" : ""}`}>
              <div className="trap-title">{t.title}{t.yours && <span className="badge">your mistake</span>}</div>
              <div className="trap-row"><span className="trap-x">✗</span><span className="hand struck">{pretty(t.wrong)}</span></div>
              <div className="trap-row"><span className="trap-ok">✓</span><span className="hand">{pretty(t.right)}</span></div>
            </div>
          ))}
        </div>
        <h4>Concept notes</h4>
        {r.revision.notes.map((n) => (
          <details key={n.title} className="rev-note"><summary>{n.title}</summary><p>{pretty(n.text)}</p></details>
        ))}
      </section>

      <div className="coach" style={{ marginTop: 24 }}>
        <b>Any doubts?</b>
        <p>Close this report and ask Bhaiya in the chat. He knows your session and this chapter.</p>
      </div>
      <div className="btn-row rep-actions">
        <button className="btn" type="button" onClick={onClose}>Ask a doubt</button>
        <button className="btn ghost" type="button" onClick={() => window.print()}>Save as PDF</button>
      </div>
    </Sheet>
  );
}
