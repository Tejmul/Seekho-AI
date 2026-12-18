"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Fragment, useMemo, useSyncExternalStore } from "react";
import type { Report, Verdict } from "@/lib/api";
import { pretty, prettyText } from "@/lib/math";
import type { SavedReport } from "@/lib/reports";
import Logo from "./Logo";
import ThemeToggle from "./ThemeToggle";

const VERDICT: Record<Verdict, { icon: string; label: string; tone: string }> = {
  correct: { icon: "✓", label: "Right", tone: "ok" },
  partial: { icon: "~", label: "Partly right", tone: "warn" },
  wrong: { icon: "✗", label: "Not yet", tone: "bad" },
  help: { icon: "?", label: "Asked for help", tone: "info" },
  question: { icon: "?", label: "Asked a question", tone: "info" },
  tried: { icon: "→", label: "Tried it", tone: "info" },
};
const KIND: Record<string, string> = {
  slip: "Careless slip", procedural: "Method mix-up", conceptual: "Concept gap", misread: "Misread the question",
};
const LEVEL = { strong: 3, developing: 2, weak: 1 } as const;
const SECTIONS = [
  ["summary", "Summary"], ["working", "Your working"], ["mistake", "What went wrong"], ["session", "How it went"],
  ["skills", "Skills"], ["next", "What to do next"], ["revision", "Revision sheet"],
] as const;

// The report lives in this device's storage: read it without a hydration mismatch.
const subscribe = (cb: () => void) => { window.addEventListener("storage", cb); return () => window.removeEventListener("storage", cb); };

export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const raw = useSyncExternalStore(subscribe, () => localStorage.getItem(`seekho-report:${id}`), () => undefined);
  const saved = useMemo<SavedReport | null>(() => {
    try { return raw ? (JSON.parse(raw) as SavedReport) : null; } catch { return null; }
  }, [raw]);

  if (raw === undefined) return <Shell />; // first paint on the server
  const r = saved?.summary.report;
  if (!saved || !r) {
    return (
      <Shell>
        <div className="rp-empty">
          <h1>This report isn&apos;t on this device</h1>
          <p>Reports are saved in the browser where the session happened. Finish a session there, then open its report.</p>
          <Link className="btn" href="/">Start a session</Link>
        </div>
      </Shell>
    );
  }
  return <Shell><Body saved={saved} r={r} /></Shell>;
}

function Shell({ children }: { children?: React.ReactNode }) {
  const back = () => { if (window.opener) window.close(); else window.location.href = "/"; };
  return (
    <div className="rp">
      <title>Session report · Seekho AI</title>
      <header className="topbar rp-topbar">
        <div className="topbar-inner">
          <Link className="brand" href="/" aria-label="Seekho AI home"><Logo /></Link>
          <nav className="top-actions">
            <ThemeToggle />
            <button className="chip-btn" type="button" onClick={() => window.print()}>
              <span className="hide-sm">Save as </span>PDF
            </button>
            <button className="chip-btn primary" type="button" onClick={back}>
              <span className="hide-sm">Back to the </span><span className="show-sm">Back to </span>chat
            </button>
          </nav>
        </div>
      </header>
      {children}
    </div>
  );
}

function Body({ saved, r }: { saved: SavedReport; r: Report }) {
  const s = saved.summary;
  const m = r.misconception;
  const name = saved.name || r.name || "";
  const steps = saved.steps.length ? saved.steps : r.steps ?? [];
  const broken = m.where ? m.where.line - 1 : -1;
  const answered = r.tally.correct + r.tally.partial + r.tally.wrong;
  const helpCount = r.tally.help;
  const date = new Date(saved.at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  const speed = r.coach.type === "speed";
  const notes = r.resources.filter((x) => x.kind === "book");

  return (
    <main className="rp-wrap">
      <aside className="rp-toc" aria-label="Sections">
        <p className="rp-toc-title">On this page</p>
        <ol>{SECTIONS.map(([idx, label]) => <li key={idx}><a href={`#${idx}`}>{label}</a></li>)}</ol>
      </aside>

      <article className="rp-doc">
        {/* ------------------------------------------------------------ header */}
        <header className="rp-head">
          <p className="rp-eyebrow">Session report · {date}</p>
          <h1>{name ? `${name}'s report` : "Your report"}</h1>
          <p className="rp-question hand">{pretty(saved.question)}</p>
          <div className="rp-tags">
            {r.revision.chapter && <span className="rp-tag">{r.revision.chapter}</span>}
            <span className={`rp-tag ${speed ? "speed" : "concept"}`}>{speed ? "Speed track" : "Concept track"}</span>
            <span className="rp-tag">{KIND[m.kind] || m.kind}</span>
          </div>
        </header>

        {/* ----------------------------------------------------------- summary */}
        <section id="summary" className="rp-sec">
          <h2>Summary</h2>
          <div className="rp-verdict">
            <p className="rp-verdict-text">{r.coach.headline}</p>
          </div>
          <dl className="rp-facts">
            <div><dt>Correct answer</dt><dd className="hand">{pretty(r.answer || s.correct_answer)}</dd></div>
            <div><dt>The mistake</dt><dd>{m.where ? `Line ${m.where.line}` : "None"}{m.where && <span className="rp-sub">{s.found_it_themselves ? "found by you" : "found with help"}</span>}</dd></div>
            <div><dt>Help used</dt><dd>{helpCount === 0 ? "None" : `${helpCount} time${helpCount > 1 ? "s" : ""}`}</dd></div>
            <div><dt>Answers right</dt><dd>{answered ? `${r.tally.correct} of ${answered}` : "–"}</dd></div>
          </dl>
        </section>

        {/* ----------------------------------------------------------- working */}
        <section id="working" className="rp-sec">
          <h2>Your working</h2>
          <p className="rp-lead">Every line you wrote. The first line that went wrong is marked; the lines after it only carried that mistake forward.</p>
          <ol className="rp-lines">
            {steps.map((line, i) => {
              const st = broken < 0 || i < broken ? "ok" : i === broken ? "bad" : "carried";
              return (
                <Fragment key={i}>
                  <li className={`rp-line ${st}`}>
                    <span className="rp-ln">{i + 1}</span>
                    <span className="hand rp-math">{pretty(line)}</span>
                    <span className="rp-mark">{st === "ok" ? "✓" : st === "bad" ? "The mistake" : "Carried forward"}</span>
                  </li>
                  {st === "bad" && r.corrected && (
                    <li className="rp-line fixed">
                      <span className="rp-ln" aria-hidden>↳</span>
                      <span className="hand rp-math">{pretty(r.corrected)}</span>
                      <span className="rp-mark">Your fix ✓</span>
                    </li>
                  )}
                </Fragment>
              );
            })}
          </ol>
        </section>

        {/* ----------------------------------------------------------- mistake */}
        <section id="mistake" className="rp-sec">
          <h2>What went wrong</h2>
          <p className="rp-lead"><b>{m.title}.</b></p>
          <div className="rp-rules">
            <div className="rp-rule bad">
              <p className="rp-rule-label"><span aria-hidden>✗</span> The rule you used</p>
              <p className="hand">{pretty(m.believed)}</p>
            </div>
            <div className="rp-rule ok">
              <p className="rp-rule-label"><span aria-hidden>✓</span> The true rule</p>
              <p className="hand">{pretty(m.rule)}</p>
            </div>
          </div>
          {r.explain && (
            <dl className="rp-explain">
              <div><dt>What happened</dt><dd>{prettyText(r.explain.what_happened)}</dd></div>
              <div><dt>Why it&apos;s wrong</dt><dd>{prettyText(r.explain.why_wrong)}</dd></div>
              <div className="remember"><dt>Remember</dt><dd>{prettyText(r.explain.remember)}</dd></div>
            </dl>
          )}
        </section>

        {/* ----------------------------------------------------------- session */}
        <section id="session" className="rp-sec">
          <h2>How the session went</h2>
          <ol className="rp-steps">
            {r.responses.map((x, i) => {
              const v = VERDICT[x.verdict];
              return (
                <li key={i}>
                  <span className="rp-step-n">{i + 1}</span>
                  <span className="rp-step-what">{x.what}</span>
                  <span className={`rp-badge ${v.tone}`}><span aria-hidden>{v.icon}</span> {v.label}</span>
                </li>
              );
            })}
          </ol>
        </section>

        {/* ------------------------------------------------------------ skills */}
        <section id="skills" className="rp-sec">
          <h2>Skills</h2>
          <div className="rp-table" role="table" aria-label="Skills from this session">
            <div className="rp-tr rp-th" role="row">
              <span role="columnheader">Skill</span><span role="columnheader">Level</span><span role="columnheader">Why</span>
            </div>
            {r.skills.map((k) => (
              <div key={k.skill} className="rp-tr" role="row">
                <span role="cell" className="rp-skill">{k.skill}</span>
                <span role="cell" className={`rp-level ${k.level}`}>
                  <span className="rp-meter" aria-hidden>{[1, 2, 3].map((n) => <i key={n} className={n <= LEVEL[k.level] ? "on" : ""} />)}</span>
                  {k.level[0].toUpperCase() + k.level.slice(1)}
                </span>
                <span role="cell" className="rp-ev">{k.evidence}</span>
              </div>
            ))}
          </div>
        </section>

        {/* -------------------------------------------------------------- next */}
        <section id="next" className="rp-sec">
          <h2>What to do next</h2>
          <ol className="rp-plan">{r.coach.advice.map((a) => <li key={a}>{prettyText(a)}</li>)}</ol>

          <h3>Practice set</h3>
          <ol className="rp-practice">
            {r.grind.map((g, i) => (
              <li key={i}>
                <span className="hand rp-math">{pretty(g.question)}</span>
                <span className="rp-why">{g.why}</span>
              </li>
            ))}
          </ol>

          {notes.length > 0 && (
            <>
              <h3>Read</h3>
              <ul className="rp-read">
                {notes.map((x) => (
                  <li key={x.title}>
                    <a href={x.url} target="_blank" rel="noreferrer">{x.title} <span aria-hidden>↗</span></a>
                    <span className="rp-why">{x.text}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>

        {/* ---------------------------------------------------------- revision */}
        <section id="revision" className="rp-sec">
          <h2>Revision sheet: {r.revision.chapter}</h2>

          <h3>Formulas</h3>
          <div className="rp-table rp-formulas">
            {r.revision.formulas.map((f) => (
              <div key={f.name} className="rp-tr">
                <span className="rp-fname">{f.name}</span>
                <span className="hand rp-math">{pretty(f.formula)}</span>
              </div>
            ))}
          </div>

          <h3>How to spot the method</h3>
          <ul className="rp-patterns">{r.revision.patterns.map((p) => <li key={p}>{prettyText(p)}</li>)}</ul>

          <h3>Common traps</h3>
          <div className="rp-table rp-traps">
            <div className="rp-tr rp-th"><span>Trap</span><span>Wrong</span><span>Right</span></div>
            {r.revision.traps.map((t) => (
              <div key={t.title} className={`rp-tr${t.yours ? " yours" : ""}`}>
                <span>{t.title}{t.yours && <em className="rp-yours">Your mistake</em>}</span>
                <span className="hand rp-math wrong">{pretty(t.wrong)}</span>
                <span className="hand rp-math right">{pretty(t.right)}</span>
              </div>
            ))}
          </div>

          {r.revision.notes.length > 0 && (
            <>
              <h3>Concept notes</h3>
              <div className="rp-notes">
                {r.revision.notes.map((n) => (
                  <details key={n.title}><summary>{n.title}</summary><p>{prettyText(n.text)}</p></details>
                ))}
              </div>
            </>
          )}
        </section>

        <footer className="rp-foot">
          <div>
            <b>Any doubts?</b>
            <p>Go back to the chat and ask Bhaiya. He remembers this session.</p>
          </div>
          <button className="btn" type="button" onClick={() => { if (window.opener) window.close(); else window.location.href = "/"; }}>Back to the chat</button>
        </footer>
      </article>
    </main>
  );
}
