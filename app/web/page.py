"""Read-only helpers for the web pages. The runs come from app/instance/breeze.db (written by agent000),
the channel list from app/schemas/routes.json, and the last video of each channel from its files in
app/instance/<channel_id>/ (render_manifest.json, metadata.json, qa.json, research.json). Nothing is
written. Returns plain dicts."""

import json
import os
import re
import sys
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from app.agent import INSTANCE_DIR, ROWS_PATH, SCHEMAS_DIR, db_connect, find_route, load_json
from app.agent.agent010_html_renderer import channel_style

AGENT_ORDER = ["agent009", "agent001", "agent002", "agent003", "agent004",
               "agent005", "agent010", "agent007", "agent008"]
AGENT_NAMES = {
    "agent009": "Analytics", "agent001": "Research", "agent002": "Outline", "agent003": "Script",
    "agent004": "Storyboard", "agent005": "QA", "agent006": "Render (Manim)", "agent010": "Render",
    "agent007": "Metadata", "agent008": "Publish",
}
AGENT_JOBS = {
    "agent009": "read the analytics",
    "agent001": "researched a concept",
    "agent002": "built the learning outline",
    "agent003": "wrote the narration",
    "agent004": "wrote the storyboard",
    "agent005": "reviewed the video (QA)",
    "agent006": "rendered the video (Manim, retired)",
    "agent010": "rendered the video",
    "agent007": "wrote the YouTube metadata",
    "agent008": "published the video",
}
STATUS_LABELS = {
    "healthy": "healthy", "not_healthy": "warning", "critical": "critical", "revision_needed": "revision",
    "not_run": "not run", "skipped": "skipped", "prepared": "prepared",
}
STATUS_PHRASES = {
    "healthy": "finished cleanly",
    "not_healthy": "finished with a warning",
    "critical": "failed",
    "prepared": "prepared, waits for your yes",
    "revision_needed": "asked for a revision",
    "not_run": "did not run (an earlier agent failed)",
    "skipped": "skipped on purpose (--skip-agents)",
}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def routes():
    return load_json(os.path.join(SCHEMAS_DIR, "routes.json")) or []


def channel_theme(channel_id):
    """The colours of the channel's video theme (agent010), for its card and page."""
    style = channel_style(channel_id)
    tokens = style.get("tokens", {})
    accent = tokens.get("accent") if HEX.match(str(tokens.get("accent", ""))) else "#3B82F6"
    return {"name": style.get("name") or "notebook", "accent": accent}


def next_daily_run(cron):
    """Next run time for simple daily crons like "0 9 * * *" (minute hour * * *).
    Anything more complex is shown as the raw cron string. The app never schedules anything itself."""
    parts = cron.split()
    if len(parts) != 5 or parts[2:] != ["*", "*", "*"] or not (parts[0].isdigit() and parts[1].isdigit()):
        return cron
    now = datetime.now()
    candidate = now.replace(hour=int(parts[1]), minute=int(parts[0]), second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate.strftime("%Y-%m-%d %H:%M")


def agent_statuses(conn, run_id, channel_id):
    rows = conn.execute("SELECT agent, status FROM reports WHERE run_id = ? AND channel = ?", (run_id, channel_id))
    found = {row["agent"]: row["status"] for row in rows}
    # The render slot is agent010's; older runs rendered by agent006 (Manim, retired) still show it.
    order = [("agent006" if name == "agent010" and "agent006" in found and "agent010" not in found else name)
             for name in AGENT_ORDER]
    return [{"agent": name, "name": AGENT_NAMES.get(name, name), "status": found.get(name, "not_run")} for name in order]


def video_path(channel_id, vertical=False):
    """app/instance/<channel_id>/video.mp4 (video_vertical.mp4: the TikTok one) for a channel of routes.json, if it
    exists; else None."""
    if find_route(routes(), channel_id) is None:
        return None
    path = os.path.join(INSTANCE_DIR, channel_id, "video_vertical.mp4" if vertical else "video.mp4")
    return path if os.path.isfile(path) else None


def latest(channel_id):
    """What the channel's folder holds of its last video: the video, its scenes (the plan included),
    its YouTube title and chapters, the QA's verdict. Missing files give empty values."""
    folder = os.path.join(INSTANCE_DIR, channel_id)
    read = lambda name: load_json(os.path.join(folder, name)) if os.path.isdir(folder) else {}
    manifest, metadata, qa, research, storyboard = (read(n) for n in ("render_manifest.json", "metadata.json", "qa.json",
                                                                        "research.json", "storyboard.json"))
    path = video_path(channel_id)
    titles = {str(s.get("scene_id")): ((s.get("visual_brief") or {}).get("text_overlay") or {}).get("title")
              for s in storyboard.get("scenes", [])}           # for videos rendered before the manifest kept them
    scenes = [{"scene_id": s.get("scene_id"),
               "title": s.get("title") or titles.get(str(s.get("scene_id"))) or f"Scene {s.get('scene_id')}",
               "plan": s.get("scene_id") == "plan", "start": s.get("start_sec"), "duration": s.get("duration_sec"),
               "voice": s.get("voice_engine"), "status": s.get("status"), "conflicts": len(s.get("layout_conflicts") or [])}
              for s in manifest.get("scenes", [])]
    issues = [{"scene_id": i.get("scene_id"), "text": i.get("text"), "severity": i.get("severity")}
              for i in qa.get("issues", []) if isinstance(i, dict)]
    return {
        "video": bool(path),
        "vertical": bool(video_path(channel_id, vertical=True)),
        "rendered_at": (manifest.get("rendered_at") or "")[:16].replace("T", " "),
        "duration": manifest.get("duration"),
        "voice_engine": manifest.get("voice_engine"),
        "render_status": manifest.get("status"),
        "pronunciation": manifest.get("pronunciation"),
        "scenes": scenes,
        "title": metadata.get("title"),
        "chapters": [{"time": c.split(" ", 1)[0], "seconds": seconds(c.split(" ", 1)[0]), "title": c.split(" ", 1)[-1]}
                     for c in metadata.get("chapters", []) if isinstance(c, str) and " " in c],
        "concept": research.get("concept"),
        "research": research_proof(research),
        "visual": visual_summary(manifest, storyboard),
        "qa": {"verdict": qa.get("verdict"), "scores": qa.get("scores") or {}, "issues": issues,
               "corrected": qa.get("corrected_count", 0), "blocking": qa.get("blocking_count", 0)} if qa else None,
    }


def visual_summary(manifest, storyboard):
    """The video's visual quality (app/render/quality.py): the score agent010 wrote, or measured now for a video
    rendered before it."""
    quality = (manifest or {}).get("visual_quality")
    if not quality and (manifest or {}).get("scenes") and storyboard:
        from app.render.quality import visual_quality
        quality = visual_quality(storyboard, manifest["scenes"])
    if not quality:
        return None
    return {"score": quality["score"], "templates": quality.get("templates", {}), "penalties": quality.get("penalties", {}),
            "conflicts": quality.get("conflicts", 0), "still": quality.get("still", [])}


def research_proof(research):
    """How agent001's research was made (app/web_research.py, 2026-12-05): the live pages read and when, the sources
    opened; "memory" for a research made before it (or offline): its sources come from the LLM's memory."""
    if not research or research.get("episode"):          # the German programme: no research, its own examples
        return None
    live = research.get("live_research") or {}
    sources = [s for s in research.get("sources") or [] if isinstance(s, dict)]
    return {"live": bool(live.get("pages")), "at": str(live.get("queried_at") or "")[:16].replace("T", " "),
            "pages": [p for p in live.get("pages") or [] if isinstance(p, dict)], "error": live.get("error"),
            "verified": sum(1 for s in sources if s.get("verified")), "sources": len(sources),
            "story": research.get("format") == "story", "timeline": research.get("timeline") or [],
            # FACT_CHECK_VISIBLE (audit 2026-12-16): the review sees whether the citation check ran, and the facts
            # left unverified (or dropped) with their citation — a plain signal, nothing is blocked.
            "fact_check": live.get("fact_check_status"),
            "unverified_facts": [{"fact": f.get("fact"), "source": f.get("source"), "quote": f.get("quote")}
                                 for f in (research.get("unverified_facts") or []) if isinstance(f, dict)],
            "dropped_facts": [{"fact": f.get("fact"), "source": f.get("source"), "why": f.get("why_dropped")}
                              for f in (research.get("unsourced_facts") or []) if isinstance(f, dict)]}


def seconds(timestamp):
    """"1:05" -> 65; anything else -> None."""
    match = re.fullmatch(r"(\d+):(\d{2})", timestamp)
    return int(match.group(1)) * 60 + int(match.group(2)) if match else None


def dashboard():
    """One dict per channel in routes.json, whether or not it has run yet."""
    cards = []
    with db_connect() as conn:
        for route in routes():
            channel = conn.execute("SELECT * FROM channels WHERE channel_id = ?", (route["channel_id"],)).fetchone()
            channel = dict(channel) if channel else {}
            cards.append({
                "channel_id": route["channel_id"],
                "name": route["name"],
                "enabled": route.get("enabled", False),
                "theme": channel_theme(route["channel_id"]),
                "overall": channel.get("overall_status", "not_run"),
                "last_topic": channel.get("last_topic"),
                "last_video_url": channel.get("last_video_url"),
                "last_run_at": (channel.get("last_run_at") or "")[:16].replace("T", " ") or None,
                "next_run": next_daily_run(route.get("schedule_cron", "")),
                "agents": agent_statuses(conn, channel.get("last_run_id"), route["channel_id"]) if channel else [],
                "latest": latest(route["channel_id"]),
            })
    return cards


def home_headline(cards):
    """Web overhaul 2026-12-07 (Studio Kit 1.3): channels with a video ready against the active ones, channels in
    trouble with the first to open, active against declared; computed from the dashboard cards, never in the template.
    Label and next action in English, translated by the page."""
    active = [c for c in cards if c["enabled"]]
    ready = [c for c in active if (c.get("latest") or {}).get("video")]
    trouble = [c for c in cards if c["overall"] in ("critical", "revision_needed", "not_healthy")]
    worst = sorted(trouble, key=lambda c: c["overall"] != "critical")
    link = lambda c: "/channel/" + c["channel_id"] if c else None  # noqa: E731
    return [
        {"key": "ready", "label": "Video files produced", "next": "Open",
         "state": "good" if active and len(ready) == len(active) else "warn",
         "value": "%d / %d" % (len(ready), len(active)), "cmp": ("active channels",),
         "href": link(next((c for c in active if c not in ready), None))},
        {"key": "trouble", "label": "Channels in trouble", "next": "Open the worst",
         "state": "bad" if any(c["overall"] == "critical" for c in trouble) else "warn" if trouble else "good",
         "value": len(trouble), "cmp": ("warning, to revise or critical",), "href": link(worst[0] if worst else None)},
        {"key": "active", "label": "Active channels", "next": "", "state": "good",
         "value": "%d / %d" % (len(active), len(cards)), "cmp": ("declared in routes.json",), "href": None},
    ]


def channel_page(channel_id):
    """The last video, the last 10 runs, topics, published videos and QA rejections for one channel.
    None if the channel is not in routes.json."""
    route = find_route(routes(), channel_id)
    if route is None:
        return None
    with db_connect() as conn:
        runs = [dict(r) for r in conn.execute(
            "SELECT * FROM runs WHERE channel = ? ORDER BY started_at DESC LIMIT 10", (channel_id,))]
        rows = [dict(r) for r in conn.execute(
            "SELECT * FROM rows WHERE channel = ? AND stage IN ('publish', 'qa') ORDER BY timestamp DESC", (channel_id,))]
        last_run = runs[0]["run_id"] if runs else None
        agents = agent_statuses(conn, last_run, channel_id) if last_run else []
    for row in rows:
        row["data"] = json.loads(row["data"])
    return {
        "route": route,
        # not "theme": the page gets these keys beside the context's light/dark "theme", which it replaced (the
        # channel pages were never dark, 2026-12-07)
        "video_theme": channel_theme(channel_id),
        "latest": latest(channel_id),
        "agents": agents,
        "runs": runs,
        "topics": list(dict.fromkeys(r["topic"] for r in runs if r["topic"])),
        "videos": published_videos(channel_id, rows),
        "rejections": [r for r in rows if r["stage"] == "qa" and r["data"].get("verdict") == "reject"],
    }


def published_videos(channel_id, db_rows):
    """APPROVED_PUBLICATIONS (2026-11-30): the channel's uploads, newest first. The database only gets a run's rows
    when the run ends; a publication approved on the standup (outside any run) is only in rows.json, so the page
    said "Nothing published yet" after two real uploads. Both are read, each video once (by its URL)."""
    found = {}
    log = load_json(ROWS_PATH) or []
    for row in [r for r in db_rows if r["stage"] == "publish"] + [r for r in log if isinstance(r, dict)
                                                                  and r.get("channel") == channel_id and r.get("stage") == "publish"]:
        url = (row.get("data") or {}).get("url")
        if url and url not in found:
            found[url] = {"timestamp": row.get("timestamp"), "data": row["data"]}
    return sorted(found.values(), key=lambda r: str(r["data"].get("publish_timestamp") or r["timestamp"] or ""), reverse=True)


FEW_VIEWS = 100          # under this, no conclusion from the figures


def stats():
    """The Statistics page: analytics.json as agent009 last wrote it (nothing is asked to YouTube here)."""
    data = load_json(os.path.join(INSTANCE_DIR, "analytics.json"))
    names = {r["channel_id"]: r["name"] for r in routes()}
    videos = sorted(({**v, "name": names.get(v["channel"], v["channel"])} for v in data.get("videos") or []),
                    key=lambda v: (-v["views"], str(v.get("published_at") or "")))
    gone = [v for v in videos if v.get("privacy") == "gone"]      # no longer on YouTube: listed apart, never counted
    videos = [v for v in videos if v.get("privacy") != "gone"]
    channels = [{"channel_id": c, "name": names.get(c, c), "videos": sum(v["channel"] == c for v in videos),
                 "views": f["views"], "retention": f["retention"]}
                for c, f in (data.get("by_channel") or {}).items()] if videos or gone else []
    seen = [v for v in videos if v["views"] and v["retention"] is not None]
    weight = sum(v["views"] for v in seen)
    total = sum(v["views"] for v in videos)
    return {"videos": videos, "gone": gone, "channels": sorted(channels, key=lambda c: -c["views"]), "total_views": total,
            "public": sum(v.get("privacy") == "public" for v in videos), "few": total < FEW_VIEWS,
            "retention": sum(v["retention"] * v["views"] for v in seen) / weight if weight else None,
            "updated_at": data.get("updated_at"), "read_error": data.get("error")}


def standup():
    """One line per agent, per channel, for the most recent run."""
    with db_connect() as conn:
        last = conn.execute("SELECT run_id FROM reports ORDER BY timestamp DESC, id DESC LIMIT 1").fetchone()
        if last is None:
            return {"run_id": None, "groups": []}
        reports = [dict(r) for r in conn.execute(
            "SELECT * FROM reports WHERE run_id = ? ORDER BY id", (last["run_id"],))]
    groups = {}
    for report in reports:
        if report["channel"] != "global" and report["agent"] == "agent009":
            continue  # agent009 runs once per cycle: shown once, on its global line
        sentence = (f"{report['agent']} · {AGENT_JOBS.get(report['agent'], report['agent'])}: "
                    f"{STATUS_PHRASES.get(report['status'], report['status'])}")
        if report["status"] not in ("not_run", "skipped") and report["duration_sec"] is not None:
            sentence += f", in {report['duration_sec']:.1f} s"
        groups.setdefault(report["channel"], []).append(
            {"agent": report["agent"], "status": report["status"], "text": sentence, "error": report["error"]})
    names = {r["channel_id"]: r["name"] for r in routes()}
    return {"run_id": last["run_id"],
            "groups": [{"channel_id": channel, "name": names.get(channel, "Global" if channel == "global" else channel),
                        "theme": channel_theme(channel), "lines": lines} for channel, lines in groups.items()]}


def costs(days=14):
    """What the runs cost, from app/costs.py's app/instance/costs_history.json (it counts the voice too): the last
    run (every channel of the last orchestrator run) with its AI and voice parts, and one row per day (runs,
    LLM calls, tokens, then DeepSeek $, Neon credits (Gemini, GPT, Claude) $, ElevenLabs $, snapgen $, total), newest first; "neon": what is left of the credit
    of settings "prices" "neon_credit", from the runs recorded here only. None when nothing is recorded yet."""
    history = [h for h in load_json(os.path.join(INSTANCE_DIR, "costs_history.json")) or []
               if isinstance(h, dict) and isinstance(h.get("total"), dict) and h.get("finished_at")]
    if not history:
        return None
    sum_up = lambda rows: {
        "runs": len(rows), "llm_calls": sum(r["total"].get("llm_calls", 0) for r in rows),
        "tokens": sum(r["total"].get("input_tokens", 0) + r["total"].get("output_tokens", 0) for r in rows),
        "llm_cost": round(sum(r["total"].get("llm_cost", 0) for r in rows), 4),
        "neon_cost": round(sum(r["total"].get("neon_cost", 0) for r in rows), 4),
        "other_llm_cost": round(sum(r["total"].get("llm_cost", 0) - r["total"].get("neon_cost", 0) for r in rows), 4),
        "tts_cost": round(sum(r["total"].get("tts_cost", 0) for r in rows), 4),
        "media_cost": round(sum(r["total"].get("media_cost", 0) for r in rows), 4),
        "cost": round(sum(r["total"].get("cost", 0) for r in rows), 4)}
    last = max(history, key=lambda h: h["finished_at"])
    run = [h for h in history if h.get("orchestrator_run_id") == last.get("orchestrator_run_id")] if \
        last.get("orchestrator_run_id") else [last]
    by_day = {}
    for h in history:
        by_day.setdefault(h["finished_at"][:10], []).append(h)
    credit = ((load_json(os.path.join(SCHEMAS_DIR, "settings.json")) or {}).get("prices") or {}).get("neon_credit")
    used = round(sum(h["total"].get("neon_cost", 0) for h in history), 4)
    return {"currency": last.get("currency", "USD"),
            "neon": {"credit": credit, "used": used, "left": round(credit - used, 2)} if credit else None,
            "last": {**sum_up(run), "run_id": last.get("orchestrator_run_id") or last.get("run_id"),
                     "channels": [h["channel"] for h in run]},
            "days": [{"day": day, **sum_up(rows)} for day, rows in sorted(by_day.items(), reverse=True)[:days]]}
