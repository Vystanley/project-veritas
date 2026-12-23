"""Pure result validation. No model calls, database or API credentials required."""

import math
import re
import unicodedata
from urllib.parse import urlsplit


UNCITED_CONFIDENCE_CAP = 40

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


def _normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _supported_reference(ref, by_id):
    """Require an actual excerpt from the cited ID. This does not prove entailment."""
    if not isinstance(ref, dict):
        return ""
    source = by_id.get(_text(ref.get("id")).strip("[]").upper())
    quote = _normalize(_text(ref.get("quote")))
    if not source or not 10 <= len(quote) <= 160 or len(quote.split()) < 3:
        return ""
    for field, size in (("title", 90), ("description", 360)):
        text = _normalize(_text(source.get(field))[:size])
        if re.search(r"(?<!\w)" + re.escape(quote) + r"(?!\w)", text):
            return source["url"]
    return ""


def prepare_report(parsed, pool):
    """Validate citation membership separately from the factual rating."""
    if not isinstance(parsed, dict):
        raise ValueError("Invalid fact-check response")
    # Older reports use a flat list with a separate overall verdict.
    structured = "main" in parsed
    if structured:
        main = parsed["main"]
        details = parsed.get("details")
        if main is None:
            items = []
        elif isinstance(main, dict) and _text(main.get("claim")):
            items = [main] + (details[:2] if isinstance(details, list) else [])
        else:
            raise ValueError("Malformed main claim")
    else:
        items = parsed.get("claims")
        if not isinstance(items, list):
            raise ValueError("Invalid fact-check response")
    valid = [s for s in pool if source_host(s.get("url"))]
    by_id = {s['id']: s for s in valid}
    lookup = {k: s["url"] for s in valid for k in (s["id"], s["url"])}
    cited = set()
    claims = []
    for item in items:
        if not isinstance(item, dict) or not _text(item.get("claim")):
            continue
        refs = item.get("sources")
        if isinstance(refs, (str, dict)):
            refs = [refs]
        urls = []
        excerpts = {}
        for ref in refs if isinstance(refs, list) else []:
            if structured:
                url = _supported_reference(ref, by_id)
            else:
                key = _text(ref)
                url = lookup.get(key) or lookup.get(key.strip("[]").upper())
            if url and url not in urls:
                urls.append(url)
                cited.add(url)
                if structured:
                    excerpts[url] = " ".join(ref["quote"].split())
        claims.append({
            "is_primary": structured and not claims,
            "claim": item["claim"].strip(),
            "verdict": canonical_verdict(item.get("verdict")),
            "explanation": _text(item.get("explanation")),
            "sources": urls,
            "excerpts": excerpts,
        })

    sources = []
    for source in valid:
        if source["url"] in cited:
            cited.remove(source["url"])
            sources.append({k: _text(source.get(k)) for k in ("title", "url", "description")})

    verdict = canonical_verdict(parsed.get("overall_verdict"))
    if structured and claims:
        verdict = claims[0]["verdict"]
    summary = _text(parsed.get("summary"))
    if not claims:
        verdict = UNKNOWN
        summary = summary or "No checkable claims were identified."
    elif verdict == UNKNOWN:
        summary = summary or "The main claim could not be verified from the available evidence."
    elif structured and not claims[0]["sources"]:
        summary = "No matching citation for the main claim. " + summary
    elif not sources:
        summary = "Model assessment without a verified citation. " + summary
    elif any(not c["sources"] for c in claims):
        summary = summary + " Some details have no matching citation."

    score = parsed.get("confidence_score")
    if type(score) not in (int, float) or not 0 <= score <= 100 or verdict == UNKNOWN:
        score = 0
    if structured and claims and not claims[0]["sources"]:
        # Nothing checkable backs the main verdict, so it can't look certain.
        # This is also what a video that talks the model into "True" gets.
        score = min(score, UNCITED_CONFIDENCE_CAP)
    return {"overall_verdict": verdict, "confidence_score": math.floor(score + 0.5),
            "summary": summary, "claims": claims, "sources": sources}
