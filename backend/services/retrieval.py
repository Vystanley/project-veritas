"""Select short, on-topic excerpts locally, before assigning citation IDs."""

from html import unescape
import re
from urllib.parse import urlsplit

from services.evidence import source_host

_STOP = set("""the and this that from have has for was were are with what how does did why
can will into about video post screen speech claim true false fact check facts news latest
more when where which their they there said says after before than some most also other""".split())


def _words(text):
    return {w for w in re.findall(r"[^\W_]+", text.casefold())
            if (len(w) > 2 or w.isdigit()) and w not in _STOP}


def _clean(text):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", str(text or ""))).split())


def _excerpt(body, terms):
    if len(body) <= 360:
        return body
    starts = [0] + [m.end() for m in re.finditer(r"[.!?]\s+", body)]
    best = max(starts, key=lambda i: len(terms & _words(body[i:i + 360])))
    return body[best:best + 360].strip()


def select_sources(results, queries, focus):
    """Favor direct matches and diverse hosts. Overlap is a filter, not proof."""
    query_words = [_words(q) for q in queries]
    terms = _words(focus) | set().union(*query_words)
    candidates = []
    for result in results:
        url = (result.get("url") or "").strip()
        host = source_host(url)
        if not host:
            continue
        title = _clean(result.get("title"))[:90]
        body = _excerpt(_clean(result.get("body"))[:2500], terms)
        if not body or "(disambiguation)" in title.casefold():
            continue
        words = _words(title + " " + body)
        overlap = terms & words
        topical = max((len(q & words) / len(q) for q in query_words if q), default=0)
        if not overlap or (len(overlap) < 2 and topical < 1):
            continue
        score = 4 * topical + len(terms & _words(title)) + min(8, len(overlap))
        if host.endswith((".gov", ".edu", ".int")):
            score += 1
        candidates.append((score, host, dict(title=title, url=url, description=body,
                                            date=_clean(result.get("date"))[:16])))
    pool, hosts, seen = [], {}, set()
    for _, host, item in sorted(candidates, key=lambda row: -row[0]):
        key = (host, urlsplit(item["url"]).path.rstrip("/"), item["description"][:65].casefold())
        if key in seen or hosts.get(host, 0) >= 3:
            continue
        seen.add(key)
        hosts[host] = hosts.get(host, 0) + 1
        pool.append(dict(id=f"S{len(pool)+1}", **item))
        if len(pool) == 7:
            break
    return pool
