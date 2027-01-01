"""
The kept videos and their dates (app/library.py, agent008, the channel's page). No network, no server, a temporary folder.
Run it: .venv/bin/python app/tests/test_library.py
"""

import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import requests                                                      # noqa: E402

from app import agent as helpers, library, run_supervision           # noqa: E402
from app.agent import agent008_platformpublisher as agent008         # noqa: E402
from app.web import app as web, page                                 # noqa: E402

CHANNEL = "breeze_(electronics)"
results = []


def check(label, good, detail=""):
    results.append(bool(good))
    print(f'{"PASS" if good else "FAIL"}  {label}' + ("" if good else f"\n      {detail}"))


def make(folder, run, part=None, body=b"v"):
    """A finished run, written over the one before as the pipeline does."""
    files = {"metadata.json": {"title": f"Titre {run}", "description": "d"}, "qa.json": {"verdict": "pass"},
             "research.json": {"series": {"subject": "Le processeur", "part": part, "of": 3}} if part else {},
             "manifest.json": {"run_id": run, "artifacts": {"video.mp4": {}}}, "render_manifest.json": {"duration": 60}}
    for name, data in files.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            json.dump(data, f)
    for name in ("video.mp4", "video_vertical.mp4"):
        with open(os.path.join(folder, name), "wb") as f:
            f.write(body * 2000)


class Answer:
    headers = {"Location": "https://upload"}

    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


saved = helpers.channel_dir, agent008.channel_dir, agent008.append_row, helpers.DB_PATH, page.INSTANCE_DIR, requests.post, requests.put, agent008.youtube_access_token
with tempfile.TemporaryDirectory() as root:
    folder = os.path.join(root, CHANNEL)
    os.makedirs(folder)
    rows, sent = [], []
    try:
        helpers.channel_dir = agent008.channel_dir = lambda channel: os.path.join(root, channel)
        agent008.append_row, helpers.DB_PATH, page.INSTANCE_DIR = rows.append, os.path.join(root, "t.db"), root
        store = run_supervision.store()
        web.app.config.update(SUPERVISION_DB=helpers.DB_PATH, PARTS_NOW=True)
        settings = {"enabled_platforms": ["youtube", "tiktok"], "dry_run": False, "publisher": "direct"}

        for n in (1, 2, 3):
            make(folder, f"run-{n}", n, bytes([64 + n]))
            library.keep(CHANNEL)
        items = library.items(CHANNEL, store)
        first = open(os.path.join(library.folder(CHANNEL, "run-1"), "video.mp4"), "rb").read(1)
        check("1. part 3 made, parts 1 and 2 still there, in order", [i["part"] for i in items] == [1, 2, 3] and first == b"A", items)

        agent008.publish_one(CHANNEL, "youtube", settings, os.path.join(folder, "video.mp4"), {"title": "t"}, {})
        make(folder, "run-9", None, b"Z")
        agent008.publish_one(CHANNEL, "youtube", settings, os.path.join(folder, "video.mp4"), {"title": "t"}, {})
        agent008.publish_one(CHANNEL, "youtube", settings, os.path.join(folder, "video.mp4"), {"title": "t"}, {})
        pending = store.approvals()
        check("2. each video its own approval, asked once", [a["target"] for a in pending] == [f"{CHANNEL}:youtube#run-3", f"{CHANNEL}:youtube#run-9"], pending)
        make(folder, "run-10", None, b"Y")
        uploaded = []
        given = agent008.publish_approved(pending[0]["target"], pending[0]["parameters"], settings,
                                          lambda c, p, s, video, m, pub: (uploaded.append((video, m["title"])), pub.update(url="https://y/1"), ("healthy", None))[2])
        check("3. approved after other videos were made: the right one goes up", given["applied"] and "/kept/run-3/" in uploaded[0][0].replace(os.sep, "/")
              and uploaded[0][1] == "Titre run-3", (given, uploaded))
        half = {"run_id": "run-11", "artifacts": {}}
        with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(half, f)
        check("4. a run in progress has no video to keep; a path is no key", library.keep(CHANNEL) is None and library.folder(CHANNEL, "../kept/run-1") is None
              and library.folder(CHANNEL, "..") is None and library.split("breeze_(math):tiktok") == ("breeze_(math)", "tiktok", None))

        # the real upload, its two requests answered here
        def post(url, headers=None, json=None, **_):
            sent.append(json)
            return Answer({})
        with_date = {"id": "abc", "status": {"privacyStatus": "private", "publishAt": "x"}}
        requests.post, requests.put, agent008.youtube_access_token = post, lambda *a, **k: Answer(with_date), lambda channel: "t"
        handler = lambda t, p: agent008.publish_approved(t, p, settings)      # noqa: E731
        web.app.config["HANDLERS"] = {"publish_video": handler}
        client = web.app.test_client()
        client.get("/lang/fr")
        html = client.get(f"/channel/{CHANNEL}").get_data(as_text=True)
        token = client.get_cookie("csrf").value
        check("5. the page: the series, its parts, its dates", all(w in html for w in ("Le processeur", "Partie 1/3", "Partie 3/3", "Programmer toute la série", "Titre run-9")), html[:300])

        def ask(**form):
            return client.post(f"/channel/{CHANNEL}/parts", data={"csrf": token, **form})
        begin = (datetime.now() + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
        past = ask(how="series", subject="Le processeur", at="2020-01-01T10:00", every=2)
        refused = [client.post(f"/channel/{CHANNEL}/parts", data={"how": "public", "key": "run-1"}).status_code, ask(how="date", platform="tiktok", at=begin.isoformat()).status_code,
                   ask(how="public", key="../run-1").headers["Location"].split("parts=")[1].split("#")[0]]
        check("6. a past date, no token, a date for TikTok, a false key: nothing sent", "parts=past" in past.headers["Location"] and refused[0] in (400, 403)
              and refused[1:] == [400, "nothing"] and not sent, (past.headers, refused, sent))
        ask(how="series", subject="Le processeur", at=begin.strftime("%Y-%m-%dT%H:%M"), every=3)
        dates = [datetime.fromisoformat(s["status"]["publishAt"].replace("Z", "+00:00")).astimezone().replace(tzinfo=None) for s in sent]
        state = {i["part"]: i["youtube"]["state"] for i in library.items(CHANNEL, store) if i["part"]}
        check("7. the whole series: part 1 first, one every 3 days, same hour, private until then",
              [s["snippet"]["title"] for s in sent] == ["Titre run-1", "Titre run-2", "Titre run-3"] and dates == [begin + timedelta(days=3 * k) for k in range(3)]
              and all(s["status"]["privacyStatus"] == "private" for s in sent) and set(state.values()) == {"scheduled"}, (sent, dates, state))
        count = len(sent)
        ask(how="series", subject="Le processeur", at=begin.strftime("%Y-%m-%dT%H:%M"), every=3)
        ask(how="public", key="run-1")
        check("8. clicked again: nothing sent twice", len(sent) == count, sent[count:])
        after = library.next_date([i for i in library.items(CHANNEL, store) if i["part"]], 2)
        check("9. the next part's date follows the last one", after == (begin + timedelta(days=8)).strftime("%Y-%m-%dT%H:%M"), after)
        later = datetime.now(timezone.utc) + timedelta(days=30)
        check("10. its date reached, a part is public", library.state({"outcome": {"url": "u", "publish_at": (later - timedelta(days=1)).isoformat()}, "status": "approved"}, later)["state"] == "public")
        requests.put = lambda *a, **k: Answer({"id": "zz", "status": {"privacyStatus": "private"}})
        ask(how="date", key="run-9", at=begin.strftime("%Y-%m-%dT%H:%M"))
        lone = next(i for i in library.items(CHANNEL, store) if i["key"] == "run-9")["youtube"]
        check("11. YouTube drops the date: said private, not scheduled", lone["state"] == "private" and "not its date" in str(rows[-1]["data"].get("error")), (lone, rows[-1]))
        sent.clear()
        requests.put = lambda *a, **k: (sent.append(k["data"].read(1)), Answer({"id": "s1", "status": {"privacyStatus": "public"}}))[1]
        before = next(i for i in library.items(CHANNEL, store) if i["key"] == "run-9")["youtube"]
        ask(how="public", key="run-9", platform="shorts")
        other = library.folder(CHANNEL, "run-2")
        for name, data in (("short.mp4", "S" * 2000), ("short.json", json.dumps({"title": "Titre court", "description": "d"}))):
            with open(os.path.join(other, name), "w", encoding="utf-8") as f:
                f.write(data)
        ask(how="public", key="run-2", platform="shorts")
        ask(how="public", key="run-2", platform="shorts")
        now = {i["key"]: i for i in library.items(CHANNEL, store)}
        check("14. a Short: the vertical video, or its own cut and its own title, once, the usual video unchanged",
              [s if isinstance(s, bytes) else s["snippet"]["title"] for s in sent] == ["Titre run-9", b"Z", "Titre court", b"S"]
              and now["run-9"]["shorts"]["state"] == now["run-2"]["shorts"]["state"] == "public" and now["run-9"]["youtube"] == before
              and now["run-2"]["youtube"]["state"] == "scheduled" and rows[-1]["data"]["platform"] == "shorts", (sent, now["run-2"], rows[-1]))
        shown = client.get(f"/channel/{CHANNEL}").get_data(as_text=True)
        check("15. the page offers it and plays its own cut", "YouTube Shorts" in shown and client.get(f"/video/{CHANNEL}?kept=run-2&format=short").data[:1] == b"S")
        old = os.path.getmtime(library.folder(CHANNEL, "run-9")) + 15 * 86400
        check("12. a video of no series leaves after 14 days, a part never", library.prune(CHANNEL, store, now=old) == ["run-9"] and library.folder(CHANNEL, "run-1"))
        check("13. a kept video is played from its page", client.get(f"/video/{CHANNEL}?kept=run-2").data[:1] == b"B" and client.get(f"/video/{CHANNEL}?kept=../..").status_code == 404)
    finally:
        (helpers.channel_dir, agent008.channel_dir, agent008.append_row, helpers.DB_PATH, page.INSTANCE_DIR, requests.post, requests.put,
         agent008.youtube_access_token) = saved
        for name in ("SUPERVISION_DB", "PARTS_NOW", "HANDLERS"):
            web.app.config.pop(name, None)

sys.exit(0 if all(results) else 1)
