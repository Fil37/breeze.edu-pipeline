"""
The drawn pieces (2026-12-05: the economics, physics, maths and German objects of docs/ROADMAP_EXCELLENCE.md §21-23):
each piece is worked out here, in Python, exactly (an equilibrium, an image through a lens, a tax by bracket, a
declension), and handed to the page as LAYERS of plain shapes in the piece's own pixels. The page (agent010,
buildSimple "layers") only draws them: layer i comes in on set_state {"step": i + 1} (else one after the other
from the pop), a path draws itself along its length, an item with "from" slides in from that offset, a layer
with "fade_after": j dims when layer j comes. Two moving things never stop: "particles" (a gas) and "rings" (waves
from one or two sources, the first one possibly moving: Doppler); an item with "blink": [period, phase, share] comes
and goes, there for that share of each period (the switches of a chip at work).

No text of the brief is ever read as markup: texts are plain strings, the page sets them as textContent.

A piece is Piece(size, problem, draw, doc): problem(state) -> why initial_state is wrong, or None; draw(state,
width, height) -> {"layers": [...], ...}; doc: what agent004 tells the LLM (set_state and initial_state).
"""

import math
import re
from dataclasses import dataclass
from typing import Callable

COLORS = {"ink": "var(--ink)", "text": "var(--text)", "muted": "var(--muted)", "accent": "var(--accent)",
          "card": "var(--card)", "border": "var(--border)", "bg": "var(--bg)",
          "second": "var(--second, #F59E0B)"}   # the second colour of a theme (chalk: gold), else orange
BLUE, ORANGE, GREEN, RED, PURPLE, CYAN, PINK = "#3B82F6", "#F59E0B", "#10B981", "#EF4444", "#8B5CF6", "#06B6D4", "#EC4899"
WATER = "#1C9AD6"           # water is blue on every channel: a theme's own blue may be an ink (grey on the paper of the physics channel)
PALETTE = (BLUE, ORANGE, GREEN, RED, PURPLE, CYAN, PINK)


@dataclass
class Piece:
    size: tuple
    problem: Callable
    draw: Callable
    doc: str
    tall: tuple = None        # its size in the vertical video, when draw() composes it in height (height over 0.8 width)

    def __post_init__(self):
        """Every drawing can stop on a step, "upto": the next scene goes on with the SAME example. Without it, the same drawing in two scenes was only accepted with other values, and the
        model invented them: a siren at 400 then 2 Hz, a fridge at 1 000 then 1 200 J (trials of 2026-12-26). A piece whose notes speak of "upto" does it itself."""
        if '"upto"' in self.doc:
            return
        whole, why = self.draw, self.problem

        def problem(state):
            if not isinstance(state, dict) or "upto" not in state:
                return why(state)
            rest, upto = {k: v for k, v in state.items() if k != "upto"}, state["upto"]
            wrong = why(rest)
            if wrong:
                return wrong
            most = len(whole(rest, *self.size)["layers"])
            return None if isinstance(upto, int) and not isinstance(upto, bool) and 1 <= upto <= most else f'"upto": how many of its steps are drawn, 1 to {most} with these values'

        def draw(state, width, height):
            if "upto" not in state:
                return whole(state, width, height)
            return cut(whole({k: v for k, v in state.items() if k != "upto"}, width, height), state["upto"])
        self.problem, self.draw = problem, draw


def cut(drawn, upto):
    """The first `upto` layers of a drawing, as they are when nothing comes after: what a later layer would dim or take away stays."""
    layers = []
    for layer in drawn["layers"][:upto]:
        items = [{k: v for k, v in item.items() if not (k in ("until", "with") and isinstance(v, int) and v >= upto)} for item in layer["items"]]
        gone = isinstance(layer.get("fade_after"), int) and layer["fade_after"] >= upto
        layers.append({**{k: v for k, v in layer.items() if not (gone and k in ("fade_after", "hide"))}, "items": items})
    return {**drawn, "layers": layers, **({"says": drawn["says"][:upto]} if drawn.get("says") else {})}


def colour(c):
    return COLORS.get(c, c)


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def matrix_table(layer, x, y, cell, m, name="", c="text", tints=None):
    """A matrix as it is written by hand: its rows one under the other between two brackets, `name` = on its left; x, y: the corner of the left bracket.
    On one line, « ( 1  0 ; 0  0 ) » was read « 10;00 » (the user, 2026-12-28)."""
    rows, cols, size = len(m), len(m[0]), round(cell * 0.46)
    for side, way in ((x, 1), (x + cols * cell, -1)):
        layer.path([(side + 12 * way, y), (side, y), (side, y + rows * cell), (side + 12 * way, y + rows * cell)], c="ink", w=4, draw=False)
    for i, row in enumerate(m):
        for j, v in enumerate(row):
            layer.text(x + (j + 0.5) * cell, y + (i + 0.5) * cell + size * 0.36, fr(v, 3), size=round(size * (0.75 if len(fr(v, 3)) > 3 else 1)), c=tints[j] if tints else c, bold=True)
    if name:
        layer.text(x - 14, y + rows * cell / 2 + size * 0.36, f"{name} =", size=size, c=c, anchor="end", bold=True)


def fr(v, digits=3, unit=""):
    """1234.5 -> "1 234,5" (French: a comma, a narrow space between thousands), to `digits` significant figures
    (no more than the integer part needs)."""
    if not number(v):
        return str(v)
    if v == 0:
        text = "0"
    else:
        decimals = max(0, digits - 1 - int(math.floor(math.log10(abs(v)))))
        text = f"{round(v, decimals):,.{decimals}f}"
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        text = text.replace(",", " ").replace(".", ",")
    return f"{text} {one_of(unit) if abs(v) < 2 else unit}".strip() if unit else text


SAME_ALONE = {"repas", "fois", "mois", "pois", "bras", "cours", "tas", "bus", "souris", "avis", "colis", "jus", "tapis", "prix", "bois", "corps", "temps"}


def one_of(unit):
    """« billets » -> « billet », « places de cinéma » -> « place de cinéma »: « 1 billets » was written on a drawing (trial « rarete », 2026-12-27)."""
    head, *rest = str(unit).split(" ") or [""]
    return " ".join([head[:-1] if head.endswith("s") and head.isalpha() and (len(head) > 3 or head == "ans") and head.lower() not in SAME_ALONE else head, *rest])


def money(v, unit="€"):
    """A sum of money: 12 345 € (no decimals from 100 up, else 2)."""
    if abs(v) >= 100:
        text = f"{round(v):,}".replace(",", " ")
    else:
        text = f"{v:.2f}".replace(".", ",")
    return f"{text} {unit}".strip()


def nice_step(span, ticks=5):
    raw = span / ticks
    power = 10 ** math.floor(math.log10(raw))
    return next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw)


class Layer:
    """One layer of shapes; each method adds one and returns it (a dict: extra keys can be set on it)."""

    def __init__(self, fade_after=None, hide=False):
        self.items, self.fade_after, self.hide, self.clip = [], fade_after, hide, None

    def add(self, kind, **attrs):
        item = {"k": kind, **attrs}
        for key in ("c", "fill"):
            if key in item and item[key] is not None:
                item[key] = colour(item[key])
        self.items.append(item)
        return item

    def line(self, x1, y1, x2, y2, c="ink", w=3, dash=False, arrow=False, draw=False):
        return self.add("line", x1=r(x1), y1=r(y1), x2=r(x2), y2=r(y2), c=c, w=w, dash=dash, arrow=arrow, draw=draw)

    def path(self, points, c="ink", w=4, fill=None, draw=True, dash=False, close=False, arrow=False, flow=0, op=1):
        d = "M" + " L".join(f"{r(x)} {r(y)}" for x, y in points) + (" Z" if close else "")
        return self.add("path", d=d, c=c, w=w, fill=fill, draw=draw, dash=dash, arrow=arrow, flow=flow, op=op)

    def morph(self, a, b, c="ink", w=3, fill=None, op=0.25, close=False, arrow=False):
        """A line through the points `a` that turns into the line through `b` (as many points) when its layer comes."""
        return self.add("morph", a=[[r(x), r(y)] for x, y in a], b=[[r(x), r(y)] for x, y in b], c=c, w=w, fill=fill,
                        op=op, close=close, arrow=arrow)

    def poly(self, points, fill="accent", op=0.2, c=None, w=0):
        return self.add("poly", pts=[[r(x), r(y)] for x, y in points], fill=fill, op=op, c=c, w=w)

    def circle(self, x, y, radius, fill="card", c="ink", w=3, op=1):
        return self.add("circle", x=r(x), y=r(y), r=r(radius), fill=fill, c=c, w=w, op=op)

    def rect(self, x, y, w, h, fill="card", c="border", sw=2, rx=10, op=1):
        return self.add("rect", x=r(x), y=r(y), w=r(w), h=r(h), fill=fill, c=c, sw=sw, rx=rx, op=op)

    def text(self, x, y, s, size=26, c="text", anchor="middle", bold=False):
        """A text; white text (on a coloured shape) has no halo around it. (The chalk trial of 2026-12-07 raised every text to
        24 at least; carried as an option on 2026-12-22, that floor would have pushed the other channels' pieces out of their
        frame: on the chalk theme, agent010 sends back a piece whose texts fall under MIN_PIECE_TEXT instead.)"""
        item = self.add("text", x=r(x), y=r(y), s=str(s), size=size, c=c, anchor=anchor, bold=bold)
        if c == "#FFFFFF":
            item["halo"] = False
        return item

    def image(self, x, y, w, h, icon):
        return self.add("image", x=r(x), y=r(y), w=w, h=h, icon=icon)

    def anim(self, shape, moves, span, loop=False, delay=0.4, with_layer=None, **attrs):
        """A shape that moves by itself once its layer is in: `moves` {"cx": [values, evenly spaced in time]} over `span` seconds, then it stays (or
        starts again). shape: circle, rect, line or text, its other attributes as for them. with_layer: timed on that layer instead of its own (bars
        that follow a body already moving). What it moves on or along is drawn in the same layer: the camera frames what stands still."""
        return self.add("anim", shape=shape, moves={k: [r(v) for v in vs] for k, vs in moves.items()}, span=round(float(span), 2), loop=loop, delay=delay,
                        **({"with": with_layer} if with_layer is not None else {}), **{k: r(v) if isinstance(v, float) else v for k, v in attrs.items()})

    def particles(self, box, n, speed, radius=7, c=BLUE, seed=1):
        """n dots bouncing in box (x, y, w, h) at `speed` px/s (the same every run: seeded)."""
        rng, dots = _Random(seed), []
        for _ in range(n):
            angle = rng() * 2 * math.pi
            dots.append([r(rng()), r(rng()), r(math.cos(angle) * (0.6 + 0.8 * rng())), r(math.sin(angle) * (0.6 + 0.8 * rng()))])
        return self.add("particles", box=[r(v) for v in box], dots=dots, speed=speed, r=radius, c=c)

    def rings(self, sources, speed, spacing, c=BLUE, move=0, reach=600, clip=None):
        """Circles growing from each source (x, y) at `speed` px/s, one every `spacing` px; `move`: the first source
        goes right at that many px/s (and starts again from its place every `reach` / speed... s); clip: (x, y, w, h)."""
        return self.add("rings", src=[[r(x), r(y)] for x, y in sources], speed=speed, spacing=spacing, c=colour(c),
                        move=move, reach=reach, clip=[r(v) for v in clip] if clip else None)


class Drawing:
    def __init__(self, width, height):
        self.width, self.height, self.layers = width, height, []

    def layer(self, fade_after=None, hide=False):
        """hide: gone (not only dimmed) once layer fade_after is in."""
        layer = Layer(fade_after, hide)
        self.layers.append(layer)
        return layer

    def out(self, **extra):
        return {"layers": [{"items": l.items, **({"fade_after": l.fade_after} if l.fade_after is not None else {}),
                            **({"hide": True} if l.hide else {}), **({"clip": [r(v) for v in l.clip]} if l.clip else {})}
                           for l in self.layers], **extra}


class Plot:
    """Data -> piece pixels in a box (x0, y0 top-left, x1, y1 bottom-right), y up."""

    def __init__(self, box, xr, yr):
        self.box, self.xr, self.yr = box, xr, yr

    def X(self, x):
        x0, _, x1, _ = self.box
        return x0 + (x - self.xr[0]) / (self.xr[1] - self.xr[0]) * (x1 - x0)

    def Y(self, y):
        _, y0, _, y1 = self.box
        return y1 - (y - self.yr[0]) / (self.yr[1] - self.yr[0]) * (y1 - y0)

    def P(self, x, y):
        return self.X(x), self.Y(y)

    def axes(self, layer, xlabel, ylabel, ticks=True, xfmt=None, yfmt=None, below=66):
        x0, y0, x1, y1 = self.box
        ox, oy = self.X(max(self.xr[0], 0)), self.Y(max(self.yr[0], 0))
        layer.line(x0 - 10, oy, x1 + 24, oy, c="ink", w=3, arrow=True)
        layer.line(ox, y1 + 10, ox, y0 - 24, c="ink", w=3, arrow=True)
        layer.text(x1 + 20, oy + below, xlabel, size=24, c="muted", anchor="end")
        layer.text(ox + 14, y0 - 30, ylabel, size=24, c="muted", anchor="start")
        if not ticks:
            return
        for axis, (a, b), fmt in (("x", self.xr, xfmt), ("y", self.yr, yfmt)):
            step = nice_step(b - a)
            v = math.ceil(a / step) * step
            while v <= b + 1e-9:
                if abs(v) > 1e-9:
                    label = fmt(v) if fmt else fr(v)
                    if axis == "x":
                        layer.line(self.X(v), oy - 6, self.X(v), oy + 6, c="muted", w=2)
                        layer.text(self.X(v), oy + 32, label, size=20, c="muted")
                    else:
                        layer.line(ox - 6, self.Y(v), ox + 6, self.Y(v), c="muted", w=2)
                        layer.text(ox - 12, self.Y(v) + 7, label, size=20, c="muted", anchor="end")
                v += step

    def clip_line(self, f, a, b, samples=2):
        """[(x, f(x))] from a to b in pixels, cut where it leaves the y range."""
        points = []
        for i in range(samples):
            x = a + (b - a) * i / (samples - 1)
            y = f(x)
            if self.yr[0] - 1e-9 <= y <= self.yr[1] + 1e-9:
                points.append(self.P(x, y))
        return points


def r(v):
    return round(float(v), 1)


class _Random:
    def __init__(self, seed):
        self.x = (seed * 7919) % 233280

    def __call__(self):
        self.x = (self.x * 9301 + 49297) % 233280
        return self.x / 233280


ASKED = None          # while limits_of() listens: the specs check_numbers was given


def limits_of(piece):
    """The limits of a drawing's values that its notes do not say, read in its own check: « "rate" 0.1 to 60 ». 21 drawings of 79 kept theirs to themselves: savings were planned with a
    price doubling in a year, refused three times by BASKET, then told by a table of one line (r26, 2026-12-27)."""
    global ASKED
    ASKED = []
    try:
        piece.problem({})
    except (KeyError, TypeError, ValueError, IndexError):      # a drawing that needs its values: what was asked before is enough
        pass
    asked, ASKED = ASKED, None
    said = lambda v: re.search(rf"(?<![\d.]){re.escape(f'{v:g}')}(?!\d)", piece.doc)      # noqa: E731
    plain = lambda v: f"{v:.0f}" if v == int(v) else f"{v:g}"      # noqa: E731
    return ", ".join(f'"{k}" {plain(low)} to {plain(high)}' for spec in asked for k, (low, high, _) in spec.items() if not (said(low) and said(high)))


def check_numbers(state, spec):
    """spec: {key: (low, high, required)} -> the first problem, or None."""
    if ASKED is not None:
        ASKED.append(spec)
    for key, (low, high, required) in spec.items():
        v = state.get(key)
        if v is None and not required:
            continue
        if not number(v) or not low <= v <= high:
            return f'"{key}" a number from {low} to {high}, got {v!r}'
    return None


def short_text(v, limit=40):
    return v is None or (isinstance(v, str) and len(v) <= limit)
