"""
The videos kept until they are published (2026-12-22, the user: « conserver toutes les parties pour publier chacune ou
programmer la publication »).

A run writes in its channel's folder over the last video: before this, part 2 of a series erased part 1, and an approval
left pending could no longer be applied ("the video changed since the request"). Now a finished video is copied to
app/instance/<channel>/kept/<run>/ with what its publication reads (FILES), its approval names that copy, and each video has
its own approval. The parts of a series stay; another video leaves once nothing waits for it, KEEP_DAYS after.

A date is held by YouTube itself ("publishAt" on a private video): it goes public even when this computer is off. TikTok
has no such date here: a part is sent there by hand.
"""

import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone

FOLDER = "kept"
FILES = ("video.mp4", "video_vertical.mp4", "metadata.json", "qa.json", "subtitles.srt", "research.json", "script.json",
         "render_manifest.json")
NEEDED = ("video.mp4", "metadata.json", "qa.json")
KEEP_DAYS = 14
PLATFORMS = ("youtube", "shorts", "tiktok")
SOON = timedelta(minutes=15)             # an upload takes a moment: no date nearer than this
FAR = timedelta(days=365)
KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")


def target(channel_id, platform, key=None):
    """An approval's target: « breeze_(math):youtube#<run> », so that each video has its own."""
    return f"{channel_id}:{platform}" + (f"#{key}" if key else "")


def split(value):
    """-> (channel, platform, key or None)"""
    channel, _, rest = str(value).rpartition(":")
    platform, _, key = rest.partition("#")
    return channel, platform, key or None


def folder(channel_id, key):
    """The kept video's folder, or None: a key is a plain name, never a path."""
    from app import agent as helpers
    if not KEY.fullmatch(str(key or "")):
        return None
    path = os.path.join(helpers.channel_dir(channel_id), FOLDER, key)
    return path if os.path.isdir(path) else None


def run_of(source):
    """The run that made the folder's video (its manifest); None when another run is writing there and has no video yet."""
    from app import agent as helpers
    manifest = _read(source, "manifest.json")
    if not manifest.get("run_id"):
        return helpers.RUN_ID
    return manifest["run_id"] if "video.mp4" in (manifest.get("artifacts") or {}) else None


def keep(channel_id):
    """Copies the channel's finished video. -> its key, or None when there is no whole video to keep."""
    from app import agent as helpers
    source = helpers.channel_dir(channel_id)
    if not all(os.path.isfile(os.path.join(source, name)) for name in NEEDED):
        return None
    key = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(run_of(source) or "")).strip("-.")[:80]
    if not key:
        return None
    root = os.path.join(source, FOLDER)
    path, partial = os.path.join(root, key), os.path.join(root, f".{key}.tmp")
    shutil.rmtree(partial, ignore_errors=True)
    os.makedirs(partial)
    for name in FILES:                          # real copies: the renderer writes over the originals in place
        if os.path.isfile(os.path.join(source, name)):
            shutil.copy2(os.path.join(source, name), os.path.join(partial, name))
    if os.path.isdir(path):
        shutil.rmtree(path)
    os.replace(partial, path)
    os.utime(path)
    return key


def is_part(path):
    return bool((_read(path, "research.json").get("series") or {}).get("part"))


def _read(path, name):
    try:
        with open(os.path.join(path, name), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _approvals(channel_id, store):
    """{key: {platform: the latest approval}}"""
    found = {}
    with store.connect() as c:
        rows = c.execute("SELECT * FROM approvals WHERE action='publish_video' ORDER BY approval_id").fetchall()
    for row in rows:
        channel, platform, key = split(row["target"])
        if channel == channel_id and key:
            before = found.setdefault(key, {}).get(platform)
            now = {"approval_id": row["approval_id"], "status": row["status"], "outcome": json.loads(row["outcome"] or "{}"),
                   "parameters": json.loads(row["parameters"] or "{}"), "decided_at": row["decided_at"]}
            if not (before and before["outcome"].get("url")):        # once online, a later refusal changes nothing
                found[key][platform] = now
    return found


def state(approval, now=None):
    """What the page says of one platform: {"state", "url", "at", "reason"}."""
    if not approval:
        return {"state": "kept"}
    outcome = approval["outcome"]
    if outcome.get("url") or outcome.get("applied"):
        at = outcome.get("publish_at")
        if at and datetime.fromisoformat(at) > (now or datetime.now(timezone.utc)):
            return {"state": "scheduled", "url": outcome.get("url"), "at": at}
        return {"state": "public" if at or outcome.get("privacy") == "public" else "private", "url": outcome.get("url")}
    if approval["status"] == "pending":
        return {"state": "waiting"}
    if approval["status"] == "approved" and not outcome:
        since = datetime.fromisoformat(approval["decided_at"]) if approval.get("decided_at") else None
        if since and (now or datetime.now(timezone.utc)) - (since if since.tzinfo else since.replace(tzinfo=timezone.utc)) > timedelta(hours=1):
            return {"state": "failed", "reason": "the upload was cut: look in YouTube Studio before sending it again"}
        return {"state": "sending"}
    if approval["status"] == "approved":
        return {"state": "failed", "reason": outcome.get("error") or outcome.get("reason")}
    return {"state": "kept"}


def items(channel_id, store):
    """The kept videos, series by series, parts in their order; the others after, newest first."""
    from app import agent as helpers
    root = os.path.join(helpers.channel_dir(channel_id), FOLDER)
    if not os.path.isdir(root):
        return []
    approvals, found = _approvals(channel_id, store), []
    for key in os.listdir(root):
        path = folder(channel_id, key)
        if not path:
            continue
        part = _read(path, "research.json").get("series") or {}
        manifest = _read(path, "render_manifest.json")
        mine = approvals.get(key) or {}
        found.append({"key": key, "title": _read(path, "metadata.json").get("title") or key, "subject": part.get("subject"),
                      "part": part.get("part"), "of": part.get("of"), "duration": manifest.get("duration"),
                      "vertical": os.path.isfile(os.path.join(path, "video_vertical.mp4")), "made": os.path.getmtime(path),
                      "words": sorted({w["word"] for w in (manifest.get("pronunciation") or {}).get("to_listen") or []})[:8],
                      "short_cut": os.path.isfile(os.path.join(path, "short.mp4")),
                      **{p: state(mine.get(p)) for p in PLATFORMS}})
    newest = {}                                  # a part made twice: the last take counts
    for item in sorted(found, key=lambda i: i["made"]):
        newest[(item["subject"], item["part"]) if item["part"] else item["key"]] = item
    for item in found:
        item["replaced"] = bool(item["part"]) and newest[(item["subject"], item["part"])] is not item
    return sorted(found, key=lambda i: (not i["part"], i["subject"] or "", i["part"] or 0, -i["made"]))


def prune(channel_id, store, now=None):
    """A video of no series that nothing waits for leaves KEEP_DAYS after it was made."""
    gone = []
    for item in items(channel_id, store):
        path = folder(channel_id, item["key"])
        waits = any(item[p]["state"] in ("waiting", "sending") for p in PLATFORMS)
        if path and not is_part(path) and not waits and (now or time.time()) - item["made"] > KEEP_DAYS * 86400:
            shutil.rmtree(path, ignore_errors=True)
            gone.append(item["key"])
    if gone:
        print(f"--- library: {len(gone)} published or refused video(s) removed from {channel_id}", file=sys.stderr, flush=True)
    return gone


def date_problem(at, now=None):
    now = now or datetime.now(timezone.utc)
    if at < now + SOON:
        return "past"
    return "far" if at > now + FAR else None


def local_date(text):
    """The page's date field (this computer's clock) -> UTC, or None."""
    try:
        return datetime.fromisoformat(str(text)).astimezone(timezone.utc)
    except ValueError:
        return None


def dates(first, count, every_days):
    """One date a part, at the same hour of the clock, summer time included."""
    local = first.astimezone().replace(tzinfo=None)
    return [(local + timedelta(days=k * every_days)).astimezone(timezone.utc) for k in range(count)]


def ready(series_items):
    """The parts that may be given a date, in order: made, not online, not on its way."""
    return [i for i in series_items if not i["replaced"] and i["youtube"]["state"] in ("kept", "waiting", "failed")]


def next_date(series_items, every_days=2, now=None):
    """The date the page proposes: after the last one of the series, else tomorrow at 18:00."""
    last = max((datetime.fromisoformat(i["youtube"]["at"]) for i in series_items if i["youtube"].get("at")), default=None)
    if last:
        return dates(last, 2, every_days)[1].astimezone().strftime("%Y-%m-%dT%H:%M")
    return ((now or datetime.now()) + timedelta(days=1)).replace(hour=18, minute=0).strftime("%Y-%m-%dT%H:%M")


def publish(channel_id, key, platform, privacy, store, handler, at=None):
    """The user's own click on a kept video: its approval (the pending one, or a new one) decided at once."""
    from app.agent import agent008_platformpublisher as agent008
    path, name = folder(channel_id, key), target(channel_id, platform, key)
    if not path:
        raise KeyError(key)
    with store.connect() as c:
        row = c.execute("SELECT approval_id FROM approvals WHERE action='publish_video' AND target=? AND status='pending'", (name,)).fetchone()
    approval = row["approval_id"] if row else store.request_approval("publish_video", name, agent008.asked(channel_id, platform, path))
    if approval is None:
        raise KeyError(key)
    extra = {"privacy": "public" if privacy == "public" else "private", **({"publish_at": at.isoformat()} if at else {})}
    return store.decide(approval, True, {"publish_video": lambda t, parameters: handler(t, {**parameters, **extra})})
