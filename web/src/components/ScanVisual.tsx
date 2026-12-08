import { EyeMark } from "./Brand";

/** The four pipeline stages, placed around the ring. Thresholds match the
 * progress values the backend reports (services/fact_check.py). */
export const STAGES = [
  { label: "Fetch", from: 0 },
  { label: "Frames", from: 20 },
  { label: "Sources", from: 55 },
  { label: "Verdict", from: 75 },
] as const;

export function stageIndex(progress: number): number {
  let index = 0;
  STAGES.forEach((s, i) => {
    if (progress >= s.from) index = i;
  });
  return index;
}

const TICKS = Array.from({ length: 72 }, (_, i) => i * 5);

// Labels sit in the empty corners outside the circle, clockwise from top-left,
// so they never overflow a narrow screen.
const LABEL_POS = ["left-0 top-0", "right-0 top-0 text-right", "bottom-0 right-0 text-right", "bottom-0 left-0"];

interface Props {
  /** Undefined while idle; 0–100 while a check runs. */
  progress?: number;
}

/**
 * Decorative radar-style scanner. Idle it sweeps slowly; during a check the
 * sweep speeds up, the progress arc fills and the current stage lights up.
 * Purely visual: progress is announced in text by the parent.
 */
export function ScanVisual({ progress }: Props) {
  const running = progress !== undefined;
  const pct = running ? Math.max(2, Math.min(100, progress)) : 0;
  const active = running ? stageIndex(progress) : -1;
  const r = 46;
  const circumference = 2 * Math.PI * r;

  return (
    <div aria-hidden="true" className="relative mx-auto aspect-square w-full max-w-[300px] sm:max-w-[360px]">
      {/* glow */}
      <div className="absolute inset-[-20%] rounded-full bg-[radial-gradient(circle,rgb(var(--accent)/0.16),transparent_62%)]" />

      {/* sweep */}
      <div className="absolute inset-[6%] overflow-hidden rounded-full">
        <div
          className={`absolute inset-0 rounded-full bg-[conic-gradient(from_0deg,rgb(var(--accent)/0.38),rgb(var(--accent)/0.06)_22%,transparent_32%)] motion-safe:animate-[spin_var(--sweep)_linear_infinite]`}
          style={{ ["--sweep" as string]: running ? "1.6s" : "6s" }}
        />
      </div>

      <svg viewBox="0 0 100 100" className="absolute inset-0 h-full w-full">
        {/* ticks */}
        {TICKS.map((deg) => (
          <line
            key={deg}
            x1="50"
            y1={deg % 45 === 0 ? 1 : 2.2}
            x2="50"
            y2="3.6"
            transform={`rotate(${deg} 50 50)`}
            className={deg % 45 === 0 ? "stroke-ink-3" : "stroke-rule"}
            strokeWidth="0.35"
          />
        ))}
        {/* rings */}
        <circle cx="50" cy="50" r={r} fill="none" className="stroke-rule" strokeWidth="0.3" />
        <circle cx="50" cy="50" r="32" fill="none" className="stroke-rule" strokeWidth="0.3" strokeDasharray="0.6 1.4" />
        <circle cx="50" cy="50" r="18" fill="none" className="stroke-rule" strokeWidth="0.3" />
        {/* crosshair */}
        <line x1="50" y1="8" x2="50" y2="92" className="stroke-rule" strokeWidth="0.2" />
        <line x1="8" y1="50" x2="92" y2="50" className="stroke-rule" strokeWidth="0.2" />
        {/* progress arc */}
        {running && (
          <circle
            cx="50"
            cy="50"
            r={r}
            fill="none"
            className="stroke-accent transition-[stroke-dashoffset] duration-700 ease-out"
            strokeWidth="0.8"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - pct / 100)}
            transform="rotate(-90 50 50)"
          />
        )}
        {/* blips */}
        {[
          [68, 30],
          [30, 63],
          [61, 71],
        ].map(([x, y], i) => (
          <circle
            key={i}
            cx={x}
            cy={y}
            r="0.9"
            className="fill-accent motion-safe:animate-pulse"
            style={{ animationDelay: `${i * 0.7}s` }}
          />
        ))}
      </svg>

      {/* centre */}
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        {running ? (
          <span className="font-mono text-3xl font-medium tabular-nums tracking-tight text-ink sm:text-4xl">
            {Math.round(pct)}
            <span className="text-ink-3">%</span>
          </span>
        ) : (
          <EyeMark className="h-6 w-auto text-accent sm:h-7" />
        )}
      </div>

      {/* stage labels */}
      <div className="absolute inset-0">
        {STAGES.map((s, i) => (
          <span
            key={s.label}
            className={`absolute font-mono text-[10px] uppercase leading-4 tracking-[0.16em] transition-colors ${LABEL_POS[i]} ${
              i === active ? "text-accent" : i < active ? "text-ink-2" : "text-ink-3"
            }`}
          >
            <span className="block text-ink-3/70">0{i + 1}</span>
            {s.label}
          </span>
        ))}
      </div>
    </div>
  );
}
