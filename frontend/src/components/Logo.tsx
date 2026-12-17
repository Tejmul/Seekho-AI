import { useId } from "react";

/** Original lightning-S mark in a pink → violet gradient (in the spirit of the Seekho brand). */
export function Mark({ size = 34 }: { size?: number }) {
  const id = useId();
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden className="mark-logo">
      <defs>
        <linearGradient id={`${id}-a`} x1="4" y1="2" x2="20" y2="18" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#FF4FB0" />
          <stop offset="1" stopColor="#E0309A" />
        </linearGradient>
        <linearGradient id={`${id}-b`} x1="12" y1="14" x2="28" y2="30" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#B03BFF" />
          <stop offset="1" stopColor="#6C2BD9" />
        </linearGradient>
      </defs>
      {/* upper stroke: top-right → centre-left → centre */}
      <path d="M23 4 L9 13.2 L18 17" fill="none" stroke={`url(#${id}-a)`} strokeWidth="5.4" strokeLinecap="round" strokeLinejoin="round" />
      {/* lower stroke: centre → bottom-left, offset like a folded ribbon */}
      <path d="M14 15 L23 18.8 L9 28" fill="none" stroke={`url(#${id}-b)`} strokeWidth="5.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function Logo() {
  return (
    <span className="logo">
      <Mark />
      <span className="logo-text">
        <span className="wordmark">seekho<span className="ai"> ai</span></span>
        <span className="logo-pill">Galti kahan hui?</span>
      </span>
    </span>
  );
}
