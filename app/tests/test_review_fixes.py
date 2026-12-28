"""
The review of the microprocessor video (2026-12-07, the user's notes, checked on its frames and its narration):
  1. INSTANCE_NOT_LABEL: a card or a chain step that names a kind of content ("Phrase en français", "Code source
     lisible", "Code machine binaire") instead of showing one is sent back by agent004 and blocks in agent005's
     visual_gate; a box holding a real example passes ("« Bonjour ! »", "01000010", "if bouton == 1:").
  2. a badge's arrow under another thing is a conflict of layoutConflicts (scene 6: the formula drawn over the
     arrow from « Signaux binaires » to the processor). The subtitles' band was already reserved (FLOOR).
  3. the voice: every SI prefix on the units ("1 GHz" -> "1 gigahertz", "8 Go", "3 kWh"), the acronyms said as a
     word ("CMOS" -> "cémosse"), the ones still spelled listed (spelled_acronyms); agent003 sends back a 0 or 1
     said without its article ("…, un à un état haut", heard "un à un").
  4. the music ducked under the voice with a 250 ms attack (was 20 ms: a pump at every scene's start).
  5. the plan page (the Riemann video of 2026-12-07, 11 chapters): 6 a page, the other pages hidden (display:flex
     beat the hidden attribute: every chapter showed at once, over the titles and under the subtitles), each
     chapter on one line; its rows measured by layoutConflicts; agent000 stops on it (agent004 cannot fix it).
  6. two "focus" in a row between circuits: the second goes back to circuit (both were kept), and no change that
     changes nothing is logged ("'focus' -> 'focus'", the Riemann run).
Offline, except 2 and 5 (Chromium, as test_html_scene.py).

  .venv/bin/python app/tests/test_review_fixes.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
from app.agent import agent003_scriptwriter as agent003           # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004   # noqa: E402
from app.agent import agent005_educationqa as agent005            # noqa: E402
from app.agent import agent010_html_renderer as agent010          # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief       # noqa: E402
from app.render import video                                      # noqa: E402
from app.tts_manager import normalize_text_for_tts, spelled_acronyms   # noqa: E402

# scene 6 of the microprocessor video, as agent004 wrote it (storyboard.json of 2026-12-07)
SCENE_6 = {'scene_id': '6', 'text_overlay': {'title': 'Le rôle du processeur et son origine', 'subtitle': "1971 : l'Intel 4004, premier microprocesseur", 'clear_previous': True, 'duration': None}, 'entities': [{'id': 'micro_1', 'type': 'MICROCONTROLLER', 'layer': 'CIRCUIT', 'position': [0.0, 0.29, 0.0], 'initial_state': {'label': 'Processeur', 'instructions': ['Lire données', 'Traiter', 'Sortir résultat']}}, {'id': 'memoire_1', 'type': 'OBJECT', 'layer': 'CIRCUIT', 'position': 'RIGHT', 'initial_state': {'icon': 'floppy-disk', 'label': 'Mémoire de masse'}}, {'id': 'puce_1', 'type': 'OBJECT', 'layer': 'CIRCUIT', 'position': 'LEFT', 'initial_state': {'icon': 'cpu', 'label': 'Intel 4004 (1971)'}}, {'id': 'annot_1', 'type': 'ARROW_ANNOTATION', 'layer': 'CIRCUIT', 'position': [0.0, -1.72, 0.0], 'initial_state': {'text': 'Signaux binaires', 'direction': 'UP', 'target': 'micro_1', 'tone': 'key'}}, {'id': 'formule_1', 'type': 'TEX_FORMULA', 'layer': 'CIRCUIT', 'position': [-0.33, -3.03, 0.0], 'initial_state': {'latex': '\\text{Instructions par seconde} = f \\times \\text{instructions par cycle}', 'tone': 'result'}}], 'connections': [], 'actions': [{'at': 0.72, 'action': 'set_state', 'target': 'micro_1', 'state': {'run': True}, 'cue': 'traite l’information'}, {'at': 2.05, 'action': 'emphasize', 'target': 'micro_1', 'effect': 'pulse', 'cue': 'accepte des données binaires'}, {'at': 6.91, 'action': 'spawn', 'target': 'annot_1', 'cue': 'fournit un résultat binaire'}, {'at': 10.03, 'action': 'spawn', 'target': 'memoire_1', 'cue': 'comme une mémoire de masse'}, {'at': 12.94, 'action': 'emphasize', 'target': 'memoire_1', 'effect': 'pulse', 'cue': 'le disque ou la clé'}, {'at': 16.78, 'action': 'emphasize', 'target': 'micro_1', 'effect': 'pulse', 'cue': 'processeur complet sur une puce'}, {'at': 18.47, 'action': 'spawn', 'target': 'puce_1', 'cue': 'En 1971'}, {'at': 19.8, 'action': 'set_state', 'target': 'puce_1', 'state': {'active': True}, 'cue': 'processeur à 4 bits'}, {'at': 21.43, 'action': 'emphasize', 'target': 'puce_1', 'effect': 'pulse', 'cue': 'premier microprocesseur'}, {'at': 23.43, 'action': 'fade_out', 'target': 'memoire_1', 'cue': 'grâce à la miniaturisation'}, {'at': 30.64, 'action': 'set_state', 'target': 'micro_1', 'state': {'run': True}, 'cue': 'exécute des instructions binaires'}, {'at': 32.94, 'action': 'emphasize', 'target': 'annot_1', 'effect': 'pulse', 'cue': 'commuter des transistors'}, {'at': 35.65, 'action': 'spawn', 'target': 'formule_1', 'cue': 'sa rapidité dépend'}, {'at': 36.62, 'action': 'emphasize', 'target': 'formule_1', 'effect': 'pulse', 'cue': 'autant de son architecture'}, {'at': 39.08, 'action': 'emphasize', 'target': 'micro_1', 'effect': 'pulse', 'cue': 'Voilà l’essentiel'}]}


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def brief(scene_id, entities):
    return {"scene_id": scene_id, "text_overlay": {"title": "Titre"}, "entities": entities, "connections": [],
            "actions": []}


def case_meta_labels():
    problems = []
    meta = {"1": brief("1", [{"id": "cards", "type": "CARD_SCENE", "position": [0, 0, 0], "initial_state": {"cards": [
                {"icon": "monitor", "title": "Phrase en français", "text": "Vous tapez une phrase lisible."},
                {"icon": "cpu", "title": "Processeur", "text": "Il ne lit ni mots ni couleurs."}]}}]),
            "2": brief("2", [{"id": "chain_2", "type": "CHAIN", "position": [0, 0, 0], "initial_state": {"steps": [
                "Code source lisible", "Traduction", "Code machine binaire", "Processeur exécute"]}}])}
    real = {"1": brief("1", [{"id": "cards", "type": "CARD_SCENE", "position": [0, 0, 0], "initial_state": {"cards": [
                {"icon": "monitor", "title": "Phrase", "text": "« Bonjour ! »"},
                {"icon": "binary", "title": "Code", "text": "01000010"}]}}]),
            "2": brief("2", [{"id": "chain_2", "type": "CHAIN", "position": [0, 0, 0], "initial_state": {"steps": [
                "if bouton == 1:", "Traduction", "10110000 01100001", "Processeur exécute"]}}])}
    as_models = lambda briefs: {k: SceneVisualBrief.model_validate(v) for k, v in briefs.items()}   # noqa: E731
    found = agent004.meta_labels(["1", "2"], as_models(meta))
    names = " ".join(found)
    for label in ("Phrase en français", "Code source lisible", "Code machine binaire"):
        if label not in names:
            problems.append(f"« {label} » not sent back: {found}")
    if "Processeur" in names or "Traduction" in names:
        problems.append(f"a box naming a part or an action was sent back: {found}")
    if agent004.meta_labels(["1", "2"], as_models(real)):
        problems.append(f"real examples sent back: {agent004.meta_labels(['1', '2'], as_models(real))}")
    gate = agent005.visual_gate(meta, {"1": "circuit", "2": "circuit"})
    if len(gate) != 3:
        problems.append(f"visual_gate does not block the meta labels: {gate}")
    if "SHOW ONE, NEVER ITS NAME" not in agent004.PROMPT:
        problems.append("the prompt does not ask for a real example")
    return report("1. a box naming a kind of content is sent back (agent004) and blocks (agent005)", problems)


def case_arrow_covered():
    from playwright.sync_api import sync_playwright
    import tempfile
    problems = []
    moved = {**SCENE_6, "entities": [e for e in SCENE_6["entities"] if e["id"] != "formule_1"]}
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        try:
            found = {}
            for name, scene in (("covered", SCENE_6), ("clear", moved)):
                path = os.path.join(folder, f"{name}.html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(agent010.build_page(agent010.page_data(scene, 40.0, 40)))
                agent010.open_scene(page, path)
                page.evaluate("window.seek(39.5)")
                found[name] = page.evaluate("window.layoutConflicts || []")
        finally:
            browser.close()
    if "formule_1 covers the arrow of annot_1" not in found["covered"]:
        problems.append(f"the formula over the badge's arrow is not a conflict: {found['covered']}")
    if any("covers the arrow" in c for c in found["clear"]):
        problems.append(f"an arrow with nothing on it is a conflict: {found['clear']}")
    return report("2. a badge's arrow under a formula is a layout conflict (scene 6)", problems)


def case_voice():
    problems = []
    said = {"un processeur à 400 MHz": "un processeur à 400 mégahertz",
            "un autre à 1 GHz": "un autre à 1 gigahertz",
            "vers 3 à 4 GHz": "vers 3 à 4 gigahertz",
            "8 Go de mémoire": "8 gigaoctets de mémoire",
            "3 kWh": "3 kilowattheures", "2,2 µF": "2 virgule 2 microfarads", "10 ns": "10 nanosecondes",
            "12 kΩ": "12 kilo ohms", "6 V": "6 volts", "5 mm": "5 millimètres",
            "La technologie CMOS": "La technologie cémosse", "la RAM": "la rame",
            "le FPGA": "le èf-pé-jé-a", "la NASA": "la NASA", "porte ET": "porte et"}
    for written, expected in said.items():
        if normalize_text_for_tts(written) != expected:
            problems.append(f"{written!r} -> {normalize_text_for_tts(written)!r}, expected {expected!r}")
    if spelled_acronyms("Le CPU, la RAM, le FPGA, la NASA, une porte ET") != ["CPU", "FPGA"]:
        problems.append(f"spelled_acronyms: {spelled_acronyms('Le CPU, la RAM, le FPGA, la NASA, une porte ET')}")
    bad = [{"scene_id": 4, "narration_text": "Un bit vaut zéro ou un ; zéro correspond à un état électrique bas, "
                                             "un à un état électrique haut."}]
    good = [{"scene_id": 4, "narration_text": "Le zéro correspond à un état bas, le un à un état haut. "
                                              "Il compte les cycles un à un ? Non."}]
    if not agent003.bare_digits(bad) or "scene 4" not in agent003.bare_digits(bad)[0]:
        problems.append(f"« un à un état » not sent back: {agent003.bare_digits(bad)}")
    if agent003.bare_digits(good):
        problems.append(f"a value with its article sent back: {agent003.bare_digits(good)}")
    if not any("un à un" in p for p in agent003.script_problems({"scenes": bad})[0]):
        problems.append("script_problems does not send the bare digit back")
    return report("3. the voice: prefixed units, acronyms said as words, « un à un » sent back", problems)


def case_ducking():
    import re
    attack = int(re.search(r"attack=(\d+)", video.DUCKING).group(1))
    release = int(re.search(r"release=(\d+)", video.DUCKING).group(1))
    problems = [] if attack >= 250 and release >= 300 else [f"attack {attack} ms, release {release} ms"]
    return report("4. the music ducked under the voice with a soft attack (>= 250 ms)", problems)


def case_plan_pages():
    from playwright.sync_api import sync_playwright
    import tempfile
    problems = []
    long = "Hardy, Littlewood et Selberg comptent la densité des zéros sur la droite critique"
    plan = {"narration": "x", "items": [(i, long if i % 2 else f"Chapitre {i}", "") for i in range(1, 12)],
            "source": "script"}
    style = agent010.channel_style("breeze_(math)")
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            for portrait, viewport in ((False, {"width": 1920, "height": 1080}), (True, {"width": 1080, "height": 1920})):
                data = agent010.plan_page_data(plan, None, 13.0, 13.5, style)
                data["subtitles"] = [{"at": 0, "end": 13.5, "text": "et jusqu'à la preuve formelle de 2026."}]
                if portrait:
                    data["portrait"] = agent010.PORTRAIT
                html = agent010.build_page(data)
                for broken in (False, True):
                    path = os.path.join(folder, f"plan{portrait}{broken}.html")
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(html.replace(".plan-item[hidden] { display:none; }", "") if broken else html)
                    page = browser.new_page(viewport=viewport)
                    agent010.open_scene(page, path)
                    shown = {}
                    for t in (3.0, 12.9):
                        page.evaluate(f"window.seek({t})")
                        shown[t] = page.evaluate("[...document.querySelectorAll('.plan-item')].filter(r => r.offsetHeight)"
                                                 ".map(r => r.querySelector('.num').textContent)")
                    conflicts = page.evaluate("window.layoutConflicts || []")
                    page.close()
                    where = "portrait" if portrait else "wide"
                    if not broken:
                        if shown[3.0] != [f"{i:02d}" for i in range(1, 7)] or shown[12.9] != [f"{i:02d}" for i in range(7, 12)]:
                            problems.append(f"{where}: the pages show {shown}")
                        if conflicts:
                            problems.append(f"{where}: conflicts on a plan that fits: {conflicts}")
                    elif not any(c.startswith("plan chapter") for c in conflicts):
                        problems.append(f"{where}: every chapter at once is not a conflict: {conflicts}")
        finally:
            browser.close()
    found = __import__("app.render.quality", fromlist=["render_problems"]).render_problems(
        {"scenes": [{"scene_id": "plan", "layout_conflicts": ["plan chapter 01 enters the title zone"]}]})
    with open(os.path.join(ROOT, "app", "agent", "agent000_breeze.py"), encoding="utf-8") as f:
        gate = f.read()
    if not found or not found[0].startswith("scene plan:") or 'p.startswith("scene plan:")' not in gate:
        problems.append(f"a plan conflict is not stopped by agent000's render gate: {found}")
    return report("5. the plan: 6 chapters a page, one line each, measured; agent004 never asked to fix it", problems)


def case_two_focus():
    focus = lambda i: SceneVisualBrief.model_validate(brief(i, [{"id": "f", "type": "TEX_FORMULA",   # noqa: E731
                                                                  "position": [0, 0, 0], "initial_state": {"latex": "x=1"}}]))
    order = ["6", "7", "8", "9"]
    templates, forced = agent004.force_layouts(order, {"6": "circuit", "7": "focus", "8": "focus", "9": "circuit"},
                                               {i: ["circuit", "focus"] for i in order}, set(), {i: focus(i) for i in order})
    problems = [f"two focus kept: {templates}"] if templates["7"] == templates["8"] == "focus" else []
    problems += [f"a change that changes nothing: {f}" for f in forced if "'focus' -> 'focus'" in f]
    return report("6. two focus in a row between circuits: the second back to circuit, no « focus -> focus »", problems)


def case_false_checks():
    """The log audit of 2026-12-07: checks sending back what nobody can fix."""
    problems = []
    years = SceneVisualBrief.model_validate(brief("5", [{"id": "i", "type": "OBJECT", "position": [0, 0, 0],
                                                         "initial_state": {"icon": "user", "label": "Hardy"}}]))
    if agent004.icons_only(years, "En 1914, Hardy obtient un premier résultat. Le 20 novembre 2026, Alpöge annonce."):
        problems.append("a date read as a number to plot")
    if not agent004.icons_only(years, "Une tension de 230 volts, à 400 MHz."):
        problems.append("real numbers no longer seen")
    text = {"8": "Le récit peut maintenant revenir au cœur du sujet, à l'intérieur de cette bande.",
            "9": "Regardons à l'intérieur de la puce."}
    found = agent004.zoom_problems(["8", "9"], {"8": years, "9": years}, text, {"8": 10, "9": 10})
    if any(p.startswith("scene 8:") for p in found) or not any(p.startswith("scene 9:") for p in found):
        problems.append(f"figurative or real inside mixed up: {found}")
    zeros = [{"id": "ax", "type": "AXES_GRAPH", "position": [0, 0, 0],
              "initial_state": {"x_range": [-7, 1, 1], "y_range": [-1, 1, 1], "y_label": "Im"}}] + \
            [{"id": f"z{k}", "type": "BODY", "position": [0, 0, 0],
              "initial_state": {"label": str(x), "anchor": {"axes": "ax", "x": x, "y": 0}}} for k, x in enumerate((-2, -4, -6))]
    zb = SceneVisualBrief.model_validate(brief("10", zeros))
    if any("apart" in e for e in agent004.coherence_problems(zb, "Les zéros triviaux : moins deux, moins quatre.", 10)):
        problems.append("still points at their true values sent back to be spaced out")
    data = agent010.page_data(zb.model_dump(mode="json"), 6.0, 6)
    radii = [e["body"]["radius"] for e in data["entities"] if e.get("body")]
    if not radii or max(radii) > agent010.NUMBER_LINE_DOT * agent010.SCENE_PX_PER_UNIT + 0.01:
        problems.append(f"still points on a graph not drawn as dots: {radii}")
    return report("7. dates, figurative insides and still points on a graph are not sent back", problems)


def case_fill_still():
    problems = []
    narration = ("Aujourd'hui, les calculs numériques et la preuve formelle donnent un cadre solide à toute la "
                 "question. On sait vérifier des milliards de zéros, un par un, et la formule reste la même. "
                 "La formule dit que la partie réelle vaut un demi pour chacun d'eux, sans exception connue.")
    scene = brief("12", [{"id": "formula_right", "type": "TEX_FORMULA", "position": [0, 0, 0],
                          "initial_state": {"latex": "\\Re(s) = 1/2", "label": "La formule"}}])
    scene["actions"] = [{"at": 0, "action": "spawn", "target": "formula_right", "cue": "la formule dit"}]
    data = agent004.finished_brief(SceneVisualBrief.model_validate(scene), narration, 26, fixes := [])
    from app.render.quality import longest_still
    start, end = longest_still([a["at"] for a in data["actions"]], 26)
    if end - start > agent004.STILL_FILL_SEC + 0.01:
        problems.append(f"still {end - start:.1f} s left ({start:.1f} to {end:.1f}): {fixes}")
    if not any("comes on" in f for f in fixes) or not any("pulses on" in f for f in fixes):
        problems.append(f"neither brought forward nor pulsed: {fixes}")
    from app.render.quality import moving_times
    board = lambda state, second: {"entities": [{"id": "d", "type": "MAXWELL_RULES", "initial_state": {**state, "step": 1}}],      # noqa: E731
                                   "actions": [{"at": second, "action": "set_state", "target": "d", "state": {"step": 2}}]}
    moving = lambda brief, second, end: longest_still(moving_times(brief, [0.0, second], end), end)      # noqa: E731
    if (span := moving(board({"lit": [1, 2]}, 12.0), 12.0, 14.0))[1] - span[0] > 8:      # its charge and its compass never stop (2026-12-28)
        problems.append(f"a drawing that moves by itself is taken for a still one: {span}")
    if (span := moving(board({"lit": [1, 2]}, 20.0), 20.0, 21.0))[1] - span[0] <= 8:
        problems.append("the same movement for 20 s is let through")
    quiet = {"entities": [{"id": "d", "type": "MATRIX", "initial_state": {"matrix": [[2, 1], [0, 1]], "step": 1}}], "actions": []}
    if (span := moving(quiet, 0.0, 12.0))[1] - span[0] <= 8:
        problems.append("a drawing where nothing moves is let through")
    return report("8. what the LLM leaves still, the program fills (a pulse on what is named, the first thing sooner)",
                  problems)


def case_analytics_error():
    from app.agent import agent000_breeze as agent000
    errors = agent000.channel_errors([{"agent": "agent004", "error": "x"}], {"agent004": "critical", "agent009": "critical"},
                                     "YouTube read failed: 403 Forbidden")
    problems = [] if errors == {"agent004": "x", "agent009": "YouTube read failed: 403 Forbidden"} else [str(errors)]
    return report("9. agent009's error reaches each channel's incident (no more « failed, no message »)", problems)


class Answer:
    def __init__(self, status, data=None, headers=None):
        self.status_code, self.ok, self.data, self.headers = status, status < 400, data or {}, headers or {}

    def json(self):
        return self.data

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(str(self.status_code))


def case_views_without_analytics():
    """Real case 2026-12-22: the YouTube Analytics API was off in the Google project (403 on every video)."""
    from unittest.mock import patch
    import requests
    from app.agent import agent009_analyticsreader as agent009

    def get(url, **_):
        if "youtubeanalytics" in url:
            return Answer(403, {"error": {"message": "YouTube Analytics API has not been used in project 1"}})
        return Answer(200, {"items": [{"statistics": {"viewCount": "42"}}]})
    with patch.object(agent009, "youtube_access_token", lambda _: "t"), patch.object(requests, "get", get):
        found = agent009.read_video_stats("breeze_(math)", "x")
    got = (found["views"], found["retention"], found["missing"])
    expected = (42, None, "403 YouTube Analytics API has not been used in project 1")
    return report("10. analytics refused: the views are kept and Google's own reason is given",
                  [] if got == expected else [str(got)])


def case_no_useless_wait():
    """HOST_REFUSES: a site whose quota is used up does not hold the run."""
    from unittest.mock import patch
    import requests
    from app import web_research
    waits, calls, answers = [], [], {"retry": "3600"}

    def get(url, **_):
        calls.append(url)
        return Answer(429, headers={"Retry-After": answers["retry"]}) if answers["retry"] else Answer(200)

    def ask():
        try:
            web_research._get("https://quota.example/x")
        except RuntimeError:
            pass
    problems = []
    with patch.object(requests, "get", get), patch.object(web_research.time, "sleep", waits.append), \
            patch.dict(web_research.REFUSED, clear=True):
        ask()
        if waits or len(calls) != 1:
            problems.append(f"waited {waits} for a site that asks for an hour")
        answers["retry"] = "2"
        ask()
        if waits != [2, 2]:
            problems.append(f"a short wait is no longer respected: {waits}")
        ask()
        if waits != [2, 2]:
            problems.append(f"still waiting after 2 requests refused to the end: {waits}")
        answers["retry"] = ""
        ask()
        if any(web_research.REFUSED.values()):
            problems.append("an accepted request does not put the waits back")
    return report("11. no wait on a site that keeps refusing (429)", problems)


if __name__ == "__main__":
    results = [case_meta_labels(), case_arrow_covered(), case_voice(), case_ducking(), case_plan_pages(),
               case_two_focus(), case_false_checks(), case_fill_still(), case_analytics_error(),
               case_views_without_analytics(), case_no_useless_wait()]
    sys.exit(0 if all(results) else 1)
