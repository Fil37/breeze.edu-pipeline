"""
What each scene SHOWS, chosen when the script is written (drawn channels only, the chalk trial of 2026-12-07).

The Riemann trials drew the pictures last: agent002 made a chronology, agent003 wrote the words with a free idea of a
picture (« deux silhouettes travaillent à deux tables »), and agent004 could only illustrate fixed words with what it
had: 9 scenes of zeros in trial 1, 6 timelines in trial 3, never a prime number on screen. Here the script picks,
for every scene, one thing to show from a closed list (a worked-out piece with its values, a TIMELINE, or one
formula), and the narration says what the viewer sees; agent004 then lays it out and invents nothing.

  drawn_channel(channel_id)   the channel's theme draws (chalk)
  show_menu(domain)           the list the script chooses from, with each piece's values
  show_problems(scenes, domain)   what is sent back to the script (a scene with nothing to show, an unknown piece,
                              values the piece refuses, the same picture over and over, too many timelines)
  shown_entities(show)        what agent004 must find in the scene's brief
"""

import json

from app.pieces import economics, german, maths, numbers, physics, story

# the story's pieces (2026-12-15) carry the number theory; CONVERGENCE, MAGNITUDE_BARS and SUMMARY_FLOW serve every subject
EVERY_SUBJECT = {k: story.PIECES[k] for k in ("CONVERGENCE", "MAGNITUDE_BARS", "SUMMARY_FLOW")}
DOMAIN_PIECES = {"math": {**story.PIECES, **numbers.PIECES, **maths.PIECES},
                 "physics_math": {**physics.PIECES, **maths.PIECES, **EVERY_SUBJECT},
                 "economics": {**economics.PIECES, **EVERY_SUBJECT}, "language": german.PIECES}
# what a piece is for, as the script writer chooses it (its doc says the values)
WHAT = {
    "PRIME_SIEVE": "which numbers are prime: the sieve of Eratosthenes crossing out the multiples, the primes left and counted",
    "PRIME_STAIRS": "how many primes up to x: the staircase π(x) against x / ln x and li(x)",
    "PRIME_BLOCKS": "the primes thin out: how many in each block of numbers, falling like 1 / ln x",
    "ZETA_LINE": "where the zeros of ζ lie: |ζ(1/2 + it)| touching zero, each zero landing on the critical line",
    "CONVERGENCE": "values going step by step towards one: the series 1 + 1/4 + 1/9 + ... reaching π²/6, a sum, a saving",
    "MAGNITUDE_BARS": "values thousands of times apart on a scale of powers of ten, or a count set against infinity",
    "SUMMARY_FLOW": "the closing picture: two to four small drawings joined by arrows, what led to what",
    "COMPLEX_PLANE": ("a complex number as a point and an arrow; a product as a rotation, multiplying again and again "
                      "(the powers: 1, i, −1, −i), a sum, a conjugate, the n-th roots"),
    "POLYGON": "a polygon's sides, angles, area and perimeter (Pythagoras on a right triangle)",
    "MATRIX": "a matrix bending the plane (its determinant as the area factor), or a product cell by cell",
    "VECTOR_FIELD": "a field of arrows and a particle's path in it",
    "SURFACE_3D": "a surface z = f(x, y) in 3D and its level curves",
}
TIMELINE = "TIMELINE"
FORMULA = "TEX_FORMULA"
OTHER = {TIMELINE: 'dates on a line, to scale: {"events": [{"date": "1859", "label": "Riemann"}, ...]} (2 to 5 events)',
         FORMULA: 'one relation written large: {"latex": "\\\\zeta(s) = 0"}: only when the scene is about the relation itself'}
# The same picture: a piece with the same kind of drawing (its "operation", "mode"...), whatever its numbers: trial 4
# showed the zeros of zeta (now ZETA_LINE) with 10, 8 and 8 zeros, three times the same image; COMPLEX_PLANE "multiply" then "powers" then
# "roots" are three pictures.
PIECE_SCENES_MAX = 2        # the same picture in more scenes: the video says one thing (the zeros in 9 of 12, trial 1)
TIMELINE_SCENES_MAX = 2     # dates are said; a timeline as the picture of more scenes is a history lesson (6 of 12, trial 3)
FORMULA_SCENES_MAX = 1      # a formula alone is a line of writing on black (3 of 10 in trial 4: empty scenes)
MODE_KEYS = ("operation", "mode", "field", "surface", "series", "table", "regular")


def picture(name, state):
    """What a scene's picture looks like, its numbers aside: (piece, its kind of drawing)."""
    state = state if isinstance(state, dict) else {}
    return name, json.dumps({k: state[k] for k in MODE_KEYS if k in state}, sort_keys=True)


def drawn_channel(channel_id):
    """True for a channel whose theme draws (chalk)."""
    from app.agent.agent010_html_renderer import channel_style
    return channel_style(channel_id).get("name") == "chalk"


def values_of(doc):
    """The doc's « initial_state ... » part: the values the script writer chooses."""
    at = doc.find("initial_state")
    return doc[at:] if at >= 0 else doc


def show_menu(domain):
    pieces = DOMAIN_PIECES.get(domain) or {}
    lines = [f"  {name}: {WHAT.get(name, '')}{'; ' if name in WHAT else ''}{values_of(piece.doc)}"
             for name, piece in pieces.items()]
    lines += [f"  {name}: {text}" for name, text in OTHER.items()]
    return "\n".join(lines)


SHOW_RULES = """
DRAWN STYLE: this channel draws the mathematics itself, worked out by the program, on a black board. You choose
what each scene SHOWS, now, with its values; the narration then says what the viewer sees.
- Every scene gets "show": {{"piece": <one name of the list below>, "state": <its values, as the list says>,
  "sees": "<in French, 8 to 20 words: what the viewer sees appear, in order>"}}.
- Pick the piece from what the scene is about: the primes themselves, how many there are, how they thin out, the
  zeros, the series... A date or a person is SAID; the picture is what they found (Riemann: the zeros and the count
  of primes; Hadamard and La Vallée-Poussin: the count of primes following x / ln x; Hardy: zeros on the line...).
- The narration describes the drawing as it appears ("regardez : on barre les multiples de 2, puis de 3...",
  "la marche monte d'un cran à chaque nombre premier"), with the values of "state"; a number the piece works out
  (a count, a sum) is said only if you are certain of it: the screen shows it anyway.
- Variety is the rule: the same picture in {piece_max} scenes at most (a piece with the same kind of drawing, even with
  other numbers, is the same image; another "operation" of the piece is another picture), never twice in a row;
  {timeline_max} TIMELINE scenes at most; {formula_max} scene of a formula alone at most (a line of writing on black).
  Scene 1, the hook, shows a piece (the most striking picture of the subject), never a TIMELINE nor a formula.
The list (piece: what it shows; its values):
{menu}
"""


def show_rules(domain):
    return SHOW_RULES.format(piece_max=PIECE_SCENES_MAX, timeline_max=TIMELINE_SCENES_MAX,
                             formula_max=FORMULA_SCENES_MAX, menu=show_menu(domain))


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


def show_problems(scenes, domain):
    """What the script is asked to fix about its pictures (empty when they are right)."""
    pieces = DOMAIN_PIECES.get(domain) or {}
    problems, used, previous = [], {}, None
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
        elif name == TIMELINE:
            why = timeline_problem(state)
        elif name == FORMULA:
            why = formula_problem(state)
        else:
            problems.append(f"scene {sid}: {name} is not in the list: choose one of {', '.join(list(pieces) + list(OTHER))}")
            previous = None
            continue
        if why:
            problems.append(f"scene {sid}: {why}" if str(why).startswith(name) else f"scene {sid}: {name}: {why}")
        if not str(show.get("sees") or "").strip():
            problems.append(f"scene {sid}: say in \"sees\" what the viewer sees appear")
        if sid == str(scenes[0].get("scene_id")) and name in (TIMELINE, FORMULA):
            problems.append(f"scene {sid}, the hook: a {name} opens on nothing to see: show the most striking piece of "
                            f"the subject, the one that makes its question visible")
        used.setdefault(name if name in (TIMELINE, FORMULA) else picture(name, state), []).append(sid)
        mark = (name, json.dumps(state, sort_keys=True))
        if mark == previous:
            problems.append(f"scene {sid}: the same {name} with the same values as the scene before: a step further "
                            f"(other values) or another piece")
        previous = mark
    for key, sids in used.items():
        most = {TIMELINE: TIMELINE_SCENES_MAX, FORMULA: FORMULA_SCENES_MAX}.get(key, PIECE_SCENES_MAX)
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
