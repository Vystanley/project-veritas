import type { DeepfakeData, ReverseImageData } from "../../types";
import { displayHost } from "../../lib/url";

interface Props {
  deepfake?: DeepfakeData | null;
  reverseImage?: ReverseImageData | null;
}

const RISK = {
  low: { label: "Low", level: 1, tone: "text-v-true", dot: "bg-v-true" },
  medium: { label: "Medium", level: 2, tone: "text-v-mixed", dot: "bg-v-mixed" },
  high: { label: "High", level: 3, tone: "text-v-false", dot: "bg-v-false" },
} as const;

export function Signals({ deepfake, reverseImage }: Props) {
  return (
    <div className="rounded-lg border border-rule bg-sheet">
      <h3 className="label border-b border-rule px-5 py-3 text-ink">Other signals</h3>
      <ManipulationSignal data={deepfake} />
      <FootageSignal data={reverseImage} />
    </div>
  );
}

function ManipulationSignal({ data }: { data?: DeepfakeData | null }) {
  const risk = data ? RISK[data.risk_level?.toLowerCase() as keyof typeof RISK] : undefined;

  return (
    <section className="border-b border-rule px-5 py-4">
      <h4 className="text-sm font-medium text-ink">AI or edited footage</h4>
      {risk ? (
        <>
          <p className="mt-2 flex items-center gap-2">
            <span className="flex gap-1" aria-hidden="true">
              {[1, 2, 3].map((n) => (
                <span key={n} className={`h-2 w-2 rounded-full ${n <= risk.level ? risk.dot : "bg-rule"}`} />
              ))}
            </span>
            <span className={`font-mono text-xs uppercase tracking-wider ${risk.tone}`}>{risk.label} risk</span>
          </p>
          {data?.analysis && <p className="mt-2 text-sm leading-relaxed text-ink-2">{data.analysis}</p>}
          {data?.indicators?.length ? (
            <ul className="mt-2 space-y-1 text-sm text-ink-2">
              {data.indicators.map((ind) => (
                <li key={ind} className="flex gap-2">
                  <span aria-hidden="true" className="text-ink-3">–</span>
                  {ind}
                </li>
              ))}
            </ul>
          ) : null}
        </>
      ) : (
        <p className="mt-2 text-sm text-ink-3">Couldn’t assess this video.</p>
      )}
      <p className="mt-3 text-xs text-ink-3">A hint from visual analysis, not forensic proof.</p>
    </section>
  );
}

function FootageSignal({ data }: { data?: ReverseImageData | null }) {
  const matches = data?.matches ?? [];

  return (
    <section className="px-5 py-4">
      <h4 className="text-sm font-medium text-ink">Older copies of the footage</h4>
      {!data?.enabled ? (
        <p className="mt-2 text-sm text-ink-3">Reverse image search didn’t run for this video.</p>
      ) : data.earliest_date ? (
        <>
          <p className="mt-2 text-sm text-ink-2">
            Seen online as early as <span className="font-medium text-v-mixed">{data.earliest_date}</span>.
          </p>
          {data.note && <p className="mt-1 text-sm text-ink-2">{data.note}</p>}
        </>
      ) : matches.length ? (
        <p className="mt-2 text-sm text-ink-2">Similar frames found, but none with a date.</p>
      ) : (
        <p className="mt-2 text-sm text-ink-2">No earlier copies found.</p>
      )}

      {matches.length > 0 && (
        <ul className="mt-3 space-y-2">
          {matches.slice(0, 4).map((m, i) => (
            <li key={`${m.url}-${i}`}>
              <a href={m.url} target="_blank" rel="noreferrer" className="group block text-sm">
                <span className="line-clamp-1 text-ink group-hover:underline">{m.title || m.source || displayHost(m.url)}</span>
                <span className="font-mono text-[11px] text-ink-3">
                  {m.source || displayHost(m.url)}
                  {m.date ? ` · ${m.date}` : ""}
                </span>
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
