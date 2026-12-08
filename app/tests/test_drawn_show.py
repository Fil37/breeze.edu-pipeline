"""
The picture chosen with the words, on a drawn channel (the chalk trials of 2026-12-07: agent002 planned a chronology,
agent003 wrote a free idea of a picture, agent004 illustrated fixed words: 9 scenes of zeros in trial 1, 6 timelines
in trial 3 (the story rule put one in every scene of act 1), never a prime number; the pieces' 20 px ticks came out at
13 to 16 px once the piece shared its scene).
  1. show_problems: a scene with nothing to show, an unknown piece, values the piece refuses, a hook on a timeline,
     the same picture twice in a row, a piece in 4 scenes, 3 timelines are sent back; a varied script passes
  2. agent002 on a drawn channel asks for beats of things to see; not elsewhere
  3. agent003 on a drawn channel asks for "show" with the list, sends back a script without it, keeps it; a targeted
     revision keeps a new picture
  4. agent004: the script's picture is drawn (piece and values), the story rule on a drawn channel does not put a
     timeline in every scene, 3 timelines are sent back
  5. no text of a piece under MIN_TEXT (24), so that at 70 % it stays above the 17 px of agent010
Offline: every model call is a stub.

  .venv/bin/python app/tests/test_drawn_show.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
from app.pieces import DRAWN, show                                            # noqa: E402
from app.pieces.draw import MIN_TEXT                                          # noqa: E402
from app.agent import agent002_curriculumsimplifier as agent002               # noqa: E402
from app.agent import agent003_scriptwriter as agent003                       # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004               # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief                   # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def scene(sid, piece, state, sees="on voit la marche monter"):
    return {"scene_id": sid, "narration_text": "texte " * 20, "duration_sec": 12,
            "show": {"piece": piece, "state": state, "sees": sees}}


TL = {"events": [{"date": "1859", "label": "Riemann"}, {"date": "1896", "label": "Hadamard"}]}
VARIED = [scene(1, "PRIME_GRID", {"up_to": 100}), scene(2, "PRIME_COUNT", {"up_to": 1000, "compare": ["gauss"]}),
          scene(3, "TIMELINE", TL), scene(4, "ZETA_ZEROS", {"count": 3}), scene(5, "ZETA_ZEROS", {"count": 10}),
          scene(6, "ZETA_SUM", {"s": 2, "terms": 20}), scene(7, "TEX_FORMULA", {"latex": "\\zeta(s) = 0"}),
          scene(8, "PRIME_BLOCKS", {"block": 1000, "count": 8})]


def case_show_problems():
    problems = []
    if show.show_problems(VARIED, "math"):
        problems.append(f"a varied script sent back: {show.show_problems(VARIED, 'math')}")
    trial = [{"scene_id": i, "narration_text": "x", "key_visual_moment": "Deux silhouettes travaillent à deux tables"}
             for i in range(1, 4)]
    bad = {
        "nothing to show": (trial, "no \"show\""),
        "unknown piece": ([scene(1, "SILHOUETTES", {})], "not in the list"),
        "refused values": ([scene(1, "ZETA_ZEROS", {"count": 99})], "1 to 10"),
        "hook on a timeline": ([scene(1, "TIMELINE", TL), scene(2, "PRIME_GRID", {"up_to": 100})], "the hook"),
        "twice the same": ([scene(1, "PRIME_GRID", {"up_to": 100}), scene(2, "PRIME_GRID", {"up_to": 100})],
                           "same values"),
        "4 scenes of zeros": ([scene(i, "ZETA_ZEROS", {"count": i}) for i in range(1, 5)], "in 4 scenes"),
        "3 timelines": ([scene(1, "PRIME_GRID", {"up_to": 100})] + [scene(i, "TIMELINE", dict(TL, n=i)) for i in (2, 4, 6)]
                        + [scene(i, "ZETA_SUM", {"s": 2, "terms": 10 + i}) for i in (3, 5)], "TIMELINE in 3 scenes"),
        "a long formula": ([scene(2, "PRIME_GRID", {"up_to": 50}), scene(1, "TEX_FORMULA", {"latex": "x" * 120})],
                           "90 at most"),
        # trial 4 (2026-12-08): 3 scenes of a formula alone, the zeros 3 times with 10, 8, 8 zeros, a hook of nothing
        "two formulas alone": ([scene(1, "PRIME_GRID", {"up_to": 100}), scene(2, "TEX_FORMULA", {"latex": "a"}),
                                scene(3, "ZETA_SUM", {"s": 2, "terms": 20}), scene(4, "TEX_FORMULA", {"latex": "b"})],
                               "TEX_FORMULA in 2 scenes"),
        "the zeros with other numbers": ([scene(i, "ZETA_ZEROS", {"count": c}) for i, c in ((1, 10), (2, 8), (4, 9))]
                                         + [scene(3, "ZETA_SUM", {"s": 2, "terms": 20})], "whatever its numbers"),
        "a hook of a formula": ([scene(1, "TEX_FORMULA", {"latex": "a"}), scene(2, "PRIME_GRID", {"up_to": 100})],
                                "the hook"),
    }
    turns = [scene(1, "COMPLEX_PLANE", {"z": [1, 0], "operation": "powers", "w": [0, 1], "n": 4}),
             scene(2, "COMPLEX_PLANE", {"z": [2, 1], "operation": "multiply", "w": [0, 1]}),
             scene(3, "COMPLEX_PLANE", {"z": [1, 0], "operation": "roots", "n": 4}),
             scene(4, "COMPLEX_PLANE", {"z": [3, 2], "operation": "multiply", "w": [0, 2]}),
             scene(5, "COMPLEX_PLANE", {"z": [3, 4], "operation": "conjugate"})]
    if show.show_problems(turns, "math"):
        problems.append(f"the plane with other operations sent back as one picture: {show.show_problems(turns, 'math')}")
    for name, (scenes, want) in bad.items():
        found = show.show_problems(scenes, "math")
        if not any(want in f for f in found):
            problems.append(f"{name}: not sent back ({found})")
    menu = show.show_menu("math")
    if not all(name in menu for name in ("PRIME_GRID", "PRIME_COUNT", "ZETA_ZEROS", "COMPLEX_PLANE", "TIMELINE")):
        problems.append("the list misses a piece")
    if "FIELD_LINES" in menu or "MARKET" in menu:
        problems.append("the math list offers another channel's pieces")
    return report("1. a scene with nothing to show, wrong values, the same picture again are sent back", problems)


def stub(module, values):
    old = {k: getattr(module, k) for k in values}
    for k, v in values.items():
        setattr(module, k, v)
    return old


def case_outline():
    problems = []
    research = {"concept": "Riemann", "format": "story", "timeline": [], "story_hook": "h", "facts": []}
    for drawn in (True, False):
        asked = []
        old = stub(agent002, {"channel_dir": lambda c: "/nowhere", "load_json": lambda p: research,
                              "llm_call": lambda p: asked.append(p) or '{"learning_outline": ["a", "b", "c"], "aha_moment": "x"}',
                              "save_json": lambda p, d: None, "find_route": lambda r, c: {"target_age_band": "16+"},
                              "finish": lambda *a, **k: None, "drawn_channel": lambda c: drawn})
        old_p = agent002.provenance.check_inputs, agent002.provenance.register_artifact
        agent002.provenance.check_inputs, agent002.provenance.register_artifact = (lambda *a: "run"), (lambda *a: None)
        try:
            agent002.run("breeze_(math)", {}, [])
        finally:
            stub(agent002, old)
            agent002.provenance.check_inputs, agent002.provenance.register_artifact = old_p
        if drawn and "WHAT THE VIEWER WILL SEE" not in asked[0]:
            problems.append("a drawn channel's outline not asked for things to see")
        if not drawn and "DRAWN CHANNEL" in asked[0]:
            problems.append("another channel's outline asked for the drawn style")
        if "TELLS THE STORY" not in asked[0]:
            problems.append("the story prompt lost")
    return report("2. agent002: a drawn channel's beats are things to see", problems)


def run_agent003(answers, drawn=True):
    asked, saved, done = [], {}, {}
    replies = iter(answers)
    outline = {"learning_outline": ["a"], "aha_moment": "x"}
    old = stub(agent003, {"channel_dir": lambda c: "/nowhere", "load_json": lambda p: outline if p.endswith("outline.json") else None,
                          "llm_call": lambda p: asked.append(p) or json.dumps(next(replies)),
                          "save_json": lambda p, d: saved.update(d), "find_route": lambda r, c: {"domain": "math"},
                          "finish": lambda *a, **k: done.update(k), "drawn_channel": lambda c: drawn,
                          "copy_edit": lambda answer, *a: (answer, "skipped")})
    old_p = agent003.provenance.check_inputs, agent003.provenance.register_artifact
    agent003.provenance.check_inputs, agent003.provenance.register_artifact = (lambda *a: "run"), (lambda *a: None)
    try:
        agent003.run("breeze_(math)", {}, [])
    finally:
        stub(agent003, old)
        agent003.provenance.check_inputs, agent003.provenance.register_artifact = old_p
    return asked, saved, done


def words(n):
    return " ".join(["mot"] * n)


def case_script():
    problems = []
    plain = {"question": "Pourquoi ?", "scenes": [dict(s, narration_text=words(45)) for s in VARIED]}
    without = {"question": "Pourquoi ?", "scenes": [{k: v for k, v in s.items() if k != "show"} for s in plain["scenes"]]}
    asked, saved, done = run_agent003([without, plain])
    if len(asked) != 2 or "Every scene gets \"show\"" not in asked[0] or '"show": {"piece"' not in asked[0]:
        problems.append(f"the prompt does not ask for the pictures ({len(asked)} calls)")
    elif "no \"show\"" not in asked[1]:
        problems.append("a script without pictures not sent back with why")
    if [s.get("show", {}).get("piece") for s in saved.get("scenes", [])] != [s["show"]["piece"] for s in VARIED]:
        problems.append(f"the pictures not kept in script.json: {saved.get('scenes')}")
    if (done.get("data") or {}).get("pictures") != [s["show"]["piece"] for s in VARIED]:
        problems.append(f"the pictures not reported: {done.get('data')}")
    asked, saved, done = run_agent003([without, without], drawn=False)
    if any("Every scene gets" in a for a in asked) or len(asked) != 1:
        problems.append("another channel asked for pictures")
    previous = {"scenes": plain["scenes"], "plan": None, "question": "Pourquoi ?"}
    old = stub(agent003, {"llm_call": lambda p: json.dumps({"scenes": [dict(plain["scenes"][1], show={
        "piece": "PRIME_BLOCKS", "state": {"block": 100, "count": 5}, "sees": "les barres baissent"})]})})
    try:
        revised = agent003.targeted_script(previous, {"2"}, "", 3.1)
    finally:
        stub(agent003, old)
    if not revised or revised["scenes"][1]["show"]["piece"] != "PRIME_BLOCKS":
        problems.append("a targeted revision lost the new picture")
    return report("3. agent003: each scene's picture with its values, sent back when missing", problems)


def brief(sid, entities):
    return SceneVisualBrief.model_validate({
        "scene_id": sid, "text_overlay": {"title": "t"}, "connections": [], "entities": entities,
        "actions": [{"at": 0.5 + i, "action": "spawn", "target": e["id"], "cue": "x"} for i, e in enumerate(entities)]})


def case_storyboard():
    problems = []
    shows = {"1": ("PRIME_COUNT", {"up_to": 1000}), "2": ("TIMELINE", TL)}
    right = {"1": brief("1", [{"id": "p", "type": "PRIME_COUNT", "position": [0, 0, 0], "initial_state": {"up_to": 1000}}]),
             "2": brief("2", [{"id": "t", "type": "TIMELINE", "position": "CENTER",
                               "initial_state": {"events": [{"date": "1859", "label": "Riemann, 1859"}, {"date": "1896", "label": "H"}]}}])}
    if agent004.show_kept(["1", "2"], right, shows):
        problems.append(f"the script's pictures drawn, still sent back: {agent004.show_kept(['1', '2'], right, shows)}")
    wrong = {"1": brief("1", [{"id": "z", "type": "ZETA_ZEROS", "position": [0, 0, 0], "initial_state": {"count": 5}}]),
             "2": right["2"]}
    other = {"1": brief("1", [{"id": "p", "type": "PRIME_COUNT", "position": [0, 0, 0], "initial_state": {"up_to": 100}}]),
             "2": right["2"]}
    if not any("draw it" in e for e in agent004.show_kept(["1", "2"], wrong, shows)):
        problems.append("another piece than the script's not sent back")
    if not any("script's values" in e for e in agent004.show_kept(["1", "2"], other, shows)):
        problems.append("other values than the script's not sent back")
    script = {"format": "story", "timeline": [{"when": "1859", "event": "Riemann"}]}
    if "In every scene of act 1" not in agent004.story_section(script):
        problems.append("the story rule of the other channels changed")
    if "In every scene of act 1" in agent004.story_section(script, drawn=True) or "2 scenes at most" not in agent004.story_section(script, drawn=True):
        problems.append("a drawn channel still told to put a timeline in every scene of act 1")
    timelines = {str(i): brief(str(i), [{"id": "t", "type": "TIMELINE", "position": "CENTER", "initial_state": TL}]) for i in (1, 2, 3)}
    if not any("TIMELINE in 3 scenes" in e for e in agent004.piece_problems(list(timelines), timelines)):
        problems.append("3 timelines not sent back by agent004")
    return report("4. agent004 draws the script's picture; a story on a drawn channel is not 6 timelines", problems)


STATES = {"PRIME_GRID": {"up_to": 200}, "PRIME_COUNT": {"up_to": 1000, "compare": ["gauss", "li"]},
          "PRIME_BLOCKS": {"block": 1000, "count": 10}, "ZETA_ZEROS": {"count": 10, "trivial": True},
          "ZETA_SUM": {"s": 2, "terms": 20}, "COMPLEX_PLANE": {"z": [3, 2], "operation": "roots", "n": 5},
          "COMPLEX_PLANE powers": {"z": [1, 0], "operation": "powers", "w": [0.7071, 0.7071], "n": 8}}


def case_text_floor():
    problems = []
    for name, state in STATES.items():
        piece = DRAWN[name.split()[0]]
        drawn = piece.draw(state, *piece.size)
        found = []

        def walk(node):
            if isinstance(node, dict):
                if "s" in node and "size" in node:
                    found.append(node["size"])
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)
        walk(drawn)
        if not found:
            problems.append(f"{name}: no text found to measure")
        elif min(found) < MIN_TEXT:
            problems.append(f"{name}: a text at {min(found)} (under {MIN_TEXT})")
    from app.pieces.maths import complex_numbers, complex_problem
    turned = complex_numbers({"z": [1, 0], "operation": "powers", "w": [0, 1], "n": 4})["result"]
    if [complex(round(c.real, 9), round(c.imag, 9)) for c in turned] != [1j, -1, -1j, 1]:
        problems.append(f"1 times i again and again: {turned}")
    texts = json.dumps(DRAWN["COMPLEX_PLANE"].draw(STATES["COMPLEX_PLANE powers"], 1300, 660), ensure_ascii=False)
    if "1i" in texts.replace("0,7071i", ""):
        problems.append("« 1i » written for i (w² at 45°)")
    if complex_problem({"z": [1, 0], "operation": "powers", "w": [0, 3], "n": 4}) is None:
        problems.append("powers of a w of modulus 3 accepted (the points leave the drawing)")
    return report(f"5. no text of a piece under {MIN_TEXT}: still 17 px at 70 %; i to the powers 1, 2, 3, 4", problems)


if __name__ == "__main__":
    results = [case_show_problems(), case_outline(), case_script(), case_storyboard(), case_text_floor()]
    sys.exit(0 if all(results) else 1)
