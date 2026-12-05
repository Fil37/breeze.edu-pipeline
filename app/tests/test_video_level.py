"""
Check the fixes from the review of the maths, physics and economics videos of 2026-12-05 against the roadmap's
level (§11: no text cut, nothing unreadable, nothing hidden by mistake):
  1. agent004: a worked-out piece (COMPLEX_PLANE, TAX_BRACKETS...) never goes in a panel (comparison, myth_reveal):
     halved, its figures were 14 px
  2. COMPLEX_PLANE: the tips' labels never cover each other, an arrow, nor the column of text; z·w = w said so
  3. agent010 reveal_hold: a piece whose last step comes just before the cut gets picture added (at most 1.6 s);
     one that comes early, none
  4. the page: a thing faded out before its spawn appears at its spawn (the last maths scene had no plane); a
     formula wider than its card shrinks, never cut (« 30° + 20° = 5( »); a long title keeps clear of the
     progress (« 02 / 05 »); a jump of steps shows the layers one after the other
Prints PASS or FAIL per case. Case 4 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_video_level.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import solve_layout                              # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief             # noqa: E402
from app.pieces import DRAWN                                            # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def plane(z=(1.732, 1), w=(2.819, 1.026)):
    return {"id": "plane", "type": "COMPLEX_PLANE", "position": [0, 0, 0],
            "initial_state": {"z": list(z), "operation": "multiply", "w": list(w)}}


def formula(i, latex, x=0.0, y=0.0):
    return {"id": i, "type": "TEX_FORMULA", "position": [x, y, 0], "initial_state": {"latex": latex}}


def case_panels():
    myth = SceneVisualBrief.model_validate({"scene_id": "2", "text_overlay": {"title": "La rotation"}, "connections": [],
        "entities": [formula("wrong", "\\arg z = 90^\\circ", -4), {**plane(), "position": [3.5, 0, 0]}], "actions": []})
    locked = agent004.needs_circuit({"2": myth})
    options = agent004.layout_options("2", {"2": ["circuit", "myth_reveal", "focus"]}, locked)
    problems = [] if "myth_reveal" not in options else [f"a COMPLEX_PLANE in a panel allowed: {options}"]
    return report("1. agent004: a worked-out piece never in a panel", problems)


def case_labels():
    problems = []
    for name, z in (("z = 1.73 + i, w close to it", (1.732, 1)), ("z = 1: z·w = w", (1, 0))):
        out = DRAWN["COMPLEX_PLANE"].draw({"z": list(z), "operation": "multiply", "w": [2.819, 1.026]}, 1300, 660)
        labels = []
        for layer in out["layers"]:
            for it in layer["items"]:
                if it["k"] == "text" and " = " in it["s"] and it["size"] == 24 and it.get("bold"):
                    w = len(it["s"]) * 24 * 0.56
                    x0 = it["x"] if it["anchor"] == "start" else it["x"] - w
                    labels.append((it["s"], x0, it["y"] - 20, x0 + w, it["y"] + 6))
        for i, a in enumerate(labels):
            for b in labels[i + 1:]:
                if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                    problems.append(f"{name}: « {a[0]} » over « {b[0]} »")
        if z == (1, 0) and not any(label[0] == "z·w = w" for label in labels):
            problems.append(f"{name}: no « z·w = w » ({[label[0] for label in labels]})")
    return report("2. COMPLEX_PLANE: the tips' labels never over each other", problems)


def case_hold():
    brief = {"scene_id": "2", "entities": [{"id": "lens", "type": "OPTICS", "position": [0, 0, 0],
                                             "initial_state": {"kind": "converging", "focal": 10, "object": 6, "height": 3}}],
             "connections": [], "actions": [{"at": 3.4, "action": "set_state", "target": "lens", "state": {"step": 1}},
                                            {"at": 10.6, "action": "set_state", "target": "lens", "state": {"step": 6}}]}
    late, early = renderer.reveal_hold(brief, 11.4, 11.8, None), renderer.reveal_hold(brief, 16.0, 16.4, None)
    problems = [] if 0 < late <= renderer.REVEAL_MAX and early == 0 else [f"late {late}, early {early}"]
    return report(f"3. agent010: picture added when the last step comes at the cut ({late} s), none when early", problems)


def data_for(brief, layout="circuit", progress=None):
    solve_layout(brief, [], layout)
    data = renderer.page_data(brief, 14, 14, layout=layout)
    data["events"] = renderer.timeline(brief, 14, 14)
    if progress:
        data["progress"] = {"current": 2, "total": progress}
    return data


def case_page():
    from test_reactive import open_pages
    problems = []
    late = {"scene_id": "6", "text_overlay": {"title": "Le déclic"}, "connections": [], "entities": [plane((1, 0))],
            "actions": [{"at": 0.0, "action": "fade_out", "target": "plane"}, {"at": 6.0, "action": "spawn", "target": "plane"},
                        {"at": 6.5, "action": "set_state", "target": "plane", "state": {"step": 1}},
                        {"at": 7.0, "action": "set_state", "target": "plane", "state": {"step": 4}}]}
    myth = {"scene_id": "2", "text_overlay": {"title": "La rotation n'est pas toujours de quatre-vingt-dix degrés"},
            "connections": [], "entities": [formula("wrong", "\\text{Multiplier tourne toujours de } 90^\\circ", -3.5),
                                            formula("right", "2\\times 3=6,\\quad 30^\\circ+20^\\circ=50^\\circ", 3.5)],
            "actions": []}
    found = open_pages({"late": data_for(late, progress=5), "myth": data_for(myth, "myth_reveal", progress=5)}, """() => {
      const plane = Object.values(document.querySelectorAll(".simple")).find(n => n.closest("[data-id='plane']")) || document.querySelector(".simple");
      const opacity = () => { let n = plane, o = 1; while (n && n !== document.body) { o *= +getComputedStyle(n).opacity; n = n.parentElement; } return o; };
      const layers = () => plane ? [...plane.querySelectorAll("svg > g")].map(g => +(g.getAttribute("opacity") ?? 1)) : [];
      window.seek(3); const before = plane ? opacity() : null;
      window.seek(7.2); const jump = layers();
      window.seek(9.5); const after = plane ? opacity() : null, all = layers();
      const cut = [...document.querySelectorAll(".formula")].filter(f => { const k = f.querySelector(".katex");
        return k && k.getBoundingClientRect().right > f.getBoundingClientRect().right + 1; }).length;
      const t = document.getElementById("title").getBoundingClientRect(), p = document.getElementById("progress");
      const q = p ? p.getBoundingClientRect() : null;
      const words = document.createRange(); words.selectNodeContents(document.getElementById("title"));
      const w = words.getBoundingClientRect();
      return {before, after, jump, all, cut, over: q ? (w.right > q.left && w.top < q.bottom) : false}; }""")
    page = found["late"]
    if not (page["before"] is not None and page["before"] < 0.1 and page["after"] > 0.8):
        problems.append(f"the plane faded out before its spawn: opacity {page['before']} at 3 s, {page['after']} at 9.5 s")
    if len(page["jump"]) >= 4 and not (page["jump"][0] > 0.9 and page["jump"][3] < 0.5) or page["all"] and min(page["all"][:4]) < 0.9:
        problems.append(f"a jump of steps: layers {page['jump']} at 7.2 s, {page['all']} at 9.5 s")
    if found["myth"]["cut"]:
        problems.append(f"{found['myth']['cut']} formula(s) cut by their card")
    if found["myth"]["over"] or found["late"]["over"]:
        problems.append("a title runs into the progress")
    return report("4. page: spawned after a fade_out, formulas never cut, title clear of the progress, steps in turn", problems)


if __name__ == "__main__":
    results = [case_panels(), case_labels(), case_hold(), case_page()]
    sys.exit(0 if all(results) else 1)
