"use client";

import { LANG_OPTIONS, type LangChoice } from "@/lib/lang";
import { Globe } from "./Icons";

/**
 * Which language Bhaiya speaks. A native select (screen readers and phone pickers work for free),
 * laid transparently over a label so the label can be shorter on small screens.
 */
export default function LangPicker({ value, onChange, speaking }: { value: LangChoice; onChange: (l: LangChoice) => void; speaking?: string }) {
  const name = (v: string) => LANG_OPTIONS.find((o) => o.value === v)?.label ?? v;
  const current = name(value);
  const detail = value === "auto" && speaking ? ` (${name(speaking)})` : "";
  return (
    <label className="chip-btn lang-picker" title="Language Bhaiya speaks">
      <Globe size={16} />
      <span className="lang-label" aria-hidden>{current}<span className="hide-sm">{detail}</span></span>
      <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden><path d="M2 3.5 5 6.5 8 3.5" fill="none" stroke="currentColor" strokeWidth="1.5" /></svg>
      <select value={value} onChange={(e) => onChange(e.target.value as LangChoice)} aria-label="Tutor language">
        {LANG_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}
