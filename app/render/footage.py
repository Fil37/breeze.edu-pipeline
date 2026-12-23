"""
Real film behind the hook (scene 1): agent004 may give it a "footage" {"query": "ciel bleu nuages"},
a few French words of what to film; agent010 finds the clip, cuts it into the scene's frames and draws
them full-frame behind the scene, darkened, under its titles and badges.

Where a clip comes from, in this order:
  1. app/assets/footage/local/: clips put there by hand (.mp4, .webm, .mov), matched by the words of their
     file name ("ciel_bleu_nuages.mp4");
  2. a clip already fetched for the same query (app/assets/footage/index.json);
  3. Pixabay's video search (PIXABAY_API_KEY in .env): only the query's words are sent. A clip is
     taken only if it is rated for everyone (isGRated), not marked low quality, at least MIN_SECONDS
     long, and its tags name no face in the foreground (a portrait, a close-up, a selfie: people far
     off or from behind are fine; the Pixabay licence: no recognisable people used in a misleading
     way) and no brand (no logos for commercial use), nor a made-up picture (3D render, animation,
     science fiction). A clip Pixabay marks as AI-generated is allowed since 2026-12-07 (the user's
     decision): what counts is that it shows the subject; the description then says so. When a chooser
     is given (agent004: the LLM reads the candidates' tags against the hook's narration), it picks
     the clip that shows the subject, or none (an oil lamp for an electric one, Titan for the Moon).
     It is downloaded once from Pixabay's CDN (https://cdn.pixabay.com, at most MAX_BYTES), never
     hot-linked.
  4. when none of these shows the subject, and agent004 gives a generator (generated_clip, skill
     generated_hook_film, used only once the user has made it active): a clip made for the hook by Muse AI
     Video through snapgen.ai (SNAPGEN_API_KEY in .env), from a prompt written for the narration. Its price is
     read before (the account's balance) and after (the generation's credits), at most GENERATION_MAX_CREDITS
     a clip; it is downloaded at once (snapgen keeps it a month) and indexed as "snapgen:<uuid>" with its
     prompt and credits. A failure leaves the hook without a film: no other model is tried.
index.json keeps, for every clip used, where it comes from (Pixabay id, page, author, tags, the
query, the day it was fetched): the licence's trace. Nothing is ever deleted here. "rejected" lists, by
hand, clips seen to be wrong ({"pixabay:159674": "an electrician at a panel, for a chip factory"}):
never offered again, nor taken from the cache.
"""

import json
import os
import re
import shutil
from datetime import datetime, timezone
from urllib.parse import urlparse

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FOOTAGE_DIR = os.path.join(BASE_DIR, "app", "assets", "footage")
LOCAL_DIR = os.path.join(FOOTAGE_DIR, "local")
INDEX_PATH = os.path.join(FOOTAGE_DIR, "index.json")
LOCAL_TYPES = (".mp4", ".webm", ".mov")

PIXABAY_URL = "https://pixabay.com/api/videos/"
PIXABAY_CDN = "cdn.pixabay.com"
PER_PAGE = 30
TIMEOUT_SEC = 30
DOWNLOAD_TIMEOUT_SEC = 300
MIN_SECONDS = 6            # shorter clips loop too visibly
MAX_BYTES = 80_000_000
WIDTH = 1920               # the variant wanted: the frame's width, else the largest below it

QUERY = re.compile(r"[a-zà-öø-ÿ' -]+")
QUERY_WORDS = (1, 4)
QUERY_MAX_CHARS = 40
# Tags (French, as Pixabay gives them with lang=fr, and English) that rule a clip out.
FACES = {"visage", "visages", "portrait", "portraits", "selfie", "mannequin", "modèle", "sourire", "souriant", "souriante",
         "yeux", "regard", "face", "faces", "smile", "model", "headshot", "closeup"}
CLOSE_UP = re.compile(r"\bgros plan\b|\bclose[- ]up\b")
BRANDS = {"logo", "logos", "marque", "marques", "brand", "publicité", "advertising"}
FICTION = {"exoplanète", "exoplanètes", "exoplanet", "fiction", "fantaisie", "fantastique", "fantasy", "animation", "animé",
           "rendu", "render", "cgi", "illustration", "dessin", "cartoon", "imaginaire", "surréaliste", "surreal"}
MAX_CANDIDATES = 8         # allowed hits shown to a chooser, most popular first


SNAPGEN_URL = "https://api.snapgen.ai/uapi/v1"
SNAPGEN_MODEL = "muse-ai-video"          # 10 s, 1 credit when measured on 2026-12-07 (the "free" labels were not)
GENERATION_MAX_CREDITS = 2               # a clip's ceiling: above it the clip is not used and the error says why
GENERATION_POLL_SEC = 15
GENERATION_WAIT_SEC = 600                # Muse: 1 to 3 minutes, about 5 with a reference image
GENERATION_MAX_ATTEMPTS = 4              # Muse fails at random (VIDEO_GENERATION_FAILED); a failed job costs 0, so retry
PROMPT_MAX_CHARS = 600


class FootageError(RuntimeError):
    pass


def clean_query(value):
    """A query as sent and cached: lowercase French words, 1 to 4, letters only; else None."""
    if not isinstance(value, str):
        return None
    query = " ".join(value.lower().split())
    if not query or len(query) > QUERY_MAX_CHARS or not QUERY.fullmatch(query):
        return None
    return query if QUERY_WORDS[0] <= len(query.split()) <= QUERY_WORDS[1] else None


def query_problem(footage):
    """Why a scene's "footage" is wrong, or None."""
    if not isinstance(footage, dict) or set(footage) != {"query"} or clean_query(footage.get("query")) is None:
        return (f'"footage" is {{"query": "<1 to 4 French words of what to film, letters only, at most '
                f'{QUERY_MAX_CHARS} characters>"}}, e.g. {{"query": "ciel bleu nuages"}}; got {footage!r}'[:300])
    return None


def words(text):
    return set(re.findall(r"[a-zà-öø-ÿ]+", str(text).lower()))


def load_index():
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            index = json.load(f)
    except (OSError, ValueError):
        index = {}
    index.setdefault("clips", {})
    index.setdefault("queries", {})
    return index


def save_index(index):
    os.makedirs(FOOTAGE_DIR, exist_ok=True)
    with open(INDEX_PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    os.replace(INDEX_PATH + ".tmp", INDEX_PATH)


def local_clip(query):
    """The local clip whose file name shares the most words with the query (at least one), or None."""
    if not os.path.isdir(LOCAL_DIR):
        return None
    wanted, best = words(query), None
    for name in sorted(os.listdir(LOCAL_DIR)):
        if not name.lower().endswith(LOCAL_TYPES):
            continue
        shared = len(wanted & words(os.path.splitext(name)[0].replace("_", " ").replace("-", " ")))
        if shared and (best is None or shared > best[0]):
            best = (shared, name)
    if best is None:
        return None
    return {"source": "local", "file": os.path.join(LOCAL_DIR, best[1]), "name": best[1], "query": query}


def allowed(hit):
    """Why a Pixabay hit is ruled out, or None."""
    tags = words(hit.get("tags", ""))
    if tags & FACES or CLOSE_UP.search(str(hit.get("tags", "")).lower()):
        return f"a face in the foreground: {sorted(tags & FACES) or 'gros plan'}"
    if tags & BRANDS:
        return f"a brand in its tags: {sorted(tags & BRANDS)}"
    if tags & FICTION or re.search(r"\b3d\b", str(hit.get("tags", "")).lower()):
        return "a made-up picture (3D, animation, fiction)"
    if hit.get("isGRated") is False or hit.get("isLowQuality") is True:
        return "not rated for everyone, or low quality"
    if not isinstance(hit.get("duration"), (int, float)) or hit["duration"] < MIN_SECONDS:
        return f"shorter than {MIN_SECONDS} s"
    return None if variant(hit) else "no variant of a usable size on Pixabay's CDN"


def variant(hit):
    """The file to download: WIDTH wide if there is one, else the widest below it; on the CDN, not too big."""
    usable = []
    for item in (hit.get("videos") or {}).values():
        url = str((item or {}).get("url") or "")
        parsed = urlparse(url)
        if parsed.scheme == "https" and parsed.netloc == PIXABAY_CDN and 0 < (item.get("size") or 0) <= MAX_BYTES \
                and 0 < (item.get("width") or 0) <= WIDTH:
            usable.append(item)
    return max(usable, key=lambda item: item["width"]) if usable else None


def search_pixabay(query, key):
    import requests
    response = requests.get(PIXABAY_URL, params={"key": key, "q": query, "lang": "fr", "safesearch": "true",
                                                 "per_page": PER_PAGE, "order": "popular"}, timeout=TIMEOUT_SEC)
    if response.status_code != 200:
        raise FootageError(f"Pixabay search: HTTP {response.status_code}")   # never the URL: it holds the key
    return response.json().get("hits") or []


def download(url, path):
    import requests
    with requests.get(url, stream=True, timeout=DOWNLOAD_TIMEOUT_SEC) as response:
        if response.status_code != 200:
            raise FootageError(f"download: HTTP {response.status_code}")
        size = 0
        with open(path + ".part", "wb") as f:
            for chunk in response.iter_content(1 << 20):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise FootageError(f"download: more than {MAX_BYTES} bytes")
                f.write(chunk)
    os.replace(path + ".part", path)


def pixabay_clip(query, key, index, choose=None):
    """The first allowed hit of Pixabay's search (most popular first), or the one `choose` picks among
    the first MAX_CANDIDATES (choose(query, [{"tags", "duration"}]) -> their index, or None: none fits),
    downloaded and indexed."""
    hits = search_pixabay(query, key)
    rejected = index.get("rejected") or {}
    candidates = [hit for hit in hits if allowed(hit) is None and f"pixabay:{hit.get('id')}" not in rejected][:MAX_CANDIDATES]
    if choose is not None and candidates:
        pick = choose(query, [{"tags": str(h.get("tags", ""))[:300], "duration": h.get("duration")} for h in candidates])
        if type(pick) is not int or not 0 <= pick < len(candidates):
            raise FootageError(f"none of the {len(candidates)} Pixabay clips for {query!r} shows the subject")
        candidates = [candidates[pick]]
    for hit in candidates:
        clip_id = f"pixabay:{int(hit['id'])}"
        record = index["clips"].get(clip_id)
        if record is None or not os.path.isfile(os.path.join(FOOTAGE_DIR, record["file"])):
            chosen = variant(hit)
            name = f"pixabay_{int(hit['id'])}_{chosen['width']}.mp4"
            os.makedirs(FOOTAGE_DIR, exist_ok=True)
            download(chosen["url"], os.path.join(FOOTAGE_DIR, name))
            record = {"source": "pixabay", "id": int(hit["id"]), "file": name, "page_url": str(hit.get("pageURL", ""))[:200],
                      "user": str(hit.get("user", ""))[:80], "tags": str(hit.get("tags", ""))[:300],
                      "duration": hit.get("duration"), "width": chosen["width"], "ai_generated": bool(hit.get("isAiGenerated")),
                      "query": query, "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            index["clips"][clip_id] = record
        index["queries"][query] = clip_id
        if choose is not None and query not in index.setdefault("checked", []):
            index["checked"].append(query)     # picked for the narration: a later chooser trusts it
        save_index(index)
        return {**record, "file": os.path.join(FOOTAGE_DIR, record["file"])}
    raise FootageError(f"no allowed Pixabay clip for {query!r} ({len(hits)} found, none without a face in the foreground, a brand or a made-up picture)")


def find_clip(query, choose=None):
    """{"source", "file" (absolute), and for Pixabay "id", "page_url", "user", ...} for a query; with a
    chooser (see pixabay_clip), a clip cached without one is searched again.
    Raises FootageError when no clip is found (no local match and no key, nothing allowed or chosen, network)."""
    query = clean_query(query)
    if query is None:
        raise FootageError("invalid query")
    found = local_clip(query)
    if found:
        return found
    index = load_index()
    cached_id = index["queries"].get(query, "")
    cached = None if cached_id in (index.get("rejected") or {}) else index["clips"].get(cached_id)
    if cached and os.path.isfile(os.path.join(FOOTAGE_DIR, cached["file"])) \
            and (choose is None or query in index.get("checked", [])):
        return {**cached, "file": os.path.join(FOOTAGE_DIR, cached["file"])}
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        raise FootageError("no local clip matches and PIXABAY_API_KEY is not set")
    try:
        return pixabay_clip(query, key, index, choose)
    except FootageError:
        raise
    except Exception as exc:              # network error, unexpected answer
        raise FootageError(f"Pixabay: {type(exc).__name__}") from exc


def snapgen_request(method, path, key, data=None, timeout=TIMEOUT_SEC):
    """One call to snapgen.ai's user API; its JSON. The key goes in a header, never in an error."""
    import requests
    response = requests.request(method, SNAPGEN_URL + path, headers={"x-api-key": key, "Accept": "application/json"},
                                data=data, timeout=timeout)
    if response.status_code != 200:
        info = ""                        # surface snapgen's own reason (e.g. MODEL_UNDER_MAINTENANCE), never the key
        try:
            detail = (response.json() or {}).get("detail")
            if isinstance(detail, dict):
                info = " — " + " : ".join(str(x) for x in (detail.get("error_code"), detail.get("error_message")) if x)
        except ValueError:
            pass
        raise FootageError(f"snapgen {path.split('/')[1]}: HTTP {response.status_code}{info}")
    return response.json()


def generated_clip(query, prompt, key, index=None, call=None, wait=None, spent=None):
    """A clip made by Muse AI for the hook (see the module's docstring, 4.), downloaded and indexed.
    spent(credits) is told what the generation costs as soon as it is known (the run's ledger), even when the
    clip is then not used; call(method, path, key, data) and wait(seconds) are replaced in the tests."""
    call, wait, spent = call or snapgen_request, wait or __import__("time").sleep, spent or (lambda credits: None)
    prompt = " ".join(str(prompt or "").split())[:PROMPT_MAX_CHARS]
    if not prompt:
        raise FootageError("no prompt for the generated clip")
    index = index if index is not None else load_index()
    available = ((call("GET", "/account", key) or {}).get("user_credit") or {}).get("available_credit")
    if not isinstance(available, (int, float)) or available < GENERATION_MAX_CREDITS:
        raise FootageError(f"snapgen: {available!r} credits left, a clip may take {GENERATION_MAX_CREDITS}")
    last_error = ""
    for attempt in range(1, GENERATION_MAX_ATTEMPTS + 1):
        job = call("POST", "/video-gen/muse", key, {"prompt": prompt, "model": SNAPGEN_MODEL,
                                                    "orientation": "landscape", "duration": "10"})
        uuid, estimated = str(job.get("uuid") or ""), job.get("estimated_credit")
        if not re.fullmatch(r"[0-9a-f-]{36}", uuid):
            raise FootageError(f"snapgen: no generation started ({str(job.get('error_code') or job)[:120]})")
        record = {"source": "snapgen", "model": SNAPGEN_MODEL, "uuid": uuid, "prompt": prompt, "query": query,
                  "estimated_credits": estimated, "ai_generated": True, "attempt": attempt}
        index["clips"][f"snapgen:{uuid}"] = {**record, "file": None, "status": "started"}
        save_index(index)                # a failed generation costs 0; a success's credits are spent from here
        if not isinstance(estimated, (int, float)) or estimated > GENERATION_MAX_CREDITS:
            spent(estimated if isinstance(estimated, (int, float)) else 0)
            raise FootageError(f"snapgen: the clip costs {estimated!r} credits, more than {GENERATION_MAX_CREDITS}: not used")
        waited, item = 0, {}
        while waited <= GENERATION_WAIT_SEC:
            item = call("GET", f"/history/{uuid}", key) or {}
            if item.get("status") in (2, 3):
                break
            wait(GENERATION_POLL_SEC)
            waited += GENERATION_POLL_SEC
        used = item.get("used_credit")
        index["clips"][f"snapgen:{uuid}"].update(credits=used, status={2: "done", 3: "failed"}.get(item.get("status"), "late"))
        save_index(index)
        if isinstance(used, (int, float)) and used > 0:
            spent(used)
        if item.get("status") == 2:
            video = (item.get("generated_video") or [{}])[0]
            url = str(video.get("video_url") or video.get("file_download_url") or "")
            if urlparse(url).scheme != "https":
                raise FootageError("snapgen: no file for the clip")
            name = f"snapgen_{uuid}.mp4"
            download(url, os.path.join(FOOTAGE_DIR, name))
            index["clips"][f"snapgen:{uuid}"].update(file=name, duration=10,
                                                     fetched_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
            index["queries"][query] = f"snapgen:{uuid}"
            if query not in index.setdefault("checked", []):
                index["checked"].append(query)
            save_index(index)
            return {**index["clips"][f"snapgen:{uuid}"], "file": os.path.join(FOOTAGE_DIR, name)}
        # RETRY_TRANSIENT (real case 2026-12-17: Muse returned VIDEO_GENERATION_FAILED « please try again » twice, then
        # made the clip on the 3rd try). A failed/late job costs 0 credit, so re-submit a fresh one before giving up.
        last_error = str(item.get("error_message") or ("failed" if item.get("status") == 3 else "too long"))[:120]
    raise FootageError(f"snapgen: the clip was not made after {GENERATION_MAX_ATTEMPTS} attempts ({last_error})")


# ---- the opening film of a demonstration (the user, 2026-12-22: « tu as un modèle de genai pour des videos », « une génération
# [qui] parle de 3 choses »): one clip of 10 s holds up to three shots, shown clear and full-frame while the first
# sentences are said, then the drawing takes over
FILM_SHOTS_MAX = 3
FILM_SECONDS = 10


BARE = (" The computer has no cooler, no fan and no heatsink on its processor: the bare processor, a flat square of plain metal, is in plain sight "
        "at the centre of the green circuit board in every shot.")
SQUARE = re.compile(r"\b(?:processor|cpu|chip|(?:metal|metallic)\b[^.]{0,20}\bsquare|square\b[^.]{0,20}\bmetal\w*)\b", re.I)


def shots_prompt(shots):
    n = len(shots)
    each = f"in exactly {('one', 'two', 'three')[n - 1]} shot{'s with clean hard cuts' if n > 1 else ''}, about {round(FILM_SECONDS / n)} seconds each"
    told = " ".join(f"Shot {i}: {' '.join(str(s).split()).rstrip('.')}." for i, s in enumerate(shots, 1))
    end = " No people in the foreground, no text, no letters, no logos, no brand."
    if any(SQUARE.search(str(s)) for s in shots):      # the cooler hid the « petit carré » the voice was naming (2026-12-23)
        end = BARE + end
    return (f"Photorealistic video {each}, same calm soft lighting. " + told)[:PROMPT_MAX_CHARS - len(end)] + end


def film_of(shots, key, spent=None, make=None):
    """The clip's name in the index for these shots: made once, then found again (a revision costs nothing)."""
    import hashlib
    query = "film:" + hashlib.sha256(json.dumps(shots).encode()).hexdigest()[:16]
    index = load_index()
    known = index["queries"].get(query)
    if known and known not in (index.get("rejected") or {}) and os.path.exists(os.path.join(FOOTAGE_DIR, (index["clips"].get(known) or {}).get("file") or "-")):
        return known
    if not key:
        raise FootageError("no SNAPGEN_API_KEY")
    clip = (make or generated_clip)(query, shots_prompt(shots), key, spent=spent)
    return f"snapgen:{clip['uuid']}"


def clip_by_name(name):
    clip = load_index()["clips"].get(name) or {}
    path = os.path.join(FOOTAGE_DIR, clip.get("file") or "-")
    if not os.path.exists(path):
        raise FootageError(f"no file for the clip {name}")
    return {**clip, "file": path}


def credit(clip):
    """What the render manifest and the video's description keep of a clip."""
    if clip.get("source") == "pixabay":
        return {key: clip.get(key) for key in ("source", "id", "page_url", "user", "query", "ai_generated")}
    if clip.get("source") == "snapgen":
        return {key: clip.get(key) for key in ("source", "model", "uuid", "query", "credits", "ai_generated")}
    return {"source": clip.get("source"), "name": clip.get("name"), "query": clip.get("query")}


FASTEST = 1.8              # an opening film shorter than its clip is sped up to there, so that its last shot is seen


def cut_frames(clip_path, seconds, folder, fps, width, height, ffmpeg, whole=None):
    """The clip as JPEG frames covering `seconds` (looped if shorter), cropped to fill width x height,
    in `folder` (00001.jpg...). Returns how many. whole: the clip's length, all of it shown in `seconds` (sped up, FASTEST at most),
    played once: when it is shorter its last picture stays. Looped, its first shot came back under the fade (part 1, 2026-12-23)."""
    speed = max(1.0, min(FASTEST, whole / seconds)) if whole else 1.0
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    ffmpeg([*([] if whole else ["-stream_loop", "-1"]), "-i", clip_path, "-t", f"{seconds:.3f}", "-an",
            "-vf", (f"setpts=PTS/{speed:.4f}," if speed > 1 else "") + f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}"
            + (f",tpad=stop_mode=clone:stop_duration={seconds:.3f}" if whole else ""),
            "-q:v", "3", os.path.join(folder, "%05d.jpg")], "cut footage frames")
    return len([name for name in os.listdir(folder) if name.endswith(".jpg")])
