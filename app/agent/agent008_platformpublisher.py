"""
INPUT:  app/instance/{channel_id}/video.mp4 + metadata.json + subtitles.srt (agent010; optional)
        + app/schemas/routes.json (publish_platforms)
        + settings (dry_run, enabled_platforms, publisher, youtube_upload_limit, youtube_quota_limit)
        + app/schemas/rows.json (what YouTube's quota already gave today, quota_today)
OUTPUT: one row per platform appended to app/schemas/rows.json, stage "publish",
        data = {platform, video_id, url, publish_timestamp, quota_used, privacy}
NOTES:  The ONLY agent that touches platform APIs. YouTube, and TikTok since 2026-11-26 (app/tiktok.py: the
        vertical video, video_vertical.mp4, on the channel's own TikTok account, through a real browser with that
        account's cookies; private; the cookies' validity watched at every start, COOKIE_WATCH).
        A publication is a sensitive action (2026-11-20): the run only asks for it (the socle's request_approval,
        target "<channel>:<platform>", parameters: the video, its and the metadata's sha256, the title, private);
        it is uploaded when the user approves it on the standup, by publish_approved() given to decide(), and only
        if the video and the metadata are still the ones approved. Without that handler nothing is uploaded.
        PRIVACY_CHOSEN (2026-12-22): the user approves "public" or "private"; without an explicit "public" the
        upload is private. What YouTube really applied is kept ("privacy" of the row and of the approval's outcome).
        On YouTube (direct), the subtitles go up as the video's French captions (captions.insert,
        400 units; the refresh token needs the youtube.force-ssl scope). A caption upload that fails
        leaves the video published: not_healthy, with the reason.
        With publisher "uploadpost" the upload goes through Upload-Post instead of the YouTube API.
HEALTH: not_healthy if dry_run, a platform is disabled, there is no real video to upload, or the
        captions did not go up;
        critical if metadata is missing, a key is missing, the YouTube quota is exhausted, or an API call fails.
"""

import json
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # standalone runs

import app.agent as helpers  # helpers.RUN_ID is read at call time (set by the orchestrator)
from app.agent import (ROWS_PATH, append_row, channel_dir, find_route, load_json,
                       current_env, require_env, run_standalone, utc_now)
from app import library, provenance

AGENT = "agent008"
# What this agent can do (the studio kit's skills, registered by agent000 at start: "proposed" until the
# user approves their activation on the standup).
SKILLS = [
    {"skill_id": "platform_publish", "version": "1.0", "objective": "Upload the video, private, to the channel's platforms",
     "summary": "Since 2026-11-20 a publication waits for the user's approval on the standup."},
    {"skill_id": "tiktok_publish", "version": "1.0",
     "objective": "Post the vertical video, private, on the channel's TikTok account after the user's approval",
     "summary": "app/tiktok.py (auto_clip's way): a fresh browser with only that account's cookies, private visibility "
                "read back before posting, one post per account per day, no retry. COOKIE_WATCH: each account's "
                "cookies checked at every start (missing, expired, ending within warn_days, refused by TikTok); one "
                "that needs renewing opens an incident; the standup lists the accounts."},
]
VIDEO_FILE = {"youtube": "video.mp4", "tiktok": "video_vertical.mp4", "shorts": "video_vertical.mp4"}   # what each platform receives
# SHORTS (2027-01-01, the user: the vertical version as a YouTube Short, besides the usual video, to compare after 14 days). A
# vertical video of three minutes at most is a Short for YouTube: the same upload, its own approval. Never asked by a run. A kept
# video may hold another cut for it (short.mp4, short.json, short.srt): then these go out.


def outgoing(folder, platform):
    """(video, metadata, subtitles) a platform receives from this folder."""
    own = [os.path.join(folder, name) for name in ("short.mp4", "short.json", "short.srt")]
    if platform == "shorts" and os.path.isfile(own[0]) and os.path.isfile(own[1]):
        return tuple(own)
    return os.path.join(folder, VIDEO_FILE.get(platform, "video.mp4")), os.path.join(folder, "metadata.json"), os.path.join(folder, "subtitles.srt")


# YOUTUBE_QUOTA (Google's table read on 2026-12-22): uploads have their own daily count (100 videos.insert); the other
# calls share 10,000 units a day. Before, 1600 units an upload; and an approved upload never looked at what the day had
# already used (the orchestrator gave it to the run only).
UPLOAD_LIMIT = 100
UNIT_LIMIT = 10000
CAPTION_COST = 400  # units of one captions.insert
MIN_VIDEO_BYTES = 1024  # anything smaller is a dry-run placeholder, never uploaded
SEVERITY = {"healthy": 0, "not_healthy": 1, "critical": 2}


def youtube_access_token(channel_id):
    import requests
    token_name = "YOUTUBE_REFRESH_TOKEN_" + channel_id.replace("(", "").replace(")", "").upper()
    response = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": current_env("YOUTUBE_CLIENT_ID"),        # FRESH_KEYS: a renewed token works at once
        "client_secret": current_env("YOUTUBE_CLIENT_SECRET"),
        "refresh_token": current_env(token_name),
        "grant_type": "refresh_token",
    })
    response.raise_for_status()
    return response.json()["access_token"]


YOUTUBE_FORBIDDEN = str.maketrans({"<": "\uff1c", ">": "\uff1e"})   # YOUTUBE_ANGLE_BRACKETS


def youtube_text(text):
    """YOUTUBE_ANGLE_BRACKETS (2026-11-30): YouTube refuses '<' and '>' in a title, description or tag (400 on the
    upload): the maths video on inequalities ('2 < 5') was refused whole. They become their full-width twins,
    which read the same."""
    return str(text or "").translate(YOUTUBE_FORBIDDEN)


def upload_to_youtube(channel_id, video_path, metadata, privacy="private", publish_at=None):
    """Resumable upload: 1) send metadata, get an upload URL, 2) PUT the video bytes. -> (video id, url, the privacy
    YouTube applied: a public upload may come back private, by its rules or the account's settings). publish_at (UTC,
    ISO): uploaded private, YouTube makes it public at that date; the privacy is then "scheduled", when it kept the date."""
    import requests
    headers = {"Authorization": "Bearer " + youtube_access_token(channel_id)}
    body = {
        "snippet": {"title": youtube_text(metadata["title"]), "description": youtube_text(metadata["description"]),
                    "tags": [youtube_text(t) for t in metadata.get("tags", [])], "categoryId": "27"},  # 27 = Education
        # TODO: review "made for kids" (COPPA) for channels whose age band starts under 13.
        "status": {"privacyStatus": "public" if privacy == "public" else "private", "selfDeclaredMadeForKids": False},
    }
    if publish_at:
        body["status"].update(privacyStatus="private", publishAt=publish_at.replace("+00:00", "Z"))
    start = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={**headers, "X-Upload-Content-Type": "video/mp4"}, json=body, timeout=30)
    start.raise_for_status()
    with open(video_path, "rb") as f:
        upload = requests.put(start.headers["Location"], headers={**headers, "Content-Type": "video/mp4"},
                              data=f, timeout=1800)
    upload.raise_for_status()
    answer = upload.json()
    video_id = answer["id"]
    if publish_at:
        return video_id, f"https://www.youtube.com/watch?v={video_id}", "scheduled" if (answer.get("status") or {}).get("publishAt") else "private"
    return video_id, f"https://www.youtube.com/watch?v={video_id}", (answer.get("status") or {}).get("privacyStatus") or privacy


def upload_captions(channel_id, video_id, srt_path):
    """The subtitles as the video's French captions (one multipart request: the caption's snippet, then
    the SubRip file)."""
    import requests
    boundary = "breeze-captions"
    snippet = {"snippet": {"videoId": video_id, "language": "fr", "name": "Français", "isDraft": False}}
    with open(srt_path, "rb") as f:
        srt = f.read()
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(snippet)}\r\n"
            f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + srt + f"\r\n--{boundary}--\r\n".encode()
    response = requests.post("https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet",
                             headers={"Authorization": "Bearer " + youtube_access_token(channel_id),
                                      "Content-Type": f"multipart/related; boundary={boundary}"},
                             data=body, timeout=120)
    response.raise_for_status()


def upload_via_uploadpost(channel_id, platform, video_path, metadata):
    # Field names follow Upload-Post's public docs at the time of writing: check them before going live.
    import requests
    with open(video_path, "rb") as f:
        response = requests.post(
            "https://api.upload-post.com/api/upload",
            headers={"Authorization": "Apikey " + require_env("UPLOADPOST_API_KEY")},
            data={"user": channel_id, "title": metadata["title"], "platform[]": [platform]},
            files={"video": f}, timeout=1800)
    response.raise_for_status()
    answer = response.json()
    return answer.get("video_id"), answer.get("url")


def quota_today(now=None):
    """(uploads, units) already used today by every channel, from the publish rows. YouTube's day starts at midnight,
    Pacific time."""
    pacific = ZoneInfo("America/Los_Angeles")
    today = (now or datetime.now(timezone.utc)).astimezone(pacific).date()
    uploads = units = 0
    for row in load_json(ROWS_PATH) or []:
        data = row.get("data") or {}
        if row.get("stage") != "publish" or data.get("platform") not in ("youtube", "shorts") or not data.get("video_id"):
            continue
        if datetime.fromisoformat(row["timestamp"]).astimezone(pacific).date() == today:
            uploads += 1
            units += CAPTION_COST if data.get("captions") else 0
    return uploads, units


def qa_problem(folder):
    """QA_GATE (2026-11-26): why this video cannot go out, or None. Its qa.json must say "pass" with no blocking
    issue left (the physics video of 2026-11-26 had passed with one, before BLOCKING_REJECTS)."""
    qa = load_json(os.path.join(folder, "qa.json")) or {}
    if qa.get("verdict") != "pass":
        return f"the QA did not pass this video (verdict {qa.get('verdict')!r})"
    if qa.get("blocking_count"):
        texts = [i.get("text", "") for i in qa.get("issues") or [] if isinstance(i, dict) and i.get("severity") == "blocking"]
        return f"the QA left {qa['blocking_count']} blocking error(s): {'; '.join(texts)[:300]}"
    return None


def publish_one(channel_id, platform, settings, video_path, metadata, publication):
    """Fill `publication` in place and return (status, error)."""
    if ("youtube" if platform == "shorts" else platform) not in settings.get("enabled_platforms", []):
        return "not_healthy", f"{platform} is disabled"
    if settings.get("dry_run", True):
        return "not_healthy", "dry_run: nothing uploaded"
    if not os.path.exists(video_path) or os.path.getsize(video_path) < MIN_VIDEO_BYTES:
        return "not_healthy", "no real video to upload"
    if platform not in VIDEO_FILE:
        return "not_healthy", f"{platform} publishing is not wired yet"
    problem = qa_problem(os.path.dirname(video_path))
    if problem:
        return "not_healthy", f"not published: {problem}"
    if platform == "tiktok" and not publication.get("approved"):
        from app import tiktok
        a = tiktok.account(settings, channel_id)
        if not a:
            return "not_healthy", f"no TikTok account for {channel_id} (settings tiktok.accounts_by_channel)"
        state = tiktok.cookie_status(channel_id, a["cookies_path"], int(tiktok.conf(settings).get("warn_days", 7)))
        if state["state"] in ("missing", "no_session", "expired", "rejected"):    # no approval asked for nothing
            return "not_healthy", f"TikTok {a.get('label') or channel_id}: {state['text']} ({state['file']})"

    if not publication.get("approved"):             # the run asks; the user's approval uploads (publish_approved)
        try:
            approval = request_publication(channel_id, platform, video_path, metadata)
        except (RuntimeError, OSError) as exc:
            return "not_healthy", f"not asked: {exc}"
        publication["approval_id"] = approval
        return "not_healthy", (f"waiting for the user's approval #{approval} on the standup: nothing uploaded" if approval
                               else "already waiting for the user's approval on the standup: nothing uploaded")

    if platform == "tiktok":
        from app import tiktok
        if publication.get("publish_at"):
            return "not_healthy", "TikTok takes no date from here: send it on the day"
        chosen = {**settings, "tiktok": {**tiktok.conf(settings), "visibility": publication.get("privacy") or "private"}}
        status, error, details = tiktok.publish(channel_id, chosen, video_path, metadata)
        publication.update(details)
        return status, error

    uses_uploadpost = settings.get("publisher") == "uploadpost"
    uploads, units = (0, 0) if uses_uploadpost else quota_today()   # Upload-Post spends its own quota, not ours
    if uploads >= settings.get("youtube_upload_limit", UPLOAD_LIMIT):
        return "critical", f"YouTube quota exhausted ({uploads} uploads today); it restarts at midnight, Pacific time"
    try:
        if uses_uploadpost and publication.get("publish_at"):
            return "not_healthy", "a date needs the direct YouTube upload (settings publisher: direct)"
        if uses_uploadpost:
            video_id, url = upload_via_uploadpost(channel_id, "youtube" if platform == "shorts" else platform, video_path, metadata)
        else:
            video_id, url, publication["privacy"] = upload_to_youtube(channel_id, video_path, metadata,
                                                                      publication.get("privacy") or "private",
                                                                      **({"publish_at": publication["publish_at"]} if publication.get("publish_at") else {}))
    except Exception as exc:
        return "critical", f"{platform} upload failed: {exc}"
    publication.update(video_id=video_id, url=url, publish_timestamp=utc_now())
    if publication.get("publish_at") and publication["privacy"] != "scheduled":
        publication["publish_at"] = None
        return "not_healthy", "YouTube took the video but not its date: it is private, give it a date in YouTube Studio"
    srt_path = outgoing(os.path.dirname(video_path), platform)[2]
    if uses_uploadpost or not os.path.isfile(srt_path):
        return "healthy", None
    if units + CAPTION_COST > settings.get("youtube_quota_limit", UNIT_LIMIT):
        return "not_healthy", "captions not uploaded: YouTube quota exhausted"
    try:
        upload_captions(channel_id, video_id, srt_path)
        publication["quota_used"] = CAPTION_COST
        publication["captions"] = True
    except Exception as exc:
        return "not_healthy", f"captions not uploaded (the token needs the youtube.force-ssl scope): {exc}"
    return "healthy", None


def sha256(path):
    import hashlib
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def asked(channel_id, platform, folder):
    """An approval's parameters: exactly what would go up, from the kept copy `folder` (app/library.py)."""
    video_path, metadata_path, _ = outgoing(folder, platform)
    metadata = load_json(metadata_path)
    return {"run_id": os.path.basename(folder),
            "video": os.path.relpath(video_path, os.path.dirname(channel_dir(channel_id))),  # ANY_SYSTEM: both inside the instance folder
            "video_sha256": sha256(video_path), "metadata_sha256": sha256(metadata_path),
            "title": metadata.get("title"), "privacy": "private"} | ({"format": "vertical 1080x1920"} if platform in ("tiktok", "shorts") else {})


def request_publication(channel_id, platform, video_path, metadata):
    """The approval this publication waits for (the socle's request_approval), or None when the same one is already
    pending. The video is kept first (app/library.py): the next run writes over the channel's folder, and each video has
    its own approval."""
    from app import run_supervision
    store = run_supervision.store()
    key = library.keep(channel_id)
    if key is None:
        raise RuntimeError("the video could not be kept: nothing asked")
    library.prune(channel_id, store)
    return store.request_approval("publish_video", library.target(channel_id, platform, key),
                                  asked(channel_id, platform, library.folder(channel_id, key)))


def publish_approved(target, parameters, settings=None, upload=None):
    """The handler of "publish_video" for the socle's decide(): uploads the approved video, if it and its metadata
    are still the ones approved (sha256), with the settings of the moment (dry_run, enabled platforms, quota).
    `upload` replaces publish_one in tests. Returns the outcome stored with the approval."""
    channel_id, platform, key = library.split(target)
    folder = library.folder(channel_id, key) if key else channel_dir(channel_id)     # no key: asked before 2026-12-22
    if folder is None:
        return {"applied": False, "reason": "the kept video is no longer there: nothing uploaded"}
    video_path, metadata_path, _ = outgoing(folder, platform)
    if not os.path.isfile(video_path) or sha256(video_path) != parameters.get("video_sha256"):
        return {"applied": False, "reason": "the video changed since the request: nothing uploaded"}
    if not os.path.isfile(metadata_path) or sha256(metadata_path) != parameters.get("metadata_sha256"):
        return {"applied": False, "reason": "the metadata changed since the request: nothing uploaded"}
    settings = settings or load_json(os.path.join(helpers.SCHEMAS_DIR, "settings.json")) or {}
    helpers.RUN_ID = parameters.get("run_id") or helpers.RUN_ID
    publication = {"platform": platform, "video_id": None, "url": None, "publish_timestamp": None, "quota_used": 0,
                   "approved": True, "privacy": "public" if parameters.get("privacy") == "public" else "private"}
    if parameters.get("publish_at"):
        why = library.date_problem(datetime.fromisoformat(parameters["publish_at"]))
        if why:
            return {"applied": False, "reason": "the date is too near or already past" if why == "past" else "the date is more than a year away"}
        publication["publish_at"] = parameters["publish_at"]
    status, error = (upload or publish_one)(channel_id, platform, settings, video_path, load_json(metadata_path), publication)
    append_row({"run_id": helpers.RUN_ID, "channel": channel_id, "agent": AGENT, "stage": "publish",
                "data": {**publication, **({"error": error} if error else {})}, "timestamp": utc_now(), "status": status})
    return {"applied": status == "healthy", "status": status, "url": publication.get("url"), "error": error,
            "privacy": publication["privacy"], **({"publish_at": publication["publish_at"]} if publication.get("publish_at") else {})}


def run(channel_id: str, settings: dict, routes: list) -> dict:
    folder = channel_dir(channel_id)
    provenance.check_inputs(channel_id, AGENT, ["video.mp4", "metadata.json"])   # writes nothing in the folder
    metadata = load_json(os.path.join(folder, "metadata.json"))
    route = find_route(routes, channel_id)
    if not metadata or route is None:
        return {"status": "critical", "output_path": ROWS_PATH, "error": "missing metadata.json or channel route"}

    worst_status, errors = "healthy", []
    for platform in route.get("publish_platforms", []):
        publication = {"platform": platform, "video_id": None, "url": None,
                       "publish_timestamp": None, "quota_used": 0}
        video_path = os.path.join(folder, VIDEO_FILE.get(platform, "video.mp4"))
        status, error = publish_one(channel_id, platform, settings, video_path, metadata, publication)
        if error:
            publication["error"] = error
            errors.append(error)
        append_row({"run_id": helpers.RUN_ID, "channel": channel_id, "agent": AGENT, "stage": "publish",
                    "data": publication, "timestamp": utc_now(), "status": status})
        if SEVERITY[status] > SEVERITY[worst_status]:
            worst_status = status
    return {"status": worst_status, "output_path": ROWS_PATH, "error": "; ".join(errors) or None}


if __name__ == "__main__":
    run_standalone(run)
