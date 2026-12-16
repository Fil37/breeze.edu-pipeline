"""FACT_CHECK_VISIBLE (audit 2026-12-16, non-blocking): when the citation check (skill quote_check) did not run,
agent001 records fact_check_status="not_run" and keeps the facts as "unverified_facts" (with their citation) instead
of silently counting them as proven; the publish preview (page.research_proof) surfaces the status and the list.
Nothing is dropped and nothing is blocked. Offline: the network parts of web_research are stubbed."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app.agent import agent001_conceptresearcher as cr   # noqa: E402
from app.web import page as webpage                       # noqa: E402

DOSSIER = {"pages": [{"title": "A", "url": "https://ex.org/a", "text": "texte", "kind": "web"}],
           "queried_at": "2026-12-16T10:00:00"}


def run():
    problems = []
    cr.web_research.verify_sources = lambda sources, *a, **k: sources     # no network

    # 1) quote_check inactive -> status not_run, facts kept but listed as unverified, nothing dropped
    cr.skill_active = lambda s, *a, **k: False
    research = {"facts": [{"fact": "La lumière va vite", "source": "https://ex.org/a", "quote": "c'est rapide"}],
                "sources": [{"title": "A", "url": "https://ex.org/a"}]}
    kept, dropped = cr.stamp_sources(research, DOSSIER)
    lr = research.get("live_research", {})
    if lr.get("fact_check_status") != "not_run":
        problems.append(f"not_run status wrong: {lr.get('fact_check_status')}")
    if (kept, dropped) != (1, 0):
        problems.append(f"nothing must be dropped: kept/dropped={(kept, dropped)}")
    if len(research.get("unverified_facts") or []) != 1:
        problems.append("the unverified fact was not recorded")

    rp = webpage.research_proof(research)
    if rp.get("fact_check") != "not_run" or len(rp.get("unverified_facts") or []) != 1:
        problems.append(f"research_proof did not surface it: {rp.get('fact_check')}, {rp.get('unverified_facts')}")
    if rp["unverified_facts"][0].get("source") != "https://ex.org/a":
        problems.append("the citation (source) is not carried to the preview")

    # 2) quote_check active -> status ran, verify_facts runs, no unverified list
    cr.skill_active = lambda s, *a, **k: s == "quote_check"
    cr.web_research.verify_facts = lambda research, dossier: (2, 0)
    research2 = {"facts": [{"fact": "x"}], "sources": [{"title": "A", "url": "https://ex.org/a"}]}
    cr.stamp_sources(research2, DOSSIER)
    if research2["live_research"].get("fact_check_status") != "ran":
        problems.append("ran status wrong")
    if research2.get("unverified_facts"):
        problems.append("ran must not set unverified_facts")
    return problems


if __name__ == "__main__":
    probs = run()
    print(("FAIL" if probs else "PASS") + "  fact-check visible: status recorded and unverified facts surfaced"
          + "".join(f"\n      problem: {p}" for p in probs))
    sys.exit(1 if probs else 0)
