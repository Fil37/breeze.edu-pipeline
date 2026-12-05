"""
Check the fixes from the electronics run of 2026-12-05 (« Le transistor bipolaire en commutation », score 57):
  1. agent004 flow_nets: a current path that jumps between two "+12 V" symbols (or two grounds) not wired to each
     other is cut into pieces that each follow their wires (the dots flew through the air); its stop_flow too
  2. agent004 lamps_follow_transistors: the lamp in a BJT's collector lights when the BJT saturates, goes out when
     it blocks; a lamp lit while its transistor still blocks waits for it; the LLM's own timing kept
  3. a comparison of two circuits (BJT | MOSFET): each stays in its panel (place_schematic laid both across the
     screen), in the layout solver and on the page
  4. a graph and one BJT circuit side by side (place_bjt is for the whole screen): each in its panel, nothing out
     of the frame
Prints PASS or FAIL per case. Case 4 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_electronics_fixes.py
"""

import copy
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import solve_layout                              # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def wire(a, ap, b, bp):
    return {"source_id": a, "source_port": ap, "target_id": b, "target_port": bp}


def part(i, kind, x=0.0, y=0.0, **state):
    return {"id": i, "type": kind, "position": [x, y, 0], "initial_state": state}


def switching_scene():
    """The run's scene 4: a supply, three "+12 V" symbols, two grounds, a BJT switching a lamp."""
    return {"scene_id": "4", "entities": [
        part("psu", "POWER_SUPPLY", voltage=12), part("rail_a", "SUPPLY_RAIL", label="+12 V"),
        part("rail_b", "SUPPLY_RAIL", label="+12 V"), part("rail_c", "SUPPLY_RAIL", label="+12 V"),
        part("gnd_a", "CHASSIS_MASS", label="0 V"), part("gnd_b", "CHASSIS_MASS", label="0 V"),
        part("sw", "SWITCH", closed=False), part("rb", "RESISTOR"), part("q", "BJT", mode="blocked"),
        part("lamp", "LAMP", on=False)],
        "connections": [wire("psu", "positive", "rail_a", "terminal"), wire("rail_b", "terminal", "lamp", "left_terminal"),
                        wire("lamp", "right_terminal", "q", "collector"), wire("q", "emitter", "gnd_a", "terminal"),
                        wire("gnd_b", "terminal", "psu", "negative"), wire("rail_c", "terminal", "sw", "in"),
                        wire("sw", "out", "rb", "left"), wire("rb", "right", "q", "base")],
        "actions": [{"at": 10.0, "action": "set_state", "target": "sw", "state": {"closed": True}},
                    {"at": 10.05, "action": "start_flow", "path": ["rail_a", "sw", "rb", "q", "gnd_a", "psu"]},
                    {"at": 10.2, "action": "set_state", "target": "q", "state": {"mode": "saturated"}, "cue": "saturé"},
                    {"at": 12.3, "action": "start_flow", "path": ["psu", "rail_a", "lamp", "q", "gnd_a", "psu"]},
                    {"at": 18.0, "action": "stop_flow", "path": ["psu", "rail_a", "lamp", "q", "gnd_a", "psu"]},
                    {"at": 18.0, "action": "set_state", "target": "q", "state": {"mode": "blocked"}, "cue": "bloqué"}]}


def case_flows():
    problems, fixes = [], []
    brief = switching_scene()
    agent004.flow_nets(brief, "scene 4", fixes)
    paths = [a["path"] for a in brief["actions"] if a["action"] == "start_flow"]
    stops = [a["path"] for a in brief["actions"] if a["action"] == "stop_flow"]
    wired = {frozenset((c["source_id"], c["target_id"])) for c in brief["connections"]}
    for path in paths:
        for a, b in zip(path, path[1:]):
            if frozenset((a, b)) not in wired:
                problems.append(f"{a} -> {b} has no wire in {path}")
    if ["rail_c", "sw", "rb", "q", "gnd_a"] not in paths or ["rail_b", "lamp", "q", "gnd_a"] not in paths:
        problems.append(f"pieces: {paths}")
    if ["rail_b", "lamp", "q", "gnd_a"] not in stops or ["gnd_b", "psu"] not in stops:
        problems.append(f"the stop_flow not cut alike: {stops}")
    print(f"      {fixes[0] if fixes else 'no fix'}")
    return report("1. agent004: a current path never jumps between two symbols of one net", problems)


def case_lamps():
    problems, fixes = [], []
    brief = switching_scene()
    agent004.lamps_follow_transistors(brief, "scene 4", fixes)
    lamp = [(a["at"], a["state"]["on"]) for a in brief["actions"] if a.get("target") == "lamp"]
    if lamp != [(10.2, True), (18.0, False)]:
        problems.append(f"lamp: {lamp} ({fixes})")
    early = switching_scene()
    early["actions"].append({"at": 3.0, "action": "set_state", "target": "lamp", "state": {"on": True}})
    early["actions"].insert(0, {"at": 1.0, "action": "set_state", "target": "q", "state": {"mode": "blocked"}})
    agent004.lamps_follow_transistors(early, "scene 4", fixes)
    lit = [a["at"] for a in early["actions"] if a.get("target") == "lamp" and a["state"]["on"]]
    if lit[:1] != [10.2]:
        problems.append(f"a lamp lit while the BJT blocks: {lit}")
    own = switching_scene()
    own["actions"].append({"at": 11.0, "action": "set_state", "target": "lamp", "state": {"on": True}, "cue": "la lampe"})
    agent004.lamps_follow_transistors(own, "scene 4", [])
    if [a["at"] for a in own["actions"] if a.get("target") == "lamp" and a["state"]["on"]] != [11.0]:
        problems.append("the LLM's own lamp timing (0.8 s after the saturation) not kept")
    return report("2. agent004: the lamp in the collector follows the transistor", problems)


def case_panels():
    problems = []
    brief = {"scene_id": "5", "text_overlay": {"title": "Courant de base ou tension de commande"}, "entities": [
        part("bat_q", "BATTERY", -6, 0), part("rb", "RESISTOR", -4, 1.2), part("q", "BJT", -2, 0, mode="active"),
        part("lamp_q", "LAMP", -2.5, 1.8), part("bat_m", "BATTERY", 1.5, 0), part("rg", "RESISTOR", 3.2, 1.2),
        part("m", "MOSFET", 5, 0), part("lamp_m", "LAMP", 4.5, 1.8)],
        "connections": [wire("bat_q", "positive", "lamp_q", "left_terminal"), wire("lamp_q", "right_terminal", "q", "collector"),
                        wire("q", "emitter", "bat_q", "negative"), wire("bat_q", "positive", "rb", "left"), wire("rb", "right", "q", "base"),
                        wire("bat_m", "positive", "lamp_m", "left_terminal"), wire("lamp_m", "right_terminal", "m", "drain"),
                        wire("m", "source", "bat_m", "negative"), wire("bat_m", "positive", "rg", "left"), wire("rg", "right", "m", "gate")],
        "actions": []}
    side = {e["id"]: e["position"][0] < 0 for e in brief["entities"]}
    solved = copy.deepcopy(brief)
    solve_layout(solved, [], "comparison")
    moved = [e["id"] for e in solved["entities"] if (e["position"][0] < 0) != side[e["id"]]]
    if moved:
        problems.append(f"layout solver: {moved} left their panel")
    data = renderer.page_data(solved, 8, None, layout="comparison")
    drawn = [d["id"] for d in data["entities"] if d.get("xy") and (d["xy"][0] < renderer.WIDTH / 2) != side[d["id"]]]
    if drawn:
        problems.append(f"page: {drawn} drawn in the other panel")
    return report("3. a comparison of two circuits: each in its own panel", problems)


def case_bjt_in_panel():
    """The electronics rerun of 2026-12-05: a graph in panel A, one BJT circuit in panel B: place_bjt laid the circuit
    for the whole screen (squeezed under both panels), the graph (1 344 px) and "T1 NPN" left the frame."""
    from test_reactive import open_pages
    brief = {"scene_id": "4", "text_overlay": {"title": "Amplifier ou commuter", "subtitle": "Bloqué ou saturé"}, "entities": [
        part("g", "AXES_GRAPH", -3.8, 0, x_range=[0, 5, 1], y_range=[0, 100, 20], x_label="Commande", y_label="Courant (mA)"),
        part("rail1", "SUPPLY_RAIL", 1.2, 1.5, label="+6 V"), part("sw", "SWITCH", 1.8, 0, label="Commande", closed=False),
        part("rb", "RESISTOR", 3.2, 0, label="R1 1 kΩ"), part("q", "BJT", 4.6, 0, polarity="npn", mode="blocked", label="T1 NPN"),
        part("lamp", "LAMP", 4.9, 1.8, label="Charge"), part("rail2", "SUPPLY_RAIL", 4.9, 3, label="+6 V"),
        part("gnd", "CHASSIS_MASS", 4.9, -1.8, label="0 V")],
        "connections": [wire("rail1", "terminal", "sw", "in"), wire("sw", "out", "rb", "left"), wire("rb", "right", "q", "base"),
                        wire("rail2", "terminal", "lamp", "left_terminal"), wire("lamp", "right_terminal", "q", "collector"),
                        wire("q", "emitter", "gnd", "terminal")], "actions": []}
    solve_layout(brief, [], "comparison")
    data = renderer.page_data(brief, 8, 8, layout="comparison")
    problems = [f"{d['id']} drawn in panel A" for d in data["entities"] if d["id"] != "g" and d.get("xy") and d["xy"][0] < renderer.WIDTH / 2]
    found = open_pages({"p": data}, "() => { window.seek(4); return window.layoutConflicts || []; }")["p"]
    problems += [c for c in found if "leaves the frame" in c or "title zone" in c]
    return report("4. a graph and a BJT circuit side by side: each in its panel, nothing out of the frame", problems)


if __name__ == "__main__":
    results = [case_flows(), case_lamps(), case_panels(), case_bjt_in_panel()]
    sys.exit(0 if all(results) else 1)
