"""
What each scene SHOWS, chosen when the script is written (the chalk trial of 2026-12-07; DEMO_FIRST, 2026-12-22: on every
channel but the language one, whatever its theme. Until then only the theme "chalk", which no channel had, turned it
on, and electronics had no piece to choose from: its processor video was boxes repeating the voice).

The Riemann trials drew the pictures last: agent002 made a chronology, agent003 wrote the words with a free idea of a
picture (« deux silhouettes travaillent à deux tables »), and agent004 could only illustrate fixed words with what it
had: 9 scenes of zeros in trial 1, 6 timelines in trial 3, never a prime number on screen. Here the script picks,
for every scene, one thing to show from a closed list (a worked-out piece with its values, a TIMELINE, or one
formula), and the narration says what the viewer sees; agent004 then lays it out and invents nothing.

  drawn_channel(channel_id)   the channel shows before it says (settings.json "demo_first", or the theme chalk)
  show_menu(domain)           the list the script chooses from, with each piece's values
  show_problems(scenes, domain)   what is sent back to the script (a scene with nothing to show, an unknown piece,
                              values the piece refuses, the same picture over and over, too many timelines)
  shown_entities(show)        what agent004 must find in the scene's brief
"""

import json
import os
import re
import unicodedata

from app.pieces.draw import limits_of
from app.pieces import basics, choice, daily, economics, electronics, german, ideas, inverse, magnifier, maths, maxwell, motion, numbers, physics, story, timing

# the story's pieces (2026-12-15) carry the number theory; CONVERGENCE, MAGNITUDE_BARS and SUMMARY_FLOW serve every subject
EVERY_SUBJECT = {k: story.PIECES[k] for k in ("CONVERGENCE", "MAGNITUDE_BARS", "SUMMARY_FLOW")}
DOMAIN_PIECES = {"math": {**basics.PIECES, **ideas.MATHS, **story.PIECES, **numbers.PIECES, **maths.PIECES, **inverse.PIECES},
                 "physics_math": {**motion.PIECES, **ideas.NATURE, **maxwell.PIECES, **magnifier.PIECES, **physics.PIECES, **maths.PIECES, **inverse.PIECES, **EVERY_SUBJECT},
                 "electronics": {**electronics.PIECES, **ideas.CIRCUITS, "SUMMARY_FLOW": story.PIECES["SUMMARY_FLOW"]},
                 "economics": {**daily.PIECES, **ideas.MONEY, **economics.PIECES, **EVERY_SUBJECT}, "language": german.PIECES}
# the renderer's older worked-out drawings, chosen the same way (their values: agent004's STATES, checked by the schema)
INSTRUMENTS = {
    "electronics": {"LOGIC_CIRCUIT": "real logic gates wired together, 0 and 1 on the wires",
                    "TIMING_DIAGRAM": "logic signals step by step: a clock, a flip-flop, a counter",
                    "BODE_PLOT": "what a filter lets through, against the frequency",
                    "SPECTRUM": "a signal rebuilt from its harmonics",
                    "BREADBOARD": "a real assembly: the parts plugged in one by one with their wires, then switched on",
                    "MICROCONTROLLER": "one unit doing its instructions one after the other",
                    "FPGA_GRID": "a chip configured: its blocks filled, wired together, all at work at once"},
    "physics_math": {"FREE_BODY": "a body and the forces on it, to scale", "KINEMATICS": "a body moving: its path, its speed",
                     "COLLISION": "two bodies colliding", "OSCILLATOR": "a spring or a pendulum swinging",
                     "ORBIT": "a body on its orbit", "WAVE": "a wave travelling in its medium", "TIDES": "the Moon and the ocean",
                     "SPEED_RACE": "speeds compared on one track", "TUNNEL": "a particle through a wall it should not cross",
                     "UNIT_CONVERTER": "a value going from one unit to another"},
    "math": {"EQUATION_STEPS": "an equation solved line after line", "FRACTION_BAR": "fractions as parts of a bar",
             "TREE": "choices or chances as branches", "SET_DIAGRAM": "two sets and what they share",
             "POPULATION": "a share seen as people among a crowd"},
    "economics": {"BAR_CHART": "amounts as bars to one scale", "PIE_CHART": "the shares of a whole",
                  "POPULATION": "a share seen as people among a crowd", "GAME_MATRIX": "two players and what each one gains",
                  "TABLE": "a small account, line by line, its total worked out"},
}
# what a piece is for, as the script writer chooses it (its doc says the values)
WHAT = {
    **electronics.WHAT, **motion.WHAT, **magnifier.WHAT, **daily.WHAT, **basics.WHAT, **ideas.WHAT, **maxwell.WHAT, **inverse.WHAT,
    "FIELD_LINES": "the field around charges, a magnet or a current: its lines, worked out",
    "OPTICS": "light through a lens (its three rays and the image, for who knows them; a magnifying glass: MAGNIFIER) or bending from air into water",
    "GAS": "a gas in a cylinder: its particles, its pressure when it is heated or squeezed",
    "PV_CYCLE": "the work of an engine's cycle as an area, for who already reads a pressure-volume graph (how a fridge makes cold: HEAT_PUMP)",
    "INTERFERENCE": "light through two slits: bright and dark fringes",
    "DOPPLER": "why a siren passing by sounds high, then low: its waves crowded in front, stretched behind, two ears (rings and an arrow: no vehicle drawn)",
    "ATOM_SPECTRUM": "the levels of an atom, an arrow for each jump of an electron, the colour it gives",
    "MARKET": "how a price is set: buyers, sellers, where they meet; then a tax, a shortage or a capped price",
    "TAX_BRACKETS": "income tax by brackets: the income poured into one tank after the other, each with its rate, the tax of each and the whole",
    "BREAK_EVEN": "from how many sales a business starts earning: its costs against its sales",
    "COMPOUND": "savings growing year after year, the interest earning interest",
    "EXCHANGE": "changing one currency into another, and what a new rate changes",
    "PRIME_SIEVE": "which numbers are prime: the sieve of Eratosthenes crossing out the multiples, the primes left and counted",
    "PRIME_STAIRS": "how many primes up to x: the staircase π(x) against x / ln x and li(x)",
    "PRIME_BLOCKS": "the primes thin out: how many in each block of numbers, falling like 1 / ln x",
    "ZETA_LINE": "where the zeros of ζ lie: |ζ(1/2 + it)| touching zero, each zero landing on the critical line",
    "CONVERGENCE": "values going step by step towards one: the series 1 + 1/4 + 1/9 + ... reaching π²/6, a sum, a saving",
    "MAGNITUDE_BARS": "values thousands of times apart on a scale of powers of ten, or a count set against infinity",
    "SUMMARY_FLOW": "the closing picture: two to four small drawings joined by arrows, what led to what, nothing beside the video's idea (symbols of the steps; "
                    "values that are TRUE for the example: 0101 then 5, never « 0 1 » then 5: a viewer reads it as a sum that is wrong)",
    "COMPLEX_PLANE": ("a complex number as a point and an arrow; a product as a rotation, multiplying again and again "
                      "(the powers: 1, i, −1, −i), a sum, a conjugate, the n-th roots"),
    "POLYGON": "a polygon's sides, angles, area and perimeter (Pythagoras on a right triangle)",
    "MATRIX": "every point of the plane multiplied by a matrix: the grid bends (the voice says « on multiplie chaque point par M », never « la matrice étire »; its determinant as the area factor), or a product cell by cell",
    "VECTOR_FIELD": "mathematics, for who knows them: the arrows of a differential system and one path in its phase plane (never an electric or a magnetic field: TWO_FIELDS)",
    "SURFACE_3D": "a surface z = f(x, y) in 3D and its level curves",
}
TIMELINE = "TIMELINE"
FORMULA = "TEX_FORMULA"
BUILT = "BUILT"
# the parts a BUILT scene is made of, named to the script writer (the first trial, 2026-12-22, invented PROCESSOR and STOPWATCH)
GRAPHS = "AXES_GRAPH CURVE_PLOT BAR_CHART".split()       # no GAUGE: an icon beside a number, its needle never moves
PARTS = {
    "electronics": "BATTERY SWITCH LAMP LED RESISTOR POTENTIOMETER THERMISTOR LDR CAPACITOR INDUCTOR DIODE BJT MOSFET OPAMP NE555 MOTOR "
                   "BUZZER HEATER FUSE AMMETER VOLTMETER_PROBES POWER_SUPPLY FUNCTION_GENERATOR OSCILLOSCOPE SUPPLY_RAIL CHASSIS_MASS "
                   "SPEAKER PHOTODIODE ZENER_DIODE CRYSTAL D_FLIPFLOP OHMMETER".split() + GRAPHS,
    "physics_math": "BODY VECTOR_ARROW SEESAW POPULATION".split() + GRAPHS,
    "math": "BODY VECTOR_ARROW".split() + GRAPHS,
    "economics": "SEESAW POPULATION LANES".split() + GRAPHS,
}
OTHER = {BUILT: ('what no piece above shows, built from the renderer\'s parts and MOVING: {"parts": ["<name>", "<name>"] (2 to 8, '
                 'ONLY among: @PARTS@; nothing else exists), "change": "<what is done to it and '
                 'what the viewer sees change, with its value when the idea is that value>"}'),
         TIMELINE: 'dates on a line, to scale: {"events": [{"date": "1859", "label": "Riemann"}, ...]} (2 to 5 events)',
         FORMULA: 'one relation written large: {"latex": "\\\\zeta(s) = 0"}: only when the scene is about the relation itself'}
# The same picture: a piece with the same kind of drawing (its "operation", "mode"...), whatever its numbers: trial 4
# showed the zeros of zeta (now ZETA_LINE) with 10, 8 and 8 zeros, three times the same image; COMPLEX_PLANE "multiply" then "powers" then
# "roots" are three pictures.
PIECE_SCENES_MAX = 2        # the same picture in more scenes: the video says one thing (the zeros in 9 of 12, trial 1)
TIMELINE_SCENES_MAX = 2     # dates are said; a timeline as the picture of more scenes is a history lesson (6 of 12, trial 3)
# The Moon's run of 2026-12-24: three drawings built by the model out of five, each with a motion that contradicted the voice, 1.70 $ and no video
NOT_BUILT = "BUILT: a part of a series only shows drawings that are ready: take a piece of the list, or leave this scene out if another one shows its idea"
BUILT_SCENES_MAX = 3        # a video of other things than the pieces: at most 3 scenes built by hand
DEFINITIONS_MAX = 1         # « un bit, c’est ... »: 4 in one scene of the processor video (2026-12-07), nothing to look at
TIC_MAX = 2                 # the second trial (2026-12-22): "regardez" in 8 scenes of 9, 7 ending on a question
SCENE_WORDS_MAX = 60        # 95 words on one still graph in the processor video (2026-12-07); an external audit, 2026-12-22
FORMULA_SCENES_MAX = 1      # a formula alone is a line of writing on black (3 of 10 in trial 4: empty scenes)
# a closing picture belongs to its subject: the grid of the primes stood for « c = 2 + 3 » (the check of the processor's part 3, 2026-12-24)
CLOSING = {"primes": ("math",), "critical_line": ("math",), "switch": ("electronics",), "clock": ("electronics", "physics_math"), "lamp": ("electronics", "physics_math"), "chip": ("electronics",), "diode": ("electronics",), "capacitor": ("electronics",)}
DREW_CURVE = {"SMOOTHING", "DOUBLING", "MAGNITUDE_BARS", "RATE_CHAIN", "RC_CHARGE", "AMPLIFIER", "BODE_PLOT", "SPECTRUM", "ZETA_LINE", "PRIME_STAIRS", "CONVERGENCE", "COMPOUND", "BREAK_EVEN", BUILT}      # what a closing "curve" or "bars" recalls
MODE_KEYS = ("operation", "gate", "mode", "field", "surface", "series", "table", "regular", "kind")


def picture(name, state):
    """What a scene's picture looks like, its numbers aside: (piece, its kind of drawing)."""
    state = state if isinstance(state, dict) else {}
    return name, json.dumps({k: state[k] for k in MODE_KEYS if k in state}, sort_keys=True)


def drawn_channel(channel_id):
    """True for a channel that shows before it says: every channel whose domain has pieces, but a language one (its five acts
    are its contract), unless settings.json says "demo_first": false; and any channel of the theme chalk."""
    from app.agent import SCHEMAS_DIR, find_route, load_json
    from app.agent.agent010_html_renderer import channel_style
    if channel_style(channel_id).get("name") == "chalk":
        return True
    domain = (find_route(load_json(os.path.join(SCHEMAS_DIR, "routes.json")) or [], channel_id) or {}).get("domain")
    return (domain != "language" and domain in DOMAIN_PIECES
            and (load_json(os.path.join(SCHEMAS_DIR, "settings.json")) or {}).get("demo_first", True) is not False)


def instrument_problem(name, state):
    """Why an INSTRUMENTS drawing's values are refused by the storyboard's schema, or None."""
    from pydantic import ValidationError
    from app.models.visual_brief_schema import SceneVisualBrief
    try:
        SceneVisualBrief.model_validate({"scene_id": "1", "connections": [], "text_overlay": {"title": "t"},
                                         "entities": [{"id": "x", "type": name, "position": "CENTER", "initial_state": state}],
                                         "actions": [{"at": 0.5, "action": "spawn", "target": "x"}]})
    except ValidationError as exc:
        return exc.errors()[0]["msg"][:300]
    return None


def built_problem(state, domain=None):
    known = PARTS.get(domain, GRAPHS)
    parts, words = state.get("parts"), str(state.get("change") or "").split()
    if not isinstance(parts, list) or not 2 <= len(parts) <= 8 or not all(isinstance(p, str) for p in parts):
        return 'BUILT has "parts": 2 to 8 names of the renderer\'s types'
    unknown = sorted({p for p in parts if p not in known and p not in WORD_BOXES})
    if unknown:
        return f"BUILT: no part is named {', '.join(unknown)} ; only {', '.join(known)}; or choose a piece of the list"
    if set(parts) & WORD_BOXES:
        return f"BUILT: {', '.join(sorted(set(parts) & WORD_BOXES))} only shows words or icons: real parts, a graph, something that moves"
    if len(words) < 6:
        return 'BUILT "change": say what is done and what the viewer sees change (6 words or more)'
    return None


# what only writes words on the screen
WORD_BOXES = {"GAUGE", "CARD_SCENE", "CHAIN", "OBJECT", "ARROW_ANNOTATION", "TEX_FORMULA", "TIMELINE", "TABLE"}
DEFINITION = re.compile(r"\bc[’']est\b|\bce sont\b|\bs[’']appelle|\bon appelle\b", re.IGNORECASE)


def values_of(doc):
    """The doc's « initial_state ... » part: the values the script writer chooses."""
    at = doc.find("initial_state")
    return doc[at:] if at >= 0 else doc


def steps_of(doc):
    """The doc's steps, what the drawing really does and in what order: without them the script described drawings that do not
    exist (« commandes à 0 V, 5 V, 0 V, 5 V » over the chip's zoom, 2026-12-22)."""
    at = doc.find("initial_state")
    steps = (doc[:at] if at >= 0 else doc).replace('{"step": n}', "").strip(" :;,")
    return f"; it draws, in this order: {steps}" if steps else ""


def docs_of(domain, names):
    """The notes of these drawings only: what each takes and draws."""
    pieces, lines = DOMAIN_PIECES.get(domain) or {}, []
    for name in names:
        if name in pieces:
            limits = limits_of(pieces[name])
            lines.append(f"  {name}: {WHAT.get(name, '')}; {pieces[name].doc}" + (f"; limits: {limits}" if limits else ""))
        elif name in INSTRUMENTS.get(domain, {}):
            from app.agent.agent004_visualbriefgenerator import STATES
            from app.models.visual_brief_schema import ComponentType
            lines.append(f"  {name}: {INSTRUMENTS[domain][name]}; {STATES[ComponentType(name)]}")
        else:
            lines += [line for line in show_menu(domain, "", False).split("\n") if line.strip().startswith(name)][:1]
    return "\n".join(lines)


def show_menu(domain, about="", built=True):
    """Every tool of the subject, by what the viewer needs (choice.py)."""
    pieces = DOMAIN_PIECES.get(domain) or {}
    lines = {name: f"  {name}: {WHAT.get(name, '')}{'; ' if name in WHAT else ''}{values_of(piece.doc)}{steps_of(piece.doc)}"
             for name, piece in pieces.items()}
    if domain in INSTRUMENTS:
        from app.agent.agent004_visualbriefgenerator import STATES
        from app.models.visual_brief_schema import ComponentType
        lines.update({name: f"  {name}: {what}; {values_of(STATES[ComponentType(name)])}" for name, what in INSTRUMENTS[domain].items()})
    lines.update({name: f"  {name}: {text}" for name, text in OTHER.items() if built or name != BUILT})
    parts = ", ".join(PARTS.get(domain, GRAPHS))
    return choice.menu(domain, lines, about).replace("@PARTS@", parts)


SHOW_RULES = """
DEMONSTRATION FIRST (these rules come before every rule above): the viewer must SEE one real example happen, never read what the voice says. You choose what each
scene SHOWS, now, with its values; the narration is then written on that picture.
- Every scene gets "show": {{"piece": <one name of the list below>, "state": <its values, as the list says>,
  "idea": "<in French: the ONE thing to understand here>", "sees": "<in French, 8 to 20 words: what is there at first, then what
  changes, in order>", "result": "<in French: what the viewer can observe at the end, that proves the idea>"}}.
- THE MUTED TEST: with the voice off, the picture alone still shows part of the idea. If it would not, the scene only
  illustrates the words: choose a change, a comparison (before / after, two values) or a measure that shows it.
{choose}- Pick the piece on ONE real case with its values, never a scheme of boxes with words in them:
{examples}
  A date or a person is SAID; the picture is what they found.
- The narration follows the drawing as it appears ("on barre les multiples de 2", "la lampe s'allume"), with the values of "state": first what happens,
  then the word for it ("... : ça s'appelle un registre"). At most {definitions_max} definitions ("X, c'est ...") in a scene; a word
  the demonstration does not need is not said at all.
- These rules REPLACE the ones above that ask for a definition of every technical word and refuse short sentences: here a word
  is explained by the picture (it is pointed at, then named), an unneeded one is left out, and short sentences are right.
- A number the piece works out (a count, a sum, a current) is said only if you are certain of it: the screen shows it anyway.
- Scene 1 opens on the problem or the surprising result ALREADY happening (an LED burns out, a slower processor wins), and
  asks the question in one line: no introduction (a story: its person and its year are said while the screen shows what he was looking for). The last scene shows that question answered.
- One short sentence for each thing that appears; never a sentence that only repeats what is seen. {words_max} words at most in
  a scene: more is another scene, with another picture. What moves on screen explains something, it never decorates.
- No tic: "regardez" in {tic_max} scenes at most, a question as the last sentence in {tic_max} scenes at most; the other scenes end on
  what has just been observed.
- A bit is the 0 or the 1, never the lamp or the case itself: « ce 0 ou ce 1 s'appelle un bit », not « une lampe s'appelle un bit ».
- Never read a list of bits or digits aloud ("zéro zéro un un..."): the screen shows it, the voice says what to look at.
- Say only what the piece really does, in its own order (its list line says it): never another step than the one on screen.
- Keep one example from scene to scene when you can (the same word, the same circuit): the viewer follows it. But a scene never plays
  again what another one showed (same piece, same values): its own idea would not be on screen. No picture for an idea: leave it out.
- Variety is the rule: the same picture in {piece_max} scenes at most (a piece with the same kind of drawing, even with
  other numbers, is the same image; another "operation" of the piece is another picture), never twice in a row;
  {timeline_max} TIMELINE scenes at most; {formula_max} scene of a formula alone at most (a line of writing).
  Scene 1, the hook, shows a piece (the most striking picture of the subject), never a TIMELINE nor a formula.
- THE FILM: when the video starts from a real thing people have seen or could open (a computer, a phone, a dam, a car), scene 1 also gets
  "film": {{"shots": ["<in English: what the camera sees, one real object, calm>", ...], "over": "<the first one to three sentences of its
  narration, copied: said while the film plays>"}}: 1 to 3 shots, in the order they are said, one short sentence said over each (about 9 words a shot, 28 words in all).
  The film shows the real object, then the drawing takes over with what no camera can show. Real, physically right, no text in it. A subject
  with nothing real to film (a number, a formula, a rule) has no film. Never in another scene. Nothing is lifted or taken off to reveal another thing.
- ONE DEMONSTRATION, ONCE: what one scene has shown (a lamp off then on) is known; the next scenes add something new, they never show nor say it again.
The list, by what the viewer needs (piece: what it shows; its values):
{menu}
"""
# what "one real case" means, by subject (the user, 2026-12-22, on the processor video: three boxes « Code source lisible,
# Traduction, Code machine » while the voice said the same words)
EXAMPLES = {
    "math": ("  prime numbers: the grid with its multiples crossed out, never a sentence about them; a series: its bars reaching the\n"
             "  value; a proof: the drawing it is read on."),
    "electronics": ("  « le code est traduit en binaire »: the line c = 2 + 3; its three orders, their real bits, the drawers changing (CODE_RUN); a text:\n"
                    "  the letters of « Salut », their bits, the voltages (TEXT_BITS); a resistor protects an LED: the same LED with 47, 220\n"
                    "  and 1000 ohms, one burns out (LED_RESISTOR); a circuit: it is wired, switched on, and its values change (BUILT)."),
    "physics_math": ("  a law: one experiment that moves, with its values read on it; never the name of a quantity in a box."),
    "economics": ("  a mechanism: one household or one firm with amounts that change on screen; never « inflation → prix → salaires » in boxes."),
}


def show_names(domain):
    """What the channel's pieces show, without their values (the outline chooses its beats from it)."""
    names = {**{k: WHAT.get(k) for k in DOMAIN_PIECES.get(domain) or {}}, **INSTRUMENTS.get(domain, {})}
    return "\n".join(f"- {what or k.lower().replace('_', ' ')}" for k, what in names.items()) + ("\n- the real thing itself, in 3D or in a photo, when seeing it helps" if domain in choice.TURNING else "")\
        + "\n- any circuit, graph or moving thing built for it\n"


# textbook schemes on axes, small and still, « 98 000 N » on a white box: half of the boat's revisions (2026-12-25). FLOAT, PUSH and CANNON show the same forces on the thing itself.
OLD_SCHEMES = {"FREE_BODY", "ORBIT", "TIDES"}      # TIDES: TIDE_PULL says its steps


def ready_names(domain):
    """{name: what it shows} of the drawings that are ready on this channel: what a part of a series is planned with (series.py)."""
    names = {**{k: WHAT.get(k) or k.lower().replace("_", " ") for k in DOMAIN_PIECES.get(domain) or {}}, **INSTRUMENTS.get(domain, {})}
    names = {k: v for k, v in names.items() if k not in OLD_SCHEMES}
    return {**names, **{k: v.split(":", 1)[1].split("{")[0].strip(" ;:") for k, v in choice.real_lines(domain).items()}}


def show_rules(domain, about="", built=True, made=None):
    """made: the names of the pictures already chosen (series.settle): only their notes, not the whole list."""
    return SHOW_RULES.format(choose=choice.rules(), piece_max=PIECE_SCENES_MAX, timeline_max=TIMELINE_SCENES_MAX,
                             formula_max=FORMULA_SCENES_MAX, definitions_max=DEFINITIONS_MAX, words_max=SCENE_WORDS_MAX, tic_max=TIC_MAX,
                             examples=EXAMPLES.get(domain, EXAMPLES["math"]), menu=docs_of(domain, dict.fromkeys(made)) if made else show_menu(domain, about, built))


def timeline_problem(state):
    events = state.get("events")
    if not isinstance(events, list) or not 2 <= len(events) <= 5:
        return 'a TIMELINE has "events": 2 to 5 [{"date": "1859", "label": "Riemann"}, ...]'
    if not all(isinstance(e, dict) and str(e.get("date", "")).strip() and str(e.get("label", "")).strip() for e in events):
        return 'each TIMELINE event has a "date" and a "label"'
    return None


def formula_problem(state):
    latex = str(state.get("latex") or "").strip()
    if not latex:
        return 'a TEX_FORMULA has its "latex"'
    if len(latex) > 90:
        return f"the formula is {len(latex)} characters long: one short relation (90 at most)"
    return None


FILM_WORDS = (6, 32)       # said over the opening film: 10 seconds of picture at most


SHOT_WORDS = 8              # the words one shot needs


POINTS_AT = re.compile(r"\b(?:voici|voilà|observ(?:ez|ons)|regard(?:ez|ons)|prenons|prenez)\b", re.I)


# what a circuit does is on the drawing, never on the film: a phone charging over « une source alterne entre plus 5 et moins 5 volts, quatre diodes... », four revisions, 1,37 $
# (trial « chargeur », 2026-12-27)
ON_DRAWING = re.compile(r"\b(?:diodes?|courbes?|axes?|schémas?|flèches?|bosses?|une source|la source)\b", re.I)


def shows_drawing(sentence, scene):
    """Whether this sentence points at the thing the scene's drawing shows (its "sees"): it is said over the drawing, not over the film."""
    seen = set(WORD.findall(_plain(str((scene.get("show") or {}).get("sees") or ""))))
    from app.pieces import figures
    if isinstance(scene.get("show"), dict) and (ON_DRAWING.search(sentence) or figures.said(sentence)):
        return True
    pointed = POINTS_AT.search(sentence)
    return bool(pointed) and bool(seen & set(WORD.findall(_plain(sentence[pointed.end():]))))


def film_fitted(scene):
    """The scene, its film said over whole sentences only, as many as fit: a passage 5 words too long lost its film without a word
    (part 1 of the series, 2026-12-22: « on retire le ventilateur » over a still chip)."""
    film, text = scene.get("film"), str(scene.get("narration_text") or "").strip()
    if not isinstance(film, dict):
        return scene
    sentences = [s for s in re.split(r"(?<=[.!?…])\s+", text) if s]
    # as many sentences as the script wanted, whatever the copy-edit made of their words (a hand on a keyboard came over « le
    # microprocesseur », one sentence short, 2026-12-22)
    wanted = len([s for s in re.split(r"(?<=[.!?…])\s+", str(film.get("over") or "").strip()) if s]) or 3
    kept, count = [], 0
    for sentence in sentences[:-1][:wanted]:   # the last one is for the drawing
        size = len(sentence.split())
        if shows_drawing(sentence, scene):     # the drawing is under the film: « observons cette lettre A » over a woman reading (2 revisions, 2026-12-25)
            if not kept:
                return {**scene, "film": {**film, "over": ""}}
            break
        if kept and count + size > FILM_WORDS[1]:
            break
        kept.append(sentence)
        count += size
        if sentence.rstrip().endswith("?"):    # the video's question: the drawing answers it
            break
    if not kept:
        return scene
    shots = film.get("shots")
    fitted = {**film, "over": " ".join(kept)}
    # a shot nothing is said over is not filmed; one sentence may hold two (« une grande carte électronique et un petit carré au centre »
    # lost its close-up on the square, the real part 1, 2026-12-23)
    most = max(len([s for s in kept if not s.rstrip().endswith("?")]), count // SHOT_WORDS, 1)
    if isinstance(shots, list) and len(shots) > most:
        fitted["shots"] = shots[:most]
    return {**scene, "film": fitted}


# the film shows the processor's bare metal lid (footage.BARE); the voice said « un petit carré noir » over it (2026-12-23)
DARK_SQUARE = re.compile(r"\b(?:carré|puce|processeur|microprocesseur)\s+(?:\w+\s+)?(?:noire?|sombre|foncée?|verte?|dorée?)\b", re.I)


def film_problem(scene, is_first):
    film = scene.get("film")
    if not is_first:
        return "a film is for the first scene only: drop it here"
    shots = film.get("shots") if isinstance(film, dict) else None
    if not isinstance(shots, list) or not 1 <= len(shots) <= 3 or not all(isinstance(s, str) and 3 <= len(s.split()) <= 40 for s in shots):
        return '"film" has "shots": 1 to 3 short descriptions in English, and "over"'
    if any(re.search(r"[éèêàùçœ]|\b(?:un|une|des|sur|avec|dans|le|la|les|du)\b", s, re.I) for s in shots):
        return 'the film\'s shots are written in English, precisely: which object, seen from where ("a desktop tower with its side panel off, its CPU fan spinning")'
    if any(UNCOVERED.search(s) for s in shots):
        return ("a film cannot be trusted to take one thing off another (the fan came off beside the processor, which was in plain sight): film the "
                "object already in view, and say only that")
    if DARK_SQUARE.search(str(scene.get("narration_text") or "")):
        return "the film shows the processor as it is: a small square of light grey metal. Say « un petit carré de métal », no other colour"
    words = len(str(film.get("over") or "").split())
    if not FILM_WORDS[0] <= words <= FILM_WORDS[1] or words >= len(str(scene.get("narration_text") or "").split()):
        return f'the film\'s "over" is {words} words: the first sentences of the narration, {FILM_WORDS[0]} to {FILM_WORDS[1]} words, the drawing coming after them'
    return None


# the pieces whose drawing writes the supply itself: 0 V and 5 V. The voice said « 3,3 V » over a drawn « 5 V » (2026-12-22)
FIVE_VOLTS = {"TRANSISTOR_SWITCH", "TEXT_BITS", "GATE_SWITCHES", "CHIP_ZOOM"}
# SAME_DEMO (the user, 2026-12-23, part 1 v5: « on a répété interrupteur tellement de fois avec le même schéma pendant 2 minutes »): the lamp
# went off then on in 4 scenes of 5, by two pieces in turn, so no count of a piece saw it. What is counted is what is DEMONSTRATED.
WENT_OFF = re.compile(r"éteint|ne s[’']allume pas|(?:courant|passage)[^.;:]{0,25}(?:bloqué|coupé|ne (?:circule|passe) pas)", re.I)
WENT_ON = re.compile(r"(?<!ne )s[’'](?:allume|éclaire)(?! pas)|brille|(?<!ne )(?:courant|il) (?:passe|circule)(?! pas)", re.I)
# the film must show the hidden thing really hidden: a hand took a fan off somewhere else than over the processor (same video)
UNCOVERED = re.compile(r"\b(?:lift(?:s|ing|ed)?|remov(?:es|ing|ed)|tak(?:es|ing|en) (?:off|out)|under the|beneath|unscrew\w*)\b", re.I)
LAST_WORDS = 48             # the end said the same thing four times, 26 s (2026-12-22)
WORD = re.compile(r"[^\W\d_]{5,}")
CALCULATED = re.compile(r"\d\s*(?:mA|µA|k?Ω|ohms?|milliampères?|ampères?)\b|\d\s*k?Ω")
OTHER_LEVEL = re.compile(r"\b(?:3(?:[.,]3)?|1[.,]8|2[.,]5|12)\s*(?:V\b|volts?\b)")


def _plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def unsaid_words(scenes, part):
    """[(scene, text)]: what a drawing writes and no scene so far says (« mémoire », « processeur » beside a voice that said « le
    carré », part 1, 2026-12-22). A text counts when none of its words of 5 letters or more was said, here or in the earlier parts."""
    known = " ".join(f"{k.get('idea', '')} {' '.join(k.get('new_words') or [])}" for k in (part.get("known") if isinstance(part, dict) else None) or [])
    spoken, found = _plain(known), []
    for scene in scenes:
        spoken += " " + _plain(str(scene.get("narration_text") or ""))
        name, state = shown(scene) or ("", {})
        piece = {**electronics.PIECES, "SUMMARY_FLOW": story.PIECES["SUMMARY_FLOW"]}.get(name)
        if piece is None or piece.problem(state):
            continue
        texts = {str(item.get("s") or "") for layer in piece.draw(state, *piece.size)["layers"] for item in layer["items"] if item["k"] == "text" and item.get("c") != "var(--muted)"}      # not an axis's name (« temps »)
        for text in sorted(texts):
            words = WORD.findall(text)
            if words and not any(_plain(w)[:6] in spoken for w in words):
                found.append((scene.get("scene_id"), text))
    return found


A_DATE = re.compile(r"\b(?:en|depuis|dès|vers|avant|après|années?|janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre) "
                    r"(?:1[89]\d\d|20[0-4]\d)\b(?! (?:points|euros|ohms?|volts?|mètres|fois))", re.I)       # « 2000 euros » is no date


SEVERAL = {"FIELD_BOX": 2, "MATRIX_INVERSE": 6, "MAXWELL_RULES": 1, "FIELD_SOURCES": 2, "MAGNET_COIL": 2, "CAPACITOR_FIELD": 2, "LIGHT_WAVE": 2, "CODE_RUN": 4, "TWO_FIELDS": 5, "LIGHT_LIMIT": 3, "MAGNIFIER": 3, "TAX_BRACKETS": 3, "SMOOTHING": 3, "ANGLE_SUM": 3, "FLOAT": 3, "PUSH": 3, "CANNON": 3, "DOUBLING": 3, "WEIGHTLESS": 3, "RATE_CHAIN": 3, "TRANSISTOR_TAP": 3, "MONEY_PRINT": 3, "PAIRS": 3, "SKY_LIGHT": 3, "HIGH_ORBIT": 3, "HEAT_PUMP": 4, "MEMORY_LOOP": 3, "SOUND_STEPS": 3, "THREE_DOORS": 3, "EVAPORATION": 3, "TIDE_PULL": 3, "EARDRUM": 3, "RAINDROP": 3, "PIXEL_MIX": 3, "RECTIFIER": 3}      # its kinds are as many pictures (or it goes on over three scenes); the others: two scenes


def beats_of(name):
    """How many beats of one video a drawing can carry."""
    return SEVERAL.get(name, PIECE_SCENES_MAX)


# How many steps each drawing has on its usual example (test_true_drawings.py compares them with the drawings): what the plan of a series is measured with.
HOLDS = {"FIELD_BOX": 4, "MATRIX_INVERSE": 4, "MAXWELL_RULES": 5, "FIELD_SOURCES": 4, "MAGNET_COIL": 4, "CAPACITOR_FIELD": 5, "LIGHT_WAVE": 4, "TWO_FIELDS": 4, "LIGHT_LIMIT": 5, "AMOUNT_SPLIT": 4, "AMPLIFIER": 4, "ANGLE_SUM": 6, "ATOM_SPECTRUM": 7, "BASKET": 4, "BINARY_ADD": 10, "BIT_VALUES": 5, "BREAK_EVEN": 7, "CANNON": 4, "CHANCE": 4, "CHIP_ZOOM": 2, "CLOCK_RACE": 7, "CODE_RUN": 4, "COMPLEX_PLANE": 4, "COMPOUND": 7, "CONVERGENCE": 7, "DEPTH_PRESSURE": 4, "DOPPLER": 4, "DOUBLING": 4, "EARDRUM": 4, "ENERGY_TRACK": 4, "EVAPORATION": 4, "EXCHANGE": 4, "FIELD_LINES": 5, "FLOAT": 5, "GAS": 4, "GATE_SWITCHES": 4, "HAIR_SCALE": 3, "HEAT_FLOW": 5, "HEAT_PUMP": 6, "HIGH_LOW": 3, "HIGH_ORBIT": 3, "INTERFERENCE": 4, "LAMPS": 4, "LED_RESISTOR": 6, "LOAN": 4, "LOAN_MONEY": 5, "MAGNIFIER": 3, "MAGNITUDE_BARS": 5, "MARKET": 8, "MATRIX": 4, "MEAN_MEDIAN": 6, "MEMORY_LOOP": 4, "MONEY_PRINT": 4, "OPTICS": 6, "PAIRS": 3, "PERCENT_STEPS": 4, "PIXEL_MIX": 5, "POLYGON": 4, "POWER_CUT": 5, "PRIME_BLOCKS": 10, "PRIME_SIEVE": 6, "PRIME_STAIRS": 6, "PUSH": 4, "PV_CYCLE": 6, "PWM_LIGHT": 6, "RAINDROP": 6, "RATE_CHAIN": 5, "RC_CHARGE": 5, "RECTIFIER": 4, "SKY_LIGHT": 3, "SMOOTHING": 3, "SOUND_STEPS": 3, "SQUARES_SUM": 7, "SUMMARY_FLOW": 4, "SURFACE_3D": 5, "TAX_BRACKETS": 11, "TEXT_BITS": 8, "THREE_DOORS": 4, "TIDE_PULL": 4, "TRANSISTOR_SWITCH": 3, "TRANSISTOR_TAP": 4, "VECTOR_FIELD": 4, "VOLTAGE_DIVIDER": 6, "WEIGHTLESS": 4, "ZETA_LINE": 8}


def holds(names):
    """The steps these drawings give one video, the closing picture included. One cut in stages ("upto") is seen once, step after step; another can come back with a second case."""
    staged = lambda n: any("upto" in s for s in STAGES.get(n, []))      # noqa: E731
    # its kinds are as many pictures: counted for two, three tests side by side were « too little », and a graph of mathematics was added between two of them (2026-12-27)
    return sum(HOLDS.get(n, 4) * (1 if staged(n) else max(2, len(STAGES.get(n, [])))) for n in dict.fromkeys(names) if n != "SUMMARY_FLOW") + HOLDS["SUMMARY_FLOW"]


TIMES = re.compile(r"(\d[\d\s\u202f\xa0]*(?:,\d+)?|\bun|\bdeux|\btrois|\bdix|\bcent)?\s*(\bmille|\bmillions?|\bmilliards?)?\s*(?:de\s+)?fois\s+(?:plus|moins)", re.I)


def times_said(text):
    """The « N fois plus » of a text, as numbers."""
    found = []
    for figure, scale in TIMES.findall(str(text)):
        if figure or scale:
            n = {"un": 1, "deux": 2, "trois": 3, "dix": 10, "cent": 100, "": 1}.get(figure.lower())
            n = float(re.sub(r"\s", "", figure).replace(",", ".")) if n is None else n
            found.append(n * {"": 1, "mille": 1e3, "million": 1e6, "milliard": 1e9}[scale.lower().rstrip("s")])
    return found


def two_ratios(text, others):
    """« environ 880 000 fois » on one drawing, « un million de fois » on the next: one comparison, two answers (trial « orage », 2026-12-27)."""
    from app.pieces import placed
    for said in times_said(text):
        for other in times_said(others):
            if said and other and 1.03 < max(said, other) / min(said, other) < 2:
                return f"it says {placed.figure_of(said)} fois, and an earlier drawing {placed.figure_of(other)} fois, of the same comparison: the same figure everywhere"
    return None


COMPARES = {"SPEED_RACE": "runners", "MAGNITUDE_BARS": "bars", "BAR_CHART": "bars", "PIE_CHART": "slices"}


def compared_twice(scenes):
    """A second drawing that only compares the same figures again, in another unit or not: time filled, nothing learnt (trial « orage », 2026-12-27: 300 000 km/s and
    340 m/s in a race, then as two bars)."""
    seen, found = {}, []
    for scene in scenes:
        name, state = shown(scene) or ("", {})
        rows = state.get(COMPARES.get(name, ""))
        if not isinstance(rows, list):
            continue
        digits = frozenset(f"{v:.6g}".replace(".", "").split("e")[0].strip("0") for r in rows if isinstance(r, dict) for v in [r.get("speed", r.get("value"))] if isinstance(v, (int, float)) and not isinstance(v, bool))
        before = next((n for n, d in seen.items() if n != name and len(digits) > 1 and digits <= d), None)
        if before:
            found.append(f"scene {scene.get('scene_id')}: {name} compares again the figures {before} already compared: another case, or another drawing for what this beat adds")
        seen.setdefault(name, digits)
    return found


# The same drawing taken further from one beat to the next.
STAGES = {"FIELD_BOX": [{"kind": "electric"}, {"kind": "magnetic"}], "MATRIX_INVERSE": [{"kind": "undo"}, {"kind": "flat"}, {"kind": "compute"}, {"kind": "check"}, {"kind": "rows"}, {"kind": "twice"}], "MAXWELL_RULES": [{"lit": [1, 2]}], "FIELD_SOURCES": [{"kind": "charge"}, {"kind": "magnet"}], "MAGNET_COIL": [{"kind": "move"}, {"kind": "speed"}], "CAPACITOR_FIELD": [{"kind": "charge"}, {"kind": "add"}], "LIGHT_WAVE": [{"kind": "chain"}, {"kind": "wave"}], "CODE_RUN": [{"kind": "translate"}, {"kind": "board"}, {"kind": "bits"}, {"kind": "run"}], "TWO_FIELDS": [{"kind": "rest"}, {"kind": "thrown"}, {"kind": "recap"}], "LIGHT_LIMIT": [{"kind": "pushes", "upto": 2}, {"kind": "pushes", "upto": 5}, {"kind": "cost", "upto": 4}], "WEIGHTLESS": [{"upto": 1}, {"upto": 3}, {"upto": 4}], "TRANSISTOR_TAP": [{"upto": 1}, {"upto": 2}, {"upto": 4}],
          "ANGLE_SUM": [{"kind": "measure"}, {"kind": "fold"}, {"kind": "parallel"}], "SMOOTHING": [{"c": []}, {"c": [100]}, {"c": [100, 1000]}],
          "SQUARES_SUM": [{"legs": [3, 4]}, {"legs": [6, 8]}], "GATE_SWITCHES": [{"gate": "or"}, {"gate": "and"}], "MONEY_PRINT": [{"upto": 2}, {"upto": 3}, {"upto": 4}], "PAIRS": [{"upto": 1}, {"upto": 2}, {"upto": 3}], "MEMORY_LOOP": [{"upto": 1}, {"upto": 3}, {"upto": 4}], "SOUND_STEPS": [{"upto": 1}, {"upto": 2}, {"upto": 3}], "THREE_DOORS": [{"upto": 1}, {"upto": 2}, {"upto": 4}], "EVAPORATION": [{"upto": 1}, {"upto": 3}, {"upto": 4}], "TIDE_PULL": [{"upto": 1}, {"upto": 2}, {"upto": 4}],
          "HEAT_PUMP": [{"upto": 2}, {"upto": 3}, {"upto": 5}, {"upto": 6}],
          "EARDRUM": [{"upto": 1}, {"upto": 3}, {"upto": 4}], "RAINDROP": [{"upto": 2}, {"upto": 4}, {"upto": 6}], "PIXEL_MIX": [{"upto": 1}, {"upto": 3}, {"upto": 5}], "RECTIFIER": [{"upto": 1}, {"upto": 3}, {"upto": 4}],
          "DOPPLER": [{"speed": 0}, {}],      # the same siren, standing still, then passing by
          "SKY_LIGHT": [{"kind": "day"}, {"kind": "evening"}, {"kind": "both"}], "HIGH_ORBIT": [{"upto": 1}, {"upto": 2}, {"upto": 3}]}


def growing():
    """[(drawing, its kind or None, its stages)] of the drawings that grow with "upto". A drawing of two kinds grows in each of them apart: read as one, the plan of a real video
    crashed on it (« la vitesse de la lumière », 2026-12-27)."""
    out = []
    for piece, stages in STAGES.items():
        for kind in dict.fromkeys(s.get("kind") for s in stages):
            mine = [s for s in stages if s.get("kind") == kind]
            if all("upto" in s for s in mine):
                out.append((piece, kind, mine))
    return out


NO_OPENING = ("TIMING_DIAGRAM", "TEXT_BITS")      # a curve or codes: said to the plan, that chooses the pictures; the writer was asked six times for what it could not change (2026-12-27)
CONFUSED = {("FIELD_LINES", "FIELD_SOURCES"): "the same charges and the same magnet drawn twice",
            ("TEXT_BITS", "CODE_RUN"): "two kinds of rows of 0 and 1, the numbers of the letters typed and the processor's orders: a beginner takes one for the other",
            ("MICROCONTROLLER", "CODE_RUN"): "the same program a second time, its orders under other names"}
IN_A_CASE = re.compile(r"\bcases? (?:un|1|deux|2)\b|dans (?:la|une|chaque) case", re.I)
CONTINUED = {"TAX_BRACKETS"}      # one drawing over several scenes, each going on from the one before ("already")
A_YEAR = re.compile(r"\b20\d\d\b|deux[ -]mille[ -]vingt", re.I)


def goes_on(show):
    """This scene continues the drawing of the one before: the same picture, further, not once more."""
    return bool(show) and show[0] in CONTINUED and bool((show[1] or {}).get("already"))


def series_problems(scenes, part):
    """A part of a series (app/series.py), for a complete beginner: how it opens, its one question, the next part announced."""
    from app.pieces import DRAWN, figures, placed
    placed.mark_seen(scenes)
    problems = [why for why in map(placed.too_long, scenes) if why] + placed.repeated_table(scenes) + [why for check in (placed.unsaid, placed.untold) for why in map(check, scenes) if why]
    problems += [why for s in scenes for why in (figures.not_drawn(s, scenes), figures.too_few_words(s)) if why]
    problems += [why for why in [figures.goes_back(scenes)] if why]
    texts = [str(s.get("narration_text") or "").strip() for s in scenes]
    if any((shown(s) or ("",))[0] == "LOAN" and (shown(s)[1] or {}).get("payments") == "year" for s in scenes):      # « la mensualité » of a loan drawn with one payment a year
        problems += [f"scene {s.get('scene_id')}: this loan is paid once a YEAR on the drawing: « chaque année », « le paiement de l'année », never « mensualité », « par mois » or « chaque mois »"
                     for s, t in zip(scenes, texts) if re.search(r"mensualit|(?:chaque|par) mois", t, re.I)]
    glasses = [shown(s)[1] or {} for s in scenes if (shown(s) or ("",))[0] == "MAGNIFIER"]
    if len({g.get("focal", 5) for g in glasses if g.get("kind") != "closer"}) > 1 or len({g.get("letter", "A") for g in glasses}) > 1:
        problems.append("MAGNIFIER: the same glass (\"focal\") and the same \"letter\" in the whole video")
    if isinstance(part, dict) and part.get("question") and texts and "?" not in texts[0]:
        problems.append(f"scene {scenes[0].get('scene_id')}: the video's question is not asked: « {part['question']} », in the voice, on the first image, before the explanation starts")
    if glasses and any((shown(s) or ("",))[0] == "OPTICS" for s in scenes):
        problems.append('OPTICS beside MAGNIFIER: its three rays and its formulas are not for a beginner: MAGNIFIER "real" (the letter itself has not changed), or leave the scene out')
    if scenes and (shown(scenes[0]) or ("",))[0] in NO_OPENING:
        problems.append(f"scene {scenes[0].get('scene_id')}: a beginner's video does not open on a curve or a code: a thing of daily life, or the example's simplest picture")
    for scene in scenes:
        name, state = shown(scene) or ("", {})
        text = str(scene.get("narration_text") or "")
        if name == BUILT and {"MOSFET", "BJT"} & set(state.get("parts") or []):
            problems.append(f"scene {scene.get('scene_id')}: a transistor's whole wiring loses a beginner: TRANSISTOR_SWITCH shows what it does")
        if name == "CODE_RUN" and state.get("kind") != "bits" and IN_A_CASE.search(text):
            problems.append(f"scene {scene.get('scene_id')}: « {IN_A_CASE.search(text)[0]} »: a case holds a 0 or a 1; the place where the processor keeps a whole number is a « tiroir », as on screen")
        drawn = DRAWN[name].draw(state, *DRAWN[name].size) if name in DRAWN and not DRAWN[name].problem(state) else {}
        problems += [f"scene {scene.get('scene_id')}: the voice does not say what this picture is not understood without: {what}" for words, what in drawn.get("must") or [] if not re.search(words, text, re.I)]
        problems += [f"scene {scene.get('scene_id')}: « {re.search(words, text, re.I)[0]} »: {why}" for words, why in drawn.get("never") or [] if re.search(words, text, re.I)]
        if len(CALCULATED.findall(text)) > 2:
            problems.append(f"scene {scene.get('scene_id')}: ohms and milliamps the idea does not need: say what is seen (the lamp lights), no calculation")
    for scene in scenes:
        name, state = shown(scene) or ("", {})
        text = str(scene.get("narration_text") or "")
        if name == "BIT_VALUES" and not electronics.PIECES[name].problem(state):
            why = timing.bit_problem(state, text)
            if why:
                problems.append(f"scene {scene.get('scene_id')}: {why}")
        if re.search(r"doubl[^.!?]{0,60}\b(?:8|huit)\W+(?:4|quatre)\b", text, re.I):
            problems.append(f"scene {scene.get('scene_id')}: « en doublant : 8, 4, 2, 1 » goes down: say « 1, 2, 4, 8 », or that it doubles from right to left")
        if name == "SUMMARY_FLOW" and timing.summary_problem_said(state, text):
            problems.append(f"scene {scene.get('scene_id')}: {timing.summary_problem_said(state, text)}")
        if name == "SUMMARY_FLOW" and scene is not scenes[-1]:
            problems.append(f"scene {scene.get('scene_id')}: SUMMARY_FLOW is the closing picture, in the last scene only: join the two, or show what happens here")
        if re.search(r"n[’']importe quel nombre", f"{text} {state.get('sentence') or ''}", re.I) and not re.search(r"assez d", text, re.I):
            problems.append(f"scene {scene.get('scene_id')}: « n'importe quel nombre »: only « avec assez de cases »: say it (and leave it out of the picture's sentence), or say « un nombre »")
    rows = [(str(s.get("scene_id")), (shown(s) or ("", {}))[1].get("number"), str(s.get("narration_text") or "")) for s in scenes if (shown(s) or ("",))[0] == "BIT_VALUES"]
    for k, (sid, number, _) in enumerate(rows):                    # 3 with two cases, then 3 with three (part 2, 2026-12-23)
        twin = next((other for other, same, _ in rows[:k] if same == number), None)
        if twin and number is not None:
            problems.append(f"scenes {twin} and {sid} both write {number}: once in the video; join them, or write another number that shows something new")
    before = [(shown(s) or ("",))[0] for s in scenes[:next((i for i, s in enumerate(scenes) if (shown(s) or ("",))[0] == "BIT_VALUES"), 0)]]
    if rows and {"TRANSISTOR_SWITCH", "LAMPS"} & set(before) and not re.search(r"lampe|interrupteur|transistor", rows[0][2], re.I):
        problems.append(f"scene {rows[0][0]}: the picture goes from a lamp to cases of 0 and 1 without a word: say first that each case is one of these lamps, "
                        f"1 when it is lit, 0 when it is off")
    if any((shown(s) or ("",))[0] == "TAX_BRACKETS" for s in scenes):
        if not A_YEAR.search(" ".join(texts)):
            problems.append("a tax scale without its year: the voice says it once (« le barème de 2026 »)")
        if not re.search(r"seule?\b|\bparts?\b|célibataire", " ".join(texts), re.I):
            problems.append("a tax example without its household: the voice says once « une personne seule »")
    for sid in sorted({str(sid) for sid, _ in unsaid_words(scenes, part)}):
        lost = ", ".join(f"« {text} »" for at, text in unsaid_words(scenes, part) if str(at) == sid)
        problems.append(f"scene {sid}: its drawing writes {lost}, that the voice never says: the viewer is lost; say it, or choose another piece")
    opening = str(scenes[0].get("narration_text") or "") if scenes else ""
    if "?" in opening and scenes[0].get("film") and len(opening[:opening.find("?")].split()) > 0.6 * len(opening.split()):
        problems.append(f"scene {scenes[0].get('scene_id')}: its question comes after the answer: ask it right after the film, then the first look at the drawing")
    most = max(LAST_WORDS, 16 * len(scenes[-1].get("told") or [])) if scenes else LAST_WORDS      # a last scene that still has six steps to tell; the limit said is the one checked (69 words « for 48 », five times, 2026-12-26)
    if len(scenes) > 1 and len(texts[-1].split()) > most:
        problems.append(f"scene {scenes[-1].get('scene_id')}: {len(texts[-1].split())} words to conclude ({most} at most): the idea in one or two sentences, then the next video")
    for scene in scenes:
        name, state = shown(scene) or ("", {})
        if name == BUILT and "SWITCH" in (state.get("parts") or []) and set(state["parts"]) <= {"BATTERY", "POWER_SUPPLY", "SWITCH", "LAMP"}:
            problems.append(f"scene {scene.get('scene_id')}: a switch and a lamp: TRANSISTOR_SWITCH draws it large, once in the video")
    demos = [str(s.get("scene_id")) for s, t in zip(scenes, texts) if (shown(s) or ("",))[0] == "TRANSISTOR_SWITCH"
             or ((shown(s) or ("",))[0] != "GATE_SWITCHES" and WENT_OFF.search(t) and WENT_ON.search(t))]
    if len(demos) > 1:
        problems.append(f"scenes {', '.join(demos)} show or tell the same thing, off then on: once in the video, in one scene; the others show "
                        f"something NEW (how many, how small, what they make together) without saying again that the current passes or the lamp lights")
    named = sum(len(re.findall(r"interrupteur", t, re.I)) for t in texts)
    if named > 4:
        problems.append(f"« interrupteur » is said {named} times (4 at most): after the scene that explains it, use the new word or say what is new")
    dated = [str(s.get("scene_id")) for s, t in zip(scenes, texts) if A_DATE.search(t)]
    if dated and not any((shown(s) or ("",))[0] == "TAX_BRACKETS" for s in scenes) and not A_DATE.search(f"{(part or {}).get('idea')} {(part or {}).get('example')} {(part or {}).get('question')}"):
        problems.append(f"scenes {', '.join(dated)}: a date is history, another subject: leave it out")
    still = [str(s.get("scene_id")) for s, t in zip(scenes, texts)
             if re.search(r"rien n[’'](?:y )?bouge|(?:aucune|sans) (?:pièce|partie)[^.]{0,20}(?:bouge|mobile|déplace|mouvement)", t, re.I)]
    if still and {(shown(s) or ("",))[0] for s in scenes} & {"TRANSISTOR_SWITCH", "CHIP_ZOOM", "GATE_SWITCHES"}:
        problems.append(f"scenes {', '.join(still)}: the voice says that nothing moves while the drawing's switches open and close: leave that sentence out")
    beside = [str(s.get("scene_id")) for s, t in zip(scenes, texts) if re.search(r"\bni\b", t, re.I)]
    if beside:
        problems.append(f"scenes {', '.join(beside)}: « ni ... ni »: say what the thing is and does; what it is not is a second subject for a beginner")
    asks = [str(s.get("scene_id")) for s, t in zip(scenes[1:], texts[1:]) if t.endswith("?")]
    if len(asks) > 1:
        problems.append(f"scenes {', '.join(asks)} each end on a question: one question a video, scene 1's; end on what was just seen")
    if isinstance(part, dict) and part.get("next_question") and texts and not re.search(r"prochaine|la suite|(?:partie|vidéo) suivante", texts[-1], re.I):
        problems.append(f"scene {scenes[-1].get('scene_id')}: its last sentence announces the next video: « {part['next_question']} »")
    return problems


# Bits read out (« zéro un zéro un », part 2 written by Gemini, 2026-12-23): three digits or more in a row, unseen by every check.
BITS_SPELLED = re.compile(r"\b(?:z[ée]ro|un)(?:[\s,-]+(?:z[ée]ro|un)\b){2,}", re.I)


SHOWN_BY = {"diode": {"RECTIFIER", "LED_RESISTOR", BUILT}, "capacitor": {"SMOOTHING", "RC_CHARGE", "OSCILLATOR", "TRANSISTOR_TAP", BUILT}, "switch": {"TRANSISTOR_SWITCH", "GATE_SWITCHES", "BREADBOARD", BUILT}, "lamp": {"TRANSISTOR_SWITCH", "LAMPS", "LED_RESISTOR", "PWM_LIGHT", "SMOOTHING", "BREADBOARD", "BIT_VALUES", "GATE_SWITCHES", "MEMORY_LOOP", "RECTIFIER", "MAGNET_COIL", BUILT},
            "chip": {"CHIP_ZOOM", "HAIR_SCALE", "MICROCONTROLLER", "FPGA_GRID", "PHOTO", "CODE_RUN", "TEXT_BITS", BUILT}, "clock": {"TIMING_DIAGRAM", "RC_CHARGE", "MICROCONTROLLER", BUILT},
            "wave": {"RECTIFIER", "SMOOTHING", "WAVE", "DOPPLER", "SOUND_STEPS", "INTERFERENCE", "TRANSISTOR_TAP", "AMPLIFIER", "SPECTRUM", "OSCILLATOR", "SKY_LIGHT", "ATOM_SPECTRUM", "HIGH_LOW", "LIGHT_WAVE", BUILT}}      # a microphone recalled by a switch (2026-12-25)
DREW_BARS = {"DOUBLING", "MAGNITUDE_BARS", "RATE_CHAIN", "LOAN", "PERCENT_STEPS", "BASKET", "PAIRS", "BAR_CHART", "LIGHT_LIMIT", BUILT}


NAMED = {"capacitor": "condensateurs?", "diode": "diodes?", "lamp": "lampes?|ampoules?", "clock": "horloges?", "chip": "puces?|(?:micro)?processeurs?|microcontr[ôo]leurs?",
         "switch": "interrupteurs?"}      # what the last sentence names and no part shows: « le condensateur comble les creux » over a wave, « 4 » and « 325 V », three revisions (r27, 2026-12-27)


def named_not_drawn(state, domain):
    """The components the closing sentence names that none of its parts shows or names."""
    parts, said = [p for p in state.get("parts") or [] if isinstance(p, dict)], str(state.get("sentence") or "")
    labels = " ".join(str(p.get("label")) for p in parts)
    return [(kind, m[0]) for kind, words in NAMED.items() if domain in CLOSING[kind] and (m := re.search(rf"\b(?:{words})\b", said, re.I))
            and not re.search(rf"\b(?:{words})\b", labels, re.I) and all(p.get("picture") != kind for p in parts)]


SIGNS = {"oui", "non", "plus", "moins", "vrai", "faux", "der", "die", "das"}      # short words that say something alone in a box
FALLS = re.compile(r"décro|decro|dimin|baiss|chute|\bmoins\b|rédui|perd|perte", re.I)      # what goes down
SWINGS = re.compile(r"altern|\bondes?\b|sinus|oscill|vibr|\bsons?\b", re.I)


def no_symbol(symbol, others):
    """Why this text in a box is not a symbol, or None: « zap », « bell » (the names of icons), « condo », « >> » were written in letters on the last picture (trials « orage »,
    « chargeur », 2026-12-27). A short word stays when the video wrote it (NMOS, ADN)."""
    from app.pieces import placed
    symbol = str(symbol or "").strip()
    if re.search(r"[<>=\-]{2,}|^[<>]$", symbol):
        return f"« {symbol} » is an arrow typed with signs: the picture draws its arrows itself; a figure, a sign or a word seen in the video"
    letter = re.fullmatch(r"[^\W\d_]", symbol) and symbol not in "xyπ"
    if letter and not any(re.search(rf"(?<![\w'’]){symbol}(?![\w'’])", str(s.get("narration_text") or "") + " " + " ".join(placed.steps_of(s) or [])) for s in others):      # « E », « v », « B » closed a video that had never named them (2026-12-27)
        return f"« {symbol} » is a letter that the video never showed: nobody knows what it stands for: a figure, a sign or a drawing seen in the video"
    signed = re.fullmatch(r"[+−-] ?([^\W\d_]{1,3})", symbol)
    if signed and symbol not in " ".join(str(s.get("narration_text") or "") + " ".join(placed.steps_of(s) or []) for s in others):      # « +E », told « plus eu » (2026-12-27)
        return f"« {symbol} » is a sign and a letter that the video never wrote, nobody can read it: a figure or a sign seen in the video"
    if not re.fullmatch(r"[^\W\d_]{3,}\.?", symbol) or symbol.lower() in SIGNS:
        return None
    seen = " ".join([str(s.get("narration_text") or "") for s in others] + [" ".join(placed.steps_of(s) or []) + json.dumps(shown(s) or "", ensure_ascii=False) for s in others])
    if re.search(rf"(?<!\w){re.escape(symbol)}(?!\w)", seen) and len(symbol) < 5:
        return None
    return f"« {symbol} » is a word (cut to fit, or an icon's name), not a symbol: a figure or a sign seen in the video, the word goes in the label"      # « ÉVAPOR », « CONDENS » (trial « frigo », 2026-12-26)


def closing_problems(state, others, domain, in_series=True):
    """What the last picture recalls and the video never showed (« 0 kg » as four growing bars, 2026-12-25)."""
    from app.pieces import placed
    drew, found = {(shown(s) or ("",))[0] for s in others}, []
    for part in [p for p in state.get("parts") or [] if isinstance(p, dict)]:
        kind = part.get("picture")
        instead = "\"symbol\" with the value or the sign seen in the video"
        if domain not in CLOSING.get(kind, (domain,)):
            found.append(f"SUMMARY_FLOW: the picture \"{kind}\" is not of this subject: {instead}")
        elif (kind == "curve" and not drew & (DREW_CURVE - DREW_BARS | {BUILT})) or (kind == "bars" and not drew & DREW_BARS)\
                or (in_series and kind in SHOWN_BY and not drew & SHOWN_BY[kind]):
            found.append(f"SUMMARY_FLOW draws a \"{kind}\" the video never showed: {instead}")
        elif kind == "lamp" and re.search(r"grill|étein|eteint|brûl|morte|hors service", str(part.get("label")), re.I):
            found.append(f"SUMMARY_FLOW: \"lamp\" is drawn lit, over « {part['label']} »: {instead}")      # a LED « grillée » shining (trial « led », 2026-12-26)
        elif kind != "symbol" and sum(p.get("picture") == kind for p in state["parts"] if isinstance(p, dict)) > 1:      # was said « never shown » of a switch that was: five answers could not repair it
            found.append(f"SUMMARY_FLOW draws two \"{kind}\", that nobody can tell apart: one of them stays, {instead} for the other")
        elif kind == "chip" and not re.search(NAMED["chip"], str(part.get("label")), re.I):      # « code machine » written under a processor (2026-12-27)
            found.append(f"SUMMARY_FLOW: \"chip\" is drawn as a processor, over « {part['label']} »: its label names it (« processeur », « puce »), or {instead}")
        elif kind in ("curve", "bars") and FALLS.search(str(part.get("label"))):
            found.append(f"SUMMARY_FLOW: \"{kind}\" is drawn growing, over « {part['label']} »: {instead}")      # « gains décroissants » under bars that climb (2026-12-27)
        elif kind == "bars" and re.search(r"infini|sans (?:fin|limite)", str(part.get("label")), re.I):
            found.append(f"SUMMARY_FLOW: \"bars\" are four bars that end, over « {part['label']} »: \"symbol\" \"∞\"")      # (2026-12-27)
        elif kind == "curve" and SWINGS.search(str(part.get("label"))):
            found.append(f"SUMMARY_FLOW: \"curve\" only climbs, over « {part['label']} »: \"wave\", that goes over and under its line")
        elif kind == "symbol" and re.search(r"\d ?(?:k|m)?V$", str(part.get("symbol")).strip()) and re.search(r"\bcourant\b", str(part.get("label")), re.I):
            found.append(f"SUMMARY_FLOW: « {part['symbol']} » is a voltage, over « {part['label']} »: say « tension »")      # sent back (trial « chargeur », 2026-12-27)
        elif kind == "symbol" and (why := no_symbol(part.get("symbol"), others)):
            found.append(f"SUMMARY_FLOW: {why}")
        elif in_series and kind == "bars" and re.fullmatch(r"\d[\d ]*(?:,\d+)? ?[€%]?", str(part.get("label")).strip()):
            found.append(f"SUMMARY_FLOW draws growing bars for one figure, « {part['label']} »: \"symbol\" with this figure, and what it is as its label")
    if in_series and domain == "electronics":
        found += [f"SUMMARY_FLOW: its sentence names « {word} », that none of its parts shows: a part with its name as label (picture \"{kind}\" if the video drew one), or a sentence without it" for kind, word in named_not_drawn(state, domain)]
    if in_series and found:                   # told what it may use too, not only what is refused: three answers turned in a circle, and the run stopped (Maxwell 2/4, 2026-12-28)
        may = [f'"{k}"' for k, by in SHOWN_BY.items() if drew & (by - {BUILT}) and domain in CLOSING.get(k, (domain,))]
        found[-1] += f" (the pictures this video showed and may recall: {', '.join(may)})" if may else ""
    strange = placed.new_amounts(state, others) if in_series else []
    if in_series and (why := two_ratios(state.get("sentence"), " | ".join(t for s in others for t in placed.steps_of(s) or []))):
        found.append(f"SUMMARY_FLOW: {why}")
    return found + ([f"SUMMARY_FLOW writes {', '.join(strange)}, that the video never showed: the same example with its own figures"] if strange else [])


def half_empty(name, state):
    """A table opened a video with 9 cells out of 12 empty, « to be filled » by nobody (trial « credit », 2026-12-26)."""
    if name == "BAR_CHART":                   # two prices (1 and 2) beside 100 and 50 sandwiches: two bars nobody could see (r26, 2026-12-27)
        high = [abs(b["value"]) for b in state.get("bars") or [] if isinstance(b, dict) and isinstance(b.get("value"), (int, float))]
        if sum(v < 0.04 * max(high, default=0) for v in high) > 1:
            return "BAR_CHART: several bars too small to be seen beside the largest: one kind of thing only (prices, or quantities, never both), of comparable sizes"
    if name == "SPEED_RACE":                 # « l'électron à 0,1 mm/s mettrait 95 064 ans »: at rest, refused, then given the smallest speed allowed (2026-12-27)
        from app.agent.agent010_html_renderer import RACE_SPEED_UNITS
        fast = [r["speed"] * RACE_SPEED_UNITS[r["unit"]] for r in state.get("runners") or [] if isinstance(r, dict) and isinstance(r.get("speed"), (int, float)) and r.get("unit") in RACE_SPEED_UNITS and r["speed"] > 0]
        if fast and max(fast) > 1e9 * min(fast):
            return "SPEED_RACE: one runner is over a billion times slower: it stands still, nothing is compared; two things that everybody knows moving (sound, a plane, a rocket, light)"
    rows = [r for r in state.get("rows") or [] if isinstance(r, list)] if name == "TABLE" else []
    if name == "TABLE" and len(rows) == 1:    # a table of one line, that changes nothing (r26)
        return "TABLE: one row compares nothing: 2 rows at least (before, after), or another drawing"
    cells = [str(c).strip() for r in rows for c in r]
    return "TABLE: no column left empty: only the columns whose figures are known and told, 4 at most" if cells and sum(c in ("", "-", "?") for c in cells) > len(cells) / 4 else None


def undrawable(scenes, domain, built=True):
    """The scenes whose picture cannot be drawn at all, with the reason: such a script always failed at the storyboard, after three more
    calls (part 2, 2026-12-23: a LOGIC_CIRCUIT without a gate, let through once the script's attempts were spent)."""
    from app.pieces import general
    found = []
    for scene in scenes:
        name, state = shown(scene) or ("", {})
        if name == BUILT and not built:
            found.append(f"scene {scene.get('scene_id')}: {NOT_BUILT}")
            continue
        if name in (DOMAIN_PIECES.get(domain) or {}):
            why = DOMAIN_PIECES[domain][name].problem(state)
        elif name == "PHOTO":
            why = choice.photo_problem(state)
        elif name in INSTRUMENTS.get(domain, {}) or name in choice.real_lines(domain):
            why = general.problem(name, state) or half_empty(name, state) or choice.called_problem(state.get("part"), state.get("label"))
        else:
            why = {BUILT: lambda s: built_problem(s, domain), TIMELINE: timeline_problem, FORMULA: formula_problem}.get(name, lambda s: f"{name or 'no picture'}: not in the list")(state)
        if why:
            found.append(f"scene {scene.get('scene_id')}: {name} cannot be drawn this way ({why}): correct its values, or take another piece of the list")
    return found + ([] if built else compared_twice(scenes))


# « M = ( 1  0 ; 0  0 ) », « [[1,0],[0,0]] »: on one line it is read « 10;00 » (the user, 2026-12-28)
_NUMBERS = r"\s*[-−]?[\d½⅓¼,./]+(?:\s+|\s*,\s*)[-−]?[\d½⅓¼,./]+\s*"
FLAT_MATRIX = re.compile(rf"\s*:?\s*(?:\w+(?:⁻¹|\^-1)?\s*=\s*)?(?:\({_NUMBERS};{_NUMBERS}\)|\[\s*\[{_NUMBERS}\]\s*,\s*\[{_NUMBERS}\]\s*\]|\[{_NUMBERS};{_NUMBERS}\])")
# a matrix does nothing by itself: each point is multiplied by it, and the picture comes out stretched (the user, 2026-12-28)
MATRIX_ACTS = re.compile(r"\b(?:matrice|M|inverse)\b[^.?!:;]{0,45}?\b(?:étire|penche|écrase|aplatit|déforme|incline|tourne|double|déplace|envoie|remet|ramène|transforme|redresse|échange|annule)\b", re.I)


def matrix_problems(scenes):
    if not any((shown(s) or ("",))[0] in ("MATRIX", "MATRIX_INVERSE") for s in scenes):
        return []
    problems, texts = [], [(s.get("scene_id"), str(s.get("narration_text") or "")) for s in scenes]
    for sid, text in texts:
        for sentence in re.split(r"(?<=[.?!])\s+", text):
            acts = MATRIX_ACTS.search(sentence)
            if acts and not re.search(r"multipli", sentence, re.I):
                problems.append(f"scene {sid}: « {acts[0]} »: a matrix does nothing by itself; say what is done, then what is seen: « On multiplie chaque point de l'image par la matrice M : l'image devient deux fois plus large. »")
                break
    if not problems and not any(re.search(r"multipli", t, re.I) for _, t in texts):
        problems.append(f"scene {texts[0][0]}: nobody says that each point is multiplied by the matrix: say it when the picture changes")
    return problems


def show_problems(scenes, domain, in_series=False):
    """in_series: one idea a video (app/series.py), the same piece may come twice in a row, its values changing.
    What the script is asked to fix about its pictures (empty when they are right)."""
    pieces = DOMAIN_PIECES.get(domain) or {}
    problems, used, previous, played = [], {}, None, {}
    first, last = (str(scenes[0].get("scene_id")), str(scenes[-1].get("scene_id"))) if scenes else (None, None)
    for scene in scenes:
        sid = str(scene.get("scene_id"))
        show = scene.get("show")
        if not isinstance(show, dict) or not isinstance(show.get("piece"), str):
            problems.append(f"scene {sid}: no \"show\": choose what it shows from the list (piece, state, sees)")
            previous = None
            continue
        name, state = show["piece"].strip().upper(), show.get("state")
        state = state if isinstance(state, dict) else {}
        if name in pieces:
            why = pieces[name].problem(state)
            why = why and f"{why}; you gave {json.dumps(state, ensure_ascii=False)[:200]}"
        elif name in INSTRUMENTS.get(domain, {}):
            why = instrument_problem(name, state)
        elif name == "PHOTO":
            why = choice.photo_problem(state)
        elif name in choice.real_lines(domain):
            why = instrument_problem(name, state) or choice.called_problem(state.get("part"), state.get("label"))
        elif name == BUILT:
            why = NOT_BUILT if in_series else built_problem(state, domain)
        elif name == TIMELINE:
            why = timeline_problem(state)
        elif name == FORMULA:
            why = formula_problem(state)
        else:
            problems.append(f"scene {sid}: {name} is not in the list: choose one of "
                            f"{', '.join(list(pieces) + list(INSTRUMENTS.get(domain, {})) + list(OTHER))}")
            previous = None
            continue
        if why:
            problems.append(f"scene {sid}: {why}" if str(why).startswith(name) else f"scene {sid}: {name}: {why}")
        if not str(show.get("sees") or "").strip():
            problems.append(f"scene {sid}: say in \"sees\" what the viewer sees appear")
        if not str(show.get("result") or "").strip() or not str(show.get("idea") or "").strip():
            problems.append(f"scene {sid}: say in \"idea\" the one thing to understand, and in \"result\" what the viewer observes at "
                            f"the end that proves it")
        said = len(DEFINITION.findall(str(scene.get("narration_text") or "")))
        if said > DEFINITIONS_MAX + 1:         # one is asked; a second one is left alone, "c'est" is also plain French
            problems.append(f"scene {sid}: {said} definitions (« c'est », « s'appelle »): show the example, keep the one word it needs")
        length = len(str(scene.get("narration_text") or "").split())
        if length > max(SCENE_WORDS_MAX * 1.25, 13 * len(scene["told"]) if isinstance(scene.get("told"), list) else 0):      # seven steps told one by one: seven short sentences
            problems.append(f"scene {sid}: {length} words on one picture ({SCENE_WORDS_MAX} at most): cut what repeats the picture, or "
                            f"make two scenes with two pictures")
        if sid == str(scenes[0].get("scene_id")) and name in (TIMELINE, FORMULA):
            problems.append(f"scene {sid}, the hook: a {name} opens on nothing to see: show the most striking piece of "
                            f"the subject, the one that makes its question visible")
        if not goes_on((name, state)):
            used.setdefault(name if name in (TIMELINE, FORMULA, BUILT) else picture(name, state), []).append(sid)
        mark = (name, json.dumps(state, sort_keys=True))
        if mark == previous:
            problems.append(f"scene {sid}: the same {name} with the same values as the scene before: a step further "
                            f"(\"upto\": more of its steps, the same values) or another piece")
        elif mark in played and name in pieces and not (played[mark] == first and sid == last):
            problems.append(f"scene {sid}: {name} plays again exactly what scene {played[mark]} showed: this scene's own idea is not on "
                            f"screen; show IT (another piece, or its next steps), or leave the scene out")
        played.setdefault(mark, sid)
        previous = mark
        problems += [f"scene {sid}: {w}" for w in closing_problems(state, [s for s in scenes if s is not scene], domain, in_series)] if name == "SUMMARY_FLOW" else []
    for scene in scenes:
        spelled = BITS_SPELLED.search(str(scene.get("narration_text") or ""))
        if spelled:
            problems.append(f"scene {scene.get('scene_id')}: « {spelled[0]} » is read aloud digit by digit: the screen shows the bits; say which "
                            f"cases are on, or the number they make")
        if any(FLAT_MATRIX.search(t) for t in re.findall(r'"((?:[^"\\]|\\.)*)"', json.dumps((scene.get("show") or {}).get("state") or {}, ensure_ascii=False))):
            problems.append(f"scene {scene.get('scene_id')}: a matrix written on one line cannot be read: MATRIX or MATRIX_INVERSE writes it in rows, or in an EQUATION_STEPS as \\\\begin{{pmatrix}}")
    problems += choice.problems(scenes, domain) + (matrix_problems(scenes) if domain == "math" else [])
    if in_series:
        problems += series_problems(scenes, in_series)
    drawn = sorted({(shown(s) or ("",))[0] for s in scenes} & FIVE_VOLTS) if domain == "electronics" else []
    for scene in scenes if drawn else []:
        level = OTHER_LEVEL.search(str(scene.get("narration_text") or ""))
        if level:
            problems.append(f"scene {scene.get('scene_id')}: the voice says « {level[0]} », {drawn[0]} writes « 5 V » on screen: the same levels in the whole "
                            f"video, 0 V and 5 V, in the voice and in every state")
    for scene in scenes:
        why = film_problem(film_fitted(scene), str(scene.get("scene_id")) == first) if scene.get("film") else None
        if why:
            problems.append(f"scene {scene.get('scene_id')}: {why}")
    texts = [str(s.get("narration_text") or "").strip() for s in scenes]
    for what, count in (("« regardez »", sum("regardez" in t.casefold() for t in texts)),
                        ("a question as the last sentence", sum(t.endswith("?") for t in texts))):
        if count > TIC_MAX + 1:
            problems.append(f"{what} in {count} scenes ({TIC_MAX} at most): a tic; say directly what happens")
    for key, sids in used.items():
        most = {TIMELINE: TIMELINE_SCENES_MAX, FORMULA: FORMULA_SCENES_MAX, BUILT: BUILT_SCENES_MAX}.get(key, beats_of(key if isinstance(key, str) else key[0]))      # the plan's own limit: three beats planned were refused here, with no way out
        if len(sids) > most:
            name = key if isinstance(key, str) else key[0] + (f" {key[1]}" if key[1] != "{}" else "")
            problems.append(f"scenes {', '.join(sids)}: {name} in {len(sids)} scenes (at most {most}, whatever its "
                            f"numbers: the same image): show another part of the subject in some of them")
    return problems


def shown(scene):
    """(piece, state) a script scene chose, or None."""
    show = scene.get("show") if isinstance(scene, dict) else None
    if not isinstance(show, dict) or not isinstance(show.get("piece"), str):
        return None
    return show["piece"].strip().upper(), show.get("state") if isinstance(show.get("state"), dict) else {}
