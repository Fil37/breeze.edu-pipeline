"""
Maxwell's equations, one experiment each (« Les équations de Maxwell » stopped on 2026-12-27: no drawing could show them):
  MAXWELL_RULES    the four rules on one board, each in a sentence, the ones of this video in colour (asked by the user, 2026-12-27)
  FIELD_SOURCES    where the two fields come from: a charge has lines that leave it, a magnet cut in two keeps two poles
  FIELD_BOX        what the first two equations say, sign by sign: a small closed box, the lines that go out and those that come in, counted
  MAGNET_COIL      a magnet that moves in a coil lights a lamp, one that stops does not
  CAPACITOR_FIELD  what Maxwell added: between two plates nothing crosses, yet a compass turns while the electric field changes
  LIGHT_WAVE       each field that changes makes the other: the wave leaves by itself, at the speed of light
Each has two kinds, two scenes of the same video; the equation comes last, once the experiment is seen.
"""

import math
import textwrap

from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece
from app.pieces.ideas import TALL, WIDE, is_tall, upto_problem

LIT = "#FACC15"
KINDS = {"FIELD_SOURCES": {"charge": 4, "magnet": 4}, "FIELD_BOX": {"electric": 4, "magnetic": 4}, "MAGNET_COIL": {"move": 4, "speed": 3}, "CAPACITOR_FIELD": {"charge": 5, "add": 3}, "LIGHT_WAVE": {"chain": 4, "wave": 4}}


def problem_of(name):
    def problem(state):
        kinds = KINDS[name]
        kind = state.get("kind", next(iter(kinds)))
        if kind not in kinds:
            return f'{name} "kind": ' + " or ".join(f'"{k}"' for k in kinds)
        return upto_problem(state, name, kinds[kind])
    return problem


def drawn(name, make):
    """`make(kind, D, up)` draws every step and returns what each one says; "upto" keeps the first ones."""
    def draw(state, width, height):
        from app.pieces.draw import cut
        kind, D = state.get("kind", next(iter(KINDS[name]))), Drawing(width, height)
        says = make(kind, D, is_tall(width, height))
        out = D.out(says=says)
        out.update(must=MUST.get((name, kind), []), never=NEVER if name == "FIELD_SOURCES" else [])
        return cut(out, state["upto"]) if "upto" in state else out
    return draw


# what the voice has to say for the picture to be understood, and what it may not say (part 1 of 2026-12-27: « champ magnétique » never said, « la borne positive », a field that « s'écoule »)
PUSHES = (r"\bpouss\w+", "what an electric field does: « il pousse les charges »")
MUST = {("FIELD_BOX", "electric"): [(r"\bnabla", "« nabla point E », the name of the sign"), (r"\bboîte", "« une petite boîte fermée »"), (r"\bcharge", "« rô, la charge par volume »"), (r"\bepsilon", "« epsilon zéro, un nombre fixe »"), (r"\bminuscule|toute petite|en chaque point", "« le bilan d'une boîte minuscule »: the equation speaks of each point")],
        ("FIELD_BOX", "magnetic"): [(r"\bnabla", "« nabla point B »"), (r"\bboîte", "« une petite boîte fermée »"), (r"\bzéro", "« toujours zéro »")],
        ("FIELD_SOURCES", "charge"): [(r"champ électrique", "« champ électrique »"), PUSHES], ("FIELD_SOURCES", "magnet"): [(r"champ magnétique", "the name of these lines: « le champ magnétique » of the magnet")],
        ("MAGNET_COIL", "speed"): [(r"champ magnétique", "« un champ magnétique qui change »"), (r"champ électrique", "« crée un champ électrique »")],
        ("CAPACITOR_FIELD", "charge"): [(r"\bimagin\w+", "« imaginons une boussole »: a real one would hardly move there")]}
NEVER = [(r"\bbornes?\b", "« borne » is a battery's: « la charge positive »"), (r"\bs'écoul\w+|\bcoul(?:e|ent)\b", "nothing flows along a field line: it tells which way a charge is pushed")]


def law(layer, D, up, lines):
    """The rule in words at the bottom of the picture. Its equation was under it, never said (« je n'ai pas compris le parallèle entre ce qui est dit et les
    formules », the user, 2026-12-28): an equation is only drawn where each of its signs is explained (FIELD_BOX)."""
    lines = lines if up else [" ".join(lines)]
    foot = D.height - 14
    for n, line in enumerate(reversed(lines)):
        layer.text(D.width / 2, foot - 20 - 36 * n, line, size=28 if up else 38, c="text", bold=True)


def bar(layer, x, y, long, thick, size, **move):
    """A bar magnet, S on the left, N on the right, its middle at x; `move`: xs and span (and loop), it slides through these middles; seen: how
    much it shows at each of these places."""
    seen = {"fill-opacity": move.pop("seen")} if "seen" in move else {}
    halves = ((-long / 2, BLUE, "S"), (0, RED, "N"))
    for dx, tint, pole in halves:
        if move:
            xs, rest = move["xs"], {k: v for k, v in move.items() if k != "xs"}
            layer.anim("rect", {"x": [v + dx for v in xs], **seen}, y=float(y - thick / 2), width=float(long / 2), height=float(thick), fill=tint, c=None, sw=0, rx=0, **rest)
            layer.anim("text", {"x": [v + dx + long / 4 for v in xs], **seen}, y=float(y + size * 0.36), s=pole, size=size, c="#FFFFFF", anchor="middle", bold=True, **rest)
        else:
            layer.rect(x + dx, y - thick / 2, long / 2, thick, fill=tint, c=None, sw=0, rx=0)
            layer.text(x + dx + long / 4, y + size * 0.36, pole, size=size, c="#FFFFFF", bold=True)


def magnet_line(x, y, pole, high, way, points=60):
    """A true field line of a magnet, from its N pole (right) to its S pole (left), `high` at its middle: along it cos a + cos b stays the
    same, a and b the angles seen from the two poles."""
    total, half = 2 * math.cos(math.atan2(high, pole)), []
    first = math.acos(max(-1.0, total - 1))
    for k in range(points // 2 + 1):
        a = first + (math.atan2(high, pole) - first) * k / (points // 2)      # seen from N; b seen from S
        b = math.acos(min(1.0, max(-1.0, total - math.cos(a))))
        reach = 2 * pole * math.sin(b) / max(1e-9, math.sin(a + b))
        half.append((x + pole - reach * math.cos(a), y + way * reach * math.sin(a)))
    return half + [(2 * x - px, py) for px, py in reversed(half[:-1])]


# ---- FIELD_SOURCES
def sources(kind, D, up):
    w, h, size = D.width, D.height, 26 if up else 34
    if kind == "charge":
        cy, ball, reach = (255, 28, 122) if up else (270, 40, 205)
        at = (w * 0.25, w * 0.75)

        def body(layer, x, sign, tint, name):
            layer.circle(x, cy, ball, fill=tint, c="ink", w=3)
            layer.text(x, cy + ball * 0.42, sign, size=ball * 1.3, c="#FFFFFF", bold=True)
            layer.text(x, 40, name, size=size, c=tint, bold=True)

        def rays(layer, x, out):
            for k in range(12):
                a = math.pi * k / 6
                near, far = (x + (ball + 8) * math.cos(a), cy + (ball + 8) * math.sin(a)), (x + reach * math.cos(a), cy + reach * math.sin(a))
                layer.line(*(near + far if out else far + near), c=ORANGE, w=5, arrow=True, draw=True)
        body(D.layer(), at[0], "+", RED, "charge +")
        two = D.layer()
        rays(two, at[0], True)
        far = [(ball + 24) + (reach - ball - 34) * (k / 20) ** 2 for k in range(21)]      # a small charge put down there: pushed away, between two lines
        turn = math.pi / 12
        two.anim("circle", {"cx": [at[0] + d * math.cos(turn) for d in far], "cy": [cy - d * math.sin(turn) for d in far]}, 2.0, loop=True, r=14.0 if up else 18.0, fill=RED, c="ink", w=3)
        two.anim("text", {"x": [at[0] + d * math.cos(turn) for d in far], "y": [cy - d * math.sin(turn) + 9 for d in far]}, 2.0, loop=True, s="+", size=26, c="#FFFFFF", anchor="middle", bold=True)
        two.text(at[0], cy + reach + 44, "les lignes partent", size=size, c=ORANGE, bold=True)
        three = D.layer()
        body(three, at[1], "−", BLUE, "charge −")
        rays(three, at[1], False)
        three.text(at[1], cy + reach + 44, "les lignes arrivent", size=size, c=ORANGE, bold=True)
        law(D.layer(), D, up, ["le champ électrique", "vient des charges"])
        return ["one + charge, alone, at rest", "its electric field: orange lines that leave it on every side; a small + charge put down there is pushed away along them", "a − charge, alone: the lines arrive on it",
                "the rule: the electric field comes from the charges"]
    long, thick = (300, 52) if up else (460, 66)
    x, rows = w / 2, (150, 352, 470) if up else (150, 352, 480)
    one = D.layer()
    # the lines are seen to LEAVE the N end and to ENTER the S end (before 2026-12-28: two ovals that never touched the magnet)
    pole, tip = long * 0.44, 78 if up else 130
    for high in (72, 118):
        for way in (-1, 1):
            loop = magnet_line(x, rows[0], pole, high, way)
            one.path(loop, c=PURPLE, w=4, draw=False)
            one.anim("circle", {"cx": [px for px, _ in loop], "cy": [py for _, py in loop]}, 3.0, loop=True, r=12.0, fill=PURPLE, c=None)      # which way: from N to S
            for k in (round(len(loop) * f) for f in (0.16, 0.5, 0.86)):
                one.line(*loop[k], *loop[k + 2], c=PURPLE, w=4, arrow=True)
    for a in (-0.42, 0, 0.42):                       # the lines that go far out: away from N, towards S
        near, far = (thick * 0.3 * math.sin(a) / 0.42, 8), (tip * math.sin(a), tip * math.cos(a))
        one.line(x + long / 2 + near[1], rows[0] + near[0], x + long / 2 + far[1], rows[0] + far[0], c=PURPLE, w=4, arrow=True)
        one.line(x - long / 2 - far[1], rows[0] + far[0], x - long / 2 - near[1], rows[0] + near[0], c=PURPLE, w=4, arrow=True)
    bar(one, x, rows[0], long, thick, size)
    gap = 34 if up else 60

    def pieces(layer, y, n):
        """What was above, cut before our eyes: whole, a line goes through each piece, then the n new ones move apart."""
        each, before, far, spread = long / n, n // 2, lambda k, m: (k - (m - 1) / 2) * gap, 2.6
        ticks = [k / 20 for k in range(21)]
        whole, there = [float(u < 0.45) for u in ticks], [float(u >= 0.45) for u in ticks]
        for k in range(before):
            middle = x - long / 2 + 2 * each * (k + 0.5) + far(k, before)
            bar(layer, 0, y, 2 * each, thick, size, xs=[middle] * 21, span=spread, seen=whole)
            layer.anim("line", {"y2": [y - thick / 2 - 14 + (thick + 28) * min(1.0, max(0.0, (u - 0.12) / 0.25)) for u in ticks],
                                "stroke-opacity": [float(0.12 <= u < 0.5) for u in ticks]}, spread, x1=float(middle), x2=float(middle), y1=float(y - thick / 2 - 14), c="ink", w=6)
        for k in range(n):
            home, end = x - long / 2 + each * (k + 0.5) + far(k // 2, before), x - long / 2 + each * (k + 0.5) + far(k, n)
            bar(layer, 0, y, each, thick, size if n < 4 or not up else 24, xs=[home + (end - home) * max(0.0, (u - 0.5) / 0.5) for u in ticks], span=spread, seen=there)
    two, three = D.layer(), D.layer()
    pieces(two, rows[1], 2)
    pieces(three, rows[2], 4)
    law(D.layer(), D, up, ["on ne trouve jamais", "un pôle tout seul"])
    return ["a magnet with its two poles, N and S; its field lines (purple) leave the N pole and come back by the S pole", "the magnet cut in two: each half has its own N and its own S",
            "cut again: four small magnets, two poles each, always", "the rule: never a pole alone, the magnetic lines always come back"]


# ---- MAXWELL_RULES
RULES = ("une charge crée un champ électrique", "un aimant garde toujours deux pôles", "un champ magnétique qui change crée un champ électrique", "des charges en mouvement, ou un champ électrique qui change, créent un champ magnétique")


def rules_problem(state):
    lit = state.get("lit", [1, 2])
    if not (isinstance(lit, list) and 1 <= len(lit) <= 4 and all(type(n) is int and 1 <= n <= 4 for n in lit) and len(set(lit)) == len(lit)):
        return 'MAXWELL_RULES "lit": the numbers, 1 to 4, of the rules this video shows'
    return upto_problem(state, "MAXWELL_RULES", 5)


def rules_draw(state, width, height):
    from app.pieces.draw import cut
    up, D, lit = is_tall(width, height), Drawing(width, height), state.get("lit", [1, 2])
    size, one = 26 if up else 34, D.layer()
    for n, (name, does, tint) in enumerate((("champ électrique", "pousse les charges", ORANGE), ("champ magnétique", "fait tourner une boussole", PURPLE))):
        cx, reach, y = width * (0.25 + 0.5 * n), 120 if up else 210, 78 if up else 100
        one.text(cx, 30, name, size=size, c=tint, bold=True)
        for dy in (-26, 0, 26):
            one.line(cx - reach, y + dy, cx + reach, y + dy, c=tint, w=4, arrow=True)
        if n == 0:
            xs = [cx - reach * 0.75 + reach * 1.4 * (k / 20) ** 2 for k in range(21)]
            one.anim("circle", {"cx": xs}, 1.8, loop=True, cy=float(y), r=20.0, fill=RED, c="ink", w=3)
            one.anim("text", {"x": xs}, 1.8, loop=True, y=float(y + 11), s="+", size=32, c="#FFFFFF", anchor="middle", bold=True)
        else:
            one.circle(cx, y, 36, fill="card", c="ink", w=4)
            turn = [math.radians(90 * max(0.0, 1 - k / 12)) for k in range(25)]
            for way, c in ((-1, "muted"), (1, RED)):
                one.anim("line", {"x2": [cx + way * 28 * math.cos(a) for a in turn], "y2": [y - way * 28 * math.sin(a) for a in turn]}, 2.4, loop=True, x1=float(cx), y1=float(y), c=c, w=8)
        one.text(cx, y + (74 if up else 82), does, size=size - 2, c="text", bold=True)
    top, row, high = (182, 126, 114) if up else (218, 112, 98)
    for n, words in enumerate(RULES, 1):
        layer, y = D.layer(), top + row * (n - 1)
        on, tint = n in lit, ORANGE if n in (1, 3) else PURPLE
        layer.rect(4 if up else 20, y, width - (8 if up else 40), high, fill="card", c=tint if on else "border", sw=5 if on else 2, rx=12)
        layer.circle(48 if up else 84, y + high / 2, 26 if up else 30, fill=tint if on else "muted", c=None, w=0)
        layer.text(48 if up else 84, y + high / 2 + 12, n, size=34, c="#FFFFFF", bold=True)
        rows_of = math.ceil(len(words) / (40 if up else 74)) if len(words) > 34 or not up else 1
        lines = min((textwrap.wrap(words, n) for n in range(18, 90) if len(textwrap.wrap(words, n)) == rows_of), key=lambda ls: max(map(len, ls)))
        for k, line in enumerate(lines):
            layer.text(92 if up else 146, y + high / 2 + size * 0.36 + (k - (len(lines) - 1) / 2) * (33 if len(lines) > 2 else 36), line, size=size, c="text" if on else "muted", anchor="start", bold=True)
    out = D.out(says=["the two fields, side by side: an electric field pushes the charges, a magnetic field turns a compass; the equations of Maxwell ARE four rules on these two fields (« ce sont quatre règles sur ces deux champs »)"]
                + [f"rule {n}: « {words} »" + (", in colour: this video shows it" if n in lit else ", in grey: another video") for n, words in enumerate(RULES, 1)],
                must=[(r"\b(?:quatre|4) (?:règles|lois|équations)", "« ce sont quatre règles »"), PUSHES, (r"\bboussole", "what a magnetic field does: « il fait tourner une boussole »")],
                never=[*NEVER, (r"règles[^.?!]{0,30}\bles décri\w+", "the equations ARE the rules: « ce sont quatre règles sur ces deux champs »")])
    return cut(out, state["upto"]) if "upto" in state else out


# ---- MAGNET_COIL
def coil_at(D, cx, cy, half, tall, lamp_y, bulb, turns=5):
    """(behind, front, lamp): the halves of the turns behind and before the magnet, and the lamp above, its wires at both ends of the coil."""
    xs = [cx - half + 2 * half * k / (turns - 1) for k in range(turns)]
    lean = 0.2 * tall

    def turn(layer, way, tint, w):
        for x in xs:
            layer.path([(x + way * lean * math.cos(t), cy + tall * math.sin(t)) for t in [math.pi * (k / 16 - 0.5) for k in range(17)]], c=tint, w=w, draw=False)

    def lamp(layer, lit):
        layer.circle(cx, lamp_y, bulb, fill=LIT if lit else "card", c="ink", w=5)
        for s in (-1, 1):
            layer.line(cx - bulb * 0.68, lamp_y - s * bulb * 0.68, cx + bulb * 0.68, lamp_y + s * bulb * 0.68, c="ink", w=4)

    def behind(layer):
        turn(layer, 1, "muted", 5)
        for s in (-1, 1):
            layer.path([(cx + s * half, cy - tall), (cx + s * half, lamp_y), (cx + s * bulb, lamp_y)], c="ink", w=5, draw=False)
    return behind, (lambda layer: turn(layer, -1, "ink", 7)), lamp


def swing(far, near, n=40):
    """There and back between two places, and how fast it goes, 0 to 1."""
    turn = [2 * math.pi * k / n for k in range(n + 1)]
    return [(far + near) / 2 + (far - near) / 2 * math.cos(t) for t in turn], [abs(math.sin(t)) for t in turn]


def induction(kind, D, up):
    w, h, size = D.width, D.height, 27 if up else 36
    if kind == "move":
        cx, cy, half, tall, lamp_y, bulb = (440, 370, 95, 78, 130, 42) if up else (900, 370, 170, 100, 130, 52)
        long, thick = (200, 48) if up else (340, 66)
        behind, front, lamp = coil_at(D, cx, cy, half, tall, lamp_y, bulb)
        away = 112 if up else 400
        words = lambda layer, a, b, tint: (layer.text(cx + bulb + 26 if up else cx + half + 34, lamp_y - 34 if up else lamp_y + 12, b, size=size, c=tint, anchor="start", bold=True),      # noqa: E731
                                           layer.text(20 if up else 230, 40 if up else lamp_y + 12, a, size=size, c="text", anchor="start", bold=True))
        one = D.layer()
        behind(one)
        lamp(one, False)
        one.text(cx, cy + tall + 44, "bobine de fil", size=size - 3, c="muted", bold=True)
        n0 = len(one.items)
        bar(one, away, cy, long, thick, size)
        words(one, "aimant immobile", "éteinte", "muted")
        for item in one.items[n0:]:
            item["until"] = 1
        front(one)
        two = D.layer()
        xs, fast = swing(away, cx)
        two.anim("circle", {"r": [bulb * (1 + 0.9 * v) for v in fast]}, 2.4, loop=True, cx=float(cx), cy=float(lamp_y), fill=LIT, c=None, w=0, op=0.35)
        lamp(two, True)
        bar(two, 0, cy, long, thick, size, xs=xs, span=2.4, loop=True)
        front(two)
        words(two, "aimant en mouvement", "allumée", ORANGE)
        for item in two.items:
            item["until"] = 2
        three = D.layer()
        lamp(three, False)
        bar(three, cx, cy, long, thick, size)
        front(three)
        words(three, "aimant arrêté", "éteinte", "muted")
        for n, line in enumerate(["le courant naît quand", "le champ de l'aimant change"] if up else ["le courant naît quand le champ de l'aimant change"]):
            if n == 0:
                four = D.layer()
            four.text(w / 2, h - (76 if up else 40) + 38 * n, line, size=size + 2, c=GREEN, bold=True)
        return ["a coil of wire joined to a lamp, no battery; a magnet beside it, at rest: the lamp is off", "the magnet goes in and out of the coil without stopping: the lamp is lit",
                "the magnet stops INSIDE the coil: the lamp goes off, though the magnet is right there", "what counts: the magnet's field has to change in the coil"]
    says = []
    for n, (span, share, name, light, tint) in enumerate(((4.0, 0.3, "lentement", "faible", "muted"), (1.3, 1.0, "vite", "forte", ORANGE))):
        layer = D.layer()
        cx, cy, half, tall, lamp_y, bulb = (440, 170 + 262 * n, 80, 52, 58 + 262 * n, 30) if up else (400 + 740 * n, 330, 120, 78, 130, 42)
        long, thick = (160, 36) if up else (220, 50)
        behind, front, lamp = coil_at(D, cx, cy, half, tall, lamp_y, bulb)
        behind(layer)
        xs, fast = swing(cx - half - long * 0.62, cx)
        layer.anim("circle", {"r": [bulb * (1 + share * v) for v in fast]}, span, loop=True, cx=float(cx), cy=float(lamp_y), fill=LIT, c=None, w=0, op=0.4)
        lamp(layer, False)
        layer.circle(cx, lamp_y, bulb - 3, fill=LIT, c=None, w=0, op=0.3 if n == 0 else 0.95)
        bar(layer, 0, cy, long, thick, 24 if up else 30, xs=xs, span=span, loop=True)
        front(layer)
        if up:
            layer.text(16, lamp_y + 2, f"aimant : {name}", size=size, c="text", anchor="start", bold=True)
            layer.text(cx + bulb + 22, lamp_y - 26, light, size=size, c=tint, anchor="start", bold=True)
        else:
            layer.text(cx, 40, f"aimant : {name}", size=size, c="text", bold=True)
            layer.text(cx + bulb + 40, lamp_y - 24, light, size=size, c=tint, anchor="start", bold=True)
        says.append(f"the magnet goes in and out {'slowly: the lamp is weak' if n == 0 else 'fast, the same magnet and the same coil: the lamp is bright'}")
    law(D.layer(), D, up, ["un champ magnétique qui change", "crée un champ électrique"])
    return says + ["the rule: a magnetic field that changes makes an electric field, which pushes the current in the wire"]


# ---- CAPACITOR_FIELD
def displacement(kind, D, up):
    w, h, size, says = D.width, D.height, 26 if up else 34, []
    if kind == "charge":
        cx, y, half, plate, low, side, dial = (w / 2 + 40, 200, 92, 116, 470, 60, 38) if up else (w / 2 + 80, 220, 160, 150, 520, 200, 50)
        spots = ((side + 78 if up else side + 190, y), (cx, y))

        def needle(layer, spot, before, after, until=None):
            x0, y0 = spots[spot]
            tip = lambda a, way: (x0 + way * (dial - 9) * math.cos(a), y0 - way * (dial - 9) * math.sin(a))      # noqa: E731
            angles = [math.radians(before + (after - before) * k / 12) for k in range(13)]
            for way, tint in ((-1, "muted"), (1, RED)):
                item = layer.anim("line", {"x2": [tip(a, way)[0] for a in angles], "y2": [tip(a, way)[1] for a in angles]}, 1.2, x1=float(x0), y1=float(y0), c=tint, w=9)
                if until:
                    item["until"] = until
        right = w - side if not up else w - 24
        there, back = [(cx - 60, low), (side, low), (side, y), (cx - half, y)], [(cx + half, y), (right, y), (right, low), (cx + 60, low)]
        one = D.layer()
        for pts in (there, back):
            one.path(pts, c="ink", w=5, draw=False)
        for s in (-1, 1):
            one.rect(cx + s * half - 8, y - plate, 16, 2 * plate, fill="ink", c=None, sw=0, rx=0)
        one.rect(cx - 60, low - 30, 120, 60, fill="card", c="ink", sw=4, rx=8)
        one.text(cx, low + 11, "+  pile  −", size=24, c="text", bold=True)
        one.text(cx, y - plate - 26, "du vide entre les plaques", size=size, c="text", bold=True)
        for x0, y0 in spots:
            one.circle(x0, y0, dial, fill="card", c="ink", w=4)
        one.text(spots[0][0], y + dial + 38, "boussole", size=size - 2, c="muted", bold=True)
        needle(one, 0, 0, 0, 1)
        needle(one, 1, 0, 0, 3)
        two = D.layer()
        for pts in (there, back):
            two.path(pts, c=GREEN, w=9, draw=False, flow=60)["until"] = 4
        for s, sign, tint in ((-1, "+", RED), (1, "−", BLUE)):
            for k in range(4):
                two.text(cx + s * (half + 28), y - plate + 34 + k * (2 * plate - 40) / 3, sign, size=34, c=tint, bold=True)
        two.circle(*spots[0], dial, fill="card", c="ink", w=4)
        needle(two, 0, 0, 65, 4)
        two.text(cx, low - 56, "le courant passe dans les fils", size=size, c=GREEN, bold=True)["until"] = 4
        three = D.layer()
        for k, dy in enumerate((-0.8, -0.5, 0.5, 0.8)):
            three.line(cx - half + 14, y + dy * plate, cx + half - 14, y + dy * plate, c=ORANGE, w=6, arrow=True, draw=True)
        three.text(cx, y + plate + 42, "le champ électrique grandit", size=size, c=ORANGE, bold=True)["until"] = 4
        four = D.layer()
        four.circle(*spots[1], dial, fill="card", c=PURPLE, w=6)
        needle(four, 1, 0, 65, 4)
        five = D.layer()
        five.circle(*spots[0], dial, fill="card", c="ink", w=4)
        five.circle(*spots[1], dial, fill="card", c="ink", w=4)
        needle(five, 0, 65, 0)
        needle(five, 1, 65, 0)
        five.text(cx, low - 56, "plaques pleines : plus de courant", size=size, c="text", bold=True)
        five.text(cx, y + plate + 42, "le champ électrique ne change plus", size=size, c=ORANGE, bold=True)
        last = "les boussoles reviennent"
        five.text(cx, h - (70 if up else 60), last, size=size, c=PURPLE, bold=True)
        return ["seen from above: a battery, two metal plates facing each other with nothing between them, two compasses, one on the wire, one between the plates, their needles along the wire", "the current runs in the wires, + and − gather on the plates; the compass on the wire turns: a current makes a magnetic field",
                "no charge crosses the empty space; there, the electric field between the plates grows", "the surprise: the compass BETWEEN the plates turns too, where no current passes",
                "the plates are full: the current stops, the electric field stays but does not change any more, and the two needles come back"]
    names = ("autour du fil", "entre les plaques")
    for n in (0, 1):
        layer = D.layer()
        cx, cy, reach, high = (w / 2, 130 + 232 * n, 200, 74) if up else (w * (0.26 + 0.48 * n), 250, 270, 130)
        layer.text(cx, 34 + 232 * n if up else 44, names[n], size=size + 2, c="text", bold=True)
        ring = [(cx + 0.36 * high * math.cos(t), cy + high * math.sin(t)) for t in [math.pi * (k / 20 - 0.5) for k in range(41)]]
        layer.path(ring[:21], c=PURPLE, w=5, draw=False)
        if n == 0:
            layer.line(cx - reach, cy, cx + reach, cy, c="ink", w=12)
            layer.line(cx + 50, cy, cx + reach - 20, cy, c=GREEN, w=9, arrow=True)
            layer.text(cx + reach * 0.62, cy + 48, "courant", size=size, c=GREEN, bold=True)
        else:
            for s in (-1, 1):
                layer.rect(cx + s * reach * 0.62 - 7, cy - high * 0.8, 14, high * 1.6, fill="ink", c=None, sw=0, rx=0)
                layer.line(cx + s * reach * 0.62, cy, cx + s * reach, cy, c="ink", w=12)
            for dy in (-0.5, 0, 0.5):
                layer.line(cx - reach * 0.55, cy + dy * high, cx + reach * 0.52, cy + dy * high, c=ORANGE, w=6, arrow=True, draw=True)
            layer.text(cx, cy + high + (40 if up else 100), "champ électrique qui change", size=size, c=ORANGE, bold=True)
        layer.path(ring[20:], c=PURPLE, w=7, draw=False, flow=50)
        if not up:
            layer.text(cx, cy + high + 50, "champ magnétique", size=size, c=PURPLE, bold=True)
        elif n == 0:
            layer.text(cx - reach * 0.62, cy + 48, "magnétique", size=size - 1, c=PURPLE, bold=True)
    law(D.layer(), D, up, ["un champ électrique qui change", "crée un champ magnétique"])
    return ["around a wire: the current (green) makes a magnetic field that circles it (purple ring), known before Maxwell", "between the plates: no current, an electric field that changes (orange), and the same purple ring around it: what Maxwell added",
            "the rule: an electric field that changes makes a magnetic field"]


# ---- LIGHT_WAVE
def light(kind, D, up):
    w, h, size = D.width, D.height, 27 if up else 36
    if kind == "chain":
        cy, x0, gap, rx = (250, 60, 64, 74) if up else (270, 150, 132, 150)
        rings = 8 if up else 9
        across, tall = rx, rx * 0.34
        centre = lambda k: x0 + gap * (k + (0.95 if up else 1.0))      # noqa: E731

        def link(layer, k):
            """One link of the chain: an electric loop (upright) or a magnetic one (flat)."""
            a, b, tint = (tall, across, ORANGE) if k % 2 == 0 else (across * 0.78, tall, PURPLE)
            layer.path([(centre(k) + a * math.cos(t), cy + b * math.sin(t)) for t in [2 * math.pi * n / 48 for n in range(49)]], c=tint, w=8)
        one = D.layer()
        t = [2 * math.pi * k / 24 for k in range(25)]
        one.line(x0 - 8 if up else x0 - 40, cy - 90, x0 - 8 if up else x0 - 40, cy + 90, c="muted", w=4, dash=True)
        ball = x0 - 8 if up else x0 - 40
        one.anim("circle", {"cy": [cy - 66 * math.cos(v) for v in t]}, 1.2, loop=True, cx=float(ball), r=22.0, fill=RED, c="ink", w=3)
        one.anim("text", {"y": [cy - 66 * math.cos(v) + 11 for v in t]}, 1.2, loop=True, x=float(ball), s="+", size=32, c="#FFFFFF", anchor="middle", bold=True)
        link(one, 0)
        one.text(16 if up else 40, 44, "champ électrique", size=size, c=ORANGE, anchor="start", bold=True)
        two = D.layer()
        link(two, 1)
        two.text(w - 16 if up else 480, 44, "champ magnétique", size=size, c=PURPLE, anchor="end" if up else "start", bold=True)
        link(D.layer(), 2)
        four = D.layer()
        for k in range(3, rings):
            link(four, k)
        y = cy + across + (60 if up else 50)
        four.line(w * 0.2, y, w * 0.8, y, c=GREEN, w=10, arrow=True, draw=True)
        for n, line in enumerate(["l'onde avance toute seule,", "même dans le vide"] if up else ["l'onde avance toute seule, même dans le vide"]):
            four.text(w / 2, y + 62 + 40 * n, line, size=size + 2, c=GREEN, bold=True)
        return ["a charge shaken up and down: its electric field (orange loop) changes all the time", "this electric field that changes makes a magnetic field (purple loop)", "this magnetic field changes too: it makes an electric field a little further",
                "and so on: each one makes the next, the wave goes on by itself, even in empty space (a picture of the idea: in a real wave the two fields grow and shrink together)"]
    base, amp, span = (175, 105, 2.4) if up else (190, 130, 2.6)
    x0, x1, n = (20, w - 40, 22) if up else (90, w - 110, 40)
    one, turn = D.layer(), [2 * math.pi * k / 24 for k in range(25)]
    one.line(x0, base, x1 + 24, base, c="ink", w=4, arrow=True)
    for k in range(n):
        x = x0 + (x1 - x0) * k / (n - 1)
        phase = 2 * math.pi * (1.5 if up else 2.5) * k / (n - 1)
        wave = [math.sin(phase - t) for t in turn]
        moves = {"x2": [x - 0.42 * amp * v for v in wave], "y2": [base + 0.42 * amp * v for v in wave]}      # E up, B towards us: the wave goes to the right
        one.anim("line", moves, span, loop=True, delay=0, x1=float(x), y1=float(base), c=PURPLE, w=5)
        one.anim("line", {"y2": [base - amp * v for v in wave]}, span, loop=True, delay=0, x1=float(x), x2=float(x), y1=float(base), c=ORANGE, w=5)
    one.text(16 if up else 90, 36, "électrique", size=size, c=ORANGE, anchor="start", bold=True)
    one.text(w - 16 if up else 330, 36, "magnétique", size=size, c=PURPLE, anchor="end" if up else "start", bold=True)
    y = 345 if up else 410
    two = D.layer()
    two.text(w / 2 if up else w * 0.27, y, "électricité : ε₀ = 8,854 × 10⁻¹²", size=size, c=ORANGE, bold=True)
    two.text(w / 2 if up else w * 0.73, y + (48 if up else 0), "magnétisme : μ₀ = 1,257 × 10⁻⁶", size=size, c=PURPLE, bold=True)
    three = D.layer()
    y += 128 if up else 96
    three.text(w / 2, y, "vitesse de l'onde = 1 / √(ε₀ × μ₀)", size=size + (4 if up else 8), c="text", bold=True)
    three.text(w / 2, y + (56 if up else 66), "≈ 300 000 km/s", size=size + 14, c=GREEN, bold=True)
    D.layer().text(w / 2, h - 26 if up else h - 14, "c'est la vitesse de la lumière", size=size + 6, c="text", bold=True)
    return ["the wave: the electric field (orange) goes up and down, the magnetic field (purple) across it, both move on together", "two numbers measured on a table with wires and plates, one for electricity, one for magnetism (names and values shown: the voice only says « deux nombres mesurés en laboratoire »)",
            "Maxwell puts them in his equations: the wave must go at about 300 000 kilometres a second", "it is the speed of light, measured before: light is such a wave"]


# ---- FIELD_BOX
def signs(layer, D, up, parts, words):
    """An equation, each of its signs with what it means under it: parts [(sign, [lines], colour, width share)]."""
    size, note, y = (46, 24, 500) if up else (60, 30, 512)
    x = 0
    for sign, lines, tint, share in parts:
        middle = (x + share / 2) * D.width
        x += share
        layer.text(middle, y, sign, size=size, c=tint, bold=True)
        for n, line in enumerate(lines):
            layer.text(middle, y + 42 + n * (29 if up else 34), line, size=note, c=tint, bold=True)
    layer.text(D.width / 2, D.height - (18 if up else 6), words, size=note + 2, c="text", bold=True)


def counted(layer, x, y, up, out, into, total, step=34):
    """« 8 sortent, 0 entre : 0 » under a box."""
    size = 24 if up else 34
    gone, come = f"{out} {'sort' if out < 2 else 'sortent'}", f"{into} {'entre' if into < 2 else 'entrent'}"
    if up:
        layer.text(x, y, gone, size=size, c=GREEN, bold=True)
        layer.text(x, y + step, come, size=size, c=BLUE, bold=True)
    else:
        layer.text(x - 14, y, gone, size=size, c=GREEN, anchor="end", bold=True)
        layer.text(x + 14, y, come, size=size, c=BLUE, anchor="start", bold=True)
    layer.text(x, y + (2 if up else 1) * step + 6, f"{out} − {into} = {total}", size=size + 4, c="text", bold=True)


def boxes(kind, D, up):
    w, h = D.width, D.height
    def frame(layer, x, y, bw, bh):
        l, t = x - bw / 2, y - bh / 2
        return [layer.rect(l, t, bw, bh, fill="muted", c=None, sw=0, rx=0, op=0.13),
                layer.path([(l, t), (l + bw, t), (l + bw, t + bh), (l, t + bh)], c="ink", w=5, draw=False, dash=True, close=True)]
    dot = lambda layer, x, y, tint: layer.circle(x, y, 7 if up else 10, fill=tint, c=None, w=0)      # noqa: E731
    if kind == "electric":
        cy, half, reach, ball = (135, 58, 98, 20) if up else (170, 90, 150, 32)
        at = [w * f for f in ((0.17, 0.5, 0.83) if up else (0.18, 0.5, 0.82))]
        for n, (sign, tint, out) in enumerate((("+", RED, True), ("−", BLUE, False))):
            layer = D.layer()
            frame(layer, at[n], cy, 2 * half, 2 * half)
            for k in range(8):
                a = math.pi * (k + 0.5) / 4
                ux, uy = math.cos(a), math.sin(a)
                near, far = (at[n] + (ball + 6) * ux, cy + (ball + 6) * uy), (at[n] + reach * ux, cy + reach * uy)
                layer.line(*(near + far if out else far + near), c=ORANGE, w=4, arrow=True)
                edge = half / max(abs(ux), abs(uy))
                dot(layer, at[n] + edge * ux, cy + edge * uy, GREEN if out else BLUE)
                run = [ball + 8 + (reach - ball - 12) * i / 12 for i in range(13)]
                run = run if out else run[::-1]
                layer.anim("circle", {"cx": [at[n] + d * ux for d in run], "cy": [cy + d * uy for d in run]}, 2.0, loop=True, r=5.0 if up else 7.0, fill=ORANGE, c=None)
            layer.circle(at[n], cy, ball, fill=tint, c="ink", w=3)
            layer.text(at[n], cy + ball * 0.42, sign, size=ball * 1.4, c="#FFFFFF", bold=True)
            counted(layer, at[n], cy + reach + 40, up, 8 if out else 0, 0 if out else 8, "+8" if out else "−8", 31 if up else 42)
        three = D.layer()
        frame(three, at[2], cy, 2 * half, 2 * half)
        for dy in (-0.55, 0, 0.55):
            y = cy + dy * half
            three.line(at[2] - reach, y, at[2] + reach, y, c=ORANGE, w=4, arrow=True)
            dot(three, at[2] - half, y, BLUE)
            dot(three, at[2] + half, y, GREEN)
            three.anim("circle", {"cx": [at[2] - reach, at[2] + reach]}, 2.0, loop=True, cy=float(y), r=5.0 if up else 7.0, fill=ORANGE, c=None)
        counted(three, at[2], cy + reach + 40, up, 3, 3, 0, 31 if up else 42)
        three.text(at[2], cy - reach - (4 if up else 0), "boîte vide", size=24 if up else 34, c="muted", bold=True)
        signs(D.layer(), D, up, [("∇·E", ["sortie − entrée,", "par volume"], ORANGE, 0.4), ("=", [], "text", 0.05), ("ρ", ["la charge", "par volume"], RED, 0.28), ("/", [], "text", 0.05), ("ε₀", ["un nombre", "fixe"], "muted", 0.22)],
              "le bilan d'une boîte minuscule, en chaque point")
        return ["a small closed box around a + charge: 8 field lines go out, none comes in, the count is positive (« on compte ce qui sort moins ce qui entre »)", "the same box around a − charge: none goes out, 8 come in, the count is negative",
                "an empty box beside: 3 lines come in, the same 3 go out, the count is zero: no charge inside",
                "the first equation, sign by sign: « nabla point E », the balance of a box made tiny divided by its volume, at each point (« le bilan d'une boîte minuscule, par volume »), equals « rô », the charge per volume there (its density, not the whole charge), divided by « epsilon zéro », a fixed number; the lines counted are a picture of the balance, not its value"]
    x, y, long, thick = (w / 2, 190, 280, 96) if up else (w / 2, 200, 460, 120)
    offs = [thick * f for f in (-0.36, -0.15, 0.15, 0.36)]
    one = D.layer()
    for dx, tint in ((-long / 2, BLUE), (0, RED)):
        one.rect(x + dx, y - thick / 2, long / 2, thick, fill=tint, c=None, sw=0, rx=0)
    # each line closed: out of N, round to S, and back from S to N inside the magnet
    for n, dy in enumerate(offs):
        way, outer = (-1 if dy < 0 else 1), n in (0, 3)
        wide, high = ((74, 74) if outer else (96, 104)) if up else ((110, 82) if outer else (150, 124))
        a, b, top = x + long / 2, x - long / 2, thick / 2 + high - thick * 0.3
        turn = [(a + wide * math.sin(math.pi * i / 16), y + dy + (way * top - dy) * (1 - math.cos(math.pi * i / 16)) / 2) for i in range(17)]
        back = [(2 * x - px, py) for px, py in reversed(turn)]
        loop = turn + [(a + (b - a) * i / 12, y + way * top) for i in range(1, 12)] + back
        one.path(loop, c=PURPLE, w=4, draw=False)
        one.line(b, y + dy, a, y + dy, c="#FFFFFF", w=3)
        one.line(b + long * 0.3, y + dy, b + long * 0.34, y + dy, c="#FFFFFF", w=3, arrow=True)
        one.line(x + 6, y + way * top, x - 6, y + way * top, c=PURPLE, w=4, arrow=True)
        closed = loop + [(b + (a - b) * i / 12, y + dy) for i in range(1, 13)]
        one.anim("circle", {"cx": [px for px, _ in closed], "cy": [py for _, py in closed]}, 4.0, loop=True, r=8.0 if up else 11.0, fill="#FACC15", c="ink", w=2)
    for dx, tint, pole in ((-long * 0.42, BLUE, "S"), (long * 0.42, RED, "N")):
        one.text(x + dx, y + 12, pole, size=30 if up else 36, c="#FFFFFF", bold=True)
    below, size = (390, 26) if up else (400, 34)

    def around(layer, left, right, words, until=None):
        kept = frame(layer, (left + right) / 2, y, right - left, thick + (22 if up else 30))
        for dy in offs:
            kept += [dot(layer, left, y + dy, "#38BDF8"), dot(layer, right, y + dy, GREEN)]
        kept += [layer.text(w / 2, below, words, size=size, c="text", bold=True), layer.text(w / 2, below + (36 if up else 44), "4 sortent, 4 entrent : 4 − 4 = 0", size=size + 2, c=GREEN, bold=True)]
        for item in kept:
            if until:
                item["until"] = until
    side = 24 if up else 36
    around(D.layer(), x - long / 2 - side, x + long / 2 + side, "boîte autour de l'aimant", 2)
    around(D.layer(), x + long * 0.12, x + long / 2 + side, "boîte autour du pôle nord seul")
    last = D.layer()
    signs(last, D, up, [("∇·B", ["sortie − entrée,", "par volume"], PURPLE, 0.45), ("=", [], "text", 0.1), ("0", ["toujours", "zéro"], "text", 0.45)], "en chaque point : aucune ligne ne naît ni ne finit")
    return ["a magnet and its magnetic lines: out of N, back by S, then from S to N inside the magnet: closed loops", "a small closed box around the whole magnet: 4 lines go out, 4 come in, the count is zero",
            "the box around the north pole alone: 4 go out outside, 4 come in through the inside of the magnet: zero again",
            "the second equation, sign by sign: « nabla point B », the balance of a box made tiny divided by its volume, at each point, equals zero, always: no line is born, none ends"]


SHOWN_LAST = 'the rule in words at the last step, no equation (FIELD_BOX explains the first two); initial_state {"kind": "%s"} (optional "upto": how many steps are drawn, from 1)'
PIECES = {
    "MAXWELL_RULES": Piece(WIDE, rules_problem, rules_draw,
                           '{"step": n} the first n layers: 1 the two fields and what each does: the electric one pushes the charges, the magnetic one turns a compass, 2 to 5 the four rules, one sentence each, one a step; '
                           'initial_state {"lit": [1, 2]} ("lit": the rules this video shows, in colour, the others stay grey). To open the first video on Maxwell\'s equations: it says at once what they are; no symbol of mathematics', TALL),
    "FIELD_SOURCES": Piece(WIDE, problem_of("FIELD_SOURCES"), drawn("FIELD_SOURCES", sources),
                           '{"step": n} the first n layers; in this order: kind "charge": 1 a + charge alone, 2 its electric lines leave it and push a small + charge away, 3 a − charge alone: the lines arrive on it, 4 the rule: the electric field comes from the charges; '
                           'kind "magnet": 1 a magnet, its lines go from N to S, 2 cut in two: each half has a N and a S, 3 cut in four: the same, 4 the rule: never a pole alone; ' + SHOWN_LAST % "charge", TALL),
    "FIELD_BOX": Piece(WIDE, problem_of("FIELD_BOX"), drawn("FIELD_BOX", boxes),
                       '{"step": n} the first n layers; in this order: kind "electric": 1 a small closed box around a + charge: 8 lines go out, 0 come in, +8, 2 around a − charge: 0 out, 8 in, −8, 3 an empty box: 3 in, 3 out, 0, 4 the equation, what each sign means written under it; '
                       'kind "magnetic": 1 a magnet and its closed lines, inside it too, 2 the box around the whole magnet: 4 out, 4 in, 0, 3 around the north pole alone: 4 out, 4 in, 0, 4 the equation, sign by sign; initial_state {"kind": "electric"}; each right after the FIELD_SOURCES scene of the same field', TALL),
    "MAGNET_COIL": Piece(WIDE, problem_of("MAGNET_COIL"), drawn("MAGNET_COIL", induction),
                         '{"step": n} the first n layers; in this order: kind "move": 1 a coil joined to a lamp, a magnet at rest beside it: lamp off, 2 the magnet goes in and out: lamp lit, 3 it stops inside the coil: lamp off, 4 what counts: the field changes; '
                         'kind "speed": 1 the magnet moved slowly: weak light, 2 fast: strong light, 3 the rule: a magnetic field that changes makes an electric field; ' + SHOWN_LAST % "move" + '. No battery, no figure; nobody holds the magnet', TALL),
    "CAPACITOR_FIELD": Piece(WIDE, problem_of("CAPACITOR_FIELD"), drawn("CAPACITOR_FIELD", displacement),
                             '{"step": n} the first n layers; in this order: kind "charge": 1 a battery, two plates with empty space between, two compasses, 2 the current runs, + and − gather, the compass on the wire turns, 3 nothing crosses, the electric field between the plates grows, '
                             '4 the compass between the plates turns too, 5 the plates are full: no current, a field that does not change, the needles come back; kind "add": 1 a current makes a magnetic field around the wire, 2 an electric field that changes makes one between the plates, 3 the rule; '
                             + SHOWN_LAST % "charge" + '. A real compass would hardly move there: say « imaginons une boussole »', TALL),
    "LIGHT_WAVE": Piece(WIDE, problem_of("LIGHT_WAVE"), drawn("LIGHT_WAVE", light),
                        '{"step": n} the first n layers; in this order: kind "chain": 1 a charge shaken, its electric field changes, 2 it makes a magnetic field, 3 that one makes an electric field further, 4 the wave goes on by itself, even in empty space; '
                        'kind "wave": 1 the wave moving, electric and magnetic across each other, 2 the two measured numbers, 3 the speed they give: about 300 000 km/s, 4 it is the speed of light; ' + SHOWN_LAST.replace("the equation is only seen, at the last step, after its rule in words; ", "") % "chain", TALL)}
WHAT = {
    "MAXWELL_RULES": "what Maxwell's equations are: the two fields and what each does, then the four rules in one sentence each, the ones this video shows in colour: the first picture of a video that asks what these equations are",
    "FIELD_SOURCES": "where an electric field and a magnetic field come from: lines that leave a + charge and arrive on a − one (kind charge), a magnet cut in two, then in four, that always keeps two poles (kind magnet): the first two equations of Maxwell",
    "FIELD_BOX": "what the signs of the first two equations of Maxwell mean (∇·E = ρ/ε₀, ∇·B = 0, the divergence, Gauss's law): the lines that go out of a small closed box minus those that come in, counted, around a charge (kind electric), around a magnet and one of its poles (kind magnetic)",
    "MAGNET_COIL": "how a magnet lights a lamp without a battery (induction, a dynamo, a generator): it moves in a coil, the lamp is lit, it stops, the lamp is off (kind move); slowly or fast (kind speed): Faraday's law, the third equation of Maxwell",
    "CAPACITOR_FIELD": "what Maxwell added (the displacement current): a capacitor being charged, nothing crosses the empty space, yet a compass turns there while the electric field changes (kind charge), beside a wire (kind add): the fourth equation of Maxwell",
    "LIGHT_WAVE": "why light comes out of Maxwell's equations: each field that changes makes the other, the wave goes on by itself (kind chain), and its speed, worked out from two measured numbers, is the speed of light (kind wave)",
}
