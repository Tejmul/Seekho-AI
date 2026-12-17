/** Flat two-tone lightning-S mark (pink over purple), drawn for this prototype. */
export function Mark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden className="mark-logo">
      <path d="M24 3.5 L9 13.4 L18.6 17.4" fill="none" stroke="#F0389A" strokeWidth="5.6" strokeLinecap="butt" strokeLinejoin="miter" />
      <path d="M13.4 14.6 L23 18.6 L8 28.5" fill="none" stroke="#8A3FFC" strokeWidth="5.6" strokeLinecap="butt" strokeLinejoin="miter" />
    </svg>
  );
}

export default function Logo() {
  return (
    <span className="logo">
      <Mark />
      <span className="wordmark">seekho <span className="ai">ai</span></span>
    </span>
  );
}
