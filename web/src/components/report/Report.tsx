import { useEffect, useRef, useState } from "react";
import type { FactCheckResult } from "../../types";
import { parseVerdict } from "../../lib/verdict";
import { clampPercent, copyText, formatDuration } from "../../lib/format";
import { reportToText } from "../../lib/report";
import { displayHost, type Platform } from "../../lib/url";
import { VerdictMeter } from "./VerdictMeter";
import { ClaimList } from "./ClaimList";
import { Signals } from "./Signals";
import { SourceList } from "./SourceList";

interface Props {
  result: FactCheckResult;
  url: string;
  platform: Platform;
  seconds: number;
  onReset: () => void;
}

export function Report({ result, url, platform, seconds, onReset }: Props) {
  const verdict = parseVerdict(result.overall_verdict);
  const confidence = clampPercent(result.confidence_score);
  const claims = result.claims ?? [];
  const sources = result.sources ?? [];
  const articleRef = useRef<HTMLElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [copied, setCopied] = useState(false);

  // Bring the whole report into view and move focus to the verdict, so
  // keyboard and screen-reader users land on the answer.
  useEffect(() => {
    articleRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    headingRef.current?.focus({ preventScroll: true });
  }, [result]);

  useEffect(() => {
    if (!copied) return;
    const id = window.setTimeout(() => setCopied(false), 2000);
    return () => window.clearTimeout(id);
  }, [copied]);

  async function handleCopy() {
    setCopied(await copyText(reportToText(result, url)));
  }

  return (
    <article ref={articleRef} className="animate-fade-up scroll-mt-6">
      {/* Masthead */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-rule pb-3">
        <span className="label text-ink">Report</span>
        <a href={url} target="_blank" rel="noreferrer" className="link truncate font-mono text-xs text-ink-2">
          {displayHost(url)} <span aria-hidden="true">↗</span>
        </a>
        <span className="font-mono text-xs text-ink-3">{platform}</span>
        <span className="font-mono text-xs text-ink-3 sm:ml-auto">checked in {formatDuration(seconds)}</span>
      </div>

      {/* Verdict */}
      <div className="grid gap-8 pt-8 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] md:gap-12 md:pt-10">
        <div>
          <p className="label">Overall verdict</p>
          <h2
            ref={headingRef}
            tabIndex={-1}
            className={`mt-3 font-serif text-6xl leading-[0.95] tracking-tight outline-none sm:text-7xl ${verdict.text}`}
          >
            {verdict.label}
          </h2>
          <div className="mt-6 max-w-xs">
            <VerdictMeter verdict={verdict} />
          </div>
          <p className="mt-4 text-sm text-ink-2">
            Model confidence <span className="font-mono tabular-nums text-ink">{confidence}%</span>
          </p>
        </div>

        <div className="md:border-l md:border-rule md:pl-12">
          {result.summary ? (
            <p className="font-serif text-xl leading-relaxed text-ink sm:text-[22px]">{result.summary}</p>
          ) : (
            <p className="text-ink-2">No summary was returned for this video.</p>
          )}
          <div className="mt-6 flex flex-wrap gap-2">
            <button type="button" onClick={handleCopy} className="btn-ghost">
              {copied ? "Copied" : "Copy summary"}
            </button>
            <button type="button" onClick={onReset} className="btn-primary">
              Check another video
            </button>
          </div>
          <p className="sr-only" aria-live="polite">
            {copied ? "Summary copied to clipboard" : ""}
          </p>
        </div>
      </div>

      {/* Body */}
      <div className="mt-14 grid gap-12 lg:grid-cols-[minmax(0,1fr)_18rem] lg:gap-16">
        <div className="min-w-0 space-y-14">
          <section aria-labelledby="claims-title">
            <SectionHeading id="claims-title" title="What the video claims" count={claims.length} />
            {claims.length ? (
              <ClaimList claims={claims} sources={sources} />
            ) : (
              <p className="mt-4 text-ink-2">
                No checkable factual claims were found. Opinion, jokes and personal stories can’t be fact-checked.
              </p>
            )}
          </section>

          {sources.length > 0 && (
            <section aria-labelledby="sources-title">
              <SectionHeading id="sources-title" title="Sources" count={sources.length} />
              <SourceList sources={sources} />
            </section>
          )}

          {(result.transcript || result.visual_description) && (
            <section aria-labelledby="raw-title">
              <SectionHeading id="raw-title" title="What Veritas heard and saw" />
              <div className="mt-2">
                {result.transcript && <Disclosure title="Transcript">{result.transcript}</Disclosure>}
                {result.visual_description && <Disclosure title="On screen">{result.visual_description}</Disclosure>}
              </div>
            </section>
          )}
        </div>

        <aside className="lg:sticky lg:top-6 lg:self-start">
          <Signals deepfake={result.deepfake} reverseImage={result.reverse_image} />
        </aside>
      </div>
    </article>
  );
}

function SectionHeading({ id, title, count }: { id: string; title: string; count?: number }) {
  return (
    <div className="flex items-baseline justify-between border-b border-ink pb-2">
      <h3 id={id} className="font-serif text-2xl tracking-tight">
        {title}
      </h3>
      {count !== undefined && <span className="font-mono text-xs tabular-nums text-ink-3">{count}</span>}
    </div>
  );
}

function Disclosure({ title, children }: { title: string; children: string }) {
  return (
    <details className="group border-b border-rule">
      <summary className="flex cursor-pointer list-none items-center justify-between py-4 text-[15px] text-ink [&::-webkit-details-marker]:hidden">
        {title}
        <span aria-hidden="true" className="font-mono text-ink-3 transition-transform group-open:rotate-45">
          +
        </span>
      </summary>
      <p className="max-w-prose whitespace-pre-wrap pb-6 text-[15px] leading-relaxed text-ink-2">{children}</p>
    </details>
  );
}
