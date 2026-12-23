"""
The drawn style on trial (2026-12-07, the user after a maths video drawn in fine lines on black: « remplacer les
cartes textuelles par des démonstrations mathématiques »):
  1. a slide (cards, icons, formulas and notes only, with a card or an icon) is sent back by agent004 and blocks in
     agent005's visual_gate, on a drawn channel only (theme chalk); the Riemann run's scene 5 (three cards « Hardy,
     1914 » and a formula) is one; with ZETA_LINE or a TIMELINE beside it, or a formula alone, it is not.
  2. no channel draws yet: the math channel keeps its theme (notebook) until the trial is approved.
  4. the pieces of a drawn channel (the chalk trial of 2026-12-07): a piece shares its scene with one short formula
     at most, a formula never repeats what the piece writes, the same piece in 3 scenes at most and never twice in a
     row unchanged; on the page, a piece shrunk below 17 px of text is a layout conflict
  3. the chalk page: one small chapter line (the titles' room 100 px), black with no spotlight, the pieces' default
     colours turned into the theme's palette, six close zeros of ζ labelled without a conflict.
Offline, except 3 (Chromium, as test_html_scene.py).

  .venv/bin/python app/tests/test_drawn_style.py
"""

import copy
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
from app.agent import agent004_visualbriefgenerator as agent004   # noqa: E402
from app.agent import agent005_educationqa as agent005            # noqa: E402
from app.agent import agent010_html_renderer as agent010          # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief       # noqa: E402

# scene 5 of the Riemann video, as agent004 wrote it (breeze_(math) storyboard.json of 2026-12-07)
HARDY = {'scene_id': '5', 'text_overlay': {'title': 'Hardy : une infinité de zéros', 'subtitle': '1914 : la droite critique', 'clear_previous': True, 'duration': None}, 'entities': [{'id': 'card_5', 'type': 'CARD_SCENE', 'layer': 'CIRCUIT', 'position': [0.0, -0.02, 0.0], 'initial_state': {'cards': [{'icon': 'user', 'title': 'Hardy, 1914', 'text': 'un premier résultat sérieux', 'tone': 'blue'}, {'icon': 'bullseye', 'title': 'Infinité de zéros', 'text': 'sur la droite critique', 'tone': 'red'}, {'icon': 'clipboard', 'title': 'Pas encore tous', 'text': "l'infinité ne suffit pas", 'tone': 'amber'}], 'links': [{'from': 1, 'to': 2, 'label': 'mais'}], 'highlight': 'droite critique'}}, {'id': 'formula_5', 'type': 'TEX_FORMULA', 'layer': 'CIRCUIT', 'position': [0.0, -2.73, 0.0], 'initial_state': {'latex': '\\Re(s)=\\frac{1}{2}', 'tone': 'key'}}], 'connections': [], 'actions': [{'at': 0.54, 'action': 'set_state', 'target': 'card_5', 'state': {'step': 1}, 'cue': 'Godfrey Harold Hardy'}, {'at': 5.65, 'action': 'set_state', 'target': 'card_5', 'state': {'step': 2}, 'cue': 'infinité de zéros'}, {'at': 7.15, 'action': 'spawn', 'target': 'formula_5', 'cue': 'droite critique'}, {'at': 12.49, 'action': 'set_state', 'target': 'card_5', 'state': {'step': 3}, 'cue': 'infinité de zéros ne dit pas'}, {'at': 14.9, 'action': 'emphasize', 'target': 'formula_5', 'effect': 'pulse', 'cue': 'tous les zéros non triviaux'}]}


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def with_piece(brief, kind, state):
    b = copy.deepcopy(brief)
    b["entities"].append({"id": "shown", "type": kind, "position": "RIGHT", "initial_state": state})
    b["actions"].append({"at": 1.0, "action": "spawn", "target": "shown", "cue": "Hardy"})
    return b


def case_slides():
    problems = []
    slide = {"5": SceneVisualBrief.model_validate(HARDY)}
    if not agent004.slide_decks(["5"], slide):
        problems.append("the Hardy scene (three cards and a formula) is not seen as a slide")
    zeros = {"5": SceneVisualBrief.model_validate(with_piece(HARDY, "ZETA_LINE", {"zeros": 5}))}
    timeline = {"5": SceneVisualBrief.model_validate(with_piece(HARDY, "TIMELINE", {
        "events": [{"date": "1859", "label": "Riemann"}, {"date": "1914", "label": "Hardy"}]}))}
    formula = copy.deepcopy(HARDY)
    formula["entities"] = formula["entities"][1:]
    formula["actions"] = [a for a in formula["actions"] if a["target"] != "card_5"]
    alone = {"5": SceneVisualBrief.model_validate(formula)}
    for name, briefs in (("with ZETA_LINE", zeros), ("with a TIMELINE", timeline), ("a formula alone", alone)):
        if agent004.slide_decks(["5"], briefs):
            problems.append(f"{name}: seen as a slide: {agent004.slide_decks(['5'], briefs)}")
    templates = {"5": "focus"}
    if any("slide" in t for t in agent005.visual_gate({"5": HARDY}, templates)):
        problems.append("visual_gate blocks a slide on a channel that does not draw")
    if not any("slide" in t for t in agent005.visual_gate({"5": HARDY}, templates, drawn=True)):
        problems.append("visual_gate lets a slide through on a drawn channel")
    if "PRIME_STAIRS" not in agent004.drawn_note("math") or "PRIME_BLOCKS" not in agent004.components_text():
        problems.append("the drawn note or the menu does not offer the number pieces")
    return report("1. a slide is sent back on a drawn channel, not elsewhere", problems)


def case_no_channel_yet():
    # DEMO_FIRST (the user, 2026-12-22): the logic is on for them all, the chalk look for none
    problems = [f"{c} does not show before it says" for c in ("breeze_(math)", "breeze_(physics)", "breeze_(electronics)",
                                                "breeze_(economics)") if not agent004.drawn_channel(c)]
    if agent010.channel_style("breeze_(math)").get("name") != "notebook":
        problems.append("the math channel's theme changed")
    return report("2. every channel demonstrates, none has the chalk look", problems)


def case_chalk_page():
    from playwright.sync_api import sync_playwright
    import tempfile
    from app.layout_solver import solve_layout
    chalk = {"name": "chalk", **agent010.THEMES["chalk"]}
    blocks = {"scene_id": "1", "text_overlay": {"title": "Les premiers se raréfient", "subtitle": "par tranche de 1000"},
              "connections": [], "entities": [{"id": "piece", "type": "PRIME_BLOCKS", "position": [0, 0, 0],
                                               "initial_state": {"block": 1000, "count": 8}}],
              "actions": [{"at": 0.3, "action": "spawn", "target": "piece", "cue": "voici"}]}
    zeros = [14.134725, 21.022040, 25.010858, 30.424876, 32.935062, 37.586178]
    dots = {"scene_id": "2", "text_overlay": {"title": "Les zéros de ζ"}, "connections": [],
            "entities": [{"id": "ax", "type": "AXES_GRAPH", "position": "CENTER",
                          "initial_state": {"x_range": [-1, 2, 0.5], "y_range": [0, 40, 10]}}]
            + [{"id": f"z{i}", "type": "BODY", "position": [0, 0, 0],
                "initial_state": {"label": f"{z:.2f}".replace(".", ","), "anchor": {"axes": "ax", "x": 0.5, "y": z}}}
               for i, z in enumerate(zeros)],
            "actions": [{"at": 0.3, "action": "spawn", "target": "ax"}]
            + [{"at": 1.5 + i, "action": "spawn", "target": f"z{i}"} for i in range(len(zeros))]}
    problems = []
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": agent010.WIDTH, "height": agent010.HEIGHT})
            solve_layout(blocks, [], "focus")
            path = os.path.join(folder, "blocks.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(agent010.build_page(agent010.page_data(blocks, 12, None, layout="focus", style=chalk)))
            agent010.open_scene(page, path)
            page.evaluate("window.seek(11)")
            found = page.evaluate("""() => ({room: TITLE_ROOM, title: getComputedStyle(TITLE).fontSize,
                light: [...document.querySelectorAll('.focus-light')].some(n => getComputedStyle(n).display !== 'none'),
                bars: [...document.querySelectorAll('rect')].filter(r => r.style.fill).map(r => getComputedStyle(r).fill),
                conflicts: window.layoutConflicts || []})""")
            if found["room"] != 100 or found["title"] != "30px":
                problems.append(f"the chapter line: room {found['room']}, title {found['title']}")
            if found["light"]:
                problems.append("a spotlight on black")
            if not any(c in ("rgb(47, 211, 245)", "#2fd3f5", "#2FD3F5") for c in found["bars"]):
                problems.append(f"the bars are not in the theme's accent: {sorted(set(found['bars']))[:6]}")
            if found["conflicts"]:
                problems.append(f"blocks: {found['conflicts']}")
            path = os.path.join(folder, "zeros.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(agent010.build_page(agent010.page_data(dots, 10, 10, None, "circuit", None, chalk, 2)))
            agent010.open_scene(page, path)
            page.evaluate("window.seek(9.5)")
            conflicts = page.evaluate("window.layoutConflicts || []")
            if conflicts:
                problems.append(f"six close zeros: {conflicts}")
        finally:
            browser.close()
    return report("3. the chalk page: chapter line, black, its palette, close points labelled", problems)


def scene(scene_id, entities):
    return SceneVisualBrief.model_validate({
        "scene_id": scene_id, "text_overlay": {"title": "t"}, "connections": [], "entities": entities,
        "actions": [{"at": 0.5 + i, "action": "spawn", "target": e["id"], "cue": "x"} for i, e in enumerate(entities)]})


ZEROS = lambda n: {"id": "z", "type": "ZETA_LINE", "position": [0, 0, 0], "initial_state": {"zeros": n}}   # noqa: E731
FORMULA = lambda latex, i="f": {"id": i, "type": "TEX_FORMULA", "position": "TOP", "initial_state": {"latex": latex}}   # noqa: E731
TIMELINE = {"id": "tl", "type": "TIMELINE", "position": "BOTTOM",
            "initial_state": {"events": [{"date": "1859", "label": "Riemann"}, {"date": "1914", "label": "Hardy"}]}}


def case_pieces():
    problems = []
    clean = {"1": scene("1", [ZEROS(3), FORMULA("\\zeta(s) = 0")]),
             "2": scene("2", [{"id": "p", "type": "PRIME_STAIRS", "position": [0, 0, 0], "initial_state": {"x": 1000}}]),
             "3": scene("3", [ZEROS(6)]), "4": scene("4", [TIMELINE, FORMULA("N = 23")])}
    if agent004.piece_problems(list(clean), clean):
        problems.append(f"a clean video sent back: {agent004.piece_problems(list(clean), clean)}")
    crowded = {"1": scene("1", [ZEROS(5), TIMELINE, FORMULA("a"), FORMULA("b", "g")])}
    echo = {"1": scene("1", [ZEROS(5), FORMULA("\\Re(s)=\\frac{1}{2}")])}
    same = {"1": scene("1", [ZEROS(5)]), "2": scene("2", [ZEROS(5)])}
    often = {str(i): scene(str(i), [ZEROS(i)]) for i in range(1, 6)}
    for name, briefs, want in (("crowded", crowded, "fills its scene"), ("echo", echo, "repeats what"),
                               ("twice in a row", same, "unchanged"), ("5 times", often, "in 5 scenes")):
        found = agent004.piece_problems(list(briefs), briefs)
        if not any(want in f for f in found):
            problems.append(f"{name}: not sent back ({found})")
    return report("4. a drawn piece alone with one formula, no echo, not over and over", problems)


def case_small_texts():
    from playwright.sync_api import sync_playwright
    import tempfile
    from app.layout_solver import solve_layout
    chalk = {"name": "chalk", **agent010.THEMES["chalk"]}
    crowded = {"scene_id": "1", "text_overlay": {"title": "t"}, "connections": [],
               "entities": [dict(ZEROS(5), position="LEFT"), dict(TIMELINE, position="RIGHT"),
                            dict(FORMULA("\\zeta(s) = 0"), position="TOP_RIGHT"),
                            dict(FORMULA("N = 10^{13}", "g"), position="BOTTOM_RIGHT")],
               "actions": [{"at": 0.3 + i / 2, "action": "spawn", "target": t, "cue": "x"} for i, t in enumerate(("z", "tl", "f", "g"))]}
    alone = {"scene_id": "2", "text_overlay": {"title": "t"}, "connections": [], "entities": [ZEROS(5)],
             "actions": [{"at": 0.3, "action": "spawn", "target": "z", "cue": "x"}]}
    problems, found = [], {}
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": agent010.WIDTH, "height": agent010.HEIGHT})
            for name, brief, layout in (("crowded", crowded, "circuit"), ("alone", alone, "focus")):
                solve_layout(brief, [], layout)
                path = os.path.join(folder, name + ".html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(agent010.build_page(agent010.page_data(brief, 12, None, layout=layout, style=chalk)))
                agent010.open_scene(page, path)
                page.evaluate("window.seek(11)")
                found[name] = [c for c in page.evaluate("window.layoutConflicts || []") if "too small" in c]
        finally:
            browser.close()
    if not found["crowded"]:
        problems.append("a piece shrunk beside a timeline and two formulas not flagged")
    if found["alone"]:
        problems.append(f"a piece alone flagged: {found['alone']}")
    return report("4b. on the page, a drawn piece whose texts fall under 17 px is a conflict", problems)


if __name__ == "__main__":
    results = [case_slides(), case_no_channel_yet(), case_chalk_page(), case_pieces(), case_small_texts()]
    sys.exit(0 if all(results) else 1)
