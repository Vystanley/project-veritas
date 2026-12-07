import type { SourceItem } from "../../types";
import { displayHost } from "../../lib/url";

export function SourceList({ sources }: { sources: SourceItem[] }) {
  return (
    <ol>
      {sources.map((s, i) => (
        <li key={`${s.url}-${i}`} className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3 border-b border-rule py-4 sm:grid-cols-[3rem_minmax(0,1fr)]">
          <span className="pt-0.5 font-mono text-xs tabular-nums text-ink-3">[{i + 1}]</span>
          <div className="min-w-0">
            <a href={s.url} target="_blank" rel="noreferrer" className="group block">
              <span className="font-mono text-xs text-ink-3">{displayHost(s.url)}</span>
              <span className="mt-0.5 block text-[15px] font-medium text-ink underline decoration-transparent underline-offset-[3px] transition-colors group-hover:decoration-ink">
                {s.title || s.url} <span aria-hidden="true" className="text-ink-3">↗</span>
              </span>
            </a>
            {s.description && <p className="mt-1 line-clamp-2 max-w-prose text-sm text-ink-2">{s.description}</p>}
          </div>
        </li>
      ))}
    </ol>
  );
}
