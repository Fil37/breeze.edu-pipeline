"""
Check app/render/commons.py (real photos from Wikimedia Commons, 2026-12-10), offline (the web stubbed):
  1. the licence filter: public domain, CC0, CC BY, CC BY-SA (any version, any port) kept; NC, ND, GFDL, fair
     use, none refused
  2. candidates: the search's order kept, too small, a PDF, a rejected file, a refused licence or a picture made
     by an image model ("OpenAI ChatGPT", seen on Commons) left out; the
     author's HTML made plain text
  3. a query nobody approved gives nothing and waits under "pending"; approved, the photo is fetched and its
     credit line names author and licence (public domain: no author needed)
  4. a 429 waits (Retry-After) and tries again
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_commons.py
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app.render import commons  # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


class Answer:
    def __init__(self, status=200, data=None, content=b"img", headers=None):
        self.status_code, self.data, self.content, self.headers = status, data, content, headers or {}

    def json(self):
        return self.data


def page(title, width=1200, licence="CC BY-SA 4.0", mime="image/jpeg", artist="<a href='x'>Jane &amp; Co</a>"):
    return {"title": title, "imageinfo": [{"descriptionurl": f"https://commons.wikimedia.org/wiki/{title}", "mime": mime,
            "width": width, "height": 800, "thumburl": f"https://upload.wikimedia.org/{title}.jpg",
            "extmetadata": {"LicenseShortName": {"value": licence}, "Artist": {"value": artist},
                            "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0"}}}]}


PAGES = [page("File:B.jpg", licence="Public domain"), page("File:Small.jpg", width=200), page("File:Doc.pdf", mime="application/pdf"),
         page("File:NC.jpg", licence="CC BY-NC-SA 4.0"), page("File:A.jpg"), page("File:Bad.jpg"),
         page("File:AI.jpg", licence="Public domain", artist="OpenAI ChatGPT (GPT-6)")]
ORDER = ["File:A.jpg", "File:Small.jpg", "File:Doc.pdf", "File:NC.jpg", "File:Bad.jpg", "File:AI.jpg", "File:B.jpg"]


def fake_get(url, params=None, headers=None, timeout=None):
    assert headers and "User-Agent" in headers
    if url != commons.API:
        return Answer(content=b"photo")
    if params.get("list") == "search":
        return Answer(data={"query": {"search": [{"title": t} for t in ORDER]}})
    return Answer(data={"query": {"pages": PAGES}})          # by page id, not the search's order


def case_licences():
    keep = ["Public domain", "PD-US", "CC0", "CC BY 4.0", "CC BY-SA 3.0", "CC BY-SA 3.0 de", "cc-by-sa-2.5", "CC BY 2.0"]
    refuse = ["CC BY-NC 4.0", "CC BY-NC-SA 3.0", "CC BY-ND 4.0", "GFDL", "Fair use", "", "All rights reserved"]
    problems = [f"{s!r} refused" for s in keep if not commons.licence_ok(s)]
    problems += [f"{s!r} kept" for s in refuse if commons.licence_ok(s)]
    return report("1. licence filter", problems)


def case_candidates():
    own = commons.load_index
    commons.load_index = lambda: {"approved": {}, "photos": {}, "pending": {}, "rejected": {"File:Bad.jpg": "a group"}}
    found = commons.candidates("x", fake_get)
    commons.load_index = own
    titles = [p["title"] for p in found]
    problems = [] if titles == ["File:A.jpg", "File:B.jpg"] else [f"candidates {titles}"]
    if found and found[0]["artist"] != "Jane & Co":
        problems.append(f"artist {found[0]['artist']!r}")
    return report("2. candidates: search order, size, type, licence, made by AI, rejected", problems)


def case_approval():
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        commons.PHOTOS_DIR, commons.INDEX_PATH = tmp, os.path.join(tmp, "index.json")
        if commons.photo_for("G. H.  Hardy", fake_get) is not None:
            problems.append("a photo nobody approved")
        if "g. h. hardy" not in commons.load_index()["pending"]:
            problems.append("the query not pending")
        chosen = commons.approve("G. H. Hardy", "File:B.jpg", fake_get)
        photo = commons.photo_for("g. h. hardy", fake_get)
        if not photo or not os.path.exists(photo["path"]) or chosen["title"] != "File:B.jpg":
            problems.append(f"approved photo: {photo}")
        if commons.load_index()["pending"]:
            problems.append("still pending once approved")
        pd = commons.credit(photo)
        by = commons.credit({**chosen, "title": "File:A.jpg", "licence": "CC BY-SA 4.0", "artist": "Jane"})
        if "domaine public" not in pd or "Jane" not in by or "CC BY-SA 4.0" not in by:
            problems.append(f"credits: {pd!r} / {by!r}")
    return report("3. nothing before a person approves; then the photo and its credit", problems)


def case_retry():
    answers = [Answer(429, headers={"Retry-After": "2"}), Answer(200, data={"ok": 1})]
    waits = []
    got = commons.polite(lambda url, **kw: answers.pop(0), commons.API, sleep=waits.append)
    return report("4. a 429 waits and tries again", [] if got.status_code == 200 and waits == [2] else [f"{got.status_code} {waits}"])


if __name__ == "__main__":
    results = [case_licences(), case_candidates(), case_approval(), case_retry()]
    sys.exit(0 if all(results) else 1)
