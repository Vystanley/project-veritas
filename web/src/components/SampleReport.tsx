import { parseVerdict } from "../lib/verdict";
import { VerdictMeter } from "./report/VerdictMeter";

const SAMPLE = {
  verdict: parseVerdict("False"),
  confidence: 92,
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
      <div className="rounded border border-rule bg-sheet/80 backdrop-blur-sm" aria-hidden="true">
        <div className="flex items-center justify-between border-b border-rule px-5 py-3">
          <span className="label">Example report</span>
          <span className="font-mono text-[11px] text-ink-3">tiktok.com</span>
        </div>

        <div className="px-5 pb-5 pt-6">
          <div className="flex items-end justify-between gap-4">
            <p className={`display text-5xl leading-none ${SAMPLE.verdict.text}`}>{SAMPLE.verdict.label}</p>
            <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-ink-3">
              Confidence <span className="text-ink">{SAMPLE.confidence}%</span>
            </p>
          </div>
          <div className="mt-5">
            <VerdictMeter verdict={SAMPLE.verdict} compact />
          </div>
          <p className="mt-5 text-[15px] leading-relaxed text-ink-2">{SAMPLE.summary}</p>
        </div>

        <ol className="border-t border-rule">
          {SAMPLE.claims.map((c, i) => (
            <li key={c.text} className="flex gap-4 border-b border-rule px-5 py-3 text-sm last:border-0">
              <span className="font-mono text-[11px] leading-5 text-ink-3">0{i + 1}</span>
              <span className="flex-1 text-ink-2">{c.text}</span>
              <span className={`font-mono text-[11px] uppercase leading-5 tracking-[0.12em] ${c.verdict.text}`}>{c.verdict.label}</span>
            </li>
          ))}
        </ol>
      </div>
      <figcaption className="mt-4 font-mono text-[11px] text-ink-3">Illustration · not a live result</figcaption>
    </figure>
  );
}
