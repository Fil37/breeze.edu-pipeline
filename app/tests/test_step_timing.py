"""Each step on the word that says it (the user, 2026-12-23: « l'image ne suit pas les paroles »), on the real texts of part 2; and the
closing picture's values true (« 0 1 » then 5 made a wrong sum)."""
import os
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
