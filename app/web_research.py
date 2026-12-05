"""
Live research for agent001: what the web says NOW, fetched at the moment of the run, not what the LLM remembers.

Before 2026-12-05 agent001 only asked the LLM for "facts" and "sources": both came from the model's memory
(the Riemann video of 2026-12 was written that way; its URLs were never opened). Now:

  1. gather(topic)  searches Wikipedia (French, then English) through its public API and reads the articles
                    found (plain text, the history sections kept): the dossier the LLM must work from.
  2. the LLM writes research.json from that dossier only (agent001 puts it in its prompt).
  3. verify_sources(sources)  opens every URL the LLM cites: each source gets "verified": true (the page
                    answered 2xx/3xx at the time of the run) or false, and "fetched_live": true when it is one
                    of the dossier's pages.

research.json records it all in "live_research": {"queried_at", "queries", "pages": [{title, url, chars}],
"verified", "unverified", "error"}: the proof, run by run, that the research was done live.

No key needed. No personal detail is sent: a generic User-Agent, the topic as the only query.
Offline or Wikipedia down: gather() returns an empty dossier with "error", agent001 falls back to the LLM's
memory and says so (status not_healthy, "live_research.error").
"""

import re
from datetime import datetime, timezone

USER_AGENT = "breeze-edu-research/1.0 (educational video pipeline)"
TIMEOUT = 12
LANGS = ("fr", "en")
MAX_PAGES = 4              # articles read per run
MAX_CHARS = 9000           # of each article, in the dossier (the history sections first in story mode)
HISTORY_TITLES = re.compile(r"histo|origine|découverte|chronolog|history|origin|discover|background|contexte",
                            re.IGNORECASE)


def _get(url, params=None):
    import requests
    response = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    response.raise_for_status()
    return response


def search(query, lang="fr", limit=3):
    """The titles of the Wikipedia articles that best match `query`."""
    data = _get(f"https://{lang}.wikipedia.org/w/api.php",
                {"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": limit}).json()
    return [hit["title"] for hit in data.get("query", {}).get("search", [])]


def article(title, lang="fr"):
    """(plain text, canonical URL) of a Wikipedia article."""
    data = _get(f"https://{lang}.wikipedia.org/w/api.php",
                {"action": "query", "prop": "extracts|info", "explaintext": 1, "inprop": "url",
                 "titles": title, "format": "json", "redirects": 1}).json()
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    return page.get("extract") or "", page.get("fullurl") or f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}"


def sections(text):
    """[(heading, body)] of a Wikipedia plain-text extract ("== Histoire ==" lines)."""
    parts = re.split(r"\n(={2,4})\s*(.+?)\s*\1\n", "\n" + text)
    out = [("Introduction", parts[0].strip())]
    for i in range(1, len(parts) - 2, 3):
        out.append((parts[i + 1], parts[i + 2].strip()))
    return [(h, b) for h, b in out if b]


def condense(text, story=False, limit=MAX_CHARS):
    """The article cut to `limit` characters: the introduction, then (story mode) the history sections first."""
    parts = sections(text)
    if story:
        parts = parts[:1] + sorted(parts[1:], key=lambda p: not HISTORY_TITLES.search(p[0]))
    out, size = [], 0
    for heading, body in parts:
        chunk = f"## {heading}\n{body}"
        if size + len(chunk) > limit:
            chunk = chunk[:max(0, limit - size)]
        if chunk:
            out.append(chunk)
            size += len(chunk)
        if size >= limit:
            break
    return "\n\n".join(out)


def gather(topic, story=False, max_pages=MAX_PAGES):
    """The live dossier on `topic`: {"queried_at", "queries", "pages": [{title, url, lang, text}], "error"}.
    French articles first, then English (often richer on history)."""
    dossier = {"queried_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "queries": [],
               "pages": [], "error": None}
    queries = [topic] + ([f"histoire {topic}"] if story else [])
    seen = set()
    try:
        for lang in LANGS:
            for query in queries:
                dossier["queries"].append(f"{lang}:{query}")
                for title in search(query, lang, limit=2):
                    if len(dossier["pages"]) >= max_pages or (lang, title) in seen:
                        continue
                    seen.add((lang, title))
                    text, url = article(title, lang)
                    if len(text) > 300:
                        dossier["pages"].append({"title": title, "url": url, "lang": lang,
                                                 "text": condense(text, story)})
            if len(dossier["pages"]) >= max_pages:
                break
    except Exception as exc:                     # offline, DNS, HTTP error, bad JSON: said, never hidden
        dossier["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    return dossier


def dossier_text(dossier):
    """The dossier as the LLM reads it."""
    return "\n\n".join(f"### SOURCE {i}: {p['title']} ({p['url']})\n{p['text']}"
                       for i, p in enumerate(dossier.get("pages", []), 1))


def check_url(url):
    """True when the page answers (2xx/3xx) now."""
    import requests
    try:
        r = requests.head(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, allow_redirects=True)
        if r.status_code in (403, 405, 501):     # sites that refuse HEAD: ask for the page
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, stream=True)
            r.close()
        return r.status_code < 400
    except Exception:
        return False


def verify_sources(sources, dossier, checker=None):
    """Every source stamped "verified" (opened now) and "fetched_live" (read in the dossier)."""
    checker = checker or check_url
    live = {p["url"].rstrip("/") for p in dossier.get("pages", [])}
    for s in sources:
        url = str(s.get("url", "")).rstrip("/")
        s["fetched_live"] = url in live
        s["verified"] = True if s["fetched_live"] else checker(s["url"])
    return sources


def summary(dossier, sources):
    """What research.json keeps of the live research (no article text: the URLs are enough to check)."""
    return {"queried_at": dossier.get("queried_at"), "queries": dossier.get("queries", []),
            "pages": [{"title": p["title"], "url": p["url"], "chars": len(p["text"])} for p in dossier.get("pages", [])],
            "verified": sum(1 for s in sources if s.get("verified")),
            "unverified": [s["url"] for s in sources if not s.get("verified")],
            "error": dossier.get("error")}
