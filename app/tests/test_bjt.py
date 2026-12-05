"""
Check the bipolar transistor (BJT, 2026-12-05: two runs on "Les transistors" stopped at the QA, "BJT non
représentable": the renderer had only the MOSFET, the LLM drew a SWITCH instead):
  1. the schema takes a BJT (base, collector, emitter); agent004 knows it ("transistor" in a label is a BJT);
     a battery -> LED -> transistor loop is closed (the current goes through a three-port part)
  2. the layout places it as a schematic part (ports where agent010 draws them)
  3. the page: drawn, its mode written ("bloqué", "actif", "saturé") and its collector-emitter coloured as the
     set_state says; no overlap; a still saved for a look (app/media/test_bjt/)
Prints PASS or FAIL per case. Case 3 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_bjt.py
"""

import copy
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import PORT_AT, SHAPES, solve_layout             # noqa: E402
from app.models.visual_brief_schema import COMPONENT_PORTS, ComponentType, SceneVisualBrief   # noqa: E402

OUT = os.path.join(ROOT, "app", "media", "test_bjt")


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def part(id_, type_, label=None, **state):
    return {"id": id_, "type": type_, "position": [0, 0, 0], "initial_state": {**({"label": label} if label else {}), **state}}


def wire(a, b):
    (sa, pa), (sb, pb) = a.split("."), b.split(".")
    return {"source_id": sa, "source_port": pa, "target_id": sb, "target_port": pb}


def common_emitter():
    """A 9 V battery, Rc and an LED on the collector, Rb on the base from the + side, the emitter to the battery's -."""
    entities = [part("bat", "BATTERY", "Pile 9 V"), part("rc", "RESISTOR", "Rc 470 Ω"), part("led", "LED", "LED"),
                part("rb", "RESISTOR", "Rb 10 kΩ"), part("t1", "BJT", "T1 (NPN, β = 100)")]
    wires = [wire("bat.positive", "rc.left"), wire("rc.right", "led.anode"), wire("led.cathode", "t1.collector"),
             wire("bat.positive", "rb.left"), wire("rb.right", "t1.base"), wire("t1.emitter", "bat.negative")]
    actions = [{"at": 1.0, "action": "set_state", "target": "t1", "state": {"mode": "active"}, "cue": "actif"},
               {"at": 2.5, "action": "set_state", "target": "t1", "state": {"mode": "saturated"}, "cue": "saturé"},
               {"at": 2.5, "action": "set_state", "target": "led", "state": {"on": True}, "cue": "saturé"}]
    return {"scene_id": "1", "text_overlay": {"title": "Le transistor NPN"}, "entities": entities,
            "connections": wires, "actions": actions}


def case_schema():
    problems = []
    if COMPONENT_PORTS.get(ComponentType.BJT) != ("base", "collector", "emitter"):
        problems.append(f"ports: {COMPONENT_PORTS.get(ComponentType.BJT)}")
    brief = SceneVisualBrief.model_validate(common_emitter())
    if agent004.open_circuits(brief):
        problems.append(f"a closed loop through the transistor called open: {agent004.open_circuits(brief)}")
    cut = common_emitter()
    cut["connections"] = [c for c in cut["connections"] if c["source_id"] != "t1"]
    if not agent004.open_circuits(SceneVisualBrief.model_validate(cut)):
        problems.append("a loop cut at the emitter not called open")
    mosfet = common_emitter()
    mosfet["entities"][-1] = part("t1", "MOSFET", "T1")
    for c in mosfet["connections"]:
        for side in ("source", "target"):
            if c[f"{side}_id"] == "t1":
                c[f"{side}_port"] = {"base": "gate", "collector": "drain", "emitter": "source"}[c[f"{side}_port"]]
    if agent004.open_circuits(SceneVisualBrief.model_validate(mosfet)):
        problems.append("a closed loop through a MOSFET called open")
    if agent004.OWN_TYPE_WORDS.get("transistor") != "BJT" or ComponentType.BJT not in agent004.STATES:
        problems.append("agent004 does not offer the BJT for a transistor")
    if "BJT" not in agent004.components_text():
        problems.append("the BJT not in agent004's prompt")
    return report("1. schema and agent004: a BJT, its loop closed through it, offered for 'transistor'", problems)


def case_layout():
    problems = []
    if SHAPES.get("BJT") != (120, 140) or set(PORT_AT.get("BJT", {})) != {"base", "collector", "emitter"}:
        problems.append("the layout does not know the BJT's size or ports")
    if set(renderer_ports()) != {"base", "collector", "emitter"}:
        problems.append(f"agent010's PORTS for the BJT: {renderer_ports()}")
    b = common_emitter()
    solve_layout(b, [], "circuit")
    xs = {e["id"]: e["position"][0] for e in b["entities"]}
    if not all(isinstance(x, (int, float)) for x in xs.values()):
        problems.append(f"positions: {xs}")
    return report("2. layout: the BJT placed like the other schematic parts", problems)


def renderer_ports():
    import re
    src = renderer.__dict__.get("PAGE_JS") or open(renderer.__file__, encoding="utf-8").read()
    m = re.search(r"\n  BJT: \{([^}]*)\}", src)
    return re.findall(r"(\w+):", m.group(1)) if m else []


def case_page():
    problems = []
    from test_reactive import open_pages
    b = common_emitter()
    solve_layout(b, [], "circuit")
    data = renderer.page_data(b, 4, None)
    data["events"] = b["actions"]
    script = """() => { const read = t => { window.seek(t); const p = E.t1.data.partParts;
        return {mode: p.mode.textContent, ce: p.ce[0].style.stroke}; };
      return {before: read(0.5), active: read(2.0), saturated: read(3.5), conflicts: window.layoutConflicts}; }"""
    found = open_pages({"bjt": data}, script)["bjt"]
    if found["before"]["mode"] or found["before"]["ce"]:
        problems.append(f"before any state: {found['before']}")
    if found["active"]["mode"] != "actif" or "245, 158, 11" not in found["active"]["ce"] and "#F59E0B" not in found["active"]["ce"]:
        problems.append(f"active: {found['active']}")
    if found["saturated"]["mode"] != "saturé" or "34, 197, 94" not in found["saturated"]["ce"] and "#22C55E" not in found["saturated"]["ce"]:
        problems.append(f"saturated: {found['saturated']}")
    if found["conflicts"]:
        problems.append(f"conflicts: {found['conflicts']}")
    save_still(copy.deepcopy(data))
    return report("3. the page: the BJT drawn, its mode written and coloured, no overlap (still in app/media/test_bjt/)", problems)


def save_still(data):
    """A still at 3.5 s (saturated, the LED lit), to look at."""
    import tempfile
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})
            path = os.path.join(folder, "bjt.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(renderer.build_page(data))
            renderer.open_scene(page, path)
            for t, name in ((2.0, "bjt_actif.png"), (3.5, "bjt_sature.png")):
                page.evaluate(f"window.seek({t})")
                page.screenshot(path=os.path.join(OUT, name))
        finally:
            browser.close()


if __name__ == "__main__":
    results = [case_schema(), case_layout(), case_page()]
    sys.exit(0 if all(results) else 1)
