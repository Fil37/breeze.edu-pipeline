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
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_story_mode.py
"""

import inspect
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app import web_research                                           # noqa: E402
from app.agent import agent001_conceptresearcher as agent001            # noqa: E402
from app.agent import agent002_curriculumsimplifier as agent002         # noqa: E402
from app.agent import agent003_scriptwriter as agent003                 # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent005_educationqa as agent005                  # noqa: E402

ARTICLE = ("La fonction zêta est une fonction.\n\n== Définition ==\nUne série.\n\n"
           "== Histoire ==\nEn 1859, Riemann publie son mémoire.\n\n== Applications ==\nLes nombres premiers.")
PAGE = {"title": "Hypothèse de Riemann", "url": "https://fr.wikipedia.org/wiki/Hypoth%C3%A8se_de_Riemann", "lang": "fr",
        "text": "En 1859, Riemann publie son mémoire. En 1737, Euler relie la série aux nombres premiers."}
TIMELINE = [{"when": "1737", "who": "Euler", "label": "Produit d'Euler", "event": "Euler relie la série aux premiers.",
             "source": PAGE["url"]},
            {"when": "1859", "who": "Riemann", "label": "Mémoire de Riemann", "event": "Riemann publie.", "source": PAGE["url"]},
            {"when": "1900", "who": "Hilbert", "label": "8e problème de Hilbert", "event": "Hilbert la liste.", "source": PAGE["url"]}]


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
    if research.get("timeline") != TIMELINE or research.get("novelty") != {"verdict": "new"}:
        problems.append(f"the grounded research: {research}")
    asked.clear()
    kept, dossier = agent001.ground(draft, None, False, gather=lambda *a, **k: {"queried_at": "t", "queries": [],
                                                                                 "pages": [], "error": None}, ask=ask)
    if kept is not draft or not dossier.get("error") or asked:
        problems.append("no live page: the draft should be kept and the error said, the LLM not asked")
    return report("2a. agent001.ground: rewritten from the live pages, the timeline in story mode", problems)


def case_agent001_run():
    problems = []
    saved, rows = {}, []
    answers = iter([json.dumps({"concept": "L'hypothèse de Riemann", "misconceptions": ["x"], "facts": [],
                                "sources": [{"title": "m", "url": "https://memoire.example"}],
                                "search_terms": ["Hypothèse de Riemann"]}),
                    json.dumps({"concept": "L'hypothèse de Riemann", "misconceptions": ["x"], "facts": [],
                                "sources": [{"title": PAGE["title"], "url": PAGE["url"]},
                                            {"title": "Zêta", "url": "https://fr.wikipedia.org/wiki/Zeta"}],
                                "timeline": TIMELINE * 4, "story_hook": {"text": "h", "source": PAGE["url"]}})])
    with tempfile.TemporaryDirectory() as folder:
        stubs = {"channel_dir": lambda c: folder, "load_json": lambda p: None, "past_topics": lambda c: [],
                 "llm_call": lambda prompt: next(answers), "save_json": lambda p, d: saved.update(d),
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
    if saved.get("format") != "story" or len(saved.get("timeline", [])) != 8:
        problems.append(f"research.json: format {saved.get('format')!r}, {len(saved.get('timeline', []))} timeline steps (8 at most)")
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
    research = {"concept": "Riemann", "format": "story", "timeline": TIMELINE, "story_hook": "h", "facts": []}
    with tempfile.TemporaryDirectory() as folder:
        stubs = {"channel_dir": lambda c: folder, "load_json": lambda p: research,
                 "llm_call": lambda prompt: asked.append(prompt) or '{"learning_outline": ["a", "b", "c", "d"], "aha_moment": "x"}',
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
    if not asked or "TELLS THE STORY" not in asked[0] or saved.get("format") != "story" or saved.get("timeline") != TIMELINE:
        problems.append(f"agent002 did not plan a story: {saved}")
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


if __name__ == "__main__":
    results = [case_web_research(), case_ground(), case_agent001_run(), case_downstream(), case_wiring()]
    sys.exit(0 if all(results) else 1)
