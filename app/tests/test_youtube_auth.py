"""
Check the YouTube access tools (app/youtube_auth.py), 2026-11-26: the four channels' tokens had been refused by
Google since 2026-10-30 and nothing said so before a publication failed. No network: Google's answer is faked;
no real .env, supervision base or state file: all in a temporary folder.
  1. TOKEN_WATCH: a token accepted, refused (400 invalid_grant), absent, or Google unreachable, read right; only the
     publishing channels checked (not a disabled one, not in dry run); one incident per refused channel, never twice,
     none when offline; never a token in an incident or in the kept states
  2. RENEW: an unknown channel refused before anything (the 'maths' typo of 2026-11-30); .env writing: the
     channel's line replaced (or added), every other line kept, the file private (0600)
  3. FRESH_KEYS: a renewed token in .env is the one used, not the value the long-running site loaded at its start
     (2026-11-30: the electronics video, approved after the renewal, went up with the old token and was refused)
  4. YOUTUBE_ANGLE_BRACKETS: no '<' or '>' reaches YouTube in a title, description or tag (2026-11-30: the maths
     video on inequalities was refused whole); they become look-alikes, the rest unchanged
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_youtube_auth.py
"""

import json
import os
import stat
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
from app import youtube_auth as ya                                    # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="breeze_youtube_"))
ya.STATE_FILE = TMP / "youtube_tokens.json"                          # never the real instance's file
ya.ENV_FILE = TMP / ".env"
SECRET = "fake_refresh_token_never_shown"      # a fake value: secure_agents reads "fake" as one
ROUTES = [{"channel_id": "breeze_(math)", "enabled": True, "publish_platforms": ["youtube", "tiktok"]},
          {"channel_id": "breeze_(physics)", "enabled": True, "publish_platforms": ["youtube"]},
          {"channel_id": "breeze_(economics)", "enabled": True, "publish_platforms": ["youtube"]},
          {"channel_id": "breeze_(allemand)", "enabled": False, "publish_platforms": ["youtube"]}]
SETTINGS = {"enabled_platforms": ["youtube"], "dry_run": False}
ENV = {"YOUTUBE_CLIENT_ID": "id", "YOUTUBE_CLIENT_SECRET": "secret",
       "YOUTUBE_REFRESH_TOKEN_BREEZE_MATH": SECRET, "YOUTUBE_REFRESH_TOKEN_BREEZE_PHYSICS": SECRET + "2",
       "YOUTUBE_REFRESH_TOKEN_BREEZE_ALLEMAND": SECRET + "3"}


def report(label, problems):
    print(("PASS" if not problems else "FAIL") + f"  {label}")
    for line in problems:
        print(f"        - {line}")
    return not problems


class Answer:
    def __init__(self, code, body):
        self.status_code, self.body = code, body

    def json(self):
        return self.body


def case_watch():
    from app import run_supervision
    problems, asked = [], []

    def google(url, timeout, data):
        asked.append(data["refresh_token"])
        return Answer(200, {}) if data["refresh_token"] == SECRET else Answer(400, {"error": "invalid_grant"})

    store = run_supervision.store(str(TMP / "watch.db"))
    states = ya.check_tokens(store, SETTINGS, ROUTES, ENV, google)
    ya.check_tokens(store, SETTINGS, ROUTES, ENV, google)              # the next start: not opened twice
    got = {c: s["state"] for c, s in states.items()}
    if got != {"breeze_(math)": "ok", "breeze_(physics)": "refused", "breeze_(economics)": "missing"}:
        problems.append(f"states {got}")
    if SECRET + "3" in asked:
        problems.append("the disabled channel's token was tried")
    with store.connect() as c:
        rows = [r["diagnostic"] for r in c.execute("SELECT diagnostic FROM incidents WHERE status='open'")]
    if len(rows) != 2 or not any("physics" in r for r in rows) or not any("economics" in r for r in rows):
        problems.append(f"expected one incident for physics and one for economics: {rows}")
    if any(SECRET in r for r in rows) or SECRET in ya.STATE_FILE.read_text(encoding="utf-8"):
        problems.append("a token shown")
    if not all("youtube_auth renew" in r for r in rows):
        problems.append("an incident does not say how to renew")

    def offline(url, timeout, data):
        raise ConnectionError("no network")
    store2 = run_supervision.store(str(TMP / "offline.db"))
    states = ya.check_tokens(store2, SETTINGS, ROUTES[:1], ENV, offline)
    with store2.connect() as c:
        opened = c.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
    if states["breeze_(math)"]["state"] != "unreachable" or opened:
        problems.append(f"offline read as a refused token: {states} ({opened} incident)")
    if ya.check_tokens(store2, {**SETTINGS, "dry_run": True}, ROUTES, ENV, google) or \
            ya.check_tokens(store2, {"enabled_platforms": [], "dry_run": False}, ROUTES, ENV, google):
        problems.append("tokens checked in dry run or with YouTube disabled")
    return report("1. TOKEN_WATCH: ok / refused / missing / offline, publishing channels only, one incident each", problems)


def case_env():
    problems = []
    env = TMP / "env_test"
    env.write_text("OPENAI_API_KEY=keep\nYOUTUBE_REFRESH_TOKEN_BREEZE_MATH=old\n# comment\nOTHER=1\n", encoding="utf-8")
    ya.write_env("YOUTUBE_REFRESH_TOKEN_BREEZE_MATH", "new", env)
    ya.write_env("YOUTUBE_REFRESH_TOKEN_BREEZE_PHYSICS", "added", env)
    lines = env.read_text(encoding="utf-8").splitlines()
    if lines != ["OPENAI_API_KEY=keep", "YOUTUBE_REFRESH_TOKEN_BREEZE_MATH=new", "# comment", "OTHER=1",
                 "YOUTUBE_REFRESH_TOKEN_BREEZE_PHYSICS=added"]:
        problems.append(f".env written wrong: {lines}")
    if os.name != "nt" and stat.S_IMODE(env.stat().st_mode) != 0o600:
        problems.append(f".env not private: {oct(stat.S_IMODE(env.stat().st_mode))}")
    if ya.token_name("breeze_(electronics)") != "YOUTUBE_REFRESH_TOKEN_BREEZE_ELECTRONICS":
        problems.append("token name differs from agent008's")
    try:                                   # 2026-11-30: a typo saved a token under a name no channel reads
        ya.renew("breeze_(maths)")
        problems.append("a token renewed for an unknown channel")
    except SystemExit as exc:
        if "breeze_(math)" not in str(exc):
            problems.append(f"the refusal does not list the real channels: {exc}")
    return report("2. RENEW's .env: the channel's line replaced or added, the rest kept, private", problems)


def case_fresh():
    from app import agent as helpers
    problems = []
    folder = TMP / "project"
    folder.mkdir(exist_ok=True)
    (folder / ".env").write_text("YOUTUBE_REFRESH_TOKEN_BREEZE_MATH=fake_renewed_token\n", encoding="utf-8")
    saved, before = helpers.BASE_DIR, os.environ.get("YOUTUBE_REFRESH_TOKEN_BREEZE_MATH")
    helpers.BASE_DIR = str(folder)                                       # never the real .env
    os.environ["YOUTUBE_REFRESH_TOKEN_BREEZE_MATH"] = "fake_stale_token_in_memory"
    try:
        if helpers.current_env("YOUTUBE_REFRESH_TOKEN_BREEZE_MATH") != "fake_renewed_token":
            problems.append("the value loaded at start used instead of the renewed one in .env")
        os.environ["ONLY_IN_PROCESS_FAKE"] = "fake_process_value"
        if helpers.current_env("ONLY_IN_PROCESS_FAKE") != "fake_process_value":
            problems.append("a key absent from .env not read from the process environment")
        try:
            helpers.current_env("NOT_SET_ANYWHERE_FAKE")
            problems.append("a missing key did not raise")
        except RuntimeError:
            pass
    finally:
        helpers.BASE_DIR = saved
        os.environ.pop("ONLY_IN_PROCESS_FAKE", None)
        if before is None:
            os.environ.pop("YOUTUBE_REFRESH_TOKEN_BREEZE_MATH", None)
        else:
            os.environ["YOUTUBE_REFRESH_TOKEN_BREEZE_MATH"] = before
    from app.agent import agent008_platformpublisher as a008, agent009_analyticsreader as a009
    import inspect
    for module in (a008, a009):
        if 'require_env(token_name)' in inspect.getsource(module):
            problems.append(f"{module.__name__} still reads the token loaded at start")
    return report("3. FRESH_KEYS: the renewed token in .env used, not the one loaded at the site's start", problems)


def case_brackets():
    from app.agent import agent008_platformpublisher as a008
    problems, sent = [], {}

    class Answer:
        status_code, headers = 200, {"Location": "https://upload.example/fake"}

        def raise_for_status(self):
            pass

        def json(self):
            return {"id": "fake_id"}

    import requests
    saved = requests.post, requests.put, a008.youtube_access_token
    requests.post = lambda url, **kw: sent.setdefault("body", kw.get("json")) and Answer() or Answer()
    requests.put = lambda url, **kw: Answer()
    a008.youtube_access_token = lambda channel: "fake_access"
    video = TMP / "video.mp4"
    video.write_bytes(b"\0" * 2048)
    try:
        a008.upload_to_youtube("breeze_(math)", str(video), {"title": "Si a < b", "description": "2 < 5 donc -2 > -5",
                                                             "tags": ["a<b", "inégalités"]})
    finally:
        requests.post, requests.put, a008.youtube_access_token = saved
    if (sent.get("body") or {}).get("status", {}).get("privacyStatus") != "private":
        problems.append("an upload without a choice is not private")
    snippet = (sent.get("body") or {}).get("snippet") or {}
    text = json.dumps(snippet, ensure_ascii=False)
    if "<" in text or ">" in text:
        problems.append(f"an angle bracket sent to YouTube: {text}")
    if snippet.get("description") != "2 \uff1c 5 donc -2 \uff1e -5" or snippet.get("tags") != ["a\uff1cb", "inégalités"]:
        problems.append(f"the texts changed beyond the brackets: {snippet}")
    return report("4. YOUTUBE_ANGLE_BRACKETS: no < or > sent to YouTube, the rest unchanged", problems)


if __name__ == "__main__":
    results = [case_watch(), case_env(), case_fresh(), case_brackets()]
    sys.exit(0 if all(results) else 1)
