"""
Maths pieces (roadmap §22), worked out exactly: POLYGON (sides, angles, area, perimeter, Pythagoras on a right
triangle), COMPLEX_PLANE (a complex number, its modulus and argument; a product as a rotation, a sum, the
conjugate, the n-th roots), MATRIX (a 2 × 2 matrix bending the plane, its determinant as an area; or a product
worked out cell by cell), VECTOR_FIELD (a linear field, a trajectory in it, its kind from the eigenvalues),
SURFACE_3D (a surface z = f(x, y) in perspective, its level curves, its critical point).
"""

import cmath
import math

from app.pieces.draw import (BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, Plot, fr, matrix_table, number, short_text)


def _fit(points, box):
    """Data -> pixels, the same scale on both axes, centred in box (x0, y0, x1, y1)."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, y0, x1, y1 = box
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-9)
    k = min((x1 - x0) / max(max(xs) - min(xs), 1e-9), (y1 - y0) / max(max(ys) - min(ys), 1e-9), 1e9) if span else 1
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return lambda x, y: ((x0 + x1) / 2 + (x - cx) * k, (y0 + y1) / 2 - (y - cy) * k)


def _arc(P, centre, radius, a0, a1, steps=24):
    """Points of an arc in data coordinates (angles in radians, a0 to a1 counterclockwise), mapped by P."""
    if a1 < a0:
        a1 += 2 * math.pi
    return [P(centre[0] + radius * math.cos(a0 + (a1 - a0) * i / steps), centre[1] + radius * math.sin(a0 + (a1 - a0) * i / steps))
            for i in range(steps + 1)]


# ---- POLYGON
def polygon_vertices(state):
    if state.get("regular"):
        n, side = int(state["regular"]), state.get("side", 1)
        radius = side / (2 * math.sin(math.pi / n))
        return [(radius * math.cos(math.pi / 2 + 2 * math.pi * k / n - math.pi / n),
                 radius * math.sin(math.pi / 2 + 2 * math.pi * k / n - math.pi / n)) for k in range(n)]
    if state.get("angles"):
        a, b = (math.radians(v) for v in state["angles"])
        base = state.get("side", 6)
        x = base * math.tan(b) / (math.tan(a) + math.tan(b))
        return [(0, 0), (base, 0), (x, x * math.tan(a))]
    return [tuple(v) for v in state["vertices"]]


def polygon_numbers(vertices):
    n = len(vertices)
    signed = sum(vertices[i][0] * vertices[(i + 1) % n][1] - vertices[(i + 1) % n][0] * vertices[i][1] for i in range(n)) / 2
    orient = 1 if signed > 0 else -1
    sides = [math.dist(vertices[i], vertices[(i + 1) % n]) for i in range(n)]
    angles = []
    for i in range(n):
        v, prev, nxt = vertices[i], vertices[i - 1], vertices[(i + 1) % n]
        a, b = (prev[0] - v[0], prev[1] - v[1]), (nxt[0] - v[0], nxt[1] - v[1])
        cross, dot = b[0] * a[1] - b[1] * a[0], b[0] * a[0] + b[1] * a[1]
        angles.append(math.degrees(math.atan2(orient * cross, dot)) % 360)
    return {"area": abs(signed), "perimeter": sum(sides), "sides": sides, "angles": angles}


def _crossing(p1, p2, p3, p4):
    d = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return d(p1, p2, p3) * d(p1, p2, p4) < 0 and d(p3, p4, p1) * d(p3, p4, p2) < 0


def polygon_problem(state):
    if state.get("regular") is not None:
        if not (isinstance(state["regular"], int) and 3 <= state["regular"] <= 12):
            return 'POLYGON "regular": the number of sides, 3 to 12'
        if state.get("side") is not None and not (number(state["side"]) and 0 < state["side"] <= 1000):
            return 'POLYGON "side": a length > 0'
    elif state.get("angles") is not None:
        a = state["angles"]
        if not (isinstance(a, list) and len(a) == 2 and all(number(v) and 15 <= v <= 85 for v in a) and sum(a) <= 150):
            return 'POLYGON "angles": a triangle by the two angles at its base, 15 to 85 degrees each ([50, 60]), "side" its base'
    else:
        v = state.get("vertices")
        if not (isinstance(v, list) and 3 <= len(v) <= 8 and all(
                isinstance(p, list) and len(p) == 2 and all(number(c) and abs(c) <= 1000 for c in p) for p in v)):
            return 'POLYGON "vertices": 3 to 8 [x, y] in order around it, or "regular": n with "side"'
        pts = [tuple(p) for p in v]
        n = len(pts)
        if polygon_numbers(pts)["area"] < 1e-6:
            return "POLYGON: its vertices are on one line (no area)"
        for i in range(n):
            for j in range(i + 2, n):
                if (i, j) != (0, n - 1) and _crossing(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]):
                    return "POLYGON: two sides cross: give the vertices in order around it"
    if state.get("only") not in (None, "angles", "sides", "area"):
        return 'POLYGON "only": "angles", "sides" (and the perimeter) or "area"'
    names = state.get("names")
    count = state.get("regular") or (3 if state.get("angles") else len(state.get("vertices") or []))
    if names is not None and not (isinstance(names, list) and len(names) == count and all(short_text(x, 3) for x in names)):
        return 'POLYGON "names": one short name per vertex ("A", "B", "C")'
    if not short_text(state.get("unit"), 6):
        return 'POLYGON "unit": "cm", "m"'
    return None


def polygon_draw(state, width, height):
    vertices = polygon_vertices(state)
    n = len(vertices)
    numbers = polygon_numbers(vertices)
    unit = state.get("unit") or ""
    names = state.get("names") or [chr(65 + i) for i in range(n)]
    P = _fit(vertices, (140, 90, width - 520, height - 90))
    pts = [P(*v) for v in vertices]
    D = Drawing(width, height)
    shape = D.layer()
    shape.path(pts + [pts[0]], c=BLUE, w=6)
    cx, cy = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    for (x, y), name in zip(pts, names):
        d = math.hypot(x - cx, y - cy) or 1
        shape.circle(x, y, 8, fill="ink", c="card", w=2)
        shape.text(x + (x - cx) / d * 34, y + (y - cy) / d * 34 + 10, name, size=30, c="ink", bold=True)
    sides = D.layer()
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        d = math.hypot(mx - cx, my - cy) or 1
        sides.text(mx + (mx - cx) / d * 34, my + (my - cy) / d * 34 + 8, fr(numbers["sides"][i], 3, unit), size=24, c=ORANGE, bold=True)
    angles = D.layer()
    orient = 1 if sum(vertices[i][0] * vertices[(i + 1) % n][1] - vertices[(i + 1) % n][0] * vertices[i][1] for i in range(n)) > 0 else -1
    scale = math.dist(pts[0], pts[1]) / (numbers["sides"][0] or 1)
    radius = min(min(numbers["sides"]) * 0.22, 46 / scale)
    for i, v in enumerate(vertices):
        prev, nxt = vertices[i - 1], vertices[(i + 1) % n]
        a_next, a_prev = math.atan2(nxt[1] - v[1], nxt[0] - v[0]), math.atan2(prev[1] - v[1], prev[0] - v[0])
        a0, a1 = (a_next, a_prev) if orient > 0 else (a_prev, a_next)
        angle = numbers["angles"][i]
        if abs(angle - 90) < 0.05:
            u = (math.cos(a_next) * radius * 0.7, math.sin(a_next) * radius * 0.7)
            w = (math.cos(a_prev) * radius * 0.7, math.sin(a_prev) * radius * 0.7)
            angles.path([P(v[0] + u[0], v[1] + u[1]), P(v[0] + u[0] + w[0], v[1] + u[1] + w[1]), P(v[0] + w[0], v[1] + w[1])], c=GREEN, w=3)
        else:
            angles.path(_arc(P, v, radius, a0, a1), c=GREEN, w=3)
        mid = a0 + ((a1 - a0) % (2 * math.pi)) / 2
        x, y = P(v[0] + 2.1 * radius * math.cos(mid), v[1] + 2.1 * radius * math.sin(mid))
        angles.text(x, y + 8, f"{fr(angle, 3)}°", size=21, c=GREEN, bold=True)
    area = D.layer()
    area.poly(pts, fill=BLUE, op=0.15)
    side_x = width - 470
    unit2 = f" {unit}²" if unit else ""
    lines = [(f"Aire = {fr(numbers['area'], 4)}{unit2}", "text"), (f"Périmètre = {fr(numbers['perimeter'], 4)} {unit}".strip(), "text"),
             (f"Somme des angles = {fr(sum(numbers['angles']), 4)}° = ({n} − 2) × 180°", "muted")]
    right = [i for i, a in enumerate(numbers["angles"]) if abs(a - 90) < 0.05]
    if n == 3 and right:
        i = right[0]
        legs = [numbers["sides"][i - 1], numbers["sides"][i]]
        hyp = numbers["sides"][(i + 1) % 3]
        a, b, c = names[(i - 1) % 3] + names[i], names[i] + names[(i + 1) % 3], names[(i + 1) % 3] + names[(i - 1) % 3]
        lines.append((f"Pythagore : {a}² + {b}² = {c}²", GREEN))
        lines.append((f"{fr(legs[0] ** 2, 4)} + {fr(legs[1] ** 2, 4)} = {fr(hyp ** 2, 4)}", GREEN))
    only = state.get("only")
    if only == "angles":                       # nothing else: the area and Pythagoras beside the angles were sent back three times (2026-12-25)
        D.layers.remove(sides)
        lines = [(" + ".join(f"{fr(a, 3)}°" for a in numbers["angles"]) + f" = {fr(sum(numbers['angles']), 4)}°", GREEN)]
    elif only == "sides":
        D.layers.remove(angles)
        lines = lines[1:2]
    elif only == "area":
        D.layers.remove(angles)
        lines = lines[:1]
    for i, (line, colour) in enumerate(lines):
        area.text(side_x, 150 + 46 * i, line, size=34 if only else 26 if i < 2 else 22, c=colour, anchor="start", bold=i < 2)
    return D.out(**{k: (round(v, 6) if isinstance(v, float) else [round(x, 6) for x in v]) for k, v in numbers.items()})


POLYGON_DOC = ('{"step": n} the first n layers: 1 the polygon and its vertices, 2 its sides\' lengths, 3 its angles (a '
               'square mark on a right angle), 4 its area and perimeter (and Pythagoras on a right triangle), all '
               'worked out; initial_state {"vertices": [[0, 0], [4, 0], [0, 3]] (in order around it), "names": ["A", "B", '
               '"C"], "unit": "cm"}, or {"angles": [50, 60], "side": 6, "unit": "cm"}: a triangle by the two angles at its base, or {"regular": 6, "side": 2, "unit": "cm"}; "only": "angles" (then their sum) | "sides" (then the perimeter) | "area": what the idea is about, nothing else written')


# ---- COMPLEX_PLANE
SUPERSCRIPT = {2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸"}


def cfmt(z, digits=3):
    a, b = z.real, z.imag
    a = 0.0 if abs(a) < 1e-9 else a
    b = 0.0 if abs(b) < 1e-9 else b
    if b == 0:
        return fr(a, digits)
    im = ("" if fr(abs(b), digits) == "1" else fr(abs(b), digits)) + "i"      # 0,99998i (w² for w at 45°) is i, never « 1i »
    if a == 0:
        return ("−" if b < 0 else "") + im
    return f"{fr(a, digits)} {'−' if b < 0 else '+'} {im}"


def complex_numbers(state):
    z = complex(*state["z"])
    op = state.get("operation")
    if op == "multiply":
        w = complex(*state["w"])
        return {"result": [z * w]}
    if op == "add":
        w = complex(*state["w"])
        return {"result": [z + w]}
    if op == "conjugate":
        return {"result": [z.conjugate()]}
    if op == "powers":                 # z, z·w, z·w², ...: multiplying again and again (1, i, -1, -i, 1 for w = i)
        w = complex(*state["w"])
        return {"result": [z * w ** k for k in range(1, state["n"] + 1)]}
    if op == "roots":
        n = state["n"]
        r, a = abs(z) ** (1 / n), cmath.phase(z)
        return {"result": [cmath.rect(r, (a + 2 * math.pi * k) / n) for k in range(n)]}
    return {"result": []}


def complex_problem(state):
    z = state.get("z")
    if not (isinstance(z, list) and len(z) == 2 and all(number(v) and abs(v) <= 50 for v in z)) or z == [0, 0]:
        return 'COMPLEX_PLANE "z": [real part, imaginary part], not 0 (e.g. [3, 2] for 3 + 2i)'
    op = state.get("operation")
    if op not in (None, "multiply", "add", "conjugate", "roots", "powers"):
        return ('COMPLEX_PLANE "operation": "multiply", "add" (with "w"), "conjugate", "roots" (with "n") or "powers" '
                '(with "w" and "n")')
    if op == "powers":
        if not (isinstance(state.get("n"), int) and 2 <= state["n"] <= 8):
            return 'COMPLEX_PLANE "powers" needs "n": 2 to 8 (how many times z is multiplied by w)'
        w = state.get("w")
        if isinstance(w, list) and len(w) == 2 and all(number(v) for v in w) and not 0.5 <= abs(complex(*w)) <= 1.5:
            return 'COMPLEX_PLANE "powers": |w| from 0.5 to 1.5, so that the points stay on the drawing'
    if op in ("multiply", "add", "powers"):
        w = state.get("w")
        if not (isinstance(w, list) and len(w) == 2 and all(number(v) and abs(v) <= 50 for v in w)):
            return f'COMPLEX_PLANE "{op}" needs "w": [real, imaginary] (e.g. [0, 1] for i)'
    if op == "roots" and not (isinstance(state.get("n"), int) and 2 <= state["n"] <= 12):
        return 'COMPLEX_PLANE "roots" needs "n": 2 to 12'
    return None


def complex_draw(state, width, height):
    z = complex(*state["z"])
    op = state.get("operation")
    results = complex_numbers(state)["result"]
    extra = [complex(*state["w"])] if op in ("multiply", "add", "powers") else []
    reach = max([abs(z), 1.2] + [abs(r) for r in results] + [abs(w) for w in extra] + ([abs(z + extra[0])] if op == "add" else [])) * 1.18
    side = height - 140
    box = (90, 60, 90 + side * 1.25, 60 + side)
    plot = Plot(box, (-reach * 1.25, reach * 1.25), (-reach, reach))
    P = plot.P
    D = Drawing(width, height)
    base = D.layer()
    base.line(box[0], plot.Y(0), box[2], plot.Y(0), c="ink", w=3, arrow=True)
    base.line(plot.X(0), box[3], plot.X(0), box[1], c="ink", w=3, arrow=True)
    base.text(box[2], plot.Y(0) + 34, "Re", size=24, c="muted", anchor="end")
    base.text(plot.X(0) + 14, box[1] + 18, "Im", size=24, c="muted", anchor="start")
    base.path(_arc(P, (0, 0), 1, 0, 2 * math.pi - 1e-6, 90), c="muted", w=2, dash=True, draw=False)
    base.text(*P(0.72, -0.86), "|z| = 1", size=18, c="muted")
    side_x = box[2] + 50

    placed = []                    # the tips' labels so far (x0, y0, x1, y1): never two over each other
    arrows = []                    # the arrows so far, as points along them: no label over one

    def vector(layer, c, colour, name, label=True):
        """The arrow to c and its label beside the tip: the first place, of eight around it, that covers no
        earlier label nor the column of text on the right (the maths run of 2026-12-05: z = 1 and z·w = w
        wrote "z·w" over "w", and over "arg z")."""
        layer.line(*P(0, 0), *P(c.real, c.imag), c=colour, w=5, arrow=True, draw=True)
        x, y = P(c.real, c.imag)
        layer.circle(x, y, 7, fill=colour, c="card", w=2)
        (ox, oy) = P(0, 0)
        arrows.extend((ox + (x - ox) * k / 40, oy + (y - oy) * k / 40) for k in range(41))
        if not label:
            return
        text = label if isinstance(label, str) else f"{name} = {cfmt(c)}"
        w, h = len(text) * 24 * 0.56, 26
        candidates = []
        for dy in (-14, 34, -48, 68):
            for right in ((True, False) if c.real >= 0 else (False, True)):
                x0 = x + 14 if right else x - 14 - w
                candidates.append((x0, y + dy - h + 6, right))
        def free(box):
            x0, y0, x1, y1 = box
            return x1 <= side_x - 12 and x0 >= 4 and y0 >= 4 and not any(
                x0 < b[2] and b[0] < x1 and y0 < b[3] and b[1] < y1 for b in placed) and not any(
                x0 - 4 < px < x1 + 4 and y0 - 4 < py < y1 + 4 for px, py in arrows)
        x0, top, right = next(((x0, top, r) for x0, top, r in candidates if free((x0, top, x0 + w, top + h))), candidates[0])
        placed.append((x0, top, x0 + w, top + h))
        layer.text(x0 + (0 if right else w), top + h - 6, text, size=24, c=colour, anchor="start" if right else "end", bold=True)
    first = D.layer()
    vector(first, z, BLUE, "z")
    first.path(_arc(P, (0, 0), reach * 0.18, 0, cmath.phase(z) % (2 * math.pi) or 1e-6), c=BLUE, w=3)
    first.text(side_x, 140, f"z = {cfmt(z)}", size=28, c=BLUE, anchor="start", bold=True)
    first.text(side_x, 182, f"|z| = {fr(abs(z), 4)}", size=24, c="text", anchor="start")
    first.text(side_x, 220, f"arg z = {fr(math.degrees(cmath.phase(z)), 4)}°", size=24, c="text", anchor="start")
    if op == "multiply":
        w, r = extra[0], results[0]
        second = D.layer()
        vector(second, w, ORANGE, "w")
        third = D.layer()
        a0, a1 = cmath.phase(z), cmath.phase(r)
        turn = (a1 - a0) % (2 * math.pi) if cmath.phase(w) >= 0 else -((a0 - a1) % (2 * math.pi))
        arc = [P(abs(z) * 0.55 * math.cos(a0 + turn * i / 30), abs(z) * 0.55 * math.sin(a0 + turn * i / 30)) for i in range(31)]
        third.path(arc, c=PURPLE, w=3, dash=True, arrow=True, draw=False)
        vector(third, r, PURPLE, "z·w", label="z·w = w" if abs(r - w) < 1e-9 else True)
        third.text(side_x, 290, f"w = {cfmt(w)} : |w| = {fr(abs(w), 4)}, arg w = {fr(math.degrees(cmath.phase(w)), 4)}°", size=22, c=ORANGE, anchor="start")
        third.text(side_x, 336, f"z·w = {cfmt(r)}", size=28, c=PURPLE, anchor="start", bold=True)
        third.text(side_x, 376, "Multiplier : tourner de arg w,", size=22, c="text", anchor="start")
        third.text(side_x, 406, "étirer de |w|", size=22, c="text", anchor="start")
    elif op == "add":
        w, r = extra[0], results[0]
        second = D.layer()
        vector(second, w, ORANGE, "w")
        third = D.layer()
        third.line(*P(z.real, z.imag), *P(r.real, r.imag), c=ORANGE, w=2, dash=True)
        third.line(*P(w.real, w.imag), *P(r.real, r.imag), c=BLUE, w=2, dash=True)
        vector(third, r, PURPLE, "z + w")
        third.text(side_x, 300, f"z + w = {cfmt(r)}", size=28, c=PURPLE, anchor="start", bold=True)
        third.text(side_x, 340, "Additionner : mettre les flèches bout à bout", size=22, c="text", anchor="start")
    elif op == "conjugate":
        r = results[0]
        second = D.layer()
        second.line(*P(z.real, z.imag), *P(r.real, r.imag), c="muted", w=2, dash=True)
        vector(second, r, PURPLE, "z̄")
        second.text(side_x, 300, f"z̄ = {cfmt(r)}", size=28, c=PURPLE, anchor="start", bold=True)
        second.text(side_x, 340, "Le conjugué : le symétrique par rapport à l'axe réel", size=22, c="text", anchor="start")
    elif op == "powers":
        w = extra[0]
        rule = D.layer()
        rule.text(side_x, 290, f"w = {cfmt(w)} : |w| = {fr(abs(w), 4)}, arg w = {fr(math.degrees(cmath.phase(w)), 4)}°",
                  size=24, c=ORANGE, anchor="start")
        rule.text(side_x, 328, f"chaque fois : tourner de {fr(math.degrees(cmath.phase(w)), 4)}°", size=24, c="text",
                  anchor="start")
        prev = z
        for k, c in enumerate(results, start=1):
            step = D.layer()
            a0 = cmath.phase(prev)
            turn = cmath.phase(w)
            rad = min(abs(prev), abs(c)) * 0.62
            step.path([P(rad * math.cos(a0 + turn * i / 30), rad * math.sin(a0 + turn * i / 30)) for i in range(31)],
                      c=ORANGE, w=3, dash=True, arrow=True, draw=False)
            back = abs(c - z) < 1e-9
            # beside the tip, the value only, and only up to 4 points: 8 labels of « 0,707 + 0,707i » cover the drawing
            vector(step, c, PURPLE if not back else BLUE, "", label=cfmt(c) if not back and len(results) <= 4 else False)
            step.text(side_x, 380 + 38 * (k - 1), f"z·w{SUPERSCRIPT.get(k, '') if k > 1 else ''} = {cfmt(c)}"
                      + ("  (retour à z)" if back else ""), size=26, c=PURPLE if not back else BLUE, anchor="start",
                      bold=back)
            prev = c
    elif op == "roots":
        n = state["n"]
        second = D.layer()
        pts = [P(c.real, c.imag) for c in results]
        second.path(pts + [pts[0]], c=PURPLE, w=3, draw=True)
        for c in results:
            x, y = P(c.real, c.imag)
            second.circle(x, y, 9, fill=PURPLE, c="card", w=2)
        second.text(side_x, 300, f"Les {n} racines {n}-ièmes de z", size=28, c=PURPLE, anchor="start", bold=True)
        second.text(side_x, 340, f"module {fr(abs(z) ** (1 / n), 4)}, un tour partagé en {n}", size=22, c="text", anchor="start")
        for k, c in enumerate(results[:6]):
            second.text(side_x, 380 + 32 * k, f"z{k} = {cfmt(c)}", size=20, c="muted", anchor="start")
    return D.out(result=[[round(c.real, 6), round(c.imag, 6)] for c in results])


COMPLEX_DOC = ('{"step": n} the first n layers: 1 the plane and the unit circle, 2 z (its modulus and argument), then '
               'with "multiply": 3 w, 4 the product (a rotation by arg w, stretched by |w|); "add": 3 w, 4 the sum '
               '(parallelogram); "conjugate": 3 the conjugate; "roots": 3 the n roots (a regular polygon); "powers": 3 w and '
               'the turn it makes, then one layer per multiplication (z·w, z·w², ... each turned from the last: 1, i, −1, '
               '−i, back to 1 for z = 1, w = i, n = 4), all worked out; initial_state {"z": [3, 2] (3 + 2i), optional '
               '"operation": "multiply" | "add" (with "w": [0, 1]) | "conjugate" | "roots" (with "n": 5) | "powers" (with '
               '"w": [0, 1] and "n": 4, |w| 0.5 to 1.5)}')


# ---- MATRIX
def _matrix(m, rows=None, cols=None):
    return (isinstance(m, list) and 1 <= len(m) <= 3 and all(isinstance(r, list) and 1 <= len(r) <= 3 for r in m)
            and len({len(r) for r in m}) == 1 and all(number(v) and abs(v) <= 1000 for r in m for v in r)
            and (rows is None or len(m) == rows) and (cols is None or len(m[0]) == cols))


def matrix_problem(state):
    mode = state.get("mode", "transform")
    if mode == "transform":
        if not _matrix(state.get("matrix"), 2, 2) or any(abs(v) > 5 for r in state["matrix"] for v in r):
            return 'MATRIX "transform": "matrix" 2 × 2 [[a, b], [c, d]], values from -5 to 5'
        v = state.get("vector")
        if v is not None and not (isinstance(v, list) and len(v) == 2 and all(number(x) and abs(x) <= 4 for x in v)):
            return 'MATRIX "vector": [x, y] (-4 to 4), its image drawn'
        return None
    if mode == "product":
        a, b = state.get("matrix"), state.get("other")
        if not (_matrix(a) and _matrix(b)) or len(a[0]) != len(b):
            return 'MATRIX "product": "matrix" (n × k) and "other" (k × m), at most 3 × 3, the columns of the first = the rows of the second'
        return None
    return 'MATRIX "mode": "transform" (a 2 × 2 matrix bending the plane) or "product"'


def matrix_draw(state, width, height):
    if state.get("mode", "transform") == "product":
        return _product(state, width, height)
    (a, b), (c, d) = state["matrix"]
    det = a * d - b * c
    images = [(a * x + b * y, c * x + d * y) for x, y in ((1, 0), (0, 1), (1, 1)) + ((tuple(state["vector"]),) if state.get("vector") else ())]
    reach = max(3.2, *(abs(v) * 1.15 for p in images for v in p))
    up = width < height * 1.3                              # a phone: the plane, then the numbers under it (it was the wide drawing, shrunk: unreadable)
    side = 340 if up else height - 120
    left, high = (150, 8) if up else (70, 60)
    plot = Plot((left, high, left + side, high + side), (-reach, reach), (-reach, reach))
    P = plot.P
    D = Drawing(width, height)
    base = D.layer()
    grid = int(math.floor(reach))
    for k in range(-grid, grid + 1):
        base.line(*P(k, -reach), *P(k, reach), c="border", w=1)
        base.line(*P(-reach, k), *P(reach, k), c="border", w=1)
    base.line(*P(-reach, 0), *P(reach, 0), c="muted", w=2)
    base.line(*P(0, -reach), *P(0, reach), c="muted", w=2)
    base.line(*P(0, 0), *P(1, 0), c=GREEN, w=5, arrow=True)
    base.line(*P(0, 0), *P(0, 1), c=RED, w=5, arrow=True)
    move = D.layer()
    move.clip = (left, high, side, side)                       # the bent grid stays in the plane's square
    f = lambda x, y: (a * x + b * y, c * x + d * y)
    span = [-grid + i * (2 * grid) / 20 for i in range(21)]
    for k in range(-grid, grid + 1):
        move.morph([P(k, t) for t in span], [P(*f(k, t)) for t in span], c=BLUE, w=2)
        move.morph([P(t, k) for t in span], [P(*f(t, k)) for t in span], c=BLUE, w=2)
    square = [(0, 0), (1, 0), (1, 1), (0, 1)]
    move.morph([P(*q) for q in square], [P(*f(*q)) for q in square], c=ORANGE, w=3, fill=ORANGE, op=0.3, close=True)
    move.morph([P(0, 0), P(1, 0)], [P(0, 0), P(*f(1, 0))], c=GREEN, w=6, arrow=True)
    move.morph([P(0, 0), P(0, 1)], [P(0, 0), P(*f(0, 1))], c=RED, w=6, arrow=True)
    side_x = 40 if up else left + side + 70
    small, big = (25, 28) if up else (23, 25)
    text = D.layer()
    matrix_table(text, side_x + (60 if up else 90), 366 if up else 40, 56 if up else 62, [[a, b], [c, d]], "M", tints=(GREEN, RED))
    text.text(250 if up else side_x, 408 if up else 212, f"i arrive en ({fr(a, 3)} ; {fr(c, 3)}) : la 1re colonne", size=small, c=GREEN, anchor="start")
    text.text(250 if up else side_x, 448 if up else 246, f"j arrive en ({fr(b, 3)} ; {fr(d, 3)}) : la 2e colonne", size=small, c=RED, anchor="start")
    text.text(side_x, 520 if up else 300, f"det M = {fr(a, 3)}×{fr(d, 3)} − {fr(b, 3)}×{fr(c, 3)} = {fr(det, 4)}", size=big, c=ORANGE, anchor="start", bold=True)
    text.text(side_x, 554 if up else 336, ("Les aires sont multipliées par |det| = " + fr(abs(det), 4)) if det else "det = 0 : le plan est écrasé sur une droite",
              size=small, c="text", anchor="start")
    if det < 0:
        text.text(side_x, 586 if up else 368, "det < 0 : l'orientation est retournée", size=small, c="muted", anchor="start")
    out = {"det": det}
    if state.get("vector"):
        x, y = state["vector"]
        fx, fy = f(x, y)
        vec = D.layer()
        vec.line(*P(0, 0), *P(x, y), c="muted", w=4, arrow=True, dash=True)
        vec.line(*P(0, 0), *P(fx, fy), c=PURPLE, w=6, arrow=True, draw=True)
        y0 = 628 if up else 424
        vec.text(side_x, y0, f"on multiplie le point ({fr(x, 3)} ; {fr(y, 3)}) par M :", size=big, c=PURPLE, anchor="start", bold=True)
        signed = lambda v: f"({fr(v, 3)})" if v < 0 else fr(v, 3)      # noqa: E731
        for k, (p, q, r) in enumerate(((a, b, fx), (c, d, fy))):
            vec.text(side_x, y0 + 38 + 34 * k, f"ligne {k + 1} : {signed(p)}×{signed(x)} + {signed(q)}×{signed(y)} = {fr(r, 4)}", size=big, c="text", anchor="start")
        vec.text(side_x, y0 + 112, f"il arrive en ({fr(fx, 4)} ; {fr(fy, 4)})", size=big, c=PURPLE, anchor="start", bold=True)
        out["image"] = [fx, fy]
    return D.out(**out)


def _product(state, width, height):
    A, B = state["matrix"], state["other"]
    n, k, m = len(A), len(B), len(B[0])
    C = [[sum(A[i][t] * B[t][j] for t in range(k)) for j in range(m)] for i in range(n)]
    up = width < height * 1.3
    cell, gap, edge, size = (min(80, 500 // (k + 2 * m)), 50, (640 - 100 - (k + 2 * m) * min(80, 500 // (k + 2 * m))) // 2, 28) if up else (92, 90, 80, 32)
    D = Drawing(width, height)
    base = D.layer()
    top = 110

    def grid(layer, M, x0, colour="text", shown=True):
        rows, cols = len(M), len(M[0])
        h = rows * cell
        y0 = top + (3 * cell - h) / 2
        layer.path([(x0 + 12, y0), (x0, y0), (x0, y0 + h), (x0 + 12, y0 + h)], c="ink", w=3, draw=False)
        layer.path([(x0 + cols * cell - 12, y0), (x0 + cols * cell, y0), (x0 + cols * cell, y0 + h), (x0 + cols * cell - 12, y0 + h)], c="ink", w=3, draw=False)
        if shown:
            for i, row in enumerate(M):
                for j, v in enumerate(row):
                    layer.text(x0 + (j + 0.5) * cell, y0 + (i + 0.5) * cell + 12, fr(v, 4), size=size if len(fr(v, 4)) < 4 else round(size * 0.75), c=colour, bold=True)
        return y0
    xa = edge
    ya = grid(base, A, xa)
    xb = xa + k * cell + gap
    base.text(xb - gap / 2, top + 1.5 * cell + 12, "×", size=40, c="muted")
    yb = grid(base, B, xb)
    xc = xb + m * cell + gap
    base.text(xc - gap / 2, top + 1.5 * cell + 12, "=", size=40, c="muted")
    yc = grid(base, C, xc, shown=False)
    for i in range(n):                      # each cell in turn, gone when the next one comes
        for j in range(m):
            layer = D.layer(fade_after=len(D.layers) + 1, hide=True)
            layer.rect(xa + 4, ya + i * cell + 6, k * cell - 8, cell - 12, fill=BLUE, c=BLUE, sw=2, rx=12, op=0.18)
            layer.rect(xb + j * cell + 6, yb + 4, cell - 12, k * cell - 8, fill=ORANGE, c=ORANGE, sw=2, rx=12, op=0.18)
            layer.text(xc + (j + 0.5) * cell, yc + (i + 0.5) * cell + 12, fr(C[i][j], 4), size=size if len(fr(C[i][j], 4)) < 4 else round(size * 0.75), c=PURPLE, bold=True)
            terms = " + ".join(f"{fr(A[i][t], 3)}×{fr(B[t][j], 3)}" for t in range(k))
            where, sum_ = f"ligne {i + 1} · colonne {j + 1}", f"{terms} = {fr(C[i][j], 4)}"
            for n_, line in enumerate((where, sum_) if up else (f"{where} : {sum_}",)):
                layer.text(width / 2, top + 3 * cell + 90 + 42 * n_, line, size=28, c="text", bold=True)
    keep = D.layer()                        # then the whole product
    for i in range(n):
        for j in range(m):
            keep.text(xc + (j + 0.5) * cell, yc + (i + 0.5) * cell + 12, fr(C[i][j], 4), size=size if len(fr(C[i][j], 4)) < 4 else round(size * 0.75), c=PURPLE, bold=True)
    return D.out(product=C)


MATRIX_DOC = ('{"step": n} the first n layers: "transform": 1 the grid and i, j, 2 every point multiplied by M: the plane bends (the grid, '
              'the unit square, i and j moving to the columns), 3 the matrix and its determinant as the area factor, 4 '
              '(with "vector") one point multiplied by M, row by row, and where it lands; "product": 1 the two matrices, then each cell of the product in turn (its '
              'row and column lit, the sum written out), then the whole product; initial_state {"mode": "transform", '
              '"matrix": [[2, 1], [0, 1]], optional "vector": [1, 2]} or {"mode": "product", "matrix": [[1, 2], [3, 4]], '
              '"other": [[5, 6], [7, 8]]} (all worked out)')


# ---- VECTOR_FIELD: dX/dt = M X
FIELDS = {"rotation": [[0, -1], [1, 0]], "source": [[1, 0], [0, 1]], "sink": [[-1, 0], [0, -1]], "saddle": [[1, 0], [0, -1]],
          "shear": [[0, 1], [0, 0]], "spiral": [[-0.25, -1], [1, -0.25]]}


def field_matrix(state):
    return state.get("matrix") or FIELDS[state.get("field", "rotation")]


def field_kind(m):
    (a, b), (c, d) = m
    tr, det = a + d, a * d - b * c
    disc = tr * tr - 4 * det
    if abs(det) < 1e-12:
        return "dégénéré (det = 0)"
    if det < 0:
        return "col (point selle)"
    if disc < 0:
        return "centre (orbites fermées)" if abs(tr) < 1e-12 else ("foyer stable (spirale vers O)" if tr < 0 else "foyer instable (spirale qui s'éloigne)")
    return "nœud stable" if tr < 0 else "nœud instable"


def vector_field_problem(state):
    if state.get("matrix") is not None:
        if not _matrix(state["matrix"], 2, 2) or any(abs(v) > 5 for r in state["matrix"] for v in r):
            return 'VECTOR_FIELD "matrix": [[a, b], [c, d]] (the field (ax + by, cx + dy)), values -5 to 5'
    elif state.get("field", "rotation") not in FIELDS:
        return f'VECTOR_FIELD "field": one of {list(FIELDS)}, or "matrix": [[a, b], [c, d]]'
    s = state.get("start")
    if s is not None and not (isinstance(s, list) and len(s) == 2 and all(number(v) and abs(v) <= 3 for v in s)):
        return 'VECTOR_FIELD "start": [x, y] (-3 to 3), where a particle starts'
    return None


def vector_field_draw(state, width, height):
    m = field_matrix(state)
    (a, b), (c, d) = m
    F = lambda x, y: (a * x + b * y, c * x + d * y)
    side = height - 110
    reach = 3.2
    plot = Plot((80, 55, 80 + side, 55 + side), (-reach, reach), (-reach, reach))
    P = plot.P
    D = Drawing(width, height)
    base = D.layer()
    base.line(*P(-reach, 0), *P(reach, 0), c="muted", w=2, arrow=True)
    base.line(*P(0, -reach), *P(0, reach), c="muted", w=2, arrow=True)
    arrows = D.layer()
    biggest = max(math.hypot(*F(x, y)) for x in range(-3, 4) for y in range(-3, 4)) or 1
    for i in range(-6, 7):
        for j in range(-6, 7):
            x, y = i * 0.5, j * 0.5
            fx, fy = F(x, y)
            size = math.hypot(fx, fy)
            if size < 1e-9:
                continue
            length = 0.36 * (0.35 + 0.65 * size / biggest)
            t = size / biggest
            colour = f"#{int(59 + 180 * t):02X}{int(130 - 50 * t):02X}{int(246 - 170 * t):02X}"
            arrows.line(*P(x - fx / size * length / 2, y - fy / size * length / 2), *P(x + fx / size * length / 2, y + fy / size * length / 2),
                        c=colour, w=3, arrow=True)
    out = {"kind": field_kind(m)}
    if state.get("start"):
        x, y = state["start"]
        pts, dt = [(x, y)], 0.01
        for _ in range(3000):
            k1 = F(x, y)
            k2 = F(x + dt / 2 * k1[0], y + dt / 2 * k1[1])
            k3 = F(x + dt / 2 * k2[0], y + dt / 2 * k2[1])
            k4 = F(x + dt * k3[0], y + dt * k3[1])
            x += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
            y += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
            if abs(x) > reach or abs(y) > reach:
                break
            pts.append((x, y))
        path = D.layer()
        px = [P(*q) for q in pts[::3]]
        path.circle(*P(*state["start"]), 10, fill=ORANGE, c="card", w=2)
        path.path(px, c=ORANGE, w=5, arrow=True)
    side_x = 80 + side + 70
    text = D.layer()
    text.text(side_x, 120, f"dx/dt = {_lin(a, b)}", size=27, c="text", anchor="start", bold=True)
    text.text(side_x, 160, f"dy/dt = {_lin(c, d)}", size=27, c="text", anchor="start", bold=True)
    tr, det = a + d, a * d - b * c
    text.text(side_x, 220, f"trace = {fr(tr, 3)}, det = {fr(det, 3)}", size=23, c="muted", anchor="start")
    text.text(side_x, 264, f"L'origine : {out['kind']}", size=26, c=ORANGE, anchor="start", bold=True)
    return D.out(**out)


def _lin(a, b):
    terms = []
    for coef, name in ((a, "x"), (b, "y")):
        if abs(coef) < 1e-12:
            continue
        sign = "−" if coef < 0 else "+"
        mag = "" if abs(coef) == 1 else fr(abs(coef), 3)
        terms.append((sign, f"{mag}{name}"))
    if not terms:
        return "0"
    first = ("−" if terms[0][0] == "−" else "") + terms[0][1]
    return " ".join([first] + [f"{s} {t}" for s, t in terms[1:]])


VECTOR_FIELD_DOC = ('{"step": n} the first n layers: 1 the axes, 2 the field\'s arrows (coloured by strength), 3 (with '
                    '"start") a particle\'s path in it, then the system and the kind of the origin worked out from the '
                    'trace and determinant (centre, focus, node, saddle); initial_state {"field": "rotation" | "source" | '
                    '"sink" | "saddle" | "shear" | "spiral"} or {"matrix": [[a, b], [c, d]]} (dx/dt = ax + by, dy/dt = '
                    'cx + dy), optional "start": [2, 0]')


# ---- SURFACE_3D
SURFACES = {"paraboloid": (lambda x, y: x * x + y * y, "z = x² + y²", (0, 0, "minimum")),
            "saddle": (lambda x, y: x * x - y * y, "z = x² − y²", (0, 0, "point selle")),
            "dome": (lambda x, y: -(x * x + y * y), "z = −(x² + y²)", (0, 0, "maximum")),
            "wave": (lambda x, y: math.sin(1.6 * x) * math.cos(1.6 * y), "z = sin(1,6x) cos(1,6y)", None),
            "gaussian": (lambda x, y: math.exp(-(x * x + y * y)), "z = e^(−(x² + y²))", (0, 0, "maximum")),
            "cone": (lambda x, y: math.hypot(x, y), "z = √(x² + y²)", (0, 0, "minimum (pointe)"))}


def surface_problem(state):
    if state.get("surface", "paraboloid") not in SURFACES:
        return f'SURFACE_3D "surface": one of {list(SURFACES)}'
    if state.get("levels") is not None and not (isinstance(state["levels"], bool)):
        return 'SURFACE_3D "levels": true (its level curves under it) or false'
    return None


def surface_draw(state, width, height):
    f, name, critical = SURFACES[state.get("surface", "paraboloid")]
    reach, n = 2.0, 16
    values = [f(reach * (2 * i / n - 1), reach * (2 * j / n - 1)) for i in range(n + 1) for j in range(n + 1)]
    lo, hi = min(values), max(values)
    zk = 1.8 / ((hi - lo) or 1)
    az, el = math.radians(35), math.radians(28)
    scale = min(width - 520, height * 1.2) / 6.2
    cx, cy = (width - 460) / 2 + 40, height * 0.58

    def proj(x, y, z):
        u = x * math.cos(az) - y * math.sin(az)
        v = x * math.sin(az) + y * math.cos(az)
        return cx + scale * u, cy - scale * ((z - lo) * zk * math.cos(el) * 1.6 - 0.9 + v * math.sin(el))
    D = Drawing(width, height)
    axes = D.layer()
    for (x, y, z), label in (((reach * 1.3, 0, lo), "x"), ((0, reach * 1.3, lo), "y")):
        axes.line(*proj(0, 0, lo), *proj(x, y, z), c="muted", w=2, arrow=True)
        px, py = proj(x * 1.08, y * 1.08, z)
        axes.text(px, py + 8, label, size=24, c="muted", bold=True)
    axes.line(*proj(0, 0, lo), *proj(0, 0, lo + (hi - lo) * 1.25), c="muted", w=2, arrow=True)
    px, py = proj(0, 0, lo + (hi - lo) * 1.32)
    axes.text(px, py, "z", size=24, c="muted", bold=True)
    grid = [[reach * (2 * i / n - 1) for i in range(n + 1)]][0]

    def colour(z):
        t = (z - lo) / ((hi - lo) or 1)
        return f"#{int(59 + 180 * t):02X}{int(130 - 30 * t):02X}{int(246 - 190 * t):02X}"
    one, two = D.layer(), D.layer()
    for k, y in enumerate(grid):
        zs = [f(x, y) for x in grid]
        one.path([proj(x, y, z) for x, z in zip(grid, zs)], c=colour(sum(zs) / len(zs)), w=2.5)
    for k, x in enumerate(grid):
        zs = [f(x, y) for y in grid]
        two.path([proj(x, y, z) for y, z in zip(grid, zs)], c=colour(sum(zs) / len(zs)), w=2.5)
    if state.get("levels", True):
        levels = D.layer()
        floor = lo - 0.45 * (hi - lo)                       # the level curves on a floor under the surface
        fine = [reach * (2 * i / 48 - 1) for i in range(49)]
        for c in [lo + (hi - lo) * t for t in (0.15, 0.35, 0.55, 0.75, 0.92)]:
            for i in range(48):
                for j in range(48):
                    seg = _square(fine, i, j, f, c)
                    for (x1, y1), (x2, y2) in seg:
                        levels.line(*proj(x1, y1, floor), *proj(x2, y2, floor), c=colour(c), w=2)
    text = D.layer()
    side_x = width - 420
    text.text(side_x, 140, name, size=30, c="text", anchor="start", bold=True)
    text.text(side_x, 186, "Lignes de niveau : f(x, y) = constante", size=21, c="muted", anchor="start")
    if critical:
        x, y, kind = critical
        px, py = proj(x, y, f(x, y))
        text.circle(px, py, 10, fill=ORANGE, c="card", w=2)
        text.text(side_x, 236, f"En (0 ; 0) : {kind}", size=25, c=ORANGE, anchor="start", bold=True)
        text.text(side_x, 272, "les dérivées partielles s'annulent", size=21, c="muted", anchor="start")
    return D.out(critical=critical[2] if critical else None)


def _square(grid, i, j, f, c):
    """The level-c segments in the grid square (i, j) (marching squares)."""
    x0, x1, y0, y1 = grid[i], grid[i + 1], grid[j], grid[j + 1]
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    vals = [f(x, y) - c for x, y in corners]
    cuts = []
    for k in range(4):
        (xa, ya), (xb, yb), va, vb = corners[k], corners[(k + 1) % 4], vals[k], vals[(k + 1) % 4]
        if (va < 0) != (vb < 0):
            t = va / (va - vb)
            cuts.append((xa + (xb - xa) * t, ya + (yb - ya) * t))
    return [(cuts[0], cuts[1])] if len(cuts) == 2 else [(cuts[0], cuts[1]), (cuts[2], cuts[3])] if len(cuts) == 4 else []


SURFACE_DOC = ('{"step": n} the first n layers: 1 the axes, 2 and 3 the surface\'s mesh (one direction, then the other), '
               '4 its level curves under it, 5 its equation and its critical point; initial_state {"surface": '
               '"paraboloid" | "saddle" | "dome" | "wave" | "gaussian" | "cone", optional "levels": false}')


PIECES = {
    "POLYGON": Piece((1500, 660), polygon_problem, polygon_draw, POLYGON_DOC),
    "COMPLEX_PLANE": Piece((1300, 660), complex_problem, complex_draw, COMPLEX_DOC),
    "MATRIX": Piece((1500, 660), matrix_problem, matrix_draw, MATRIX_DOC, (640, 750)),
    "VECTOR_FIELD": Piece((1400, 660), vector_field_problem, vector_field_draw, VECTOR_FIELD_DOC),
    "SURFACE_3D": Piece((1500, 660), surface_problem, surface_draw, SURFACE_DOC),
}
