"""
Web overhaul 2026-12-07 (Studio Kit 1.3), checked without a server:
  1. no emoji or pictographic character in the pages (SVG icons of breeze_icons.html instead), the console look
     loaded on every page, and the look rides on /theme/<code> (studio / console)
  2. the dashboard's headline compares each figure and links the channel to open (page.home_headline)
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_web_overhaul.py
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
TEMPLATES = os.path.join(ROOT, "app", "web", "templates")
PICT = re.compile("[←-⇿⌀-⏿■-◿☀-➿⬀-⯿\U0001F300-\U0001FAFF]")


def report(title, problems):
    print(("PASS  " if not problems else "FAIL  ") + title)
    for p in problems:
        print("      - " + p)
    return not problems


def case_pages():
    problems = []
    for folder, _, files in os.walk(TEMPLATES):
        for name in files:
            if not name.endswith(".html") or name.endswith("_icons.html"):
                continue
            text = open(os.path.join(folder, name), encoding="utf-8").read()
            found = PICT.search(text)
            if found:
                problems.append(f"{name}: {found.group(0)!r}")
            if "<html" in text and ("data-look=" not in text or "breeze_console.css" not in text):
                problems.append(f"{name}: no console look")
    from app.web.app import app
    client = app.test_client()
    response = client.get("/theme/console?next=/")
    if response.status_code != 302 or "look=console" not in response.headers.get("Set-Cookie", ""):
        problems.append("/theme/console does not set the look cookie")
    if 'data-look="console"' not in client.get("/").get_data(as_text=True):
        problems.append("the dashboard is not in the console look")
    return report("1. no emoji, console look on every page, look switch on /theme", problems)


def case_headline():
    from app.web.page import home_headline
    cards = [{"channel_id": "a", "enabled": True, "overall": "healthy", "latest": {"video": "v.mp4"}},
             {"channel_id": "b", "enabled": True, "overall": "critical", "latest": {}},
             {"channel_id": "c", "enabled": False, "overall": "not_run", "latest": {}}]
    h = {x["key"]: x for x in home_headline(cards)}
    problems = []
    if h["ready"]["value"] != "1 / 2" or h["ready"]["href"] != "/channel/b":
        problems.append(f"ready: {h['ready']}")
    if h["trouble"]["state"] != "bad" or h["trouble"]["href"] != "/channel/b":
        problems.append(f"trouble: {h['trouble']}")
    if h["active"]["value"] != "2 / 3":
        problems.append(f"active: {h['active']}")
    return report("2. the headline compares each figure and links the channel to open", problems)


sys.exit(0 if all([case_pages(), case_headline()]) else 1)
