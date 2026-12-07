export type Platform = "TikTok" | "Instagram" | "YouTube" | "Facebook" | "X" | "LinkedIn";

// Hostnames are matched exactly or as a subdomain ("www.", "m.", "vm." ...),
// never by substring: "netflix.com" must not pass as "x.com".
const PLATFORM_HOSTS: Record<string, Platform> = {
  "tiktok.com": "TikTok",
  "instagram.com": "Instagram",
  "youtube.com": "YouTube",
  "youtu.be": "YouTube",
  "facebook.com": "Facebook",
  "fb.watch": "Facebook",
  "x.com": "X",
  "twitter.com": "X",
  "linkedin.com": "LinkedIn",
};

export type UrlCheck =
  | { ok: true; url: string; platform: Platform }
  | { ok: false; error: string };

export function detectPlatform(hostname: string): Platform | null {
  const host = hostname.toLowerCase().replace(/\.$/, "");
  for (const [domain, platform] of Object.entries(PLATFORM_HOSTS)) {
    if (host === domain || host.endsWith(`.${domain}`)) return platform;
  }
  return null;
}

export function checkVideoUrl(input: string): UrlCheck {
  let raw = input.trim();
  if (!raw) return { ok: false, error: "Paste a link to a video first." };

  // People often copy links without the scheme ("tiktok.com/@user/video/...").
  if (!/^[a-z][a-z\d+.-]*:\/\//i.test(raw)) raw = `https://${raw}`;

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    return { ok: false, error: "That doesn't look like a link. Copy the full address of the video." };
  }

  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    return { ok: false, error: "Only web links (https://…) are supported." };
  }

  const platform = detectPlatform(parsed.hostname);
  if (!platform) {
    return {
      ok: false,
      error: "Veritas reads TikTok, Instagram, X, Facebook, YouTube and LinkedIn videos. This link is from somewhere else.",
    };
  }

  return { ok: true, url: parsed.toString(), platform };
}

/** "https://www.tiktok.com/@a/video/1" -> "tiktok.com" */
export function displayHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
