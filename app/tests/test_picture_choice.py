"""Which picture, when (2026-12-23): every tool of a subject is offered, by what the viewer needs; a choice that does not answer the
need is sent back; a real thing is short, alone, then explained; a photo reaches the renderer; what was missing is remembered."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app.agent.agent004_visualbriefgenerator import alone_as_written            # noqa: E402
from app.models.visual_brief_schema import ComponentType, SceneVisualBrief            # noqa: E402
from app.pieces import choice, show            # noqa: E402

# icons kept for the old videos (decorative, or drawn by an OBJECT now), parts of the program's own layouts, and the language channel's piece
NOT_OFFERED = {"PEDAL_CRANK", "SPROCKET", "CHAIN_LINK", "WIRE_BUS", "EARTH_GROUND", "WATER_TANK", "PIPE_VALVE", "COINS", "SCALE", "BANK", "CART",
               "TRENDING_UP", "TRENDING_DOWN", "SENTENCE"}


def scene(sid, piece, state, need, text="Voici la pièce."):
    return {"scene_id": sid, "narration_text": text, "show": {"piece": piece, "state": state, "need": need, "sees": "x", "idea": "i", "result": "r"}}


def main():
    problems = []
    menus = {d: show.show_menu(d, "David Hilbert, Intel 4004") for d in show.DOMAIN_PIECES}
    left = {t.value for t in ComponentType if not any(t.value in m for m in menus.values())} - NOT_OFFERED - show.WORD_BOXES
    if left:
        problems.append(f"tools the writer never sees: {sorted(left)}: give each a subject (show.INSTRUMENTS, show.PARTS, choice.real_lines)")
    if "intel 4004" not in menus["electronics"] or "PHOTO:" in show.show_menu("electronics", "une lampe"):
        problems.append("the photos offered are not those of what the script talks about")
    for domain, menu in menus.items():
        if domain != "language" and [n for n in choice.NEEDS if f'NEED "{n}"' in menu][-1] != "recap":
            problems.append(f"{domain}: the list is not by need")

    cut = {"part": "mosfet-cutaway", "label": "Transistor"}
    good = [scene(1, "PART_3D", cut, "inside"), scene(2, "TRANSISTOR_SWITCH", {}, "happens")]
    if choice.problems(good, "electronics"):
        problems.append(f"a real thing, then its demonstration: {choice.problems(good, 'electronics')}")
    long = "mot " * (choice.STILL_WORDS + 1)
    for what, scenes, wanted in (
            ("no need", [{**good[1], "show": {"piece": "TRANSISTOR_SWITCH", "state": {}}}], '"need"'),
            ("a picture beside the need", [scene(1, "TIMELINE", {}, "happens")], "does not answer"),
            ("a real thing for too long", [scene(1, "PART_3D", cut, "look", long), good[1]], "words on a PART_3D"),
            ("a real thing explained by nothing", [good[1], scene(2, "PART_3D", cut, "look")], "explains nothing"),
            ("two real things in a row", [good[0], scene(2, "REAL_PART", {"part": "led"}, "look"), good[1]], "explains nothing"),
            ("three real things", [good[0], good[1], good[0], good[1], good[0], good[1]], "3 scenes on a real thing")):
        found = " ".join(choice.problems(scenes, "electronics"))
        if wanted not in found:
            problems.append(f"{what}: not sent back ({found or 'nothing'})")
    if not choice.photo_problem({"name": "Tintin"}) or choice.photo_problem({"name": "David Hilbert"}):
        problems.append("a photo nobody approved passes, or an approved one is refused")

    photo = choice.component(scene(1, "PHOTO", {"name": "David Hilbert", "label": "David Hilbert"}, "who")["show"])
    for name, state in ((photo["piece"], photo["state"]), ("PART_3D", cut)):
        brief = SceneVisualBrief.model_validate({"scene_id": "1", "connections": [], "text_overlay": {"title": "t"}, "entities": [
            {"id": "a", "type": name, "position": "CENTER", "initial_state": state},
            {"id": "b", "type": "TEX_FORMULA", "position": "TOP", "initial_state": {"latex": "x"}}], "actions": []})
        after = alone_as_written({"1": brief}, {"1": (name, state)})["1"]
        if [e.id for e in after.entities] != ["a"]:
            problems.append(f"{name} shares its scene: {[e.id for e in after.entities]}")
        if name == "PART_3D" and "turn" not in json.dumps(after.model_dump(mode="json")["actions"]):
            problems.append("the 3D part does not turn")
    if choice.wanted([{"scene_id": 2, "show": {"piece": "BUILT", "wanted": "une vue du circuit sous le microscope"}}, good[0]]) \
            != ["une vue du circuit sous le microscope (scene 2, montré à la place : BUILT)"]:
        problems.append("the picture that was missing is not remembered")
    # a real picture is called what it is, and none can be chosen without its names
    import re
    from app.render import commons
    offered = {w for line in choice.TURNING.values() for w in re.findall(r"[a-z][\w-]+", re.sub(r"\([^)]*\)", "", line))}
    offered |= set(re.findall(r"[a-z][\w-]+", re.sub(r"\([^)]*\)", "", choice.REAL_PART.split("one of ")[1].split(";")[0]))) | {n.casefold() for n, t in commons.load_index()["approved"].items() if t}
    if offered - set(choice.CALLED):
        problems.append(f"real pictures with no names in choice.CALLED: {sorted(offered - set(choice.CALLED))}")
    for piece, state, right in (("PART_3D", {"part": "ic-dip14", "label": "microprocesseur"}, False), ("PART_3D", {"part": "ic-dip14", "label": "Circuit intégré"}, True),
                                ("PHOTO", {"name": "Intel 4004", "label": "Intel 4004"}, False), ("PHOTO", {"name": "Intel 4004", "label": "Carte de la calculatrice Busicom"}, True),
                                ("PHOTO", {"name": "David Hilbert", "label": "David Hilbert"}, True)):
        if bool(show.undrawable([scene(1, piece, state, "look")], "electronics")) == right:
            problems.append(f"{piece} {state}: expected {'accepted' if right else 'refused'}")
    empty = scene(1, "LOGIC_CIRCUIT", {"inputs": [{"id": "a", "label": "A"}], "gates": [], "outputs": []}, "happens")
    if not show.undrawable([empty], "electronics") or show.undrawable([*good, scene(3, "BIT_VALUES", {"number": 0, "bits": 4}, "happens")], "electronics"):
        problems.append("a picture that cannot be drawn is not seen, or a right one is refused")
    print(("FAIL  " if problems else "PASS  ") + "which picture, when: every tool offered, by need")
    for p in problems:
        print("      problem:", p)
    return not problems


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
