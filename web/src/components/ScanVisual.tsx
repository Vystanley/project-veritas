import { ParticleGlobe } from "./ParticleGlobe";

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
 * Decorative scanner: a particle globe inside a measuring ring. During a
 * check the globe spins faster, the progress arc fills and the current stage
 * lights up.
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
      <div className="absolute inset-[-20%] rounded-full bg-[radial-gradient(circle,rgb(var(--accent)/0.14),rgb(var(--accent-2)/0.06)_40%,transparent_65%)]" />

      {/* globe */}
      <div className="absolute inset-[7%]">
        <ParticleGlobe scanning={running} />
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
        <circle cx="50" cy="50" r={r} fill="none" className="stroke-rule" strokeWidth="0.3" />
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
      </svg>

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
