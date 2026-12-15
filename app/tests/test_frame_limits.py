"""
What the Riemann run of 2026-12-15 showed and nothing measured, checked on real pages (Chromium, no voice, no LLM):
  1. a TIMELINE's texts stay inside the frame, long first date included
  2. a formula made smaller stays inside its card
  3. points stacked on a graph: their names beside them, none covers another; x = 1/2 in the middle of 0 to 1; a timeline that
     leaves before the graph comes does not take its room
  4. a scene of badges alone shows them large in the middle, and agent004 is told
  5. one worked example per calculation; a narration describing the screen is asked again

  .venv/bin/python app/tests/test_frame_limits.py
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from playwright.sync_api import sync_playwright   # noqa: E402
from app import compute_catalog   # noqa: E402
from app.agent import agent003_scriptwriter as agent003, agent004_visualbriefgenerator as agent004   # noqa: E402
from app.agent import agent010_html_renderer as agent010   # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief   # noqa: E402

EVENTS = [{"date": "vers 300 av. J.-C.", "label": "Infinitude des nombres premiers"}, {"date": "1644", "label": "Problème de Bâle posé"},
          {"date": "années 1730", "label": "Zêta et problème de Bâle"}, {"date": "1859", "label": "Hypothèse de Riemann énoncée"}]
TEXTS = """() => { const out = []; document.querySelectorAll(".simple text").forEach(n => { const r = n.getBoundingClientRect();
  if (r.width && (r.left < 0 || r.right > innerWidth)) out.push(n.textContent); }); return out; }"""
FORMULAS = """() => Object.values(E).filter(e => e.data.type === "TEX_FORMULA").map(e => {
  const c = e.box.querySelector(".formula").getBoundingClientRect(), k = e.box.querySelector(".katex").getBoundingClientRect();
  return [e.data.id, k.left >= c.left && k.right <= c.right]; }).filter(x => !x[1])"""


def entity(i, piece, position, **state):
    return {"id": i, "type": piece, "layer": "CIRCUIT", "position": position, "initial_state": state}


def brief(*entities):
    return {"scene_id": "1", "text_overlay": {"title": "Titre", "subtitle": "Sous-titre"}, "entities": list(entities), "connections": [],
            "actions": [{"at": 0.0, "action": "spawn", "target": e["id"]} for e in entities]}


def badge(i, text, position="TOP"):
    return entity(i, "ARROW_ANNOTATION", position, text=text, kind="status")


def seen(page, folder, scene, layout, script):
    path = os.path.join(folder, "scene.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(agent010.build_page(agent010.page_data(scene, 8.0, 8, None, layout)))
    agent010.open_scene(page, path)
    page.evaluate("window.seek(7.9)")
    return page.evaluate("window.layoutConflicts"), page.evaluate(script)


def main():
    problems = {n: [] for n in range(1, 6)}
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        table = entity("tab", "TABLE", "RIGHT", columns=["n", "somme"], rows=[["1", "1"], ["2", "1,25"]])
        conflicts, out = seen(page, folder, brief(entity("line", "TIMELINE", "LEFT", events=EVENTS), table), "circuit", TEXTS)
        problems[1] += [f"out of the frame: {out}"] if out else []
        problems[1] += [f"conflicts: {conflicts}"] if conflicts else []
        page.evaluate("E.line.data.xy[0] -= 400")
        if not page.evaluate("textsOutside()"):
            problems[1].append("a text out of the frame is not reported")
        long = entity("f", "TEX_FORMULA", "CENTER", latex=r"\text{Une infinité de zéros} \Longrightarrow \text{tous les zéros non triviaux}")
        seen(page, folder, brief(long), "circuit", "() => 0")
        page.evaluate("shrink(E.f, 0.85); shrink(E.f, 0.85); shrink(E.f, 0.85); fitFormulas()")      # as a crowded scene does
        if page.evaluate(FORMULAS) or page.evaluate("cutTexts()"):
            problems[2].append("made smaller three times, the formula is wider than its card")
        axes = entity("ax", "AXES_GRAPH", "CENTER", x_range=[0, 1, 0.5], y_range=[0, 30, 5], x_label="x", y_label="y")
        points = [entity(f"z{n}", "BODY", "CENTER", label=f"zéro {n}", anchor={"axes": "ax", "x": 0.5, "y": y}) for n, y in enumerate((14.13, 21.02, 25.01), 1)]
        conflicts, _ = seen(page, folder, brief(axes, *points), "circuit", "() => 0")
        problems[3] += [f"conflicts: {conflicts}"] if conflicts else []
        # x = 1/2 keeps the axes' own ranges (drawn 40 units wide, the critical line sat on the vertical axis)
        line = entity("crit", "CURVE_PLOT", "CENTER", x_func="0.5", y_func="t", t_min=0, t_max=30, axes="ax", label="Droite")
        _, place = seen(page, folder, brief(axes, line), "focus", "() => [E.ax.data.axes.map(0, 0)[0], E.ax.data.axes.map(0.5, 0)[0], E.ax.data.axes.map(1, 0)[0]]")
        if place[2] - place[0] < 600 or abs(place[1] - (place[0] + place[2]) / 2) > 1:
            problems[3].append(f"the line x = 1/2 is not in the middle of 0 to 1: {place}")
        turns = brief(entity("line", "TIMELINE", "CENTER", events=EVENTS), axes)
        turns["actions"] = [{"at": 0.0, "action": "spawn", "target": "line"}, {"at": 3.0, "action": "fade_out", "target": "line"},
                            {"at": 3.0, "action": "spawn", "target": "ax"}]
        conflicts, size = seen(page, folder, turns, "focus", "() => [!!E.line.box.querySelector('.fit'), E.ax.box.offsetWidth]")
        if conflicts or size[0] or size[1] < 1200:
            problems[3].append(f"a timeline gone before the graph comes still takes its room: {conflicts} {size}")
        badges = brief(badge("a", "1900 : Hilbert"), badge("b", "Mille ans plus tard", "BOTTOM"))
        _, size = seen(page, folder, badges, "focus", "() => [...document.querySelectorAll('.pill')].map(n => parseFloat(getComputedStyle(n).fontSize))")
        problems[4] += [f"badges alone at {size} px"] if min(size) < 50 else []
        browser.close()
    if not any("only badges" in e for e in agent004.coherence_problems(SceneVisualBrief.model_validate(badges), "Hilbert pose la question.")):
        problems[4].append("agent004 not told")
    ask = lambda beat, x: {"beat": beat, "compute_id": "prime_count", "inputs": {"x": x}}
    done, dropped = compute_catalog.resolve([ask(1, 1000), ask(2, 10000)], 3)
    problems[5] += [] if len(done) == 1 and len(dropped) == 1 else [f"the same count twice: {len(done)} kept"]
    told = lambda texts: [e for e in agent003.style_problems([{"scene_id": n, "narration_text": t} for n, t in enumerate(texts, 1)]) if "describe the screen" in e]
    if not told(["Voyez : cinq fractions.", "Regardez la bande.", "À l'écran, la partition se referme."]):
        problems[5].append("a narration describing the screen passes")
    if told(["En 1859, Riemann publie huit pages.", "Euler relie la somme aux nombres premiers.", "Hardy en trouve une infinité."]):
        problems[5].append("a plain narration is refused")
    tic = lambda texts: any("same model" in e for e in agent003.style_problems([{"scene_id": n, "narration_text": t} for n, t in enumerate(texts, 1)]))
    if not tic(["Un crible, c'est une méthode.", "On avance. La partie réelle, c'est la coordonnée.", "Les zéros, ce sont des valeurs.", "Lean, c'est un outil. L'intégrale, c'est une courbe."]) \
            or tic(["C'est là que naît l'hypothèse.", "Une infinité, ce n'est pas tous.", "Cette zone s'appelle la bande critique."]):
        problems[5].append("the definitions on one model are not counted right")
    for n, found in problems.items():
        print(f"{'FAIL' if found else 'PASS'}  {n}", *found, sep="\n      " if found else "  ")
    return 1 if any(problems.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
