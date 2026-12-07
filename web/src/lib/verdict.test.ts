import { describe, expect, it } from "vitest";
import { parseVerdict } from "./verdict";
import { reportToText, resolveClaimSources } from "./report";
import type { FactCheckResult } from "../types";

describe("parseVerdict", () => {
  it.each([
    ["True", "true"],
    ["Mostly True", "mostly-true"],
    ["Partially True", "mixed"],
    ["Misleading", "mixed"],
    ["Mostly False", "mostly-false"],
    ["FALSE", "false"],
    ["Unable to Determine", "unknown"],
    ["", "unknown"],
    [undefined, "unknown"],
  ])("%s -> %s", (raw, kind) => {
    expect(parseVerdict(raw).kind).toBe(kind);
  });

  it("does not read 'Mostly true' as plain true", () => {
    expect(parseVerdict("mostly true").label).toBe("Mostly true");
  });
});

describe("resolveClaimSources", () => {
  const sources = [
    { title: "A", url: "https://www.bbc.com/a", description: "" },
    { title: "B", url: "https://nasa.gov/b/", description: "" },
  ];

  it("numbers URLs that appear in the source list", () => {
    expect(resolveClaimSources(["https://bbc.com/a", "http://nasa.gov/b"], sources)).toEqual([
      { url: "https://bbc.com/a", index: 1 },
      { url: "http://nasa.gov/b", index: 2 },
    ]);
  });

  it("keeps unknown URLs, drops junk and duplicates", () => {
    expect(resolveClaimSources(["S3", "https://x.org", "https://x.org/"], sources)).toEqual([
      { url: "https://x.org", index: null },
    ]);
  });
});

describe("reportToText", () => {
  it("produces a readable summary", () => {
    const result = {
      overall_verdict: "Mostly False",
      confidence_score: 81.6,
      summary: "The claim is exaggerated.",
      claims: [{ claim: "It is 10 km deep", verdict: "False", explanation: "", sources: [] }],
      sources: [],
      transcript: "",
      video_url: "",
    } satisfies FactCheckResult;

    const text = reportToText(result, "https://tiktok.com/v/1");
    expect(text).toContain("Verdict: Mostly false (82% confidence)");
    expect(text).toContain("1. [False] It is 10 km deep");
    expect(text).toContain("Video: https://tiktok.com/v/1");
    expect(text).not.toMatch(/\n{3,}/);
  });
});
