import { Wordmark } from "./Brand";
import { REPO_URL } from "../lib/links";
import type { ServerStatus } from "../hooks/useServerStatus";

interface Props {
  onHome: () => void;
  status: ServerStatus;
}

const STATUS = {
  checking: { label: "Connecting", dot: "bg-v-mixed animate-pulse" },
  online: { label: "Online", dot: "bg-v-true" },
  offline: { label: "Offline", dot: "bg-v-false" },
} as const;

export function SiteHeader({ onHome, status }: Props) {
  const s = STATUS[status];
  return (
    <header className="sticky top-0 z-20 border-b border-rule bg-paper/80 backdrop-blur-md">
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
        <nav aria-label="Main" className="flex items-center gap-6 font-mono text-[11px] uppercase tracking-[0.14em] text-ink-3">
          <a href="#method" className="hidden hover:text-ink sm:inline">
            Method
          </a>
          <a href="#limits" className="hidden hover:text-ink sm:inline">
            Limits
          </a>
          <a href={REPO_URL} target="_blank" rel="noreferrer" className="hidden hover:text-ink sm:inline">
            Source
          </a>
          <span className="flex items-center gap-2 border-l border-rule pl-6" title="Status of the Veritas API">
            <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} aria-hidden="true" />
            <span>
              <span className="sr-only">API status: </span>
              {s.label}
            </span>
          </span>
        </nav>
      </div>
    </header>
  );
}
