import type { ReactNode } from "react";

interface Props {
  form: ReactNode;
  aside: ReactNode;
}

const PLATFORMS = ["TikTok", "Instagram", "X", "Facebook", "YouTube"];

export function Hero({ form, aside }: Props) {
  return (
    <section aria-labelledby="hero-title" className="relative overflow-hidden">
      <div aria-hidden="true" className="grid-backdrop pointer-events-none absolute inset-0" />
      <div className="relative mx-auto max-w-page px-5 pb-24 pt-16 sm:px-8 sm:pt-24 lg:pb-32">
        <div className="grid items-start gap-16 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-20">
          <div>
            <p className="label flex items-center gap-2">
              <span className="h-1.5 w-1.5 bg-accent" aria-hidden="true" />
              Video fact-checking
            </p>
            <h1
              id="hero-title"
              className="display mt-6 text-[46px] leading-[0.98] sm:text-[68px] lg:text-[84px]"
            >
              Is that video <span className="text-accent">actually</span> true?
            </h1>
            <p className="mt-7 max-w-prose text-[17px] leading-relaxed text-ink-2">
              Paste a link. Veritas checks every claim in the video against published sources and shows you the evidence.
            </p>
            <div className="mt-11 max-w-xl">{form}</div>
            <ul className="mt-10 flex flex-wrap gap-x-5 gap-y-2 font-mono text-[11px] uppercase tracking-[0.14em] text-ink-3">
              {PLATFORMS.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          </div>
          <div className="lg:pt-14">{aside}</div>
        </div>
      </div>
    </section>
  );
}
