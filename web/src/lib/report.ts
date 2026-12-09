import type { FactCheckResult, SourceItem } from "../types";
import { parseVerdict } from "./verdict";
import { clampPercent } from "./format";
import { SITE_URL } from "./links";

function normalise(url: string): string {
  return url.trim().replace(/\/+$/, "").replace(/^https?:\/\/(www\.)?/i, "").toLowerCase();
}

export interface SourceRef {
  url: string;
  /** 1-based position in the report's source list, if it appears there. */
  index: number | null;
}

/** Link each claim's source URLs to the numbered source list, footnote-style. */
export function resolveClaimSources(urls: string[] | undefined, sources: SourceItem[] | undefined): SourceRef[] {
  const lookup = new Map((sources ?? []).map((s, i) => [normalise(s.url), i + 1]));
  const seen = new Set<string>();
  const refs: SourceRef[] = [];
  for (const url of urls ?? []) {
    if (typeof url !== "string" || !/^https?:\/\//i.test(url)) continue;
    const key = normalise(url);
    if (seen.has(key)) continue;
    seen.add(key);
    refs.push({ url, index: lookup.get(key) ?? null });
  }
  return refs;
}

/** Plain-text version of the report for the clipboard. */
export function reportToText(result: FactCheckResult, videoUrl: string): string {
  const verdict = parseVerdict(result.overall_verdict);
  const claims = result.claims ?? [];
  const lines = [
    `Verdict: ${verdict.label} (${clampPercent(result.confidence_score)}% confidence)`,
    result.summary?.trim(),
    "",
    ...(claims.length ? [`Claims checked (${claims.length}):`] : []),
    ...claims.map((c, i) => `${i + 1}. [${parseVerdict(c.verdict).label}] ${c.claim}`),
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
