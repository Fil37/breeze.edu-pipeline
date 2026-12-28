"""
A figure heard is a figure seen (app/pieces/figures.py), and what the trials of 2026-12-25 found. No LLM.
    python app/tests/test_figures.py
"""

import re
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import series  # noqa: E402
from app.agent import agent003_scriptwriter as writer  # noqa: E402
from app.pieces import figures, placed, show  # noqa: E402

LOAN = {"piece": "LOAN", "state": {"amount": 3000, "rate": 2, "years": 3, "unit": "€"}}


def report(name, problems):
    print(("PASS" if not problems else "FAIL") + f"  {name}")
    for problem in problems:
        print(f"      problem: {problem}")
    return not problems


def scene(n, text, show):
    return {"scene_id": str(n), "narration_text": text, "duration_sec": 12, "show": show}


def case_read():
    read = [v for v, _ in figures.said("un virgule trois tonne, 2 960 euros, 5 %, deux mille cinq cents volts, zéro virgule zéro cinq seconde, quatre-vingt-dix degrés, "
                                       "onze pour cent ; les trois angles de la case 4")]
    return report("1. the figures said with a unit are read, in digits and in words", [] if read == [1.3, 2960, 5, 2500, 0.05, 90, 11] else [str(read)])


def case_drawn():
    problems = []
    wrong, right = scene(1, "Le crédit coûte 3 120 euros en tout.", LOAN), scene(1, "Elle rembourse 3 093 euros en tout, à 2 %, sur trois ans.", LOAN)
    why = figures.not_drawn(wrong, [wrong]) or ""
    if "3 120 euros" not in why or "3 093 €" not in why:
        problems.append(f"a total the drawing does not write passes, or its own figures are not given: {why}")
    if figures.not_drawn(right, [right]):
        problems.append(f"the drawing's own figures are sent back: {figures.not_drawn(right, [right])}")
    later = scene(2, "Ces 3 093 euros, on les retrouve.", {"piece": "SUMMARY_FLOW", "state": {"parts": [{"picture": "symbol", "symbol": "3 093 €", "label": "total"}, {"picture": "symbol", "symbol": "2 %", "label": "taux"}]}})
    if figures.not_drawn(later, [right, later]) or not figures.not_drawn(later, [later]):
        problems.append("the closing scene: a figure drawn before is sent back, or one never drawn passes")
    if not figures.same(7.6, 7.59) or not figures.same(0.01, 10) or figures.same(80, 8, "80 euros") or figures.same(3120, 3093):
        problems.append("rounded, in another unit, or another amount: not told apart")
    hull = {"piece": "FLOAT", "state": {"kind": "hull", "mass": 10}}
    kilos, tons = scene(1, "Un bloc de dix kilogrammes coule.", hull), scene(1, "Un bloc de dix tonnes, soit 10 000 kg, coule.", hull)
    if not figures.not_drawn(kilos, [kilos]) or figures.not_drawn(tons, [tons]):
        problems.append(f"10 kg over a drawn 10 tonnes passes, or 10 000 kg does not: {figures.not_drawn(tons, [tons])}")
    if not figures.too_few_words(scene(1, "Voici un crédit.", LOAN)) or figures.too_few_words(right):
        problems.append("a drawing with no words for its steps passes, or the reverse")
    return report("2. what the voice says is on its drawing", problems)


def case_closing():
    state = {"parts": [{"picture": "symbol", "symbol": "1 kg", "label": "poids"}]}
    said = [scene(1, "Un bateau de dix tonnes.", {"piece": "PHOTO", "state": {}})]
    problems = [] if placed.new_amounts(state, said) else ["« 1 kg » closes a video on ten tonnes"]
    state["parts"][0]["symbol"] = "10 t"
    if placed.new_amounts(state, said):
        problems.append("the video's own figure, said in words, is refused")
    from app.pieces import show
    one = lambda text, **state: [scene(1, text, {"piece": "MATRIX", "state": {"mode": "transform", "matrix": [[2, 0], [0, 1]], **state}})]      # noqa: E731  (2026-12-28)
    if not show.matrix_problems(one("Une matrice étire et penche l'image.")) or not show.matrix_problems(one("Voici une image.")) \
            or show.matrix_problems(one("On multiplie chaque point de l'image par la matrice M : l'image devient deux fois plus large.")):
        problems.append("« une matrice étire l'image » passes, or the multiplication is refused")
    if show.FLAT_MATRIX.sub("", "La matrice inverse : M⁻¹ = (½  0 ; 0  1)") != "La matrice inverse" or not show.FLAT_MATRIX.search("A = [[1,0],[0,0]]") or show.FLAT_MATRIX.search("le point (1 ; 2) arrive en (2 ; 2)"):
        problems.append("a matrix on one line is not seen, or a point is taken for one")
    coil = [scene(1, "Un aimant.", {"piece": "MAGNET_COIL", "state": {"kind": "move"}})]
    if show.closing_problems({"parts": [{"picture": "lamp", "label": "lampe allumée"}]}, coil, "physics_math") or "may recall" not in str(show.closing_problems({"parts": [{"picture": "symbol", "symbol": "E", "label": "x"}]}, coil, "physics_math")):
        problems.append("the lamp of the magnet and the coil is « never shown », or the refusal does not say what may be used")
    from test_drawn_pieces import DRAWN, EXAMPLES
    for name, state in EXAMPLES.items():                  # every drawing whose steps tell a lamp, a capacitor, a wave... is in the list of what shows one
        told = " ".join(str(DRAWN[name].draw(s, *DRAWN[name].size).get("says")) for s in [state] + [s for s in show.STAGES.get(name, []) if "kind" in s])
        problems += [f"{name} shows « {word} »: add it to show.SHOWN_BY[\"{kind}\"]" for kind, word in (("lamp", "lampe"), ("capacitor", "condensateur"), ("diode", "diodes?"), ("switch", "interrupteurs?"))
                     if name != "SUMMARY_FLOW" and re.search(rf"\b{word}\b", told) and name not in show.SHOWN_BY[kind]]
    from app.pieces.timing import closing
    for end in ("C'est fini. Prochaine vidéo : quand est-ce que ça marche ?", "C'est fini. Mais quand est-ce que ça marche ? Réponse dans la prochaine vidéo."):      # the second was not seen: 8.7 s with nothing new (2026-12-28)
        if closing({}, end)[0] != "Quand est-ce que ça marche ?":
            problems.append(f"the next video's question is not seen in « {end} »")
    return report("3. the closing picture keeps the video's figures", problems)


def case_plan():
    out = series.unpair({"learning_outline": [{"beat": "a", "picture": "LOAN"}, {"beat": "b", "picture": "MARKET"}]})
    problems = [] if (out["learning_outline"], out["pictures"]) == (["a", "b"], ["LOAN", "MARKET"]) else [str(out)]
    if series.unpair({"learning_outline": ["a"], "pictures": ["LOAN"]})["pictures"] != ["LOAN"]:
        problems.append("two lists are no longer read")
    if not series.outline_problems({"missing_drawing": "x"}, {"LOAN"}):
        problems.append("a missing drawing is not checked once more")
    return report("4. each beat comes with its picture", problems)


def case_recheck():
    """A rewritten scene goes through the checks, only the wrong ones are asked again and the best answer stays."""
    problems, asked = [], []
    first = {"scenes": [{"scene_id": "1", "narration_text": "bad"}, {"scene_id": "2", "narration_text": "kept"}]}
    keep = writer.targeted_script, writer.script_problems
    writer.script_problems = lambda s, *a: ([f"scene {x['scene_id']}: wrong" for x in s["scenes"] if x["narration_text"] == "bad"], 10)

    def again(answer, left, rules, *a):
        asked.append((set(left), rules))
        return {"scenes": [{"scene_id": "1", "narration_text": "bad" if len(asked) == 1 else "good"}, answer["scenes"][1]]}
    writer.targeted_script = again
    try:
        out = writer.recheck(first, "", "", True, "physics", {"series": {}}, {"1"})
    finally:
        writer.targeted_script, writer.script_problems = keep
    if [s["narration_text"] for s in out["scenes"]] != ["good", "kept"] or len(asked) != 2 or asked[0][0] != {"1"} or "scene 1: wrong" not in asked[0][1]:
        problems.append(f"{out} {asked}")
    if writer.named("scenes 2 and 3: x") != {"2", "3"} or writer.named("scene 4: 12 and 7") != {"4"} or writer.named("the scenes have 267 words in all: x"):
        problems.append("the scenes a problem names are misread: " + str([writer.named(t) for t in ("scenes 2 and 3: x", "scene 4: 12 and 7", "the scenes have 267 words in all: x")]))
    return report("5. a rewritten scene is checked like a first text", problems)


def case_drawings_first():
    """The values of the drawings are chosen, checked and shown to the model before the words; the writer cannot change them."""
    problems, asked = [], []
    outline = {"learning_outline": ["le bloc coule", "la coque flotte"], "pictures": ["FLOAT", "FLOAT"]}
    good = {"drawings": [{"state": {"objects": [{"label": "Acier", "density": 7850}], "step": 2}}, {"state": {"kind": "hull", "mass": 10}}]}
    replies = [{"drawings": [{"state": {"objects": []}}, {"state": {"kind": "hull", "mass": 10}}]}, good, {"beats": ["a", "b"], "other_example": "dix personnes puis cinq"}, {"drawings": []}, {"beats": ["l'acier coule", "la coque flotte"], "missing": ""}]
    series.settle(outline, "physics_math", lambda p: (asked.append(p), replies[len(asked) - 1])[1], {"question": "q", "idea": "i"})
    made = outline["drawings"]
    if len(asked) != 5 or "beat 1" not in asked[1] or "1,3 tonne" not in asked[2] or "1,3 tonne" not in asked[3] or "dix personnes puis cinq" not in asked[3]:
        problems.append(f"{len(asked)} calls; what is wrong, then what is drawn, is not told")
    if outline["learning_outline"] != ["l'acier coule", "la coque flotte"]:
        problems.append(f"a beat still promises what is not drawn: {outline['learning_outline']}")
    second, told = {"learning_outline": ["x", "y"], "pictures": ["FLOAT", "FLOAT"]}, []
    series.settle(second, "physics_math", lambda p: (told.append(p), {"beats": ["une boutique", "y"] if "may still name" not in p else ["le bloc", "y"]} if "REALLY show" in p else json.loads(json.dumps(good)))[1], {}, lambda beats, drawn: [0] if "boutique" in beats[0] else [])
    if second["learning_outline"] != ["le bloc", "y"] or "Beat(s) 1 may" not in told[-1]:
        problems.append(f"a beat the second look doubts is not written again: {second['learning_outline']}")
    try:
        lost = {"learning_outline": ["x", "y"], "pictures": ["FLOAT", "FLOAT"]}
        series.settle(lost, "physics_math", lambda p: {"beats": ["x", "y"], "missing": "un tympan"} if "REALLY show" in p else json.loads(json.dumps(good)), {})
        problems.append("a video whose answer is drawn nowhere goes on")
    except series.Stuck as exc:
        if exc.missing != "un tympan":
            problems.append(f"what is missing is not said: {exc}")
    if "the bank's two columns" not in placed.notice("LOAN_MONEY", {"amount": 1000}) or placed.notice("FLOAT", {"kind": "hull", "mass": 10}) or not placed.notice("POPULATION", {}):
        problems.append("the steps written only as words are not described")
    import test_drawn_pieces as examples
    blank = lambda name: placed.steps_of({"scene_id": 1, "show": {"piece": name, "state": examples.EXAMPLES[name]}})      # noqa: E731
    if "the disk still holds the file" not in blank("POWER_CUT")[4] or "refracted" in " ".join(blank("OPTICS")):
        problems.append(f"a step without text is not described, or with the words of another kind: {blank('POWER_CUT')[4]} {blank('OPTICS')}")
    ear = lambda told: placed.untold({"scene_id": 3, "narration_text": "x", "told": told, "show": {"piece": "EARDRUM", "state": {"depth": 3, "upto": 3}, "seen": 1}})      # noqa: E731
    if "step(s) 1 " not in (ear([{"step": 2, "say": "x"}]) or "") or ear([{"step": 1, "say": "x"}, {"step": 2, "say": "y"}]):
        problems.append(f"a step nobody tells goes through: {ear([{'step': 2, 'say': 'x'}])}")
    good_plan = {"subject": "s", "parts": [{"question": "q", "idea": "une lampe varie", "example": "e", "new_words": [], "shows": ["PIXEL_MIX", "PWM_LIGHT"]}]}
    for second in ({"missing_drawing": "trois lampes"}, good_plan):
        turns = [good_plan, second]
        try:
            series.plan({"imposed_topic": "les couleurs d'un écran"}, "16", "electronics", ask=lambda p: turns.pop(0), strays=lambda state: True)
            problems.append("a video on another subject than the one asked goes on")
        except series.OffSubject:
            pass
    # no drawing for some parts: the cutting is said whole, with what each part lacks (« Les équations de Maxwell », 2026-12-27)
    cut = {"subject": "s", "parts": [{**good_plan["parts"][0], "question": "D'où viennent les champs ?"}, {"question": "Qu'a ajouté Maxwell ?", "idea": "i", "example": "e", "shows": [], "missing_drawing": "un condensateur qui se charge"}]}
    turns = [good_plan, cut, cut]
    try:
        series.plan({"imposed_topic": "Les équations de Maxwell"}, "16", "electronics", ask=lambda p: turns.pop(0), strays=lambda state: True)
        problems.append("a plan whose drawings are missing goes on")
    except series.OffSubject as exc:
        if any(w not in str(exc) for w in ("2 part(s)", "D'où viennent les champs ?", "part 2: un condensateur")):
            problems.append(f"the parts are not said: {exc}")
    # two parts drawn out of three: the series goes on without the third, the drawn ones are kept; asked first to do without it
    drawn = lambda q: {**good_plan["parts"][0], "question": q}      # noqa: E731
    three = {"subject": "s", "parts": [drawn("A ?"), cut["parts"][1], drawn("C ?")]}
    for third in (three, {"subject": "s", "parts": [drawn("A ?"), drawn("C ?")]}):
        turns, stray, said = [good_plan, three, third], [True, False], []
        out = series.plan({"imposed_topic": "Les équations de Maxwell"}, "16", "electronics", ask=lambda p: (said.append(p), turns.pop(0))[1], strays=lambda state: stray.pop(0))
        if [p["question"] for p in out["parts"]] != ["A ?", "C ?"] or "leave it out" not in said[2]:
            problems.append(f"one missing drawing stops or breaks the series: {out}")
    # a drawing is offered to the channel it was made for (MATRIX_INVERSE only reached physics: the maths plan did without it, 2026-12-28)
    from app.pieces import inverse, maths, maxwell, show as shows
    for domain, module in (("math", inverse), ("math", maths), ("physics_math", maxwell)):
        if missing := set(module.PIECES) - set(shows.DOMAIN_PIECES[domain]):
            problems.append(f"{domain} is not offered {missing}")
    if nowhere := set(shows.PIECES if hasattr(shows, "PIECES") else {**inverse.PIECES, **maths.PIECES, **maxwell.PIECES}) - {n for d in shows.DOMAIN_PIECES.values() for n in d}:
        problems.append(f"no channel is offered {nowhere}")
    # an equation is only drawn where the voice has to explain it (« je n'ai pas compris le parallèle entre ce qui est dit et les formules », the user)
    for name, state in (("FIELD_SOURCES", {"kind": "charge"}), ("FIELD_SOURCES", {"kind": "magnet"}), ("MAGNET_COIL", {"kind": "speed"}), ("CAPACITOR_FIELD", {"kind": "add"}), ("FIELD_BOX", {"kind": "electric"}), ("FIELD_BOX", {"kind": "magnetic"})):
        out = maxwell.PIECES[name].draw(state, *maxwell.PIECES[name].size)
        written = any("∇" in str(i.get("s")) for layer in out["layers"] for i in layer["items"])
        if written and not any("nabla" in rule[0] for rule in out["must"]):
            problems.append(f"{name} {state}: an equation nobody explains")
    from app.agent import agent001_conceptresearcher as research
    if "WHOLE" not in research.IMPOSED_WHOLE.format(topic="x") or "misunderstand" in research.IMPOSED_WHOLE:
        problems.append("an imposed subject is narrowed to one of its concepts")
    # a second plan on the subject but written in two halves: it stopped the whole run (2026-12-27)
    wordy = json.loads(json.dumps(good_plan))
    wordy["parts"][0]["idea"] = "Le premier pousse ; le second dévie, mais pas toujours"
    turns, stray = [good_plan, wordy], [True, False]
    try:
        if series.plan({"imposed_topic": "les deux champs"}, "16", "electronics", ask=lambda p: turns.pop(0), strays=lambda state: stray.pop(0)) != wordy:
            problems.append("the plan asked again is not the one kept")
    except ValueError as exc:
        problems.append(f"a plan stopped on its wording: {exc}")
    seen = []                                  # its wording never hides that it left the subject
    try:
        series.plan({"imposed_topic": "les deux champs"}, "16", "electronics", ask=lambda p: wordy, strays=lambda state: seen.append(1) or True)
    except series.OffSubject:
        pass
    if not seen:
        problems.append("a wordy plan was never compared with the subject asked")
    wordy["parts"][0]["question"] = "Quelle est la différence entre les deux champs ?"
    if any(series.WORDING in w for w in series.plan_problems(wordy)):
        problems.append("a question on a difference held to one fact")
    if series.plan({"imposed_topic": "les couleurs"}, "16", "electronics", ask=lambda p: good_plan, strays=lambda state: False) != good_plan:
        problems.append("a plan on its subject is asked again")
    # the first video answers; the announcement of the next one is on the screen and counts for no step (2026-12-26)
    two = {"subject": "s", "parts": [{"question": q, "idea": "une lampe varie", "example": "e", "new_words": [], "shows": ["PIXEL_MIX", "PWM_LIGHT"]} for q in ("avant", "après")]}
    one = {"subject": "s", "parts": two["parts"][1:]}
    turns = [two, one]
    if series.plan({"imposed_topic": "après"}, "16", "electronics", ask=lambda p: turns.pop(0), prepares=lambda state: state["first_video"]["question"] == "avant") != one:
        problems.append("a first video that only prepares the answer goes through")
    from app.pieces import timing
    said = "Le calcul donne 50,7 %. Prochaine vidéo : pourquoi dépasse-t-on 50 % de chances avec 23 personnes ?"
    pairs = {"scene_id": 3, "narration_text": said, "told": [{"step": 1, "say": said}], "show": {"piece": "PAIRS", "state": {"few": 4, "people": 23, "days": 365, "upto": 3}, "seen": 2}}
    if placed.too_long(pairs) or figures.not_drawn(pairs, [pairs]):
        problems.append(f"the next video's question is counted with the drawing: {placed.too_long(pairs)} {figures.not_drawn(pairs, [pairs])}")
    last = {"entities": [{"id": "drawing", "type": "PAIRS", "initial_state": {}}], "actions": [{"at": 0, "action": "set_state", "target": "drawing", "state": {"step": 3}}]}
    for _ in range(2):
        timing.on_the_words(last, said, 10)
    coming = [x["state"]["next"] for x in last["actions"] if "next" in x["state"]]
    if len(coming) != 1 or not coming[0].startswith("Pourquoi dépasse"):
        problems.append(f"the next video's question is not on the screen once: {last['actions']}")
    from app.pieces import DRAWN
    basket = DRAWN["BASKET"].draw({"money": 100, "price": 10, "item": "paniers", "rate": 7.2, "years": [0, 10], "unit": "€"}, *DRAWN["BASKET"].size)
    if basket["prices"][-1] != 20 or basket["counts"][-1] != 5:
        problems.append(f"five baskets at 20,04 € for 100 €: {basket['prices']}")
    if "cannon" not in series.made_note({"drawings": [{"piece": "CANNON", "state": {}, "steps": ["x"]}]}):
        problems.append("the writer is not told what the drawing looks like")
    dots = {"scene_id": 1, "show": {"piece": "POPULATION", "state": {"total": 1000, "per": 10, "unit": "personnes", "groups": [{"id": "m", "label": "Malades", "count": 10, "color": "#DC2626"}], "rest": "Sains"}}}
    recall = lambda text: placed.new_amounts({"parts": [{"picture": "symbol", "symbol": text, "label": "x"}]}, [dots])      # noqa: E731
    if recall("10") or recall("990") or not recall("20"):
        problems.append(f"the figures of a population are not taken as shown: {recall('10')} {recall('990')} {recall('20')}")
    if not any("drawn lit" in w for w in show.closing_problems({"parts": [{"picture": "lamp", "label": "LED grillée"}]}, [{"scene_id": 1, "show": {"piece": "LED_RESISTOR", "state": {}}}], "electronics")):
        problems.append("a burnt LED is recalled by a shining lamp")
    if [d["state"].get("kind") for d in made] != [None, "hull"] or "step" in made[0]["state"] or len(made[1]["steps"]) != 4:
        problems.append(f"the valid values are lost by worse second thoughts: {made}")
    script = series.impose({"scenes": [{"show": {"piece": "PUSH", "state": {}, "idea": "x"}}, {}]}, outline)
    if [s["show"]["piece"] for s in script["scenes"]] != ["FLOAT", "FLOAT"] or script["scenes"][0]["show"]["idea"] != "x" or not series.made_problems([{}] * 3, outline):
        problems.append(f"the writer changes the pictures: {script}")
    if "1,3 tonne" not in series.made_note(outline):
        problems.append("the writer is not told the steps")
    twice = {"drawings": [{"state": {"kind": "hull", "mass": 10}}] * 2}
    shared = {**outline}                      # refused until 2026-12-26, with « other values » asked: the model invented them
    series.settle(shared, "physics_math", lambda p: json.loads(json.dumps(twice)), {})
    if [d["state"] for d in shared["drawings"]] != [{"kind": "hull", "mass": 10, "upto": 2}, {"kind": "hull", "mass": 10}]:
        problems.append(f"the same drawing twice is one example in two times: {shared['drawings']}")
    return report("6. the drawings first, the words on them", problems)


def case_seen():
    """A drawing taken further: what an earlier scene played is there at once, and not told again."""
    bumps = lambda c: {"piece": "SMOOTHING", "state": {"voltage": 5, "load": 100, "c": c}}      # noqa: E731
    scenes = placed.mark_seen([scene(1, "La tension va de 0 à 5 volts.", bumps([])), scene(2, "Un condensateur de 100 microfarads : elle reste entre 2,7 et 5 volts.", bumps([100]))])
    steps, problems = placed.due(scenes[1]), []
    if len(steps) != 2 or scenes[1]["show"].get("seen") is not None and scenes[1]["show"]["seen"] != 1 or not steps[0].startswith(placed.THERE):
        problems.append(f"the bumps are to be told again: {steps}")
    if placed.unsaid(scenes[1]):
        problems.append(f"what was seen before is asked to the voice: {placed.unsaid(scenes[1])}")
    made = placed.brief(scenes[1], {"title": "t"}, [0, 4]).model_dump(mode="json")["actions"]
    if [a["state"]["step"] for a in made] != [1, 2] or not placed.alive(scenes[0]):
        problems.append(f"steps: {made}")
    further = placed.mark_seen([scenes[1], scene(3, "Un gros condensateur de 1 000 microfarads.", bumps([100, 1000]))])[1]
    if further["show"].get("seen") != 2 or placed.brief(further, {"title": "t"}, [0, 3]).model_dump(mode="json")["actions"][0]["state"]["step"] != 2:
        problems.append("two steps seen are not there from the start")
    return report("7. a drawing taken further does not start again", problems)


def case_confirmed():
    from app.agent import agent005_educationqa as qa
    issue = lambda n, text: {"scene_id": n, "text": text, "kind": "factual", "severity": "blocking"}      # noqa: E731
    issues = [issue("1", "10 kg dit, 10 tonnes montrées"), issue("1", "pas de bornes sur la lampe"), issue("1", "réel, sans preuve")]
    scenes, told = [scene(1, "Un bloc de dix kilogrammes coule.", LOAN)], {"1": {"what appears": []}}
    answer = {"checks": [{"n": 1, "real": True, "voice": "dix kilogrammes"}, {"n": 2, "real": False, "why": "x"}, {"n": 3, "real": True, "voice": "dix litres"}]}
    qa.confirm(issues, scenes, told, lambda p: answer)
    got = [i["severity"] for i in issues]
    lost = "débutant : le texte passe à des ordres en bits sans que leur traduction soit expliquée"
    for said, wanted in (("", "blocking"), ("la scène le montre déjà bien", "blocking"), ("un programme traduit la ligne", "informative")):      # the program of the processor's part 3
        doubt = [issue("2", lost)]
        qa.confirm(doubt, [scene(1, "Ensuite, un programme traduit la ligne en ordres.", LOAN), scene(2, "Ces ordres sont des bits.", LOAN)], {}, lambda p, said=said: {"checks": [{"n": 1, "real": False, "explained": said, "why": "x"}]})
        if doubt[0]["severity"] != wanted:
            got.append(f"a missing step, « {said} »: {doubt[0]['severity']}")
    voice = "Les équations de Maxwell forment quatre règles reliant ces champs."      # part 1 on Maxwell, 2026-12-27: these three were dropped, two of them were why nobody could follow
    for text, wanted in (("débutant : les lignes de l'aimant sont montrées, mais le nom « champ magnétique » n'est jamais donné.", "blocking"), ("débutant : la conclusion annonce quatre règles après n'en avoir présenté que deux.", "blocking"),
                         ("débutant : l'exemple du ballon frotté serait plus parlant.", "informative")):
        doubt = [issue("1", text)]
        qa.confirm(doubt, [scene(1, voice, LOAN)], {}, lambda p: {"checks": [{"n": 1, "real": False, "explained": "", "why": "x"}]})
        if doubt[0]["severity"] != wanted:
            got.append(f"« {text} »: {doubt[0]['severity']}")
    return report("8. a doubt of the review needs its proof", [] if got == ["blocking", "informative", "informative"] else [str(got)])


def case_new_step():
    """What the seventh round of 2026-12-25 stopped on."""
    problems = []
    lift = scene(2, "Le câble casse. L'ascenseur, le pèse-personne et la personne tombent ensemble. Ils tombent à la même vitesse. Regardez le cadran : la personne n'appuie plus dessus, il affiche zéro kilogramme.",
                 {"piece": "WEIGHTLESS", "state": {"mass": 70, "upto": 3}, "seen": 1})
    found, why = placed.cues({"steps": ["Le câble casse", "Le câble casse", "Regardez le cadran"]}, lift, placed.due(lift))
    if why or found[1] > 1 or found[2] < 15:
        problems.append(f"the cable is cut on the first words: {found} {why}")
    steel = scene(1, "Un litre d'eau pèse 1 kilo. Un litre d'acier pèse sept virgule quatre-vingt-cinq kilos. On le lâche, il coule. La flèche rouge, c'est son poids.",
                  {"piece": "FLOAT", "state": {"objects": [{"label": "Acier", "density": 7850}]}})
    if placed.unsaid(steel):
        problems.append(placed.unsaid(steel))
    three = [scene(n, "x", {"piece": "SMOOTHING", "state": {"voltage": 12, "load": 100, "c": c}, "sees": "x", "need": "happens"}) for n, c in enumerate(([], [100], [100, 1000]), 1)]
    if any("whatever its" in p for p in show.show_problems(three, "electronics", True)):
        problems.append("three scenes that the plan allows are refused")
    return report("9. a new step on the first words, decimals in words, the plan's own limit", problems)


def case_step_by_step():
    """The voice cut by the writer: a step starts on its own passage, and an edited text keeps its cuts."""
    problems = []
    lift = placed.join_told({**scene(2, "", {"piece": "WEIGHTLESS", "state": {"mass": 70, "upto": 3}, "seen": 1}),
                             "told": [{"step": 1, "say": "Le câble casse."}, {"step": 1, "say": "Tout tombe ensemble."}, {"step": 2, "say": "La balance ne porte plus rien : elle affiche zéro au lieu de 70."}]})
    steps = placed.due(lift)
    made = placed.place([lift], lambda p: {"scenes": [{"scene_id": "2", "title": "La chute", "steps": ["faux", "faux", "faux"]}]})["2"].model_dump(mode="json")["actions"]
    if placed.told_cues(lift, steps) != [0, 1, 6] or [a["state"]["step"] for a in made] != [1, 2, 3] or made[2]["at"] < 2:
        problems.append(f"steps: {placed.told_cues(lift, steps)} {made}")
    again = placed.retold(lift, "Le câble casse net. Tout tombe en même temps. La balance ne porte plus personne : elle affiche zéro au lieu de 70.")
    if [t["say"] for t in again or []] != ["Le câble casse net.", "Tout tombe en même temps.", "La balance ne porte plus personne : elle affiche zéro au lieu de 70."] or [t["step"] for t in again] != [1, 1, 2]:
        problems.append(f"edited: {again}")
    if placed.retold(lift, "Tout est tombé.") is not None:
        problems.append("a lost passage is not seen")
    long = placed.join_told({**scene(1, "", {"piece": "WEIGHTLESS", "state": {"mass": 70, "upto": 1}}), "told": [{"step": 1, "say": "mot " * 15}, {"step": 1, "say": "mot " * 9}]})
    if "24 words said on step 1" not in str(placed.too_long(long)):
        problems.append(f"too long on one step: {placed.too_long(long)}")
    bulb = placed.join_told({**scene(2, "", {"piece": "SMOOTHING", "state": {"voltage": 10, "load": 100, "c": [100]}, "seen": 1}),
                             "told": [{"step": 0, "say": "Voici un condensateur de 100 microfarads."}, {"step": 1, "say": "La tension reste entre 5,4 et 10 volts."}]})
    if placed.passages(bulb, 2)[0] or placed.told_cues(bulb, placed.due(bulb)) != [0, 1]:
        problems.append(f"what is new said on what was there: {placed.passages(bulb, 2)}")
    many = {"scenes": [{"scene_id": n, "show": {"piece": p}, "told": [{"step": 1, "say": f"Phrase {n}."}]} for n, p in ((1, "AMPLIFIER"), (2, "TRANSISTOR_TAP"), (3, "TRANSISTOR_TAP"), (4, "SUMMARY_FLOW"))]}
    plan = {"drawings": [{"piece": p, "state": {}, "steps": []} for p in ("AMPLIFIER", "TRANSISTOR_TAP", "SUMMARY_FLOW")]}
    kept = series.impose(many, plan)["scenes"]           # one scene too many: every text was lost, the storyboard crashed on it
    if [s["show"]["piece"] for s in kept] != ["AMPLIFIER", "TRANSISTOR_TAP", "SUMMARY_FLOW"] or not all(s.get("narration_text") for s in kept):
        problems.append(f"a scene without a picture of the plan: {[(s['scene_id'], s.get('narration_text')) for s in kept]}")
    two = show.closing_problems({"parts": [{"picture": "switch", "label": "a"}, {"picture": "switch", "label": "b"}]}, [scene(1, "", {"piece": "GATE_SWITCHES", "state": {}})], "electronics")
    if len(two) != 2 or any("never showed" in w for w in two):
        problems.append(f"two switches said never shown: {two}")
    outline = {"question": "?", "pictures": ["ANGLE_SUM"] * 3, "learning_outline": ["a", "b", "c"]}
    series.settle(outline, "math", lambda p: {"drawings": [{"state": {"angles": [50, 60], "kind": "fold"}}] * 3})
    if [d["state"]["kind"] for d in outline["drawings"]] != ["measure", "fold", "parallel"]:
        problems.append(f"the same picture three times: {outline['drawings']}")
    end = {"parts": [{"picture": "switch", "label": "a"}, {"picture": "symbol", "symbol": "6 %", "label": "b"}]}
    others = [{"scene_id": 1, "show": {"piece": "RATE_CHAIN", "state": {"rates": [1, 4], "margin": 2, "amount": 1000}}}]
    if len(show.closing_problems(end, others, "economics")) != 1 or show.closing_problems({"parts": end["parts"][1:]}, others, "economics"):
        problems.append(f"closing: {show.closing_problems(end, others, 'economics')}")
    twins = {"parts": [{"picture": "symbol", "symbol": "2 €", "label": "a"}, {"picture": "symbol", "symbol": "4 €", "label": "b"}]}
    grown = {"question": "?", "pictures": ["MONEY_PRINT", "MONEY_PRINT", "SUMMARY_FLOW"], "learning_outline": ["a", "b", "c"]}
    series.settle(grown, "economics", lambda p: {"drawings": [{"state": {"goods": 5, "money": 10, "times": 2, "upto": 2}}, {"state": {"goods": 5, "money": 20, "times": 2, "upto": 2}}, {"state": twins}]})
    states = [d["state"] for d in grown["drawings"][:2]]
    if [s.get("money") for s in states] != [10, 10] or [s["upto"] for s in states] != [2, 4]:
        problems.append(f"one example that grows: {states}")
    heavy = placed.join_told({**scene(1, "", {"piece": "WEIGHTLESS", "state": {"mass": 70, "upto": 1}}), "told": [{"step": 1, "say": "La balance affiche 70 kilos " + "et encore " * 15}]})
    for say, fits in (("La balance affiche 70 kilos.", True), ("La balance affiche ton poids.", False)):       # a figure lost: the passage stays as it was
        if (placed.too_long(placed.tightened(heavy, lambda p, say=say: {"say": say})) is None) != fits:
            problems.append(f"shortened to « {say} »: expected {'kept' if fits else 'refused'}")
    after = {"series": {"next_question": "Comment le circuit décide-t-il ?"}}
    for told, wanted in (("Elle brille.", "Elle brille. Dans la prochaine vidéo : comment le circuit décide-t-il ?"), ("Elle brille. Comment le circuit décide-t-il ?", "Elle brille. Dans la prochaine vidéo : comment le circuit décide-t-il ?"),
                         ("Voici la suite.", "Voici la suite.")):
        got = series.announced({"scenes": [placed.join_told({"scene_id": 1, "told": [{"step": 1, "say": told}]})]}, after)["scenes"][0]["narration_text"]
        if got != wanted:
            problems.append(f"next video: {got}")
    states = [{"amount": 200000, "rate": 3, "years": 20}] + [{"whole": "Mensualité", "total": t, "parts": [{"label": "Intérêts", "value": 1}], "left": "Capital"} for t in (8.38, 10)]
    series.one_loan(["LOAN", "AMOUNT_SPLIT", "AMOUNT_SPLIT"], states)
    if states[1]["total"] != states[2]["total"] or states[1]["parts"][0]["value"] != 500 or not 200 < states[2]["parts"][0]["value"] < 300:
        problems.append(f"one loan, one payment: {states[1:]}")
    gates = placed.mark_seen([scene(n, "", {"piece": "GATE_SWITCHES", "state": {"gate": g}}) for n, g in ((1, "or"), (2, "and"))])
    if gates[1]["show"].get("seen"):
        problems.append("another circuit is not « already there »")
    lift = placed.join_told({**scene(2, "", {"piece": "WEIGHTLESS", "state": {"mass": 70, "upto": 3}, "seen": 1}),
                             "told": [{"step": 0, "say": "L'ascenseur est immobile."}, {"step": 0, "say": "Le câble se rompt."}, {"step": 2, "say": "La balance affiche zéro."}]})
    if placed.passages(lift, 3) != ["L'ascenseur est immobile.", "Le câble se rompt.", "La balance affiche zéro."] or placed.unsaid(lift):
        problems.append(f"the cable: {placed.passages(lift, 3)} {placed.unsaid(lift)}")
    steel = placed.join_told({**scene(1, "", {"piece": "FLOAT", "state": {"objects": [{"label": "Acier", "density": 7850}], "liquid": "Eau", "liquid_density": 1000}}),
                              "told": [{"step": 1, "say": "Un litre d'eau pèse un kilogramme."}, {"step": 2, "say": "Un litre d'acier pèse sept virgule huit cinq kilogrammes."}, {"step": 3, "say": "... Il coule..."}]})
    if placed.unsaid(steel) or "..." in steel["narration_text"]:
        problems.append(f"steel: {placed.unsaid(steel)} {steel['narration_text']}")
    throws = {"question": "?", "pictures": ["CANNON", "CANNON", "SUMMARY_FLOW"], "learning_outline": ["a", "b", "c"]}
    asked = []

    def answers(prompt):
        asked.append(prompt)
        if "The last picture of a short" in prompt:
            return {"state": {"parts": [{"symbol": "7 km/s", "label": "retombe"}, {"symbol": "↻", "label": "tourne"}], "sentence": "Il tombe sans toucher"}}
        return {"drawings": [{"state": {"speeds": [1]}}, {"state": {"speeds": [1, 7, 8]}}, {"state": {"parts": [{"symbol": "9,5 km/s", "label": "vite"}, {"symbol": "↻", "label": "tourne"}]}}]}
    series.settle(throws, "physics_math", answers)
    states = [d["state"] for d in throws["drawings"]]
    if states[0]["speeds"] != [1, 7] or states[0]["turn"] or not states[1]["turn"] or states[2]["parts"][0]["symbol"] != "7 km/s" or not any("retombe" in p or "7 km/s" in p for p in asked if "The last picture of a short" in p):
        problems.append(f"one cannon, a closing picture that knows its figures: {states}")
    try:
        series.settle({"question": "?", "pictures": ["CHANCE", "SQUARES_SUM", "PAIRS"], "learning_outline": ["a", "b", "c"]}, "math",
                      lambda p: {"drawings": [{"state": {"good": 1, "total": 1000000}}, {"state": {"legs": [3, 4]}}, {"state": {"upto": 3}}]})
        problems.append("a million doors drawn")
    except series.Stuck as exc:
        ready = show.ready_names("math")
        if exc.most != {"CHANCE": 0} or not series.outline_problems({"learning_outline": ["a", "b", "c"], "pictures": ["PAIRS", "PAIRS", "SQUARES_SUM"]}, ready, {"PAIRS": 1}):
            problems.append(f"what cannot show it: {exc.most}")
    asked = lambda title: placed.place([placed.join_told({**scene(1, "", {"piece": "WEIGHTLESS", "state": {"mass": 70, "upto": 3}}), "told": [      # noqa: E731
        {"step": 1, "say": "La balance affiche 70 kilos."}, {"step": 2, "say": "Le câble casse."}, {"step": 3, "say": "Elle affiche 0."}]})], lambda p: {"scenes": [{"scene_id": "1", "title": title}]})["1"]
    from app.agent import agent004_visualbriefgenerator as storyboards
    for title, wanted in (("La balance à 0 kg", "La balance"), ("Une balance de 70 kg", "Une balance de 70 kg"), ("", None)):
        made = asked(title).model_dump(mode="json")
        if ((made.get("text_overlay") or {}).get("title")) != wanted:
            problems.append(f"title « {title} »: {made.get('text_overlay')}")
        board = {"scenes": [{"visual_brief": made}]}
        storyboards.ask_the_question(board, "Pourquoi ?")
        if board["scenes"][0]["visual_brief"]["text_overlay"]["title"] != "Pourquoi ?":
            problems.append(f"the question over « {title} »")
    caps = placed.brief({**scene(1, "Un petit. Un gros.", {"piece": "SMOOTHING", "state": {"voltage": 12, "load": 100, "c": [100, 1000]}})}, {"title": "Condensateur de 1000 µF"}, [0, 2], ["100 microfarads", "1 000 microfarads"])
    if caps.model_dump()["text_overlay"]["title"] != "Condensateur":
        problems.append(f"the title gives the second value first: {caps.model_dump()['text_overlay']}")
    loans = lambda line: (found := [{"amount": 100, "rate": 10, "years": 2}], series.loan_as_said({"learning_outline": [line]}, ["LOAN"], found), found[0].get("payments"))[2]      # noqa: E731
    if [loans("Il paie 10 € d'intérêts la première année."), loans("Il emprunte 100 € à 10 % et paie des intérêts."), loans("Les intérêts tombent à 110 €.")] != ["year", None, None]:
        problems.append("a loan whose voice says 10 % of 100 € is paid once a year, the others every month")
    from app.pieces import DRAWN
    from app.agent.agent005_educationqa import nothing_left
    if [nothing_left(i) for i in ([{"severity": "informative", "late": True}], [{"severity": "informative", "unconfirmed": "x"}, {"severity": "blocking"}], [{"severity": "informative"}], [])] != [True, False, False, False]:
        problems.append("a review whose faults are all dropped does not send back")
    pair = [{"whole": "Mensualité n° 1", "mode": "add", "parts": [{"label": "Intérêts", "value": 300}, {"label": "Capital", "value": 700}]}, {"amount": 100000, "rate": 3.6, "years": 10},
            {"whole": "Mensualité n° 2", "mode": "add", "parts": [{"label": "Intérêts", "value": 298}, {"label": "Capital", "value": 702}]}]
    series.one_loan(["AMOUNT_SPLIT", "LOAN", "AMOUNT_SPLIT"], pair)
    if [(p.get("total"), p["parts"][0]["value"]) for p in (pair[0], pair[2])] != [(993.55, 300.0), (993.55, 297.92)]:
        problems.append(f"one loan, one payment: {pair}")
    from app.agent.agent005_educationqa import only_rounded, quoted
    voice = "Comment se répartit votre remboursement chaque mois ? La première mensualité est de 576 euros."
    if not quoted('"mensualité", "chaque mois"', voice) or not quoted("chaque mois", voice) or quoted("chaque année", voice) or quoted('"mensualité", "chaque année"', voice) or quoted("", voice):
        problems.append("two passages quoted as a proof are looked for one by one")
    wrongs = ["Le capital restant dû est de 523,81 € (1000 - (576,19 - 100)), et non 524 € comme indiqué : erreur de calcul.", "Erreur de calcul : la voix et le visuel indiquent qu'il reste 524 € ; le calcul correct est 1000 - 476,19 = 523,81 €.",
              "Erreur de calcul : il reste 523,81 €, et non 624 €.", "Le calcul est faux : 12 et non 15.", "La flèche va à gauche."]
    if [bool(only_rounded(w)) for w in wrongs] != [True, True, False, False, False]:
        problems.append(f"a rounded figure is not a wrong sum: {[only_rounded(w) for w in wrongs]}")
    if not show.half_empty("TABLE", {"rows": [["Départ", "1000 €", "", ""], ["1", "1000 €", "576 €", ""]]}) or show.half_empty("TABLE", {"rows": [["1", "100 €", "476 €"], ["2", "52 €", ""]]}):
        problems.append("a table mostly empty is refused, one open cell is not")
    yearly = [{"scene_id": 1, "narration_text": "Que payez-vous chaque mois ?", "show": {"piece": "LOAN", "state": {"amount": 1000, "rate": 10, "years": 2, "payments": "year"}}}]
    if not any("once a YEAR" in w for w in show.series_problems(yearly, {})):
        problems.append("a loan paid by the year is not told by the month")
    if not any("cut to fit" in w for w in show.closing_problems({"parts": [{"picture": "symbol", "symbol": "ÉVAPOR", "label": "x"}, {"picture": "symbol", "symbol": "4 °C", "label": "y"}]}, [], "physics_math", False)):
        problems.append("a word cut in a closing box is refused")
    lent = {"amount": 100000, "rate": 3.6, "years": 25}
    table = lambda pay, back: {"rows": [["Intérêts", "300 €"], ["Capital", f"{pay} - 300 €"], ["Remboursé", back]]}      # noqa: E731
    if not series.loan_table(["TABLE", "LOAN"], [table("500 €", "200 €"), lent]) or series.loan_table(["TABLE", "LOAN"], [table("506 €", "206 €"), lent]) or series.loan_table(["TABLE"], [table("500 €", "200 €")]):
        problems.append("a table keeps the payment of the video's loan")
    if not any("51\u202f800" in w or "51 800" in w for w in placed.steps_of({"show": {"piece": "LOAN", "state": lent}})):
        problems.append(f"a big loan is written to the hundred: {placed.steps_of({'show': {'piece': 'LOAN', 'state': lent}})}")
    from types import SimpleNamespace
    from app.agent import with_thinking
    empty = with_thinking(SimpleNamespace(usage=SimpleNamespace(prompt_tokens=10, completion_tokens=None, total_tokens=50)))
    if empty.usage.completion_tokens != 40:
        problems.append("an answer that is all thinking is counted, not a crash")
    cycle = {"points": [[10, 100], [20, 100], [20, 200], [10, 200]], "transforms": ["isobar", "isochore", "isobar", "isochore"]}
    twice = [dict(cycle), dict(cycle)]
    series.in_steps(["PV_CYCLE", "PV_CYCLE"], twice)
    scenes = placed.mark_seen([{"show": {"piece": "PV_CYCLE", "state": s}} for s in twice])
    if twice != [{**cycle, "upto": 3}, cycle] or DRAWN["PV_CYCLE"].problem(twice[0]) or len(DRAWN["PV_CYCLE"].draw(twice[0], 1500, 660)["layers"]) != 3 or scenes[1]["show"].get("seen") != 3:
        problems.append(f"the same drawing in two scenes: its steps shared, its values kept: {twice}, {scenes[1]['show'].get('seen')}")
    if not DRAWN["PV_CYCLE"].problem({**cycle, "upto": 7}) or any("fade_after" in layer for layer in DRAWN["GAS"].draw({**__import__("test_drawn_pieces").EXAMPLES["GAS"], "upto": 2}, *DRAWN["GAS"].size)["layers"]):
        problems.append("a drawing cut before the end: nothing dimmed by a step that does not come")
    bars = [{"amount": 1000, "rate": 12, "years": 1}, {"bars": [{"label": "Mois 1", "value": 150}, {"label": "Mois 2", "value": 150}]}]
    series.one_loan(["LOAN", "BAR_CHART"], bars)
    if [b["value"] for b in bars[1]["bars"]] != [88.85, 88.85]:
        problems.append(f"the bars of a loan's payments: {bars[1]}")
    sirens = [{"frequency": 400, "speed": 30, "source": "L'ambulance"}, {"mode": "water"}, {"frequency": 2, "speed": 100, "sound": 300, "source": "L'ambulance"}]
    series.one_siren(["DOPPLER", "WAVE", "DOPPLER"], sirens)
    if [(s.get("frequency"), s.get("speed")) for s in sirens] != [(400, 0), (None, None), (400, 30)] or not DRAWN["DOPPLER"].problem({"frequency": 2, "speed": 100, "sound": 300}):
        problems.append(f"one siren through the video: {sirens}")
    heard = [{"frequency": 440, "speed": 30, "source": "L'ambulance"}, {"parts": [{"picture": "symbol", "symbol": "482 Hz", "label": "devant"}, {"picture": "symbol", "symbol": "440 Hz", "label": "émis"}]}]
    series.as_drawn(["DOPPLER", "SUMMARY_FLOW"], heard)
    if [p["symbol"] for p in heard[1]["parts"]] != ["482,6 Hz", "440 Hz"] or DRAWN["DOPPLER"].problem({"frequency": 440, "speed": 0}):
        problems.append(f"the figures as drawn: {heard[1]}")
    if [round(DRAWN["LOAN"].draw({"amount": 100, "rate": 10, "years": 1, **more}, 1500, 700)["cost"], 2) for more in ({}, {"payments": "year"})] != [5.5, 10]:
        problems.append("the cost of a loan paid monthly, then yearly")
    if any("until" in item for item in DRAWN["TIDE_PULL"].draw({"upto": 2}, 1500, 660)["layers"][1].get("items", [])):
        problems.append("TIDE_PULL: the three pulls leave a scene that stops on them")
    summary = {"piece": "SUMMARY_FLOW", "state": {"parts": [{"picture": "symbol", "symbol": "500 Hz", "label": "Son émis"}, {"picture": "symbol", "symbol": "531 Hz", "label": "Plus aigu (devant)"},
                                                            {"picture": "symbol", "symbol": "472 Hz", "label": "Plus grave (derrière)"}], "sentence": "Les ondes se serrent"}}
    siren = placed.join_told({**scene(1, "", summary), "told": [{"step": 1, "say": "La sirène émet 500 hertz."}, {"step": 2, "say": "En approchant : 531 hertz, plus aigu."}, {"step": 3, "say": "En s'éloignant : 472 hertz, plus grave."},
                                                                {"step": 4, "say": "Elle serre les ondes devant et les étire derrière."}]})
    board = storyboards.steps_on_words(placed.place([siren], lambda p: {"scenes": [{"scene_id": "1", "title": "La sirène"}]})["1"], siren["narration_text"], 14, True)
    order = [a["state"]["step"] for a in sorted(board.model_dump(mode="json")["actions"], key=lambda a: a.get("at") or 0) if "step" in (a.get("state") or {})]
    if order != [1, 2, 3, 4]:
        problems.append(f"the writer's own steps moved: {order}")
    blocks = placed.join_told({**scene(1, "", {"piece": "PUSH", "state": {"kind": "masses", "force": 20, "masses": [5, 20], "time": 2}}), "told": [{"step": 1, "say": "Voici un effort."}, {"step": 2, "say": "On pousse."},
                              {"step": 3, "say": "La même force sur deux blocs."}, {"step": 4, "say": "Le léger parcourt 8 mètres, le lourd 2 mètres."}]})
    loop = placed.join_told({**scene(1, "", {"piece": "MEMORY_LOOP", "state": {"upto": 3}}), "told": [{"step": 2, "say": "Deux portes gardent 0. Un doigt force 1."}, {"step": 3, "say": "Le doigt s'en va."}]})
    for one, wanted in ((blocks, "La même force sur deux blocs."), (loop, "Le doigt s'en va.")):
        if placed.passages(one, len(placed.due(one)))[2] != wanted or "" in placed.passages(one, len(placed.due(one))):
            problems.append(f"passages: {placed.passages(one, len(placed.due(one)))}")
    bare = {"scenes": [{"scene_id": "1", "visual_brief": {"text_overlay": {"title": "Un"}}}, {"scene_id": "2", "visual_brief": {"text_overlay": None, "entities": [{"type": "WAVE"}]}}]}
    placed.titled(bare, [], lambda p: {"scenes": [{"scene_id": 2, "title": "Un ressort"}]})
    if [s["visual_brief"]["text_overlay"]["title"] for s in bare["scenes"]] != ["Un", "Un ressort"]:
        problems.append(f"a scene without a title: {bare}")
    plan = {"question": "?", "pictures": ["SQUARES_SUM", "PAIRS", "THREE_DOORS"], "learning_outline": ["a", "b", "c"]}
    series.settle(plan, "math", lambda p: {"drawings": [{"beat": 1, "state": {"drawing": "SQUARES_SUM", "initial_state": {"legs": [3, 4]}}}, {"beat": 2, "state": {"upto": 3}}, {"beat": 3, "state": {"upto": 4}},
                                                        {"beat": 4, "state": {"parts": [{"symbol": "25", "label": "a"}, {"symbol": "253", "label": "b"}]}}]})
    if plan["pictures"][-1] != "SUMMARY_FLOW" or len(plan["learning_outline"]) != 4 or plan["drawings"][0]["state"] != {"legs": [3, 4]}:
        problems.append(f"a closing picture the plan forgot: {plan['pictures']} {plan['drawings'][0]}")
    return report("10. the voice written step by step, the closing picture checked with the plan", problems)


if __name__ == "__main__":
    results = [case() for case in (case_read, case_drawn, case_closing, case_plan, case_recheck, case_drawings_first, case_seen, case_confirmed, case_new_step, case_step_by_step)]
    sys.exit(0 if all(results) else 1)
