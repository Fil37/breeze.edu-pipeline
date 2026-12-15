"""
The pieces of the user's Riemann simulation (2026-12-12, taken as the model on 2026-12-15), drawn as layers
(app/pieces/draw.py), one layer per thing the voice says:
  PRIME_SIEVE   the numbers from 1 to n, crossed out prime by prime, the primes left counted;
  ZETA_LINE     |zeta(1/2 + it)| touching zero, each zero landing at once on the critical line beside it;
  CONVERGENCE   a bar going step by step towards a value (a sum, a product, a saving towards its goal);
  SUMMARY_FLOW  the whole story in one picture: two to four small drawings joined by arrows, and its sentence.
"""

import functools
import math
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
    return None


def zeta_draw(state, width, height):
    zeros, curve = zeta_curve(state["zeros"])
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
        layer.text(left.X(0.5) + 24, left.box[1] + (2 if tall else 12), "droite critique", size=30, c=PURPLE, anchor="start", bold=True)
    if state.get("line_first"):
        critical(D.layer())
    before = 10
    for i, t in enumerate(zeros):
        layer = D.layer()
        layer.path([right.P(a, v) for a, v in curve if before <= a <= t], c=BLUE, w=5)
        x, y = left.P(0.5, t)
        if i == 0:                                # the first one read on both axes
            layer.line(x, y, x, left.Y(0), c=ORANGE, w=2, dash=True)
            layer.line(left.X(0), y, x, y, c=ORANGE, w=2, dash=True)
        for cx, cy in ((x, y), right.P(t, 0)):
            layer.circle(cx, cy, 11, fill=ORANGE, c="card", w=3)["delay"] = 0.75      # when the curve gets there
        near = i % 2 and abs(left.Y(t) - left.Y(zeros[i - 1])) < figures or (i + 1 < len(zeros) and i % 2 and abs(left.Y(t) - left.Y(zeros[i + 1])) < figures)
        layer.text(x - 24 if near else x + 24, y + 10, fr(t, 4), size=figures, c=ORANGE, anchor="end" if near else "start", bold=True)["delay"] = 0.75
        close = i % 2 and min(abs(right.X(t) - right.X(z)) for z in zeros if z != t) < 3 * figures     # close together: on two heights
        layer.text(right.X(t), right.Y(0) + (figures + 42 if close else 42), fr(t, 4), size=figures, c=ORANGE, bold=True)["delay"] = 0.75
        before = t
    last = D.layer()
    last.path([right.P(a, v) for a, v in curve if a >= before], c=BLUE, w=5)
    if not state.get("line_first"):
        critical(last)
    return D.out(result=[round(t, 4) for t in zeros])


ZETA_DOC = ('{"step": n} the first n layers: 1 the two graphs (the plane on the left, |ζ(½ + it)| on the right), then ONE '
            'LAYER FOR EACH ZERO (the curve goes down to it, its point lands on the line), the last one the critical line and '
            'its name; worked out (14,13; 21,02; 25,01; 30,42; 32,94; 37,59): set each step on the words that say that zero; '
            'initial_state {"zeros": 4} (1 to 6: those the narration names, or a few); "line_first": true when the narration '
            'names the critical line before its zeros: the line is then layer 2')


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


def convergence_draw(state, width, height):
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
                   '{"series": "euler", "at": [2, 7, 13, 100000]} (Euler\'s product over the primes up to each), or your own '
                   'sourced values {"steps": [{"label": "An 1", "value": 1200}, ...], "target": {"label": "Objectif", "value": '
                   '5000}, "unit": "€", "from": 0} (2 to 6 steps)')


# ---- SUMMARY_FLOW
PICTURES = ("primes", "critical_line", "curve", "bars", "symbol")


def summary_problem(state):
    parts = state.get("parts")
    if not (isinstance(parts, list) and 2 <= len(parts) <= 4 and all(isinstance(p, dict) for p in parts)):
        return 'SUMMARY_FLOW "parts": 2 to 4 {"picture": ..., "label": ...}'
    for p in parts:
        if p.get("picture") not in PICTURES:
            return f'SUMMARY_FLOW "picture": one of {", ".join(PICTURES)}, got {p.get("picture")!r}'
        if not (isinstance(p.get("label"), str) and 0 < len(p["label"]) <= 24):
            return 'SUMMARY_FLOW "label": 1 to 24 characters'
        if p["picture"] == "symbol" and not (isinstance(p.get("symbol"), str) and 0 < len(p["symbol"].strip()) <= 8):
            return 'SUMMARY_FLOW picture "symbol" needs "symbol": 1 to 8 characters ("ζ", "Ω", "1,5×10⁹", "der")'
    sentence = state.get("sentence")
    if sentence is not None and not (isinstance(sentence, str) and 0 < len(sentence) <= 90):
        return 'SUMMARY_FLOW "sentence": 90 characters at most'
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
    elif kind == "curve":
        layer.line(x - half, y + half, x + half, y + half, w=3, arrow=True)
        layer.line(x - half, y + half, x - half, y - half, w=3, arrow=True)
        layer.path([(x - half + size * 0.92 * k / 40, y + half - size * 0.85 * (k / 40) ** 2) for k in range(41)], c=BLUE, w=6)
    elif kind == "bars":
        layer.line(x - half, y + half, x + half, y + half, w=3)
        for k, share in enumerate((0.35, 0.55, 0.75, 0.95)):
            layer.rect(x - half + size * (0.06 + 0.24 * k), y + half - size * share, size * 0.17, size * share, fill=BLUE, c=BLUE, sw=0, rx=5)
    else:
        layer.rect(x - half * 0.95, y - half * 0.72, size * 0.95, size * 0.72, fill="card", c=BLUE, sw=5, rx=24)
        symbol = part["symbol"].strip()
        layer.text(x, y + size * 0.13, symbol, size=min(size * 0.42, size * 0.78 / (0.6 * len(symbol))), c=BLUE, bold=True)["halo"] = False


def summary_draw(state, width, height):
    parts, sentence = state["parts"], state.get("sentence")
    D = Drawing(width, height)
    if _tall(width, height):                      # one under the other, each name beside its picture
        lines = textwrap.wrap(sentence, 30) if sentence else []
        row = (height - 46 * len(lines) - 10) / len(parts)
        size = min(190, row - 40)
        for i, part in enumerate(parts):
            layer, y = D.layer(), row * i + size / 2 + 6
            if i:
                layer.line(150, y - row + size / 2 + 6, 150, y - size / 2 - 8, c="muted", w=5, arrow=True, draw=True)
            _picture(layer, part, 150, y, size)
            layer.text(280, y + 14, part["label"], size=min(40, (width - 300) / (0.56 * len(part["label"]))), bold=True, anchor="start")
        if sentence:
            layer = D.layer()
            for k, line in enumerate(lines):
                layer.text(width / 2, height - 12 - 46 * (len(lines) - 1 - k), line, size=38, c=PURPLE, bold=True)
        return D.out()
    slot = width / len(parts)
    size = min(290, slot * 0.64)
    y = 180
    for i, part in enumerate(parts):
        layer = D.layer()
        x = slot * (i + 0.5)
        if i:
            layer.line(x - slot + size / 2 + 22, y, x - size / 2 - 26, y, c="muted", w=5, arrow=True, draw=True)
        _picture(layer, part, x, y, size)
        layer.text(x, y + size / 2 + 56, part["label"], size=min(36, (slot - 20) / (0.56 * len(part["label"]))), bold=True)
    if sentence:
        layer = D.layer()
        # on two lines of about the same length: never a word alone on the second one
        lines = [sentence] if len(sentence) <= 52 else textwrap.wrap(sentence, max(len(sentence) // 2 + 6, 30))
        for k, line in enumerate(lines[:2]):
            layer.text(width / 2, height - 110 + 62 * k + (30 if len(lines) == 1 else 0), line, size=48, c=PURPLE, bold=True)
    return D.out()


SUMMARY_DOC = ('{"step": n} the first n layers: one for each part (its arrow comes with it), the last one the sentence; '
               'initial_state {"parts": [{"picture": "primes", "label": "nombres premiers"}, {"picture": "symbol", "symbol": "ζ", '
               '"label": "zéros de zêta"}, {"picture": "critical_line", "label": "droite critique"}], "sentence": "Tous les zéros '
               'non triviaux sont sur la droite critique"} (2 to 4 parts; "picture": "primes" a grid of the primes, "critical_line", '
               '"curve", "bars", or "symbol" with a symbol of 8 characters at most)')


PIECES = {
    "PRIME_SIEVE": Piece((1460, 680), sieve_problem, sieve_draw, SIEVE_DOC, (640, 600)),
    "ZETA_LINE": Piece((1560, 660), zeta_problem, zeta_draw, ZETA_DOC, (640, 620)),
    "CONVERGENCE": Piece((1460, 480), convergence_problem, convergence_draw, CONVERGENCE_DOC, (640, 560)),
    "SUMMARY_FLOW": Piece((1500, 600), summary_problem, summary_draw, SUMMARY_DOC, (640, 620)),
}
