import { describe, expect, it } from "vitest";
import { checkVideoUrl, detectPlatform, displayHost } from "./url";

describe("detectPlatform", () => {
  it.each([
    ["www.tiktok.com", "TikTok"],
    ["vm.tiktok.com", "TikTok"],
    ["youtu.be", "YouTube"],
    ["m.youtube.com", "YouTube"],
    ["x.com", "X"],
    ["mobile.twitter.com", "X"],
    ["fb.watch", "Facebook"],
  ])("%s -> %s", (host, platform) => {
    expect(detectPlatform(host)).toBe(platform);
  });

  it("does not match lookalike domains", () => {
    expect(detectPlatform("netflix.com")).toBeNull();
    expect(detectPlatform("tiktok.com.evil.io")).toBeNull();
    expect(detectPlatform("notyoutube.com")).toBeNull();
  });
});

describe("checkVideoUrl", () => {
  it("rejects empty input", () => {
    expect(checkVideoUrl("   ").ok).toBe(false);
  });

  it("adds a missing scheme", () => {
    const res = checkVideoUrl("tiktok.com/@user/video/123");
    expect(res).toEqual({ ok: true, url: "https://tiktok.com/@user/video/123", platform: "TikTok" });
  });

  it("rejects non-web schemes", () => {
    expect(checkVideoUrl("javascript:alert(1)").ok).toBe(false);
    expect(checkVideoUrl("ftp://tiktok.com/video").ok).toBe(false);
  });

  it("rejects unsupported sites", () => {
    expect(checkVideoUrl("https://vimeo.com/123").ok).toBe(false);
  });

  it("trims whitespace", () => {
    const res = checkVideoUrl("  https://youtu.be/abc  ");
    expect(res.ok && res.url).toBe("https://youtu.be/abc");
  });
});

describe("displayHost", () => {
  it("strips www", () => {
    expect(displayHost("https://www.bbc.co.uk/news/1")).toBe("bbc.co.uk");
  });
  it("returns input when it is not a URL", () => {
    expect(displayHost("not a url")).toBe("not a url");
  });
});
