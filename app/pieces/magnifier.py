"""
What a magnifying glass does, for a beginner (2026-12-25, the user did not like the magnifier video of 2026-12-05: formulas beside a small lens diagram,
half empty screens, and the idea itself never drawn). Closer, a thing takes a wider angle in the eye, so it looks bigger; too close, the eye sees it
blurred. The glass lets the eye see it sharp from very near. Three pictures of that: "closer", "glass", "real" (the letter itself never changes).

The heights are drawn taller than the distances (real angles, under 5°, could not be seen); the ratios are the real ones: angle seen = size / distance.
"""

import math

from app.pieces.draw import BLUE, GREEN, ORANGE, RED, Drawing, Piece, check_numbers, fr, number

NEAR = 25                   # cm: under it an ordinary eye sees blurred
CAP = 0.727                 # a capital's height over its font size (Inter)
KINDS = ("closer", "glass", "real")


def is_tall(width, height):
    return height > 0.8 * width


def problem(state):
    kind = state.get("kind")
    if kind not in KINDS:
        return 'MAGNIFIER "kind" is "closer", "glass" or "real"'
    letter = state.get("letter", "A")
    if not (isinstance(letter, str) and len(letter) == 1 and letter.isalpha() and letter in "ABCDEFGHKLNPRSTUVXYZ"):
        return 'MAGNIFIER "letter": one capital letter, not a wide one like M or W ("A")'
    wrong = check_numbers(state, {"focal": (2.5, 10, False), "size": (1, 6, False)})
    if wrong:
        return "MAGNIFIER " + wrong
    far = state.get("distances", [50, 25, 5])
    if kind == "closer" and not (isinstance(far, list) and 2 <= len(far) <= 3 and all(number(d) and 5 <= d <= 60 for d in far) and far == sorted(set(far), reverse=True)):
        return 'MAGNIFIER "distances": 2 or 3 distances in cm, nearer and nearer, 5 to 60 ([50, 25, 5])'
    return None


def _letter(layer, x, y, high, letter, c="ink", blur=False):
    """A capital `high` px high, its middle at (x, y)."""
    size, base = high / CAP, y + high / 2
    if not blur:
        return layer.text(x, base, letter, size=size, c=c, bold=True)
    for ring, n in ((0, 1), (0.05, 8), (0.1, 12)):              # copies all around: the page has no blur of its own
        for i in range(n):
            turn = 2 * math.pi * i / n
            layer.text(x + ring * high * math.cos(turn), base + ring * high * math.sin(turn), letter, size=size, c=c, bold=True).update(op=0.075, halo=False)
    return None


def _eye(layer, x, y, radius):
    """An eye looking right; its pupil is at (x, y)."""
    layer.circle(x - radius * 0.75, y, radius, fill="#FFFFFF", c="ink", w=3)
    layer.circle(x - radius * 0.2, y, radius * 0.45, fill=BLUE, c=BLUE, w=0)
    layer.circle(x - radius * 0.05, y, radius * 0.22, fill="#0F172A", c="#0F172A", w=0)


def _seen(layer, x, y, radius, high, letter, blur=False):
    layer.circle(x, y, radius, fill="#FFFFFF", c=RED if blur else "border", w=4)
    _letter(layer, x, y, high, letter, c="#0F172A", blur=blur)


def times(ratio):
    return f"{fr(ratio, 2)} fois"


def closer(state, width, height):
    far, letter, tall = state.get("distances", [50, 25, 5]), state.get("letter", "A"), is_tall(width, height)
    D, top = Drawing(width, height), 44
    gap, radius = (height - top) / len(far), 88 if tall else 92
    x0, seen_x, big = 46, width - radius - 6, 1.42 * radius
    high, text = 52 if tall else 60, 31 if tall else 32
    k = (seen_x - radius - high - 24 - x0) / far[0]
    says = []
    for i, d in enumerate(far):
        layer, y, x, blur = D.layer(), top + gap * (i + 0.42), x0 + k * d, d < NEAR
        if i == 0:
            layer.text(seen_x, 28, "Ce qu'on voit", size=28, c="muted", bold=True)
        colour = RED if blur else (GREEN, ORANGE, BLUE)[i]
        layer.poly([(x0, y), (x, y - high / 2), (x, y + high / 2)], fill=colour, op=0.22)
        for side in (-1, 1):
            layer.line(x0, y, x, y + side * high / 2, c=colour, w=3)
        _eye(layer, x0, y, 24)
        _letter(layer, x + high * 0.45, y, high, letter)
        layer.text(max(x, x0 + 60), y + high / 2 + 46, f"{fr(d)} cm", size=text, c="text", bold=True)
        _seen(layer, seen_x, y, radius, big * far[-1] / d, letter, blur)
        ratio = far[0] / d
        note = "" if i == 0 else f"{times(ratio)} plus grand" + (", mais flou" if blur else "")
        if blur:                                         # beside the letter, there is room there
            for j, line in enumerate((f"{times(ratio)} plus grand", "mais flou")):
                layer.text(x + high * 1.1 + 12, y - 6 + 40 * j, line, size=text, c=colour, anchor="start", bold=True)
        elif note:
            layer.text((x0 + x) / 2 + 20, y - high / 2 - 20, note, size=text, c=colour, bold=True)
        says.append(f"an eye looks at the letter {letter} from {fr(d)} cm, and what it sees" + (f": « {note} »" if note else ""))
    return D.out(says=says, ratios=[round(far[0] / d, 3) for d in far])


def glass(state, width, height):
    f, letter, tall = state.get("focal", 5), state.get("letter", "A"), is_tall(width, height)
    ratio, D = NEAR / f, Drawing(width, height)
    row, radius = height / 2, 88 if tall else 110
    x0, seen_x = 46, width - radius - 6
    high, big, text = min(60, (150 if tall else 200) / ratio), 1.42 * radius, 32
    k = (seen_x - radius - 0.5 * high * ratio - 16 - x0) / NEAR             # the big letter holds before the circle
    at, lens = x0 + k * NEAR, x0 + 0.13 * k * NEAR + 14
    near, y1, y2 = lens + k * f, row * 0.5, row * 1.5 + 10
    first = D.layer()
    first.text(seen_x, y1 - radius - 16, "Ce qu'on voit", size=28, c="muted", bold=True)
    first.poly([(x0, y1), (at, y1 - high / 2), (at, y1 + high / 2)], fill=ORANGE, op=0.22)
    for side in (-1, 1):
        first.line(x0, y1, at, y1 + side * high / 2, c=ORANGE, w=3)
    _eye(first, x0, y1, 24)
    _letter(first, at + high * 0.45, y1, high, letter)
    first.text(at, y1 + high / 2 + 46, f"{NEAR} cm", size=text, c="text", bold=True)
    _seen(first, seen_x, y1, radius, big / ratio, letter)
    second = D.layer()
    _eye(second, x0, y2, 24)
    half = 105
    bulge = [(0.5 * 26 * (1 - (j / 10) ** 2), half * j / 10) for j in range(-10, 11)]
    second.poly([(lens + dx, y2 + dy) for dx, dy in bulge] + [(lens - dx, y2 + dy) for dx, dy in reversed(bulge)], fill=BLUE, op=0.4, c=BLUE, w=3)
    second.text(lens, y2 - half - 16, "Loupe", size=text, c=BLUE, bold=True)
    _letter(second, near + high * 0.45, y2, high, letter)
    second.text(near + (34 if tall else 0), y2 + high / 2 + 46, f"{fr(f)} cm", size=text, c="text", bold=True)
    slope = high / 2 / (k * f)                       # the letter in the focal plane: seen through the glass under size / focal length
    third = D.layer()
    third.poly([(x0, y2), (lens, y2 - slope * (lens - x0)), (lens, y2 + slope * (lens - x0))], fill=GREEN, op=0.3)
    for side in (-1, 1):
        third.path([(near, y2 + side * high / 2), (lens, y2 + side * slope * (lens - x0)), (x0, y2)], c=GREEN, w=4)
    fourth = D.layer()
    for side in (-1, 1):
        fourth.path([(lens, y2 + side * slope * (lens - x0)), (at, y2 + side * slope * (at - x0))], c=GREEN, w=3, dash=True, draw=False)
    _letter(fourth, at, y2, high * ratio, letter, c=GREEN)["op"] = 0.45
    _seen(fourth, seen_x, y2, radius, big, letter)
    fourth.text(seen_x, y2 + radius + 40, times(ratio), size=text, c=GREEN, bold=True)
    return D.out(power=round(ratio, 3), says=[
        f"without a glass: an eye looks at the letter {letter} from {NEAR} cm, and what it sees, small", f"the same eye, a magnifying glass (« Loupe ») before it, the letter at {fr(f)} cm",
        "the light leaves the letter, bends in the glass and enters the eye under a wider angle", f"the eye sees a big sharp letter, farther behind (dashed): « {times(ratio)} »"])


def real(state, width, height):
    f, size, letter, tall = state.get("focal", 5), state.get("size", 4), state.get("letter", "A"), is_tall(width, height)
    ratio, D = NEAR / f, Drawing(width, height)
    big = 230
    high = big / ratio
    mm = high / size
    (x1, y1), (x2, y2), radius = ((width / 2, 150), (width / 2, 526), 180) if tall else ((330, 300), (1010, 300), 215)
    paper = D.layer()
    paper.rect(x1 - 190, y1 - 90, 380, 180, fill="#FFFFFF", c="border", sw=3, rx=12)
    _letter(paper, x1 + 40, y1, high, letter, c="#0F172A")
    paper.text(x1, y1 - 110, "Sur le papier", size=32, c="text", bold=True)
    left = x1 + 40 - high * 0.5 - 34
    for side in (-1, 1):
        paper.line(left - 10, y1 + side * high / 2, left + 10, y1 + side * high / 2, c=ORANGE, w=4)
    paper.line(left, y1 - high / 2, left, y1 + high / 2, c=ORANGE, w=4)
    paper.text(left - 18, y1 + 11, f"{fr(size)} mm", size=32, c=ORANGE, anchor="end", bold=True)
    view = D.layer()
    view.line(x2 + radius * 0.72, y2 + radius * 0.72, x2 + radius * 1.18, y2 + radius * 1.18, c="ink", w=26)
    view.circle(x2, y2, radius, fill="#FFFFFF", c=BLUE, w=14)
    _letter(view, x2, y2, big, letter, c="#0F172A")
    view.text(x2 - (radius * 0.35 if tall else 0), y2 + radius + 52, f"Dans la loupe : {times(ratio)}", size=32, c=BLUE, bold=True)
    same = D.layer()
    same.path([(x1 - 190, y1 - 90), (x1 + 190, y1 - 90), (x1 + 190, y1 + 90), (x1 - 190, y1 + 90)], c=GREEN, w=7, close=True)
    same.text(x1, y1 + (138 if tall else 142), f"Toujours {fr(size)} mm", size=34, c=GREEN, bold=True)
    return D.out(power=round(ratio, 3), mm=round(mm, 3), says=[
        f"the letter {letter} printed on paper, measured: « {fr(size)} mm »", f"the same letter seen in the magnifying glass: « Dans la loupe : {times(ratio)} »",
        f"the letter on the paper has not changed: « Toujours {fr(size)} mm »"])


def draw(state, width, height):
    return {"closer": closer, "glass": glass, "real": real}[state["kind"]](state, width, height)


DOC = ('{"step": n} the first n layers; "closer": the same letter looked at from nearer and nearer, one distance a step, the angle it takes in the eye and what the eye sees, '
       'under 25 cm it is bigger but blurred; "glass": 1 without a glass, the letter at 25 cm, 2 the magnifying glass and the letter very near, 3 its light bent into the eye, '
       '4 the big sharp letter that is seen; "real": 1 the printed letter measured, 2 the letter seen in the glass, 3 on the paper it has not changed; '
       'initial_state {"kind": "closer", "distances": [50, 25, 5] (cm, nearer and nearer)} or {"kind": "glass", "focal": 5 (cm, 2.5 to 10: it makes 25 / focal times)} or '
       '{"kind": "real", "focal": 5, "size": 4 (mm)}, each with optional "letter": "A" (one capital, the same in every scene; say « on voit la lettre 5 fois plus '
       'grande », never that the letter grows)')

PIECES = {"MAGNIFIER": Piece((1500, 660), problem, draw, DOC, (640, 780))}
WHAT = {"MAGNIFIER": "why a magnifying glass makes things look bigger, in three pictures (three beats, in this order): the same printed letter seen from 50, 25 then 5 cm, bigger each "
                     "time but blurred at 5 cm; a 5 cm magnifying glass lets the eye see it sharp from there, 5 times bigger than at 25 cm; on the paper the letter is still 4 mm"}
