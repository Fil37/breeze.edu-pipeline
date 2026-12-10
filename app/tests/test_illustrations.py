"""
Check an OBJECT's "illustration" (2026-12-10: a real photo from Wikimedia Commons for a named thing, a generated
picture for a generic one, in place of the icon), offline (Commons and the image backends stubbed):
  1. the schema: a commons query or an English prompt with a style is accepted; a prompt in French (the test of
     2026-12-10: pictures off the subject), a commons without query, an illustration on a graph are refused
  2. agent010: the picture goes in the page in place of the icon, with its credit for the manifest; no picture
     (none approved, a backend down) leaves the icon and lists the object as missing; a generated picture gets a
     seed from its prompt when it has none
  3. the page: the photo is drawn in its card, inside the frame, the icon not drawn
  4. agent007: one credit line per picture (a Commons photo: title, author, licence, page; generated: said so); a
     CC BY-SA photo puts the video under CC BY-SA 4.0, said once
Prints PASS or FAIL per case. Case 3 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_illustrations.py
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import solve_layout                              # noqa: E402
from app.models.visual_brief_schema import VisualEntity                 # noqa: E402

TMP = tempfile.mkdtemp()


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def picture(name, size=(1280, 1100), colour=(30, 120, 60)):
    from PIL import Image
    path = os.path.join(TMP, name)
    Image.new("RGB", size, colour).save(path)
    return path


PHOTO = {"title": "File:Intel 4004 on Busicom calculator circuit board.jpg", "page_url": "https://commons.wikimedia.org/wiki/File:X.jpg",
         "licence": "CC BY-SA 4.0", "licence_url": "https://creativecommons.org/licenses/by-sa/4.0", "artist": "MaltaGC",
         "share_alike": True}
MADE = []


def stub():
    board = picture("board.jpg")
    renderer.commons_photos.photo_for = lambda query, title=None, get=None: (
        {**PHOTO, "path": board} if query.lower() == "intel 4004" else None)

    def generate(prompt, style, seed, channel=None):
        MADE.append(seed)
        return None if "down" in prompt else {"path": picture("made.jpg", (1024, 1024), (200, 160, 40)), "source": "pollinations"}
    renderer.image_gen.generate_image = generate
    renderer.illustration_picture.cache_clear()


def obj(i, x, illustration=None, icon="cpu", label=None):
    state = {"icon": icon, "label": label or i}
    if illustration:
        state["illustration"] = illustration
    return {"id": i, "type": "OBJECT", "position": [x, 0, 0], "initial_state": state}


def case_schema():
    problems = []
    for state, ok in (({"illustration": {"source": "commons", "query": "Intel 4004"}}, True),
                      ({"illustration": {"source": "commons", "query": "Cray-1", "title": "File:Cray 1 IMG 9126.jpg"}}, True),
                      ({"illustration": {"source": "generate", "prompt": "an old stamp seen through a magnifying glass", "style": "macro"}}, True),
                      ({"illustration": {"source": "generate", "prompt": "un timbre ancien vu à travers une loupe", "style": "macro"}}, False),
                      ({"illustration": {"source": "generate", "prompt": "an old stamp under a magnifying glass", "style": "oil"}}, False),
                      ({"illustration": {"source": "commons"}}, False),
                      ({"illustration": {"source": "pixabay", "query": "x y"}}, False)):
        try:
            VisualEntity(id="o", type="OBJECT", position=(0, 0, 0), initial_state=state)
            accepted = True
        except ValueError:
            accepted = False
        if accepted != ok:
            problems.append(f"{state['illustration']}: {'accepted' if accepted else 'refused'}")
    try:
        VisualEntity(id="g", type="AXES_GRAPH", position=(0, 0, 0),
                     initial_state={"x_range": [0, 1], "y_range": [0, 1], "illustration": {"source": "commons", "query": "Intel 4004"}})
        problems.append("an illustration on a graph accepted")
    except ValueError:
        pass
    return report("1. schema: commons query or English prompt; French, no query, on a graph refused", problems)


def scene():
    return {"scene_id": "6", "text_overlay": {"title": "Le premier microprocesseur", "subtitle": "Intel 4004, 1971"}, "connections": [],
            "entities": [obj("chip", -3, {"source": "commons", "query": "Intel 4004"}, label="Intel 4004 (1971)"),
                         obj("lens", 3, {"source": "generate", "prompt": "a biconvex glass lens on a stand, studio light", "style": "macro"},
                             icon="microscope", label="Une loupe"),
                         obj("cray", 0, {"source": "commons", "query": "Cray-1"}, icon="building", label="Cray-1")],
            "actions": []}


def case_data():
    problems = []
    brief = scene()
    data = renderer.page_data(brief, 8, 8)
    by_id = {d["id"]: d for d in data["entities"]}
    if not str(by_id["chip"].get("photo", "")).startswith("data:image/jpeg;base64,"):
        problems.append("the 4004's photo not in the page")
    if "photo" in by_id["cray"] or not by_id["cray"].get("icon"):
        problems.append("a query nobody approved: not its icon")
    shown, missing = renderer.illustration_credits(brief)
    credit = {c["id"]: c for c in shown}
    if missing != ["cray"] or "MaltaGC" not in credit.get("chip", {}).get("line", "") or credit.get("lens", {}).get("source") != "generated":
        problems.append(f"credits {shown} missing {missing}")
    if not MADE or not all(isinstance(seed, int) for seed in MADE):
        problems.append(f"generated with seeds {MADE}")
    down = obj("x", 0, {"source": "generate", "prompt": "the backend is down for this one", "style": "macro"})
    if renderer.illustration_of(down)[1] is not None:
        problems.append("a backend down gave a picture")
    return report("2. agent010: the picture in place of the icon, its credit; none -> the icon, listed missing", problems)


def case_page():
    from test_reactive import open_pages
    brief = scene()
    solve_layout(brief, [], "circuit")
    data = renderer.page_data(brief, 8, 8)
    data["events"] = renderer.timeline(brief, 8, 8)
    found = open_pages({"p": data}, """() => { window.seek(4);
      const photo = id => { const c = E[id] && E[id].shape; const img = c && c.querySelector("img"); return c ? {photo: c.classList.contains("photo"),
        w: img ? img.getBoundingClientRect().width : 0, src: img ? img.src.slice(0, 22) : ""} : null; };
      return {chip: photo("chip"), lens: photo("lens"), cray: photo("cray"), conflicts: window.layoutConflicts || []}; }""")["p"]
    problems = []
    for i in ("chip", "lens"):
        if not (found[i] and found[i]["photo"] and found[i]["w"] > 150 and found[i]["src"].startswith("data:image/jpeg")):
            problems.append(f"{i}: {found[i]}")
    if not found["cray"] or found["cray"]["photo"]:
        problems.append(f"cray (no photo) not drawn with its icon: {found['cray']}")
    problems += [c for c in found["conflicts"] if "frame" in c or "title zone" in c]
    return report("3. page: the photos drawn in their cards, inside the frame; the icon where none", problems)


def case_credits():
    """agent007: one line per Commons photo (title, author, licence, page), one for generated pictures; a CC BY-SA
    photo puts the video under CC BY-SA 4.0, said once (the Fritzing line's own "3.0" sentence dropped)."""
    from app.agent import agent007_metadatagenerator as agent007
    from app.render import commons
    hardy = {"title": "File:Godfrey Harold Hardy 1.jpg", "page_url": "https://commons.wikimedia.org/wiki/File:Godfrey_Harold_Hardy_1.jpg",
             "licence": "Public domain"}
    rendered = [{"illustrations": [{"source": "commons", "line": commons.credit(PHOTO), "share_alike": True},
                                   {"source": "generated", "backend": "pollinations"}]},
                {"illustrations": [{"source": "commons", "line": commons.credit(hardy)},
                                   {"source": "commons", "line": commons.credit(PHOTO), "share_alike": True}]}]
    storyboard = {"scenes": [{"visual_brief": {"entities": [{"type": "REAL_PART", "initial_state": {"part": "resistor"}}]}}]}
    lines = agent007.all_credits(rendered, storyboard)
    text = "\n".join(lines)
    problems = []
    if text.count("MaltaGC") != 1 or "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0)" not in text or PHOTO["page_url"] not in text:
        problems.append("the Busicom photo: author, licence, page, once")
    if "« Godfrey Harold Hardy 1 », domaine public" not in text or "générées par IA (pollinations)" not in text:
        problems.append("Hardy (public domain) or the generated pictures")
    if text.count("Cette vidéo") != 1 or not lines[-1].startswith("Cette vidéo est donc proposée sous licence CC BY-SA 4.0") or "BY-SA 3.0 :" in text:
        problems.append("the video's licence: CC BY-SA 4.0, said once")
    alone = agent007.all_credits([{"illustrations": [{"source": "commons", "line": commons.credit(hardy)}]}], storyboard)
    if not any("CC BY-SA 3.0 :" in line for line in alone):
        problems.append("without a CC BY-SA photo, Fritzing's own 3.0 kept")
    if problems:
        problems.append(text)
    return report("4. agent007: each picture credited, the video under CC BY-SA 4.0 with a CC BY-SA photo", problems)


if __name__ == "__main__":
    stub()
    results = [case_schema(), case_data(), case_page(), case_credits()]
    sys.exit(0 if all(results) else 1)
