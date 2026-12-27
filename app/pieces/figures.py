"""
The figures the voice says against the ones its drawing writes (2026-12-25). The writer picks a drawing and its values; the drawing works out the rest,
which the writer never saw: over a loan of 3 000 € at 2 % it said « 3 120 euros au total », and the review sent such scenes back, one after the other.
  said(text)          [(value, how it was written)] for each number said with a unit, in digits or in words (« un virgule trois tonne »)
  not_drawn(scene, scenes)   why this scene's figures cannot stay: said, but on no drawing so far, with what its drawing really writes; or None
"""

import math
import re
from functools import lru_cache

UNIT = re.compile(r"(?:tonnes?|kilos?|kilogrammes?|grammes?|milligrammes?|kg|mg|g|litres?|l|(?:kilo|centi|milli|micro|nano)?m[èe]tres?|km|cm|mm|m|(?:kilo|milli)?volts?|k?v|mv|"
                  r"(?:kilo|m[ée]g)?-?ohms?|k?ω|(?:milli)?amp[èe]res?|ma|a|(?:milli|micro|nano)?secondes?|(?:mill|million|milliard)i[èe]mes?|ms|µs|s|minutes?|heures?|jours?|mois|ans?|ann[ée]es?|euros?|dollars?|€|%|"
                  r"pour ?cents?|degr[ée]s?|°c?|newtons?|n|joules?|j|(?:kilo)?watts?|w|(?:kilo|m[ée]ga|giga)?hertz|hz|khz|mhz|ghz|bars?|pascals?|fois|(?:milli|micro|nano)?farads?|[mµn]f)$", re.I)
TOKEN = re.compile(r"\d[\d \u202f\xa0]*(?:[.,]\d+)?|[^\W\d_]+|[€%°µ]", re.U)


@lru_cache(maxsize=1)
def words():
    """{"cent vingt-cinq" as a tuple of words: 125} up to 999, and the longest."""
    from num2words import num2words
    table = {}
    for n in range(1000):
        form = tuple(num2words(n, lang="fr").replace("-", " ").split())
        table[form] = n
        table.setdefault(tuple(w.rstrip("s") if w in ("cents", "vingts") else w for w in form), n)
    table[("une",)] = 1
    return table, max(map(len, table))


def small(tokens, i):
    """(a number under a thousand read at i, the place after it), or (None, i)."""
    table, longest = words()
    for size in range(longest, 0, -1):
        value = table.get(tuple(tokens[i:i + size]))
        if value is not None and i + size <= len(tokens):
            return value, i + size
    return None, i


def spoken(tokens, i):
    """(the number said in words at i, the place after it), or (None, i)."""
    total, at, found = 0, i, False
    while True:
        value, after = small(tokens, at)
        scale = {"mille": 1000, "million": 1e6, "millions": 1e6, "milliard": 1e9, "milliards": 1e9}.get(tokens[after] if after < len(tokens) else "")
        if scale and (value is not None or scale == 1000):
            total, at, found = total + (1 if value is None else value) * scale, after + 1, True
            continue
        if value is not None:
            total, at, found = total + value, after, True
        break
    if found and at < len(tokens) and tokens[at] == "virgule":
        zeros, after = 0, at + 1
        while after < len(tokens) and tokens[after] in ("zéro", "zero"):
            zeros, after = zeros + 1, after + 1
        value, after = small(tokens, after)
        if value is not None:
            digits = "0" * zeros + str(value)
            return total + int(digits) / 10 ** len(digits), after
    return (total, at) if found else (None, i)


def said(text):
    tokens = [t.lower().strip() for t in TOKEN.findall(str(text or "").replace("-", " "))]
    out, i = [], 0
    while i < len(tokens):
        if tokens[i][0].isdigit():
            try:
                value, after = float(re.sub(r"[ \u202f\xa0]", "", tokens[i]).replace(",", ".")), i + 1
            except ValueError:
                value, after = None, i + 1
        else:
            value, after = spoken(tokens, i)
        if value is None:
            i = max(i + 1, after)
            continue
        if tokens[i][0].isdigit() and tokens[after:after + 1] == ["virgule"] and after + 1 < len(tokens) and tokens[after + 1].isdigit():      # « 38 virgule 3 degrés »
            value, after = float(f"{int(value)}.{tokens[after + 1]}"), after + 2
        if after < len(tokens) and (UNIT.fullmatch(tokens[after]) or tokens[after:after + 2] in (["pour", "cent"], ["pour", "cents"])):
            out.append((value, " ".join(tokens[i:after + (2 if tokens[after] == "pour" else 1)])))
        i = after
    return out


SCALE = {"mass": {"tonne": 1e6, "t": 1e6, "kilo": 1e3, "kilogramme": 1e3, "kg": 1e3, "gramme": 1, "g": 1, "milligramme": 1e-3, "mg": 1e-3},
         "length": {"kilomètre": 1e3, "km": 1e3, "mètre": 1, "m": 1, "centimètre": 1e-2, "cm": 1e-2, "millimètre": 1e-3, "mm": 1e-3, "micromètre": 1e-6, "µm": 1e-6, "nanomètre": 1e-9, "nm": 1e-9},
         "time": {"millième": 1e-3, "millionième": 1e-6, "milliardième": 1e-9, "minute": 60, "seconde": 1, "s": 1, "milliseconde": 1e-3, "ms": 1e-3, "microseconde": 1e-6, "µs": 1e-6, "nanoseconde": 1e-9, "ns": 1e-9},
         "voltage": {"kilovolt": 1e3, "kv": 1e3, "volt": 1, "v": 1, "millivolt": 1e-3, "mv": 1e-3}, "current": {"ampère": 1, "a": 1, "milliampère": 1e-3, "ma": 1e-3},
         "resistance": {"mégaohm": 1e6, "mω": 1e6, "kiloohm": 1e3, "kilohm": 1e3, "kω": 1e3, "ohm": 1, "ω": 1},
         "capacity": {"millifarad": 1e-3, "mf": 1e-3, "microfarad": 1e-6, "µf": 1e-6, "nanofarad": 1e-9, "nf": 1e-9, "farad": 1}}
MEASURED = re.compile(r"(\d[\d \u202f\xa0]*(?:,\d+)?)[ \u202f\xa0]*([^\W\d_]+)")


def measure(value, unit):
    """(what is measured, the value in one same unit): 10 kg and 10 t are not the same, 0,01 s and 10 ms are. None for another unit."""
    unit = unit.lower()
    for kind, scale in SCALE.items():
        factor = scale.get(unit) or (scale.get(unit[:-1]) if unit.endswith("s") and len(unit) > 3 else None)
        if factor:
            return kind, value * factor
    return None


def digits(value):
    """Its figures without their power of ten (0,01 s and 10 ms are the same), from 1 to 10; 0 stays 0."""
    return 0.0 if not value else abs(value) / 10 ** math.floor(math.log10(abs(value)) + 1e-12)


PLAIN = re.compile(r"(?:€|%|euros?|dollars?|pour cents?|degr[ée]s?|°c?|fois|jours?|mois|ans?|ann[ée]es?|heures?|minutes?)$", re.I)      # no thousandth of them: 80 € is not 8 €


def same(value, drawn, unit=""):
    """Said as drawn, or rounded (7,6 for 7,59)."""
    if PLAIN.search(unit) and value and drawn and not 0.5 < abs(value / drawn) < 2:
        return False
    a, b = digits(value), digits(drawn)
    figures = len(re.sub(r"\D", "", f"{a:.6g}").rstrip("0")) or 1
    return abs(a - b) <= 0.5001 * 10 ** (1 - max(figures, 2)) or abs(abs(a - b) - 9) < 0.06


def drawn_numbers(scene, measures=False):
    """Every number a scene's drawing writes, and the values it was given; None for a scene whose picture writes none by itself (a photo, a thing built).
    measures: only what it writes with its unit, as measure() gives it."""
    from app.pieces import DRAWN, general, placed, show
    name, state = show.shown(scene) or ("", {})
    if name in general.STEPS and general.steps(name, state):
        written = placed.steps_of(scene)
    elif name not in DRAWN or DRAWN[name].problem(state):
        return None
    else:
        written = [placed.texts_of(layer) for layer in DRAWN[name].draw(state, *DRAWN[name].size)["layers"]] + (placed.steps_of(scene) or [])
    found = [float(re.sub(r"[ \u202f\xa0]", "", m).replace(",", ".")) for text in written for m in re.findall(r"\d[\d \u202f\xa0]*(?:,\d+)?", text)]
    if measures:
        read = [measure(float(re.sub(r"[ \u202f\xa0]", "", m).replace(",", ".")), u) for text in written for m, u in MEASURED.findall(text)]
        return [m for m in read if m]

    def given(v):
        if isinstance(v, bool):
            return []
        if isinstance(v, (int, float)):
            return [float(v)]
        return [n for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for n in given(x)]
    return found + given(state)


def not_drawn(scene, scenes):
    from app.pieces import placed, show
    mine = drawn_numbers(scene)
    if mine is None:
        return None
    seen = [] if show.shown(scene)[0] == "SUMMARY_FLOW" else list(mine)          # a closing picture proves nothing: it recalls what was drawn
    for other in scenes[:next((i for i, s in enumerate(scenes) if s is scene), len(scenes))]:
        seen += drawn_numbers(other) or []
    upto = scenes[:next((i for i, s in enumerate(scenes) if s is scene), len(scenes))] + [scene]
    measured = [m for s in upto for m in drawn_numbers(s, measures=True) or []]

    def shown(value, words):
        here = measure(value, words.split()[-1])
        alike = [v for kind, v in measured if here and kind == here[0]]
        if alike:                              # the drawing writes a mass, the voice says one: the same, not only the same digits (10 kg over 10 tonnes, 3 revisions, 2026-12-25)
            return any(abs(here[1] - v) <= 0.05 * abs(v) for v in alike)
        return any(same(value, d, words) for d in seen)
    wrong = [words for value, words in said(placed.before_next(scene.get("narration_text"))) if value != 1 and not shown(value, words)]
    if not wrong:
        return None
    name = show.shown(scene)[0]
    return (f"scene {scene.get('scene_id')}: the voice says {', '.join(f'« {w} »' for w in dict.fromkeys(wrong))}, that its drawing does not show: a figure heard is a figure seen. "
            f"{name} works out and writes, step by step: " + placed.listed(placed.due(scene) or [])
            + ". Say its figures, or none, or give it other values")


def numbers_said(text):
    """Every number over 10 of the text, in figures or in words, with or without a unit (« 253 paires »)."""
    tokens, out, i = [t.lower().strip() for t in TOKEN.findall(str(text or "").replace("-", " "))], [], 0
    while i < len(tokens):
        value, after = (float(re.sub(r"[ \u202f\xa0]", "", tokens[i]).replace(",", ".")), i + 1) if re.fullmatch(r"\d[\d \u202f\xa0]*(?:[.,]\d+)?", tokens[i]) else spoken(tokens, i)
        if value is not None and value > 10:
            out.append(value)
        i = max(i + 1, after)
    return out


def goes_back(scenes):
    """The last scene goes back to the figures of an earlier drawing while another one is on screen: « 23 personnes suffisent, car 253 paires se comparent » over the toss of a coin, two
    revisions the storyboard could not repair (trial « anniversaire », 2026-12-27). None when it closes on what is there."""
    from app.pieces import placed, show
    if len(scenes) < 2:
        return None
    last = scenes[-1]
    mine, name = drawn_numbers(last), (show.shown(last) or ("",))[0]
    if mine is None or name == "SUMMARY_FLOW":
        return None
    before = [n for s in scenes[:-1] for n in drawn_numbers(s) or []]
    near = lambda v, all_: any(abs(v - n) <= 0.005 * abs(v) for n in all_)      # noqa: E731
    gone = list(dict.fromkeys(v for v in numbers_said(placed.before_next(last.get("narration_text"))) if near(v, before) and not near(v, mine)))
    if len(gone) < 2:
        return None
    return (f"scene {last.get('scene_id')}: the voice goes back to {', '.join(f'{v:g}' for v in gone)}, that {name} does not show: the earlier drawing is no longer on screen. "
            "Say it in the scene that shows it, and conclude here on what is on screen, without these figures")


STEP_WORDS = 3               # words a step needs to come on


def too_few_words(scene):
    """A drawing with more steps than the voice has words for: some come on no word, and the run stopped at the storyboard."""
    from app.pieces import placed, show
    steps, words = placed.due(scene), len(str(scene.get("narration_text") or "").split())
    if not steps or words >= STEP_WORDS * len(steps):
        return None
    return (f"scene {scene.get('scene_id')}: {show.shown(scene)[0]} has {len(steps)} steps with these values and the voice {words} words: tell each step, in this order: "
            + placed.listed(steps) + "; or give it values with fewer steps")
