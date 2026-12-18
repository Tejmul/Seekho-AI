"use client";

import { useState } from "react";
import { clearProgress, loadProgress, masteryOf, streak } from "@/lib/progress";
import { Sheet } from "./Sheet";
import { hasReport } from "@/lib/reports";

const CHAPTERS: Record<string, string> = { quadratics: "Quadratic equations", ap: "Arithmetic progressions", linear: "Linear equations" };

/** The learning profile: everything this device remembers about the student's sessions. */
export default function Progress({ name, onClose }: { name: string; onClose: () => void }) {
  const [all, setAll] = useState(loadProgress);
  const names = [...new Set(all.map((r) => r.name || ""))].filter(Boolean);
  const [who, setWho] = useState(name && names.includes(name) ? name : names[names.length - 1] || "");
  const records = who ? all.filter((r) => (r.name || "") === who) : all;
  const setRecords = setAll;
  const mastery = masteryOf(records);
  const n = records.length;
  const found = records.filter((r) => r.found_self).length;
  const ans = records.reduce((a, r) => a + r.tally.correct + r.tally.partial + r.tally.wrong, 0);
  const right = records.reduce((a, r) => a + r.tally.correct, 0);
  const chapters = Object.keys(CHAPTERS).map((c) => {
    const rs = records.filter((r) => r.chapter === c);
    const sk = rs.flatMap((r) => r.skills);
    const score = sk.length ? sk.reduce((a, s) => a + ({ strong: 3, developing: 2, weak: 1 }[s.level]), 0) / (3 * sk.length) : 0;
    return { c, sessions: rs.length, score };
  });

  return (
    <Sheet title={who ? `${who}'s learning profile` : "My learning profile"} sub="Saved on this device. Every session adds to it." onClose={onClose}>
      {names.length > 1 && (
        <div className="profile-pick btn-row" role="group" aria-label="Student">
          {names.map((n) => <button key={n} type="button" className={`chip-btn${n === who ? " on" : ""}`} aria-pressed={n === who} onClick={() => setWho(n)}>{n}</button>)}
        </div>
      )}
      {n === 0 ? (
        <div className="empty">
          <p><b>No sessions yet.</b></p>
          <p>Finish one question with Bhaiya and your profile starts here: the mistakes you&apos;ve made, how you answered, and what to revise.</p>
        </div>
      ) : (
        <>
          <div className="rep-score">
            <div><b>{n}</b><span>{n === 1 ? "session" : "sessions"}</span></div>
            <div><b>{streak(records)}</b><span>day streak</span></div>
            <div><b>{Math.round((100 * found) / n)}%</b><span>mistakes found yourself</span></div>
            <div><b>{ans ? Math.round((100 * right) / ans) : 0}%</b><span>answers right</span></div>
          </div>

          <section className="rep-sec">
            <h3>Chapters</h3>
            <ul className="rep-skills">
              {chapters.map(({ c, sessions, score }) => (
                <li key={c}>
                  <div className="sk-top"><span>{CHAPTERS[c]}</span><span className="faint">{sessions ? `${sessions} session${sessions > 1 ? "s" : ""}` : "not started"}</span></div>
                  <div className="meter" aria-label={`${Math.round(score * 100)}% skill`}><span style={{ width: `${Math.round(score * 100)}%` }} /></div>
                </li>
              ))}
            </ul>
          </section>

          <section className="rep-sec">
            <h3>Mistakes you&apos;ve worked on</h3>
            <ul className="mastery">
              {mastery.map((m) => (
                <li key={m.id}>
                  <div><b>{m.title}</b><span className="faint"> · {CHAPTERS[m.chapter] ?? m.chapter} · practised {m.times}×</span></div>
                  <span className={`status s-${m.status.replace(" ", "-")}`}>{m.status === "revise" ? "Revise this" : m.status === "mastered" ? "Mastered" : "Getting there"}</span>
                </li>
              ))}
            </ul>
          </section>

          <section className="rep-sec">
            <h3>Recent sessions</h3>
            <ol className="rep-timeline">
              {[...records].reverse().slice(0, 8).map((r) => (
                <li key={r.id} className={r.found_self ? "v-correct" : r.mastered ? "v-partial" : "v-wrong"}>
                  <span className="rep-dot" aria-hidden>{r.found_self ? "✓" : r.mastered ? "~" : "✗"}</span>
                  <span className="rep-what">{hasReport(r.id)
                    ? <a href={`/report/${r.id}`} target="_blank" rel="noreferrer">{r.misconception} <span aria-hidden>↗</span></a>
                    : r.misconception}</span>
                  <span className="rep-verdict">{new Date(r.at).toLocaleDateString(undefined, { day: "numeric", month: "short" })}</span>
                </li>
              ))}
            </ol>
          </section>

          <div className="btn-row rep-actions">
            <button className="btn ghost" type="button" onClick={() => { clearProgress(); setRecords([]); }}>Clear my data</button>
          </div>
        </>
      )}
    </Sheet>
  );
}
