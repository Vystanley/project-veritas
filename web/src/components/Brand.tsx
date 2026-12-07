interface EyeMarkProps {
  className?: string;
}

/** The Veritas eye, redrawn as SVG so it follows the current text colour. */
export function EyeMark({ className }: EyeMarkProps) {
  return (
    <svg viewBox="0 0 100 52" fill="none" aria-hidden="true" className={className}>
      <path
        d="M5 26C20 13.5 34.5 7 50 7s30 6.5 45 19C80 38.5 65.5 45 50 45S20 38.5 5 26Z"
        stroke="currentColor"
        strokeWidth="6"
        strokeLinejoin="round"
      />
      <circle cx="54" cy="22.5" r="9.5" fill="currentColor" />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <EyeMark className="h-[13px] w-auto text-accent" />
      <span className="font-mono text-[12px] font-medium tracking-[0.34em] text-ink">VERITAS</span>
    </span>
  );
}
