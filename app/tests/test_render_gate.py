"""
Check the render fixes and the sourcing of 2026-12-07 (the user, after the transistor video of 2026-12-05: visual
score 45, 8 conflicts on the page, a circuit across both panels, "saturé" with I_C = 0, a voltmeter at 0,00 V
while the voice gives its value, both probes named "T1 NPN saturé", delivered anyway; and "pourquoi il n'y a
que Wikipedia ?"). Offline: the web, the LLM and the agents are stubbed; app/instance/ is never touched.
  1. agent005: a transistor conducts with its collector current, not before; a measure starts before its words
  2. agent005's visual gate: a circuit across the panels of a comparison and a still scene are blocking
  3. quality.render_problems: the conflicts measured on the page and the still scenes of a render
  4. the orchestrator's render gate: problems on the page send agent004 back, then QA and render again;
     still there after max_revisions: agent010 critical, nothing delivered; skill visual_gate not approved: off
  5. agent010: a badge over a component's name is a conflict; probes on one component named by their pin
  6. web_research: only the pages about the topic, the English article by its interlanguage link, official pages,
     papers, your files, robots.txt, the library; a fact kept only when its quote is in the page it cites
  7. the German channel: Lingolia's grammar page chosen by its keywords, DWDS and the French Wiktionary for the
     German words of a vocabulary episode (no DWDS entry: skipped), agent001 asks for the facts from them
  8 to 11. still time and clocks, targeted revisions, the voice cache, GSAP
  12. agent003: a QA revision aimed at some scenes asks the model for those scenes only
  13. agent004: a retry redraws only the scenes its problems name
  14. agent010: an unchanged scene page keeps its frames from the last render
  15. Crossref tells a published paper from a deposit; Wikidata gives a story its people and their dates
  16. layouts: an opposition or a correction found in the words; two formulas in a row go to circuit or focus
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_render_gate.py
"""

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import app.agent as helpers                                       # noqa: E402
from app import costs, provenance, web_research                          # noqa: E402
from app.agent import agent000_breeze as orchestrator             # noqa: E402
from app.agent import agent001_conceptresearcher as agent001      # noqa: E402
from app.agent import agent005_educationqa as agent005            # noqa: E402
from app.agent import agent010_html_renderer as agent010          # noqa: E402
from app.render import look, quality                              # noqa: E402


def report(label, problems, notes=()):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      {n}" for n in notes)
          + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_circuit_rules():
    brief = {"scene_id": "2", "entities": [{"id": "bjt_2", "type": "BJT"}, {"id": "lamp", "type": "LAMP"},
                                           {"id": "volt", "type": "VOLTMETER"}],
             "actions": [{"at": 8.0, "action": "start_flow", "path": ["bat", "rb", "bjt_2"], "current": 0.001},
                         {"at": 9.08, "action": "set_state", "target": "bjt_2", "state": {"mode": "saturated"}},
                         {"at": 10.63, "action": "start_flow", "path": ["bat", "lamp", "bjt_2"], "current": 0.1},
                         {"at": 14.0, "action": "measure", "target": "volt", "value": 0.2}]}
    corrections = []
    agent005.transistors_follow_collector_current(brief, "scene 2", corrections)
    agent005.measures_lead_their_words(brief, "scene 2", corrections)
    at = {(a["action"], a.get("target")): a["at"] for a in brief["actions"]}
    problems = []
    if at[("set_state", "bjt_2")] != 10.63:
        problems.append(f"the transistor conducts at {at[('set_state', 'bjt_2')]}, not with I_C at 10.63")
    if at[("measure", "volt")] != round(14.0 - agent005.MEASURE_LEAD_SEC, 2):
        problems.append(f"the measure is at {at[('measure', 'volt')]}")
    early = copy.deepcopy(brief)                    # a measure never before the current it measures
    early["actions"][-1]["at"] = 11.0
    agent005.measures_lead_their_words(early, "scene 2", [])
    if early["actions"][-1]["at"] < 10.73:
        problems.append(f"a measure moved before its current: {early['actions'][-1]['at']}")
    return report("1. agent005: transistor with its collector current, measure before its words", problems, corrections)


def case_visual_gate():
    def entity(i, t, x):
        return {"id": i, "type": t, "position": [x, 0, 0], "initial_state": {}}
    across = {"scene_id": "4", "text_overlay": {"title": "t"},
              "entities": [entity("bat", "BATTERY", -3), entity("lamp", "LAMP", 3)],
              "connections": [{"source_id": "bat", "source_port": "positive", "target_id": "lamp", "target_port": "left_terminal"},
                              {"source_id": "lamp", "source_port": "right_terminal", "target_id": "bat", "target_port": "negative"}],
              "actions": [{"at": 0.5, "action": "spawn", "target": "bat"}, {"at": 1.0, "action": "spawn", "target": "lamp"}]}
    still = copy.deepcopy(across)
    still["scene_id"] = "5"
    for e in still["entities"]:
        e["position"] = [e["position"][0] / 3, 0, 0]
    found = agent005.visual_gate({"4": across, "5": still}, {"4": "comparison", "5": "circuit"})
    problems = []
    if not any(f.startswith("scene 4:") for f in found):
        problems.append("the circuit across the two panels is not found")
    if any(f.startswith("scene 5:") for f in found):     # still time: only an estimate before the render, never blocking
        problems.append("a still scene blocks before the render")
    return report("2. agent005's visual gate: circuit across the panels, never an estimate", problems, found)


def case_render_problems():
    manifest = {"scenes": [{"scene_id": "2", "layout_conflicts": ["badge covers the name of bjt_2"]},
                           {"scene_id": "3", "layout_conflicts": []}],
                "visual_quality": {"still": ["3"], "scenes": [{"scene_id": "3", "still_sec": 10.2}]}}
    found = quality.render_problems(manifest)
    problems = []
    if len(found) != 2 or "scene 2:" not in found[0] or "10.2" not in found[1]:
        problems.append(f"found {found}")
    if quality.render_problems({"scenes": [{"scene_id": "1"}]}) or quality.render_problems(None):
        problems.append("a clean render has problems")
    return report("3. quality.render_problems: conflicts on the page and still scenes", problems, found)


CHANNEL = "breeze_(test)"
ROUTE = {"channel_id": CHANNEL, "name": "Test", "domain": "electronics", "schedule_cron": "0 6 * * *", "enabled": True}


def run_orchestrator(manifests, max_revisions=2, active=True, seen=None, drawn=True):
    """run_channel() with stubbed agents: agent005 passes, agent010 writes manifests[i] on its i-th call."""
    calls, feedback = {}, []
    with tempfile.TemporaryDirectory() as root:
        folder = os.path.join(root, CHANNEL)
        os.makedirs(folder)

        def agent(name):
            def run(channel_id, settings, routes):
                calls[name] = calls.get(name, 0) + 1
                calls.setdefault("order", []).append(name[-3:]) if seen else None
                if name == "agent004" and os.environ.get(orchestrator.QA_FEEDBACK_ENV):
                    feedback.append(json.loads(os.environ[orchestrator.QA_FEEDBACK_ENV]))
                if name == "agent005":
                    with open(os.path.join(folder, "qa.json"), "w", encoding="utf-8") as f:
                        json.dump({"verdict": "pass", "issues": []}, f)
                if name == "agent010":
                    with open(os.path.join(folder, "render_manifest.json"), "w", encoding="utf-8") as f:
                        json.dump(manifests[min(calls[name], len(manifests)) - 1], f)
                return {"status": "healthy", "output_path": None, "error": None}
            return run

        def db_connect():
            saved = helpers.DB_PATH, helpers.INSTANCE_DIR
            helpers.DB_PATH, helpers.INSTANCE_DIR = os.path.join(root, "breeze.db"), root
            try:
                return saved_db_connect()
            finally:
                helpers.DB_PATH, helpers.INSTANCE_DIR = saved

        saved_db_connect = orchestrator.db_connect
        looks = []

        def check(channel_id, folder):                 # the pictures: what the i-th look finds
            looks.append(1)
            found = (seen or [[]])[min(len(looks), len(seen or [[]])) - 1]
            if isinstance(found, Exception):
                raise found
            return {"problems": found}
        patched = {"look": types.SimpleNamespace(check=check, ALWAYS=look.ALWAYS), "drawn_channel": lambda channel_id: drawn,
                   "AGENTS": {name: agent(name) for name in orchestrator.AGENTS},
                   "INSTANCE_DIR": root, "REPORTS_PATH": os.path.join(root, "reports.json"),
                   "ROWS_PATH": os.path.join(root, "rows.json"), "db_connect": db_connect,
                   "log_status": lambda *args, **kwargs: None, "skill_active": lambda skill_id: active}
        originals = {name: getattr(orchestrator, name) for name in patched}
        instance_dir = provenance.INSTANCE_DIR
        output = io.StringIO()
        try:
            for name, value in patched.items():
                setattr(orchestrator, name, value)
            provenance.INSTANCE_DIR = root
            with contextlib.redirect_stdout(output):
                statuses, _ = orchestrator.run_channel(ROUTE, {"max_revisions": max_revisions,
                                                               "render_engine_by_channel": {CHANNEL: "html"}},
                                                       [ROUTE], "20261207T000000Z", "healthy")
        finally:
            for name, original in originals.items():
                setattr(orchestrator, name, original)
            provenance.INSTANCE_DIR = instance_dir
            os.environ.pop(provenance.RUN_ID_ENV, None)
    return calls, statuses, feedback, output.getvalue()


def case_orchestrator():
    bad = {"scenes": [{"scene_id": "4", "layout_conflicts": ["lamp overlaps bjt"]}]}
    good = {"scenes": [{"scene_id": "4", "layout_conflicts": []}]}
    problems, notes = [], []
    calls, statuses, feedback, out = run_orchestrator([bad, good])
    notes.append("fixed once: " + ", ".join(f"{n[-3:]}x{c}" for n, c in sorted(calls.items())))
    if (calls.get("agent004"), calls.get("agent005"), calls.get("agent010"), calls.get("agent007")) != (2, 2, 2, 1):
        problems.append(f"fixed after one revision: calls {calls}")
    if not feedback or feedback[0]["blocking_issues"][0]["scene_id"] != "4" \
            or "lamp overlaps bjt" not in feedback[0]["blocking_issues"][0]["text"]:
        problems.append(f"agent004 did not get the problem: {feedback}")
    calls, statuses, feedback, out = run_orchestrator([bad], max_revisions=2)
    notes.append("never fixed: " + ", ".join(f"{n[-3:]}x{c}" for n, c in sorted(calls.items()))
                 + f" | agent010 {statuses.get('agent010')}")
    if calls.get("agent010") != 3 or calls.get("agent007") or statuses.get("agent010") != "critical" \
            or "visual gate" not in out:
        problems.append(f"never fixed: calls {calls}, statuses {statuses}")
    calls, statuses, feedback, out = run_orchestrator([bad], active=False)
    notes.append("skill not approved: " + ", ".join(f"{n[-3:]}x{c}" for n, c in sorted(calls.items())))
    if calls.get("agent010") != 1 or calls.get("agent007") != 1:
        problems.append(f"the render gate works though visual_gate is not approved: {calls}")
    return report("4. orchestrator: the render gate sends agent004 back, then stops undelivered", problems, notes)


def case_look():
    """The pictures looked at before the voice: nothing is rendered (so no voice paid) while one is wrong."""
    good, problems = {"scenes": []}, []
    fault = {"id": "2.1", "scene_id": "2", "kind": "missing", "to": "agent004", "text": "le carré n'est pas visible"}
    calls, statuses, feedback, _ = run_orchestrator([good], seen=[[fault], []])
    if calls["order"][3:] != ["004", "005", "004", "005", "010", "007", "008", "009"][0:len(calls["order"]) - 3] or calls.get("agent003") != 1:
        problems.append(f"one fault: {calls['order']}")
    if not feedback or feedback[0]["blocking_issues"][0]["scene_id"] != "2" or "pas visible" not in feedback[0]["blocking_issues"][0]["text"]:
        problems.append(f"agent004 is not told what is seen: {feedback}")
    calls, _, _, _ = run_orchestrator([good], seen=[[{**fault, "to": "agent003", "kind": "wrong_look"}], []])
    if calls.get("agent003") != 2 or calls.get("agent004") != 2 or calls.get("agent010") != 1:
        problems.append(f"a fault in the words: {calls}")
    calls, _, _, _ = run_orchestrator([good], max_revisions=3, seen=[[dict(fault)], [dict(fault)], []])
    if calls.get("agent003") != 2 or calls.get("agent004") != 3:
        problems.append(f"the same scene wrong again: its words are not changed: {calls}")
    calls, statuses, _, out = run_orchestrator([good], seen=[[fault]])
    if calls.get("agent010") or calls.get("agent007") or statuses.get("agent005") != "critical" or "no voice paid" not in out:
        problems.append(f"never right: {calls}, {statuses}")
    calls, statuses, _, out = run_orchestrator([good], seen=[RuntimeError("model down")])
    if calls.get("agent010") or calls.get("agent007") or statuses.get("agent005") != "critical" or "NOT looked at" not in out:
        problems.append(f"could not look: {statuses}, {out[-200:]}")
    calls, _, _, _ = run_orchestrator([good], seen=[[fault]], drawn=False)
    if calls.get("agent010") != 1:
        problems.append(f"a story sent back for what is only missing: {calls}")
    _, _, _, out = run_orchestrator([good], active=False)
    if "not looked at: switched off" not in out:
        problems.append("switched off in silence")
    return report("4b. the pictures looked at before the voice: corrected first, never paid while wrong, never skipped in silence", problems)


def case_ceiling():
    """The models' ceiling stops the run before the revision that would pass it; the dearest model waits for a scene refused twice."""
    problems, good = [], {"scenes": []}
    fault = {"id": "2.1", "scene_id": "2", "kind": "missing", "to": "agent004", "text": "rien"}
    spent, original = iter([0.8, 1.3, 1.9, 1.9, 1.9]), costs.models_spent
    costs.models_spent = lambda: next(spent)           # revisions of 0.5 $, then 0.6 $: a third one would reach 2.5 $
    try:
        calls, statuses, feedback, out = run_orchestrator([good], max_revisions=9, seen=[[dict(fault)]])
    finally:
        costs.models_spent = original
    if calls.get("agent010") or statuses.get("agent005") != "critical" or "spending ceiling: 1.90 $" not in out or calls.get("agent004") != 3:
        problems.append(f"the ceiling: {calls}, {statuses}, {out[-300:]}")
    if [f.get("tries") for f in feedback] != [1, 2]:
        problems.append(f"times refused: {[f.get('tries') for f in feedback]}")
    _, _, feedback, _ = run_orchestrator([good], max_revisions=9, seen=[[dict(fault)], [{**fault, "scene_id": "3"}], []])
    if [f.get("tries") for f in feedback] != [1, 1]:
        problems.append(f"two different scenes taken for one: {[f.get('tries') for f in feedback]}")
    return report("4c. the spending ceiling stops the run, the dearest model only for a scene refused twice", problems)


def case_renderer():
    page = agent010.PAGE_TEMPLATE
    problems = []
    if "covers the name of" not in page or '.pop > .label' not in page:
        problems.append("layoutConflicts does not check a badge over a component's name")
    if "PIN_NAMES" not in page or 'collector: "collecteur"' not in page:
        problems.append("the probes are not named by their pin")
    return report("5. agent010: badge over a name is a conflict, probes named by their pin", problems)


class FakeResponse:
    def __init__(self, data=None, text="", content=b"", ctype="text/html"):
        self._data, self.text, self.content, self.headers = data, text, content, {"Content-Type": ctype}

    def json(self):
        return self._data


def fake_get(url, params=None):
    params = params or {}
    if url.endswith("/robots.txt"):
        return FakeResponse(text="User-agent: *\nDisallow: /private/\n")
    if "wikipedia.org" in url and params.get("list") == "search":
        hits = ["Transistor bipolaire", "La Loupe", "Transistor bipolaire à grille isolée", "Sylvie Retailleau"] \
            if "fr." in url else ["Bipolar junction transistor"]
        return FakeResponse({"query": {"search": [{"title": t} for t in hits]}})
    if "wikipedia.org" in url and params.get("prop") == "langlinks":
        return FakeResponse({"query": {"pages": {"1": {"langlinks": [{"lang": "en", "*": "Bipolar junction transistor"}]}}}})
    if "wikipedia.org" in url:
        title = params.get("titles", "")
        return FakeResponse({"query": {"pages": {"1": {"title": title, "extract": f"{title} : texte. " * 60,
                                                       "fullurl": f"https://x.wikipedia.org/wiki/{title}"}}}})
    if "openalex" in url:
        return FakeResponse({"results": [{"title": "Bipolar transistor switching", "id": "https://openalex.org/W1",
                                          "publication_year": 2020,
                                          "abstract_inverted_index": {f"w{i}": [i] for i in range(120)} |
                                          {"switching": [200]}},
                                         {"title": "Soil chemistry", "id": "https://openalex.org/W2", "publication_year": 2021,
                                          "abstract_inverted_index": {f"v{i}": [i] for i in range(120)}}]})
    if "archives-ouvertes" in url:
        return FakeResponse({"response": {"docs": []}})
    if "onsemi" in url:
        return FakeResponse(text="<html><title>2N2222A datasheet</title><body><p>VCE(sat) = 0,3 V à IC = 150 mA.</p>"
                                 "<script>evil()</script></body></html>")
    if "/private/" in url:
        raise AssertionError("robots.txt not respected")
    raise AssertionError(f"unexpected URL {url}")


def case_research():
    problems, notes = [], []
    saved = (web_research._get, web_research.SOURCES_DIR, web_research.LIBRARY_DIR, dict(web_research.ROBOTS),
             web_research.article, web_research.search)
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "sources", "electronics"))
        with open(os.path.join(root, "sources", "electronics", "transistor_cours.md"), "w", encoding="utf-8") as f:
            f.write("Mon cours : un transistor bipolaire saturé a une tension VCE d'environ 0,2 V.")
        with open(os.path.join(root, "sources", "electronics", "recette.txt"), "w", encoding="utf-8") as f:
            f.write("Gâteau au chocolat.")
        web_research._get = fake_get
        web_research.SOURCES_DIR, web_research.LIBRARY_DIR = os.path.join(root, "sources"), os.path.join(root, "library")
        web_research.ROBOTS.clear()
        config = {"seeds": {"electronics": [
            {"keywords": ["transistor"], "url": "https://www.onsemi.com/datasheet.html", "kind": "datasheet"},
            {"keywords": ["transistor"], "url": "https://www.onsemi.com/private/x.html", "kind": "datasheet"},
            {"keywords": ["impôt"], "url": "https://www.service-public.fr/F1419"}]}}
        try:
            dossier = web_research.gather("Transistor bipolaire", domain="electronics", config=config)
            titles = [p["title"] for p in dossier["pages"]]
            kinds = {p["kind"] for p in dossier["pages"]}
            notes.append(f"pages: {titles}")
            notes.append(f"notes: {dossier['notes']}")
            for wrong in ("La Loupe", "Sylvie Retailleau", "Soil chemistry (2021)", "recette.txt"):
                if wrong in titles:
                    problems.append(f"{wrong!r} read though not about the topic")
            for kind in ("yours", "wikipedia", "datasheet", "paper"):
                if kind not in kinds:
                    problems.append(f"no {kind} page")
            if "Bipolar junction transistor" not in titles or not any("interlanguage" in q for q in dossier["queries"]):
                problems.append("the English article is not the interlanguage link")
            if not any("robots.txt" in n or "PermissionError" in n for n in dossier["notes"]):
                problems.append("a page robots.txt forbids was not refused")
            sheet = next(p for p in dossier["pages"] if p["kind"] == "datasheet")
            if "evil" in sheet["text"]:
                problems.append("the page's script kept in its text")
            if not os.listdir(os.path.join(root, "library")):
                problems.append("nothing kept in the library")
            web_research._get = lambda *a, **k: (_ for _ in ()).throw(AssertionError("fetched again"))
            title, _ = web_research.read_page("https://www.onsemi.com/datasheet.html", 30)
            if title != "2N2222A datasheet":
                problems.append("the library did not give the page back")
        except AssertionError as exc:
            problems.append(str(exc))
        finally:
            (web_research._get, web_research.SOURCES_DIR, web_research.LIBRARY_DIR, robots,
             web_research.article, web_research.search) = saved
            web_research.ROBOTS.clear()
            web_research.ROBOTS.update(robots)
    page = {"url": "https://fr.wikipedia.org/wiki/Transistor_bipolaire", "title": "T", "kind": "wikipedia",
            "text": "Un transistor bipolaire saturé présente une tension VCE d’environ 0,2 V entre collecteur et émetteur."}
    research = {"facts": [
        {"fact": "VCE vaut environ 0,2 V à saturation.", "source": page["url"],
         "quote": "présente une tension VCE d'environ 0,2 V"},
        {"fact": "VCE vaut 0,7 V à saturation.", "source": page["url"], "quote": "présente une tension VCE d'environ 0,2 V"},
        {"fact": "Un transistor amplifie.", "source": page["url"], "quote": "un transistor amplifie toujours le courant"},
        {"fact": "Sans citation.", "source": page["url"]}]}
    kept, dropped = web_research.verify_facts(research, {"pages": [page]})
    notes += [f"dropped: {f['fact']} ({f['why_dropped']})" for f in research.get("unsourced_facts", [])]
    if (kept, dropped) != (1, 3) or research["facts"][0]["fact"] != "VCE vaut environ 0,2 V à saturation.":
        problems.append(f"facts kept {kept}, dropped {dropped}")
    return report("6. web_research: pages about the topic, more sources, quotes checked", problems, notes)


def german_get(url, params=None):
    params = params or {}
    if url.endswith("/robots.txt"):
        return FakeResponse(text="User-agent: *\nDisallow: /r\n")
    if "lingolia" in url:
        return FakeResponse(text="<html><title>Les prépositions</title><body><p>" + "Explication. " * 30
                                 + "</p></body></html>")
    if "dwds.de/wb/bekommen" in url:
        return FakeResponse(text="<html><title>bekommen – Bedeutung | DWDS</title><body>Grammatik Verb. Bedeutung "
                                 "etw. erhalten, in den Besitz von etw. gelangen. " + "Beispiel. " * 20 + "</body></html>")
    if "dwds.de/wb/" in url:
        return FakeResponse(text="<html><title>Suche nach »x« | DWDS</title><body>rien</body></html>")
    if "wiktionary" in url:
        return FakeResponse({"query": {"pages": {"1": {"title": params.get("titles"), "extract":
                             "== Allemand ==\n=== Verbe ===\nbekommen : Recevoir. " + "Exemple. " * 20 + "\n== Néerlandais ==\nautre"}}}})
    raise AssertionError(f"unexpected URL {url}")


def case_german():
    problems, notes = [], []
    seeds = [{"keywords": ["prépositions", "warten auf"], "url": "https://deutsch.lingolia.com/fr/grammaire/les-prepositions", "kind": "grammar"},
             {"keywords": ["Perfekt"], "url": "https://deutsch.lingolia.com/fr/grammaire/les-temps/parfait", "kind": "grammar"},
             {"keywords": ["in"], "url": "https://deutsch.lingolia.com/fr/x", "kind": "grammar"}]
    if [x["url"][-16:] for x in web_research.chosen_seeds("Verbes à préposition fixe : warten auf + Akkusatif", seeds)] \
            != ["les-prepositions"]:
        problems.append("the wrong grammar page chosen")
    episode = {"id": "a1_16", "variant": "vocab", "topic": "Faux-ami A1 : « bekommen » signifie recevoir, jamais devenir",
               "wrong_example": "Ich möchte Arzt bekommen.", "right_example": "Ich möchte Arzt werden."}
    if web_research.german_words(episode) != ["bekommen"]:
        problems.append(f"german words: {web_research.german_words(episode)}")
    if web_research.german_words({**episode, "variant": "syntax"}):
        problems.append("a grammar episode looked up in the dictionaries")
    saved = web_research._get, web_research.LIBRARY_DIR, web_research.SOURCES_DIR, dict(web_research.ROBOTS)
    with tempfile.TemporaryDirectory() as root:
        web_research._get, web_research.LIBRARY_DIR = german_get, os.path.join(root, "library")
        web_research.SOURCES_DIR = os.path.join(root, "none")
        web_research.ROBOTS.clear()
        try:
            config = {"seeds": {"language": seeds}}
            dossier = web_research.gather_episode({**episode, "topic": episode["topic"] + " (prépositions)",
                                                   "wrong_example": "Ich möchte Arzt bekommen, werden."}, config)
            notes.append(f"pages: {[(p['kind'], p['title']) for p in dossier['pages']]}")
            kinds = [p["kind"] for p in dossier["pages"]]
            if kinds.count("grammar") != 1 or kinds.count("dictionary") != 2:
                problems.append(f"pages {kinds}")
            wikt = next((p for p in dossier["pages"] if "wiktionary" in p["url"]), {"text": ""})
            if "Néerlandais" in wikt["text"] or "Recevoir" not in wikt["text"]:
                problems.append("the Wiktionary entry is not its German part")
            dwds = next((p for p in dossier["pages"] if "dwds" in p["url"]), {"text": ""})
            if not dwds["text"].startswith("Bedeutung"):
                problems.append("the DWDS entry does not start at its meaning")
            if any("werden" in q and "dwds" in q for q in dossier["queries"]) and \
                    any("werden" in p["url"] for p in dossier["pages"]):
                problems.append("a word DWDS has no entry for was kept")
        except AssertionError as exc:
            problems.append(str(exc))
        finally:
            web_research._get, web_research.LIBRARY_DIR, web_research.SOURCES_DIR, robots = saved
            web_research.ROBOTS.clear()
            web_research.ROBOTS.update(robots)
    page = {"url": "https://www.dwds.de/wb/bekommen", "title": "bekommen", "kind": "dictionary",
            "text": "Bedeutung etw. erhalten, in den Besitz von etw. gelangen."}
    asked = []
    research, dossier = agent001.ground_episode(
        {"concept": "a1_16", "facts": [], "sources": [], "episode": {"id": "a1_16"}}, episode, {},
        gather=lambda ep, cfg: {"queried_at": "t", "queries": [], "pages": [page], "notes": [], "error": None},
        ask=lambda prompt: asked.append(prompt) or {"facts": [{"fact": "bekommen veut dire recevoir.", "source": page["url"],
                                                                "quote": "etw. erhalten, in den Besitz von etw. gelangen"}],
                                                     "sources": [{"title": "bekommen", "url": page["url"]}]})
    if research.get("episode") != {"id": "a1_16"} or len(research.get("facts") or []) != 1 \
            or "Ich möchte Arzt bekommen." not in asked[0] or "dwds.de/wb/bekommen" not in asked[0]:
        problems.append(f"agent001.ground_episode: {research}")
    if web_research.verify_facts(research, dossier) != (1, 0):
        problems.append("the episode's fact does not pass its quote check")
    return report("7. the German channel: Lingolia, DWDS and Wiktionnaire, facts from them", problems, notes)


def case_still_and_clock():
    """agent004 measures the still time as the render gate does and says where; a faster clock drawn slower; after
    the render, the real action times and the words said meanwhile."""
    from app.agent import agent004_visualbriefgenerator as agent004
    from app.models.visual_brief_schema import SceneVisualBrief
    problems, notes = [], []
    narration = ("L'horloge cadence le travail du processeur. " * 6 + "Une instruction peut demander plusieurs cycles.").strip()
    brief = SceneVisualBrief.model_validate({
        "scene_id": "5", "text_overlay": {"title": "Horloge"},
        "entities": [{"id": "timing_5", "type": "TIMING_DIAGRAM", "position": [0, 0, 0],
                      "initial_state": {"steps": 12, "signals": [{"name": "CLK400", "clock": 2}, {"name": "CLK1G", "clock": 4}]}}],
        "connections": [],
        "actions": [{"at": 0.5, "action": "spawn", "target": "timing_5", "cue": "L'horloge"}]})
    gaps = agent004.still_gaps(["5"], {"5": brief}, {}, {"5": 20.0}, {"5": narration})
    notes += gaps
    if len(gaps) != 1 or "from 0.0 s to 20.0 s" not in gaps[0] or "« " not in gaps[0] or "instruction" not in gaps[0]:
        problems.append(f"the still stretch is not found with its words: {gaps}")
    if agent004.still_gaps(["5"], {"5": brief}, {"5": {"footage": {"query": "x"}}}, {"5": 20.0}, {"5": narration}):
        problems.append("a hook over a film is called still")
    clocks = agent004.clock_periods(["5"], {"5": brief})
    notes += clocks
    if len(clocks) != 1 or "CLK1G is the faster clock" not in clocks[0]:
        problems.append(f"the 400 MHz clock drawn faster than the 1 GHz one is not found: {clocks}")
    if agent004.clock_frequencies([{"name": "CLK 400 MHz", "clock": 4}, {"name": "CLK 1 GHz", "clock": 2}]) \
            != {"CLK 400 MHz": 4e8, "CLK 1 GHz": 1e9}:
        problems.append("frequencies with their units are misread")
    right = brief.model_dump(mode="json")
    right["entities"][0]["initial_state"]["signals"] = [{"name": "CLK400", "clock": 4}, {"name": "CLK1G", "clock": 2}]
    if agent004.clock_periods(["5"], {"5": SceneVisualBrief.model_validate(right)}):
        problems.append("a right diagram is called wrong")
    # after the render: the real times (action_times) win over the brief's, and the words come from the voice
    entry = {"scene_id": "5", "duration_sec": 20.0, "action_times": [0.2, 4.0, 8.0, 12.0, 16.0]}
    if quality.scene_metrics({"actions": [{"at": 0.5}]}, entry)["still_sec"] != 4.0:
        problems.append("the still time is not measured on the real action times")
    spoken = [(0.0, "L'horloge"), (5.0, "cadence"), (9.0, "le travail")]
    if quality.words_between(spoken, 4.0, 9.5) != "cadence le travail":
        problems.append(f"words between: {quality.words_between(spoken, 4.0, 9.5)!r}")
    manifest = {"scenes": [{"scene_id": "3", "still_words": "la droite critique"}],
                "visual_quality": {"still": ["3"], "scenes": [{"scene_id": "3", "still_sec": 9.0, "still_from": 2.0,
                                                               "still_to": 11.0}]}}
    found = quality.render_problems(manifest)
    if len(found) != 1 or "from 2.0 s to 11.0 s" not in found[0] or "la droite critique" not in found[0]:
        problems.append(f"the render gate does not say where: {found}")
    if quality.scene_metrics({"actions": []}, {"scene_id": "1", "duration_sec": 20.0, "footage": {"x": 1}})["still_sec"]:
        problems.append("a hook over a film is called still after the render")
    return report("8. still time measured alike before and after the render, with its words; clocks", problems, notes)


def case_targeted_revision():
    """A revision redoes only the scenes the QA named: agent003 keeps the others' words, agent004 their drawings."""
    from app.agent import agent004_visualbriefgenerator as agent004
    from app import qa_feedback
    from app.agent import agent003_scriptwriter as agent003
    problems, notes = [], []
    env = qa_feedback.QA_FEEDBACK_ENV
    saved = os.environ.get(env)
    try:
        os.environ[env] = json.dumps({"blocking_issues": [{"scene_id": "2", "text": "x"}], "revision": 1})
        if qa_feedback.targeted_scenes() != {"2"}:
            problems.append(f"targeted: {qa_feedback.targeted_scenes()}")
        old = {"scenes": [{"scene_id": "1", "narration_text": "Un."}, {"scene_id": "2", "narration_text": "Deux."}]}
        new = [{"scene_id": "1", "narration_text": "Un autre."}, {"scene_id": "2", "narration_text": "Deux, mieux."}]
        merged, kept = agent003.kept_words(new, old)
        if kept != ["1"] or merged[0]["narration_text"] != "Un." or merged[1]["narration_text"] != "Deux, mieux.":
            problems.append(f"agent003 kept {kept}: {merged}")
        if agent003.kept_words(new[:1], old)[1]:
            problems.append("agent003 merged scripts with different scenes")
        brief = {"scene_id": "1", "text_overlay": {"title": "t"},
                 "entities": [{"id": "lamp", "type": "LAMP", "position": [0, 0, 0], "initial_state": {}}],
                 "connections": [],
                 "actions": [{"at": 0.5, "action": "spawn", "target": "lamp"}]}
        scenes = [{"scene_id": "1", "narration_text": "Un.", "duration_sec": 5.0},
                  {"scene_id": "2", "narration_text": "Deux, mieux.", "duration_sec": 6.0}]
        previous = {"scenes": [{"scene_id": "1", "visual_brief": brief, "layout_template": "focus",
                                "narration_mark": agent004.narration_mark("Un.", 5.0)},
                               {"scene_id": "2", "visual_brief": dict(brief, scene_id="2"), "layout_template": "circuit",
                                "narration_mark": agent004.narration_mark("Deux.", 6.0)}]}
        kept = agent004.kept_scenes(previous, scenes)
        notes.append(f"kept {sorted(kept)}")
        if sorted(kept) != ["1"]:
            problems.append(f"agent004 kept {sorted(kept)}")
        changed = [dict(scenes[0], narration_text="Un autre."), scenes[1]]
        if agent004.kept_scenes(previous, changed):
            problems.append("agent004 kept a scene whose words changed")
        os.environ[env] = json.dumps({"blocking_issues": [{"scene_id": None, "text": "the whole video"}], "revision": 1})
        if agent004.kept_scenes(previous, scenes) or agent003.kept_words(new, old)[1]:
            problems.append("an issue about no scene did not redo everything")
    finally:
        if saved is None:
            os.environ.pop(env, None)
        else:
            os.environ[env] = saved
    return report("9. targeted revision: only the named scenes are redone", problems, notes)


def case_voice_cache():
    """A voice-over made with the same words and voice is reused: no second ElevenLabs call, no second cost."""
    from app import tts_manager
    problems, calls = [], []

    def fake(text, mp3_path, spoken=None, engine=None, *rest):
        calls.append(text)
        with open(mp3_path, "wb") as f:
            f.write(b"mp3")
        spoken[:] = [(0.0, "Bonjour"), (0.5, "à tous")]
        engine.update(used="edge-tts" if "secours" in text else "elevenlabs", fallback=None)
        return 1.0
    saved = tts_manager.generate_voice, tts_manager.media_duration
    tts_manager.generate_voice, tts_manager.media_duration = fake, lambda path: 1.0
    try:
        with tempfile.TemporaryDirectory() as root:
            cache = os.path.join(root, "voice_cache")
            for _ in range(2):
                spoken, engine = [], {}
                tts_manager.cached_voice("Bonjour à tous.", os.path.join(root, "a.mp3"), spoken, engine, "v1", cache_dir=cache)
            if calls != ["Bonjour à tous."] or spoken != [(0.0, "Bonjour"), (0.5, "à tous")] or not engine.get("reused"):
                problems.append(f"not reused: calls {calls}, spoken {spoken}, engine {engine}")
            tts_manager.cached_voice("Bonjour à tous.", os.path.join(root, "b.mp3"), [], {}, "v2", cache_dir=cache)
            if len(calls) != 2:
                problems.append("another voice reused the first one's voice-over")
            for _ in range(2):
                tts_manager.cached_voice("Voix de secours.", os.path.join(root, "c.mp3"), [], {}, "v1", cache_dir=cache)
            if len(calls) != 4:
                problems.append("an edge-tts stand-in was kept instead of the paid voice")
    finally:
        tts_manager.generate_voice, tts_manager.media_duration = saved
    return report("10. voice cache: same words and voice reused, edge-tts stand-ins not kept", problems, calls)


def case_gsap():
    """GSAP drives the entrances and the titles: pinned, inlined in the page (no network), its timeline moved by seek;
    without it, the page keeps its CSS keyframes."""
    problems = []
    js = agent010.gsap_js()
    brief = {"scene_id": "1", "text_overlay": {"title": "Titre"}, "connections": [],
             "entities": [{"id": "lamp", "type": "LAMP", "position": [0, 0, 0], "initial_state": {}}],
             "actions": [{"at": 0.5, "action": "spawn", "target": "lamp"}]}
    page = agent010.build_page(agent010.page_data(brief, 4.0, 4))
    if not js or f"GSAP {agent010.GSAP_VERSION}" not in page or "https://cdn" in page:
        problems.append("GSAP is not inlined in the page")
    for needed in ("TL.totalTime(Math.max(0, t), true)", "buildTimeline();", 'e.pop.style.animation = "none"'):
        if needed not in page:
            problems.append(f"missing in the page: {needed}")
    saved = agent010.gsap_js
    agent010.gsap_js = lambda: ""
    try:
        bare = agent010.build_page(agent010.page_data(brief, 4.0, 4))
    finally:
        agent010.gsap_js = saved
    if "GSAP 3" in bare or "animation:popIn" not in bare:
        problems.append("without GSAP the page does not fall back to its CSS keyframes")
    return report("11. GSAP: inlined and pinned, moved by seek, CSS keyframes without it", problems, [f"{len(js)} bytes"])


def case_targeted_script():
    """agent003 asks the model for the named scenes only, the whole script as context; an answer missing one: None."""
    from app.agent import agent003_scriptwriter as agent003
    problems, prompts = [], []
    previous = {"scenes": [{"scene_id": 1, "narration_text": "Un.", "duration_sec": 5.0, "key_visual_moment": "a"},
                           {"scene_id": 9, "narration_text": "Aucune preuve en français.", "duration_sec": 6.0,
                            "key_visual_moment": "b"}],
                "plan": {"narration": "Le plan.", "parts": []}, "question": "Pourquoi ?"}
    answers = [json.dumps({"scenes": [{"scene_id": 9, "narration_text": "Aucune preuve en langage naturel.",
                                       "duration_sec": 7}]}),
               json.dumps({"scenes": [{"scene_id": 1, "narration_text": "Autre."}]})]
    saved = agent003.llm_call
    agent003.llm_call = lambda prompt: (prompts.append(prompt), answers.pop(0))[1]
    try:
        done = agent003.targeted_script(previous, {"9"}, "\nQA: say langage naturel", 3.1)
        missing = agent003.targeted_script(previous, {"9"}, "", 3.1)
        unknown = agent003.targeted_script(previous, {"12"}, "", 3.1)
    finally:
        agent003.llm_call = saved
    if not done or done["scenes"][0] != previous["scenes"][0] or \
            done["scenes"][1]["narration_text"] != "Aucune preuve en langage naturel." or done["scenes"][1]["duration_sec"] != 7.0:
        problems.append(f"targeted script: {done}")
    if done and (done["plan"] != previous["plan"] or done["question"] != "Pourquoi ?"):
        problems.append("the plan or the question was lost")
    if not prompts or "scene(s) 9 only" not in prompts[0] or "langage naturel" not in prompts[0] or "Aucune preuve en français" not in prompts[0]:
        problems.append("the prompt does not name the scene, the QA's words and the whole script")
    if missing is not None or unknown is not None or len(prompts) != 2:
        problems.append(f"an answer missing the scene, or an unknown scene, was used: {missing}, {unknown}")
    return report("12. agent003: a revision aimed at one scene asks for that scene only", problems)


def case_targeted_attempts():
    """agent004's retries redraw only the scenes the problems name, the others kept from the best answer."""
    from app.agent import agent004_visualbriefgenerator as agent004
    from app.models.visual_brief_schema import SceneVisualBrief
    problems, asked = [], []
    scenes = [{"scene_id": i, "narration_text": "La lampe s'allume quand le courant passe dans le circuit fermé.",
               "duration_sec": 5.0, "key_visual_moment": "x"} for i in ("1", "2", "3")]

    def brief(i, title):
        return SceneVisualBrief.model_validate({
            "scene_id": i, "text_overlay": {"title": title}, "connections": [],
            "entities": [{"id": f"lamp_{i}", "type": "LAMP", "position": [0, 0, 0], "initial_state": {}}],
            "actions": [{"at": 0.5, "action": "spawn", "target": f"lamp_{i}", "cue": "La lampe"}]})

    def parse(text, durations, narrations):
        asked.append(sorted(durations))
        n = len(asked)
        return {i: brief(i, f"try {n}") for i in durations}, {i: {"layout_template": "circuit"} for i in durations}

    def measure(order, briefs, templates, titles, durations):    # scene 2 is wrong on the first answer only
        return ["scene 2: measured on the page: lamp_2 overlaps the title"] if briefs["2"].text_overlay.title == "try 1" else []
    saved = agent004.llm_call, agent004.parse_storyboard
    agent004.llm_call, agent004.parse_storyboard = (lambda prompt: "{}"), parse
    try:
        named = agent004.scenes_named(["scene 4: x", "scenes 2 and 3 repeat"], ["2", "3", "4"])
        briefs, layouts, attempts, coherence, layout = agent004.ask_for_storyboard(scenes, measure=measure)
    finally:
        agent004.llm_call, agent004.parse_storyboard = saved
    if named != {"2", "3", "4"} or agent004.scenes_named(["the video is long"], ["1"]) is not None:
        problems.append(f"scenes named: {named}")
    if asked[:1] != [["1", "2", "3"]]:
        problems.append(f"first attempt: {asked}")
    elif len(asked) > 1 and asked[1] != ["2"]:
        problems.append(f"the retry redrew {asked[1]}, not scene 2 alone")
    elif len(asked) > 1 and (briefs["1"].text_overlay.title != "try 1" or briefs["2"].text_overlay.title != "try 2"):
        problems.append("the kept scenes are not the first answer's")
    return report("13. agent004: a retry redraws only the scenes with a problem", problems,
                  [f"asked {asked}, attempts {attempts}, left {coherence + layout}"])


def case_frame_reuse():
    """agent010 draws again only the scenes whose page changed; the others' frames come from the last render."""
    problems, drawn = [], []

    def fake(page, html_path, duration, visual_path):
        drawn.append(os.path.basename(html_path))
        with open(visual_path, "wb") as f:
            f.write(b"frames of " + open(html_path, "rb").read())
        return ["conflict"] if "b" in html_path else []
    saved = agent010.render_html_visual
    agent010.render_html_visual = fake
    try:
        with tempfile.TemporaryDirectory() as root:
            cache = os.path.join(root, "render_cache")
            pages = {}
            for name, text in (("a.html", "page A"), ("b.html", "page B")):
                pages[name] = os.path.join(root, name)
                open(pages[name], "w", encoding="utf-8").write(text)
            used = set()
            first = [agent010.cached_visual(None, pages[n], 4.0, os.path.join(root, n + ".mp4"), cache, "", used) for n in pages]
            open(pages["b.html"], "w", encoding="utf-8").write("page B, redrawn")
            used2 = set()
            second = [agent010.cached_visual(None, pages[n], 4.0, os.path.join(root, n + "2.mp4"), cache, "", used2) for n in pages]
            agent010.prune_visuals(cache, used2)
            left = len(os.listdir(cache))
            if open(os.path.join(root, "a.html2.mp4"), "rb").read() != b"frames of page A":
                problems.append("the reused frames are not the first render's")
            longer = agent010.cached_visual(None, pages["a.html"], 5.0, os.path.join(root, "a3.mp4"), cache, "", set())
            plain = agent010.cached_visual(None, pages["a.html"], 4.0, os.path.join(root, "a4.mp4"))
    finally:
        agent010.render_html_visual = saved
    if [r for _, r in first] != [False, False] or [r for _, r in second] != [True, False]:
        problems.append(f"reuse: first {first}, second {second}")
    if first[1][0] != ["conflict"]:
        problems.append("the page's conflicts were not kept")
    if drawn != ["a.html", "b.html", "b.html", "a.html", "a.html"] or longer[1] or plain[1]:
        problems.append(f"drawn: {drawn}")
    if left != 4:
        problems.append(f"{left} files left in the cache, 4 expected (the 2 scenes of the last render)")
    return report("14. frames reused for an unchanged page, drawn again when the page or its length changes", problems, drawn)


def case_crossref_wikidata():
    """Crossref tells a published paper from a deposit; Wikidata gives a story its people and their dates. Offline."""
    import requests
    problems, asked = [], []

    def get(url, params=None):
        asked.append(url)
        if "api.crossref.org/works/10.5281" in url:
            response = requests.Response()
            response.status_code = 404
            raise requests.HTTPError("404", response=response)
        if "api.crossref.org/works/10.1007" in url:
            return FakeResponse({"message": {"type": "journal-article", "container-title": ["Mathematische Annalen"],
                                             "published": {"date-parts": [[1994, 9]]}}})
        if "api.crossref.org/works/10.48550" in url:
            return FakeResponse({"message": {"type": "posted-content", "published": {"date-parts": [[2026]]}}})
        if "wikidata.org" in url and params.get("titles"):
            return FakeResponse({"entities": {"Q205966": {
                "labels": {"fr": {"value": "hypothèse de Riemann"}},
                "claims": {"P138": [{"mainsnak": {"datavalue": {"value": {"id": "Q42299"}}}}],
                           "P575": [{"mainsnak": {"datavalue": {"value": {"time": "+1859-00-00T00:00:00Z", "precision": 9}}}}]}}}})
        if "wikidata.org" in url and params.get("ids") == "Q42299":
            return FakeResponse({"entities": {"Q42299": {
                "labels": {"fr": {"value": "Bernhard Riemann"}},
                "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q5"}}}}],
                           "P569": [{"mainsnak": {"datavalue": {"value": {"time": "+1826-09-17T00:00:00Z", "precision": 11}}}}],
                           "P570": [{"mainsnak": {"datavalue": {"value": {"time": "+1866-07-20T00:00:00Z", "precision": 11}}}}]}}}})
        raise AssertionError(f"unexpected URL {url}")
    saved = web_research._get
    web_research._get = get
    try:
        pages = [{"kind": "paper", "url": "https://doi.org/10.5281/zenodo.123", "title": "x", "text": "y"},
                 {"kind": "paper", "url": "https://doi.org/10.1007/BF01450494", "title": "x", "text": "y"},
                 {"kind": "paper", "url": "https://openalex.org/W1", "title": "x", "text": "y"}]
        web_research.stamp_publications(pages, [])
        status = [p.get("publication", {}).get("status") for p in pages]
        if status != ["deposit", "published", None]:
            problems.append(f"Crossref status: {status}")
        text = web_research.dossier_text({"pages": pages})
        if "a deposit on Zenodo, not a published paper" not in text or "published in Mathematische Annalen, 1994" not in text:
            problems.append("the dossier does not say what each paper is")
        sources = [{"url": "https://arxiv.org/abs/10.48550/arXiv.2611.00001"}, {"url": "https://doi.org/10.1007/BF01450494"}]
        web_research.verify_sources(sources, {"pages": pages}, checker=lambda url: True)
        if sources[0].get("publication", {}).get("status") != "preprint" or sources[1]["publication"]["status"] != "published":
            problems.append(f"cited sources: {sources}")
        dossier = {"pages": [], "queries": []}
        web_research.wikidata_page("Hypothèse de Riemann", dossier, [])
        page = (dossier["pages"] or [{}])[0]
        for needed in ("date de découverte ou d'invention : 1859",
                       "nommé d'après : Bernhard Riemann (Q42299), né le 17 septembre 1826, mort le 20 juillet 1866"):
            if needed not in page.get("text", ""):
                problems.append(f"Wikidata page misses « {needed} »: {page}")
        if page.get("url") != "https://www.wikidata.org/wiki/Q205966" or page.get("kind") != "wikidata":
            problems.append(f"Wikidata page: {page}")
        if web_research.wikidata_date({"time": "+1859-03-01T00:00:00Z", "precision": 11}) != "1er mars 1859":
            problems.append("first of the month")
    finally:
        web_research._get = saved
    return report("15. Crossref: published, preprint or deposit; Wikidata: the story's people and dates", problems,
                  [page.get("text", "")])


def case_layout_eligibility():
    """The Riemann run of 2026-12-07: five scenes forced from "comparison" to "circuit" after three attempts. Two
    were real oppositions the words missed; the others were two formulas in a row, which the retry now says where
    to put."""
    from app.agent import agent004_visualbriefgenerator as agent004
    problems = []
    narrations = {
        "10": "Cette fonction possède deux familles de zéros. Les zéros triviaux sont les entiers pairs négatifs. "
              "Les zéros non triviaux, eux, vivent dans la bande critique.",
        "12": "L'hypothèse de Riemann ne dit pas que tous les zéros sont sur la droite.",
        "4": "En 1900, Hilbert inscrit l'hypothèse de Riemann comme huitième problème de sa liste.",
    }
    eligible = agent004.layout_eligibility(narrations)
    if "comparison" not in eligible["10"] or "myth_reveal" not in eligible["12"] or eligible["4"] != ["circuit", "focus"]:
        problems.append(f"eligibility: {eligible}")
    message = agent004.layout_problems(["4"], {"4": "comparison"}, {"4": ["circuit", "focus"]}, set())
    if not message or "go together on \"circuit\"" not in message[0]:
        problems.append(f"the retry does not say where two formulas go: {message}")
    if "the general page, despite its name" not in agent004.PROMPT:
        problems.append("the prompt still presents \"circuit\" as a circuit only")
    return report("16. layouts: oppositions and corrections found in the words, two formulas sent to circuit or focus",
                  problems, [str(eligible)])


results = [case_circuit_rules(), case_visual_gate(), case_render_problems(), case_orchestrator(), case_look(), case_ceiling(), case_renderer(),
           case_research(), case_german(), case_still_and_clock(), case_targeted_revision(), case_voice_cache(), case_gsap(),
           case_targeted_script(), case_targeted_attempts(), case_frame_reuse(), case_crossref_wikidata(),
           case_layout_eligibility()]
sys.exit(0 if all(results) else 1)
