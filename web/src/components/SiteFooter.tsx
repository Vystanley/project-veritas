import { Wordmark } from "./Brand";
import { REPO_URL, docUrl } from "../lib/links";

const LINKS = [
  { label: "Terms", href: docUrl("TERMS_OF_USE.md") },
  { label: "Privacy", href: docUrl("PRIVACY_POLICY.md") },
  { label: "Source", href: REPO_URL },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-rule">
      <div className="mx-auto flex max-w-page flex-wrap items-center justify-between gap-4 px-5 py-8 sm:px-8">
        <Wordmark />
        <ul className="flex gap-6 font-mono text-[11px] uppercase tracking-[0.14em] text-ink-3">
          {LINKS.map((l) => (
            <li key={l.label}>
              <a href={l.href} target="_blank" rel="noreferrer" className="hover:text-ink">
                {l.label}
              </a>
            </li>
          ))}
          <li>MIT · {new Date().getFullYear()}</li>
        </ul>
      </div>
    </footer>
  );
}
