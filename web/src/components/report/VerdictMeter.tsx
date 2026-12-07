import { VERDICT_SCALE, type Verdict } from "../../lib/verdict";

interface Props {
  verdict: Verdict;
  compact?: boolean;
}

/** Five-step scale from False to True with the current verdict marked. */
export function VerdictMeter({ verdict, compact = false }: Props) {
  const active = VERDICT_SCALE.findIndex((v) => v.kind === verdict.kind);

  return (
    <div role="img" aria-label={`Verdict scale: ${verdict.label}`}>
      <div className="flex gap-1">
        {VERDICT_SCALE.map((v, i) => (
          <span
            key={v.kind}
            className={`${compact ? "h-1.5" : "h-2"} flex-1 rounded-[1px] ${i === active ? v.bg : "bg-rule"}`}
          />
        ))}
      </div>
      {!compact && (
        <div className="mt-2 flex justify-between font-mono text-[10px] uppercase tracking-[0.12em] text-ink-3">
          <span>False</span>
          <span>Partly</span>
          <span>True</span>
        </div>
      )}
    </div>
  );
}
