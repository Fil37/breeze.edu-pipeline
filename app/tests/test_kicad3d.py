"""
Check the KiCad 3D parts (2026-12-05: KiCad's VRML models pre-rendered by app/render/kicad3d.py):
  1. every model reads (triangles, coloured materials) and its strip is there: TURN views of FRAME px, transparent
     around the part, the part filling a good share of view 0
  2. the schema takes a PART_3D of the list, refuses another; agent004 offers it; the video is credited (KiCad,
     CC BY-SA 4.0) and a Fritzing part beside it keeps its own line without a second licence sentence
  3. the page: drawn, view 0 at first, turning on {"turn": true} (another view a second later); a still in
     app/media/test_kicad3d/
Prints PASS or FAIL per case. Case 3 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_kicad3d.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent007_metadatagenerator as agent007            # noqa: E402
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import solve_layout                              # noqa: E402
from app.models.visual_brief_schema import ComponentType, SceneVisualBrief   # noqa: E402
from app.render import kicad3d                                          # noqa: E402

OUT = os.path.join(ROOT, "app", "media", "test_kicad3d")


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_assets():
    from PIL import Image
    problems = []
    for part in kicad3d.PARTS:
        meshes = kicad3d.read_wrl(kicad3d.model_path(part))
        if sum(len(t) for _, t, _ in meshes) < 100 or len({m["diffuseColor"] for _, _, m in meshes}) < 2:
            problems.append(f"{part}: {len(meshes)} meshes, too few triangles or colours")
        strip = Image.open(kicad3d.sprite_path(part))
        if strip.size != (kicad3d.FRAME[0] * kicad3d.TURN, kicad3d.FRAME[1]) or strip.mode != "RGBA":
            problems.append(f"{part}: strip {strip.size} {strip.mode}")
            continue
        view = strip.crop((0, 0, *kicad3d.FRAME))
        alpha = view.getchannel("A")
        opaque = sum(1 for a in alpha.tobytes() if a > 200) / (kicad3d.FRAME[0] * kicad3d.FRAME[1])
        if alpha.getpixel((0, 0)) != 0 or not 0.04 < opaque < 0.7:
            problems.append(f"{part}: view 0 covers {opaque:.0%} (its corner alpha {alpha.getpixel((0, 0))})")
    return report(f"1. {len(kicad3d.PARTS)} models read, their strips of {kicad3d.TURN} views there", problems)


def brief(part="ic-dip8"):
    return {"scene_id": "1", "text_overlay": {"title": "Le NE555 en vrai"}, "connections": [],
            "entities": [{"id": "chip", "type": "PART_3D", "position": [0, 0, 0], "initial_state": {"part": part, "label": "Le NE555"}}],
            "actions": [{"at": 1.0, "action": "set_state", "target": "chip", "state": {"turn": True}, "cue": "tourne"}]}


def case_schema():
    problems = []
    SceneVisualBrief.model_validate(brief())
    try:
        SceneVisualBrief.model_validate(brief("arduino-mega"))
        problems.append("an unknown part taken")
    except ValueError:
        pass
    if ComponentType.PART_3D not in agent004.STATES or "  * PART_3D:" not in agent004.components_text():
        problems.append("agent004 does not offer PART_3D")
    board = {"scenes": [{"visual_brief": brief()}]}
    lines = agent007.parts_credits(board)
    if lines != [kicad3d.CREDIT]:
        problems.append(f"credits: {lines}")
    board["scenes"].append({"visual_brief": {"entities": [{"id": "r", "type": "REAL_PART", "initial_state": {"part": "resistor", "value": 220}}]}})
    lines = agent007.parts_credits(board)
    if len(lines) != 2 or "Cette vidéo" in lines[0] or "Fritzing" not in lines[0] or lines[1] != kicad3d.CREDIT:
        problems.append(f"credits with a Fritzing part: {lines}")
    return report("2. schema, agent004 and the credit (KiCad, CC BY-SA 4.0)", problems)


def case_page():
    problems = []
    from test_reactive import open_pages
    b = brief()
    solve_layout(b, [], "circuit")
    data = renderer.page_data(b, 4, None)
    data["events"] = b["actions"]
    found = open_pages({"part": data}, """() => { const v = t => { window.seek(t); return E.chip.data.simpleParts.view.getAttribute("viewBox"); };
      return {before: v(0.5), turning: v(1.7), later: v(2.5), conflicts: window.layoutConflicts}; }""")["part"]
    if not found["before"].startswith("0 "):
        problems.append(f"before the turn: {found['before']}")
    if found["turning"] == found["before"] or found["later"] == found["turning"]:
        problems.append(f"not turning: {found}")
    if found["conflicts"]:
        problems.append(f"conflicts: {found['conflicts']}")
    import tempfile
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})
            path = os.path.join(folder, "part.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(renderer.build_page(data))
            renderer.open_scene(page, path)
            page.evaluate("window.seek(0.8)")
            page.screenshot(path=os.path.join(OUT, "ne555.png"))
        finally:
            browser.close()
    return report("3. the page: view 0, then turning; still in app/media/test_kicad3d/", problems)


if __name__ == "__main__":
    results = [case_assets(), case_schema(), case_page()]
    sys.exit(0 if all(results) else 1)
