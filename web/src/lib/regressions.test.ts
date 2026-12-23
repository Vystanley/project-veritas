import { afterEach, describe, expect, it, vi } from "vitest";
import { runDemoCheck } from "./api";
import { checkVideoUrl } from "./url";
import { reportToText } from "./report";
import { parseVerdict } from "./verdict";
import cases from "./verdict_cases.json";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("web and Python verdict parity", () => {
  it("explains an abstention", () => {
    expect(parseVerdict("Unable to Determine").label).toBe("Insufficient evidence");
  });
  for (const [raw, kind] of cases) {
    it(String(raw) + " becomes " + kind, () => expect(parseVerdict(raw).kind).toBe(kind));
  }
});

it("copies only claim citations and preserves case-sensitive paths", () => {
  const sources = ["A", "a", "unused"].map(path => ({ title: path, description: "", url: "https://example.org/" + path }));
  const text = reportToText({
    overall_verdict: "Unverified", confidence_score: 78, transcript: "", video_url: "", summary: "",
    claims: [{ is_primary: true, claim: "Claim", verdict: "True", explanation: "", sources: [sources[1].url, "https://other.example"] }],
    sources,
  }, "example");
  expect(text).toContain("Main claim · [True] Claim [1]");
  expect(text).toContain("[1] https://example.org/a");
  expect(text).not.toMatch(/\/A|unused|other\.example|confidence/);
});

it.each(["https://name@x.com/video", "https://x.com:3000/page", "x.com/" + "a".repeat(2050)])
("rejects links outside backend limits", url => expect(checkVideoUrl(url).ok).toBe(false));

it("does not submit an already cancelled scan", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const c = new AbortController();
  c.abort();
  await expect(runDemoCheck("video", { signal: c.signal })).rejects.toMatchObject({name: "AbortError"});
  expect(fetch).not.toHaveBeenCalled();
});

it("ends a stalled submission without repeating it", async () => {
  vi.useFakeTimers();
  const fetch = vi.fn((_, { signal }) => new Promise((_, reject) => {
    signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
  }));
  vi.stubGlobal("fetch", fetch);
  const check = expect(runDemoCheck("video", {timeoutMs: 200})).rejects.toThrow("Timed out");
  await vi.advanceTimersByTimeAsync(201);
  await check;
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("respects rate limits without repeating the submission or polling", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json({job_id:"id"}))
    .mockResolvedValueOnce(Response.json({detail:"Daily limit"}, {status:429}));
  vi.stubGlobal("fetch", fetch);
  await expect(runDemoCheck("video", { intervalMs: 1 })).rejects.toThrow("Daily limit");
  expect(fetch).toHaveBeenCalledTimes(2);
});

it("waits out a server that goes quiet for a minute, but not forever", async () => {
  vi.useFakeTimers();
  let down = 0;
  const reply = (body: unknown) => ({ ok: true, status: 200, json: async () => body });
  const fetch = vi.fn(async (_url: string, init?: RequestInit) => {
    if (init?.method === "POST") { down = Date.now() + 60_000; return reply({ job_id: "a" }); }
    if (Date.now() < down) throw new TypeError("Failed to fetch");
    return reply({ job_id: "a", status: "completed", progress: 100 });
  });
  vi.stubGlobal("fetch", fetch);
  const done = expect(runDemoCheck("video")).resolves.toMatchObject({ status: "completed" });
  await vi.advanceTimersByTimeAsync(70_000);
  await done;

  fetch.mockImplementation(async (_url, init) => {
    if (init?.method === "POST") return reply({ job_id: "b" });
    throw new TypeError("Failed to fetch");
  });
  const gaveUp = expect(runDemoCheck("video")).rejects.toThrow("Couldn't reach");
  await vi.advanceTimersByTimeAsync(120_000);
  await gaveUp;
});
