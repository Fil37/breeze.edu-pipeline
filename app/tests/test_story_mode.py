"""
Check the live research and the story mode (2026-12-05: the Riemann video came from the LLM's memory alone,
and the user asked for a "Histoire" button: the chronology up to the subject, then its explanation),
offline: the web and the LLM stubbed.
  1. app/web_research.py: an article cut into sections, the history first in story mode; every source opened
     (verified) or read live (fetched_live); the summary research.json keeps
  2. agent001: the draft rewritten from the live pages (their text in the prompt), a story gets its timeline;
     no page found: the draft kept and the error said; run() stamps "live_research" and "format": "story"
  3. agent002 plans a story (its own prompt, the timeline carried), agent003 allows a longer video,
     agent004 draws act 1 on one TIMELINE, the QA checks the timeline's dates
  4. the orchestrator's --story and the site's "Histoire" box
  5-8. the story's contract (app/story_contract.py, 2026-12-15): phases, order, quotes, the retry, script.json on disk,
     one timeline per act, dates that stay readable
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_story_mode.py
"""

import contextlib
import inspect
import io
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app import story_contract as contract                              # noqa: E402
from app import web_research                                           # noqa: E402
from app.agent import agent001_conceptresearcher as agent001            # noqa: E402
from app.agent import agent002_curriculumsimplifier as agent002         # noqa: E402
from app.agent import agent003_scriptwriter as agent003                 # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent005_educationqa as agent005                  # noqa: E402
from app.agent import agent010_html_renderer as agent010                # noqa: E402

ARTICLE = ("La fonction zêta est une fonction.\n\n== Définition ==\nUne série.\n\n"
           "== Histoire ==\nEn 1859, Riemann publie son mémoire.\n\n== Applications ==\nLes nombres premiers.")
PAGE = {"title": "Hypothèse de Riemann", "url": "https://fr.wikipedia.org/wiki/Hypoth%C3%A8se_de_Riemann", "lang": "fr",
        "text": "Vers 300 av. J.-C., Euclide démontre que les nombres premiers sont infinis. En 1737, Euler relie la série "
                "aux nombres premiers. En 1859, Riemann publie son mémoire. En 1900, Hilbert la place dans sa liste de problèmes."}
QUOTES = [q.strip() + "." for q in PAGE["text"].replace("av. J.-C.", "av# J#-C#").split(".") if q.strip()]
QUOTES = [q.replace("#", ".") for q in QUOTES]
TIMELINE = [{"when": when, "who": who, "label": label, "event": event, "phase": phase, "opens_question": None,
             "source": PAGE["url"], "quote": quote} for when, who, label, event, phase, quote in (
    ("vers 300 av. J.-C.", "Euclide", "Infinité des premiers", "Euclide montre qu'ils sont infinis.", "origin", QUOTES[0]),
    ("1737", "Euler", "Produit d'Euler", "Euler relie la série aux premiers.", "origin", QUOTES[1]),
    ("1859", "Riemann", "Mémoire de Riemann", "Riemann publie.", "turning_point", QUOTES[2]),
    ("1900", "Hilbert", "8e problème de Hilbert", "Hilbert la liste.", "after", QUOTES[3]))]
NUMBERED = [{**e, "id": f"t{n}"} for n, e in enumerate(TIMELINE, 1)]
BEATS = [{"phase": phase, "timeline_refs": refs, "text": text} for phase, refs, text in (
    ("hook", [], "La question"), ("origin", ["t1"], "Euclide"), ("origin", ["t2"], "Euler"),
    ("turning_point", ["t3"], "Riemann"), ("explanation", [], "Ce qu'elle dit"), ("after", ["t4"], "Hilbert"),
    ("closing", [], "La réponse"))]


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_web_research():
    problems = []
    parts = web_research.sections(ARTICLE)
    if [h for h, _ in parts] != ["Introduction", "Définition", "Histoire", "Applications"]:
        problems.append(f"sections: {parts}")
    story = web_research.condense(ARTICLE, story=True)
    if story.index("## Histoire") > story.index("## Définition"):
        problems.append("story mode: the history section not read first")
    if len(web_research.condense(ARTICLE * 50, limit=500)) > 520:
        problems.append("condense does not cut to its limit")
    sources = [{"title": "a", "url": PAGE["url"] + "/"}, {"title": "b", "url": "https://example.org/dead"}]
    web_research.verify_sources(sources, {"pages": [PAGE]}, checker=lambda url: False)
    if not (sources[0]["fetched_live"] and sources[0]["verified"]) or sources[1]["verified"]:
        problems.append(f"verify_sources: {sources}")
    summary = web_research.summary({"queried_at": "t", "queries": ["fr:x"], "pages": [PAGE], "error": None}, sources)
    if summary["verified"] != 1 or summary["unverified"] != ["https://example.org/dead"] or "text" in summary["pages"][0]:
        problems.append(f"summary: {summary}")
    if "@" in web_research.USER_AGENT:
        problems.append("the User-Agent carries an address")
    return report("1. web_research: sections, history first, sources verified, summary", problems)


def case_ground():
    problems = []
    asked = []
    draft = {"concept": "L'hypothèse de Riemann", "facts": [{"fact": "inventé", "source": "https://memoire"}],
             "search_terms": ["Hypothèse de Riemann"], "novelty": {"verdict": "new"}}
    gather = lambda query, story=False, max_pages=4, **kw: {"queried_at": "2026-12-05T00:00:00+00:00", "queries": [query],
                                                      "pages": [dict(PAGE)], "error": None}
    ask = lambda prompt: asked.append(prompt) or {"concept": "L'hypothèse de Riemann", "facts": [], "sources": [
        {"title": PAGE["title"], "url": PAGE["url"]}], "timeline": TIMELINE, "story_hook": "Un mémoire de 8 pages."}
    research, dossier = agent001.ground(draft, None, True, gather=gather, ask=ask)
    if not asked or PAGE["text"] not in asked[0] or "STORY MODE" not in asked[0] or "never a date from memory" not in asked[0]:
        problems.append("the live pages and the story rules not in the rewrite's prompt")
    if research.get("timeline") != NUMBERED or research.get("novelty") != {"verdict": "new"}:
        problems.append(f"the grounded research: {research}")
    asked.clear()
    kept, dossier = agent001.ground(draft, None, False, gather=lambda *a, **k: {"queried_at": "t", "queries": [],
                                                                                 "pages": [], "error": None}, ask=ask)
    if kept is not draft or not dossier.get("error") or asked:
        problems.append("no live page: the draft should be kept and the error said, the LLM not asked")
    return report("2a. agent001.ground: rewritten from the live pages, the timeline in story mode", problems)


def case_drift():
    """The physics run of 2026-12-24: a subject on pressure became a study of the cornea's cells."""
    problems = []
    gather = lambda query, **kw: {"queried_at": "t", "queries": [query], "pages": [dict(PAGE)], "error": None}
    draft = {"concept": "La pression de l'eau augmente avec la profondeur", "facts": []}
    eye, water = {"concept": "Les cellules de la cornée", "facts": []}, {"concept": "La pression de l'eau", "facts": []}
    off, good = {"in_field": False, "same_subject": False, "reason": "biologie"}, {"in_field": True, "same_subject": True, "reason": ""}

    def ground(answers, topic=None, domain="physics_math"):
        asked, left = [], iter(answers)

        def ask(prompt):
            asked.append(prompt)
            answer = next(left)
            if isinstance(answer, Exception):
                raise answer
            return dict(answer)
        with contextlib.redirect_stderr(io.StringIO()):
            return (*agent001.ground(dict(draft), topic, False, gather=gather, ask=ask, domain=domain), asked)
    research, dossier, asked = ground([eye, off, water, good])
    if research["concept"] != water["concept"] or dossier.get("error") or research.get("chosen_concept") != draft["concept"] \
            or "biologie" not in asked[2] or draft["concept"] not in asked[2]:
        problems.append(f"a drift should be asked again, told why: {research}, {dossier.get('error')}")
    research, dossier, _ = ground([eye, off, eye, off])
    if research["concept"] != draft["concept"] or "another subject" not in str(dossier.get("error")):
        problems.append(f"a second drift should keep the subject chosen: {research}")
    if ground([water, good])[0]["concept"] != water["concept"] or len(ground([water, good])[2]) != 2:
        problems.append("a rewrite on the subject should pass at once")
    if ground([water, RuntimeError("down")])[0]["concept"] != water["concept"]:
        problems.append("a check that cannot run should not stop the research")
    if len(ground([water, {**good, "in_field": False}], topic="La pression")[2]) != 2:
        problems.append("a subject the user imposes was refused for being outside the field")
    return report("2c. agent001.drift: the subject stays the one chosen", problems)


def case_agent001_run():
    problems = []
    saved, rows = {}, []
    answers = iter([json.dumps({"concept": "L'hypothèse de Riemann", "misconceptions": ["x"], "facts": [],
                                "sources": [{"title": "m", "url": "https://memoire.example"}],
                                "search_terms": ["Hypothèse de Riemann"]}),
                    json.dumps({"concept": "L'hypothèse de Riemann", "misconceptions": ["x"], "facts": [],
                                "sources": [{"title": PAGE["title"], "url": PAGE["url"]},
                                            {"title": "Zêta", "url": "https://fr.wikipedia.org/wiki/Zeta"}],
                                "timeline": TIMELINE, "story_hook": {"text": "h", "source": PAGE["url"]}}),
                    json.dumps({"in_field": True, "same_subject": True, "reason": ""})])
    with tempfile.TemporaryDirectory() as folder:
        stubs = {"channel_dir": lambda c: folder, "load_json": lambda p: None, "past_topics": lambda c: [],
                 "llm_call": lambda prompt, model=None, difficult=False: next(answers), "save_json": lambda p, d: saved.update(d),
                 "find_route": lambda r, c: {"name": "math", "domain": "math", "target_age_band": "16+", "persona": "p"},
                 "finish": lambda *a, **k: rows.append((a, k)) or {"status": a[3]}}
        old = {k: getattr(agent001, k) for k in stubs}
        old_p = agent001.provenance.check_inputs, agent001.provenance.register_artifact
        old_w = web_research.gather, web_research.check_url
        try:
            for k, v in stubs.items():
                setattr(agent001, k, v)
            agent001.provenance.check_inputs = lambda *a: "run"
            agent001.provenance.register_artifact = lambda *a: None
            fake_gather = lambda query, story=False, max_pages=4, **kw: {"queried_at": "t", "queries": [query],
                                                                   "pages": [dict(PAGE)], "error": None}
            web_research.gather = fake_gather
            web_research.check_url = lambda url: True
            os.environ[agent001.TOPIC_ENV] = "L'hypothèse de Riemann"
            os.environ[agent001.STORY_ENV] = "1"
            agent001.run("breeze_(math)", {}, [])
        finally:
            os.environ.pop(agent001.TOPIC_ENV, None)
            os.environ.pop(agent001.STORY_ENV, None)
            for k, v in old.items():
                setattr(agent001, k, v)
            agent001.provenance.check_inputs, agent001.provenance.register_artifact = old_p
            web_research.gather, web_research.check_url = old_w
    live = saved.get("live_research") or {}
    if saved.get("story_hook") != "h":
        problems.append(f"story_hook not a sentence: {saved.get('story_hook')!r}")
    if saved.get("format") != "story" or saved.get("timeline") != NUMBERED or saved.get("story_schema_version") != 2:
        problems.append(f"research.json: format {saved.get('format')!r}, {len(saved.get('timeline', []))} timeline steps")
    if live.get("verified") != 2 or live.get("pages", [{}])[0].get("url") != PAGE["url"]:
        problems.append(f"live_research: {live}")
    if any(s["url"] == "https://memoire.example" for s in saved.get("sources", [])):
        problems.append("a source from the LLM's memory kept after the live rewrite")
    if not rows or rows[-1][0][3] != "healthy" or rows[-1][1].get("data", {}).get("verified_sources") != 2:
        problems.append(f"agent001's row: {rows[-1] if rows else None}")
    return report("2b. agent001.run: live_research stamped, a story with its timeline", problems)


def case_downstream():
    problems = []
    asked, saved = [], {}
    research = {"concept": "Riemann", "format": "story", "story_schema_version": 2, "timeline": NUMBERED, "story_hook": "h", "facts": []}
    with tempfile.TemporaryDirectory() as folder:
        stubs = {"channel_dir": lambda c: folder, "load_json": lambda p: research,
                 "llm_call": lambda prompt, model=None, difficult=False: asked.append(prompt) or json.dumps({"beats": BEATS, "aha_moment": "x"}),
                 "save_json": lambda p, d: saved.update(d), "find_route": lambda r, c: {"target_age_band": "16+"},
                 "finish": lambda *a, **k: None}
        old = {k: getattr(agent002, k) for k in stubs}
        old_p = agent002.provenance.check_inputs, agent002.provenance.register_artifact
        try:
            for k, v in stubs.items():
                setattr(agent002, k, v)
            agent002.provenance.check_inputs = lambda *a: "run"
            agent002.provenance.register_artifact = lambda *a: None
            agent002.run("breeze_(math)", {}, [])
        finally:
            for k, v in old.items():
                setattr(agent002, k, v)
            agent002.provenance.check_inputs, agent002.provenance.register_artifact = old_p
    if not asked or "TELLS THE STORY" not in asked[0] or saved.get("format") != "story" or saved.get("timeline") != NUMBERED:
        problems.append(f"agent002 did not plan a story: {saved}")
    if (saved.get("story_beats"), saved.get("turning_point_beat_id"), saved.get("scene_count_target")) != (4, "b4", 7):
        problems.append(f"the beats' counts: {saved}")
    if agent003.STORY_WORDS[1] <= agent003.MAX_WORDS or agent003.STORY_MAX_SEC <= 200:
        problems.append("agent003 does not allow a longer video for a story")
    if "never one from memory" not in agent003.STORY_RULES or "{least}" not in agent003.STORY_RULES:
        problems.append("agent003's story rules")
    note = agent004.story_section({"format": "story", "timeline": TIMELINE + [{"when": "x" * 40, "event": "y " * 40}]})
    if "TIMELINE" not in note or "Mémoire de Riemann" not in note or '"step": n' not in note:
        problems.append("agent004 not told to draw act 1 on one TIMELINE")
    events = json.loads(note.split("chronology:\n", 1)[1].split("\n- In every", 1)[0])
    if any(len(e["label"]) > 36 or len(e["date"]) > 20 for e in events):
        problems.append(f"timeline labels too long for the piece: {events}")
    if '"timeline"' not in agent005.PROMPT:
        problems.append("the QA does not check a story's dates against its timeline")
    return report("3. agent002 plans the story, agent003 longer, agent004 one TIMELINE, the QA the dates", problems)


def case_wiring():
    problems = []
    from app.agent import agent000_breeze as agent000
    args = agent000.parse_args(["--channel", "breeze_(math)", "--story"])
    if not args.story or agent000.parse_args([]).story:
        problems.append("--story not parsed")
    if "STORY_ENV" not in inspect.getsource(agent000._run_channel):    # the channel's work (run_channel: its progress, its cancel)
        problems.append("run_channel does not set LBREEZE_STORY for agent001")
    from app.web import app as web
    if 'argv.append("--story")' not in inspect.getsource(web.run_start):
        problems.append("the site does not pass --story")
    with open(os.path.join(ROOT, "app", "web", "templates", "breeze_page.html"), encoding="utf-8") as f:
        if 'name="story"' not in f.read():
            problems.append("no Histoire box on the channel page")
    return report("4. --story in the orchestrator, the Histoire box on the site", problems)


def case_contract():
    problems = []
    years = {"1859": 1859, "20 novembre 2026": 2026, "1921-1942": 1921, "années 1980": 1980, "vers 300 av. J.-C.": -300,
             "−300": -300, "IIIe siècle av. J.-C.": -300, "XVIIIe siècle": 1700, "jadis": None}
    problems += [f"year_of({w!r}) = {contract.year_of(w)}, not {y}" for w, y in years.items() if contract.year_of(w) != y]
    origin, euler, riemann, hilbert = NUMBERED
    for label, timeline, word in (("no origin", [riemann, hilbert], "origin"), ("no turning point", [origin, euler, hilbert], "turning_point"),
                                  ("not chronological", [euler, origin, riemann], "chronological"),
                                  ("after first", [origin, euler, hilbert, riemann], "order"),
                                  ("origins of the same year", [{**origin, "when": "1859"}, {**euler, "when": "1859"}, riemann], "before the year"),
                                  ("no phase", [{**origin, "phase": None}, euler, riemann], "phase")):
        if not any(word in p for p in contract.timeline_problems(timeline)):
            problems.append(f"timeline, {label}: not refused ({contract.timeline_problems(timeline)})")
    if contract.timeline_problems(NUMBERED):
        problems.append(f"a good timeline refused: {contract.timeline_problems(NUMBERED)}")
    many, left = contract.trimmed([dict(origin, label=str(i)) for i in range(8)] + [riemann] + [hilbert] * 7)
    if len(many) != 12 or left[:2] != ["0", "1"] or [e["id"] for e in many] != [f"t{n}" for n in range(1, 13)]:
        problems.append(f"trimmed: {len(many)} events, {left} left out")
    beats = contract.prepared_beats(BEATS)
    if contract.outline_problems(beats, NUMBERED):
        problems.append(f"a good outline refused: {contract.outline_problems(beats, NUMBERED)}")
    early = contract.prepared_beats(BEATS[:4] + [BEATS[5], BEATS[4], BEATS[6]])       # the run of 2026-12-07
    for label, bad in (("after before the explanation", early), ("an event left out", beats[:5] + beats[6:]),
                       ("an event told twice", beats[:3] + [dict(beats[2])] + beats[3:]),
                       ("an after event told as an origin", [dict(beats[1], timeline_refs=["t1", "t4"]) if b is beats[1] else b for b in beats])):
        if not contract.outline_problems(bad, NUMBERED):
            problems.append(f"outline, {label}: not refused")
    scenes = [{"scene_id": n, "beat_id": b["id"]} for n, b in enumerate(beats, 1)]
    if contract.script_problems(scenes, beats) or contract.script_problems(contract.stamp_scenes([{"scene_id": n} for n in range(1, 8)], beats), beats):
        problems.append("a good script refused")
    if not contract.script_problems(scenes[:4] + [scenes[5], scenes[4], scenes[6]], beats) or not contract.script_problems(scenes[:-1], beats):
        problems.append("a script out of order, or with a beat missing: not refused")
    last = NUMBERED + [{"when": "novembre 2026", "who": "Levent Alpöge", "label": "Preuve formelle en Lean", "event": "x", "phase": "after"}]
    for text, found in (("La série, puis un record et la preuve formelle en Lean.", True), ("En 2026, tout change.", True),
                        ("Alpöge répond enfin.", True), ("En 1900, Hilbert dresse sa liste.", False),
                        ("D'où vient la question, puis ce qu'elle est devenue.", False)):
        if bool(contract.gives_away(text, last)) != found:
            problems.append(f"gives_away({text!r}) = {contract.gives_away(text, last)!r}")
    told = [dict(s, narration_text="En 2026, la preuve." if s["scene_id"] in (1, 6) else "") for s in scenes]
    if [p.split(" gives")[0] for p in contract.ending_problems(told, {"narration": "la preuve formelle"}, beats, last)] != ["the plan", "scene 1"]:
        problems.append(f"ending_problems: {contract.ending_problems(told, {'narration': 'la preuve formelle'}, beats, last)}")
    kept, dropped = web_research.verify_timeline([TIMELINE[1], {**TIMELINE[1], "when": "1735"}, {**TIMELINE[1], "quote": "Euler a tout fait, dit-on partout."}],
                                                 {"pages": [PAGE]})
    if len(kept) != 1 or len(dropped) != 2:
        problems.append(f"verify_timeline: {len(kept)} kept, {dropped}")
    return report("5. the contract: phases, order, every event told once, quotes proven", problems)


def case_refused():
    """A timeline or an outline refused is asked once more, told why; refused again, the agent stops."""
    problems = []
    gather = lambda query, **kw: {"queried_at": "t", "queries": [query], "pages": [dict(PAGE)], "error": None}
    good, bad = ({"concept": "c", "facts": [], "sources": [], "timeline": t} for t in (TIMELINE, TIMELINE[2:]))
    asked, answers = [], [dict(bad), dict(good)]
    research, _ = agent001.ground({"concept": "c"}, None, True, gather=gather, ask=lambda p: asked.append(p) or answers[len(asked) - 1])
    if len(asked) != 2 or "was refused" not in asked[1] or research["timeline"] != NUMBERED or research["story_problems"]:
        problems.append(f"agent001: {len(asked)} call(s), {research}")
    early = BEATS[:4] + [BEATS[5], BEATS[4], BEATS[6]]
    old = agent002.llm_call
    try:
        for replies, works in (([early, BEATS], True), ([early, early], False)):
            calls = []
            agent002.llm_call = lambda p, model=None, difficult=False: calls.append(p) or json.dumps({"beats": replies[len(calls) - 1]})
            try:
                agent002.story_outline("P", NUMBERED)
                done = True
            except ValueError:
                done = False
            if done != works or len(calls) != 2 or "was refused" not in calls[1]:
                problems.append(f"agent002: done {done}, expected {works}, {len(calls)} call(s)")
    finally:
        agent002.llm_call = old
    return report("6. refused once: asked again with the reason; twice: stopped", problems)


def case_script_file():
    """script.json, read back from the disk, carries the story: agent004 reads it there (it was added after the file was
    written until 2026-12-15, and no video ever had its timeline)."""
    problems, rows = [], []
    beats = contract.prepared_beats(BEATS)
    outline = {"format": "story", "story_schema_version": 2, "timeline": NUMBERED, "beats": beats,
               "learning_outline": [b["text"] for b in beats]}
    order = list(range(7))
    script = lambda: json.dumps({"scenes": [{"scene_id": n, "beat_id": beats[i]["id"], "duration_sec": 30,
                                             "narration_text": "Les nombres premiers avancent sans règle visible. " * 13}
                                            for n, i in enumerate(order, 1)]})
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "outline.json"), "w", encoding="utf-8") as f:
            json.dump(outline, f)
        stubs = {"channel_dir": lambda c: folder, "llm_call": lambda p, model=None, difficult=False: script(), "copy_edit": lambda a, *x: (a, "no edit"), "undrawable": lambda *a: [],
                 "find_route": lambda r, c: {"domain": "math"}, "feedback_section": lambda *a: ("", None),
                 "finish": lambda *a, **k: rows.append((a, k)) or {"status": a[3]}}
        old = {k: getattr(agent003, k) for k in stubs}
        old_p = agent003.provenance.check_inputs, agent003.provenance.register_artifact
        path = os.path.join(folder, "script.json")
        try:
            for k, v in stubs.items():
                setattr(agent003, k, v)
            agent003.provenance.check_inputs = lambda *a: "run"
            agent003.provenance.register_artifact = lambda *a: None
            agent003.run("breeze_(math)", {}, [])
            with open(path, encoding="utf-8") as f:
                saved = json.load(f)
            os.remove(path)
            order[4], order[5] = 5, 4                  # Hilbert told before the explanation, twice in a row
            agent003.run("breeze_(math)", {}, [])
            if os.path.exists(path) or rows[-1][0][3] != "critical":
                problems.append(f"an event told before the explanation went through: {rows[-1]}")
        finally:
            for k, v in old.items():
                setattr(agent003, k, v)
            agent003.provenance.check_inputs, agent003.provenance.register_artifact = old_p
    if not agent004.script_is_story(saved) or saved.get("timeline") != NUMBERED or saved.get("beats") != beats:
        problems.append(f"script.json on disk: format {saved.get('format')!r}, {len(saved.get('timeline') or [])} event(s)")
    else:
        note = agent004.story_section(saved)
        told = {line.split(":")[0].strip(): line for line in note.splitlines() if line.startswith("  scene ")}
        if "NEVER draw a TIMELINE" not in note or "Hilbert" not in told.get("scene 6", "") or "scene 5" in told \
                or "Mémoire de Riemann" in told.get("scene 2", "") or "scene 2" not in told:
            problems.append(f"agent004's events, scene by scene: {note}")
    return report("7. script.json on disk carries the story, its order held; each scene its event", problems)


def case_spacing():
    problems = []
    xs = lambda dates: [e["x"] for e in agent010.simple_data("TIMELINE", {"events": [{"date": d, "label": "x"} for d in dates]})["events"]]
    gaps = [b - a for a, b in zip(xs(["-300", "1735", "1737", "1859"]), xs(["-300", "1735", "1737", "1859"])[1:])]
    if max(gaps) - min(gaps) > 1:
        problems.append(f"-300 to 1859: dates piled up ({gaps})")
    scaled = xs(["1900", "1950", "2000", "2026"])
    if abs((scaled[1] - scaled[0]) - (scaled[2] - scaled[1])) > 1 or scaled[3] - scaled[2] > scaled[1] - scaled[0]:
        problems.append(f"readable years no longer to scale ({scaled})")
    return report("8. the TIMELINE keeps its scale only when the dates stay readable", problems)


if __name__ == "__main__":
    results = [case_contract(), case_refused(), case_script_file(), case_spacing(), case_web_research(), case_ground(), case_drift(), case_agent001_run(), case_downstream(), case_wiring()]
    sys.exit(0 if all(results) else 1)
