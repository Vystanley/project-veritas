import { HoloBuilding } from "./HoloBuilding";

/** The four pipeline stages. Thresholds match the progress values the
 * backend reports (services/fact_check.py). */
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

// Floating stage panels, clockwise from top-left; each tilts a little away
// from the centre like a screen hanging in the air.
const PANEL_POS = [
  "left-0 top-[6%] -rotate-3",
  "right-0 top-[6%] rotate-3",
  "right-0 bottom-0 -rotate-2 sm:bottom-[6%]",
  "left-0 bottom-0 rotate-2 sm:bottom-[6%]",
];
const BARS = [
  [40, 70, 55, 90],
  [65, 35, 80, 50],
  [30, 60, 45, 75],
  [80, 55, 95, 70],
];

interface Props {
  /** Undefined while idle; 0–100 while a check runs. */
  progress?: number;
}

/**
 * Decorative scanner: a holographic domed building under stage lights, with
 * the four pipeline stages as floating panels. During a check the model turns
 * faster, a scan plane rises through it and the current stage lights up.
 * Purely visual: progress is announced in text by the parent.
 */
export function ScanVisual({ progress }: Props) {
  const running = progress !== undefined;
  const active = running ? stageIndex(progress) : -1;

  return (
    <div aria-hidden="true" className="relative mx-auto aspect-square w-full max-w-[320px] sm:max-w-[420px]">
      {/* ambient glow: cyan above, magenta below */}
      <div className="absolute inset-[-10%] bg-[radial-gradient(45%_40%_at_50%_35%,rgb(var(--accent)/0.14),transparent),radial-gradient(50%_32%_at_50%_70%,rgb(var(--accent-2)/0.2),transparent)]" />

      {/* stage lights */}
      <div className="absolute inset-x-0 -top-[12%] h-[80%] opacity-60 dark:opacity-100">
        <span className="absolute left-[18%] top-0 h-full w-[22%] origin-top -rotate-[14deg] bg-gradient-to-b from-accent/25 to-transparent blur-md [clip-path:polygon(45%_0,55%_0,100%_100%,0_100%)]" />
        <span className="absolute left-[39%] top-0 h-full w-[22%] bg-gradient-to-b from-accent-2/25 to-transparent blur-md [clip-path:polygon(45%_0,55%_0,100%_100%,0_100%)]" />
        <span className="absolute right-[18%] top-0 h-full w-[22%] origin-top rotate-[14deg] bg-gradient-to-b from-accent/25 to-transparent blur-md [clip-path:polygon(45%_0,55%_0,100%_100%,0_100%)]" />
      </div>

      <div className="absolute inset-0">
        <HoloBuilding scanning={running} />
      </div>

      {/* stage panels */}
      {STAGES.map((s, i) => {
        const state = i === active ? "active" : i < active ? "done" : "idle";
        return (
          <div
            key={s.label}
            className={`absolute w-[84px] rounded-lg border bg-sheet/60 px-2 py-1.5 sm:w-[104px] sm:px-2.5 sm:py-2 backdrop-blur-sm transition-all duration-500 ${PANEL_POS[i]} ${
              state === "active"
                ? "border-accent-2/70 shadow-[0_0_24px_rgb(var(--accent-2)/0.35)]"
                : state === "done"
                  ? "border-accent/50"
                  : "border-accent/20"
            }`}
          >
            <div className="flex items-center justify-between font-mono text-[9px] uppercase tracking-[0.16em]">
              <span className={state === "idle" ? "text-ink-3" : "text-ink"}>{s.label}</span>
              <span className={state === "active" ? "text-accent-2" : "text-ink-3"}>
                {state === "done" ? "✓" : `0${i + 1}`}
              </span>
            </div>
            <div className="mt-1.5 flex h-4 items-end sm:mt-2 sm:h-5 gap-[3px]">
              {BARS[i].map((h, j) => (
                <span
                  key={j}
                  className={`flex-1 rounded-[1px] ${
                    state === "active"
                      ? "bg-accent-2 motion-safe:animate-pulse"
                      : state === "done"
                        ? "bg-accent/70"
                        : "bg-accent/25"
                  }`}
                  style={{ height: `${h}%`, animationDelay: `${j * 150}ms` }}
                />
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
