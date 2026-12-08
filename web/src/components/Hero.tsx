import type { ReactNode } from "react";

interface Props {
  form: ReactNode;
  aside: ReactNode;
}

export function Hero({ form, aside }: Props) {
  return (
    <section aria-labelledby="hero-title" className="relative overflow-hidden">
      <div aria-hidden="true" className="grid-backdrop pointer-events-none absolute inset-0" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-40 -top-48 h-[900px] w-[900px] bg-[radial-gradient(closest-side,rgb(var(--accent-2)/0.12),transparent)]"
      />
      <div className="relative mx-auto max-w-page px-5 pb-24 pt-16 sm:px-8 sm:pt-24 lg:pb-32 lg:pt-28">
        <div className="grid items-center gap-14 sm:gap-20 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-16">
          <div>
            <h1 id="hero-title" className="display text-[34px] leading-[1.05] sm:text-[52px] lg:text-[64px]">
              Is that video <span className="text-gradient">actually</span> true?
            </h1>
            <p className="mt-6 text-[17px] text-ink-2">Paste a link. Get a verdict with sources.</p>
            <div className="mt-10 max-w-xl">{form}</div>
          </div>
          <div className="px-6 sm:px-10">{aside}</div>
        </div>
      </div>
    </section>
  );
}
