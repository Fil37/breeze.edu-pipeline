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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import app.agent as helpers                                       # noqa: E402
from app import provenance, web_research                          # noqa: E402
from app.agent import agent000_breeze as orchestrator             # noqa: E402
from app.agent import agent001_conceptresearcher as agent001      # noqa: E402
from app.agent import agent005_educationqa as agent005            # noqa: E402
from app.agent import agent010_html_renderer as agent010          # noqa: E402
from app.render import quality                                    # noqa: E402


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
    found = agent005.visual_gate({"4": across, "5": still}, {"4": "comparison", "5": "circuit"}, {"4": 3.0, "5": 20.0})
    problems = []
    if not any(f.startswith("scene 4:") for f in found):
        problems.append("the circuit across the two panels is not found")
    if not any(f.startswith("scene 5:") and "nothing new" in f for f in found):
        problems.append("the scene with nothing new for 19 s is not found")
    return report("2. agent005's visual gate: circuit across the panels, still scene", problems, found)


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


def run_orchestrator(manifests, max_revisions=2, active=True):
    """run_channel() with stubbed agents: agent005 passes, agent010 writes manifests[i] on its i-th call."""
    calls, feedback = {}, []
    with tempfile.TemporaryDirectory() as root:
        folder = os.path.join(root, CHANNEL)
        os.makedirs(folder)

        def agent(name):
            def run(channel_id, settings, routes):
                calls[name] = calls.get(name, 0) + 1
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
        patched = {"AGENTS": {name: agent(name) for name in orchestrator.AGENTS},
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


results = [case_circuit_rules(), case_visual_gate(), case_render_problems(), case_orchestrator(), case_renderer(),
           case_research(), case_german()]
sys.exit(0 if all(results) else 1)
