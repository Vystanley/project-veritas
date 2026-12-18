import type { FactCheckResult, SourceItem } from "../types";
import { parseVerdict } from "./verdict";
import { clampPercent } from "./format";
import { isSourceUrl } from "./url";
import { SITE_URL } from "./links";

function normalise(url: string): string {
  const parsed = new URL(url);
  return parsed.host.replace(/^www\./, "") + parsed.pathname.replace(/\/+$/, "") + parsed.search + parsed.hash;
}

export interface SourceRef {
  url: string;
  /** 1-based position in the report's source list, if it appears there. */
  index: number | null;
}

/** Link each claim's source URLs to the numbered source list, footnote-style. */
export function resolveClaimSources(urls: string[] | undefined, sources: SourceItem[] | undefined): SourceRef[] {
  const lookup = new Map<string, number>();
  sources?.forEach((s, i) => {
    if (isSourceUrl(s.url) && !lookup.has(normalise(s.url))) lookup.set(normalise(s.url), i + 1);
  });
  const seen = new Set<string>();
  const refs: SourceRef[] = [];
  for (const url of urls ?? []) {
    if (!isSourceUrl(url)) continue;
    const key = normalise(url);
    if (seen.has(key)) continue;
    seen.add(key);
    refs.push({ url, index: lookup.get(key) ?? null });
  }
  return refs;
}

/** Older API versions returned uncited search results. Count only linked evidence. */
export function citedSources(result: FactCheckResult): SourceItem[] {
  const sources = result.sources ?? [];
  const ids = new Set((result.claims ?? []).flatMap(c => resolveClaimSources(c.sources, sources).map(r => r.index)));
  return sources.filter((_, i) => ids.has(i + 1));
}

/** Plain-text version of the report for the clipboard. */
export function reportToText(result: FactCheckResult, videoUrl: string): string {
  const verdict = parseVerdict(result.overall_verdict);
  const claims = result.claims ?? [];
  const sources = citedSources(result);
  const lines = [
    `Verdict: ${verdict.label}` + (verdict.kind === "unknown" ? "" : ` (${clampPercent(result.confidence_score)}% confidence)`),
    result.summary?.trim(),
    "",
    ...(claims.length ? [`Claims checked (${claims.length}):`] : []),
    ...claims.map((c, i) => {
      const refs = resolveClaimSources(c.sources, sources).filter(r => r.index !== null);
      const links = refs.map(r => `[${r.index}]`).join(" ") || "(no citation)";
      return `${i + 1}. ${c.is_primary ? "Main claim · " : ""}[${parseVerdict(c.verdict).label}] ${c.claim} ${links}`;
    }),
    ...(sources.length ? ["", "Cited sources:", ...sources.map((s, i) => `[${i + 1}] ${s.url}`)] : []),
    "",
    `Video: ${videoUrl}`,
    `Checked with Veritas: ${SITE_URL}`,
  ];
  return lines
    .filter((l): l is string => l !== undefined)
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}
