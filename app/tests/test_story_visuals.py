"""
The story told as in the user's simulation (2026-12-15). Offline, no LLM:
  1. the dates over the picture: none before the first event, never one not told yet, each at its word;
  2. the page draws them inside the frame, the title under them, in both formats;
  3. agent004 in a story: no TIMELINE, no photo nobody approved, the people found by their full name;
  4. a bar, a zero, a prime come one step at a time (nothing ahead of the voice).
Usage: python app/tests/test_story_visuals.py
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from app import story_contract                                                    # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004                    # noqa: E402
from app.agent import agent010_html_renderer as agent010                           # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief                        # noqa: E402
from app.pieces import DRAWN                                                       # noqa: E402

EVENTS = [("vers 300 av. J.-C.", "Euclide : une infinité", "Euclide", "origin"), ("années 1730", "Euler relie somme et nombres premiers", "Leonhard Euler", "origin"),
          ("1859", "L'hypothèse est formulée", "Bernhard Riemann", "turning_point"), ("1900", "Hilbert pose le 8e problème", "David Hilbert", "after"),
          ("1914", "Hardy : une infinité de zéros", "Godfrey Harold Hardy", "after"), ("20 novembre 2026", "Une preuve formelle est annoncée", "Levent Alpöge", "after")]
PLAN = [("hook", []), ("origin", ["t1"]), ("origin", ["t2"]), ("turning_point", ["t3"]), ("explanation", []), ("after", ["t4", "t5"]), ("after", ["t6"]), ("closing", [])]
SCRIPT = {"format": "story", "story_schema_version": story_contract.STORY_SCHEMA_VERSION,
          "timeline": [{"id": f"t{n}", "when": w, "label": label, "who": who, "phase": phase} for n, (w, label, who, phase) in enumerate(EVENTS, 1)],
          "beats": [{"id": f"b{n}", "phase": phase, "timeline_refs": refs} for n, (phase, refs) in enumerate(PLAN, 1)],
          "scenes": [{"scene_id": n, "beat_id": f"b{n}", "narration_text": "x"} for n in range(1, len(PLAN) + 1)]}


def report(name, problems):
    print(("PASS  " if not problems else "FAIL  ") + name)
    for p in problems:
        print(f"      problem: {p}")
    return not problems


def case_strip():
    problems, strips = [], story_contract.story_strip(SCRIPT)
    seen = {i: [e["date"] for e in s["events"]] for i, s in strips.items()}
    expected = {2: 1, 3: 2, 4: 3, 5: 3, 6: 5, 7: 6, 8: 6}
    if {i: len(d) for i, d in seen.items()} != expected:
        problems.append(f"dates shown by scene {seen}, expected {expected} of them")
    if seen[8] != ["−300", "vers 1730", "1859", "1900", "1914", "2026"]:
        problems.append(f"the dates as written: {seen[8]}")
    if strips[6]["new"] != [3, 4] or strips[5]["new"]:
        problems.append("the new events of a scene")
    if story_contract.story_strip({**SCRIPT, "format": "standard"}):
        problems.append("a strip on a video that is not a story")
    spoken = [(0.2, "En"), (0.4, "1900,"), (1.0, "Hilbert"), (6.3, "En"), (6.5, "1914,"), (7.0, "Hardy")]
    times = [e.get("at") for e in agent010.strip_data(strips[6], spoken, 12)["events"]]
    if times != [None, None, None, 0.3, 6.5]:
        problems.append(f"the second date must come on its word: {times}")
    return report("1. the dates over the picture: only those told, each on its word", problems)


def case_page():
    from playwright.sync_api import sync_playwright
    problems, strips = [], story_contract.story_strip(SCRIPT)
    brief = {"scene_id": "8", "text_overlay": {"title": "Ce que dit la phrase de Riemann", "subtitle": "x"}, "connections": [],
             "entities": [{"id": "zeta", "type": "ZETA_LINE", "position": [0, -0.5, 0], "initial_state": {"zeros": 3}}],
             "actions": [{"at": 0, "action": "spawn", "target": "zeta"}]}
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        browser = p.chromium.launch()
        for name, size, portrait in (("wide", {"width": 1920, "height": 1080}, None), ("tall", agent010.PORTRAIT, agent010.PORTRAIT)):
            page = browser.new_page(viewport=size)
            for scene_id in (2, 6, 7, 8):
                data = agent010.page_data(brief, 12, 12, None, "focus", None, None, scene_id)
                data.update(strip=agent010.strip_data(strips[scene_id], None, 12), subtitle="", subtitles=[{"at": 0, "end": 12, "text": "x"}])
                path = os.path.join(folder, f"{name}{scene_id}.html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(agent010.build_page({**data, **({"portrait": portrait} if portrait else {})}))
                agent010.open_scene(page, path)
                page.evaluate("window.seek(11)")
                found = page.evaluate("""() => { const out = [], box = n => n.getBoundingClientRect(), title = box(document.getElementById('title'));
                    const dates = [...document.querySelectorAll('#strip .stop')].map(box), told = [...document.querySelectorAll('#strip .told')].filter(n => +n.style.opacity > 0.5).map(box);
                    for (const r of [...dates, ...told]) if (r.left < 0 || r.right > innerWidth || r.top < 0) out.push('out of the frame');
                    dates.forEach((r, i) => { if (i && dates[i - 1].right > r.left) out.push('two dates over each other'); });
                    for (const r of told) if (r.bottom > title.top && r.top < title.bottom) out.push('a name over the title');
                    if (told.length > 1) out.push('two names at once');
                    return [out, dates.length, window.layoutConflicts || []]; }""")
                shown = len(strips[scene_id]["events"]) if not portrait else min(4, len(strips[scene_id]["events"]))
                if found[0] or found[1] != shown or (not portrait and found[2]):
                    problems.append(f"{name}, scene {scene_id}: {found}, {shown} date(s) expected")
        browser.close()
    return report("2. the page: every date inside the frame, the title clear, wide and tall", problems)


def case_storyboard():
    problems = []
    if agent004.story_people(SCRIPT) != ["Leonhard Euler", "Bernhard Riemann", "David Hilbert", "Godfrey Harold Hardy", "Levent Alpöge"]:
        problems.append(f"the people: {agent004.story_people(SCRIPT)}")
    note = agent004.story_section(SCRIPT, ["David Hilbert"])
    if "David Hilbert." not in note or "SUMMARY_FLOW" not in note or "{photos}" in note or "{{" in note:
        problems.append("the photos or the closing picture missing from the rules")
    def brief(*entities):
        return SceneVisualBrief.model_validate({"scene_id": "1", "text_overlay": {"title": "t"}, "connections": [], "entities": list(entities),
                                                "actions": [{"at": 0, "action": "spawn", "target": entities[0]["id"]}]})
    def photo(name):
        return {"id": "p", "type": "OBJECT", "layer": "CIRCUIT", "position": [0, 0, 0],
                "initial_state": {"icon": "user", "label": name, "illustration": {"source": "commons", "query": name}}}
    line = {"id": "l", "type": "TIMELINE", "layer": "CIRCUIT", "position": [0, 0, 0],
            "initial_state": {"events": [{"date": "1859", "label": "a"}, {"date": "1900", "label": "b"}]}}
    for what, scene, expected in (("a TIMELINE", brief(line), 1), ("an unapproved photo", brief(photo("Leonhard Euler")), 1), ("an approved one", brief(photo("David Hilbert")), 0)):
        got = agent004.story_problems(["1"], {"1": scene}, ["David Hilbert"])
        if len(got) != expected:
            problems.append(f"{what}: {got}")
    from app.render import commons
    old, commons.load_index = commons.load_index, lambda: {"approved": {"to-92 transistor": ["File:A.jpg"], "intel 4004": ["File:B.jpg"]}}
    try:
        found = agent004.named_photos({"scenes": [{"narration_text": "Un transistor en boîtier TO-92."}, {"narration_text": "Intel naît."}]})
    finally:
        commons.load_index = old
    if found != ["to-92 transistor"]:
        problems.append(f"the approved things named in the script: {found}")
    return report("3. agent004: no TIMELINE, only the photos a person approved", problems)


def case_steps():
    problems = []
    for kind, state, layers in (("PRIME_SIEVE", {"n": 100}, 6), ("ZETA_LINE", {"zeros": 4}, 6), ("ZETA_LINE", {"zeros": 3, "line_first": True}, 6),
                                ("CONVERGENCE", {"series": "basel", "at": [1, 2, 10]}, 5), ("CONVERGENCE", {"series": "basel", "at": [1, 2, 10], "table": True}, 5),
                                ("ZETA_LINE", {"zeros": 3, "more": 3, "line_first": True}, 6), ("PRIME_STAIRS", {"x": 1000}, 6),
                                ("MAGNITUDE_BARS", {"bars": [{"label": "a", "value": 6}, {"label": "b", "value": 1.5e9}], "endless": "tous", "sentence": "x"}, 5)):
        out = DRAWN[kind].draw(state, *DRAWN[kind].size)
        if len(out["layers"]) != layers:
            problems.append(f"{kind} {state}: {len(out['layers'])} layers, {layers} expected")
    second = DRAWN["ZETA_LINE"].draw({"zeros": 4}, 1560, 660)["layers"][1]["items"]
    if not {i["s"] for i in second if i["k"] == "text"} == {"14,13"}:
        problems.append("the first zero's layer names another zero")
    stairs = DRAWN["PRIME_STAIRS"].draw({"x": 1000}, 1460, 620)
    if [round(v) for v in stairs["result"].values()] != [168, 145, 178]:
        problems.append(f"the primes up to 1000: {stairs['result']}")
    # 2026-12-16: the storyboard had bars where the model had curves, because nothing named these pieces to the agent
    note = agent004.computed_section({"computed": [{"compute_id": "prime_count", "inputs": {"x": 1000}, "result": {"show": "x", "data": {}}}]})
    if "PRIME_STAIRS" not in note or '"table": true' not in note or '"more"' not in note:
        problems.append("the storyboard rules do not name the curves' pieces")
    return report("4. one layer for each thing said", problems)


def case_tall():
    """In the vertical video each story piece is composed in height and fills the phone's width (2026-12-16: the light
    behind a "focus" scene counted as a drawing, everything was drawn small)."""
    from playwright.sync_api import sync_playwright
    states = {"PRIME_SIEVE": {"n": 100}, "ZETA_LINE": {"zeros": 6}, "CONVERGENCE": {"series": "basel", "at": [1, 2, 3, 4, 5, 10]},
              "PRIME_STAIRS": {"x": 1000}, "MAGNITUDE_BARS": {"bars": [{"label": "cette vidéo", "value": 6}, {"label": "années 1980", "value": 1.5e9}], "endless": "tous"},
              "SUMMARY_FLOW": {"parts": [{"picture": "primes", "label": "nombres premiers"}, {"picture": "curve", "label": "une courbe"}], "sentence": "Une phrase"},
              "CARD_SCENE": {"cards": [{"icon": "ruler", "title": "Un rythme régulier", "text": "1, 2, 2, 4 : rien de fixe", "tone": "blue"}] * 3},
              "AXES_GRAPH": {"x_range": [0, 3], "y_range": [0, 2], "x_label": "temps", "y_label": "hauteur"}}
    problems = []
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport=agent010.PORTRAIT)
        for kind, state in states.items():
            brief = {"scene_id": "1", "text_overlay": {"title": "Un titre"}, "connections": [],
                     "entities": [{"id": "p", "type": kind, "position": [0, -0.5, 0], "initial_state": state}],
                     "actions": [{"at": 0.1, "action": "spawn", "target": "p", "cue": "x"}]}
            data = agent010.page_data(brief, 5, 5, None, "focus", None, agent010.channel_style("breeze_(math)"), 1)
            path = os.path.join(folder, kind + ".html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(agent010.build_page(agent010.portrait_data(data)))
            agent010.open_scene(page, path)
            page.evaluate("window.seek(4.5)")
            box = page.evaluate("(() => { const r = E.p.box.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom]; })()")
            if box[1] - box[0] < 850 or box[0] < 0 or box[1] > 1080 or box[3] > 1400:
                problems.append(f"{kind}: {[round(v) for v in box]}")
        browser.close()
    return report("5. the phone: each piece composed in height, as wide as the screen", problems)


if __name__ == "__main__":
    results = [case_strip(), case_page(), case_storyboard(), case_steps(), case_tall()]
    print(f"{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)
