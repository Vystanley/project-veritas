import { useNow } from "../hooks/useNow";
import { formatDuration } from "../lib/format";
import { displayHost } from "../lib/url";
import { ScanVisual, STAGES, stageIndex } from "./ScanVisual";

const COLD_START_AFTER_S = 20;
const SEGMENTS = 24;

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
  const stage = STAGES[stageIndex(progress)].label;
  const pct = Math.max(0, Math.min(100, Math.round(progress)));
  const filled = Math.round((pct / 100) * SEGMENTS);

  return (
    <section aria-label="Check in progress" className="animate-fade-up">
      <ScanVisual progress={progress} />

      <div className="mx-auto mt-8 max-w-[360px] rounded-2xl border border-rule bg-sheet/70 p-5 backdrop-blur">
        <div className="flex justify-between gap-4 font-mono text-[11px] text-ink-3">
          <span className="truncate">{displayHost(url)}</span>
          <span className="tabular-nums">{formatDuration(elapsed)}</span>
        </div>

        <div className="mt-4 flex items-baseline gap-3">
          <span className="font-display text-3xl font-light tabular-nums text-ink">
            {pct}
            <span className="text-ink-3">%</span>
          </span>
          <p aria-live="polite" className="min-w-0 truncate text-[13px] text-ink-2">
            <span className="sr-only">{`${stage}, ${pct}% done. `}</span>
            {waking ? "Waking server · ~1 min" : message.replace(/\.{3}$|…$/, "")}
          </p>
        </div>

        <div aria-hidden="true" className="mt-3 flex gap-[3px]">
          {Array.from({ length: SEGMENTS }, (_, i) => (
            <span
              key={i}
              className={`h-3 flex-1 rounded-[1px] transition-colors duration-500 ${
                i < filled ? "bg-accent" : i === filled ? "bg-accent/40 motion-safe:animate-pulse" : "bg-rule"
              }`}
            />
          ))}
        </div>

        <button
          type="button"
          title="The current scan may still finish and count toward your daily limit."
          onClick={onCancel}
          className="mt-4 rounded-full border border-rule px-3 py-1 font-mono text-[11px] text-ink-3 transition-colors hover:border-ink/40 hover:text-ink"
        >
          Stop waiting
        </button>
      </div>
    </section>
  );
}
