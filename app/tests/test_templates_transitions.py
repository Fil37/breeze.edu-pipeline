"""
Check the layout templates and scene entrances of 2026-12-05 (roadmap P1.8; the maths, physics, economics and
German videos had every scene on "circuit", every entrance "fade"):
  1. agent004: "focus" allowed only where the brief fits (no circuit, at most 3 entities); a run of "circuit"
     broken by a focus; "myth_reveal" offered on a narration that corrects a belief; the entrances varied
  2. the pages: a myth_reveal (its panels titled "Idée reçue" | "En réalité", B dim until its first thing);
     a focus (one large visual, nothing overlapping); each entrance moving the drawing at t = 0.2 s and done
     by 1 s; stills in app/media/test_templates/
Prints PASS or FAIL per case. Case 2 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_templates_transitions.py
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

OUT = os.path.join(ROOT, "app", "media", "test_templates")


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def formula(scene_id, latex="E = mc^2"):
    return {"scene_id": scene_id, "text_overlay": {"title": "La formule"}, "connections": [],
            "entities": [{"id": "f", "type": "TEX_FORMULA", "position": [0, 0, 0], "initial_state": {"latex": latex}}],
            "actions": [{"at": 0.5, "action": "spawn", "target": "f", "cue": "formule"}]}


def myth(scene_id="1"):
    return {"scene_id": scene_id, "text_overlay": {"title": "Le froid entre-t-il ?"}, "connections": [],
            "entities": [{"id": "cold", "type": "OBJECT", "position": [-3.5, 0, 0], "initial_state": {"icon": "snowflake", "label": "Le froid entre"}},
                         {"id": "heat", "type": "OBJECT", "position": [3.5, 0, 0], "initial_state": {"icon": "flame", "label": "La chaleur sort"}}],
            "actions": [{"at": 0.3, "action": "spawn", "target": "cold", "cue": "on croit"},
                        {"at": 2.0, "action": "spawn", "target": "heat", "cue": "en réalité"}]}


def sentence(scene_id):
    return {"scene_id": scene_id, "text_overlay": {"title": "La phrase"}, "connections": [],
            "entities": [{"id": "s", "type": "SENTENCE", "position": "CENTER", "initial_state": {
                "words": [{"text": "Heute", "role": "other"}, {"text": "habe", "role": "verb"}, {"text": "ich", "role": "subject"},
                          {"text": "keine", "role": "other"}, {"text": "Zeit", "role": "object"}, {"text": ".", "role": "punct"}],
                "translation": "Aujourd'hui, je n'ai pas le temps."}}],
            "actions": [{"at": 0.5, "action": "spawn", "target": "s", "cue": "heute"}]}


def circuit(scene_id):
    return {"scene_id": scene_id, "text_overlay": {"title": "Le circuit"},
            "entities": [{"id": "bat", "type": "BATTERY", "position": "LEFT", "initial_state": {"label": "Pile"}},
                         {"id": "lamp", "type": "LAMP", "position": "RIGHT", "initial_state": {"label": "Lampe"}}],
            "connections": [{"source_id": "bat", "source_port": "positive", "target_id": "lamp", "target_port": "left_terminal"},
                            {"source_id": "lamp", "source_port": "right_terminal", "target_id": "bat", "target_port": "negative"}],
            "actions": [{"at": 0.5, "action": "spawn", "target": "bat", "cue": "pile"}]}


def case_agent004():
    problems = []
    briefs = {"1": myth("1"), "2": circuit("2"), "3": formula("3"), "4": circuit("4"), "5": formula("5")}
    briefs = {i: SceneVisualBrief.model_validate(b) for i, b in briefs.items()}
    order = list(briefs)
    eligible = agent004.fitting(agent004.layout_eligibility({
        "1": "On croit que le froid entre ; en réalité, la chaleur sort.", "2": "La pile alimente la lampe.",
        "3": "Voici la formule.", "4": "La lampe s'allume.", "5": "Retenons la formule."}), briefs)
    if "myth_reveal" not in eligible["1"] or "focus" in eligible["2"] or "focus" not in eligible["3"]:
        problems.append(f"eligibility: {eligible}")
    proposed = {i: "circuit" for i in order}
    templates, forced = agent004.force_layouts(order, proposed, eligible, agent004.needs_circuit(briefs), briefs)
    if templates["1"] != "myth_reveal" or templates["2"] != "circuit" or "focus" not in (templates["3"], templates["5"]):
        problems.append(f"templates: {templates} ({forced})")
    two = agent004.force_layouts(order, {"1": "myth_reveal", "2": "circuit", "3": "focus", "4": "focus", "5": "focus"},
                                 eligible, agent004.needs_circuit(briefs), briefs)[0]
    if any(two[a] == two[b] == "focus" for a, b in zip(order, order[1:])):
        problems.append(f"two focus in a row kept: {two}")
    tax = SceneVisualBrief.model_validate({"scene_id": "9", "text_overlay": {"title": "Impôt"}, "connections": [], "entities": [{"id": "t", "type": "TAX_BRACKETS",
        "position": [0, 0, 0], "initial_state": {"brackets": [[0, 0], [10000, 11]], "income": 30000}}], "actions": []})
    if agent004.icons_only(tax, "Sur 30 000 euros, le taux moyen est de 7 %"):
        problems.append("a TAX_BRACKETS scene called icons only")
    words = {i: SceneVisualBrief.model_validate(sentence(i)) for i in ("1", "2", "3")}     # the German run of 2026-12-05
    kept = agent004.force_layouts(list(words), {i: "circuit" for i in words}, agent004.fitting(agent004.layout_eligibility(
        {i: "Heute habe ich keine Zeit." for i in words}), words), agent004.needs_circuit(words), words)[0]
    if "focus" not in kept.values():
        problems.append(f"sentences never in focus: {kept}")
    transitions = agent004.choose_transitions(order, templates, briefs)
    if len(set(transitions.values())) < 3 or transitions["1"] != "fade" or any(
            transitions[a] == transitions[b] for a, b in zip(order, order[1:])):
        problems.append(f"entrances: {transitions}")
    print(f"      templates {templates}\n      entrances {transitions}")
    return report("1. agent004: focus where it fits (never twice in a row), myth_reveal, entrances varied, pieces show figures", problems)


def data_for(brief, layout, transition=None):
    solve_layout(brief, [], layout)
    data = renderer.page_data(brief, 4, None, layout=layout)
    data["events"] = brief["actions"]
    data["transition"] = transition
    return data


def case_pages():
    problems = []
    from test_reactive import open_pages
    pages = {"myth": data_for(myth(), "myth_reveal"), "focus": data_for(formula("1", "\\Delta E = m c^2"), "focus"),
             "sentence": data_for(sentence("1"), "focus")}
    for kind in ("push_left", "push_up", "wipe", "curtain", "diagonal", "fade"):
        pages[kind] = data_for(formula("1"), "circuit", kind)
    found = open_pages(pages, """() => {
      const world = () => { const w = document.getElementById("world"); return w.style.transform + "|" + w.style.opacity + "|" + w.style.clipPath; };
      const b = document.querySelector('[data-panel="B"]');
      window.seek(0.2); const early = world(), dimB = b ? b.style.opacity : null;
      window.seek(1.2); const done = world();
      window.seek(3.5); const litB = b ? b.style.opacity : null;
      const titles = [...document.querySelectorAll(".panel-title")].map(p => p.textContent);
      return {early, done, dimB, litB, titles, conflicts: window.layoutConflicts || []}; }""")
    myth_page = found["myth"]
    if myth_page["titles"] != ["Idée reçue", "En réalité"] or not float(myth_page["dimB"]) < 0.5 or float(myth_page["litB"]) != 1:
        problems.append(f"myth_reveal: {myth_page}")
    for name in ("myth", "focus", "sentence"):
        if found[name]["conflicts"]:
            problems.append(f"{name}: conflicts {found[name]['conflicts']}")
    for kind in ("push_left", "push_up", "wipe", "curtain", "diagonal", "fade"):
        if found[kind]["early"] in ("|1|", "||") or found[kind]["done"] not in ("|1|", "||"):
            problems.append(f"{kind}: at 0.2 s {found[kind]['early']!r}, at 1.2 s {found[kind]['done']!r}")
    import tempfile
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})
            for name, at in (("myth", 1.0), ("myth", 3.5), ("focus", 2.0), ("sentence", 2.0), ("wipe", 0.35)):
                path = os.path.join(folder, name + ".html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(renderer.build_page(pages[name]))
                renderer.open_scene(page, path)
                page.evaluate(f"window.seek({at})")
                page.screenshot(path=os.path.join(OUT, f"{name}_{at}.png"))
        finally:
            browser.close()
    return report("2. pages: myth_reveal, focus, the entrances; stills in app/media/test_templates/", problems)


if __name__ == "__main__":
    results = [case_agent004(), case_pages()]
    sys.exit(0 if all(results) else 1)
