import { Wordmark } from "./Brand";
import { REPO_URL } from "../lib/links";

interface Props {
  onHome: () => void;
}

export function SiteHeader({ onHome }: Props) {
  return (
    <header className="border-b border-rule">
      <div className="mx-auto flex h-14 max-w-page items-center justify-between px-5 sm:px-8">
        <a
          href="/"
          onClick={(e) => {
            e.preventDefault();
            onHome();
          }}
          aria-label="Veritas home"
          className="rounded-sm"
        >
          <Wordmark />
        </a>
        <nav aria-label="Main" className="flex items-center gap-5 text-sm text-ink-2 sm:gap-7">
          <a href="#method" className="hidden hover:text-ink sm:inline">
            Method
          </a>
          <a href="#limits" className="hidden hover:text-ink sm:inline">
            Limits
          </a>
          <a href={REPO_URL} target="_blank" rel="noreferrer" className="hover:text-ink">
            GitHub <span aria-hidden="true">↗</span>
          </a>
        </nav>
      </div>
    </header>
  );
}
