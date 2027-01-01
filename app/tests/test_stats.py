"""
Check the YouTube statistics (2026-12-22), without network and without touching app/instance:
  1. the average share watched: each video weighted by its views, one that nobody watched left out (it counted as 0 %)
  2. a video that cannot be read keeps its last figures, the others are read; a refused token is asked once per channel;
     YouTube unreachable: nothing more is asked
  3. analytics.json: the figures by channel and by video, and what agent001 reads (top and saturated topics)
  4. the page: figures, titles escaped, French; the reading in the background, one at a time, CSRF-checked, its failure said
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_stats.py
"""

import json
import os
import sys
import tempfile
import threading
import time
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import requests                                                    # noqa: E402
from app.agent import agent009_analyticsreader as agent009         # noqa: E402
from app.web import app as web, page                               # noqa: E402

ROUTES = page.routes()
A, B = ROUTES[0]["channel_id"], ROUTES[1]["channel_id"]


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def published(channel, video_id, run_id="r1"):
    return {"run_id": run_id, "channel": channel, "stage": "publish", "status": "healthy", "timestamp": "2026-12-01T10:00:00+00:00",
            "data": {"platform": "youtube", "video_id": video_id, "url": "https://www.youtube.com/watch?v=" + video_id}}


def found(views, retention=None, title="T", missing=None):
    return {"views": views, "retention": retention, "missing": missing, "title": title, "privacy": "public"}


def case_average():
    videos = [{"views": 40, "retention": 32.0}, {"views": 10, "retention": 82.0}, {"views": 0, "retention": None}]
    problems = []
    if agent009.summary(videos)["retention"] != 42.0:
        problems.append(f"average: {agent009.summary(videos)}")
    if agent009.summary(videos[2:])["retention"] is not None:
        problems.append("a channel nobody watched has a share watched")
    return report("1. each video counts for its views, one that nobody watched is left out", problems)


def case_partial():
    problems, asked = [], []
    old = {"v2": {"video_id": "v2", "views": 7, "retention": 50.0, "title": "Old", "privacy": "public", "read_at": "2026-12-01"}}

    def token(channel):
        asked.append(channel)
        if channel == B:
            raise RuntimeError("token refused")
        return "t"

    def read(channel, video_id, _token):
        if video_id == "v2":
            raise RuntimeError("500 backend error")
        return found(3, 20.0)
    rows = [published(A, "v1"), published(A, "v2"), published(A, "v3"), published(B, "w1"), published(B, "w2")]
    with patch.object(agent009, "youtube_access_token", token), patch.object(agent009, "read_video_stats", read):
        videos, error = agent009.read_videos(rows, old)
    by_id = {v["video_id"]: v for v in videos}
    if (by_id["v2"]["views"], by_id["v2"]["read_at"]) != (7, "2026-12-01") or by_id["v3"]["views"] != 3:
        problems.append(f"after a failed video: {by_id['v2']} / {by_id['v3']}")
    if asked != [A, B] or not error or by_id["w1"]["read_at"] is not None:
        problems.append(f"tokens asked {asked}, error {error}")
    calls = []

    def offline(*args):
        calls.append(args)
        raise requests.ConnectionError("no network")
    with patch.object(agent009, "youtube_access_token", offline):
        videos, error = agent009.read_videos(rows, old)
    if len(calls) != 1 or "unreachable" not in error or len(videos) != 5:
        problems.append(f"offline: {len(calls)} calls, {error}")
    return report("2. a failed reading keeps the last figures and does not stop the others", problems)


def case_file(folder):
    rows = [{"run_id": "r1", "channel": A, "stage": "research", "data": {"concept": "Topic"}},
            {"run_id": "standalone", "channel": B, "stage": "research", "data": {"concept": "Wrong"}},
            published(A, "v1"), published(A, "v2"), published(A, "v4"), published(B, "w1", "standalone"), published(B, "w2", "standalone")]
    with open(os.path.join(folder, "rows.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f)
    figures = {"v1": found(40, 30.0, "<b>Title</b>"), "v2": found(0), "v4": {**found(0, None, None), "privacy": "gone"}, "w1": found(5, 80.0, "Other"), "w2": found(0, None, None)}
    with patch.object(agent009, "INSTANCE_DIR", folder), patch.object(agent009, "ROWS_PATH", os.path.join(folder, "rows.json")), \
            patch.object(agent009, "youtube_access_token", lambda _: "t"), \
            patch.object(agent009, "read_video_stats", lambda c, v, t: dict(figures[v])):
        data = agent009.refresh({"dry_run": False}, ROUTES)
        kept = agent009.refresh({"dry_run": True}, ROUTES)
    problems = []
    if data["by_channel"][A] != {"views": 40, "ctr": 0.0, "revenue_estimate": 0.04, "retention": 30.0}:
        problems.append(str(data["by_channel"][A]))
    if data["top_topics"] != ["Topic", "Other"] or data["saturated_topics"] != ["Topic"] or data["error"]:
        problems.append(f"topics {data['top_topics']} {data['saturated_topics']} {data['error']}")
    if kept["videos"] != data["videos"] or kept["updated_at"] != data["updated_at"]:
        problems.append("dry_run lost the figures")
    return report("3. analytics.json by channel and by video, agent001's topics kept", problems)


def case_page(folder):
    problems = []
    client = web.app.test_client()
    release, runs = threading.Event(), []

    def reader():
        runs.append(1)
        release.wait(10)
        with web.STATS_LOCK:
            web.STATS.update(running=False, error="RuntimeError: no answer")
    web.app.config["STATS_READER"] = reader
    try:
        with patch.object(page, "INSTANCE_DIR", folder):
            client.get("/lang/fr")
            text = client.get("/stats").get_data(as_text=True)
            for wanted in ("Statistiques", "&lt;b&gt;Title&lt;/b&gt;", "36 %", "publique", "Moins de 100 vues"):
                if wanted not in text:
                    problems.append(f"missing: {wanted}")
            shown = page.stats()
            if len(shown["videos"]) != 4 or [v["video_id"] for v in shown["gone"]] != ["v4"] or \
                    next(c for c in shown["channels"] if c["channel_id"] == A)["videos"] != 2 or "non comptées" not in text:
                problems.append("a video removed from YouTube is counted")
            if "<b>Title</b>" in text:
                problems.append("a title is not escaped")
            if client.post("/stats/refresh", data={"csrf": "forged"}).status_code != 400 or runs:
                problems.append("a reading without the CSRF token accepted")
            token = client.get_cookie("csrf").value
            for _ in range(2):
                client.post("/stats/refresh", data={"csrf": token})
            if "Lecture de YouTube en cours" not in client.get("/stats").get_data(as_text=True):
                problems.append("the page does not say that it is reading")
            release.set()
            for _ in range(100):
                if not web.STATS["running"]:
                    break
                time.sleep(0.02)
            if len(runs) != 1 or "RuntimeError: no answer" not in client.get("/stats").get_data(as_text=True):
                problems.append(f"{len(runs)} readings, or the failure is not shown")
        with tempfile.TemporaryDirectory() as empty, patch.object(page, "INSTANCE_DIR", empty):
            if "Aucune vidéo publiée" not in client.get("/stats").get_data(as_text=True):
                problems.append("the page without any figure")
    finally:
        web.app.config.pop("STATS_READER", None)
        web.STATS.update(running=False, error=None)
    return report("4. the page, and the reading in the background", problems)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        sys.exit(0 if all([case_average(), case_partial(), case_file(folder), case_page(folder)]) else 1)
