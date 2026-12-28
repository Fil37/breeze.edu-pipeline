"""
What made the 19 revisions of the trials of 2026-12-27, one case for each type of cause. No LLM, no network.
    python app/tests/test_true_drawings.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import series  # noqa: E402
from app.agent import agent003_scriptwriter as writer  # noqa: E402
from app.pieces import DRAWN, figures, general, placed, show  # noqa: E402
from app.pieces.draw import fr  # noqa: E402


def report(name, problems):
    print(("PASS" if not problems else "FAIL") + f"  {name}")
    for problem in problems:
        print(f"      problem: {problem}")
    return not problems


def scene(n, piece, state, *told):
    return placed.join_told({"scene_id": str(n), "duration_sec": 12, "narration_text": "", "show": {"piece": piece, "state": state}, "told": [{"step": k, "say": s} for k, s in told]})


SOUND = {"kind": "uniform", "v0": [340, 0], "time": 3}
EXAMPLES = {
    "BAR_CHART": {"bars": [{"label": "Départ", "value": 20}, {"label": "Plus tard", "value": 25}], "unit": "€"}, "PIE_CHART": {"slices": [{"label": "Loyer", "value": 30}, {"label": "Reste", "value": 70}], "unit": "€"},
    "SPEED_RACE": {"distance": 1, "distance_unit": "km", "runners": [{"label": "Lumière", "speed": 300000, "unit": "km/s", "icon": "zap"}, {"label": "Son", "speed": 340, "unit": "m/s", "icon": "bell"}]},
    "KINEMATICS": SOUND, "COLLISION": {"m1": 2, "v1": 5, "m2": 3, "v2": -2, "type": "elastic"}, "FREE_BODY": {"mass": 2, "forces": [{"name": "Poids", "symbol": "P", "x": 0, "y": -19.6}]},
    "POPULATION": {"total": 100, "unit": "personnes", "groups": [{"id": "a", "label": "Malades", "count": 10, "color": "#DC2626"}], "rest": "Bien portants"},
    "FRACTION_BAR": {"total": 4, "parts": [{"n": 1, "label": "Mangée"}]}, "TREE": {"root": "Lancer", "branches": [{"label": "Pile", "p": 0.5}, {"label": "Face", "p": 0.5}]},
    "EQUATION_STEPS": {"steps": ["2x + 3 = 11", "2x = 8", "x = 4"]}, "TIDES": {}, "WAVE": {"mode": "rope", "kind": "pulse"}, "UNIT_CONVERTER": {"value": 2.5, "from": "km", "to": "m"},
    "GAME_MATRIX": {"players": ["A", "B"], "strategies": [["Bas", "Haut"], ["Bas", "Haut"]], "payoffs": [[[3, 3], [5, 1]], [[1, 5], [4, 4]]]}}


def case_steps():
    problems = [f"{name}: no example" for name in general.STEPS if name not in EXAMPLES]
    for name, state in EXAMPLES.items():
        given = {"scene_id": "1", "narration_text": " ".join(f"mot{i}" for i in range(30)), "duration_sec": 12, "show": {"piece": name, "state": {**state, "upto": 1}}}
        steps = placed.steps_of({**given, "show": {"piece": name, "state": state}})
        if not steps or len(placed.steps_of(given)) != 1 or show.undrawable([given], "physics_math" if name in show.INSTRUMENTS["physics_math"] else "math" if name in show.INSTRUMENTS["math"] else "economics"):
            problems.append(f"{name}: {steps}, {show.undrawable([given], 'economics')}")
            continue
        made = placed.brief(given, {"title": "Un titre"}, [0], steps).model_dump(mode="json")
        if "upto" in made["entities"][0]["initial_state"] or len(made["actions"]) != 1:
            problems.append(f"{name}: {made['entities']} {made['actions']}")
    played = placed.brief({**scene(1, "KINEMATICS", SOUND, (1, "Le son part."), (2, "Il avance."), (3, "Voici sa vitesse."))}, {}, [0, 3, 5], ["a", "b", "c"]).model_dump(mode="json")["actions"]
    if [a["state"] for a in played] != [{"go": True}, {"strobe": True}, {"vectors": True}]:
        problems.append(f"the ball's own actions: {played}")
    if not any("1 020 m" in s for s in placed.steps_of(scene(1, "KINEMATICS", SOUND))):
        problems.append(f"340 m/s over 3 s: {placed.steps_of(scene(1, 'KINEMATICS', SOUND))}")
    false = scene(1, "KINEMATICS", {"kind": "uniform", "v0": [3.4, 0]}, (1, "Le son parcourt 500 mètres par seconde."))
    if not figures.not_drawn(false, [false]):
        problems.append("a speed the drawing does not show goes through")
    return report("1. the engine's drawings are told step by step, with their figures", problems)


def case_second_chance():
    """r26: a drawing refused for one beat, or for its example, stays for the video; refused twice, it leaves."""
    problems, once = [], set()
    pairs = [("PAIRS", "une personne contre 22"), ("PAIRS", "toutes les paires"), ("SUMMARY_FLOW", "fin")]
    first = series.Stuck("x", {"PAIRS": 0}, beats=[1])
    most, rules, back = series.second_chance(first, pairs, once)
    if most or back != {pairs[0]} or "beat 1 " not in rules[0]:
        problems.append(f"one beat refused: {most} {rules} {back}")
    if series.second_chance(first, pairs, once)[0] != {"PAIRS": 0}:
        problems.append("refused twice, it should leave")
    most, rules, back = series.second_chance(series.Stuck("x", {"BASKET": 0}, limits=["BASKET"]), [("BASKET", "a"), ("BASKET", "b")], set())
    if most or back or "change the EXAMPLE" not in rules[0] or "60" not in series.docs_for("economics", ["BASKET"]):
        problems.append(f"values out of the limits: {most} {rules}, {series.docs_for('economics', ['BASKET'])[:300]}")
    from app.pieces.draw import limits_of
    if limits_of(DRAWN["PAIRS"]) == "" or '"rate" 0.1 to 60' not in limits_of(DRAWN["BASKET"]) or "limits:" not in show.docs_of("math", ["PAIRS"]):
        problems.append(f"limits not told: {limits_of(DRAWN['BASKET'])}")
    race = " ".join(placed.steps_of(scene(1, "SPEED_RACE", EXAMPLES["SPEED_RACE"])))
    if "µs" in race or "3,3 millionièmes de seconde" not in race or "environ 880" not in race:
        problems.append(f"a beginner's units: {race}")
    if figures.measure(3.3, "millionièmes") != figures.measure(3.3, "microsecondes") or [v for v, _ in figures.said("trois virgule trois millionièmes de seconde")] != [3.3]:
        problems.append("a millionth of a second and a microsecond are the same")
    light = lambda say: scene(1, "SPEED_RACE", EXAMPLES["SPEED_RACE"], (2, say))      # noqa: E731
    for say, wrong in (("La lumière met 3,3 microsecondes.", False), ("La lumière met trois virgule trois millionièmes de seconde.", False), ("La lumière met 8 millionièmes de seconde.", True)):
        if bool(figures.not_drawn(light(say), [light(say)])) is not wrong:
            problems.append(f"{say}: {figures.not_drawn(light(say), [light(say)])}")
    deep = " ".join(placed.steps_of(scene(1, "DEPTH_PRESSURE", {"depths": [0, 2, 10]})))
    if "1 bar" not in deep or "1,2 bar" not in deep or "2 bars" not in deep or "1,21" in deep or "1,03" not in " ".join(placed.steps_of(scene(1, "DEPTH_PRESSURE", {"depths": [0, 0.2]}))):
        problems.append(f"the pressures as EARDRUM writes them: {deep}")
    close = {"parts": [{"picture": "lamp", "label": "a"}, {"picture": "clock", "label": "b"}]}
    if not DRAWN["SUMMARY_FLOW"].problem({**close, "sentence": "Pourquoi le solde trompe ?"}) or DRAWN["SUMMARY_FLOW"].problem({**close, "sentence": "Le solde ne dit pas ce qu'il achète."}):
        problems.append("a video closes on its answer, not on a question")
    basket = " ".join(placed.steps_of(scene(1, "BASKET", {"money": 10, "price": 1, "rate": 10, "item": "chocolats", "years": [0, 1]})))
    if "1,1 €" not in basket and "1,10 €" not in basket or "9,1 chocolats" not in basket or "5 paniers" not in " ".join(placed.steps_of(scene(1, "BASKET", {"money": 100, "price": 10, "rate": 7.2, "item": "paniers", "years": [0, 10]}))):
        problems.append(f"+ 10 % on 1 € is 1,10 €: {basket}")
    if "ball" not in placed.steps_of(scene(1, "DEPTH_PRESSURE", {"depths": [0, 2]}))[0] or len(placed.steps_of(scene(1, "DEPTH_PRESSURE", {"depths": [0, 2]}))) != 3:
        problems.append("the ball is there with the water")
    end = {"parts": [{"picture": "wave", "label": "tension alternative"}, {"picture": "symbol", "symbol": "325 V", "label": "tension lissée"}], "sentence": "Le condensateur comble les creux"}
    held = {"parts": [end["parts"][0], {"picture": "capacitor", "label": "condensateur"}], "sentence": end["sentence"]}
    drawn = [scene(1, "SMOOTHING", {"voltage": 325, "load": 100, "c": [100, 1000]})]
    if not any("condensateur" in w for w in show.closing_problems(end, drawn, "electronics")) or show.closing_problems(held, drawn, "electronics") or DRAWN["SUMMARY_FLOW"].problem(held):
        problems.append(f"what the last sentence names is drawn: {show.closing_problems(end, drawn, 'electronics')} {show.closing_problems(held, drawn, 'electronics')}")
    crowd = [{"groups": [{"label": "Prêts à payer 1 €", "count": 50}]}, {"groups": [{"label": "Prêts à payer 3 €", "count": 25}, {"label": "Renoncent à 3 €", "count": 25}]}]
    for line, right in (([7, 0.1], False), ([5, 0.08], True)):
        if bool(series.other_buyers(["POPULATION", "POPULATION", "MARKET"], [*crowd, {"demand": line, "fixed": 10}])) is right:
            problems.append(f"the same buyers on the line {line}: {series.other_buyers(['POPULATION', 'POPULATION', 'MARKET'], [*crowd, {'demand': line, 'fixed': 10}])}")
    said = ["Ce chargeur rend le courant continu.", "Comment fait-il ?", "Ici, une source alterne entre plus 5 et moins 5 volts.", "Quatre diodes la relient à une lampe.", "La tension trace une bosse."]
    opening = {**scene(1, "RECTIFIER", {"voltage": 5}), "narration_text": " ".join(said), "film": {"shots": ["a charging brick in a wall outlet", "a phone lighting up"], "over": " ".join(said[:4])}}
    if show.film_fitted(opening)["film"] != {"shots": ["a charging brick in a wall outlet"], "over": " ".join(said[:2])}:
        problems.append(f"the film stops where the drawing starts: {show.film_fitted(opening)['film']}")
    late = {**opening, "narration_text": " ".join([said[0], said[3], said[4]]), "film": {**opening["film"], "over": " ".join([said[0], said[3]])}}
    if show.film_fitted(late)["film"]["over"] != said[0]:
        problems.append(f"no diode over a film: {show.film_fitted(late)['film']}")
    if not show.closing_problems({"parts": [{"picture": "symbol", "symbol": "5 V", "label": "courant continu"}, {"picture": "wave", "label": "a"}]}, [scene(1, "RECTIFIER", {"voltage": 5})], "electronics"):
        problems.append("5 V is not a current")
    import test_drawn_pieces
    wrong = {k: v for k, v in show.HOLDS.items() if len(placed.steps_of({"scene_id": "1", "narration_text": "a", "duration_sec": 9, "show": {"piece": k, "state": test_drawn_pieces.EXAMPLES[k]}}) or []) != v}
    if wrong or not series.small_parts({"parts": [{"shows": ["RECTIFIER"]}, {"shows": ["SMOOTHING", "SUMMARY_FLOW"]}]})[0].startswith("part 1") or series.small_parts({"parts": [{"shows": ["RECTIFIER", "SMOOTHING", "SUMMARY_FLOW"]}]}):
        problems.append(f"a part too small for one minute, seen while the subject is cut: {wrong}")
    race = {"distance": 1, "distance_unit": "km", "runners": [{"label": "Lumière", "speed": 300000, "unit": "km/s", "icon": "zap"}, {"label": "Son", "speed": 340, "unit": "m/s", "icon": "bell"}]}
    bars = {"bars": [{"label": "Son", "value": 340}, {"label": "Lumière", "value": 300000000}], "what": "m/s", "sentence": "Un million de fois plus rapide"}
    of = lambda n, piece, state, **more: {"scene_id": n, "narration_text": "a", "show": {"piece": piece, "state": state, **more}}      # noqa: E731
    from app.pieces import story
    if not story.magnitude_problem(bars) or story.magnitude_problem({**bars, "sentence": "Environ 880 000 fois plus rapide"}):
        problems.append("a sentence that is not the ratio of its bars")
    if len(show.compared_twice([of(1, "SPEED_RACE", race), of(2, "MAGNITUDE_BARS", bars)])) != 1 or show.compared_twice([of(1, "SPEED_RACE", race), of(2, "SPEED_RACE", race)]):
        problems.append("the same two figures compared by two drawings")
    if not show.two_ratios("presque un million de fois plus vite", "environ 880 000 fois plus rapide") or show.two_ratios("880 000 fois plus vite", "environ 880 000 fois plus rapide"):
        problems.append("one comparison, two answers")
    late = placed.join_told({**of(3, "SPEED_RACE", race, seen=1), "told": [{"step": 2, "say": "Partez."}, {"step": 3, "say": "La lumière gagne."}]})
    if [t["step"] for t in late["told"]] != [1, 2] or placed.untold(late) or [t["step"] for t in placed.join_told(late)["told"]] != [1, 2]:
        problems.append(f"steps numbered as in the whole drawing: {late['told']}")
    asked = {"series": {"question": "Pourquoi voit-on l'éclair avant d'entendre le tonnerre ?"}}
    opens = lambda say: series.opening_problems([{"scene_id": 1, "told": [{"step": 1, "say": say}]}], asked)      # noqa: E731
    if not opens("Les spires du ressort se resserrent.") or opens("Le tonnerre est une onde, comme sur ce ressort."):
        problems.append("a first sentence far from the question")
    # every drawing that comes back from scene to scene goes through the plan itself, not only through its own drawing
    end = {"parts": [{"picture": "symbol", "symbol": "a", "label": "b"}, {"picture": "symbol", "symbol": "c", "label": "d"}], "sentence": "Voilà"}
    for domain in ("electronics", "physics_math", "math", "economics"):
        for piece in [p for p in show.STAGES if p in show.ready_names(domain)]:
            whole = test_drawn_pieces.EXAMPLES[piece]
            for given in ([whole] * 3, [{**whole, **s} for s in show.STAGES[piece]][:3]):
                made = {"question": "?", "pictures": [piece] * len(given) + ["SUMMARY_FLOW"], "learning_outline": [f"b{n}" for n in range(len(given) + 1)]}
                try:
                    series.settle(made, domain, lambda p, given=given: json.loads(json.dumps({"drawings": [{"state": s} for s in [*given, end]]})), {"question": "?", "idea": "i"})
                except ValueError:                 # refused with its reason: not a crash
                    continue
                except Exception as exc:  # noqa: BLE001
                    problems.append(f"{piece} crashes the plan: {type(exc).__name__} {exc}")
    light = {"question": "?", "pictures": ["LIGHT_LIMIT"] * 3 + ["SUMMARY_FLOW"], "learning_outline": list("abcd")}
    series.settle(light, "physics_math", lambda p: json.loads(json.dumps({"drawings": [{"state": s} for s in ({"kind": "pushes", "upto": 2}, {"kind": "pushes"}, {"kind": "cost"},
        {"parts": [{"picture": "symbol", "symbol": "98,6 %", "label": "cinq poussées"}, {"picture": "symbol", "symbol": "100 %", "label": "jamais"}], "sentence": "Jamais 100 %"})]})), {"question": "?", "idea": "i"})
    if [d["state"].get("upto", d["state"].get("kind")) for d in light["drawings"][:3]] not in ([2, 5, 4], [2, 5, "cost"]) or series.too_thin(light) and "LIGHT_LIMIT" not in series.too_thin(light):
        problems.append(f"the speed of light, its two kinds: {[d['state'] for d in light['drawings']]}")
    print("--- light:", series.too_thin(light) or "one minute", [len(d["steps"]) for d in light["drawings"]])
    runners = lambda slow, unit="km/s": {"distance": 1, "distance_unit": "km", "runners": [{"label": "Électron", "speed": slow, "unit": unit}, {"label": "Lumière", "speed": 300000, "unit": "km/s"}]}      # noqa: E731
    if not show.half_empty("SPEED_RACE", runners(0.1, "mm/s")) or show.half_empty("SPEED_RACE", runners(5, "km/h")) or show.half_empty("SPEED_RACE", runners(0)) or not series.shifted(runners(0), runners(0.1)) or series.shifted(runners(11), runners(12)):
        problems.append("an electron at rest given the smallest speed allowed")
    # a question on a difference: the same test on both, said to the plan, the outline, the writer and the review; the end without arrows nor unknown letters (2026-12-27)
    lesson = {"subject": "s", "part": 1, "of": 1, "question": "Quelle différence entre électricité et magnétisme ?", "idea": "i", "example": "e"}
    for name, text in (("outline", series.outline_note({"series": lesson}, {"TWO_FIELDS": "x"})), ("script", series.script_rules({"series": lesson}))):
        if "THE SAME test on both" not in text or "THE SAME test on both" in (series.outline_note({"series": {**lesson, "question": "Pourquoi ?"}}, {}) + series.script_rules({"series": {**lesson, "question": "Pourquoi ?"}})):
            problems.append(f"{name}: the comparison's rule missing, or given to another question")
    if "a comparison that is not one" not in series.qa_note({"series": lesson}):
        problems.append("the review does not look at the comparison")
    fields = {"question": lesson["question"], "pictures": ["TWO_FIELDS"] * 3 + ["SUMMARY_FLOW"], "learning_outline": list("abcd")}
    series.settle(fields, "physics_math", lambda p: json.loads(json.dumps({"drawings": [{"state": s} for s in ({"kind": "rest", "upto": 2}, {"kind": "rest"}, {"kind": "thrown"},
        {"parts": [{"picture": "symbol", "symbol": "+", "label": "électrique : elle part"}, {"picture": "symbol", "symbol": "−", "label": "magnétique : rien"}], "sentence": "L'un pousse toujours"})]})), lesson)
    if not all(p.get("apart") for p in fields["drawings"][-1]["state"].get("parts") or [{}]):
        problems.append("a comparison closed on a chain of arrows")
    if not any("never showed" in w for w in show.closing_problems({"parts": [{"picture": "symbol", "symbol": "B", "label": "dévie"}]}, [of(1, "TWO_FIELDS", {"kind": "thrown"})], "physics_math")):
        problems.append("a letter nobody explained closes the video")
    names = lambda *p: {"pictures": list(p), "learning_outline": [f"b{n}" for n in range(len(p))]}      # noqa: E731
    chips = show.ready_names("electronics")          # what the part 3 of the processor stopped or lost its viewer on: seen by the plan (2026-12-27)
    for wanted, plan in (("opens the video on", ("TEXT_BITS", "LAMPS", "BIT_VALUES", "SUMMARY_FLOW")), ("takes one for the other", ("CODE_RUN", "TEXT_BITS", "CODE_RUN", "SUMMARY_FLOW")),
                         ("for the last beat only", ("CODE_RUN", "SUMMARY_FLOW", "CODE_RUN", "SUMMARY_FLOW")), ("once in the video", ("TRANSISTOR_SWITCH", "TRANSISTOR_SWITCH", "LAMPS", "SUMMARY_FLOW"))):
        if not any(wanted in w for w in series.outline_problems(names(*plan), chips)):
            problems.append(f"the plan passes: {plan}")
    line = names("CODE_RUN", "CODE_RUN", "CODE_RUN", "CODE_RUN", "SUMMARY_FLOW")
    if series.outline_problems(line, chips):
        problems.append(f"a program from its line to its result refused: {series.outline_problems(line, chips)}")
    series.settle({**line, "question": "?"}, "electronics", lambda p: json.loads(json.dumps({"drawings": [{"state": {"kind": k, "a": 2, "b": 3}} for k in ("translate", "board", "bits", "run")] + [{"state": {"parts": [{"picture": "symbol", "symbol": "2 + 3", "label": "la ligne"}, {"picture": "symbol", "symbol": "5", "label": "le résultat"}], "sentence": "Un ordre après l'autre"}}]})), {"question": "?", "idea": "i"})
    for said, bad in (("Le deux va dans la case un.", True), ("Le deux va dans le tiroir un.", False)):
        if any("tiroir" in w and "holds a 0 or a 1" in w for w in show.series_problems([{**of(1, "CODE_RUN", {"kind": "run"}), "narration_text": said}], {})) != bad:
            problems.append(f"« case » with two meanings: {said}")
    for said, bad in (("Le premier ordre place 2 dans le tiroir 1.", True), ("Le processeur ne comprend pas ce texte. Un programme le traduit. Un tiroir garde un seul nombre.", False)):      # « place » is a verb: it passed for « une petite place »
        if any("not understood without" in w for w in show.series_problems([{**of(1, "CODE_RUN", {"kind": "translate"}), "narration_text": said}], {})) != bad:
            problems.append(f"the drawer explained: {said}")
    # the scenes the user liked come back word for word, with their drawing; the others are written again
    liked = {"piece": "CODE_RUN", "state": {"kind": "run", "a": 2, "b": 3}, "told": [{"step": 1, "say": "Les tiroirs sont vides."}, {"step": 2, "say": "Le 5 remplace le 2."}]}
    made = {"series": {"kept": [liked]}, "drawings": [{"piece": "CODE_RUN", "state": {"kind": k, "a": 2, "b": 3}, "steps": []} for k in ("translate", "run")]}
    back = series.impose({"scenes": [{"scene_id": n, "told": [{"step": 1, "say": "Autre."}]} for n in (1, 2)]}, made)["scenes"]
    if [s["narration_text"] for s in back] != ["Autre. Le processeur ne comprend pas ce texte.", "Les tiroirs sont vides. Le 5 remplace le 2."]:
        problems.append(f"a scene kept: {[s['narration_text'] for s in back]}")
    if series.impose({"scenes": [{"scene_id": 1, "told": [{"step": 1, "say": "On tape. Le processeur ne comprend pas ce texte."}]}]}, {"drawings": made["drawings"][:1]})["scenes"][0]["narration_text"].count("comprend") != 1:
        problems.append("a sentence of the drawing said twice")
    # a drawing outside electronics also says what the voice must say, and what it may not (« la borne positive », a field that « s'écoule », 2026-12-27)
    for text, wanted in (("Le champ électrique s'écoule de la borne positive.", 3), ("Le champ électrique de cette charge pousse les autres charges.", 0)):
        told = show.series_problems([{"scene_id": 1, "narration_text": text, "show": {"piece": "FIELD_SOURCES", "state": {"kind": "charge"}}}], {})
        if sum("not understood without" in w or "« borne »" in w or "nothing flows" in w for w in told) != wanted:
            problems.append(f"« {text} »: {told}")
    from app.pieces import physics
    ends = [line[0][0] for line in physics.field_lines({"charges": [{"q": 1, "x": -2, "y": 0}, {"q": -1, "x": 2, "y": 0}]})]
    if not any(x > 2.5 for x in ends):
        problems.append("no field line reaches the − charge from its far side")
    named = lambda label: show.closing_problems({"parts": [{"picture": "chip", "label": label}]}, [of(1, "CODE_RUN", {"kind": "run"})], "electronics")      # noqa: E731
    if not any("drawn as a processor" in w for w in named("code machine")) or named("processeur"):
        problems.append("a processor closed under another name")
    # the question on the first image, never after the explanation (part 3 of the processor, 2026-12-27)
    q, says = "Comment le processeur lit un programme ?", ["On tape une ligne.", "Un programme la traduit.", "Ordre deux.", "Ordre trois."]
    asks = "Comment est-ce que le processeur lit un programme ?"
    for given, first in ((says, f"{says[0]} {asks}"), ([*says[:3], f"{says[3]} {q}"], f"{says[0]} {asks}"), ([says[0], f"{says[1]} {q}", *says[2:]], says[0])):
        opening = {"scene_id": 1, "show": {"piece": "CODE_RUN", "state": {}}, "told": [{"step": n, "say": t} for n, t in enumerate(given, 1)]}
        series.question_first(opening, q)
        if opening["told"][0]["say"] != first or " ".join(t["say"] for t in opening["told"]).count("?") != 1:
            problems.append(f"the question's place: {opening['told']}")
    ready = show.ready_names("physics_math")
    if not any("comes between" in w for w in series.outline_problems(names("TWO_FIELDS", "TWO_FIELDS", "VECTOR_FIELD", "TWO_FIELDS"), ready, part=lesson)) or series.outline_problems(names(*["TWO_FIELDS"] * 4), ready, part=lesson)\
            or series.outline_problems(names("TWO_FIELDS", "TWO_FIELDS", "FIELD_LINES", "TWO_FIELDS"), ready, part={"question": "Pourquoi ?"}) or series.small_parts({"parts": [{"shows": ["TWO_FIELDS"]}]}):
        problems.append("a drawing between the two halves of a comparison, or three tests said too little")
    table = {"question": lesson["question"], "pictures": ["TWO_FIELDS"] * 4, "learning_outline": list("abcd")}
    series.settle(table, "physics_math", lambda p: json.loads(json.dumps({"drawings": [{"state": s} for s in ({"kind": "rest", "upto": 2}, {"kind": "rest"}, {"kind": "thrown"}, {"kind": "recap"})]})), lesson)
    if series.too_thin(table):      # one more drawing asked for would come between the two halves again
        problems.append(series.too_thin(table))
    print("--- fields:", series.too_thin(table) or "one minute", [(d["piece"], d["state"], len(d["steps"])) for d in table["drawings"]])
    for part, why in (({"picture": "bars", "label": "énergie infinie"}, "bars that end"), ({"picture": "symbol", "symbol": "+E", "label": "poussées"}, "never wrote")):
        if not any(why in w for w in show.closing_problems({"parts": [part]}, [of(1, "LIGHT_LIMIT", {"kind": "cost"})], "physics_math")):
            problems.append(f"closing: {part} let through")
    if not any("drawn growing" in w for w in show.closing_problems({"parts": [{"picture": "bars", "label": "Gains décroissants"}]}, [of(1, "LIGHT_LIMIT", {"kind": "cost"})], "physics_math")):
        problems.append("growing bars over a decrease")
    small = {"subject": "s", "parts": [{"question": "q", "idea": "une lampe varie", "example": "e", "new_words": [], "shows": ["RECTIFIER"]}]}
    tries = []
    if series.plan({"imposed_topic": "x"}, "16", "electronics", ask=lambda p: tries.append(p) or small, strays=lambda state: False) != small or not any("too little to show" in t for t in tries):
        problems.append("a part too small is not asked again, or is refused as off the subject")
    plan_of = lambda *steps: {"series": {"part": 1}, "drawings": [{"piece": "A", "steps": ["x"] * n} for n in steps]}      # noqa: E731
    if not series.too_thin(plan_of(1, 4, 3)) or series.too_thin(plan_of(2, 4, 4, 4)):
        problems.append(f"one minute asks for 14 steps: {series.too_thin(plan_of(1, 4, 3))}")
    told = lambda *n: [{"scene_id": k, "narration_text": " ".join(["mot"] * w), "told": [{}] * s} for k, (w, s) in enumerate(n, 1)]      # noqa: E731
    plan_ = plan_of(2, 4, 4, 4)
    short = series.length_problems(told((30, 2), (40, 4), (68, 4), (60, 4)), plan_)
    if len(short) != 3 or not short[1].startswith("scene 2: 40 words") or series.length_problems(told((35, 2), (60, 4), (62, 4), (60, 4)), plan_) or series.length_problems(told((9, 1)), {}):
        problems.append(f"under one minute: {short}")
    if series.second_chance(series.Stuck("bent", {"PWM_LIGHT": 0}), [("PWM_LIGHT", "a")], set())[0] != {"PWM_LIGHT": 0}:
        problems.append("a true value bent: it leaves at once")
    plan = {"question": "?", "pictures": ["PWM_LIGHT", "RECTIFIER", "SMOOTHING"], "learning_outline": ["a", "b", "c"]}
    try:
        series.settle(plan, "electronics", lambda p: {"drawings": [{"beat": 1, "impossible": "non"}, {"beat": 2, "state": {}}, {"beat": 3, "state": {}}]})
        problems.append("impossible, and accepted")
    except series.Stuck as exc:
        if exc.beats != (1,):
            problems.append(f"the beat refused: {exc.beats}")
    bars = lambda *v: [{"scene_id": 1, "show": {"piece": "BAR_CHART", "state": {"bars": [{"label": f"b{k}", "value": x} for k, x in enumerate(v)]}}}]      # noqa: E731
    table = lambda *r: [{"scene_id": 1, "show": {"piece": "TABLE", "state": {"columns": ["Budget", "Prix"], "rows": [list(x) for x in r]}}}]      # noqa: E731
    for scenes, right in ((bars(1, 2, 100, 50), False), (bars(1, 100), True), (bars(20, 25), True), (table(("100 €", "1 €")), False), (table(("100 €", "1 €"), ("100 €", "2 €")), True)):
        if bool(show.undrawable(scenes, "economics")) is right:
            problems.append(f"{scenes}: {show.undrawable(scenes, 'economics')}")
    return report("1b. a refusal for one beat or one example does not forbid the drawing", problems)


def case_true_values():
    problems = [f"{piece} {state}: {why}" for piece, state in (("SMOOTHING", {"voltage": 325, "load": 1000, "c": [100]}), ("CHANCE", {"good": 507, "total": 1000}), ("EARDRUM", {"depth": 30}),
                                                               ("VOLTAGE_DIVIDER", {"voltage": 230}), ("MARKET", {"demand": [120, 10], "fixed": 10, "fixed_after": 1})) if (why := DRAWN[piece].problem(state))]
    if general.problem("KINEMATICS", SOUND) or not general.problem("KINEMATICS", {"kind": "projectile", "v0": [5000, 10]}):
        problems.append("the speed of sound, a ball at 5 km/s")
    if series.shifted({"v0": [340, 0], "voltage": 325}, {"v0": [3.4, 0], "voltage": 12}) != [(340.0, 3.4)] or series.shifted({"c": [1000]}, {"c": [100]}):
        problems.append("340 become 3.4 is a false figure, 1000 become 100 another example")
    plan = lambda: {"question": "?", "pictures": ["PWM_LIGHT", "RECTIFIER", "SMOOTHING"], "learning_outline": ["a", "b", "c"]}      # noqa: E731
    rest = [{"beat": 2, "state": {"voltage": 12}}, {"beat": 3, "state": {"c": [100]}}]
    answers = iter([{"drawings": [{"beat": 1, "state": {"voltage": 125, "duty": [20, 50]}}, *rest]}, {"drawings": [{"beat": 1, "state": {"voltage": 12.5, "duty": [20, 50]}}, *rest]}])
    for ask, name in ((lambda p: next(answers), "PWM_LIGHT"), (lambda p: {"drawings": [{"beat": 1, "impossible": "la vraie tension est 230 V"}, *rest]}, "PWM_LIGHT")):
        try:
            series.settle(plan(), "electronics", ask)
            problems.append("a false value was accepted")
        except series.Stuck as exc:
            if exc.most != {name: 0}:
                problems.append(f"another plan without it: {exc.most} {exc}")
    return report("2. a true value is drawn as it is, or another drawing is taken", problems)


def case_fixed():
    drawn = DRAWN["MARKET"].draw({"demand": [120, 10], "fixed": 10, "fixed_after": 1, "unit": "€", "quantity_unit": "billets"}, *DRAWN["MARKET"].size)
    text = json.dumps(drawn, ensure_ascii=False)
    problems = [w for w in ("1 billets", "+450") if w in text] + [w for w in ("1 billet\"", "jusqu'à 110 €", "jusqu'à 20 €") if w not in text]
    problems += [f"{v} {u}: {fr(v, 3, u)}" for v, u, right in ((1, "billets", "1 billet"), (1, "repas", "1 repas"), (0.5, "ms", "0,5 ms"), (3, "billets", "3 billets"), (1, "places de cinéma", "1 place de cinéma"), (1, "ans", "1 an")) if fr(v, 3, u) != right]
    return report("3. a fixed quantity stands upright, one ticket is « 1 billet »", problems)


def case_routing():
    ready, own = scene(4, "CHANCE", {"good": 1, "total": 2}, (1, "Deux issues.")), {"scene_id": "2", "narration_text": "x", "show": {"piece": "DRAWN", "state": {"parts": ["CHAIN", "BADGE"]}}}
    problems = [] if placed.of_the_script([ready, own], {"4"}) and not placed.of_the_script([ready, own], {"2"}) and placed.of_the_script([scene(1, "KINEMATICS", SOUND)], {"1"}) else ["who repairs a ready drawing"]
    return report("4. what is wrong on a ready drawing goes to the writer", problems)


def case_closing():
    before = [scene(1, "RECTIFIER", {"voltage": 12}, (1, "Le courant alterne.")), scene(2, "SMOOTHING", {"c": [100]}, (1, "La tension reste entre 6,5 et 12 volts."))]
    of = lambda *parts: show.closing_problems({"parts": list(parts)}, before, "electronics")      # noqa: E731
    problems = [f"let through: {p}" for p in ({"picture": "curve", "label": "onde alternative"}, {"picture": "symbol", "symbol": "zap", "label": "lumière"}, {"picture": "symbol", "symbol": "condo", "label": "lissage"},
                                              {"picture": "symbol", "symbol": ">>", "label": "avant"}) if not of(p)]
    problems += [f"refused: {why}" for p in ({"picture": "wave", "label": "onde alternative"}, {"picture": "symbol", "symbol": "12 V", "label": "sommet"}, {"picture": "symbol", "symbol": "plus", "label": "lissé"}) if (why := of(p))]
    pairs, toss = scene(1, "PAIRS", {}, (1, "Avec 23 personnes, 253 paires se comparent.")), {"good": 1, "total": 2, "event": "pile"}
    back, here = scene(2, "CHANCE", toss, (4, "Vingt-trois personnes suffisent, car 253 paires se comparent.")), scene(2, "CHANCE", toss, (4, "La part se stabilise à 50 %."))
    if not figures.goes_back([pairs, back]) or figures.goes_back([pairs, here]):
        problems.append("an earlier drawing's figures over another one")
    return report("5. the last picture and its words show the same thing", problems)


def case_recalled():
    seen = placed.mark_seen([scene(1, "EARDRUM", {"depth": 2, "upto": 1}, (1, "À la surface.")),
                             scene(2, "EARDRUM", {"depth": 2, "upto": 3}, (1, "Revenons à notre oreille. À 2 mètres, l'eau appuie avec 1,2 bar."), (2, "Le tympan se courbe."))])[1]
    told = placed.passages(seen, len(placed.due(seen)))
    problems = [] if told and told[0] == "Revenons à notre oreille." and told[1].startswith("À 2 mètres") else [str(told)]
    thin = {"drawings": [{"steps": ["a"]}, {"steps": ["a", "b"]}, {"steps": ["a", "b"]}]}
    if series.room(thin) != 65 or series.room({}) < 1000:
        problems.append(f"the words three small drawings have room for: {series.room(thin)}")
    return report("6. what recalls the drawing is said before it moves; no more words than it has room for", problems)


def case_words():
    asked, kept = writer.ask_json, writer.script_problems
    script = lambda: {"scenes": [scene(1, "RECTIFIER", {"voltage": 12}, (1, "La lampe s'allume instantanément.")), scene(2, "SMOOTHING", {"c": [100]}, (1, "La tension reste entre 6,5 et 12 volts."))]}      # noqa: E731
    problems = []
    try:
        writer.script_problems = lambda s, *a, **k: ([f"{x['scene_id']} too long" for x in s["scenes"] if "vraiment" in x["narration_text"]], 10)
        writer.ask_json = lambda *a, **k: {"wrong": [{"scene_id": "1", "passage": 1, "say": "La lampe s'allume presque aussitôt."}, {"scene_id": "2", "passage": 1, "say": "La tension reste entre 6 et 12 volts."}]}
        out = [s["narration_text"] for s in writer.made_true(script(), "electronics", {}, True)["scenes"]]
        if out != ["La lampe s'allume presque aussitôt.", "La tension reste entre 6,5 et 12 volts."]:
            problems.append(f"made true, the figures untouched: {out}")
        writer.ask_json = lambda *a, **k: {"scenes": [{"scene_id": "1", "narration_text": "La lampe s'allume vraiment instantanément."}, {"scene_id": "2", "narration_text": "La tension demeure entre 6,5 et 12 volts."}], "plan": None}
        edited, note = writer.copy_edit(script(), "electronics", None, {}, True)
        out = [s["narration_text"] for s in edited["scenes"]]
        if out != ["La lampe s'allume instantanément.", "La tension demeure entre 6,5 et 12 volts."] or "1 kept" not in note:
            problems.append(f"one scene edited, the other kept: {out} {note}")
    finally:
        writer.ask_json, writer.script_problems = asked, kept
    return report("7. the facts read before the drawings, the French edited scene by scene", problems)


if __name__ == "__main__":
    results = [case() for case in (case_steps, case_second_chance, case_true_values, case_fixed, case_routing, case_closing, case_recalled, case_words)]
    sys.exit(0 if all(results) else 1)
