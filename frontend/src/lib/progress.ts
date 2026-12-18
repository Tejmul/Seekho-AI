"use client";

import type { Summary } from "./api";

/** One finished session, as remembered on this device (no account needed). */
export interface SessionRecord {
  id: string;
  name?: string;
  at: number;
  question: string;
  chapter: string;
  misconception: string;
  misconception_id: string;
  found_self: boolean;
  mastered: boolean;
  quick: boolean;
  tally: { correct: number; partial: number; wrong: number; help: number };
  skills: { skill: string; level: "strong" | "developing" | "weak" }[];
}

const KEY = "seekho-progress";

export function loadProgress(): SessionRecord[] {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]") as SessionRecord[]; } catch { return []; }
}

export function saveSession(id: string, question: string, s: Summary, name = "") {
  const all = loadProgress();
  if (all.some((r) => r.id === id)) return;
  const t = s.report?.tally;
  all.push({
    id, name, at: Date.now(), question, chapter: s.chapter || "", misconception: s.misconception,
    misconception_id: s.misconception_id || s.misconception, found_self: s.found_it_themselves,
    mastered: s.teach_back_mastered, quick: s.profile === "quick",
    tally: { correct: t?.correct ?? 0, partial: t?.partial ?? 0, wrong: t?.wrong ?? 0, help: t?.help ?? 0 },
    skills: (s.report?.skills ?? []).map(({ skill, level }) => ({ skill, level })),
  });
  try { localStorage.setItem(KEY, JSON.stringify(all.slice(-100))); } catch { /* storage full or blocked */ }
}

export function clearProgress() {
  try { localStorage.removeItem(KEY); } catch { /* ignore */ }
}

/** Consecutive days (ending today or yesterday) with at least one session. */
export function streak(records: SessionRecord[]): number {
  const days = new Set(records.map((r) => new Date(r.at).toDateString()));
  let n = 0;
  const d = new Date();
  if (!days.has(d.toDateString())) d.setDate(d.getDate() - 1);
  while (days.has(d.toDateString())) { n++; d.setDate(d.getDate() - 1); }
  return n;
}

export type Mastery = "mastered" | "getting there" | "revise";

/** Per mistake: mastered only when the latest attempt was quick and taught back. */
export function masteryOf(records: SessionRecord[]): { id: string; title: string; chapter: string; times: number; status: Mastery; last: number }[] {
  const by = new Map<string, SessionRecord[]>();
  for (const r of records) by.set(r.misconception_id, [...(by.get(r.misconception_id) ?? []), r]);
  return [...by.entries()].map(([id, rs]) => {
    const last = rs[rs.length - 1];
    const status: Mastery = last.mastered && last.quick ? "mastered" : last.mastered ? "getting there" : "revise";
    return { id, title: last.misconception, chapter: last.chapter, times: rs.length, status, last: last.at };
  }).sort((a, b) => (a.status === "revise" ? -1 : 0) - (b.status === "revise" ? -1 : 0) || b.last - a.last);
}
