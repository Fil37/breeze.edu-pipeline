"""
INPUT:  app/schemas/rows.json (stage "publish" rows = published videos, stage "research" rows = topics)
        + YouTube Data / Analytics APIs (read-only, skipped when settings.dry_run=true)
OUTPUT: app/instance/analytics.json = {by_channel:{channel_id:{views, retention, ctr, revenue_estimate}},
        top_topics[], saturated_topics[], videos[{video_id, channel, url, title, privacy, views, retention, read_at}],
        updated_at, error}
NOTES:  Global (not per-channel); runs FIRST in every orchestrator cycle and feeds agent001.
        Read-only on platform APIs, never publishes. Always writes valid JSON, even with 0 videos.
HEALTH: not_healthy if fewer than 3 published videos;
        critical if a platform API read fails.
"""

import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # standalone runs

from app.agent import (INSTANCE_DIR, ROWS_PATH, current_env, finish, load_json, require_env, run_standalone, save_json,
                       utc_now)

AGENT = "agent009"
# What this agent can do (the studio kit's skills, registered by agent000 at start: "proposed" until the
# user approves their activation on the standup).
SKILLS = [
    {"skill_id": "analytics_read", "version": "1.0", "objective": "Read the channels' YouTube analytics",
     "summary": "Top and saturated topics for agent001; never blocks a run."},
]
ESTIMATED_RPM = 1.0  # rough revenue per 1000 views, a placeholder to tune with real payouts
SATURATION_COUNT = 2  # a concept published this many times (any channel) is saturated
TOP_TOPICS = 5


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


def google_reason(response):
    """What Google answered: "403 YouTube Analytics API has not been used in project …". requests keeps only the code."""
    try:
        error = response.json().get("error") or {}
        message = error.get("message") if isinstance(error, dict) else error
    except (ValueError, AttributeError):
        message = None
    return f"{response.status_code} {str(message or 'no reason given')[:300]}"


def read_video_stats(channel_id, video_id, token=None):
    """One video, read-only GET calls: {views, retention (% or None), missing (why no retention, or None), title,
    privacy}. VIEWS_KEPT (2026-12-22): the Analytics API was off in the Google project; its 403 on the first video also
    threw away the views of every channel, which another API gives."""
    import requests
    headers = {"Authorization": "Bearer " + (token or youtube_access_token(channel_id))}
    stats = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=headers, timeout=30,
                         params={"part": "statistics,snippet,status", "id": video_id})
    if not stats.ok:
        raise RuntimeError(google_reason(stats))
    items = stats.json().get("items", [])
    if not items:
        return {"views": 0, "retention": None, "missing": None, "title": None, "privacy": "gone"}   # removed since
    views = int(items[0]["statistics"].get("viewCount", 0))
    found = {"views": views, "retention": None, "missing": None, "title": items[0].get("snippet", {}).get("title"),
             "privacy": items[0].get("status", {}).get("privacyStatus")}
    if not views:                                # nobody watched: no retention to ask for, and 0 % would be false
        return found
    report = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=headers, timeout=30,
                          params={"ids": "channel==MINE", "startDate": "2020-01-01",
                                  "endDate": date.today().isoformat(),
                                  "metrics": "averageViewPercentage", "filters": f"video=={video_id}"})
    if not report.ok:
        return {**found, "missing": google_reason(report)}
    rows = report.json().get("rows")
    return {**found, "retention": float(rows[0][0]) if rows else None}


def read_videos(published, previous):
    """(videos, error). A video that cannot be read keeps its last known figures and their date (`read_at`): a refused
    reading never erases the ones that worked. One token per channel; Google unreachable: nothing more is asked."""
    import requests
    tokens, videos, error, offline = {}, [], None, False
    for row in published:
        channel, data = row["channel"], row["data"]
        old = previous.get(data["video_id"]) or {}
        video = {"views": 0, "retention": None, "title": None, "privacy": None, "read_at": None, **old,
                 "video_id": data["video_id"], "channel": channel, "url": data["url"], "short": data.get("platform") == "shorts",
                 "published_at": data.get("publish_timestamp") or row.get("timestamp")}
        videos.append(video)
        if offline:
            continue
        try:
            if channel not in tokens:
                tokens[channel] = None           # a refused token is not asked again for the channel's other videos
                tokens[channel] = youtube_access_token(channel)
            if tokens[channel] is None:
                continue
            found = read_video_stats(channel, data["video_id"], tokens[channel])
        except (requests.ConnectionError, requests.Timeout) as exc:
            error, offline = f"YouTube unreachable ({type(exc).__name__})", True
            continue
        except Exception as exc:
            error = f"YouTube read failed for {data['video_id']}: {exc}"
            continue
        missing = found.pop("missing")
        if missing:
            error = f"YouTube retention not read: {missing}"
            found["retention"] = video["retention"]
        video.update(found, read_at=utc_now())
    return videos, error


def summary(videos):
    """{views, retention, revenue_estimate, ctr} of a channel's videos. RETENTION_WEIGHTED (2026-12-22): each video
    counts for its views; one that nobody watched no longer counts as « 0 % watched » (electronics: 11 % for 32 %)."""
    views = sum(v["views"] for v in videos)
    seen = [v for v in videos if v["views"] and v["retention"] is not None]
    weight = sum(v["views"] for v in seen)
    # TODO: ctr needs impression data from YouTube Analytics; it stays 0.0 until wired.
    return {"views": views, "ctr": 0.0, "revenue_estimate": round(views / 1000 * ESTIMATED_RPM, 2),
            "retention": round(sum(v["retention"] * v["views"] for v in seen) / weight, 2) if weight else None}


def refresh(settings, routes):
    """Read YouTube and write analytics.json (this agent's run, and the site's Statistics page). -> analytics dict"""
    output_path = os.path.join(INSTANCE_DIR, "analytics.json")
    rows = load_json(ROWS_PATH) or []
    # Topic of each channel run, from agent001's research rows. TOPIC_BY_TITLE (2026-12-22): everything done outside a
    # run shares the id "standalone": the 40 views of the op-amp video went to « parallel circuit ». Those videos are
    # named by their own title; one with neither run nor title is left out (it was sent to agent001 as « unknown »).
    topics = {(r["run_id"], r["channel"]): r["data"].get("concept")
              for r in rows if r.get("stage") == "research" and r["data"].get("concept") and r["run_id"] != "standalone"}
    published = [r for r in rows if r.get("stage") == "publish" and r.get("status") == "healthy"
                 and r["data"].get("url")]
    before = load_json(output_path)
    previous = {v["video_id"]: v for v in before.get("videos") or []}
    on_youtube = [r for r in published if r["data"]["platform"] in ("youtube", "shorts")]
    dry_run = settings.get("dry_run", True)
    videos, error = (list(previous.values()), None) if dry_run else read_videos(on_youtube, previous)
    known = {v["video_id"]: v for v in videos}

    views_by_topic, publish_count_by_topic = {}, {}
    for row in published:
        video = known.get(row["data"].get("video_id")) or {}
        if video.get("privacy") == "gone":       # a duplicate removed from YouTube does not make its topic saturated
            continue
        topic = topics.get((row["run_id"], row["channel"])) or video.get("title")
        if not topic:
            continue
        if row["data"]["platform"] != "shorts":  # the same video a second time, not one more on this topic
            publish_count_by_topic[topic] = publish_count_by_topic.get(topic, 0) + 1
        views_by_topic[topic] = views_by_topic.get(topic, 0) + video.get("views", 0)
    channels = list(dict.fromkeys([r["channel_id"] for r in routes] + [v["channel"] for v in videos]))
    analytics = {
        "by_channel": {c: summary([v for v in videos if v["channel"] == c]) for c in channels},
        "top_topics": [t for t, v in sorted(views_by_topic.items(), key=lambda kv: -kv[1]) if v > 0][:TOP_TOPICS],
        "saturated_topics": sorted(t for t, n in publish_count_by_topic.items() if n >= SATURATION_COUNT),
        "videos": videos, "published_videos": len(published), "error": error,
        "updated_at": before.get("updated_at") if dry_run else utc_now(),
    }
    save_json(output_path, analytics)  # written even on errors, so agent001 always has valid input
    return analytics


def run(channel_id: str, settings: dict, routes: list) -> dict:
    analytics = refresh(settings, routes)
    count, error = analytics["published_videos"], analytics["error"]
    status = "critical" if error else ("healthy" if count >= 3 else "not_healthy")
    return finish("global", AGENT, "analytics", status, os.path.join(INSTANCE_DIR, "analytics.json"),
                  data={"published_videos": count, "saturated_topics": analytics["saturated_topics"]}, error=error)


if __name__ == "__main__":
    run_standalone(run)
