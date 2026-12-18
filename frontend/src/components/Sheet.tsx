"use client";

import { useEffect } from "react";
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
