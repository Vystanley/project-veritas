import { useNow } from "../hooks/useNow";
import { formatDuration, pad2 } from "../lib/format";
import { displayHost } from "../lib/url";

// Progress thresholds match the checkpoints the backend reports
// (services/fact_check.py): 5-10 download, 20 extract, 30 visuals,
// 55-65 search, 75+ analysis.
const STEPS = [
  { from: 0, label: "Fetching the video" },
  { from: 20, label: "Pulling out audio and frames" },
  { from: 30, label: "Reading the frames, looking for edits" },
  { from: 55, label: "Searching for sources" },
  { from: 75, label: "Weighing the evidence" },
];

const COLD_START_AFTER_S = 20;

interface Props {
  url: string;
  progress: number;
  message: string;
  startedAt: number;
  onCancel: () => void;
}

export function ScanProgress({ url, progress, message, startedAt, onCancel }: Props) {
  const now = useNow(true);
  const elapsed = (now - startedAt) / 1000;
  const waking = progress === 0 && elapsed > COLD_START_AFTER_S;

  return (
    <section aria-labelledby="scan-title" className="animate-fade-up rounded-lg border border-rule bg-sheet">
      <header className="flex items-baseline justify-between gap-4 border-b border-rule px-5 py-4">
        <div className="min-w-0">
          <h2 id="scan-title" className="label">
            Checking
          </h2>
          <p className="mt-1 truncate font-mono text-sm text-ink">{displayHost(url)}</p>
        </div>
        <p className="font-mono text-sm tabular-nums text-ink-2" aria-label={`Elapsed ${formatDuration(elapsed)}`}>
          {formatDuration(elapsed)}
        </p>
      </header>

      <ol className="px-5 py-2">
        {STEPS.map((step, i) => {
          const next = STEPS[i + 1]?.from ?? 100;
          const state = progress >= next ? "done" : progress >= step.from ? "active" : "todo";
          return (
            <li
              key={step.label}
              className="flex items-center gap-4 border-b border-dashed border-rule py-3 last:border-0"
              aria-current={state === "active" ? "step" : undefined}
            >
              <span
                className={
                  "font-mono text-xs tabular-nums " + (state === "todo" ? "text-ink-3/60" : "text-ink-3")
                }
              >
                {pad2(i + 1)}
              </span>
              <span
                className={
                  "flex-1 text-[15px] " +
                  (state === "done" ? "text-ink-3 line-through decoration-rule" : state === "active" ? "text-ink" : "text-ink-3/70")
                }
              >
                {step.label}
              </span>
              <StepMark state={state} />
            </li>
          );
        })}
      </ol>

      <div className="px-5 pb-1">
        <div className="h-[3px] w-full overflow-hidden rounded-full bg-rule">
          <div
            className="h-full rounded-full bg-accent transition-[width] duration-700 ease-out"
            style={{ width: `${Math.max(3, progress)}%` }}
          />
        </div>
      </div>

      <p aria-live="polite" className="px-5 pt-3 font-mono text-xs text-ink-3">
        {waking ? "Waking up the demo server…" : message}
      </p>

      {waking && (
        <p className="mx-5 mt-3 border-l-2 border-accent pl-3 text-sm text-ink-2">
          The free server falls asleep when nobody uses it. The first check after a quiet spell takes a minute longer.
        </p>
      )}

      <footer className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-rule px-5 py-3">
        <p className="text-xs text-ink-3">Most checks take 1 to 3 minutes. You can leave this tab open.</p>
        <button type="button" onClick={onCancel} className="rounded-sm text-sm text-ink-2 underline-offset-4 hover:text-ink hover:underline">
          Stop waiting
        </button>
      </footer>
    </section>
  );
}

function StepMark({ state }: { state: "done" | "active" | "todo" }) {
  if (state === "done") {
    return (
      <svg viewBox="0 0 16 16" className="h-4 w-4 text-ink-3" aria-label="Done">
        <path d="M3 8.5 6.5 12 13 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" />
      </svg>
    );
  }
  if (state === "active") {
    return (
      <span className="relative flex h-2.5 w-2.5" aria-label="In progress">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent/50" />
        <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-accent" />
      </span>
    );
  }
  return <span className="h-2.5 w-2.5 rounded-full border border-rule" aria-hidden="true" />;
}
