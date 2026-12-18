"use client";

import type { Summary } from "./api";

/** A finished session's full report, kept on this device so it can open in its own page (and later from "My progress"). */
export interface SavedReport {
  id: string;
  at: number;
  name: string;
  question: string;
  steps: string[];
  summary: Summary;
}

const key = (id: string) => `seekho-report:${id}`;
const INDEX = "seekho-reports";
const KEEP = 30;

export function saveReport(r: SavedReport) {
  try {
    localStorage.setItem(key(r.id), JSON.stringify(r));
    const ids = [r.id, ...(JSON.parse(localStorage.getItem(INDEX) || "[]") as string[]).filter((x) => x !== r.id)];
    ids.slice(KEEP).forEach((old) => localStorage.removeItem(key(old)));
    localStorage.setItem(INDEX, JSON.stringify(ids.slice(0, KEEP)));
  } catch { /* storage full or blocked: the in-chat summary still works */ }
}

export function loadReport(id: string): SavedReport | null {
  try { return JSON.parse(localStorage.getItem(key(id)) || "null") as SavedReport | null; } catch { return null; }
}

export function hasReport(id: string): boolean {
  try { return localStorage.getItem(key(id)) !== null; } catch { return false; }
}
