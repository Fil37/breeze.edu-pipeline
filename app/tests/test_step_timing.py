"""Each step on the word that says it (the user, 2026-12-23: « l'image ne suit pas les paroles »), on the real texts of part 2; and the
closing picture's values true (« 0 1 » then 5 made a wrong sum)."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app.agent.agent004_visualbriefgenerator import steps_on_words            # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief, find_cue, narration_words            # noqa: E402
from app.pieces import DRAWN, story, timing            # noqa: E402

FIVE = ("Prenons à présent quatre cases. Elles valent huit, quatre, deux et un. Pour écrire cinq, allumez la case quatre et la case un. "
        "Les deux autres restent éteintes. Les valeurs des cases allumées s'additionnent : quatre plus un donne bien cinq.")
FIFTEEN = "Si elles sont toutes éteintes, ces quatre cases affichent zéro. Si elles sont toutes allumées, huit plus quatre plus deux plus un font quinze."
RIGHT = "La case de droite vaut un. Celle d'à côté vaut le double, deux. La suivante vaut quatre. Allumez la case deux et la case un : deux plus un font trois."

PAIR = "Plaçons deux lampes côte à côte. La première vaut un. La suivante vaut le double, donc deux. Si vous allumez les deux lampes, deux plus un font trois."

PASSES = ("Pour composer le nombre 5, on parcourt la rangée de gauche à droite. La case 8 reste à zéro. La case 4 passe à un. La case 2 reste à zéro. "
          "La case 1 passe à un. On additionne ensuite les cases actives : 4 plus 1 est égal à 5. Cela s'écrit donc 0101.")

PUT = ("Mettons deux lampes côte à côte. La case de droite vaut un, celle de gauche vaut deux. Chaque case allumée ou éteinte s'appelle un bit. "
       "Allumez la case deux, puis la case un : les deux lampes ensemble donnent deux plus un, soit trois.")


def main():
    problems = []
    for text, state, side, wanted in (
            (FIVE, {"number": 5, "bits": 4}, "left", ["prenons", "huit", "quatre", "deux", "un", "quatre", "un", "donne"]),
            (FIFTEEN, {"number": 15, "bits": 4}, None, ["si", "huit", "quatre", "deux", "un", "font"]),
            (PASSES, {"number": 5, "bits": 4}, None, ["pour", "4", "1", "égal"]),
            (PASSES.replace("passe à un", "passe à 1"), {"number": 5, "bits": 4}, None, ["pour", "4", "1", "égal"]),
            (PUT, {"number": 3, "bits": 2}, "right", ["mettons", "un", "deux", "deux", "un", "donnent"]),
            (PAIR, {"number": 3, "bits": 2}, "right", ["plaçons", "un", "deux", "deux", "un", "font"]),
            (RIGHT, {"number": 3, "bits": 3}, "right", ["la", "un", "deux", "quatre", "deux", "un", "font"])):
        words = [w for _, w in narration_words(text)]
        got, steps = timing.bit_steps(state, text)
        if got.get("worths") != side or [words[i] for i in steps] != wanted or steps != sorted(steps):
            problems.append(f"{state}: {got.get('worths')} {[words[i] for i in steps]}, expected {side} {wanted}")
        layers = len(DRAWN["BIT_VALUES"].draw(got, 1500, 640)["layers"])
        if layers != len(steps):
            problems.append(f"{state}: {layers} layers for {len(steps)} steps")
    # named by the sum only (part 2, 2026-12-24): lit when the voice lights them, not 8 s later
    summed = ("Voici deux lampes, toutes les deux à 0. Sous chacune, il y a une valeur fixe : 1 à droite, 2 à gauche. Maintenant, les deux lampes passent à 1, "
              "l'une après l'autre, de gauche à droite. On additionne alors leurs valeurs : 2 plus 1, ça fait 3.")
    words, steps = [w for _, w in narration_words(summed)], timing.bit_steps({"number": 3, "bits": 2}, summed)[1]
    if timing.bit_steps({"number": 3, "bits": 2}, summed)[0].get("worths") != "right" or words[steps[3]] != "passent" or not steps[3] < steps[4] <= steps[3] + 2 or words[steps[5]] != "fait":
        problems.append(f"cases named by the sum only: {[words[i] for i in steps]}")
    from app.render import look
    line = "Sous chacune, il y a une valeur fixe : 1 à droite, 2 à gauche."
    if look.said_lines(line, [(k * 0.4, w) for k, w in enumerate(re.findall(r"\w+", line))], 6)[0][2].endswith(":"):
        problems.append("a line is judged at its colon, before what it announces")
    if "ABOVE" not in str(timing.bit_problem({"number": 3, "bits": 2}, summed)) or "ONCE" not in str(timing.bit_problem({"number": 3, "bits": 2}, summed.replace("Sous", "Au-dessus de"))):
        problems.append("the worths said under the cases, drawn above them")
    from app.agent.agent010_html_renderer import normalize_text_for_tts, said_at
    heard = narration_words(normalize_text_for_tts("Les deux lampes passent à 1, l'une après l'autre."))
    if said_at(heard, "à 1 l") is None or said_at(heard, "à 1 l") != said_at(heard, "à 1"):
        problems.append("a cue cut on « l' » is not found in the voice")
    each = "Voici deux cases. Leurs valeurs : 1 à droite, 2 à gauche. La case 2 passe à 1, puis la case 1 passe à 1 : 2 plus 1 font 3."
    words, steps = [w for _, w in narration_words(each)], timing.bit_steps({"number": 3, "bits": 2}, each)[1]
    if [words[i - 1] for i in steps[3:5]] != ["case", "case"] or timing.bit_problem({"number": 3, "bits": 2}, each):
        problems.append(f"« la case 2 passe à 1 »: {[words[i] for i in steps]}")
    if not timing.words_decide("BIT_VALUES") or timing.words_decide("LAMPS"):
        problems.append("who corrects a drawing that follows the words")
    # the reviewer moved the steps and took their words off: put back
    from app.agent.agent005_educationqa import put_back
    moved = {"scene_id": "3", "connections": [], "text_overlay": {"title": "t"}, "entities": [
        {"id": "b", "type": "BIT_VALUES", "position": "CENTER", "initial_state": {"number": 5, "bits": 4}}],
        "actions": [{"at": at, "action": "set_state", "target": "b", "state": {"step": n}} for n, at in ((1, 0.2), (2, 8.4), (3, 12.9), (4, 14.6))]}
    put_back(moved, {"narration_text": FIVE, "duration_sec": 16})
    if len(moved["actions"]) != 8 or not all(a.get("cue") for a in moved["actions"][1:]):
        problems.append(f"the steps are not put back after the review: {moved['actions']}")
    # one case alone, then the other, then both: the drawing does not play that; the script is asked again, and never drawn too early
    alone = ("Plaçons deux cases côte à côte. La case de droite vaut un, et celle de gauche vaut deux. Si vous allumez la première, vous obtenez un. "
             "Si vous allumez seulement la deuxième, vous obtenez deux. Et si vous allumez les deux ensemble, le total donne trois.")
    if not timing.bit_problem({"number": 3, "bits": 2}, alone) or timing.bit_problem({"number": 5, "bits": 4}, FIVE) or timing.bit_problem({"number": 3, "bits": 2}, PAIR):
        problems.append("a voice the drawing cannot follow passes, or a right one is refused")
    data = {"entities": [{"id": "b", "type": "BIT_VALUES", "initial_state": {"number": 3, "bits": 2}}], "actions": []}
    timing.on_the_words(data, alone, 20)
    cues = [a.get("cue", "") for a in data["actions"]]
    if len(cues) != 6 or not cues[3].startswith("allumez les deux") or not cues[5].startswith("total donne trois"):
        problems.append(f"cases lit together: {cues}")
    from app.pieces import show
    part = {"next_question": None}
    if "avec assez de cases" not in " ".join(show.series_problems([{"scene_id": 1, "narration_text": "On écrit n'importe quel nombre."}], part)) \
            or "avec assez de cases" in " ".join(show.series_problems([{"scene_id": 1, "narration_text": "Avec assez de cases, on écrit n'importe quel nombre."}], part)):
        problems.append("« n'importe quel nombre » with four cases")
    down = lambda text: "goes down" in " ".join(show.series_problems([{"scene_id": 1, "narration_text": text}], part))      # noqa: E731
    if not down("Ajoutons des cases en continuant de doubler : 8, 4, 2 et 1.") or down("En doublant à chaque fois : 1, 2, 4, 8.") or down("Quatre cases : 8, 4, 2 et 1."):
        problems.append("« en doublant : 8, 4, 2, 1 »")
    # the video the user saw: the case lit on « éteintes les valeurs », 2 s after its word
    brief = SceneVisualBrief.model_validate({"scene_id": "3", "connections": [], "text_overlay": {"title": "t"}, "entities": [
        {"id": "b", "type": "BIT_VALUES", "position": "CENTER", "initial_state": {"number": 5, "bits": 4}}], "actions": [
        {"at": 0.2, "action": "set_state", "target": "b", "state": {"step": 1}},
        {"at": 9.7, "action": "set_state", "target": "b", "state": {"step": 3}, "cue": "éteintes les valeurs"}]})
    actions = steps_on_words(brief, FIVE, 16).model_dump(mode="json")["actions"]
    words, before = narration_words(FIVE), 0
    for a in actions[1:]:
        i = find_cue(words, a["cue"], before)
        if i is None:
            problems.append(f"the cue of step {a['state']} is not in the voice: {a['cue']!r}")
            continue
        before = i
    if len(actions) != 8 or "un" != words[find_cue(words, actions[6]["cue"])][1] or not 7 < actions[6]["at"] < 9.5:
        problems.append(f"the case « un » does not light on its word: {actions[6]}")
    flow = lambda a, b: {"parts": [{"picture": "symbol", "symbol": a, "label": "bits"}, {"picture": "symbol", "symbol": b, "label": "nombre"}]}      # noqa: E731
    if not story.summary_problem(flow("0 1", "5")) or story.summary_problem(flow("0101", "5")) or story.summary_problem(flow("2+3", "5")):
        problems.append("a closing picture whose bits do not make its number passes, or a true one is refused")
    if timing.said(21) != ["vingt", "et", "un"] or timing.said(255) != ["deux", "cent", "cinquante", "cinq"] or timing.said(80) != ["quatre", "vingts"]:
        problems.append("numbers in letters")
    # the real part 1 (2026-12-23): the zoom 7 s after « agrandissons », the closing chip 3 s after « microprocesseur »
    def at_words(piece, state, text):
        found = timing.named_steps(piece, state, text)
        return [narration_words(text)[i][1] for _, i in sorted(found.items())]
    for piece, state, text, wanted in (
            ("CHIP_ZOOM", {"switches": 96}, "Agrandissons ce composant au microscope. Sa surface révèle un immense quadrillage.", ["agrandissons"]),
            ("CHIP_ZOOM", {}, "Qu'y a-t-il à l'intérieur de ce carré ? Si l'on zoome, on voit des interrupteurs.", ["zoome"]),
            ("HAIR_SCALE", {}, "Comparons un transistor à un cheveu. Vous pouvez aligner plus de 1 000 transistors dans sa largeur.", ["transistor", "plus"]),
            ("TRANSISTOR_SWITCH", {}, "Si vous appliquez 0 V sur la commande, le courant est bloqué. Dès que vous appliquez 5 V, le courant passe.", ["0", "5"]),
            ("TRANSISTOR_SWITCH", {}, "La commande passe de 0 V à 5 V et la lampe s'allume.", []),
            ("TRANSISTOR_SWITCH", {"by": "hand"}, "À 0 V rien ne passe dans le circuit. À 5 V le courant passe.", [])):
        if at_words(piece, state, text) != wanted:
            problems.append(f"{piece}: steps on {at_words(piece, state, text)}, expected {wanted}")
    opening = {"entities": [{"id": "c", "type": "CHIP_ZOOM", "initial_state": {}}], "actions": [{"at": 0, "action": "set_state", "target": "c", "state": {"step": 1}}]}
    timing.on_the_words(opening, "Au microscope, que voit-on ?", 5)
    if len(opening["actions"]) != 1:
        problems.append("the opening enlarges a chip its script keeps closed")
    end = {"parts": [{"picture": "symbol", "symbol": "0/5 V", "label": "0 V ou 5 V"}, {"picture": "switch", "label": "transistor"}, {"picture": "chip", "label": "microprocesseur"}]}
    if not timing.summary_problem_said(end, "Le carré est donc un microprocesseur, une grille de transistors.") or timing.summary_problem_said(end, "Des millions de transistors forment un microprocesseur."):
        problems.append("a closing picture said in another order passes, or a right one is refused")
    # the closing picture: its sentence before the announcement, the next question when it is said, nothing still for more than 8 s, the same twice
    from app.render import look
    for said, following in (("Les cases 4 et 1 allumées donnent la somme : elles écrivent 5, et c'est la réponse. Chaque case est un bit, et la rangée donne le nombre en binaire. Prochaine vidéo : comment le processeur lit un programme.",
                             "Comment le processeur lit un programme ?"),
                            ("Les cases allumées font une somme dans une ville de millions de transistors, ouverts ou fermés. Dans la prochaine vidéo, nous verrons : comment écrire un nombre ?", "Comment écrire un nombre ?")):
        last = {"connections": [], "entities": [{"id": "s", "type": "SUMMARY_FLOW", "position": [0, 0, 0], "initial_state": {"parts": [{"picture": "symbol", "symbol": "0101", "label": "cases allumées"}, {"picture": "symbol", "symbol": "5", "label": "la somme"}], "sentence": "x"}}],
                "actions": [{"at": t, "action": "set_state", "target": "s", "state": {"step": k}} for k, t in ((1, 1), (2, 2), (3, 17))]}
        seconds, runs = len(said.split()) / 2.6, []
        for _ in (1, 2):
            timing.on_the_words(last, said, seconds)
            runs.append(json.dumps(last, sort_keys=True))
        order = [a["state"]["step"] for a in sorted(last["actions"], key=lambda a: a["at"])]
        if order != [1, 2, 3, 4] or last["entities"][0]["initial_state"].get("next") != following or runs[0] != runs[1]:
            problems.append(f"the closing picture: steps {order}, next {last['entities'][0]['initial_state'].get('next')!r}, same twice: {runs[0] == runs[1]}")
        if look.still_line("5", last, seconds + 0.6, seconds, look.estimated_words(said, seconds)):
            problems.append("the closing picture stays still")
    if not look.still_line("5", {**last, "actions": last["actions"][:1]}, 20, 19, look.estimated_words("un mot " * 25, 19)):
        problems.append("a still screen is not seen before the voice")
    bits = lambda sid, number, text: {"scene_id": sid, "narration_text": text, "show": {"piece": "BIT_VALUES", "state": {"number": number, "bits": 3}}}      # noqa: E731
    lamp = {"scene_id": 1, "narration_text": "La lampe s'allume.", "show": {"piece": "TRANSISTOR_SWITCH", "state": {}}}
    told = lambda *scenes: " ".join(show.series_problems(list(scenes), {}))      # noqa: E731
    if "both write 3" not in told(lamp, bits(2, 3, "Chaque case est une lampe."), bits(3, 3, "x")) or "both write" in told(lamp, bits(2, 3, "Chaque case est une lampe."), bits(3, 5, "x")):
        problems.append("the same number written twice passes, or two numbers are refused")
    if "from a lamp to cases" not in told(lamp, bits(2, 3, "Deux cases valent 2 et 1.")) or "from a lamp to cases" in told(lamp, bits(2, 3, "Chaque case est une lampe.")):
        problems.append("the lamps become cases without a word, or a right link is refused")
    scene = {"narration_text": "Quand vous ouvrez un ordinateur, vous découvrez une grande carte électronique et un petit carré métallique au centre. Mais qu'y a-t-il dedans ?",
             "film": {"shots": ["An open desktop computer on a desk.", "Close-up on the flat metallic square in the center of the board."],
                      "over": "Quand vous ouvrez un ordinateur, vous découvrez une grande carte électronique et un petit carré métallique au centre."}}
    from app import series
    from app.render import footage
    if len(show.film_fitted(scene)["film"]["shots"]) != 2 or "bare processor" not in footage.shots_prompt(scene["film"]["shots"]) or "bare processor" in footage.shots_prompt(["A dam."]):
        problems.append("the film loses its close-up, or hides the processor under its cooler")
    if series.title("Le carré ? | Microprocesseurs 1/6", {"series": {"part": 1, "of": 6}}) != "Le carré ? | Microprocesseurs (1/6)":
        problems.append(f"the place in the series twice: {series.title('Le carré ? | Microprocesseurs 1/6', {'series': {'part': 1, 'of': 6}})}")
    black = {**scene, "narration_text": "Sur la carte, un petit carré noir est au centre de tout, bien visible. Qu'y a-t-il dedans ?"}
    if "grey metal" not in str(show.film_problem(black, True)) or "grey metal" in str(show.film_problem(scene, True)):
        problems.append("« un carré noir » over a metal lid passes, or a right text is refused")
    from app.pieces import choice
    if "Busicom" in choice.photo_shows("david hilbert") or "Hilbert" not in choice.photo_shows("david hilbert"):
        problems.append("a photo is not told as what it shows")
    from app.agent import ask_json
    answers = iter(['{"a": 1 "b": 2}', '{"a": 1}'])
    if ask_json(lambda prompt: next(answers), "p") != {"a": 1}:
        problems.append("a badly formed answer is not asked again")
    print(("FAIL  " if problems else "PASS  ") + "each step on the word that says it")
    for p in problems:
        print("      problem:", p)
    return not problems


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
