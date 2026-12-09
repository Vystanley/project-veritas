import { docUrl } from "../lib/links";

const STEPS = [
  { title: "Fetch", body: "Video, audio and subtitles." },
  { title: "Read", body: "Speech, on-screen text, signs of AI edits." },
  { title: "Search", body: "The open web and reverse image search." },
  { title: "Judge", body: "A verdict that cites every source." },
];

const LIMITS = [
  "Can be wrong, especially on breaking news.",
  "Checks what is said, not why it was posted.",
  "Not for medical, legal or financial decisions.",
];

export function Method() {
  return (
    <section id="method" aria-labelledby="method-title" className="scroll-mt-14 border-t border-rule">
      <div className="mx-auto max-w-page px-5 py-20 sm:px-8 sm:py-28">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-baseline sm:justify-between sm:gap-6">
          <h2 id="method-title" className="display text-3xl sm:text-4xl">
            How it works
          </h2>
          <span className="label">4 steps · ~2 min</span>
        </div>

        {/* 1px gaps over a rule-coloured background draw the cell borders. */}
        <ol className="mt-10 grid gap-px overflow-hidden rounded-2xl border border-rule bg-rule sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((step, i) => (
            <li key={step.title} className="bg-paper p-6 sm:p-7">
              <span className="font-mono text-[11px] text-accent">0{i + 1}</span>
              <h3 className="display mt-6 text-2xl">{step.title}</h3>
              <p className="mt-2 text-sm text-ink-2">{step.body}</p>
            </li>
          ))}
        </ol>

        <div id="limits" className="mt-16 grid scroll-mt-20 gap-6 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]">
          <p className="label pt-1">Limits</p>
          <div>
            <ul className="grid gap-3 sm:grid-cols-3 sm:gap-6">
              {LIMITS.map((text) => (
                <li key={text} className="border-l border-rule pl-4 text-sm text-ink-2">
                  {text}
                </li>
              ))}
            </ul>
            <a href={docUrl("DISCLAIMER.md")} target="_blank" rel="noreferrer" className="label mt-6 inline-block hover:text-ink">
              Disclaimer ↗
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
