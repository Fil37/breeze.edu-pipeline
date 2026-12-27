"""
What a maths video for beginners must be able to show (2026-12-25, as app/pieces/motion.py and daily.py): the maths channel had primes, ζ and the
complex plane, and nothing for the angles of a triangle, Pythagoras, a doubling or chance; the model built them by hand, and the run stopped.
Everything is worked out here from a few numbers; each piece tells its steps ("says").
"""

import math

from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, Plot, _Random, fr, number, short_text

TALL = (640, 680)
UP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def is_tall(width, height):
    return width < height * 1.3


def whole(v, low, high):
    return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high


def big(v):
    """« 1 024 », « 1,1 million », then a power of ten."""
    if v < 1e6:
        return fr(v, 9)
    for size, name in ((1e12, "billion"), (1e9, "milliard"), (1e6, "million")):
        if size <= v < size * 1000:
            return f"{fr(v / size, 3)} {name}{'s' if v / size >= 2 else ''}"
    for size, name in ((1e24, "million de milliards de milliards"), (1e18, "milliard de milliards"), (1e15, "million de milliards")):      # said as it is written: nobody reads « 10¹⁸ » aloud
        if size <= v < size * 1000:
            head, _, tail = name.partition(" ")
            return f"{fr(v / size, 2)} {head}{'s' if v / size >= 2 else ''} {tail}"
    e = math.floor(math.log10(v))
    return f"{fr(v / 10 ** e, 2)} × 10{str(e).translate(UP)}"


# ---- ANGLE_SUM: a paper triangle folded, its three corners meet on a straight line
def angles_problem(state):
    a = state.get("angles", [60, 50])
    if not (isinstance(a, list) and len(a) == 2 and all(number(v) and 25 <= v <= 80 for v in a) and 35 <= 180 - sum(a) <= 110 and state.get("kind", "fold") in ("fold", "measure", "parallel")):
        return 'ANGLE_SUM "kind": "measure", "fold" or "parallel"; "angles": the two angles at the base, 25 to 80 degrees each (e.g. [60, 50]); the third one, worked out, from 35 to 110'
    return None


def angles_draw(state, width, height):
    a, b = state.get("angles", [60, 50])
    c = 180 - a - b
    ta, tb = math.tan(math.radians(a)), math.tan(math.radians(b))
    h = 1.0
    foot, base = h / ta, h / ta + h / tb
    tall = is_tall(width, height)
    x0, x1, y0, y1 = (50, width - 50, 90, height - 130) if tall else (120, width - 120, 80, height - 110)
    k = min((x1 - x0) / base, (y1 - y0) / h)
    left, low = (x0 + x1 - k * base) / 2, y1
    P = lambda x, y: (left + k * x, low - k * y)      # noqa: E731
    A, B, C, H = (0, 0), (base, 0), (foot, h), (foot, 0)
    M, N, F, G = (foot / 2, h / 2), ((foot + base) / 2, h / 2), (foot / 2, 0), ((foot + base) / 2, 0)
    size = 0.17 * min(h, base)
    ink = {"A": BLUE, "B": GREEN, "C": ORANGE}

    def corner(at, start, sweep):
        return [P(*at)] + [P(at[0] + size * math.cos(math.radians(start + sweep * i / 16)), at[1] + size * math.sin(math.radians(start + sweep * i / 16))) for i in range(17)]
    folded = {"A": lambda p: (2 * P(*F)[0] - p[0], p[1]), "B": lambda p: (2 * P(*G)[0] - p[0], p[1]), "C": lambda p: (p[0], 2 * P(*M)[1] - p[1])}
    corners = {"A": corner(A, 0, a), "B": corner(B, 180 - b, b), "C": corner(C, 180 + a, c)}
    flaps = {"A": [P(*q) for q in (A, F, M)], "B": [P(*q) for q in (B, N, G)], "C": [P(*q) for q in (C, M, N)]}
    D = Drawing(width, height)
    first = D.layer()
    first.path([P(*A), P(*B), P(*C)], c="ink", w=5, close=True, draw=False)
    for name in "ABC":
        first.poly(corners[name], fill=ink[name], op=0.55, c=ink[name], w=3)
    figures = D.layer()
    for name, at, value, (dx, dy) in (("A", A, a, (-6, 46)), ("B", B, b, (6, 46)), ("C", C, c, (0, -22))):
        x, y = P(*at)
        figures.text(x + dx, y + dy, f"{fr(value, 3)}°", size=38, c=ink[name], bold=True)
    says = ["a paper triangle, its three corners coloured", f"its three angles: {fr(a, 3)}°, {fr(b, 3)}° and {fr(c, 3)}°"]
    kind = state.get("kind", "fold")
    if kind == "measure":
        return D.out(third=c, says=says)
    if kind == "parallel":                     # the proof: each angle of the base turned half a turn about the middle of its side
        line, (cx, cy), (hx, hy) = D.layer(), P(*C), P(*H)
        line.line(x0 if tall else cx - k * base * 0.5, cy, x1 if tall else cx + k * base * 0.5, cy, c=RED, w=6)
        for name, side in (("A", "left"), ("B", "right")):
            layer = D.layer()
            mx, my = P(*(M if name == "A" else N))
            layer.morph(corners[name], [(2 * mx - x, 2 * my - y) for x, y in corners[name]], c=ink[name], w=3, fill=ink[name], op=0.75, close=True)
        D.layers[1].items[2]["y"] = cy - 22
        end = D.layer()
        end.text(hx, hy + 52, f"{fr(a, 3)}° + {fr(c, 3)}° + {fr(b, 3)}° = 180°" if not tall else "= 180°", size=40, c=RED, bold=True)
        return D.out(third=c, says=says + ["a red line through the top corner, parallel to the base", f"the left angle, {fr(a, 3)}°, comes up along its side: the same angle, against the line",
                                           f"the right angle, {fr(b, 3)}°, comes up along the other side", "the three angles fill the line exactly, a flat angle: 180°, whatever the triangle"])
    for name, what in (("C", "the top corner is folded down onto the base"), ("A", "the left corner is folded in, beside it"),
                       ("B", "the right corner is folded in: the three corners touch, with no gap")):
        layer = D.layer()
        layer.morph(flaps[name], [folded[name](p) for p in flaps[name]], c="ink", w=3, fill="card", op=0.9, close=True)
        layer.morph(corners[name], [folded[name](p) for p in corners[name]], c=ink[name], w=3, fill=ink[name], op=0.75, close=True)
        says.append(what)
    end = D.layer()
    hx, hy = P(*H)
    end.line(hx - k * size * 1.5, hy, hx + k * size * 1.5, hy, c=RED, w=9)
    end.text(hx, hy + 52, f"{fr(a, 3)}° + {fr(c, 3)}° + {fr(b, 3)}° = 180°" if not tall else "= 180°", size=40, c=RED, bold=True)
    return D.out(third=c, says=says + ["together they make a straight line, a flat angle: 180°"])


ANGLES_DOC = ('{"step": n} the first n layers: 1 a paper triangle with its three coloured corners, 2 its angles, 3 the top corner folded down onto the base, 4 the left one folded in, 5 the '
              'right one, 6 the three corners side by side make a straight line, 180°; initial_state {"angles": [60, 50]} (the two at the base, 25 to 80; the third is worked out), optional "kind": "fold" (default) | "measure": steps 1 and 2 only | "parallel": the proof, true for every triangle: 3 a line through the top, parallel to the base, 4 the left angle comes up against it, 5 the right one, 6 the three fill the line, 180°')


# ---- SQUARES_SUM: Pythagoras, the tiles of the two small squares fill the big one
def squares_problem(state):
    legs = state.get("legs", [3, 4])
    if not (isinstance(legs, list) and len(legs) == 2 and all(whole(v, 3, 12) for v in legs) and math.isqrt(sum(v * v for v in legs)) ** 2 == sum(v * v for v in legs)):
        return 'SQUARES_SUM "legs": the two sides of the right angle, whole, with a whole third side: [3, 4], [6, 8], [5, 12] or [9, 12]'
    return None if short_text(state.get("unit"), 6) else 'SQUARES_SUM "unit": "cm", "m"'


def squares_draw(state, width, height):
    a, b = state.get("legs", [3, 4])
    c, unit = math.isqrt(a * a + b * b), state.get("unit") or ""
    tall = is_tall(width, height)
    # the right angle at (0, 0), a going up, b going right; the squares outside
    ux, uy = a / c, b / c                                  # away from the triangle, off the long side
    far = [(0, a), (b, 0), (b + c * ux, c * uy), (c * ux, a + c * uy), (-a, 0), (0, -b), (b, -b)]
    lx, hx, ly, hy = min(p[0] for p in far), max(p[0] for p in far), min(p[1] for p in far), max(p[1] for p in far)
    x0, x1, y0, y1 = (30, width - 30, 20, height - 110) if tall else (60, width * 0.6, 20, height - 20)
    k = min((x1 - x0) / (hx - lx), (y1 - y0) / (hy - ly))
    ox, oy = (x0 + x1) / 2 - k * (lx + hx) / 2, (y0 + y1) / 2 + k * (ly + hy) / 2
    P = lambda x, y: (ox + k * x, oy - k * y)      # noqa: E731
    small_a = [[(-i, j), (-i - 1, j), (-i - 1, j + 1), (-i, j + 1)] for i in range(a) for j in range(a)]
    small_b = [[(i, -j), (i + 1, -j), (i + 1, -j - 1), (i, -j - 1)] for j in range(b) for i in range(b)]
    along = (b / c, -a / c)                                # from the top of a to the end of b
    on = lambda s, t: (s * along[0] + t * ux, a + s * along[1] + t * uy)      # noqa: E731
    places = [[on(s, t), on(s + 1, t), on(s + 1, t + 1), on(s, t + 1)] for t in range(c) for s in range(c)]
    D = Drawing(width, height)
    first = D.layer()
    first.path([P(0, 0), P(b, 0), P(0, a)], c="ink", w=6, close=True, draw=False)
    q = 0.35 if a < 6 else 0.7
    first.path([P(0, q), P(q, q), P(q, 0)], c="ink", w=3, draw=False)
    if k * a > 100:                        # its two sides, as the voice says them: only the squares had a figure
        first.text(P(0, 0)[0] + 10, P(0, a * 0.36)[1], f"{a} {unit}".strip(), size=24, c="text", anchor="start", bold=True)
        first.text(P(b * 0.55, 0)[0], P(0, 0)[1] - 12, f"{b} {unit}".strip(), size=24, c="text", bold=True)

    def tiles(layer, cells, colour):
        for cell in cells:
            layer.poly([P(*p) for p in cell], fill=colour, op=0.5, c="card", w=2)

    def label(layer, x, y, value, colour):
        layer.text(P(x, y)[0], P(x, y)[1] + 14, f"{value}", size=46, c=colour, bold=True)
    left = D.layer()
    tiles(left, small_a, BLUE)
    label(left, -a / 2, a / 2, a * a, "text")
    low = D.layer()
    tiles(low, small_b, ORANGE)
    label(low, b / 2, -b / 2, b * b, "text")
    frame = D.layer()
    frame.path([P(*on(0, 0)), P(*on(c, 0)), P(*on(c, c)), P(*on(0, c))], c=GREEN, w=6, close=True, draw=False)
    for cells, start, colour in ((small_a, 0, BLUE), (small_b, a * a, ORANGE)):
        layer = D.layer()
        for cell, place in zip(cells, places[start:]):
            layer.morph([P(*p) for p in cell], [P(*p) for p in place], c="card", w=2, fill=colour, op=0.85, close=True)
    end = D.layer()
    text = f"{a * a} + {b * b} = {c * c}"
    third = f"{c} × {c} = {c * c}"
    size_x = width / 2 if tall else width * 0.8
    if tall:
        end.text(size_x, height - 34, f"{text} = {c} × {c}", size=42, c=GREEN, bold=True)
    else:
        end.text(size_x, height * 0.42, text, size=60, c=GREEN, bold=True)
        end.text(size_x, height * 0.42 + 80, third, size=42, c="text", bold=True)
        end.text(size_x, height * 0.42 + 140, f"grand côté : {c}{' ' + unit if unit else ''}", size=36, c="muted")
    u = f" {unit}" if unit else ""
    return D.out(long=c, says=[f"a triangle with a right angle, its two short sides {a}{u} and {b}{u}", f"a square on the first side: {a} times {a}, {a * a} tiles",
                               f"a square on the second side: {b} times {b}, {b * b} tiles", "an empty square on the long side",
                               f"the {a * a} tiles of the first square go into it", f"the {b * b} tiles of the second one fill the rest exactly",
                               f"{a * a} + {b * b} = {c * c}: the long side is {c}{u}, since {c} × {c} = {c * c}"])


SQUARES_DOC = ('{"step": n} the first n layers: 1 the right triangle, 2 and 3 the square on each short side, in tiles, 4 the empty square on the long side, 5 and 6 the tiles of both squares '
               'moving into it and filling it exactly, 7 the sum and the long side; initial_state {"legs": [3, 4], "unit": "cm"} ([3, 4], [6, 8], [5, 12], [9, 12])')


# ---- DOUBLING: the same factor again and again, against the same amount added
def doubling_problem(state):
    factor = state.get("factor", 2)
    if not (number(state.get("start", 1)) and 0 < state.get("start", 1) <= 1e6 and number(factor) and 1.2 <= factor <= 10):
        return 'DOUBLING "start": the first amount (> 0), "factor": what it is multiplied by each time (1.2 to 10)'
    times, far = state.get("times", 8), state.get("far", 30)
    if not (whole(times, 3, 10) and (far is None or whole(far, times + 1, 100))):
        return 'DOUBLING "times": the steps drawn one by one (3 to 10), "far": a later step worked out (more than "times", 100 at most), or null: the steps drawn only'
    if not (short_text(state.get("thing"), 14) and short_text(state.get("each"), 12)):
        return 'DOUBLING "thing": what is counted ("grains"), "each": the name of a step ("case", "jour"): short words'
    return None


def _halves(D, says, column, values, half, times, each, thing, factor):
    """Many steps: the first half together, still small, then the other one, climbing."""
    says.append(f"one bar for each {each}, a bar as tall as its number (bars, not the things themselves); the first {each}: {big(values[0])} {thing}".strip())
    second = D.layer()
    for i in range(1, half):
        column(second, i, 0.35 * i)
    says.append(f"each time multiplied by {fr(factor, 3)}: {', '.join(big(v) for v in values[1:half])}: still small")
    third = D.layer()
    for i in range(half, times):
        column(third, i, 0.35 * (i - half))
    says.append(f"the same rule goes on, and it climbs: {big(values[-1])} at {each} {times}")


def doubling_draw(state, width, height):
    start, factor, times, far = state.get("start", 1), state.get("factor", 2), state.get("times", 8), state.get("far", 30)
    thing, each = state.get("thing") or "", state.get("each") or "étape"
    values = [start * factor ** i for i in range(times)]
    tall = is_tall(width, height)
    x0, x1, base, top = (30, width - 30, height - 190, 70) if tall else (60, width - 440, height - 70, 70)
    gap, k = (x1 - x0) / times, (base - top) / values[-1]
    bar, size = gap * 0.68, 24 if tall or times > 8 else 28
    D = Drawing(width, height)
    says, half = [], times // 2
    counted = bool(thing) and factor == int(factor) and start == int(start) and values[-1] <= 64      # few enough to be drawn one by one

    def column(layer, i, delay):
        x, h = x0 + gap * (i + 0.5), max(3, k * values[i])
        colour = BLUE
        if counted and values[i] <= 64:            # what is counted is seen: rice on a square was a blue bar (2026-12-25)
            n, across = int(values[i]), max(1, math.ceil(math.sqrt(values[-1] * bar / (base - top))))      # one size of grain for all
            dot = min(bar / across, (base - top) / math.ceil(values[-1] / across), 90)
            for j in range(n):
                row, col = divmod(j, across)
                layer.circle(x + (col - (min(across, n - row * across) - 1) / 2) * dot, base - dot / 2 - row * dot, dot * 0.42, fill=colour, c=None, w=0)["delay"] = delay
            h = dot * math.ceil(n / across)
        else:
            layer.rect(x - bar / 2, base - h, bar, h, fill=colour, c=None, sw=0, rx=4)["delay"] = delay
        if not tall or i % 2 == (times - 1) % 2:
            layer.text(x, base - h - 14, big(values[i]), size=size, c="text", bold=True)
        if not counted:
            layer.text(x, base + 34, str(i + 1), size=24, c="muted")
    first = D.layer()
    first.line(x0 - 10, base, x1 + 10, base, c="ink", w=4)
    if counted:                                # the empty cases first: « voici cinq cases »
        for i in range(times):
            first.rect(x0 + gap * (i + 0.04), base + 4, gap * 0.92, 44, fill="card" if i % 2 else "#D9C7A3", c="ink", sw=2, rx=0)
            first.text(x0 + gap * (i + 0.5), base + 34, str(i + 1), size=24, c="muted")
    column(first, 0, 0)
    if times <= 6 and counted:                 # few: one after the other, as the voice counts them
        says.append(f"{times} {each}s in a row; on the first {each}: {big(values[0])} {thing}")
        for i in range(1, times):
            column(D.layer(), i, 0)
            says.append(f"{each} {i + 1}, multiplied by {fr(factor, 3)}: {big(values[i])}" if i + 1 == times else f"the next {each}, multiplied by {fr(factor, 3)}: {big(values[i])}")
        half = None
    if half is None:
        pass
    else:
        _halves(D, says, column, values, half, times, each, thing, factor)
    if far is None:
        return D.out(values=values, last=values[-1], says=says)
    end, last = D.layer(), start * factor ** (far - 1)
    tx, ty = (width / 2, height - 90) if tall else (width - 200, height * 0.4)
    end.text(tx, ty, f"{each.capitalize()} {far}", size=34, c="muted", bold=True)
    end.text(tx, ty + (56 if tall else 70), big(last) + (f" {thing}" if tall and thing else ""), size=min(44 if tall else 52, (width - 60 if tall else 400) / (0.56 * len(big(last) + (f" {thing}" if tall and thing else "")))), c=RED, bold=True)
    if thing and not tall:
        end.text(tx, ty + 122, thing, size=34, c="text")
    return D.out(values=values, last=last, says=says + [f"far beyond the drawing, at {each} {far}: {big(last)} {thing}".strip()])


DOUBLING_DOC = ('{"step": n} the first n layers: 1 the first amount, 2 the first half of the steps, still small, 3 the other half, climbing, 4 a later step worked out, far beyond the drawing (with "thing" and 6 steps at most: the things drawn one by one, one layer for each step, then the later one); '
                'initial_state {"start": 1, "factor": 2, "times": 8, "far": 64, "thing": "grains", "each": "case"} ("far": null: no step 4) (step n is start × factor^(n − 1))')


# ---- CHANCE: the possible outcomes, then many draws, the share settling on the chance
def chance_problem(state):
    good, total = state.get("good", 1), state.get("total", 6)
    if not (whole(total, 2, 1_000_000) and whole(good, 1, total - 1)):
        return 'CHANCE "total": the equally possible outcomes (2 to 1000000; a chance of 50,7 % is 507 of 1000), "good": how many of them win (fewer than "total")'
    if not (short_text(state.get("event"), 16) and whole(state.get("throws", 600), 100, 2000)):
        return 'CHANCE "event": what is hoped for ("un six"), "throws": 100 to 2000 draws'
    if min(good, total - good) / total * state.get("throws", 600) < 15:
        return 'CHANCE: too rare to be seen in its tries (15 wins at least expected): more "throws" (2000 at most), or another drawing'
    return None


def chance_draw(state, width, height):
    good, total, throws, event = state.get("good", 1), state.get("total", 6), state.get("throws", 600), state.get("event") or "gagné"
    p, rng = good / total, _Random(state.get("seed", 3))
    for _ in range(10):
        rng()
    hits, shares = 0, []
    for n in range(1, throws + 1):
        hits += rng() < p
        shares.append(hits / n)
    tall = is_tall(width, height)
    D = Drawing(width, height)
    first = D.layer()
    cell = min((width - 60) / total, 92)
    cx = 60 if not tall else (width - cell * total) / 2
    many = total > 12                          # too many to be drawn one by one: one bar for all of them (507 of 1000 was refused, and became the toss of a coin, trial « anniversaire », 2026-12-27)
    if many:
        cell, wide = 92, width - 120 if tall else 700
        first.rect(60, 20, wide, 82, fill="card", c="ink", sw=3, rx=10)
        first.rect(60, 20, max(4, wide * p), 82, fill=GREEN, c="ink", sw=3, rx=10 if wide * p > 20 else 0)
        cx = 60 + wide - cell * total
    for i in range(0 if many else total):
        first.rect(cx + cell * i, 20, cell - 10, cell - 10, fill=GREEN if i < good else "card", c="ink", sw=3, rx=10)
    first.text(cx + cell * total + 24 if not tall else width / 2, 20 + (cell / 2 + 10 if not tall else cell + 40), f"{event} : {fr(good, 9)} sur {fr(total, 9)}", size=36, c="text", bold=True, anchor="middle" if tall else "start")
    upper = min(1, max(max(shares[4:]), p * 1.6) * 1.05)
    plot = Plot((90, 210 if tall else 170, width - (40 if tall else 260), height - 80), (0, throws), (0, upper))
    few, rest = D.layer(), D.layer()
    few.line(plot.X(0), plot.Y(0), plot.X(throws), plot.Y(0), c="ink", w=3)
    few.line(plot.X(0), plot.Y(0), plot.X(0), plot.Y(upper), c="ink", w=3)
    cut = throws // 10
    point = lambda n: plot.P(n, min(upper, shares[n - 1]))      # noqa: E731
    few.path([point(n) for n in range(3, cut + 1)], c=ORANGE, w=4)
    few.text(plot.X(cut), plot.Y(0) + 42, f"{cut} essais", size=26, c="text")
    rest.path([point(n) for n in range(cut, throws + 1, max(1, throws // 300))], c=BLUE, w=5)
    rest.text(plot.X(throws), plot.Y(0) + 42, f"{throws} essais", size=26, c="text", anchor="end")
    end = D.layer()
    end.line(plot.X(0), plot.Y(p), plot.X(throws), plot.Y(p), c=GREEN, w=5, dash=True)
    end.text(plot.X(throws) + (24 if not tall else 0), plot.Y(p) + (12 if not tall else -24), f"{fr(100 * p, 3)} %", size=44, c=GREEN, bold=True, anchor="start" if not tall else "end")
    return D.out(share=round(shares[-1], 4), chance=p, says=[f"{fr(total, 9)} equally possible outcomes{', one bar for all of them, its green part' * many}, {fr(good, 9)} of them is « {event} »", f"the first {cut} tries: the share of « {event} » jumps up and down",
                                                             f"up to {throws} tries: the share calms down", f"it settles near the chance worked out: {fr(good, 9)} in {fr(total, 9)}, {fr(100 * p, 3)} %"])


CHANCE_DOC = ('{"step": n} the first n layers: 1 the possible outcomes, the winning ones coloured, 2 the share of wins over the first tries, jumping, 3 over all the tries, calming down, 4 the '
              'chance it settles on, in %; initial_state {"good": 1, "total": 6, "event": "un six", "throws": 600} (the TRUE chance of the example: 507 in 1000 for 50,7 %, never a coin in its place)')

PIECES = {
    "ANGLE_SUM": Piece((1500, 660), angles_problem, angles_draw, ANGLES_DOC, TALL),
    "SQUARES_SUM": Piece((1500, 660), squares_problem, squares_draw, SQUARES_DOC, TALL),
    "DOUBLING": Piece((1500, 660), doubling_problem, doubling_draw, DOUBLING_DOC, TALL),
    "CHANCE": Piece((1500, 660), chance_problem, chance_draw, CHANCE_DOC, TALL),
}
WHAT = {
    "ANGLE_SUM": "why the angles of a triangle make 180°: measured, then a paper triangle folded, its three corners on a straight line, then the proof with the parallel (three kinds)",
    "SQUARES_SUM": "Pythagoras: the tiles of the squares on the two short sides move and fill the square on the long side",
    "DOUBLING": "a number doubled (or multiplied) again and again, as bars that climb (grains one by one only when they are few: up to 64): grains on a chessboard, a rumour, a sheet folded",
    "CHANCE": "a chance (a die, a coin, a draw): the possible outcomes, then hundreds of tries whose share settles on it",
}
