"""
Check the worked examples calculated before the script (app/compute_catalog.py) and each channel's way of telling
(app/channel_profiles.py), 2026-12-15, offline:
  1. the figures against known values (pi(x), li, Basel, the zeros of zeta, interest, a fall, a divider)
  2. a closed list: an unknown id, an input missing, out of bounds or of the wrong type is refused; nothing else is run
  3. a result is found in the narration in digits or in words, and its absence is said
  4. agent002 asks for examples and saves their results; agent003 is given them; agent004 draws them
  5. every channel of routes.json has its style at the three steps; the German one keeps its own rules only
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_compute_and_style.py
"""

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app import channel_profiles, compute_catalog as cc                 # noqa: E402
from app.agent import agent002_curriculumsimplifier as agent002         # noqa: E402
from app.agent import agent003_scriptwriter as agent003                 # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_values():
    data = lambda cid, **inputs: cc.compute(cid, inputs)["data"]
    near = [("pi(100)", len(cc.primes(100)), 25, 0), ("pi(10^6)", len(cc.primes(10 ** 6)), 78498, 0), ("li(10^6)", cc.li(1e6), 78627.549, 0.001),
            ("zeta(2)", cc.zeta(2 + 0j).real, 1.6449340668, 1e-9), ("zeta(1/2)", cc.zeta(0.5 + 0j).real, -1.4603545088, 1e-8),
            ("interest", data("compound_interest", capital=1000, rate=3, years=20)["final"], 1806.11, 0.01),
            ("+20 % -20 %", data("percentage_chain", start=100, up=20, down=20)["end"], 96, 0),
            ("fall", data("free_fall", height=20)["speed_m_s"], 19.81, 0.01),
            ("pendulum", data("pendulum", length=1)["period_s"], 2.006, 0.001),
            ("divider", data("voltage_divider", voltage=12, r1=1000, r2=2000)["out_V"], 8, 0),
            ("rc", data("rc_charge", voltage=5, resistance_kohm=10, capacitance_uf=100)["tau_ms"], 1000, 0)]
    near += [(f"zero {i}", t, true, 1e-4) for i, (t, true) in enumerate(zip(
        cc.zeros_on_line(10), (14.134725, 21.022040, 25.010858, 30.424876, 32.935062, 37.586178, 40.918719, 43.327073, 48.005151, 49.773832)), 1)]
    return report("1. the figures against known values", [f"{n}: {v}, not {t}" for n, v, t, eps in near if abs(v - t) > eps])


def case_closed():
    problems = []
    for cid, inputs in (("eval", {"code": "1"}), ("sieve", {}), ("sieve", {"n": 10 ** 9}), ("sieve", {"n": "100"}), ("sieve", {"n": 50.5}),
                        ("sieve", {"n": True}), ("sieve", {"n": float("nan")}), ("sieve", {"n": 50, "x": 1}), ("ohm_current", {"voltage": 9, "resistance": 0})):
        try:
            cc.compute(cid, inputs)
            problems.append(f"{cid} {inputs} accepted")
        except ValueError:
            pass
    for cid, (domains, _, bounds, _) in cc.CATALOG.items():            # every entry works at both ends of its bounds
        for end in (0, 1):
            result = cc.compute(cid, {k: b[end] for k, b in bounds.items()})
            if not result["say"] or not result["show"] or not result["values"] or len(json.dumps(result["data"])) > 2500:
                problems.append(f"{cid} at its {'highest' if end else 'lowest'}: {str(result)[:200]}")
    done, dropped = cc.resolve([{"beat": 1, "compute_id": "sieve", "inputs": {"n": 50}}, {"beat": 9, "compute_id": "sieve", "inputs": {"n": 50}},
                                "x", {"beat": 2, "compute_id": ["sieve"], "inputs": {}}], 3)
    if len(done) != 1 or len(dropped) != 3 or cc.resolve(None, 3) != ([], []):
        problems.append(f"resolve: {done}, {dropped}")
    return report("2. a closed list, bounded inputs, bad requests dropped", problems)


def case_said():
    problems = []
    words = {0: "zéro", 21: "vingt et un", 71: "soixante et onze", 80: "quatre-vingts", 91: "quatre-vingt-onze", 168: "cent soixante-huit",
             200: "deux cents", 1806: "mille huit cent six", 2000: "deux mille"}
    problems += [f"{n}: {cc.in_words(n)}" for n, w in words.items() if cc.in_words(n) != w]
    item = lambda cid, **inputs: [{"beat": 1, "result": cc.compute(cid, inputs)}]
    for computed, text, said in ((item("sieve", n=100), "Il en reste vingt-cinq.", True), (item("sieve", n=100), "Il en reste 25.", True),
                                 (item("sieve", n=100), "Il en reste 125.", False), (item("sieve", n=100), "Il en reste cent.", False),
                                 (item("basel_sum", terms=10), "On trouve un virgule cinquante-cinq, pas plus.", True),
                                 (item("basel_sum", terms=10), "On trouve 1,5498 !", True), (item("basel_sum", terms=10), "On trouve 1,64.", False),
                                 (item("compound_interest", capital=1000, rate=3, years=20), "Vous avez 1 806 euros.", True),
                                 (item("free_fall", height=20), "La chute dure deux secondes.", True)):
        if bool(cc.unsaid(computed, [text])) == said:
            problems.append(f"{text!r}: {'not ' if said else ''}found")
    return report("3. a result said in digits or in words", problems)


def case_agents():
    problems, asked, saved = [], [], {}
    answer = {"learning_outline": ["a", "b", "c"], "aha_moment": "x", "computed": [
        {"beat": 2, "compute_id": "sieve", "inputs": {"n": 100}, "result": "999"}, {"beat": 3, "compute_id": "invented", "inputs": {}}]}
    stubs = {"channel_dir": lambda c: "/nowhere", "load_json": lambda p: {"concept": "Les nombres premiers"},
             "llm_call": lambda p, model=None, difficult=False: asked.append(p) or json.dumps(answer), "save_json": lambda p, d: saved.update(d),
             "find_route": lambda r, c: {"target_age_band": "14-18", "domain": "math"}, "finish": lambda *a, **k: None}
    old = {k: getattr(agent002, k) for k in stubs}
    old_p = agent002.provenance.check_inputs, agent002.provenance.register_artifact
    try:
        for k, v in stubs.items():
            setattr(agent002, k, v)
        agent002.provenance.check_inputs = agent002.provenance.register_artifact = lambda *a: "run"
        agent002.run("breeze_(math)", {}, [])
    finally:
        for k, v in old.items():
            setattr(agent002, k, v)
        agent002.provenance.check_inputs, agent002.provenance.register_artifact = old_p
    if "WORKED EXAMPLES" not in asked[0] or "THIS CHANNEL'S STYLE" not in asked[0] or "ohm_current" in asked[0]:
        problems.append("agent002's prompt: no style, no examples, or another domain's")
    computed = saved.get("computed") or []
    if [c["compute_id"] for c in computed] != ["sieve"] or computed[0]["result"]["values"] != {"count": ["25"]}:
        problems.append(f"outline.json computed: {computed}")
    scenes = [{"scene_id": 1, "narration_text": "Il y en a beaucoup."}]
    if not any(p.startswith(agent003.UNSAID) for p in agent003.script_problems({"scenes": scenes}, "math", None, saved)[0]):
        problems.append("agent003: a result left unsaid is not asked again")
    if "already calculated" not in agent003.style_rules(saved, "math") or "already calculated" in agent003.style_rules({}, "math"):
        problems.append("agent003: the rules of the worked examples")
    asking = [{"scene_id": n, "narration_text": "Et ensuite ?" if n < 6 else "Voilà."} for n in range(1, 9)]
    if len(agent003.style_problems(asking)) != 1 or agent003.style_problems(asking[4:]) or not agent003.style_problems(
            [{"scene_id": 1, "narration_text": "En 2026, les sources rapportent une preuve."}]):
        problems.append("agent003: the questions' tic, or the talk about sources")
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "outline.json"), "w", encoding="utf-8") as f:
            json.dump(saved, f)
        script = {"scenes": [{"scene_id": n, "duration_sec": 40, "narration_text": "Jusqu'à cent, il en reste vingt-cinq en tout. " * 12} for n in (1, 2, 3)]}
        stubs = {"channel_dir": lambda c: folder, "llm_call": lambda p, model=None, difficult=False: json.dumps(script), "copy_edit": lambda a, *x: (a, "no edit"), "undrawable": lambda *a: [],
                 "find_route": lambda r, c: {"domain": "math"}, "feedback_section": lambda *a: ("", None), "finish": lambda *a, **k: None}
        old = {k: getattr(agent003, k) for k in stubs}
        old_p = agent003.provenance.check_inputs, agent003.provenance.register_artifact
        try:
            for k, v in stubs.items():
                setattr(agent003, k, v)
            agent003.provenance.check_inputs = agent003.provenance.register_artifact = lambda *a: "run"
            agent003.run("breeze_(math)", {}, [])
        finally:
            for k, v in old.items():
                setattr(agent003, k, v)
            agent003.provenance.check_inputs, agent003.provenance.register_artifact = old_p
        with open(os.path.join(folder, "script.json"), encoding="utf-8") as f:
            written = json.load(f)
    if "π(100) = 25" not in agent004.computed_section(written) or agent004.computed_section({"scenes": []}):
        problems.append(f"agent004's section from script.json: {agent004.computed_section(written)!r}")
    return report("4. asked by agent002, calculated, given to agent003 and agent004", problems)


def case_profiles():
    problems = []
    with open(os.path.join(ROOT, "app", "schemas", "routes.json"), encoding="utf-8") as f:
        domains = {r["domain"] for r in json.load(f)}
    for domain in domains:
        for step in ("plan", "script", "visual"):
            text = channel_profiles.section(domain, step)
            if not text or (channel_profiles.COMMON[step][0] in text) == (domain == "language"):
                problems.append(f"{domain}, {step}: {text[:80]!r}")
    if cc.prompt_section("language") or channel_profiles.section(None, "plan"):
        problems.append("calculations for the German channel, or a style for no channel")
    return report("5. every channel has its style at the three steps", problems)


if __name__ == "__main__":
    results = [case_values(), case_closed(), case_said(), case_agents(), case_profiles()]
    sys.exit(0 if all(results) else 1)
