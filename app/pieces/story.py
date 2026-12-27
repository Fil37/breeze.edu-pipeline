"""
The pieces of the user's Riemann simulation (2026-12-12, taken as the model on 2026-12-15), drawn as layers
(app/pieces/draw.py), one layer per thing the voice says:
  PRIME_SIEVE   the numbers from 1 to n, crossed out prime by prime, the primes left counted;
  ZETA_LINE     |zeta(1/2 + it)| touching zero, each zero landing at once on the critical line beside it;
  CONVERGENCE   a bar going step by step towards a value (a sum, a product, a saving towards its goal);
  PRIME_STAIRS  the staircase of the primes counted up to x, against x / ln x and li(x);
  MAGNITUDE_BARS  values thousands of times apart on a scale of powers of ten, and one without end;
  SUMMARY_FLOW  the whole story in one picture: two to four small drawings joined by arrows, and its sentence.
"""

import functools
import math
import re
import textwrap

from app import compute_catalog as catalog
from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, Plot, fr, nice_step, number, short_text


def _tall(width, height):
    """Composed for the phone: its parts one under the other, in a drawing as high as it is wide (2026-12-16: the wide
    drawing shrunk to the phone's width had figures nobody could read)."""
    return height > 0.8 * width


def _whole(v, low, high):
    return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high


# ---- PRIME_SIEVE
def sieve_numbers(n):
    """(the primes that cross out, {number: the prime that crosses it}, the primes left)."""
    left = catalog.primes(n)
    by = [p for p in left if p * p <= n]
    return by, {k: next(p for p in by if k % p == 0) for k in range(2, n + 1) if k not in set(left)}, left


def sieve_problem(state):
    n = state.get("n")
    if not _whole(n, 20, 100) or n % 10:
        return f'PRIME_SIEVE "n": a multiple of 10 from 20 to 100, got {n!r}'
    return None


def sieve_draw(state, width, height):
    n = state["n"]
    by, crossed, left = sieve_numbers(n)
    tall, rows = _tall(width, height), n // 10
    cell_w = width / 10 if tall else 84
    cell_h = min(84, (height - 220) / rows) if tall else min(118, (height - 20) / rows)      # a short grid (n = 30): taller cells
    digits = min(44, cell_h * 0.45, cell_w * 0.46)
    shift = 0 if tall else (height - 20 - rows * cell_h) / 2
    side = 10 * cell_w + (width - 10 * cell_w) / 2 + 10          # the middle of the column on the right
    chips, count, top = (side, side, 0) if not tall else (width * 0.27, width * 0.75, rows * cell_h + 24)      # or under the grid
    D = Drawing(width, height)

    def place(k):
        return ((k - 1) % 10) * cell_w + cell_w / 2, ((k - 1) // 10) * cell_h + cell_h / 2 + 10 + shift

    def cell(layer, k, fill, c, sw=2, op=1):
        x, y = place(k)
        return layer.rect(x - cell_w / 2 + 5, y - cell_h / 2 + 4, cell_w - 10, cell_h - 8, fill=fill, c=c, sw=sw, rx=9, op=op)

    grid = D.layer()
    for k in range(1, n + 1):
        cell(grid, k, "card", "border")
        x, y = place(k)
        grid.text(x, y + digits * 0.36, k, size=digits, bold=True)["halo"] = False
    for i, p in enumerate(by):
        layer = D.layer()
        if i == 0:
            layer.text(chips, top + 60, "On barre les multiples de", size=26 if tall else 34, c="muted")
            cell(layer, 1, "card", "border", op=0.75)           # 1 is not a prime: dimmed with the first ones
        x = chips + (i - (len(by) - 1) / 2) * (78 if tall else 92)
        layer.rect(x - 36, top + 88, 72, 62, fill="card", c=ORANGE, sw=3, rx=12)
        layer.text(x, top + 131, p, size=36, c=ORANGE, bold=True)["halo"] = False
        for k in (k for k, q in crossed.items() if q == p):
            cell(layer, k, "card", "border", op=0.72)
            x, y = place(k)
            reach = min(24, cell_w * 0.3)
            layer.line(x - reach, y + reach * 0.62, x + reach, y - reach * 0.62, c=RED, w=4, draw=True)["delay"] = round(k * 0.008, 3)
    last = D.layer()
    for k in left:
        cell(last, k, "card", ORANGE, sw=4)
        x, y = place(k)
        last.text(x, y + digits * 0.36, k, size=digits, c=ORANGE, bold=True)["halo"] = False
    down = top - 225 if tall else 0
    last.text(count, down + 330, len(left), size=110 if tall else 150, c=ORANGE, bold=True)
    last.text(count, down + 382 if tall else 390, "nombres premiers", size=32 if tall else 38, bold=True)
    last.text(count, down + 420 if tall else 436, f"jusqu'à {n}", size=28 if tall else 34, c="muted")
    return D.out(result={"by": by, "count": len(left)})


SIEVE_DOC = ('{"step": n} the first n layers: 1 the grid, then one layer for each prime that crosses out its multiples (2, 3, '
             '5, 7 up to 100), the last one the primes left and their count (worked out): for n = 100, steps 1 to 6; '
             'initial_state {"n": 100} (a multiple of 10 from 20 to 100)')


# ---- ZETA_LINE
@functools.lru_cache(maxsize=8)
def zeta_curve(count):
    """(the heights of the first zeros, [(t, |zeta(1/2 + it)|)] from 10 to a little past the last one)."""
    zeros = tuple(catalog.zeros_on_line(count))
    end = zeros[-1] + 1.4
    ts = sorted({10 + (end - 10) * i / 320 for i in range(321)} | set(zeros))
    return zeros, tuple((t, 0.0 if t in zeros else abs(catalog.zeta(complex(0.5, t)))) for t in ts)


def zeta_problem(state):
    if not _whole(state.get("zeros"), 1, 6):
        return f'ZETA_LINE "zeros": how many zeros, 1 to 6, got {state.get("zeros")!r}'
    if state.get("line_first") not in (None, True, False):
        return 'ZETA_LINE "line_first": true or false'
    if not _whole(state.get("more", 0), 0, 6 - state["zeros"]):
        return f'ZETA_LINE "more": how many other zeros come with the last layer, 0 to {6 - state["zeros"]} here (6 in all)'
    return None


def zeta_draw(state, width, height):
    told = state["zeros"]                          # those the voice names, one layer each; the others come with the last layer
    zeros, curve = zeta_curve(told + state.get("more", 0))
    top = math.ceil(curve[-1][0] / 5) * 5
    D = Drawing(width, height)
    tall, sizes = _tall(width, height), (0, max(v for _, v in curve) * 1.06)
    if tall:                                      # the curve above, the plane under it
        left = Plot((170, 372, width - 150, height - 48), (0, 1.0), (0, top))
        right = Plot((40, 56, width - 50, 232), (10, curve[-1][0]), sizes)
    else:
        left = Plot((110, 70, 430, height - 70), (0, 1.0), (0, top))
        right = Plot((600, 70, width - 70, height - 70), (10, curve[-1][0]), sizes)
    figures = 28 if tall else 32
    axes = D.layer()
    for plot, name, up in ((left, "partie réelle", "hauteur"), (right, "hauteur t", "|ζ(½ + it)| : la taille de zêta sur cette droite")):
        x0, y0, x1, y1 = plot.box
        axes.line(x0 - 10, y1, x1 + 30, y1, w=3, arrow=True)
        axes.line(x0, y1 + 10, x0, y0 - 24, w=3, arrow=True)
        axes.text(x0 + 16, y0 - 30, up, size=25 if tall else 30, c="muted", anchor="start")
        if tall:                                  # under the curve the zeros' heights have the room
            axes.text(x1 + 40, y0 - 2, f"en bas : la {name}", size=22, c="muted", anchor="end") if plot is right else \
                axes.text(x1 + 40, y1 + 8, "partie", size=22, c="muted", anchor="start")
            if plot is left:
                axes.text(x1 + 40, y1 + 34, "réelle", size=22, c="muted", anchor="start")
        else:
            axes.text(x1 + 30, y1 + 70, name, size=28, c="muted", anchor="end")
    for v, label in ((0, "0"), (0.5, "½"), (1, "1")):
        axes.line(left.X(v), left.Y(0) - 7, left.X(v), left.Y(0) + 7, c="muted", w=2)
        axes.text(left.X(v), left.Y(0) + 36, label, size=28, c="text")

    def critical(layer):
        layer.line(left.X(0.5), left.Y(0), left.X(0.5), left.box[1] - 4, c=PURPLE, w=6, draw=True)
        layer.text(left.X(0.5) + 24, left.box[1] + (2 if tall else -4), "droite critique", size=30, c=PURPLE, anchor="start", bold=True)
    if state.get("line_first"):
        critical(D.layer())
    before, last, end = 10, None, curve[-1][0]
    for i, t in enumerate(zeros):
        late = 0.75
        if i < told:
            layer = D.layer()
            layer.path([right.P(a, v) for a, v in curve if before <= a <= t], c=BLUE, w=5)
            before = t
        else:                                     # the others: one stroke to the end, each point when the stroke gets there
            if last is None:
                last = D.layer()
                last.path([right.P(a, v) for a, v in curve if a >= before], c=BLUE, w=5)
            layer, late = last, 0.2 + 0.7 * (t - before) / (end - before)
        x, y = left.P(0.5, t)
        if i == 0:                                # the first one read on both axes
            layer.line(x, y, x, left.Y(0), c=ORANGE, w=2, dash=True)
            layer.line(left.X(0), y, x, y, c=ORANGE, w=2, dash=True)
        for cx, cy in ((x, y), right.P(t, 0)):
            layer.circle(cx, cy, 11, fill=ORANGE, c="card", w=3)["delay"] = late      # when the curve gets there
        near = i % 2 and abs(left.Y(t) - left.Y(zeros[i - 1])) < figures or (i + 1 < len(zeros) and i % 2 and abs(left.Y(t) - left.Y(zeros[i + 1])) < figures)
        layer.text(x - 24 if near else x + 24, y + 10, fr(t, 4), size=figures, c=ORANGE, anchor="end" if near else "start", bold=True)["delay"] = late
        close = i % 2 and min(abs(right.X(t) - right.X(z)) for z in zeros if z != t) < 3 * figures     # close together: on two heights
        layer.text(right.X(t), right.Y(0) + (figures + 42 if close else 42), fr(t, 4), size=figures, c=ORANGE, bold=True)["delay"] = late
    if last is None:
        last = D.layer()
        last.path([right.P(a, v) for a, v in curve if a >= before], c=BLUE, w=5)
    if not state.get("line_first"):
        critical(last)
    return D.out(result=[round(t, 4) for t in zeros])


ZETA_DOC = ('{"step": n} the first n layers: 1 the two graphs (the plane on the left, |ζ(½ + it)| on the right), then ONE '
            'LAYER FOR EACH ZERO (the curve goes down to it, its point lands on the line), the last one the critical line and '
            'its name; worked out (14,13; 21,02; 25,01; 30,42; 32,94; 37,59): set each step on the words that say that zero; '
            'initial_state {"zeros": 4} (1 to 6: those the narration names, or a few); "line_first": true when the narration '
            'names the critical line before its zeros: the line is then layer 2; "more": 3 other zeros that come together with the '
            'last layer, for the words that say it goes on ("tous les zéros", "aussi haut que l\'on monte"): 6 zeros in all at most')


# ---- CONVERGENCE
SERIES = {"basel": ("π²/6", 0.0), "euler": ("π²/6", 1.0)}      # the value aimed at, where the bar starts (no term, no factor)


@functools.lru_cache(maxsize=32)
def series_value(series, n):
    """The sum of 1/k² up to n terms, or Euler's product over the primes up to n."""
    if series == "basel":
        return sum(1 / k ** 2 for k in range(1, n + 1))
    return math.prod(1 / (1 - p ** -2) for p in catalog.primes(n))


def convergence_numbers(state):
    """{"steps": [(label, value)], "target": (label, value), "low": where the bar starts}."""
    if state.get("series"):
        label, low = SERIES[state["series"]]
        names = (lambda n: f"{fr(n, 7)} terme{'s' if n > 1 else ''}") if state["series"] == "basel" else \
                (lambda n: "avec 2" if n == 2 else f"jusqu'à {fr(n, 7)}")
        return {"steps": [(names(n), series_value(state["series"], n)) for n in state["at"]],
                "target": (label, math.pi ** 2 / 6), "low": low}
    return {"steps": [(s["label"], s["value"]) for s in state["steps"]],
            "target": (state["target"]["label"], state["target"]["value"]), "low": state.get("from", 0)}


def convergence_problem(state):
    series = state.get("series")
    if state.get("table") not in (None, False) and not (state["table"] is True and series == "basel"):
        return 'CONVERGENCE "table": true, only with "series": "basel"'
    if series is not None:
        if series not in SERIES:
            return f'CONVERGENCE "series": one of {", ".join(SERIES)}, or your own "steps" and "target"'
        at, low = state.get("at"), 1 if series == "basel" else 2
        if not (isinstance(at, list) and 2 <= len(at) <= 6 and all(_whole(v, low, 100000) for v in at) and at == sorted(set(at))):
            return (f'CONVERGENCE "at": 2 to 6 growing whole numbers from {low} to 100000 '
                    f'({"how many terms" if series == "basel" else "the primes up to each"}), got {at!r}')
        return None
    steps, target = state.get("steps"), state.get("target")
    if not (isinstance(steps, list) and 2 <= len(steps) <= 6 and all(
            isinstance(s, dict) and number(s.get("value")) and isinstance(s.get("label"), str) and 0 < len(s["label"]) <= 18 for s in steps)):
        return 'CONVERGENCE "steps": 2 to 6 {"label": "10 termes" (18 characters at most), "value": a number}'
    if not (isinstance(target, dict) and number(target.get("value")) and isinstance(target.get("label"), str) and 0 < len(target["label"]) <= 24):
        return 'CONVERGENCE "target": {"label": "Objectif" (24 characters at most), "value": a number}'
    low = state.get("from", 0)
    if not number(low) or low >= min([s["value"] for s in steps] + [target["value"]]) + 1e-12:
        return 'CONVERGENCE "from": where the bar starts, a number under every value (0 when not given)'
    if not short_text(state.get("unit"), 6):
        return 'CONVERGENCE "unit": 6 characters at most'
    return None


def basel_table(state, width, height):
    """The sum worked out line by line in a table, the bar beside it (under it on the phone), from 1 as in the model."""
    at, aim, tall = state["at"], math.pi ** 2 / 6, _tall(width, height)
    D = Drawing(width, height)
    table = width if tall else 600
    row, top, size = (48, 34, 30) if tall else (min(72, (height - 70) / len(at)), 40, 34)
    columns = [table * share for share in (0.14, 0.48, 0.83)]
    plot = Plot((50, 0, width - 60, 0) if tall else (table + 90, 0, width - 50, 0), (1.0, 1.7), (0, 1))
    base, thick = (height - 70, 54) if tall else (height / 2 + 90, 76)
    first = D.layer()
    for x, name, c in zip(columns, ("n", "1 / n²", "somme"), ("muted", "muted", BLUE)):
        first.text(x, top, name, size=size - 4, c=c, bold=True)
    first.line(0, top + 14, table, top + 14, c="border", w=2)
    first.line(plot.X(1), base, plot.X(1.7) + 26, base, w=3, arrow=True)
    for k in range(10, 18):
        first.line(plot.X(k / 10), base - 7, plot.X(k / 10), base + 7, c="muted", w=2)
        first.text(plot.X(k / 10), base + 42, f"{k // 10},{k % 10}", size=26 if tall else 28, c="muted")
    before = 1.0
    for i, n in enumerate(at):
        layer, value, y = D.layer(), series_value("basel", n), top + row * (i + 1)
        term = 1 / n ** 2
        for x, text, c in zip(columns, (fr(n, 7), fr(round(term, 4), 4) if term >= 1e-4 else f"1/{fr(n ** 2, 12)}", fr(value, 5)), ("text", "muted", BLUE)):
            layer.text(x, y + 4, text, size=size, c=c, bold=c == BLUE)
        y0, y1 = base - 10 - thick, base - 10
        bar = layer.morph([(plot.X(1), y0), (plot.X(before), y0), (plot.X(before), y1), (plot.X(1), y1)],
                          [(plot.X(1), y0), (plot.X(value), y0), (plot.X(value), y1), (plot.X(1), y1)], c=BLUE, w=2, fill=BLUE, op=1, close=True)
        if i + 1 < len(at):
            bar["until"] = i + 2
        before = value
    last = D.layer()
    last.line(plot.X(aim), base + 10, plot.X(aim), base - thick - 34, c=PURPLE, w=4, dash=True)
    last.text(min(plot.X(aim), width - 150), base - thick - 48, f"π²/6 ≈ {fr(aim, 5)}", size=34 if tall else 40, c=PURPLE, bold=True)
    return D.out(result={"steps": [round(series_value("basel", n), 6) for n in at], "target": round(aim, 6)})


def convergence_draw(state, width, height):
    if state.get("table"):
        return basel_table(state, width, height)
    numbers = convergence_numbers(state)
    steps, (goal, aim), low = numbers["steps"], numbers["target"], numbers["low"]
    unit = state.get("unit") or ""
    decimals = 5 if state.get("series") else 4

    def shown(v):
        return fr(v, decimals, unit)
    high = max([v for _, v in steps] + [aim])
    high += (high - low) * 0.08
    plot = Plot((80, 0, width - 80, height), (low, high), (0, 1))
    tall, n = _tall(width, height), len(steps)
    base, thick = height - (80 if tall else 100), 80 if tall else 76
    columns = (2 if n in (2, 4) else 3) if tall else n             # the steps' cards: one row, or rows of two or three
    D = Drawing(width, height)
    axis = D.layer()
    axis.line(plot.X(low), base, plot.X(high) + 26, base, w=3, arrow=True)
    step = nice_step(high - low, 4 if tall else 7)
    v = math.ceil(low / step - 1e-9) * step
    while v <= high + 1e-9:
        axis.line(plot.X(v), base - 7, plot.X(v), base + 7, c="muted", w=2)
        axis.text(plot.X(v), base + 42, fr(v, 4) if v else "0", size=28 if tall else 30, c="muted")
        v += step
    room = (width - (0 if tall else 60)) / columns
    before = low
    for i, (label, value) in enumerate(steps):
        layer = D.layer()
        row = i // columns
        in_row = min(columns, n - row * columns)
        x, y = width / 2 + room * (i % columns - (in_row - 1) / 2), 126 * row
        layer.rect(x - room / 2 + 8, y + 6, room - 16, 114, fill="card", c="border", sw=2, rx=14)
        layer.text(x, y + 50, label, size=min(34, (room - 34) / (0.56 * max(1, len(label)))), c="muted")["halo"] = False
        layer.text(x, y + 102, shown(value), size=min(46, (room - 34) / (0.6 * len(shown(value)))), c=BLUE, bold=True)["halo"] = False
        y0, y1 = base - 12 - thick, base - 12
        bar = layer.morph([(plot.X(low), y0), (plot.X(before), y0), (plot.X(before), y1), (plot.X(low), y1)],
                          [(plot.X(low), y0), (plot.X(value), y0), (plot.X(value), y1), (plot.X(low), y1)],
                          c=BLUE, w=2, fill=BLUE, op=1, close=True)
        if i + 1 < len(steps):                # the next step's bar takes this one's place
            bar["until"] = i + 2
        before = value
    last = D.layer()
    reached = abs(steps[-1][1] - aim) <= 0.01 * abs(aim - low)
    colour = GREEN if reached else PURPLE
    last.line(plot.X(aim), base + 10, plot.X(aim), base - thick - 60, c=colour, w=4, dash=True)
    text = f"{goal} ≈ {shown(aim)}" if state.get("series") else f"{goal} : {shown(aim)}"
    half = len(text) * 38 * 0.3
    last.text(min(max(plot.X(aim), half + 10), width - half - 10), base - thick - 78, text, size=38, c=colour, bold=True)
    return D.out(result={"steps": [round(v, 6) for _, v in steps], "target": round(aim, 6)})


CONVERGENCE_DOC = ('{"step": n} the first n layers: 1 the scale, then one for each step (the bar goes on from the last value to '
                   'the new one), the last one the value aimed at; initial_state either a series worked out by the program, '
                   '{"series": "basel", "at": [1, 2, 10, 100, 1000]} (1 + 1/4 + 1/9 + ... after so many terms, towards π²/6) or '
                   'with "table": true the terms and the sum also written line by line in a table beside the bar, or '
                   '{"series": "euler", "at": [2, 7, 13, 100000]} (Euler\'s product over the primes up to each), or your own '
                   'sourced values {"steps": [{"label": "An 1", "value": 1200}, ...], "target": {"label": "Objectif", "value": '
                   '5000}, "unit": "€", "from": 0} (2 to 6 steps)')


# ---- PRIME_STAIRS
def stairs_problem(state):
    if not _whole(state.get("x"), 50, 1000):
        return f'PRIME_STAIRS "x": a whole number from 50 to 1000, got {state.get("x")!r}'
    return None


def stairs_points(x):
    """The staircase of pi(n) from 0 to x: flat, then up by one at each prime."""
    points, count = [(0, 0)], 0
    for p in catalog.primes(x):
        points += [(p, count), (p, count + 1)]
        count += 1
    return points + [(x, count)]


def stairs_draw(state, width, height):
    x, tall = state["x"], _tall(width, height)
    count, rough, fine = len(catalog.primes(x)), x / math.log(x), catalog.li(x)
    D = Drawing(width, height)
    plot = Plot((70, 50, width - 40, height - 250) if tall else (90, 60, 1010, height - 70), (0, x), (0, max(count, fine) * 1.06))
    x0, y0, x1, y1 = plot.box
    size = 24 if tall else 28
    axes = D.layer()
    axes.line(x0 - 8, y1, x1 + 26, y1, w=3, arrow=True)
    axes.line(x0, y1 + 8, x0, y0 - 26, w=3, arrow=True)
    axes.text(x0 + 16, y0 - 22, "combien de nombres premiers", size=size, c="muted", anchor="start")
    for span, vertical in ((x, False), (plot.yr[1], True)):
        step = nice_step(span, 4 if tall else 5)
        for k in range(1, int(span / step + 1e-9) + 1):
            if vertical:
                axes.line(x0 - 6, plot.Y(k * step), x0 + 6, plot.Y(k * step), c="muted", w=2)
                axes.text(x0 - 12, plot.Y(k * step) + 8, fr(k * step), size=size - 2, c="muted", anchor="end")
            else:
                axes.line(plot.X(k * step), y1 - 6, plot.X(k * step), y1 + 6, c="muted", w=2)
                axes.text(plot.X(k * step), y1 + 36, fr(k * step, 4), size=size - 2, c="muted")

    def card(layer, i, name, colour):
        if tall:
            w = (width - 24) / 3
            box = (i * (w + 12), height - 150, w, 140)
        else:
            box = (1090, 40 + i * 176, width - 1094, 152)
        layer.rect(*box, fill="card", c=colour, sw=3, rx=16)
        layer.text(box[0] + box[2] / 2, box[1] + 44, name, size=26 if tall else 30, c="muted")["halo"] = False
        return box[0] + box[2] / 2, box[1] + (108 if tall else 118)

    def value(layer, place, v, colour):
        layer.text(*place, fr(round(v), 5), size=52 if tall else 60, c=colour, bold=True)["halo"] = False
        layer.circle(*plot.P(x, v), 9, fill=colour, c="card", w=3)

    def curve(layer, f, colour):
        layer.path([plot.P(t, f(t)) for t in (2 + (x - 2) * k / 160 for k in range(161))], c=colour, w=4, dash=True)
    stairs = D.layer()
    stairs.path([plot.P(a, b) for a, b in stairs_points(x)], c=ORANGE, w=5)
    if x > 200:                                    # the steps themselves, too small at this scale: the first hundred, enlarged
        near = Plot((x1 - 250, y1 - 104, x1 - 10, y1 - 22) if tall else (x1 - 390, y1 - 190, x1 - 20, y1 - 30), (0, 100), (0, 26))
        a0, b0, a1, b1 = near.box
        stairs.rect(a0 - 14, b0 - 34, a1 - a0 + 28, b1 - b0 + 46, fill="card", c="border", sw=2, rx=12)
        stairs.text(a0, b0 - 6, "de 1 à 100, agrandi", size=20 if tall else 24, c="muted", anchor="start")["halo"] = False
        stairs.path([near.P(a, b) for a, b in stairs_points(100)], c=ORANGE, w=3 if tall else 4)
    first = card(stairs, 0, "comptés", ORANGE)
    law = D.layer()
    curve(law, lambda t: t / math.log(t), BLUE)
    second = card(law, 1, "x / ln x", BLUE)
    value(D.layer(), first, count, ORANGE)
    value(D.layer(), second, rough, BLUE)
    last = D.layer()
    curve(last, catalog.li, PURPLE)
    value(last, card(last, 2, "li(x)", PURPLE), fine, PURPLE)
    return D.out(result={"count": count, "x_over_log": round(rough, 1), "li": round(fine, 1)})


STAIRS_DOC = ('{"step": n} the first n layers: 1 the axes, 2 the staircase of the primes counted, one step up at each prime (on '
              'the words that say they thin out), 3 the curve x / ln x, 4 how many are counted up to x, 5 what x / ln x gives, '
              '6 the curve li(x) and its value; all worked out; initial_state {"x": 1000} (50 to 1000: the number the narration '
              'counts up to)')


# ---- MAGNITUDE_BARS
def power_of_ten(v):
    """1.5e9 -> "1,5 × 10⁹"; a value under a million is written in full."""
    if v < 1e6:
        return fr(v, 6)
    for size, name in ((1e9, "milliard"), (1e6, "million")):
        if size <= v < 1e12:                       # said by the voice as it is read: « dix puissance neuf » means nothing to a beginner (2026-12-27)
            lead = round(v / size, 2)
            return f"{fr(lead)} {name}{'s' if lead >= 2 else ''}"
    power = math.floor(math.log10(v) + 1e-12)
    lead, high = round(v / 10 ** power, 2), str(power).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"10{high}" if lead == 1 else f"{fr(lead)} × 10{high}"


def magnitude_problem(state):
    bars, endless, sentence = state.get("bars"), state.get("endless"), state.get("sentence")
    if not (isinstance(bars, list) and 1 <= len(bars) <= 4 and len(bars) + bool(endless) >= 2 and all(
            isinstance(b, dict) and number(b.get("value")) and 1 < b["value"] <= 1e24 and isinstance(b.get("label"), str)
            and 0 < len(b["label"]) <= 16 for b in bars)):
        return 'MAGNITUDE_BARS "bars": 2 to 4 (1 is enough with "endless") {"label": "1986" (16 characters at most), "value": over 1, up to 1e24}'
    if endless is not None and not (isinstance(endless, str) and 0 < len(endless) <= 16):
        return 'MAGNITUDE_BARS "endless": the name of the bar that never ends, 16 characters at most'
    if not short_text(state.get("what"), 40):
        return 'MAGNITUDE_BARS "what": what is counted, 40 characters at most'
    if not short_text(sentence, 40):
        return 'MAGNITUDE_BARS "sentence": 40 characters at most'
    from app.pieces.show import times_said
    ratios = [a["value"] / b["value"] for a in bars for b in bars if a["value"] > b["value"]]
    if ratios and any(all(abs(n / r - 1) > 0.05 for r in ratios) for n in times_said(sentence)):
        return f'MAGNITUDE_BARS "sentence": « {sentence} », and its bars are {", ".join(fr(float(f"{r:.2g}")) for r in ratios)} times apart: this figure, with « environ »'
    return None


def magnitude_draw(state, width, height):
    bars, endless, sentence = state["bars"], state.get("endless"), state.get("sentence")
    tall, rows = _tall(width, height), len(state["bars"]) + bool(endless)
    most = max(b["value"] for b in bars)
    close = not endless and most / min(b["value"] for b in bars) < 30      # 127 against 128 on powers of ten: a scale nobody asked for (2026-12-25)
    top = 1 if close else math.ceil(math.log10(most) / 3 + 1e-9) * 3
    bottom = height - (190 if sentence else 110)
    row, size = bottom / rows, 32 if tall else 36
    thick = min(56, row * (0.4 if tall else 0.5))
    D = Drawing(width, height)
    plot = Plot((20, 0, width - 130, bottom) if tall else (300, 0, width - 260, bottom), (0, top), (0, 1))
    axis = D.layer()
    axis.line(plot.X(0), bottom, width - 10, bottom, w=3, arrow=True)
    for k in [] if close else range(0, top + 1, 3 if top <= 12 else 6):
        axis.line(plot.X(k), bottom - 7, plot.X(k), bottom + 7, c="muted", w=2)
        axis.text(plot.X(k) + (8 if tall and not k else 0), bottom + 38, "1" if not k else "1 000" if k == 3 else power_of_ten(10 ** k), size=size - 8, c="muted")
    axis.text(plot.X(0) if tall else width / 2, bottom + 80, (state.get("what") or "") if close else f"{state.get('what') or 'échelle'} (puissances de dix)", size=size - 8, c="muted", anchor="start" if tall else "middle")

    def bar(i, label, length, colour, text):
        layer = D.layer()
        y = row * (i + 0.5) - thick / 2 + (18 if tall else 0)
        x = plot.X(0)
        if tall:
            layer.text(x, y - 12, label, size=size, anchor="start", bold=True)
        else:
            layer.text(x - 26, y + thick / 2 + 12, label, size=size, anchor="end", bold=True)
        layer.morph([(x, y), (x + 1, y), (x + 1, y + thick), (x, y + thick)], [(x, y), (x + length, y), (x + length, y + thick), (x, y + thick)],
                    c=colour, w=2, fill=colour, op=1, close=True)
        return layer, x + length, y
    for i, b in enumerate(bars):
        length = plot.X(0.92 * b["value"] / most if close else math.log10(b["value"])) - plot.X(0)
        layer, end, y = bar(i, b["label"], length, BLUE, None)
        text = power_of_ten(b["value"])
        if tall:                                   # over the bar, at the right: no room after a long one
            layer.text(width - 10, y - 12, text, size=size + 4, c=BLUE, anchor="end", bold=True)
        else:
            layer.text(end + 22, y + thick / 2 + 13, text, size=min(size + 2, 236 / (0.6 * len(text))), c=BLUE, anchor="start", bold=True)
    if endless:
        layer, end, y = bar(len(bars), endless, width - 46 - plot.X(0), RED, None)
        layer.poly([(end - 1, y - 12), (end + 42, y + thick / 2), (end - 1, y + thick + 12)], fill=RED, op=1)
        layer.text(width - 10, y - 12 if tall else y - 16, "sans fin", size=size, c=RED, anchor="end", bold=True)
    if sentence:
        D.layer().text(width / 2, height - 12, sentence, size=min(52, (width - 20) / (0.56 * len(sentence))), c=RED, bold=True)
    return D.out()


MAGNITUDE_DOC = ('{"step": n} the first n layers: 1 the scale (powers of ten when the values are far apart: each mark a thousand times the one before; an ordinary one when they are close), then one '
                 'for each bar, then the bar without end, then the sentence; for values far apart, where ordinary bars would leave '
                 'the small one invisible; initial_state {"bars": [{"label": "années 1980", "value": 1500000000}, ...], "what": "zéros '
                 'vérifiés", "endless": "tous les zéros", "sentence": "Calculer n\'est pas prouver"} (the last three may be left '
                 'out; every value comes from the sources)')


# ---- SUMMARY_FLOW
PICTURES = ("primes", "critical_line", "curve", "wave", "bars", "switch", "clock", "lamp", "chip", "diode", "capacitor", "symbol")


def summary_problem(state):
    parts = state.get("parts")
    if not (isinstance(parts, list) and 2 <= len(parts) <= 4 and all(isinstance(p, dict) for p in parts)):
        return 'SUMMARY_FLOW "parts": 2 to 4 {"picture": ..., "label": ...}'
    for p in parts:
        if p.get("picture") not in PICTURES:
            return f'SUMMARY_FLOW "picture": one of {", ".join(PICTURES)}, got {p.get("picture")!r}'
        if not (isinstance(p.get("label"), str) and 0 < len(p["label"]) <= 24):
            return f'SUMMARY_FLOW "label": 1 to 24 characters, got {len(p["label"])} in « {p["label"]} »: shorter' if isinstance(p.get("label"), str) else 'SUMMARY_FLOW "label": 1 to 24 characters'
        if p["picture"] == "symbol" and not (isinstance(p.get("symbol"), str) and 0 < len(p["symbol"].strip()) <= 8):
            return 'SUMMARY_FLOW picture "symbol" needs "symbol": 1 to 8 characters ("ζ", "Ω", "1,5×10⁹", "der")'
    shown = [str(p.get("symbol") or "").strip() for p in parts]
    for k, (bits, value) in enumerate(zip(shown, shown[1:])):          # « 0 1 » -> 5 (part 2, 2026-12-23: « je n'ai pas compris la logique »)
        binary = bits[:1] == "0" or " " in bits or re.search(r"\bbits?\b|binaire", str(parts[k].get("label") or ""), re.IGNORECASE)      # « 10 » then « 100 »: decimal
        if binary and re.fullmatch(r"[01](?: ?[01])+", bits) and re.fullmatch(r"\d+", value) and int(bits.replace(" ", ""), 2) != int(value):
            return f'SUMMARY_FLOW "symbol": « {bits} » then « {value} »: read in binary it makes {int(bits.replace(" ", ""), 2)}; write the real bits, {int(value):b}'
    sentence = state.get("sentence")
    if sentence is not None and not (isinstance(sentence, str) and 0 < len(sentence) <= 90):
        return 'SUMMARY_FLOW "sentence": 90 characters at most'
    if sentence and sentence.strip().endswith("?"):         # the savings closed on the next video's question, its own answer nowhere (r26, 2026-12-27)
        return 'SUMMARY_FLOW "sentence": the answer to this video\'s question, never a question (the next video is announced by the program)'
    if state.get("next") is not None and not (isinstance(state["next"], str) and 0 < len(state["next"]) <= 90):
        return 'SUMMARY_FLOW "next": written by the program (app/pieces/timing.py), leave it out'
    return None


def _picture(layer, part, x, y, size):
    """One small drawing, its middle at (x, y), `size` px across."""
    kind, half = part["picture"], size / 2
    if kind == "primes":
        _, _, left = sieve_numbers(100)
        for k in range(1, 101):
            cx, cy = x - half + ((k - 1) % 10 + 0.5) * size / 10, y - half + ((k - 1) // 10 + 0.5) * size / 10
            on = k in left
            layer.circle(cx, cy, size * (0.034 if on else 0.018), fill=ORANGE if on else "muted", c="none", w=0)
    elif kind == "critical_line":
        low, high = y + half, y - half
        layer.poly([(x - half * 0.5, high), (x + half * 0.5, high), (x + half * 0.5, low), (x - half * 0.5, low)], fill=PURPLE, op=0.14)
        layer.line(x - half, low, x + half, low, w=3)
        layer.line(x - half * 0.5, low, x - half * 0.5, high, w=3)
        layer.line(x, low, x, high, c=PURPLE, w=6, draw=True)
        zeros = catalog.zeros_on_line(5)
        for t in zeros:
            layer.circle(x, low - (low - high) * t / 36, 9, fill=ORANGE, c="card", w=2)
    elif kind == "switch" and part.get("closes"):  # it lights the lamp after it: open, then closed when the lamp comes (its step), never open beside a lit lamp
        layer.line(x - half, y, x - half * 0.45, y, c=GREEN, w=7)
        layer.line(x + half * 0.45, y, x + half, y, c="muted", w=7)["until"] = part["closes"]
        layer.line(x - half * 0.45, y, x + half * 0.3, y - half * 0.62, c="muted", w=9)["until"] = part["closes"]
        for side in (-1, 1):
            layer.circle(x + side * half * 0.45, y, size * 0.05, fill=GREEN, c=None, w=0)
    elif kind == "switch":                        # it opens and closes
        layer.line(x - half, y, x - half * 0.45, y, c=GREEN, w=7)
        layer.line(x + half * 0.45, y, x + half, y, c="muted", w=7)
        layer.line(x - half * 0.45, y, x + half * 0.3, y - half * 0.62, c="muted", w=9)["blink"] = [3, 1.5, 0.54]
        layer.line(x - half * 0.45, y, x + half, y, c=GREEN, w=9)["blink"] = [3, 0, 0.54]
        for side in (-1, 1):
            layer.circle(x + side * half * 0.45, y, size * 0.05, fill=GREEN, c=None, w=0)
    elif kind == "clock":                         # its ticks
        step, points = size / 4, []
        for k in range(4):
            left = x - half + k * step
            points += [(left, y + half * 0.4), (left, y - half * 0.4), (left + step / 2, y - half * 0.4), (left + step / 2, y + half * 0.4), (left + step, y + half * 0.4)]
        layer.path(points, c=BLUE, w=6)
    elif kind == "lamp":                          # lit
        for k in (0.95, 0.72):
            layer.circle(x, y, half * k, fill=ORANGE, c=None, w=0, op=0.18)
        layer.circle(x, y, half * 0.48, fill=ORANGE, c="ink", w=4)
    elif kind == "chip":
        for k in (-0.4, 0, 0.4):
            layer.line(x - half * 0.9, y + half * k, x + half * 0.9, y + half * k, c="muted", w=6)
            layer.line(x + half * k, y - half * 0.9, x + half * k, y + half * 0.9, c="muted", w=6)
        layer.rect(x - half * 0.62, y - half * 0.62, size * 0.62, size * 0.62, fill="card", c=BLUE, sw=5, rx=14)
    elif kind == "diode":                         # it lets the current go one way
        layer.line(x - half, y, x + half, y, c="ink", w=6)
        layer.poly([(x - half * 0.38, y - half * 0.45), (x + half * 0.38, y), (x - half * 0.38, y + half * 0.45)], fill=GREEN, op=1)
        layer.line(x + half * 0.38, y - half * 0.45, x + half * 0.38, y + half * 0.45, c="ink", w=8)
    elif kind == "capacitor":                     # two plates face to face
        layer.line(x, y - half, x, y - half * 0.16, c="ink", w=6)
        layer.line(x, y + half * 0.16, x, y + half, c="ink", w=6)
        for side in (-1, 1):
            layer.line(x - half * 0.6, y + side * half * 0.16, x + half * 0.6, y + side * half * 0.16, c=GREEN, w=11)
    elif kind == "curve":
        layer.line(x - half, y + half, x + half, y + half, w=3, arrow=True)
        layer.line(x - half, y + half, x - half, y - half, w=3, arrow=True)
        layer.path([(x - half + size * 0.92 * k / 40, y + half - size * 0.85 * (k / 40) ** 2) for k in range(41)], c=BLUE, w=6)
    elif kind == "wave":                          # it goes over and under its line (a « curve » that only climbs stood for an alternating voltage, 2026-12-27)
        layer.line(x - half, y, x + half, y, c="muted", w=3)
        layer.path([(x - half + size * k / 48, y - half * 0.7 * math.sin(4 * math.pi * k / 48)) for k in range(49)], c=BLUE, w=6)
    elif kind == "bars":
        layer.line(x - half, y + half, x + half, y + half, w=3)
        for k, share in enumerate((0.35, 0.55, 0.75, 0.95)):
            layer.rect(x - half + size * (0.06 + 0.24 * k), y + half - size * share, size * 0.17, size * share, fill=BLUE, c=BLUE, sw=0, rx=5)
    else:
        symbol, wide = part["symbol"].strip(), part.get("wide") or size * 0.95
        broad = sum(0.55 if ch in "%€+×=→" else 0 for ch in symbol)       # « +2% » touched its box
        letters = max(len(symbol) + broad, part.get("letters") or 0)                    # amounts side by side: all of one size (« 0 € » was twice « 1 978 € »)
        high = part.get("high") or size * 0.72
        big = min(high * 0.62 if part.get("high") else size * 0.42, wide * 0.82 / (0.6 * letters))
        layer.rect(x - wide / 2, y - high / 2, wide, high, fill="card", c=BLUE, sw=5, rx=24)
        layer.text(x, y + big * 0.35, symbol, size=big, c=BLUE, bold=True)["halo"] = False


def summary_draw(state, width, height):
    parts, sentence = state["parts"], state.get("sentence")
    parts = [{**p, "closes": k + 1 if p["picture"] == "switch" and n is not None and n["picture"] == "lamp" and not n.get("apart") else None}
             for k, (p, n) in enumerate(zip(parts, parts[1:] + [None]))]
    amounts = all(p["picture"] == "symbol" for p in parts) and max(len(p["symbol"].strip()) + sum(0.55 for ch in p["symbol"] if ch in "%€+×=→") for p in parts)
    if amounts and amounts > 2:
        parts = [{**p, "letters": amounts} for p in parts]
    D = Drawing(width, height)
    if _tall(width, height):                      # one under the other, each name beside its picture
        middle, beside = 150, 280
        if amounts and amounts > 2:               # a wide box for each amount: in a small square, « 1 978 € » could not be read on the phone
            parts, middle, beside = [{**p, "wide": 270} for p in parts], 145, 310
        lines = textwrap.wrap(sentence, 30) if sentence else []
        coming = textwrap.wrap(state["next"], 34) if state.get("next") else []
        foot = height - (40 * len(coming) + 52 if coming else 0)
        row = (foot - 46 * len(lines) - 10) / len(parts)
        size = min(190, row - 40)
        if amounts and amounts > 2:
            size = min(100, row - 28)             # the height of its box
            parts = [{**p, "high": size} for p in parts]
        for i, part in enumerate(parts):
            layer, y = D.layer(), row * i + size / 2 + 6
            if i and not part.get("apart"):
                layer.line(middle, y - row + size / 2 + 6, middle, y - size / 2 - 8, c="muted", w=5, arrow=True, draw=True)
            if i and parts[i - 1]["closes"]:
                layer.line(150 - size * 0.225, y - row, 150 + size / 2, y - row, c=GREEN, w=9)
            _picture(layer, part, middle, y, size)
            layer.text(beside, y + 14, part["label"], size=min(40, (width - beside - 20) / (0.56 * len(part["label"]))), bold=True, anchor="start")
        if sentence:
            layer = D.layer()
            for k, line in enumerate(lines):
                layer.text(width / 2, foot - 12 - 46 * (len(lines) - 1 - k), line, size=38, c=PURPLE, bold=True)
        if coming:
            layer = D.layer()
            layer.text(width / 2, foot + 38, "Prochaine vidéo", size=28, c="muted")
            for k, line in enumerate(coming):
                layer.text(width / 2, foot + 76 + 40 * k, line, size=34, c=ORANGE, bold=True)
        return D.out()
    slot = width / len(parts)
    size, y = (min(250, slot * 0.64), 145) if state.get("next") else (min(290, slot * 0.64), 180)      # room for the next video's question
    for i, part in enumerate(parts):
        layer = D.layer()
        x = slot * (i + 0.5)
        if i and not part.get("apart"):
            layer.line(x - slot + size / 2 + 22, y, x - size / 2 - 26, y, c="muted", w=5, arrow=True, draw=True)
        if i and parts[i - 1]["closes"]:
            layer.line(x - slot - size * 0.225, y, x - slot + size / 2, y, c=GREEN, w=9)
        _picture(layer, part, x, y, size)
        layer.text(x, y + size / 2 + 56, part["label"], size=min(36, (slot - 20) / (0.56 * len(part["label"]))), bold=True)
    if sentence:
        layer = D.layer()
        # on two lines of about the same length: never a word alone on the second one
        lines = [sentence] if len(sentence) <= 52 else min((textwrap.wrap(sentence, w) for w in range(len(sentence) // 2, len(sentence))), key=lambda w: len(w) > 2)
        for k, line in enumerate(lines[:2]):
            layer.text(width / 2, height - (165 if state.get("next") else 110) + 58 * k + (30 if len(lines) == 1 else 0), line, size=48, c=PURPLE, bold=True)
    if state.get("next"):
        D.layer().text(width / 2, height - 22, f"Prochaine vidéo : {state['next']}", size=min(40, (width - 40) / (0.56 * (len(state["next"]) + 18))), c=ORANGE, bold=True)
    return D.out()


SUMMARY_DOC = ('{"step": n} the first n layers: one for each part (its arrow comes with it), the last one the sentence; '
               'initial_state {"parts": [{"picture": "primes", "label": "nombres premiers"}, {"picture": "symbol", "symbol": "ζ", '
               '"label": "zéros de zêta"}, {"picture": "critical_line", "label": "droite critique"}], "sentence": "Riemann le pense, personne ne '
               'l\'a prouvé"} (the sentence is TRUE as written: what is not proved is said so, « n\'importe quel » only when it is; 2 to 4 parts; "picture": "primes" a grid of the primes, "critical_line", '
               '"curve" (it climbs) and "bars" (only when the video drew one), "wave" (it goes over and under its line: an alternating voltage, a sound, light), "switch" opening and closing, "clock" its ticks, "lamp" lit, "chip", "diode", "capacitor" (a component the sentence names has its part), or "symbol" (a value: "5") with a symbol of 8 characters at most; an arrow says « makes » or « leads to » (one switch -> the chip full of them, the small before the whole): a part that the one before does not make gets "apart": true, no arrow, or is left out; the voice names the parts in the order they are drawn)')


PIECES = {
    "PRIME_SIEVE": Piece((1460, 680), sieve_problem, sieve_draw, SIEVE_DOC, (640, 600)),
    "ZETA_LINE": Piece((1560, 660), zeta_problem, zeta_draw, ZETA_DOC, (640, 620)),
    "CONVERGENCE": Piece((1460, 480), convergence_problem, convergence_draw, CONVERGENCE_DOC, (640, 560)),
    "PRIME_STAIRS": Piece((1460, 620), stairs_problem, stairs_draw, STAIRS_DOC, (640, 620)),
    "MAGNITUDE_BARS": Piece((1460, 600), magnitude_problem, magnitude_draw, MAGNITUDE_DOC, (640, 600)),
    "SUMMARY_FLOW": Piece((1500, 600), summary_problem, summary_draw, SUMMARY_DOC, (640, 620)),
}
