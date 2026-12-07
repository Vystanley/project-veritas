import { Wordmark } from "./Brand";
import { REPO_URL, docUrl } from "../lib/links";

const LINKS = [
  { label: "Disclaimer", href: docUrl("DISCLAIMER.md") },
  { label: "Terms", href: docUrl("TERMS_OF_USE.md") },
  { label: "Privacy", href: docUrl("PRIVACY_POLICY.md") },
  { label: "Source code", href: REPO_URL },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-rule">
      <div className="mx-auto flex max-w-page flex-col gap-6 px-5 py-10 sm:flex-row sm:items-center sm:justify-between sm:px-8">
        <div className="space-y-2">
          <Wordmark />
          <p className="text-sm text-ink-3">A student portfolio project. Open source under the MIT licence.</p>
        </div>
        <ul className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-ink-2">
          {LINKS.map((l) => (
            <li key={l.label}>
              <a href={l.href} target="_blank" rel="noreferrer" className="hover:text-ink">
                {l.label}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </footer>
  );
}
