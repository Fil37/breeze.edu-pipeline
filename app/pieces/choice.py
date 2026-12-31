"""
Which picture, when (the user, 2026-12-23: « l'idée est de savoir quoi mettre quand en ayant tout, pas de mettre un truc par
défaut parce qu'on n'a rien »). The script says for each scene what the viewer NEEDS here, then takes the tool made for it:
the list is given by need, with every tool of the subject in it (28 of the 131 types, the 3D parts and the real photos were
never offered). A real thing is shown alone, large, a few seconds; the drawing that explains it is the next scene.

  NEEDS                       need -> what the viewer asks himself
  REAL                        the pictures of real things, by subject (PHOTO: a Commons photo a person approved)
  need_of(name)               the needs a tool answers
  menu(domain, lines, about)  the writer's list, by need; `about`: the research and the outline (the photos of what they name)
  problems(scenes, domain)    a need missing, a tool that does not answer it, a real thing shown too long or explained by nothing
  component(show)             the script's choice as the renderer knows it (PHOTO -> OBJECT and its illustration)
  wanted(scenes)              the pictures the writer would have wanted: what to build next
"""

import json
import re

from app.short_text import shortened

NEEDS = {
    "look": "« ça ressemble à quoi ? »: a real thing the viewer has never seen, or does not recognise",
    "inside": "« il y a quoi dedans, et de quelle taille ? »: how it is made, its parts, its scale",
    "who": "« qui a trouvé ça ? »: a person, only when the video tells what that person found",
    "where": "« ça se passe où ? »: a place, a landscape and what moves through it",
    "happens": "« qu'est-ce qui se passe quand...? »: something acts, something changes: the heart of most videos",
    "amount": "« combien ? plus ou moins ? »: values compared, or changing with time",
    "when": "« dans quel ordre, quand ? »: only when the order of the dates is itself the idea",
    "rule": "« quelle est la règle exacte ? »: one relation, after it has been seen at work",
    "recap": "« donc, en une image ? »: the last scene",
}
TURNING = {
    "electronics": "resistor, led, diode, capacitor-ceramic, capacitor-electrolytic, transistor-to92, transistor-to220, ic-dip8, ic-dip14, pushbutton, "
                   "crystal, buzzer, potentiometer, inductor, pin-header, coil, plate-capacitor, mosfet-cutaway (a transistor cut open: source, gate, drain)",
    "physics_math": "bar-magnet, coil (with its iron core), pendulum, gears, piston-cutaway (cut open), plate-capacitor, magnifying-glass, torus",
    "math": "torus, coins (three piles, growing), magnifying-glass",
    "economics": "coins (three piles, growing), magnifying-glass",
}
LANDSCAPE = ('a place drawn with what moves through it: {"view": "water" or "volcano", "flows": [{"from": "sea", "to": "cloud", "kind": "vapour", '
             '"label": "Évaporation"}] (0 to 5; water: sun, sky, cloud, sea, land, plants, mountain, snow, river, ground, groundwater; volcano: sky, plume, '
             'crater, lava, cone, conduit, chamber, crust, surface; kind vapour, rain, water, ice, magma, gas or heat), "labels": ["sun"]}')
REAL_PART = ('an electronic part drawn as in the hand: {"part": one of resistor (with "value" in ohms: its colour bands), led, capacitor, electrolytic, transistor, '
             'diode, battery-9v, battery-aa, potentiometer, switch, pushbutton, motor, ldr, arduino-uno, breadboard; "label": "<its name in French>"}')
STILL = ("PHOTO", "PART_3D", "REAL_PART")      # nothing happens in them: short, then the drawing that explains
STILL_WORDS, STILL_SCENES = 24, 2

# what each tool answers; a tool not named here shows something happening
ANSWERS = {
    "PHOTO": ("look", "who"), "PART_3D": ("look", "inside"), "REAL_PART": ("look",), "LANDSCAPE": ("where", "happens"),
    "CHIP_ZOOM": ("inside", "look"), "HAIR_SCALE": ("inside", "amount"), "FPGA_GRID": ("inside", "happens"), "BREADBOARD": ("happens", "look"),
    "TIMELINE": ("when",), "TEX_FORMULA": ("rule",), "EQUATION_STEPS": ("rule", "happens"), "SUMMARY_FLOW": ("recap",),
    "BAR_CHART": ("amount",), "PIE_CHART": ("amount", "inside"), "POPULATION": ("amount",), "TABLE": ("amount", "rule"), "MAGNITUDE_BARS": ("amount",),
    "FRACTION_BAR": ("amount", "happens"), "SPEED_RACE": ("amount", "happens"), "UNIT_CONVERTER": ("amount", "rule"), "CONVERGENCE": ("amount", "happens"),
    "PRIME_STAIRS": ("amount", "happens"), "PRIME_BLOCKS": ("amount", "happens"), "BODE_PLOT": ("amount", "happens"), "SPECTRUM": ("inside", "happens"),
    "BUILT": ("happens", "amount", "inside"),
}


def need_of(name):
    return ANSWERS.get(name, ("happens", "amount", "rule", "inside"))


def photos_ready(about=""):
    """The names with a photo a person approved, among what the research and the outline talk about."""
    from app.render import commons
    words = set(re.findall(r"[\w-]+", str(about).casefold()))
    return [name for name, titles in commons.load_index()["approved"].items() if titles and set(name.casefold().split()) <= words]


# What each real picture may be CALLED: the label the viewer reads under it. A trial of 2026-12-23 put « microprocesseur » under a 14-leg logic chip and
# « Intel 4004 » under a photo of a whole calculator board, and paid five revisions (2.32 $) to be told so. Every object and photo that can be chosen
# is in this list (test_picture_choice.py): a new one cannot come in without its names.
CALLED = {
    "resistor": r"résist", "led": r"\bled\b|diode", "diode": r"diode", "capacitor-ceramic": r"condensateur", "capacitor-electrolytic": r"condensateur|chimique",
    "capacitor": r"condensateur", "electrolytic": r"condensateur|chimique", "transistor-to92": r"transistor", "transistor-to220": r"transistor|régulateur", "transistor": r"transistor",
    "ic-dip8": r"circuit intégré|boîtier|amplificateur|\baop?\b|555|minuteur", "ic-dip14": r"circuit intégré|boîtier|portes?\b", "pushbutton": r"bouton|poussoir", "switch": r"interrupteur",
    "crystal": r"quartz|oscillateur", "buzzer": r"buzzer|bipeur|haut-parleur", "potentiometer": r"potentiomètre", "inductor": r"bobine|inductance|self", "pin-header": r"connecteur|broches",
    "coil": r"bobine|solénoïde|électroaimant|inductance", "plate-capacitor": r"condensateur|armatures", "mosfet-cutaway": r"transistor|mosfet", "bar-magnet": r"aimant", "pendulum": r"pendule",
    "gears": r"engrenage|roues? dentée", "piston-cutaway": r"piston|cylindre|moteur", "magnifying-glass": r"loupe|lentille", "torus": r"tore|anneau", "coins": r"pièces|monnaie|argent|épargne|somme|euros?|piles?",
    "battery-9v": r"pile|batterie", "battery-aa": r"pile|batterie", "motor": r"moteur", "ldr": r"photorésistance|capteur", "arduino-uno": r"arduino|carte|microcontrôleur", "breadboard": r"plaque|platine|breadboard",
    # the photos, by the name they were approved under
    "intel 4004": r"carte|calculatrice|busicom", "to-92 transistor": r"transistor", "david hilbert": r"hilbert", "godfrey harold hardy": r"hardy",
}


def called_problem(what, label):
    """Why this real picture may not carry this label, or None."""
    names = CALLED.get(str(what or "").strip().casefold())
    if names is None or not str(label or "").strip() or re.search(names, str(label), re.I):
        return None
    return (f"« {label} » is not what « {what} » shows ({photo_shows(what) if ' ' in str(what) else 'the object itself, nothing else'}): call it what it is, or take the drawing that shows "
            f"« {label} » (a microprocessor: CHIP_ZOOM, never a chip with a few legs)")


def photo_shows(name):
    """What the approved photo shows, its file's title: « Intel 4004 » was a whole calculator board, over « voici son boîtier » (2026-12-23)."""
    from app.render import commons
    titles = {n.casefold(): t for n, t in commons.load_index()["approved"].items()}.get(str(name).casefold()) or [str(name)]
    return re.sub(r"^File:|\.\w{3,4}$", "", titles[0])


def real_lines(domain, about=""):
    lines = {}
    if domain in TURNING:
        lines["PART_3D"] = f'  PART_3D: a real object in 3D, turning on itself: {{"part": one of {TURNING[domain]}; "label": "<its name in French>"}}'
    if domain == "electronics":
        lines["REAL_PART"] = f"  REAL_PART: {REAL_PART}"
    if domain == "physics_math":
        lines["LANDSCAPE"] = f"  LANDSCAPE: {LANDSCAPE}"
    ready = photos_ready(about)
    if ready:
        lines["PHOTO"] = f'  PHOTO: the real photo of ONE precise person or device: {{"name": one of {", ".join(ready)}; "label": "<its name, as said>"}}; no other photo exists. What each one shows, and nothing else may be said of it: {"; ".join(f"{n}: « {photo_shows(n)} »" for n in ready)}'
    return lines


def menu(domain, lines, about=""):
    """`lines`: {tool: its line}. Each tool is described once, under the first need it answers, and named under the others."""
    lines = {**real_lines(domain, about), **lines}
    out = []
    for need, question in NEEDS.items():
        here = [n for n in lines if need_of(n)[0] == need]
        also = [n for n in lines if need in need_of(n)[1:] and n in ANSWERS]
        if here or also:
            out.append(f"NEED \"{need}\" {question}")
            out += [lines[n] for n in here]
            if also:
                out.append(f"  (also: {', '.join(also)})")
    return "\n".join(out)


RULES = """- CHOOSE IN THIS ORDER, for each scene: 1. what does the viewer need to understand HERE, in one question he would ask? That is
  "need": one of {needs}. 2. Which tool of the list answers THAT question best? Look at every tool under this need before choosing.
  3. Would another need, or another tool, attract and explain better? Then take it. Never a tool because it is usual or easy.
  "show" also gets "need" and "why": "<in French, 6 to 15 words: why this picture rather than another one>".
- A REAL THING ({still}) is shown when seeing it helps: the viewer has never seen it, its shape or its inside matters, or it is the
  one the video is about. It has its own scene, alone and large, {still_words} words at most, {still_scenes} such scenes at most in a video; the NEXT scene
  explains it with a drawing where something happens. A subject with nothing real to show has none: that is right too.
- If the best picture for a scene is not in the list, take the nearest one that is TRUE and says the idea, and add "wanted": "<in French: the
  picture you would have wanted>". Never fill a scene with a picture that does not answer its need.
"""


def rules():
    return RULES.format(needs=", ".join(f'"{n}"' for n in NEEDS), still=", ".join(STILL), still_words=STILL_WORDS, still_scenes=STILL_SCENES)


def component(show):
    """The script's "show", its piece as the renderer knows it."""
    if not isinstance(show, dict) or str(show.get("piece") or "").strip().upper() != "PHOTO":
        return show
    state = show.get("state") if isinstance(show.get("state"), dict) else {}
    name = " ".join(str(state.get("name") or "").split())
    return {**show, "piece": "OBJECT", "state": {"icon": "user" if show.get("need") == "who" else "cpu", "label": shortened(state.get("label") or name, 40),
                                                 "illustration": {"source": "commons", "query": name}}}


def photo_problem(state):
    from app.render import commons
    name = " ".join(str(state.get("name") or "").split())
    if name.casefold() not in {n.casefold() for n, titles in commons.load_index()["approved"].items() if titles}:
        return f"no approved photo of « {name} »: a name of the list as written there, or another picture (and say it in \"wanted\")"
    return called_problem(name, state.get("label"))


def problems(scenes, domain):
    """What the script is asked to fix about its choices."""
    found, still = [], []
    for k, scene in enumerate(scenes):
        show = scene.get("show")
        if not isinstance(show, dict) or not isinstance(show.get("piece"), str):
            continue                                   # said by show_problems
        sid, name, need = scene.get("scene_id"), show["piece"].strip().upper(), show.get("need")
        if need not in NEEDS:
            found.append(f"scene {sid}: \"need\" in \"show\": the question the viewer asks here, one of {', '.join(NEEDS)}")
        elif need not in need_of(name) and not (k == len(scenes) - 1 and need == "recap"):
            found.append(f"scene {sid}: {name} does not answer \"{need}\" ({NEEDS[need]}): it answers {' or '.join(need_of(name))}; change the picture, "
                         f"or the need if you named the wrong one")
        if name in STILL:
            still.append(str(sid))
            words = len(str(scene.get("narration_text") or "").split())
            following = scenes[k + 1].get("show") if k + 1 < len(scenes) else None
            if words > STILL_WORDS:
                found.append(f"scene {sid}: {words} words on a {name}, where nothing happens ({STILL_WORDS} at most): what to look at in it, then the next scene explains")
            if not isinstance(following, dict) or str(following.get("piece") or "").strip().upper() in STILL + ("TEX_FORMULA", "TIMELINE"):
                found.append(f"scene {sid}: a {name} shows the thing, it explains nothing: the next scene must show it at work, with a drawing that changes")
    if len(still) > STILL_SCENES:
        found.append(f"scenes {', '.join(still)}: {len(still)} scenes on a real thing ({STILL_SCENES} at most): keep those that help to understand")
    return found


def wanted(scenes):
    out = []
    for scene in scenes or []:
        show = scene.get("show") if isinstance(scene, dict) else None
        text = " ".join(str((show or {}).get("wanted") or "").split()) if isinstance(show, dict) else ""
        if text:
            out.append(f"{text} (scene {scene.get('scene_id')}, montré à la place : {show.get('piece')})")
    return out
