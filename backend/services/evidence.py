"""Pure result validation. No model calls, database or API credentials required."""

import math
from urllib.parse import urlsplit


_LABELS = {
    "True": ("true", "accurate", "correct"),
    "Mostly True": ("mostly true",),
    "Partially True": ("partially true", "partly true", "mixed", "misleading",
                       "partially false", "partly false", "half true", "half"),
    "Mostly False": ("mostly false",),
    "False": ("false", "inaccurate", "incorrect", "fabricated"),
}
ALIASES = {alias: label for label, aliases in _LABELS.items() for alias in aliases}
UNKNOWN = "Unable to Determine"


def canonical_verdict(raw):
    if not isinstance(raw, str):
        return UNKNOWN
    key = " ".join(raw.lower().replace("-", " ").split())
    return ALIASES.get(key, UNKNOWN)


def source_host(url):
    """Only permit ordinary HTTP(S) links from the search pool."""
    if not isinstance(url, str) or "\\" in url or any(c.isspace() for c in url):
        return ""
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or parts.username is not None:
            return ""
        _ = parts.port  # reject malformed ports
        return (parts.hostname or "").rstrip(".").lower()
    except ValueError:
        return ""


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def prepare_report(parsed, pool):
    """Keep only claim-level evidence and abstain if none can be resolved."""
    if not isinstance(parsed, dict) or not isinstance(parsed.get("claims"), list):
        raise ValueError("Invalid fact-check response")
    valid = [s for s in pool if source_host(s.get("url"))]
    lookup = {k: s["url"] for s in valid for k in (s["id"], s["url"])}
    cited = set()
    claims = []
    for item in parsed["claims"]:
        if not isinstance(item, dict) or not _text(item.get("claim")):
            continue
        refs = item.get("sources")
        if isinstance(refs, str):
            refs = [refs]
        urls = []
        for ref in refs if isinstance(refs, list) else []:
            url = lookup.get(_text(ref))
            if url and url not in urls:
                urls.append(url)
                cited.add(url)
        claims.append({
            "claim": item["claim"].strip(),
            "verdict": canonical_verdict(item.get("verdict")) if urls else UNKNOWN,
            "explanation": _text(item.get("explanation")) if urls else
                           "No matching citation was returned for this claim.",
            "sources": urls,
        })

    sources = []
    for source in valid:
        if source["url"] in cited:
            cited.remove(source["url"])
            sources.append({k: _text(source.get(k)) for k in ("title", "url", "description")})

    verdict = canonical_verdict(parsed.get("overall_verdict"))
    summary = _text(parsed.get("summary"))
    if not sources or all(c["verdict"] == UNKNOWN for c in claims):
        verdict = UNKNOWN
        summary = ("There was not enough cited evidence to establish a verdict."
                   if claims else "No checkable claims were identified.")
    elif any(not c["sources"] for c in claims):
        verdict = UNKNOWN
        summary = "Some claims lack cited evidence. Review the individual findings below."

    score = parsed.get("confidence_score")
    if type(score) not in (int, float) or not 0 <= score <= 100 or verdict == UNKNOWN:
        score = 0
    return {"overall_verdict": verdict, "confidence_score": math.floor(score + 0.5),
            "summary": summary, "claims": claims, "sources": sources}
