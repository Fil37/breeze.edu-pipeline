"""
Live research for agent001: what the web says NOW, fetched at the moment of the run, not what the LLM remembers.

Before 2026-12-05 agent001 only asked the LLM for "facts" and "sources": both came from the model's memory
(the Riemann video of 2026-12 was written that way; its URLs were never opened). Now:

  1. gather(topic)  builds the dossier the LLM must work from (2026-12-07, the user: "pourquoi il n'y a que
                    Wikipedia ?", with research_planner's ways of searching):
                    - your own sources first: files put in app/assets/sources/ or app/assets/sources/<domain>/
                      (.txt, .md, .html, .pdf) whose name or beginning shares a word with the topic;
                    - Wikipedia: the article of that exact title, then only the search hits that are about it (their
                      title holds every word of the query and more, no other meaning in brackets: "La Loupe", "Loupe
                      (software)", "Sylvie Retailleau" were read for "Loupe" and "Transistor en commutation");
                      the English article is the French one's own translation (its interlanguage link), never a
                      search for the French words on the English Wikipedia;
                    - official pages and datasheets of the channel's domain, chosen by keyword (settings.json
                      "research"."seeds": service-public.fr's tax tables, INSEE's definitions, onsemi's transistor
                      datasheets), with the configured robots.txt check applied to public-page fetches;
                    - the German channel: gather_episode(episode), Lingolia's grammar pages and the DWDS and
                      French Wiktionary entries of the episode's German words;
                    - for the sciences, the abstracts of papers on OpenAlex and HAL (public APIs, no key), each
                      paper with a DOI checked on Crossref: published (journal, proceedings, book), preprint, or a
                      deposit (Zenodo, arXiv: not a published paper), said in the dossier and in research.json;
                    - in story mode, the Wikidata item of the first French article: its dates, who it is named
                      after or was discovered by, and their lifetimes, as a page the facts can quote.
                    A page or file read is kept in app/instance/research_library/ and reused for "library_days".
  2. the LLM writes research.json from that dossier only (agent001 puts it in its prompt), each fact with the exact
     sentence it comes from ("quote").
  3. verify_facts(research, dossier)  keeps a fact only if its quote is really in the page it cites (25 characters
                    or more) and every figure of the fact is in that quote (research_planner's QUOTE_FOUND and
                    NUMBER_IN_QUOTE); the others go to "unsourced_facts" with the reason, and the script never says them.
  4. verify_sources(sources)  opens every URL the LLM cites: each source gets "verified": true (the page
                    answered 2xx/3xx at the time of the run) or false, and "fetched_live": true when it is one
                    of the dossier's pages.

research.json records it all in "live_research": {"queried_at", "queries", "pages": [{title, url, kind, chars}],
"verified", "unverified", "facts_kept", "facts_dropped", "fact_check_status" (ran / not_run), "error"}: the proof,
run by run, that the research was done live.

No key needed. No personal detail is sent: a generic User-Agent, the topic as the only query.
Offline or Wikipedia down: gather() returns an empty dossier with "error", agent001 falls back to the LLM's
memory and says so (status not_healthy, "live_research.error").
"""

import hashlib
import html as html_lib
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.parse import quote as url_quote, unquote, urlparse

from app.untrusted import strip_hidden, visible_chars

USER_AGENT = "breeze-edu-research/1.0 (educational video pipeline)"
TIMEOUT = 12
LANGS = ("fr", "en")
MAX_PAGES = 4              # articles read per run
MAX_CHARS = 9000           # of each article, in the dossier (the history sections first in story mode)
EXTRA_CHARS = 6000         # of an official page, a datasheet or one of your files
MAX_EXTRA = 5              # pages besides Wikipedia: your files, official pages, papers
PAPERS = 2                 # abstracts per academic source (OpenAlex, HAL)
QUOTE_MIN = 25             # characters: a shorter "quote" proves nothing (research_planner's QUOTE_FOUND)
ACADEMIC_DOMAINS = ("electronics", "physics_math", "math")
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_DIR = os.path.join(BASE_DIR, "app", "assets", "sources")
LIBRARY_DIR = os.path.join(BASE_DIR, "app", "instance", "research_library")
FILE_TYPES = (".txt", ".md", ".html", ".htm", ".pdf")
STOP = {"le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "et", "en", "au", "aux", "a", "à", "sur", "dans",
        "par", "pour", "the", "of", "and", "in", "on", "to"}
HISTORY_TITLES = re.compile(r"histo|origine|découverte|chronolog|history|origin|discover|background|contexte",
                            re.IGNORECASE)


REFUSED = {}               # host: requests refused (429) to the end, in a row


def _get(url, params=None):
    """HOST_REFUSES (seen in research_planner on 2026-12-21: 41 minutes of waits on a quota used up): no wait when the
    site asks for more than the waits left, nor after 2 requests in a row refused to the end."""
    import requests
    host = urlparse(url).netloc.lower()
    tries = 1 if REFUSED.get(host, 0) >= 2 else 3
    for attempt in range(tries):                 # 429: too many requests; wait what the site asks, 30 s at most
        response = requests.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        asked = str(response.headers.get("Retry-After") or "")
        asked = int(asked) if asked.isdigit() else 0
        if response.status_code != 429 or attempt == tries - 1 or asked > 30 * (tries - 1 - attempt):
            break
        time.sleep(min(asked or 5 * (attempt + 1), 30))
    REFUSED[host] = REFUSED.get(host, 0) + 1 if response.status_code == 429 else 0
    response.raise_for_status()
    return response


def fold(text):
    """Lowercase, no accents, one space: what two texts are compared on."""
    text = re.sub(r"[’‘'`´ʼ]", " ", str(text or ""))           # before the accents go: ’ is not ASCII
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(text.split())


def words_of(text):
    return [w for w in re.findall(r"[a-z0-9]+", fold(text)) if w not in STOP and len(w) > 1]


def about(title, query):
    """Whether a search hit is about the query (see the module's docstring): its title is the query, or holds every
    word of it and more, with no other meaning in brackets."""
    t, q = fold(title), fold(query)
    if t == q:
        return True
    tw, qw = set(words_of(title)), set(words_of(query))
    if not qw or not qw <= tw or tw == qw:
        return False
    return "(" not in title or "(" in query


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


def english_title(title):
    """The English Wikipedia's article on the same subject (the French article's interlanguage link), or None."""
    data = _get("https://fr.wikipedia.org/w/api.php", {"action": "query", "prop": "langlinks", "lllang": "en",
                                                       "titles": title, "format": "json", "redirects": 1}).json()
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    links = page.get("langlinks") or []
    return links[0].get("*") if links else None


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


def wikipedia_pages(topic, story, max_pages, dossier, seen):
    """The French article on the topic and the hits about it, then the English article of the first one."""
    queries = [topic] + ([f"histoire {topic}"] if story else [])
    first = None
    for query in queries:
        dossier["queries"].append(f"fr:{query}")
        for title in search(query, "fr", limit=4):
            if len(dossier["pages"]) >= max_pages or ("fr", title) in seen or not about(title, topic):
                continue
            seen.add(("fr", title))
            text, url = article(title, "fr")
            if len(text) > 300:
                dossier["pages"].append({"title": title, "url": url, "lang": "fr", "kind": "wikipedia",
                                         "text": condense(text, story)})
                first = first or title
    english = english_title(first) if first and len(dossier["pages"]) < max_pages else None
    if english and ("en", english) not in seen:
        dossier["queries"].append(f"en:{english} (interlanguage link of {first})")
        seen.add(("en", english))
        text, url = article(english, "en")
        if len(text) > 300:
            dossier["pages"].append({"title": english, "url": url, "lang": "en", "kind": "wikipedia",
                                     "text": condense(text, story)})


def library_get(url, days):
    """A page read less than `days` days ago (app/instance/research_library/), or None."""
    path = os.path.join(LIBRARY_DIR, hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
    try:
        with open(path, encoding="utf-8") as f:
            hit = json.load(f)
        when = datetime.fromisoformat(hit["fetched_at"])
    except (OSError, ValueError, KeyError):
        return None
    return hit if datetime.now(timezone.utc) - when < timedelta(days=days) else None


def library_put(url, title, text):
    os.makedirs(LIBRARY_DIR, exist_ok=True)
    path = os.path.join(LIBRARY_DIR, hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"url": url, "title": title, "text": text,
                   "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, f, ensure_ascii=False)
    os.replace(path + ".tmp", path)


ROBOTS = {}


def robots_allowed(url):
    """robots.txt of the page's site, read once a run; unreadable: allowed (as a browser would)."""
    from urllib.robotparser import RobotFileParser
    host = urlparse(url)
    root = f"{host.scheme}://{host.netloc}"
    if root not in ROBOTS:
        parser = RobotFileParser()
        try:
            parser.parse(_get(root + "/robots.txt").text.splitlines())
        except Exception:
            parser.parse([])
        ROBOTS[root] = parser
    return ROBOTS[root].can_fetch(USER_AGENT, url)


def html_text(page):
    """The readable text of an HTML page: no scripts, styles, menus or footers."""
    page = re.sub(r"(?is)<(script|style|nav|header|footer|noscript|svg)\b.*?</\1>", " ", page)
    page = strip_hidden(page)                # HIDDEN_TEXT: what a visitor does not see is not read either
    page = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|tr|section|article)>", "\n", page)
    text = visible_chars(html_lib.unescape(re.sub(r"<[^>]+>", " ", page)))
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())


def pdf_text(data, max_pages=12):
    import io
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return visible_chars("\n".join((page.extract_text() or "") for page in reader.pages[:max_pages]))


def read_page(url, days):
    """(title, text) of an official page or a PDF, from the library when read lately; public-page fetches use the
    configured robots.txt check."""
    hit = library_get(url, days)
    if hit:
        return hit["title"], hit["text"]
    if not robots_allowed(url):
        raise PermissionError(f"robots.txt forbids {url}")
    response = _get(url)
    if "pdf" in response.headers.get("Content-Type", "") or url.lower().endswith(".pdf"):
        text, title = pdf_text(response.content), os.path.basename(urlparse(url).path)
    else:
        found = re.search(r"(?is)<title>(.*?)</title>", response.text)
        title = html_lib.unescape(found.group(1)).strip() if found else url
        text = html_text(response.text)
    library_put(url, title, text)
    return title, text


def keyword_in(keyword, text):
    """Whether a keyword (one word or several) is in a text as whole words, accents and case aside."""
    return re.search(r"(?<![a-z0-9])" + re.escape(fold(keyword)) + r"(?![a-z0-9])", fold(text)) is not None


def chosen_seeds(topic, seeds, best=None):
    """The seeds whose keywords the topic names, the best first (the longest keywords matched: « prépositions de
    lieu » says more than « in »); at most `best` of them."""
    scored = []
    for seed in seeds:
        score = sum(len(fold(k)) for k in seed.get("keywords", []) if keyword_in(k, topic))
        if score:
            scored.append((score, seed))
    scored.sort(key=lambda pair: -pair[0])
    return [seed for _, seed in scored][:best]


def seed_pages(topic, domain, config, dossier, notes, best=None, cap=MAX_EXTRA):
    """The official pages and datasheets of the domain whose keywords the topic names."""
    seeds = ((config.get("seeds") or {}).get(domain) or [])
    for seed in chosen_seeds(topic, seeds, best):
        if len([p for p in dossier["pages"] if p["kind"] != "wikipedia"]) >= cap:
            break
        try:
            title, text = read_page(seed["url"], config.get("library_days", 30))
        except Exception as exc:
            notes.append(f"{seed['url']}: {type(exc).__name__}")
            continue
        dossier["queries"].append(f"{seed.get('kind', 'official')}:{seed['url']}")
        dossier["pages"].append({"title": title[:160], "url": seed["url"], "lang": seed.get("lang", "fr"),
                                 "kind": seed.get("kind", "official"),
                                 "text": text[:EXTRA_CHARS * (2 if seed.get("kind") == "grammar" else 1)]})   # a whole lesson


# The German channel (2026-12-07, the user: « trouve des sources et vérifie »): its episodes come from
# german_curriculum.json, not from an LLM's draft. Their sources: the grammar pages of settings.json
# research.seeds.language (Lingolia's French explanations of German grammar), and for the German words of the
# topic their entries in DWDS (the Berlin academy's dictionary: meaning, grammar, examples) and in the French
# Wiktionary (the meaning in French: what a false friend needs).
GERMAN_WORD = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß-]{2,}")
WORDS_PER_EPISODE = 2


def german_words(episode):
    """The German words a vocabulary episode is about (variant "vocab": a false friend, a verb and its preposition,
    a pair often confused): those of the topic that its German examples also use (the same first 4 letters:
    « kennen » and « Ich kenne »), the quoted ones first, one per stem. At most WORDS_PER_EPISODE. A grammar episode
    has none: Lingolia's pages explain its rule."""
    if episode.get("variant") != "vocab":
        return []
    examples = " ".join(str(episode.get(k) or "") for k in ("wrong_example", "right_example"))
    starts = {w.lower()[:4] for w in GERMAN_WORD.findall(examples) if len(w) >= 4}
    topic = str(episode.get("topic") or "")
    quoted = [q for q in re.findall(r"«\s*([^»]+?)\s*»", topic) if GERMAN_WORD.fullmatch(q)]
    found, stems = [], set()
    for word in quoted + GERMAN_WORD.findall(topic):
        stem = word.lower()[:4]
        if stem in starts and stem not in stems:
            found.append(word)
            stems.add(stem)
    return found[:WORDS_PER_EPISODE]


def dwds_page(word, days):
    """(title, url, text) of the word's DWDS entry, or None when DWDS has none (its page is then a search)."""
    url = "https://www.dwds.de/wb/" + url_quote(word)
    title, text = read_page(url, days)
    if title.startswith("Suche nach"):
        return None
    start = text.find("Bedeutung", text.find("Grammatik"))
    return title, url, text[max(0, start):] if start > 0 else text


def wiktionary_page(word):
    """(title, url, text) of the German part of the word's French Wiktionary entry, or None."""
    data = _get("https://fr.wiktionary.org/w/api.php", {"action": "query", "prop": "extracts", "explaintext": 1,
                                                         "titles": word, "format": "json", "redirects": 1}).json()
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    text = page.get("extract") or ""
    start = text.find("== Allemand ==")
    if start < 0:
        return None
    end = re.search(r"\n== (?!Allemand)[^=]+ ==", text[start + 5:])
    title = page.get("title") or word
    return (f"{title} (Wiktionnaire)", f"https://fr.wiktionary.org/wiki/{url_quote(title)}",
            text[start:start + 5 + end.start()] if end else text[start:])


def gather_episode(episode, config=None):
    """The live dossier of a German episode (see above): {"queried_at", "queries", "pages", "notes", "error"}."""
    config = config or {}
    days = config.get("library_days", 30)
    dossier = {"queried_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "queries": [],
               "pages": [], "notes": [], "error": None}
    topic = str(episode.get("topic") or "")
    user_pages(topic, "language", dossier, dossier["notes"])
    seed_pages(topic, "language", config, dossier, dossier["notes"], best=2, cap=8)
    for word in german_words(episode):
        for name, fetch in (("dwds", lambda w: dwds_page(w, days)), ("wiktionary", wiktionary_page)):
            dossier["queries"].append(f"{name}:{word}")
            try:
                found = fetch(word)
            except Exception as exc:
                dossier["notes"].append(f"{name} {word}: {type(exc).__name__}")
                continue
            if found and len(found[2]) > 150:
                dossier["pages"].append({"title": found[0][:160], "url": found[1], "lang": "de" if name == "dwds" else "fr",
                                         "kind": "dictionary", "text": found[2][:EXTRA_CHARS]})
    if not dossier["pages"]:
        dossier["error"] = "no source found for this episode" + (f" ({'; '.join(dossier['notes'])[:200]})" if dossier["notes"] else "")
    return dossier


def openalex_abstract(index):
    """OpenAlex gives an abstract as {word: [positions]}: the text back in order."""
    words = sorted((pos, word) for word, places in (index or {}).items() for pos in places)
    return " ".join(word for _, word in words)


def paper_pages(topic, dossier, notes):
    """Abstracts from OpenAlex and HAL (public APIs, no key): what the research literature says of the topic."""
    found = []
    try:
        data = _get("https://api.openalex.org/works", {"search": topic, "filter": "has_abstract:true",
                                                       "per-page": PAPERS, "select": "id,doi,title,abstract_inverted_index,publication_year"}).json()
        dossier["queries"].append(f"openalex:{topic}")
        for work in data.get("results") or []:
            text = openalex_abstract(work.get("abstract_inverted_index"))
            if work.get("title") and len(text) > 200:
                found.append({"title": f"{work['title']} ({work.get('publication_year')})"[:200],
                              "url": work.get("doi") or work.get("id"), "lang": "en", "kind": "paper", "text": text[:EXTRA_CHARS]})
    except Exception as exc:
        notes.append(f"OpenAlex: {type(exc).__name__}")
    try:
        data = _get("https://api.archives-ouvertes.fr/search/", {"q": topic, "rows": PAPERS, "wt": "json",
                                                                 "fl": "title_s,abstract_s,uri_s,producedDateY_i"}).json()
        dossier["queries"].append(f"hal:{topic}")
        for doc in (data.get("response") or {}).get("docs") or []:
            title = (doc.get("title_s") or [""])[0]
            text = " ".join(doc.get("abstract_s") or [])
            if title and len(text) > 200:
                found.append({"title": f"{title} ({doc.get('producedDateY_i')})"[:200], "url": doc.get("uri_s"),
                              "lang": "fr", "kind": "paper", "text": text[:EXTRA_CHARS]})
    except Exception as exc:
        notes.append(f"HAL: {type(exc).__name__}")
    wanted = set(words_of(topic))
    for page in found:                         # a paper whose title shares no word with the topic: not about it
        if set(words_of(page["title"])) & wanted and len([p for p in dossier["pages"] if p["kind"] != "wikipedia"]) < MAX_EXTRA:
            dossier["pages"].append(page)


# Crossref (2026-12-07, the user picked it from public-apis): is a DOI a published paper or only a deposit? The Riemann
# dossier of 2026-12-07 had a Zenodo deposit read like any paper. Crossref registers what publishers publish; Zenodo,
# arXiv and other repositories register their DOIs with DataCite, so Crossref answers 404 for them.
PUBLISHED_TYPES = {"journal-article", "proceedings-article", "book-chapter", "book", "monograph", "edited-book",
                   "reference-entry", "book-part", "report"}
DEPOSIT_PREFIXES = {"10.5281": "Zenodo", "10.48550": "arXiv", "10.6084": "figshare", "10.17605": "OSF",
                    "10.31219": "OSF Preprints", "10.1101": "bioRxiv / medRxiv", "10.20944": "Preprints.org"}
DOI = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.IGNORECASE)


def doi_of(url):
    match = DOI.search(unquote(str(url or "")))
    return match.group(1).rstrip(".,;)") if match else None


def publication(doi):
    """What Crossref says of a DOI: {"doi", "status": "published" | "preprint" | "deposit" | "unknown", "venue",
    "year", "type"}. "published": a journal, proceedings or book (a publisher's; peer review is the usual rule there,
    not a proof); "preprint": posted before review; "deposit": a repository (Zenodo, arXiv...: not in Crossref)."""
    out = {"doi": doi, "status": "unknown", "venue": None, "year": None, "type": None}
    prefix = doi.split("/", 1)[0]
    try:
        work = _get(f"https://api.crossref.org/works/{url_quote(doi, safe='/')}").json().get("message") or {}
    except Exception as exc:
        if getattr(getattr(exc, "response", None), "status_code", None) == 404:
            out["status"] = "deposit"
            out["venue"] = DEPOSIT_PREFIXES.get(prefix, "a repository (not registered by a publisher)")
        return out
    out["type"] = work.get("type")
    out["venue"] = ((work.get("container-title") or []) + [work.get("publisher")])[0]
    parts = ((work.get("published") or work.get("issued") or {}).get("date-parts") or [[None]])[0]
    out["year"] = parts[0] if parts else None
    out["status"] = ("published" if out["type"] in PUBLISHED_TYPES else "preprint" if out["type"] == "posted-content"
                     else "deposit" if prefix in DEPOSIT_PREFIXES else "unknown")
    return out


def publication_note(pub):
    """How the dossier and research.json say it, for the LLM and for the user."""
    if not pub:
        return ""
    return {"published": f"published in {pub['venue']}" + (f", {pub['year']}" if pub.get("year") else ""),
            "preprint": "a preprint, not yet published: never present it as an established result",
            "deposit": f"a deposit on {pub['venue']}, not a published paper: never present it as an established result",
            }.get(pub["status"], "publication not confirmed by Crossref")


def stamp_publications(pages, notes):
    """Each paper of the dossier with a DOI gets its Crossref status (one call per DOI)."""
    for page in pages:
        doi = doi_of(page.get("url")) if page.get("kind") == "paper" else None
        if doi:
            page["publication"] = publication(doi)
            if page["publication"]["status"] == "unknown":
                notes.append(f"Crossref: {doi} not confirmed")


# Wikidata (2026-12-07): in story mode, who the subject is named after, who discovered or made it, and their dates,
# as a page of the dossier the facts can quote (the dates of a story checked, not remembered).
PEOPLE_PROPS = {"P61": "découvert ou inventé par", "P138": "nommé d'après", "P170": "créé par", "P50": "écrit par"}
DATE_PROPS = {"P575": "date de découverte ou d'invention", "P571": "date de création", "P577": "date de publication"}
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
          "décembre")
MAX_PEOPLE = 5


def wikidata_date(value):
    """A Wikidata time in French at its precision: "17 septembre 1826", "septembre 1826", "1859", or None."""
    match = re.match(r"([+-])(\d+)-(\d\d)-(\d\d)", str((value or {}).get("time") or ""))
    if not match:
        return None
    sign, year, month, day = match.groups()
    year = str(int(year)) + (" av. J.-C." if sign == "-" else "")
    precision = (value or {}).get("precision", 9)
    if precision >= 11 and int(day):
        return f"{1 if int(day) == 1 else int(day)}{'er' if int(day) == 1 else ''} {MONTHS[int(month) - 1]} {year}"
    if precision == 10 and int(month):
        return f"{MONTHS[int(month) - 1]} {year}"
    return year if precision >= 9 else None


def claim_values(claims, prop):
    return [c.get("mainsnak", {}).get("datavalue", {}).get("value") for c in claims.get(prop) or []
            if c.get("mainsnak", {}).get("datavalue")]


def wikidata_entities(**params):
    data = _get("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "props": "labels|claims",
                                                       "languages": "fr|en", "format": "json", **params}).json()
    return {q: e for q, e in (data.get("entities") or {}).items() if "missing" not in e}


def label(entity):
    labels = entity.get("labels") or {}
    return (labels.get("fr") or labels.get("en") or {}).get("value")


def wikidata_page(title, dossier, notes):
    """The Wikidata item of the French article `title`: its dates, the people it is tied to and their lifetimes,
    as one page of the dossier (kind "wikidata"). Nothing when the item says none of that."""
    try:
        found = wikidata_entities(sites="frwiki", titles=title)
        dossier["queries"].append(f"wikidata:{title}")
        if not found:
            return
        qid, item = next(iter(found.items()))
        claims = item.get("claims") or {}
        lines = [f"{label(item) or title} ({qid})"]
        lines += [f"{name} : {wikidata_date(v)}" for prop, name in DATE_PROPS.items()
                  for v in claim_values(claims, prop)[:1] if wikidata_date(v)]
        tied = [(name, v["id"]) for prop, name in PEOPLE_PROPS.items() for v in claim_values(claims, prop)
                if isinstance(v, dict) and v.get("id")][:MAX_PEOPLE]
        people = wikidata_entities(ids="|".join(dict.fromkeys(q for _, q in tied))) if tied else {}
        for name, q in tied:
            person = people.get(q) or {}
            pc = person.get("claims") or {}
            human = any(isinstance(v, dict) and v.get("id") == "Q5" for v in claim_values(pc, "P31"))
            born = next((wikidata_date(v) for v in claim_values(pc, "P569")), None)
            died = next((wikidata_date(v) for v in claim_values(pc, "P570")), None)
            made = next((wikidata_date(v) for v in claim_values(pc, "P571")), None)
            life = (", ".join(x for x in (f"né le {born}" if born and " " in born else f"né en {born}" if born else "",
                                          f"mort le {died}" if died and " " in died else f"mort en {died}" if died else "")
                              if x) if human else (f"fondé en {made}" if made else ""))
            lines.append(f"{name} : {label(person) or q} ({q})" + (f", {life}" if life else ""))
        if len(lines) > 1:
            dossier["pages"].append({"title": f"Wikidata : {label(item) or title}", "url": f"https://www.wikidata.org/wiki/{qid}",
                                     "lang": "fr", "kind": "wikidata", "text": ".\n".join(lines) + "."})
    except Exception as exc:
        notes.append(f"Wikidata: {type(exc).__name__}")


def short_path(path):
    """The path from the project, or whole when it is on another disk (Windows refuses to compare C: and D:)."""
    try:
        return os.path.relpath(path, BASE_DIR).replace(os.sep, "/")
    except ValueError:
        return os.path.abspath(path).replace(os.sep, "/")


def user_pages(topic, domain, dossier, notes):
    """Your files (app/assets/sources/ and app/assets/sources/<domain>/) that share a word with the topic."""
    wanted = set(words_of(topic))
    for folder in (SOURCES_DIR, os.path.join(SOURCES_DIR, domain or "")):
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not os.path.isfile(path) or not name.lower().endswith(FILE_TYPES):
                continue
            try:
                with open(path, "rb") as f:
                    data = f.read(25_000_000)
                text = (pdf_text(data) if name.lower().endswith(".pdf")
                        else html_text(data.decode("utf-8", "replace")) if name.lower().endswith((".html", ".htm"))
                        else data.decode("utf-8", "replace"))
            except Exception as exc:
                notes.append(f"{name}: {type(exc).__name__}")
                continue
            if set(words_of(name.replace("_", " "))) & wanted or set(words_of(text[:3000])) & wanted:
                dossier["pages"].append({"title": name, "url": "file://" + url_quote(short_path(path)),
                                         "lang": "fr", "kind": "yours", "text": text[:EXTRA_CHARS]})


def gather(topic, story=False, max_pages=MAX_PAGES, domain=None, config=None, extras=True):
    """The live dossier on `topic`: {"queried_at", "queries", "pages": [{title, url, lang, kind, text}], "notes",
    "error"}: your files, Wikipedia (French, then its English article), and with `extras` the domain's official
    pages and the papers (see the module's docstring). A source that fails is noted, the others go on."""
    config = config or {}
    dossier = {"queried_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "queries": [],
               "pages": [], "notes": [], "error": None}
    seen = set()
    if extras:
        user_pages(topic, domain, dossier, dossier["notes"])
    try:
        wikipedia_pages(topic, story, max_pages + len(dossier["pages"]), dossier, seen)
    except Exception as exc:                     # offline, DNS, HTTP error, bad JSON: said, never hidden
        dossier["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    if extras and not dossier["error"]:
        seed_pages(topic, domain, config, dossier, dossier["notes"])
        if domain in ACADEMIC_DOMAINS and config.get("papers", True):
            paper_pages(topic, dossier, dossier["notes"])
            if config.get("crossref", True):
                stamp_publications(dossier["pages"], dossier["notes"])
        first = next((p["title"] for p in dossier["pages"] if p["kind"] == "wikipedia" and p["lang"] == "fr"), None)
        if story and first and config.get("wikidata", True):
            wikidata_page(first, dossier, dossier["notes"])
    return dossier


def dossier_text(dossier):
    """The dossier as the LLM reads it."""
    return "\n\n".join(f"### SOURCE {i} [{p.get('kind', 'wikipedia')}]: {p['title']} ({p['url']})"
                       + (f"\n(Crossref: {publication_note(p['publication'])})" if p.get("publication") else "")
                       + f"\n{p['text']}" for i, p in enumerate(dossier.get("pages", []), 1))


def same_url(a, b):
    return unquote(str(a or "")).rstrip("/").lower() == unquote(str(b or "")).rstrip("/").lower()


NUMBER = re.compile(r"\d+(?:[ \u202f\u00a0]\d{3})*(?:[.,]\d+)?")


def numbers(text):
    """The figures of a text, written one way ("0,2" and "0.2" alike, "10 000" as "10000")."""
    out = set()
    for n in NUMBER.findall(str(text)):
        n = re.sub(r"[ \u202f\u00a0]", "", n).replace(",", ".")
        out.add(n.rstrip("0").rstrip(".") if "." in n else n)
    return out


def fact_problem(fact, dossier):
    """Why a fact is not proven by the dossier, or None (QUOTE_FOUND, NUMBER_IN_QUOTE)."""
    quote = str(fact.get("quote") or "")
    if len(fold(quote)) < QUOTE_MIN:
        return f"no quote of {QUOTE_MIN} characters or more"
    page = next((p for p in dossier.get("pages", []) if same_url(p["url"], fact.get("source"))), None)
    if page is None:
        return "its source is not one of the pages read"
    if fold(quote) not in fold(page["text"]):
        return "its quote is not in the page it cites"
    missing = numbers(fact.get("fact")) - numbers(quote)
    if missing:
        return f"figures not in its quote: {', '.join(sorted(missing))}"
    return None


def verify_timeline(timeline, dossier):
    """A story's events, held to the same proof as the facts: the quote is in the page cited, with the date's figures
    and the event's. Returns (kept, dropped with "why_dropped")."""
    kept, dropped = [], []
    for event in timeline or []:
        if not isinstance(event, dict):
            continue
        problem = fact_problem({**event, "fact": f"{event.get('when')} {event.get('event')}"}, dossier)
        if problem:
            dropped.append({**event, "why_dropped": problem})
        else:
            kept.append(event)
    return kept, dropped


def verify_facts(research, dossier):
    """Keep in research["facts"] only the facts their quote proves; the others go to "unsourced_facts" with why.
    Returns (kept, dropped)."""
    kept, dropped = [], []
    for fact in research.get("facts") or []:
        if not isinstance(fact, dict):
            continue
        problem = fact_problem(fact, dossier)
        if problem:
            dropped.append({**fact, "why_dropped": problem})
        else:
            kept.append(fact)
    research["facts"] = kept
    if dropped:
        research["unsourced_facts"] = dropped
    return len(kept), len(dropped)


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


def verify_sources(sources, dossier, checker=None, publisher=publication):
    """Every source stamped "verified" (opened now) and "fetched_live" (read in the dossier); one with a DOI also
    "publication" (Crossref: published, preprint or deposit). `publisher` None: no Crossref call."""
    checker = checker or check_url
    live = {p["url"].rstrip("/") for p in dossier.get("pages", [])}
    for s in sources:
        url = str(s.get("url", "")).rstrip("/")
        s["fetched_live"] = url in live
        s["verified"] = True if s["fetched_live"] else checker(s["url"])
        doi = doi_of(s.get("url"))
        if doi:                            # a cited DOI: published, preprint or deposit (Crossref)
            page = next((p for p in dossier.get("pages", []) if p.get("publication", {}).get("doi") == doi), None)
            s["publication"] = page["publication"] if page else (publisher(doi) if publisher else None)
            if s["publication"] is None:
                s.pop("publication")
    return sources


def summary(dossier, sources):
    """What research.json keeps of the live research (no article text: the URLs are enough to check)."""
    return {"queried_at": dossier.get("queried_at"), "queries": dossier.get("queries", []),
            "pages": [{"title": p["title"], "url": p["url"], "kind": p.get("kind", "wikipedia"), "chars": len(p["text"]),
                       **({"publication": p["publication"]} if p.get("publication") else {})}
                      for p in dossier.get("pages", [])],
            **({"notes": dossier["notes"]} if dossier.get("notes") else {}),
            "verified": sum(1 for s in sources if s.get("verified")),
            "unverified": [s["url"] for s in sources if not s.get("verified")],
            "error": dossier.get("error")}
