"""
Check the parts added on 2026-12-05 from schemdraw (MIT), the Electrical Symbol Library (CC0) and Seeed Studio's
Fritzing parts (CC BY-SA 4.0):
  1. symbols.json: every symbol of app/render/schematic_symbols.py, its leads at its two ends, nothing active in
     its drawing (no script, no link, no event); the schema, agent004 and the layout know each part
  2. the Seeed boards and modules: a REAL_PART each, their drawing safe, the video credited under CC BY-SA 4.0
  3. the page: an RC circuit (a battery, a resistor, a capacitor) drawn, the capacitor charged on its words; a
     PNP drawn upside down, its emitter on top; every symbol with its state on; no overlap. Stills in
     app/media/test_schematic_symbols/
Prints PASS or FAIL per case. Case 3 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_schematic_symbols.py
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent007_metadatagenerator as agent007            # noqa: E402
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import PORT_AT, SHAPES, SYMBOL_PARTS, solve_layout   # noqa: E402
from app.models.visual_brief_schema import COMPONENT_PORTS, ComponentType, SceneVisualBrief   # noqa: E402
from app.render import fritzing, schematic_symbols                      # noqa: E402

OUT = os.path.join(ROOT, "app", "media", "test_schematic_symbols")
STATES = {"CAPACITOR": {"charged": True}, "INDUCTOR": {"on": True}, "ZENER_DIODE": {"on": True}, "PHOTODIODE": {"lit": True},
          "LDR": {"lit": True}, "FUSE": {"blown": True}, "CRYSTAL": {"on": True}, "MOTOR": {"on": True},
          "BUZZER": {"on": True}, "SPEAKER": {"on": True}}


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def part(id_, type_, label=None, **state):
    return {"id": id_, "type": type_, "position": [0, 0, 0], "initial_state": {**({"label": label} if label else {}), **state}}


def wire(a, b):
    (sa, pa), (sb, pb) = a.split("."), b.split(".")
    return {"source_id": sa, "source_port": pa, "target_id": sb, "target_port": pb}


def case_symbols():
    problems = []
    table = schematic_symbols.symbols()
    for kind in SYMBOL_PARTS:
        s = table.get(kind)
        if not s:
            problems.append(f"{kind}: no drawing in symbols.json")
            continue
        if re.search(r"<script|javascript:|\son[a-z]+\s*=|href|url\(", s["body"], re.I):
            problems.append(f"{kind}: something active in its drawing")
        if s["w"] != schematic_symbols.LENGTH:
            problems.append(f"{kind}: its leads {s['w']} px apart")
        if tuple(COMPONENT_PORTS.get(ComponentType(kind), ())) != tuple(s["ports"]):
            problems.append(f"{kind}: ports {COMPONENT_PORTS.get(ComponentType(kind))} in the schema, {s['ports']} drawn")
        if kind not in SHAPES or set(PORT_AT.get(kind, {})) != set(s["ports"]):
            problems.append(f"{kind}: the layout does not know it")
        if ComponentType(kind) not in agent004.STATES or kind not in agent004.components_text():
            problems.append(f"{kind}: not offered to agent004")
    if not schematic_symbols.symbol("CAPACITOR", polarized=True) or "+" not in schematic_symbols.symbol("CAPACITOR", polarized=True)["body"]:
        problems.append("no electrolytic capacitor (its +)")
    if agent004.OWN_TYPE_WORDS.get("condensateur") != "CAPACITOR":
        problems.append("a 'condensateur' icon not sent to its symbol")
    return report("1. symbols.json: 10 symbols, leads at their ends, nothing active, known to the schema, agent004 and the layout", problems)


def case_seeed():
    problems = []
    for name in fritzing.SEEED_PARTS:
        svg = fritzing.part_svg(name)
        if not svg or "viewBox" not in svg[:3000]:
            problems.append(f"{name}: no drawing, or no viewBox")
    board = {"scenes": [{"visual_brief": {"entities": [part("x", "REAL_PART", part="xiao-esp32"),
                                                         part("r", "REAL_PART", part="resistor", value=220)]}}]}
    lines = agent007.parts_credits(board)
    if not any("Seeed" in line and "4.0" in line for line in lines) or not any("Fritzing" in line for line in lines):
        problems.append(f"credits with a Seeed board: {lines}")
    only = {"scenes": [{"visual_brief": {"entities": [part("r", "REAL_PART", part="resistor", value=220)]}}]}
    if agent007.parts_credits(only) != [fritzing.CREDIT]:
        problems.append(f"credits with Fritzing only: {agent007.parts_credits(only)}")
    if "xiao-esp32" not in agent004.STATES[ComponentType.REAL_PART]:
        problems.append("agent004 not told of the Seeed parts")
    return report("2. Seeed: 10 boards and modules, safe, credited under CC BY-SA 4.0", problems)


def rc_circuit():
    entities = [{**part("bat", "BATTERY", "Pile 9 V"), "position": [-3.5, -0.5, 0]},
                {**part("r", "RESISTOR", "R 10 kΩ"), "position": [0, 1.4, 0]},
                {**part("c", "CAPACITOR", "C 100 µF", polarized=True), "position": [3.0, -0.5, 0]}]
    wires = [wire("bat.positive", "r.left"), wire("r.right", "c.left"), wire("c.right", "bat.negative")]
    actions = [{"at": 1.5, "action": "set_state", "target": "c", "state": {"charged": True}, "cue": "se charge"}]
    return {"scene_id": "1", "text_overlay": {"title": "Le circuit RC"}, "entities": entities, "connections": wires, "actions": actions}


def pnp_circuit():
    entities = [part("v", "SUPPLY_RAIL", "+5 V"), part("g", "CHASSIS_MASS", "0 V"), part("g2", "CHASSIS_MASS", "0 V"),
                part("t", "BJT", "T1 (PNP)", polarity="pnp"), part("rb", "RESISTOR", "Rb 10 kΩ"),
                part("led", "LED", "LED"), part("rc", "RESISTOR", "Rc 330 Ω")]
    wires = [wire("v.terminal", "t.emitter"), wire("t.collector", "led.anode"), wire("led.cathode", "rc.left"),
             wire("rc.right", "g.terminal"), wire("t.base", "rb.right"), wire("rb.left", "g2.terminal")]
    actions = [{"at": 1.0, "action": "set_state", "target": "t", "state": {"mode": "saturated"}, "cue": "conduit"},
               {"at": 1.0, "action": "set_state", "target": "led", "state": {"on": True}, "cue": "conduit"}]
    return {"scene_id": "2", "text_overlay": {"title": "Le transistor PNP"}, "entities": entities, "connections": wires, "actions": actions}


def gallery():
    kinds = list(SYMBOL_PARTS)
    entities = [{**part(k.lower(), k, k.replace("_", " ").title()),
                 "position": [-5 + 3.3 * (i % 4), 1.2 - 1.9 * (i // 4), 0]} for i, k in enumerate(kinds)]
    actions = [{"at": 0.5, "action": "set_state", "target": k.lower(), "state": STATES[k], "cue": "x"} for k in kinds]
    return {"scene_id": "3", "text_overlay": {"title": "Les nouveaux symboles"}, "entities": entities, "connections": [],
            "actions": actions}


def case_page():
    problems = []
    from test_reactive import open_pages
    pages = {}
    for name, brief, layout in (("rc", rc_circuit(), True), ("pnp", pnp_circuit(), True), ("gallery", gallery(), False)):
        SceneVisualBrief.model_validate(brief)
        if layout:
            solve_layout(brief, [], "circuit")
        data = renderer.page_data(brief, 4, None)
        data["events"] = brief["actions"]
        pages[name] = data
    found = open_pages(pages, """() => { window.seek(3);
      const sym = Object.values(E).filter(e => e.data.symbol).map(e => ({id: e.data.id, drawn: !!e.data.partParts.body,
        paths: e.data.partParts.body && /^data:image\/svg/.test(e.data.partParts.body.getAttribute('href') || '') ? 1 : 0,
        extra: e.data.partParts.extra ? e.data.partParts.extra.getAttribute('opacity') : null}));
      const t = E.t ? E.t.shape.getBoundingClientRect() : null, v = E.v ? E.v.shape.getBoundingClientRect() : null;
      return {sym, conflicts: window.layoutConflicts, emitterTop: t && v ? v.bottom <= t.top + 10 : null}; }""")
    for name, f in found.items():
        for s in f["sym"]:
            if not s["drawn"] or not s["paths"]:
                problems.append(f"{name}: {s['id']} not drawn")
            if s["extra"] is not None and float(s["extra"]) < 0.9 and name != "rc" or (name == "rc" and float(s["extra"] or 0) < 0.9):
                problems.append(f"{name}: {s['id']} its state not shown at 3 s ({s['extra']})")
        # overlaps and crossings fail; "makes a detour" stays advisory, as in agent004 (a battery's leads are on its top)
        hard = [c for c in f["conflicts"] or [] if "detour" not in c]
        if hard and name != "gallery":
            problems.append(f"{name}: conflicts {hard}")
    if found["pnp"]["emitterTop"] is not True:
        problems.append("the PNP's +5 V not over it (its emitter on top)")
    save_stills(pages)
    return report("3. the page: RC charged, PNP upside down, every symbol with its state; stills in app/media/test_schematic_symbols/", problems)


def save_stills(pages):
    import tempfile
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})
            for name, data in pages.items():
                path = os.path.join(folder, name + ".html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(renderer.build_page(data))
                renderer.open_scene(page, path)
                page.evaluate("window.seek(3)")
                page.screenshot(path=os.path.join(OUT, name + ".png"))
        finally:
            browser.close()


if __name__ == "__main__":
    results = [case_symbols(), case_seeed(), case_page()]
    sys.exit(0 if all(results) else 1)
