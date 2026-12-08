import { useNow } from "../hooks/useNow";
import { formatDuration } from "../lib/format";
import { displayHost } from "../lib/url";
import { ScanVisual, STAGES, stageIndex } from "./ScanVisual";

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
  const stage = STAGES[stageIndex(progress)].label;

  return (
    <section aria-label="Check in progress" className="animate-fade-up">
      <ScanVisual progress={progress} />

      <div className="mx-auto mt-10 max-w-[360px] border-t border-rule pt-4 font-mono text-[11px] uppercase tracking-[0.14em]">
        <div className="flex justify-between gap-4 text-ink-3">
          <span className="truncate normal-case tracking-normal text-ink-2">{displayHost(url)}</span>
          <span className="tabular-nums">{formatDuration(elapsed)}</span>
        </div>
        <p aria-live="polite" className="mt-3 text-ink">
          <span className="sr-only">{`${stage}, ${progress}% done. `}</span>
          {waking ? "Waking server · ~1 min" : message.replace(/\.{3}$|…$/, "")}
        </p>
        <button type="button" onClick={onCancel} className="mt-4 text-ink-3 underline-offset-4 hover:text-ink hover:underline">
          Stop
        </button>
      </div>
    </section>
  );
}
