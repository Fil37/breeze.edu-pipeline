"""
A subject too big for one video is made in parts (app/series.py; the user, 2026-12-22). No network, no LLM.
Run it: .venv/bin/python app/tests/test_series.py
  1. the plan: one idea a part, checked; a simple subject stays one video
  2. the series file: part 1, then the next ones, over when all are made
  3. what the plan, the script, the quality check and the title are told
  4. the same piece may grow over two scenes in a series, never a third (part 2, 2026-12-23), never replay
  5. one idea a part, every word written on screen is said, the drawings' steps are told to the script
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import app.agent as agent                    # noqa: E402
from app import series                       # noqa: E402
from app.pieces import placed, show          # noqa: E402

PART = lambda q, words=("bit",): {"question": q, "idea": f"idée de {q}", "example": "2 + 3", "analogy": "", "new_words": list(words), "shows": ["BIT_VALUES"]}   # noqa: E731
PLAN = {"subject": "Le processeur", "parts": [PART("Comment écrire 5 avec des 0 et des 1 ?"), PART("Comment additionner ?"), PART("Qui donne les ordres ?")]}
RESEARCH = {"concept": "le processeur", "facts": [{"fact": "f", "source": "s"}], "novelty": {"verdict": "new"}}


def report(name, problems):
    print(("FAIL  " if problems else "PASS  ") + name)
    for p in problems:
        print("      problem:", p)
    return not problems


def case_plan():
    problems, asked = [], []
    answers = [{"subject": "x", "parts": [PART("a", ("u", "v", "w")), PART("a")]}, PLAN]
    got = series.plan(RESEARCH, "16+", "electronics", ask=lambda p: (asked.append(p), answers[len(asked) - 1])[1])
    if got != PLAN or len(asked) != 2 or "new words at most" not in asked[1] or "same question" not in asked[1]:
        problems.append("three new words and a repeated question are not sent back")
    alone = series.plan(RESEARCH, "16+", "electronics", ask=lambda p: {"subject": "x", "parts": [PART("a")]})
    if not alone:
        problems.append("a subject in one video is left without the rules for a beginner")
    else:
        part = series.part_research({**alone, "research": RESEARCH}, 0)
        told = series.outline_note(part) + series.script_rules(part) + series.qa_note(part)
        if "(1/1)" in part["concept"] + series.title("Un titre", part) or "PART 1 OF 1" in told or "THIS VIDEO IS ALONE" not in told or "recalls the path of the series}" in told:
            problems.append("a video alone is presented as a part of a series")
    try:
        series.plan(RESEARCH, "16+", "electronics", ask=lambda p: {"parts": []})
        problems.append("an empty plan passes")
    except ValueError:
        pass
    return report("1. a subject split into ideas, a simple one left whole", problems)


def case_file():
    problems, kept = [], agent.channel_dir
    with tempfile.TemporaryDirectory() as folder:
        agent.channel_dir = lambda channel: folder
        try:
            if series.pending("c", []) is not None:
                problems.append("a part waits with no series")
            made, past = series.add("c", PLAN, RESEARCH), []
            for n in range(3):
                found = series.pending("c", past)
                if not found or found[1] != n:
                    problems.append(f"after {n} part(s), the next one is {found and found[1]}")
                    break
                part = series.part_research(*found)
                if part["series"]["part"] != n + 1 or len(part["series"]["known"]) != n or not part["facts"] or "novelty" in part:
                    problems.append(f"part {n + 1} research: {part['series']}")
                past.append(part["concept"])
            if series.pending("c", past) is not None:
                problems.append("a finished series still gives a part")
            newer = series.add("c", {**PLAN, "subject": "Une série plus récente"}, RESEARCH)      # the one worked on last goes on first (the user, 2026-12-28)
            one = [series.label(newer, 0)]
            if series.pending("c", one)[0]["subject"] != newer["subject"] or series.pending("c", [])[0]["subject"] == newer["subject"]:
                problems.append("the series worked on last does not go on first, or a new one passes before an older one")
            if series.pending("c", [series.label(made, 0), *one])[0]["subject"] != made["subject"]:
                problems.append("two series begun: the one made last is not the one that goes on")
            agent.save_json(series._path("c"), {"series": [made]})
            forgot = {"question": "Et pour une plus grande ?", "idea": "La même méthode.", "example": "3 × 3", "shows": ["MATRIX_INVERSE", "DRAGON"], "why": "le cas général"}      # what the cutting dropped is said, and added by the user (2026-12-28)
            said = series.left_out(PLAN, RESEARCH, "math", ask=lambda prompt: {"left_out": [forgot, {"question": "x"}, {**forgot, "question": PLAN["parts"][0]["question"]}]})
            if [p["question"] for p in said] != [forgot["question"]] or said[0]["shows"] != ["MATRIX_INVERSE"] or series.left_out(PLAN, RESEARCH, "math", ask=lambda prompt: []):
                problems.append(f"what the parts leave out: {said}")
            more = series.add("c", {**PLAN, "left_out": said}, RESEARCH)
            done, count = [series.label(more, 0)], len(more["parts"])
            agent.save_json(f"{folder}/research.json", series.part_research(more, 0))
            if series.add_part("c", more["subject"], "inconnue") or not series.add_part("c", more["subject"], forgot["question"]):
                problems.append("a part left out cannot be added, or anything can")
            series.recount("c")
            now, research = series.load("c")[0], agent.load_json(f"{folder}/research.json")
            if len(now["parts"]) != count + 1 or now["left_out"] or f"(1/{count + 1})" not in research["concept"] or research["series"]["of"] != count + 1:
                problems.append(f"the part added: {len(now['parts'])}, {research['concept']}")
            if series.pending("c", done)[1] != 1:
                problems.append("one part more, and the first one is no longer recognised as made")
            twin = lambda name: {"subject": "x", "parts": [{**PART("a"), "shows": [name]}, {**PART("b"), "shows": [name]}]}      # noqa: E731
            if series.same_drawing(twin("MATRIX_INVERSE")) or not series.same_drawing(twin("TAX_BRACKETS")):
                problems.append("two ideas of one drawing in several kinds are joined, or two parts on one picture are not")
            agent.save_json(series._path("c"), {"series": [made]})
            from app.pieces import story                   # a switch never open beside the lamp it lights (2026-12-23)
            for w, h in ((1500, 620), (900, 1200)):
                drawn = json.dumps(story.summary_draw({"parts": [{"picture": "switch", "label": "a"}, {"picture": "lamp", "label": "b"}, {"picture": "chip", "label": "c"}]}, w, h))
                if drawn.count('"until": 1') != 2 or "blink" in drawn:
                    problems.append(f"the switch stays open or blinks beside its lit lamp ({w}x{h})")
            question = made["parts"][0]["question"]        # a part made again: its question, or its whole title, given as the topic
            for topic, wanted in ((question.upper().rstrip(" ?"), 0), (series.label(made, 1), 1), ("Les diodes", None), ("", None), ("processeur", None)):
                again = series.asked("c", topic)
                if (again and again[1]) != wanted:
                    problems.append(f"the topic {topic!r} gives the part {again and again[1]}, expected {wanted}")
            series.add("c", PLAN, RESEARCH)
            if len(series.load("c")) != 1:
                problems.append("the same subject planned again is kept twice")
            if made["subject"] != "Le processeur":
                problems.append("the subject is lost")
        finally:
            agent.channel_dir = kept
    return report("2. the parts one after the other, to the last", problems)


def case_told():
    problems = []
    whole = {"subject": "Le processeur", "parts": PLAN["parts"], "research": RESEARCH}
    first, last = series.part_research(whole, 0), series.part_research(whole, 2)
    if "Comment additionner ?" not in series.outline_note(first) or "last part" not in series.outline_note(last):
        problems.append("the plan does not announce what follows")
    rules = series.script_rules(first)
    if "COMPLETE BEGINNER" not in rules or "Comment additionner ?" not in rules or "{" in rules:
        problems.append("the script's rules")
    if "débutant :" not in series.qa_note(first) or "idée de Comment additionner ?" not in series.qa_note(last):
        problems.append("the quality check is not told who watches, nor what is already known")
    if series.outline_note({}) or series.script_rules({}) or series.qa_note({}):
        problems.append("an ordinary video is told of a series")
    title = series.title("Comment écrire un nombre avec seulement des zéros et des uns, pas à pas ?", first)
    if not title.endswith(" (1/3)") or len(title) > 70 or series.title("Un titre", {}) != "Un titre" or series.title("Un titre (1/3)", first) != "Un titre (1/3)":
        problems.append(f"the title: {title}")
    return report("3. the next agents know the one idea, the known ones and the next", problems)


def case_whole_titles():
    """WHOLE_SENTENCE (2026-12-31): « … près d'un aimant qui ? (2/4) » was published, the program had cut « bouge »."""
    from app.short_text import shortened
    problems = []
    part = {"series": {"part": 2, "of": 4, "subject": "Les équations de Maxwell", "question": "Pourquoi une lampe s'allume près d'un aimant qui bouge ?"}}
    wide = "Pourquoi une lampe reliée à une bobine de fil s'allume-t-elle seulement quand un aimant bouge ?"
    other = {"series": {**part["series"], "question": wide}}
    for text, script, want in (
            ("Maxwell — Pourquoi la lampe s'allume près d'un aimant qui bouge ?", part, "Pourquoi la lampe s'allume près d'un aimant qui bouge ? (2/4)"),
            ("Maxwell : pourquoi la lampe s'allume près d'un aimant qui bouge ?", part, "Pourquoi la lampe s'allume près d'un aimant qui bouge ? (2/4)"),
            (wide, part, "Pourquoi une lampe s'allume près d'un aimant qui bouge ? (2/4)"),
            (wide[:-20] + "un aimant ?", other, wide[:-20] + "un aimant ? (2/4)"),
            ("Les tranches d'impôt — Partie 2/4", part, "Les tranches d'impôt (2/4)"),
            ("Un titre court ?", part, "Un titre court ? (2/4)"), (wide, {}, wide)):
        got = series.title(text, script)
        if got != want or len(got) > 100:
            problems.append(f"« {text} » gives « {got} »")
    if series.title_room(part) != 64 or series.title_room({}) != 70:
        problems.append("the model is not told what the place in the series takes")
    for text, most, want in (("Un champ qui change crée un courant dans la bobine", 40, "Un champ qui change crée un courant…"),
                             ("La bobine : un fil enroulé autour d'un tube en carton", 40, "La bobine"), ("Courant", 40, "Courant"), ("x" * 50, 10, "x" * 9 + "…")):
        if shortened(text, most) != want:
            problems.append(f"shortened: « {shortened(text, most)} » instead of « {want} »")
    return report("7. a title too long stays a whole sentence", problems)


def case_pieces():
    problems = []
    lit = lambda number: "Allumez " + ", puis ".join(f"la case {2 ** k}" for k in (3, 2, 1, 0) if number >> k & 1) + f" : le total est {number}."      # noqa: E731
    scene = lambda n, number: {"scene_id": n, "narration_text": lit(number),      # noqa: E731
                               "show": {"piece": "BIT_VALUES", "need": "happens", "state": {"number": number, "bits": 4}, "idea": "i", "sees": "s", "result": "r"}}
    grows = [scene(1, 1), scene(2, 3), scene(3, 5)]
    if not show.show_problems(grows, "electronics", in_series=True):
        problems.append("the same cases in three scenes pass")
    grows[0] = {**grows[0], "show": {**grows[0]["show"], "piece": "CHIP_ZOOM", "need": "inside", "state": {"switches": 24}}}
    if show.show_problems(grows, "electronics", in_series=True):
        problems.append(f"a piece growing in a series is sent back: {show.show_problems(grows, 'electronics', in_series=True)}")
    # out of a series the rule is the same now
    if not show.show_problems(grows + [scene(4, 6)], "electronics", in_series=True) or not show.show_problems([scene(1, 1), scene(2, 1)], "electronics", in_series=True):
        problems.append("four times the same piece, or the same values again, pass in a series")
    part = {"next_question": "Et après ?"}
    ends = grows[:2] + [{**grows[2], "narration_text": lit(5) + " La prochaine vidéo montre la suite."}]
    curve = {**grows[0], "show": {**grows[0]["show"], "piece": "TIMING_DIAGRAM"}}
    if show.series_problems(ends, part) or not show.series_problems(grows, part) or not show.series_problems([curve] + ends[1:], part) \
            or not show.series_problems([ends[0]] + [{**s, "narration_text": "Et donc ?"} for s in grows[1:]] + ends[2:], part):
        problems.append("the opening, the questions or the next part's announcement")
    wired = {**grows[1], "narration_text": "Il donne 22,7 mA dans 220 Ω, soit 5 V sur 220 Ω.",
             "show": {**grows[1]["show"], "piece": "BUILT", "state": {"parts": ["BATTERY", "MOSFET"], "change": "x"}}}
    said = " ".join(show.series_problems([ends[0], wired, ends[2]], part))
    if "TRANSISTOR_SWITCH" not in said or "no calculation" not in said:
        problems.append(f"a transistor wired and calculated for a beginner: {said}")
    chip = lambda volts: [{**grows[0], "narration_text": f"À {volts}, le courant passe.",      # noqa: E731
                           "show": {**grows[0]["show"], "piece": "CHIP_ZOOM", "need": "inside", "state": {"switches": 96}}}]
    if not show.show_problems(chip("3,3 V"), "electronics") or show.show_problems(chip("5 V"), "electronics"):
        problems.append("the voice says 3,3 V over a drawing that writes 5 V")
    return report("4. a piece may grow, never replay; opening, questions, next part, one supply", problems)


def case_ready_drawings():
    """The Moon's run and the processor's part 3 (2026-12-24): only ready drawings."""
    problems, ready = [], show.ready_names("economics")
    if not {"TAX_BRACKETS", "PERCENT_STEPS", "AMOUNT_SPLIT"} <= set(ready) or "BUILT" in ready:
        problems.append(f"the drawings offered: {sorted(ready)}")
    named = lambda *shows: {"subject": "x", "parts": [{**PART("a"), "shows": list(shows)}, {**PART("b"), "shows": ["TAX_BRACKETS"]}]}      # noqa: E731
    if series.plan_problems(named("TAX_BRACKETS"), ready=ready) or not series.plan_problems(named("DRAGON"), ready=ready) or not series.plan_problems(named(), ready=ready):
        problems.append("a part planned with a drawing that does not exist, or none")
    if not series.same_drawing(named("TAX_BRACKETS")) or series.same_drawing(named("LOAN")):
        problems.append("two parts on one drawing are not asked to be joined")
    good = {"learning_outline": ["a", "b", "c", "d"], "pictures": ["AMOUNT_SPLIT", "TAX_BRACKETS", "TAX_BRACKETS", "SUMMARY_FLOW"]}      # four beats: one minute at least (2026-12-27)
    if series.outline_problems(good, ready) or not series.outline_problems({**good, "pictures": ["AMOUNT_SPLIT", "BUILT", "TAX_BRACKETS", "SUMMARY_FLOW"]}, ready) \
            or not series.outline_problems({"learning_outline": ["a"] * 4, "pictures": ["TAX_BRACKETS"] * 4}, ready) or not series.outline_problems({"learning_outline": ["a"] * 3, "pictures": ["AMOUNT_SPLIT", "TAX_BRACKETS", "SUMMARY_FLOW"]}, ready) or not series.outline_problems({**good, "pictures": None}, ready):
        problems.append("the outline's pictures are not checked")
    if "BUILT" in show.show_rules("economics", built=False) or "\n- TAX_BRACKETS:" not in series.outline_note({"series": {**PART("a"), "subject": "x", "part": 1, "of": 2}}, ready):
        problems.append("a built drawing is still offered, or the list is not given")
    scene = lambda n, piece: {"scene_id": n, "narration_text": "mot " * 30, "duration_sec": 12, "show": {"piece": piece, "state": {}}}      # noqa: E731
    closing = scene(1, "SUMMARY_FLOW")
    closing["show"]["state"] = {"parts": [{"picture": "primes", "label": "c = 2 + 3"}, {"picture": "symbol", "symbol": "5", "label": "résultat"}]}
    if "not of this subject" not in " ".join(show.show_problems([closing], "electronics")) or "not of this subject" in " ".join(show.show_problems([closing], "math")):
        problems.append("the grid of the primes closes a video on code")
    if not show.undrawable([scene(1, "BUILT")], "economics", built=False):
        problems.append("a built drawing passes in a part of a series")

    # a ready drawing is put on the voice, word for word, by the program (the tax run of 2026-12-24)
    tax = {"scene_id": "1", "duration_sec": 12, "narration_text": "Voici 30 000 euros à taxer. Les premiers euros coulent dans le premier bac : onze mille six cents euros. À zéro pour cent, cela fait zéro euro d'impôt.",
           "show": {"piece": "TAX_BRACKETS", "state": {"brackets": [[0, 0], [11600, 11], [29579, 30]], "income": 30000, "filled": 1}}}
    replies = [{"scenes": [{"scene_id": "1", "title": "Le premier bac", "steps": ["Voici", "l'argent se verse", "onze mille", "zéro euro"]}]}, {"scenes": [{"scene_id": "1", "title": "Le premier bac", "steps": ["Voici", "Les premiers euros coulent", "dans le premier", "bac"]}]}]
    asked = []
    out = placed.place([tax, scene(2, "PHOTO")], lambda p: (asked.append(p), replies[len(asked) - 1])[1])
    acts = out["1"].model_dump(mode="json")["actions"] if "1" in out else []
    if set(out) != {"1"} or len(asked) != 2 or [a["state"]["step"] for a in acts] != [1, 2, 3, 4] or not 3 < acts[1]["at"] < 5 or not acts[2]["cue"].startswith("onze mille") or not acts[3]["cue"].startswith("zéro euro") or "11 600 €" not in asked[0]:
        problems.append(f"the steps are not put on their words: {acts}")
    table = {"scene_id": 2, "narration_text": "x", "show": {"piece": "TABLE", "state": {"columns": ["a", "b"], "rows": [["11 600 €", "0 €"], ["17 979 €", "1 978 €"], ["421 €", "126 €"]]}}}
    whole = {**tax, "show": {"piece": "TAX_BRACKETS", "state": {**tax["show"]["state"], "filled": 3}}}
    if not placed.repeated_table([whole, table]) or placed.repeated_table([scene(1, "PHOTO"), table]):
        problems.append("a table that repeats the drawing before it passes, or a new one does not")
    if "11 600 €" not in str(placed.told(tax, {"visual_brief": out["1"].model_dump(mode="json")})["what appears"][2]):
        problems.append("the reviewer is not told what the step shows")
    from app.pieces import show as shows
    if not shows.goes_on(("TAX_BRACKETS", {"already": 1})) or shows.goes_on(("TAX_BRACKETS", {"filled": 1})) or shows.goes_on(("LAMPS", {"already": 1})):
        problems.append("a drawing that goes on is taken for a repeated one, or the reverse")
    on = {**tax, "narration_text": "On continue de verser : 17 979 euros vont dans le deuxième bac. Cela fait mille neuf cent soixante-dix-huit euros d'impôt.", "show": {"piece": "TAX_BRACKETS", "state": {**tax["show"]["state"], "already": 1, "filled": 2}}}
    if placed.cues({"steps": ["On continue", "17 979 euros", "vont dans", "deuxième bac"]}, on, placed.steps_of(on))[0] != [0, 1, 4, 14]:
        problems.append("the tank waits while the voice pours, or an amount comes before it is said")
    lens = {"scene_id": "3", "duration_sec": 12, "narration_text": "Sur le papier, la lettre mesure 4 millimètres. À travers la loupe, vous la voyez 5 fois plus grande. Pourtant, sur la feuille, elle fait toujours 4 millimètres.",
            "show": {"piece": "MAGNIFIER", "state": {"kind": "real", "focal": 5, "size": 4}}}
    early, right = ({"steps": ["Sur le papier", words, "Pourtant"]} for words in ("la lettre mesure", "À travers la loupe"))      # given too early: brought to its clause
    if any(placed.cues(given, lens, placed.steps_of(lens))[0] != [0, 8, 19] for given in (early, right)):
        problems.append(f"the drawing comes after the clause that speaks of it: {placed.cues({'steps': ['Sur le papier', 'À travers la loupe', 'Pourtant']}, lens, placed.steps_of(lens))}")
    glass = {**lens, "narration_text": "Plaçons une loupe à 5 centimètres de la lettre. La lumière se plie. Vous la voyez 5 fois plus grande qu'à 25 centimètres.", "show": {"piece": "MAGNIFIER", "state": {"kind": "glass", "focal": 5}}}
    if "drawing's order" not in (placed.unsaid(glass) or "") or placed.unsaid(lens):
        problems.append(f"steps told in another order pass: {placed.unsaid(glass)} / {placed.unsaid(lens)}")
    film = {"narration_text": "Une loupe grossit-elle l'objet ou son image ? Observons cette lettre A imprimée. À 50 centimètres, elle paraît petite.",
            "show": {"piece": "MAGNIFIER", "sees": "Une lettre vue de plus en plus près"}, "film": {"shots": ["A person reading a book"], "over": "Une loupe grossit-elle l'objet ou son image ? Observons cette lettre A imprimée."}}
    if show.film_fitted(film)["film"]["over"] != "Une loupe grossit-elle l'objet ou son image ?":
        problems.append(f"the film hides the drawing the voice points at: {show.film_fitted(film)['film']['over']}")
    if placed.too_long(tax) or not placed.too_long({**tax, "narration_text": "mot " * 120}):
        problems.append("a voice longer than its drawing passes")
    return report("6. only ready drawings, put on the voice by the program", problems)


def case_one_idea():
    """Part 1 on the processor lost the user on a second idea (the disk, « 50 43 51 »), 2026-12-22."""
    problems = []
    two = {**PART("a"), "idea": "Le carré est plein de transistors, sans pièce mécanique ni rangement de fichiers."}
    if not series.plan_problems({"subject": "x", "parts": [two]}) or series.plan_problems(PLAN):
        problems.append("an idea that also says what the thing is not passes, or a right one is sent back")
    scene = lambda text, piece, state: {"scene_id": 1, "narration_text": text, "show": {"piece": piece, "state": state}}      # noqa: E731
    said = lambda *a: " ".join(show.series_problems([scene(*a)], {}))      # noqa: E731
    if "mémoire" not in said("Le disque garde le fichier, le processeur est vide.", "POWER_CUT", {"text": "2+3"}):
        problems.append("« mémoire » written on screen and never said passes")
    if said("Le disque garde le fichier ; la mémoire et le microprocesseur sont vides, le courant est coupé.", "POWER_CUT", {"text": "2+3"}):
        problems.append("a drawing whose words are said is sent back")
    right = "Le transistor et la lampe : sa commande à 0 V, le courant est bloqué ; à 5 V, il passe."
    if said(right, "TRANSISTOR_SWITCH", {}):
        problems.append(f"a right scene is sent back: {said(right, 'TRANSISTOR_SWITCH', {})}")
    for wrong, why in ((" Aucune pièce ne bouge.", "nothing moves"), (" Il n'est ni roue ni disque.", "ni ... ni"), (" En 1971, Intel le vend.", "date")):
        if why not in said(right + wrong, "TRANSISTOR_SWITCH", {}):
            problems.append(f"passes: {wrong}")
    film = {"shots": ["a"], "over": "b"}
    first = lambda text: " ".join(show.series_problems([{**scene(text, "CHIP_ZOOM", {"switches": 24}), "film": film}], {}))      # noqa: E731
    if "after the answer" not in first("Voici un carré plein de minuscules interrupteurs. Qu'y a-t-il dedans ?") or "after the answer" in first("Un carré. Qu'y a-t-il dedans ? On l'agrandit, et une foule de petites choses apparaît, bien alignées."):
        problems.append("the question asked after its answer")
    if "TRANSISTOR_SWITCH" not in said("La lampe.", "BUILT", {"parts": ["BATTERY", "SWITCH", "LAMP"], "change": "on ferme, la lampe s'allume, on ouvre"}) \
            or show.electronics.PIECES["TRANSISTOR_SWITCH"].problem({"by": "hand"}):
        problems.append("the ordinary switch has its large picture")
    if "to conclude" not in " ".join(show.series_problems([scene("a", "BUILT", {}), scene("mot " * 60, "BUILT", {})], {})):
        problems.append("an end that says the same thing over and over passes")
    texts = [i["s"] for l in show.electronics.PIECES["POWER_CUT"].draw({"text": "2+3"}, 1700, 720)["layers"] for i in l["items"] if i["k"] == "text"]
    if {"50", "43", "51"} & {str(t) for t in texts} or "2" not in texts:
        problems.append("the codes are back in the power cut")
    chip = [i for l in show.electronics.PIECES["CHIP_ZOOM"].draw({"switches": 96}, 1700, 720)["layers"] for i in l["items"] if i.get("blink")]
    arrows = lambda more: sum(bool(i.get("arrow")) for l in show.story.PIECES["SUMMARY_FLOW"].draw(      # noqa: E731
        {"parts": [{"picture": "switch", "label": "a"}, {"picture": "lamp", "label": "b", **more}]}, 1500, 600)["layers"] for i in l["items"])
    if not chip or arrows({}) != 1 or arrows({"apart": True}) != 0:
        problems.append("the chip's switches are still, or a part set apart keeps its arrow")
    # SAME_DEMO, on the very sentences of part 1 v5 (2026-12-23)
    v5 = [scene("Quand l'un s'ouvre, le courant est coupé et sa lampe reste éteinte. Quand il se ferme, le courant circule et la lampe s'éclaire.", "CHIP_ZOOM", {"switches": 24}),
          scene("Sa commande est à 0 V : le courant est bloqué et la lampe reste éteinte. À 5 V : le courant passe et la lampe s'allume.", "TRANSISTOR_SWITCH", {})]
    once = [scene("On l'agrandit : une foule de transistors.", "CHIP_ZOOM", {"switches": 24}), v5[1]]
    if "off then on" not in " ".join(show.series_problems(v5, {})) or "off then on" in " ".join(show.series_problems(once, {})):
        problems.append("the same demonstration twice passes, or once is sent back")
    if "4 at most" not in said("interrupteur " * 5, "CHIP_ZOOM", {"switches": 24}):
        problems.append("« interrupteur » said without end passes")
    filmed = lambda shot: show.film_problem({**scene("Un deux trois quatre cinq six sept huit. Neuf.", "CHIP_ZOOM", {}), "film": {"shots": [shot], "over": "Un deux trois quatre cinq six sept huit."}}, True) or ""      # noqa: E731
    if "taken off" in filmed("A desktop tower with its side open") or "take one thing off" not in filmed("A hand lifting the cooling fan off the tower"):
        problems.append("a film that uncovers something passes")
    glass = lambda text, **state: placed.unsaid(scene(text, "MAGNIFIER", {"kind": "glass", "focal": 5, **state})) or ""      # noqa: E731
    right = "À 25 centimètres, la lettre est petite. Avec la loupe, à cinq centimètres, la lumière se plie. On la voit nette, cinq fois plus grande."
    if glass(right) or "« 25 cm »" not in glass("La lettre de 25 millimètres est là. À 5 cm, on la voit 5 fois plus grande.") or "« 5 fois »" not in glass("À 25 cm puis à 5 cm."):
        problems.append(f"a figure its drawing writes and the voice never says (or says in another unit) passes, or a right text is sent back: {glass(right)}")
    two = [scene(right, "MAGNIFIER", {"kind": "glass", "focal": 5}), scene(right, "MAGNIFIER", {"kind": "real", "focal": 10})]
    if "the same glass" not in " ".join(show.series_problems(two, {})) or "question is not asked" not in " ".join(show.series_problems(two, {"question": "Pourquoi ?"})):
        problems.append("two different glasses in one video, or a video that never asks its question, pass")
    menu = show.show_menu("electronics")
    if "2 0 V on" not in menu and "2 the command at 0 V" not in menu:
        problems.append("the script's list does not say what the drawings do, step by step")
    return report("5. one idea, every written word said, no code, living switches", problems)


if __name__ == "__main__":
    sys.exit(0 if all([case_plan(), case_file(), case_told(), case_pieces(), case_one_idea(), case_ready_drawings(), case_whole_titles()]) else 1)
