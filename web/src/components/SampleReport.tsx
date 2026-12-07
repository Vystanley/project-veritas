import { parseVerdict } from "../lib/verdict";
import { VerdictMeter } from "./report/VerdictMeter";

const SAMPLE = {
  verdict: parseVerdict("False"),
  summary:
    "The video presents Antarctica as an ice wall ringing a flat Earth. Expeditions, flights and satellite imagery all show a continent at the bottom of a globe.",
  claims: [
    { text: "Antarctica is a wall of ice that surrounds the Earth.", verdict: parseVerdict("False") },
    { text: "Ordinary people are banned from travelling there.", verdict: parseVerdict("False") },
    { text: "Antarctica is governed by an international treaty.", verdict: parseVerdict("True") },
  ],
};

/**
 * A static illustration of what a finished report looks like. Clearly
 * labelled as an example so it is never mistaken for a live result.
 */
export function SampleReport() {
  return (
    <figure>
      <div className="relative">
      <div aria-hidden="true" className="absolute inset-0 translate-x-2 translate-y-2 rounded-lg border border-rule bg-sheet/60" />
      <div className="relative rounded-lg border border-rule bg-sheet p-5 sm:p-6" aria-hidden="true">
        <div className="flex items-center justify-between">
          <span className="label">Example report</span>
          <span className="font-mono text-[11px] text-ink-3">tiktok.com</span>
        </div>

        <p className={`mt-5 font-serif text-5xl leading-none tracking-tight ${SAMPLE.verdict.text}`}>
          {SAMPLE.verdict.label}
        </p>
        <div className="mt-4">
          <VerdictMeter verdict={SAMPLE.verdict} compact />
        </div>
        <p className="mt-4 font-serif text-[17px] leading-snug text-ink-2">{SAMPLE.summary}</p>

        <ol className="mt-5 border-t border-rule">
          {SAMPLE.claims.map((c, i) => (
            <li key={c.text} className="flex gap-3 border-b border-rule py-2.5 text-sm last:border-0">
              <span className="font-mono text-xs text-ink-3">{i + 1}</span>
              <span className="flex-1 text-ink-2">{c.text}</span>
              <span className={`font-mono text-[11px] uppercase tracking-wider ${c.verdict.text}`}>{c.verdict.label}</span>
            </li>
          ))}
        </ol>
      </div>
      </div>
      <figcaption className="mt-5 text-xs text-ink-3">
        Illustration of a finished report. Real reports also list every source and the transcript.
      </figcaption>
    </figure>
  );
}
