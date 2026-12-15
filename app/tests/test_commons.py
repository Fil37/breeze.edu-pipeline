"""
Check app/render/commons.py (real photos from Wikimedia Commons, 2026-12-10), offline (the web stubbed):
  1. the licence filter: public domain, CC0, CC BY, CC BY-SA (any version, any port) kept; NC, ND, GFDL, fair
     use, none refused
  2. candidates: the search's order kept, too small, a PDF, a rejected file, a refused licence or a picture made
     by an image model ("OpenAI ChatGPT", seen on Commons) left out; the
     author's HTML made plain text
  3. a query nobody approved gives nothing and waits under "pending"; approved, the photo is fetched and its
     credit line names author and licence (public domain: no author needed); several views may be approved for
     one query; a rejected photo leaves the approvals
  4. a 429 waits (Retry-After) and tries again
  5. a photo is fetched at a standard thumbnail width, never its original nor another width (Wikimedia's 429)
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


ASKED = []


def fake_get(url, params=None, headers=None, timeout=None):
    assert headers and "User-Agent" in headers
    if url != commons.API:
        return Answer(content=b"photo")
    if params.get("iiurlwidth") and "|" not in params["titles"] and params.get("iiprop") == "url":
        ASKED.append(int(params["iiurlwidth"]))
        return Answer(data={"query": {"pages": [{"imageinfo": [{"thumburl": f"https://upload.wikimedia.org/thumb/{params['iiurlwidth']}px"}]}]}})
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
        if commons.photo_for("G. H.  Hardy", get=fake_get) is not None:
            problems.append("a photo nobody approved")
        if "g. h. hardy" not in commons.load_index()["pending"]:
            problems.append("the query not pending")
        chosen = commons.approve("G. H. Hardy", "File:B.jpg", fake_get)
        photo = commons.photo_for("g. h. hardy", get=fake_get)
        if not photo or not os.path.exists(photo["path"]) or chosen["title"] != "File:B.jpg":
            problems.append(f"approved photo: {photo}")
        if commons.load_index()["pending"]:
            problems.append("still pending once approved")
        commons.approve("G. H. Hardy", "File:A.jpg", fake_get)
        both = [p["title"] for p in commons.photos_for("G. H. Hardy", fake_get)]
        if both != ["File:B.jpg", "File:A.jpg"] or commons.photo_for("G. H. Hardy", "File:A.jpg", fake_get)["title"] != "File:A.jpg":
            problems.append(f"two views of one thing: {both}")
        commons.reject("File:A.jpg", "a namesake")
        if [p["title"] for p in commons.photos_for("G. H. Hardy", fake_get)] != ["File:B.jpg"]:
            problems.append("a rejected photo still approved")
        pd = commons.credit(photo)
        by = commons.credit({**chosen, "title": "File:A.jpg", "licence": "CC BY-SA 4.0", "artist": "Jane"})
        if "domaine public" not in pd or "Jane" not in by or "CC BY-SA 4.0" not in by:
            problems.append(f"credits: {pd!r} / {by!r}")
    return report("3. nothing before a person approves; then the photo and its credit", problems)


def case_numbers():
    """The number a person read in `search` gives that photo, whatever order Commons answers in next; an empty answer is
    asked again (2026-12-15: "pencil" gave 20 files, none, then 20 with two of them swapped)."""
    problems, shown, old = [], [], (commons.REVIEW_DIR, commons.PHOTOS_DIR, commons.INDEX_PATH, commons.EMPTY_AGAIN, commons.DOWNLOAD_GAP_SEC)
    with tempfile.TemporaryDirectory() as folder:
        commons.REVIEW_DIR, commons.PHOTOS_DIR = os.path.join(folder, "review"), os.path.join(folder, "photos")
        commons.INDEX_PATH, commons.EMPTY_AGAIN, commons.DOWNLOAD_GAP_SEC = os.path.join(folder, "photos", "index.json"), (0, 0, 0), 0
        empty = [2]

        def moody(url, params=None, headers=None, timeout=None):
            if params and params.get("list") == "search" and empty[0]:
                empty[0] -= 1
                return Answer(data={"query": {"search": []}})
            return fake_get(url, params, headers, timeout)
        try:
            shown = [p["title"] for p in commons.review("pencil", moody)]
            if not shown:
                problems.append("an empty answer was not asked again")
            ORDER.reverse()
            got = commons.approve("pencil", "1", fake_get)["title"]
            if shown and got != shown[0]:
                problems.append(f"number 1 was {shown[0]}, {got} was approved")
        finally:
            if shown and ORDER[0] != "File:A.jpg":
                ORDER.reverse()
            commons.REVIEW_DIR, commons.PHOTOS_DIR, commons.INDEX_PATH, commons.EMPTY_AGAIN, commons.DOWNLOAD_GAP_SEC = old
    return report("6. the number seen is the photo approved", problems)


def case_steps():
    """Wikimedia refuses (429) a direct request at a width not in its standard steps, an original included
    (David Hilbert, 1907: 1185 px wide, refused)."""
    sizes = {w: commons.step_for(w) for w in (1185, 1636, 500, 312, 5000, 90)}
    problems = [] if sizes == {1185: 960, 1636: 1280, 500: 500, 312: 250, 5000: 1920, 90: 120} else [f"steps {sizes}"]
    problems += [] if ASKED and all(w in commons.STEPS for w in ASKED) else [f"widths asked {ASKED}"]
    return report("5. photos fetched only at Wikimedia's standard thumbnail widths", problems)


def case_retry():
    answers = [Answer(429, headers={"Retry-After": "2"}), Answer(200, data={"ok": 1})]
    waits = []
    got = commons.polite(lambda url, **kw: answers.pop(0), commons.API, sleep=waits.append)
    return report("4. a 429 waits and tries again", [] if got.status_code == 200 and waits == [2] else [f"{got.status_code} {waits}"])


if __name__ == "__main__":
    results = [case_licences(), case_candidates(), case_approval(), case_retry(), case_steps(), case_numbers()]
    sys.exit(0 if all(results) else 1)
