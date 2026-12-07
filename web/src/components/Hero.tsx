import type { ReactNode } from "react";

interface Props {
  form: ReactNode;
  aside: ReactNode;
}

export function Hero({ form, aside }: Props) {
  return (
    <section aria-labelledby="hero-title" className="mx-auto max-w-page px-5 pb-20 pt-14 sm:px-8 sm:pt-20 lg:pb-28">
      <div className="grid items-start gap-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-20">
        <div>
          <p className="label">A fact-checker for short videos</p>
          <h1
            id="hero-title"
            className="mt-5 font-serif text-[44px] font-normal leading-[1.02] tracking-[-0.02em] sm:text-6xl lg:text-[76px]"
          >
            Is that video <em className="italic text-accent">actually</em> true?
          </h1>
          <p className="mt-6 max-w-prose text-lg leading-relaxed text-ink-2">
            Paste a link from TikTok, Instagram, X or Facebook. Veritas transcribes what is said, reads what is on screen,
            checks each claim against published sources and looks for older copies of the footage. You get a verdict and
            every link it relied on.
          </p>
          <div className="mt-10 max-w-xl">{form}</div>
        </div>
        <div className="lg:pt-10">{aside}</div>
      </div>
    </section>
  );
}
