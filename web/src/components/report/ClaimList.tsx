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
                {claim.is_primary && <span className="text-ink">Main claim</span>}
                <span className={`h-2 w-2 rounded-full ${verdict.bg}`} aria-hidden="true" />
                <span className={verdict.text}>{verdict.label}</span>
              </p>
              <p className="mt-2 text-[18px] font-medium leading-snug tracking-[-0.01em] text-ink">{claim.claim}</p>
              {claim.explanation && <p className="mt-3 max-w-prose text-[15px] leading-relaxed text-ink-2">{claim.explanation}</p>}
              {!refs.length && <p className="mt-2 text-sm text-ink-3">No source cited.</p>}
              {refs.length > 0 && (
                <ul className="mt-3 space-y-2 border-l border-rule pl-3 text-sm text-ink-2">
                  {refs.map((ref) => (
                    <li key={ref.url}>
                      <a href={ref.url} target="_blank" rel="noreferrer" className="link font-mono text-xs">
                        [{ref.index}] {displayHost(ref.url)}
                      </a>
                      {claim.excerpts?.[ref.url] && (
                        <blockquote className="mt-1 break-words">“{claim.excerpts[ref.url]}”</blockquote>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
