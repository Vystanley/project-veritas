import type { ClaimItem, SourceItem } from "../../types";
import { parseVerdict } from "../../lib/verdict";
import { resolveClaimSources } from "../../lib/report";
import { displayHost } from "../../lib/url";
import { pad2 } from "../../lib/format";

interface Props {
  claims: ClaimItem[];
  sources: SourceItem[];
}

export function ClaimList({ claims, sources }: Props) {
  return (
    <ol>
      {claims.map((claim, i) => {
        const verdict = parseVerdict(claim.verdict);
        const refs = resolveClaimSources(claim.sources, sources).filter(ref => ref.index !== null);
        return (
          <li key={i} className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3 border-b border-rule py-6 sm:grid-cols-[3rem_minmax(0,1fr)]">
            <span className="pt-1 font-mono text-xs tabular-nums text-ink-3">{pad2(i + 1)}</span>
            <div>
              <p className="flex items-center gap-2 font-mono text-[11px] font-medium uppercase tracking-[0.12em]">
                <span className={`h-2 w-2 rounded-full ${verdict.bg}`} aria-hidden="true" />
                <span className={verdict.text}>{verdict.label}</span>
              </p>
              <blockquote className="mt-2 text-[18px] font-medium leading-snug tracking-[-0.01em] text-ink">“{claim.claim}”</blockquote>
              {claim.explanation && <p className="mt-3 max-w-prose text-[15px] leading-relaxed text-ink-2">{claim.explanation}</p>}
              {!refs.length && <p className="mt-2 text-sm text-ink-3">No source cited.</p>}
              {refs.length > 0 && (
                <p className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-xs text-ink-3">
                  <span>Based on</span>
                  {refs.map((ref) => (
                    <a key={ref.url} href={ref.url} target="_blank" rel="noreferrer" className="link font-mono text-ink-2">
                      {ref.index ? `[${ref.index}] ` : ""}
                      {displayHost(ref.url)}
                    </a>
                  ))}
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
