"""
Real photos from Wikimedia Commons, for what a generated picture must not invent: a named object, a person, a
device, an invention, a historical place (the test of 2026-12-10: a generated "archive portrait" of G. H. Hardy
showed a face that is not his; an Intel 4004 or a TO-92 is not known to the models).

The same pattern as footage.py (Pixabay clips): search, a licence filter, files on disk, an index that keeps every
photo's source and licence (the licence's trace), a credit line for the video's description.

The first time, a person chooses (the user's decision, 2026-12-10): a photo is real, but it may be the wrong one, a
group, badly framed, a namesake (a soldier "G H Hardy" buried in Brighton, found for the mathematician). `search`
lists the candidates with a thumbnail each; `approve` keeps one or several for the query. A query
never approved gives nothing (the caller draws its icon) and is listed under "pending" in the index, to review.

  python app/render/commons.py search "G. H. Hardy"     # candidates, thumbnails in app/media/commons_review/
  python app/render/commons.py approve "G. H. Hardy" 2  # keep candidate 2 for this query (several may be kept:
                                                        # other views of the same thing, the scene takes one)
  python app/render/commons.py reject "File:X.jpg" "a namesake's grave"   # never offered again
  python app/render/commons.py pending                  # the queries waiting for a choice

Licences: public domain, CC0, CC BY and CC BY-SA (any version, any port). CC BY-SA: the video is then offered
under the same licence, as with the Seeed Studio and KiCad parts. NonCommercial, NoDerivs, fair use, GFDL alone,
or no licence: never. Only the query's words are sent to Commons (a public API, no key).

index.json (app/assets/commons/, kept in git; the photos themselves are fetched again from Commons):
  "approved": {query: [file titles]}, "photos": {file title: page, licence, artist, ...},
  "pending": {query: when it was asked}, "rejected": {file title: why} (never offered again)
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PHOTOS_DIR = os.path.join(BASE_DIR, "app", "assets", "commons")
INDEX_PATH = os.path.join(PHOTOS_DIR, "index.json")
REVIEW_DIR = os.path.join(BASE_DIR, "app", "media", "commons_review")
SETTINGS_PATH = os.path.join(BASE_DIR, "app", "schemas", "settings.json")
API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia asks every client for a User-Agent that names it (no contact detail sent here)
HEADERS = {"User-Agent": "breeze-educational-videos/0.1 (python-requests)"}
TIMEOUT_SEC = 30
MAX_BYTES = 25 * 1024 * 1024
# Wikimedia serves only standard thumbnail widths to direct requests; any other width, or an original asked
# for directly, is refused with a 429 ("use thumbnail steps", https://www.mediawiki.org/wiki/Common_thumbnail_sizes,
# read 2026-12-10). A photo is fetched at the largest standard width that is not wider than the original.
STEPS = (120, 250, 330, 500, 960, 1280, 1920)
WIDTH = 1920                      # the most fetched for the video
REVIEW_WIDTH = 330                # the thumbnails shown to choose
MIMES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}

# "Public domain", "PD-US", "CC0", "CC BY 4.0", "CC BY-SA 3.0 de", "CC-BY-SA-2.5"...
SAFE_LICENCE = re.compile(r"^(?:public domain|pd(?:[-\s].*)?|cc0(?:\s+1\.0)?|cc[-\s]by(?:[-\s]sa)?[-\s]\d(?:\.\d)?(?:[-\s]\S+)?)$")


# A picture made by an image model, even on Commons (a "public domain" Intel 4004 diagram signed "OpenAI ChatGPT",
# 2026-12-10): exactly what a real photo is here to avoid.
MADE_BY_AI = re.compile(r"chatgpt|openai|dall[-\s·]?e|midjourney|stable diffusion|ai[-\s]generated|generated (?:by|with) (?:an? )?ai"
                        r"|image generator|gemini|imagen|firefly", re.I)


class CommonsError(Exception):
    pass


def settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            return {"max_candidates": 20, "min_width": 300, **json.load(f).get("commons", {})}
    except (OSError, ValueError):
        return {"max_candidates": 20, "min_width": 300}


def norm_query(query):
    return " ".join(str(query).lower().split())


def licence_ok(short):
    return bool(SAFE_LICENCE.match(" ".join(str(short or "").lower().split())))


def share_alike(short):
    return bool(re.search(r"by[-\s]sa", str(short or "").lower()))


def text_of(value):
    """extmetadata gives HTML (a link around the author's name): plain text, one line."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).split())


def load_index():
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            index = json.load(f)
    except (OSError, ValueError):
        index = {}
    for key in ("approved", "photos", "pending", "rejected"):
        index.setdefault(key, {})
    return index


def save_index(index):
    os.makedirs(PHOTOS_DIR, exist_ok=True)
    with open(INDEX_PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    os.replace(INDEX_PATH + ".tmp", INDEX_PATH)


def polite(get, url, sleep=time.sleep, **kwargs):
    """A GET that waits when Wikimedia says too many (429, its Retry-After, at most 3 times)."""
    for attempt in range(4):
        response = get(url, headers=HEADERS, **kwargs)
        if response.status_code != 429 or attempt == 3:
            return response
        wait = (response.headers or {}).get("Retry-After", "")
        sleep(min(60, int(wait)) if str(wait).isdigit() else 5 * 2 ** attempt)
    return response


def api(params, get=None):
    if get is None:
        import requests
        get = requests.get
    response = polite(get, API, params={"format": "json", "formatversion": "2", **params}, timeout=TIMEOUT_SEC)
    if response.status_code != 200:
        raise CommonsError(f"Commons API: HTTP {response.status_code}")
    return response.json()


def describe(page):
    """One file page of the API's answer -> what the index keeps of it."""
    info = page["imageinfo"][0]
    meta = info.get("extmetadata", {})
    field = lambda name: (meta.get(name) or {}).get("value", "")
    return {"title": page["title"], "page_url": info.get("descriptionurl"), "mime": info.get("mime"),
            "width": info.get("width", 0), "height": info.get("height", 0), "thumb_url": info.get("thumburl") or info.get("url"),
            "licence": text_of(field("LicenseShortName")), "licence_url": text_of(field("LicenseUrl")),
            "artist": text_of(field("Artist")), "credit": text_of(field("Credit")),
            "description": text_of(field("ImageDescription"))[:300]}


EMPTY_AGAIN = (0, 2, 4)           # s before each try of a search that answered nothing (seen on 2026-12-15)


def review_folder(query):
    return os.path.join(REVIEW_DIR, re.sub(r"[^a-z0-9]+", "_", norm_query(query)).strip("_"))


def shown_title(query, number):
    """The file a person saw under this number in `search`, None when no search was kept: Commons does not always give the
    same order, so counting in a new search could approve another photo."""
    try:
        with open(os.path.join(review_folder(query), "shown.json"), encoding="utf-8") as f:
            shown = json.load(f)
    except (OSError, ValueError):
        return None
    if not 1 <= number <= len(shown):
        raise CommonsError(f"no candidate {number} for {query!r} ({len(shown)} shown)")
    return shown[number - 1]


def candidates(query, get=None, width=WIDTH):
    """Commons' files for the query, in its order of relevance, that the video may use: an image (JPEG, PNG,
    WebP), at least min_width wide, a safe licence, not made by an image model, not rejected by hand."""
    s, index = settings(), load_index()
    for wait in EMPTY_AGAIN:                   # the same search answers 20 files, or none, from one second to the next
        time.sleep(wait)
        found = api({"action": "query", "list": "search", "srsearch": f"{query} filetype:bitmap", "srnamespace": "6",
                     "srlimit": s["max_candidates"]}, get)
        titles = [hit["title"] for hit in found.get("query", {}).get("search", [])][:50]
        if titles:
            break
    if not titles:
        return []
    pages = api({"action": "query", "titles": "|".join(titles), "prop": "imageinfo",
                 "iiprop": "url|size|extmetadata|mime", "iiurlwidth": str(width)}, get).get("query", {}).get("pages", [])
    by_title = {p["title"]: p for p in pages if p.get("imageinfo")}
    out = []
    for title in titles:                       # the search's order, not the API's (by page id)
        if title not in by_title or title in index["rejected"]:
            continue
        photo = describe(by_title[title])
        made_by_ai = MADE_BY_AI.search(" ".join((photo["artist"], photo["credit"], photo["description"], title)))
        if photo["mime"] in MIMES and photo["width"] >= s["min_width"] and licence_ok(photo["licence"]) and not made_by_ai:
            out.append(photo)
    return out


def step_for(width, most=WIDTH):
    """The largest standard thumbnail width not over the original's (nor over `most`)."""
    fitting = [s for s in STEPS if s <= min(width or most, most)]
    return fitting[-1] if fitting else STEPS[0]


def thumb_url(title, width, get=None, most=WIDTH):
    """The URL of the file's thumbnail at a standard width (asked of the API, never built by hand)."""
    pages = api({"action": "query", "titles": title, "prop": "imageinfo", "iiprop": "url",
                 "iiurlwidth": str(step_for(width, most))}, get).get("query", {}).get("pages", [])
    info = (pages[0].get("imageinfo") or [{}])[0] if pages else {}
    url = info.get("thumburl")
    if not url:
        raise CommonsError(f"no thumbnail for {title}")
    return url


DOWNLOAD_GAP_SEC = 1.5            # between two downloads from Commons: a scene after another never makes a burst
_last_download = [0.0]


def download(url, path, get=None):
    if get is None:
        import requests
        get = requests.get
        wait = _last_download[0] + DOWNLOAD_GAP_SEC - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_download[0] = time.monotonic()
    response = polite(get, url, timeout=60)
    if response.status_code != 200:
        raise CommonsError(f"download: HTTP {response.status_code}")
    if len(response.content) > MAX_BYTES:
        raise CommonsError(f"download: more than {MAX_BYTES} bytes")
    with open(path + ".part", "wb") as f:
        f.write(response.content)
    os.replace(path + ".part", path)


def file_name(title, mime):
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", title.removeprefix("File:"))[:80].rstrip("._")
    return os.path.splitext(stem)[0] + MIMES.get(mime, ".jpg")


def approved_titles(index, key):
    titles = index["approved"].get(key) or []
    return [titles] if isinstance(titles, str) else list(titles)


def on_disk(photo, get=None):
    """The photo's file, fetched again from Commons when missing; None offline."""
    path = os.path.join(PHOTOS_DIR, photo["file"])
    if not os.path.exists(path):
        if os.environ.get("BREEZE_OFFLINE") == "1":
            return None
        os.makedirs(PHOTOS_DIR, exist_ok=True)
        download(photo["thumb_url"], path, get)
    return {**photo, "path": path}


def photos_for(query, get=None):
    """Every photo approved for this query (a query may have several: other views of the same thing, the user,
    2026-12-10), on disk, each {"path", **its index entry} with its Commons description, so the scene can take
    the one that fits. [] when nobody chose one yet (the query is then listed under "pending")."""
    index = load_index()
    key = norm_query(query)
    titles = approved_titles(index, key)
    if not titles:
        index["pending"].setdefault(key, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        save_index(index)
        return []
    return [p for p in (on_disk(index["photos"][t], get) for t in titles) if p]


def photo_for(query, title=None, get=None):
    """One approved photo: the one named by its file title, else the first approved; None if none."""
    found = photos_for(query, get)
    return next((p for p in found if title in (None, p["title"])), None)


def approve(query, choice, get=None):
    """Add one candidate to the query's approved photos: its number in `search`'s list (1, 2...) or its file
    title. Approving another keeps the first ones."""
    found = candidates(query, get)
    if str(choice).isdigit():
        choice = shown_title(query, int(choice)) or choice
    if str(choice).isdigit():
        if not 1 <= int(choice) <= len(found):
            raise CommonsError(f"no candidate {choice} for {query!r} ({len(found)} found)")
        photo = found[int(choice) - 1]
    else:
        photo = next((p for p in found if p["title"] == choice), None)
        if not photo:
            raise CommonsError(f"{choice!r} is not a candidate for {query!r}")
    index = load_index()
    key = norm_query(query)
    photo = {**photo, "thumb_url": thumb_url(photo["title"], photo["width"], get),
             "file": file_name(photo["title"], photo["mime"]), "query": key,
             "share_alike": share_alike(photo["licence"]),
             "approved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    os.makedirs(PHOTOS_DIR, exist_ok=True)
    download(photo["thumb_url"], os.path.join(PHOTOS_DIR, photo["file"]), get)
    index["photos"][photo["title"]] = photo
    titles = approved_titles(index, key)
    index["approved"][key] = titles + [photo["title"]] * (photo["title"] not in titles)
    index["pending"].pop(key, None)
    save_index(index)
    return photo


def reject(title, why):
    """Never offer this file again (a namesake, a group, a logo): rejected, and taken off every approval."""
    index = load_index()
    title = title if title.startswith("File:") else f"File:{title}"
    index["rejected"][title] = why
    for key in list(index["approved"]):
        index["approved"][key] = [t for t in approved_titles(index, key) if t != title]
        if not index["approved"][key]:
            del index["approved"][key]
    save_index(index)


def credit(photo):
    """The line for the video's description (agent007), as for a Pixabay clip."""
    # title, author, source, licence (what CC BY asks); public domain: the source is enough
    who = photo.get("artist") or photo.get("credit") or "auteur inconnu"
    name = os.path.splitext(photo["title"].removeprefix("File:"))[0]
    if photo.get("licence", "").lower().startswith(("public domain", "pd", "cc0")):
        return f"Image : « {name} », domaine public, Wikimedia Commons ({photo['page_url']})"
    licence = photo["licence"] + (f" ({photo['licence_url']})" if photo.get("licence_url") else "")
    return f"Image : « {name} » par {who}, {licence}, Wikimedia Commons ({photo['page_url']})"


def review(query, get=None):
    """Print the candidates and save their thumbnails, numbered, to choose from."""
    found = candidates(query, get, width=REVIEW_WIDTH)
    folder = review_folder(query)
    os.makedirs(folder, exist_ok=True)
    if found:
        for old in os.listdir(folder):         # the thumbnails of an earlier search: their numbers are no longer these
            os.remove(os.path.join(folder, old))
        with open(os.path.join(folder, "shown.json"), "w", encoding="utf-8") as f:
            json.dump([photo["title"] for photo in found], f, ensure_ascii=False)
    for i, photo in enumerate(found, 1):
        path = os.path.join(folder, f"{i:02d}{MIMES[photo['mime']]}")
        try:
            download(thumb_url(photo["title"], photo["width"], get, most=REVIEW_WIDTH), path, get)
        except CommonsError as e:
            path = f"({e})"
        print(f"{i:2d}. {photo['title'].removeprefix('File:')[:70]}\n    {photo['width']}×{photo['height']}  "
              f"{photo['licence']}  {photo['artist'][:50]}\n    {path}")
    print(f"{len(found)} candidate(s) for {query!r}" + (f", thumbnails in {folder}" if found else ""))
    return found


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "search":
        review(args[1])
    elif len(args) == 3 and args[0] == "approve":
        chosen = approve(args[1], args[2])
        print(f"approved for {args[1]!r}: {chosen['title']}\n{credit(chosen)}")
    elif len(args) == 3 and args[0] == "reject":
        reject(args[1], args[2])
        print(f"rejected: {args[1]}")
    elif args == ["pending"]:
        for query, since in load_index()["pending"].items():
            print(f"{since}  {query}")
    else:
        print(__doc__)
        sys.exit(1)
