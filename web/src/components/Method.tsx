import { docUrl } from "../lib/links";

const STEPS = [
  {
    title: "Fetch",
    body: "Veritas downloads the video. If the platform blocks that, it falls back to the subtitles. Audio is capped at two minutes to keep checks fast.",
  },
  {
    title: "Listen and look",
    body: "Speech is transcribed. A handful of frames are read for on-screen text, places and people, and for signs of AI generation or editing.",
  },
  {
    title: "Search",
    body: "Each factual claim is searched on the open web. A key frame goes through reverse image search to find older uploads of the same footage.",
  },
  {
    title: "Judge",
    body: "A language model weighs every claim against what was found and has to cite the pages it relied on. Each one is linked in the report.",
  },
];

const LIMITS = [
  "It can be wrong. Breaking news, niche science and anything that hasn’t been written about yet are where it struggles most.",
  "It checks what is said, not why. A true clip can still be posted to mislead.",
  "The AI-footage signal is a hint from looking at a few frames, not forensic analysis.",
  "Don’t rely on it for medical, legal, financial or safety decisions. Ask someone qualified.",
];

export function Method() {
  return (
    <>
      <section id="method" aria-labelledby="method-title" className="scroll-mt-6 border-t border-rule">
        <div className="mx-auto max-w-page px-5 py-20 sm:px-8 sm:py-24">
          <div className="grid gap-10 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)] lg:gap-16">
            <div>
              <p className="label">Method</p>
              <h2 id="method-title" className="mt-3 font-serif text-4xl leading-tight tracking-tight">
                How a check works
              </h2>
              <p className="mt-4 max-w-sm text-ink-2">
                Four steps, run one after another on every link. Nothing is hidden: the report shows the transcript and every source.
              </p>
            </div>
            <ol className="grid border-t border-ink sm:grid-cols-2">
              {STEPS.map((step, i) => (
                <li
                  key={step.title}
                  className="border-b border-rule py-6 sm:px-6 sm:odd:border-r sm:odd:pl-0 sm:even:pr-0"
                >
                  <span className="font-mono text-xs text-ink-3">0{i + 1}</span>
                  <h3 className="mt-2 font-serif text-2xl tracking-tight">{step.title}</h3>
                  <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{step.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section id="limits" aria-labelledby="limits-title" className="scroll-mt-6 border-t border-rule bg-sheet">
        <div className="mx-auto max-w-page px-5 py-20 sm:px-8 sm:py-24">
          <div className="grid gap-10 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)] lg:gap-16">
            <div>
              <p className="label">Limits</p>
              <h2 id="limits-title" className="mt-3 font-serif text-4xl leading-tight tracking-tight">
                What it can’t do
              </h2>
              <p className="mt-4 max-w-sm text-ink-2">
                This is a student research preview. Treat the verdict as a starting point and read the sources yourself.
              </p>
            </div>
            <div>
              <ul className="border-t border-ink">
                {LIMITS.map((text) => (
                  <li key={text} className="border-b border-rule py-5 font-serif text-xl leading-snug text-ink">
                    {text}
                  </li>
                ))}
              </ul>
              <a href={docUrl("DISCLAIMER.md")} target="_blank" rel="noreferrer" className="link mt-6 inline-block text-sm text-ink-2">
                Read the full disclaimer <span aria-hidden="true">↗</span>
              </a>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}
