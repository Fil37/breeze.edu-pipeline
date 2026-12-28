"""
Physics pieces (roadmap §23), worked out exactly from the brief's figures: FIELD_LINES (the electric field of point
charges, a bar magnet, the magnetic field of currents: lines integrated step by step), OPTICS (a thin lens: the image
by the conjugation formula and the three rays; or refraction by Snell's law, total reflection), GAS (an ideal gas:
P = nRT/V, its molecules moving faster when it warms), PV_CYCLE (a thermodynamic cycle: the work as the area),
INTERFERENCE (two slits: the fringe spacing i = λD/a), DOPPLER (a moving source: the frequencies heard in front and
behind), ATOM_SPECTRUM (the hydrogen atom: its levels, the lines of the Balmer series by Rydberg's formula).
The model each one uses is said on the piece (exact, or the approximation made).
"""

import math

from app.pieces.draw import (BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, Plot, check_numbers, fr, number,
                             short_text)


# ---- FIELD_LINES
FIELD_BOX = (6.2, 3.0)         # scene units each side of the centre
FIELD_SCALE = 112              # px per unit


def _field(state):
    """The field at (x, y): electric (charges, a magnet as two poles) or magnetic (wires, currents out of the screen)."""
    if state.get("wires"):
        wires = [(w["I"], w["x"], w["y"]) for w in state["wires"]]

        def f(x, y):
            bx = by = 0.0
            for current, wx, wy in wires:
                dx, dy = x - wx, y - wy
                d2 = dx * dx + dy * dy + 1e-9
                bx += -current * dy / d2
                by += current * dx / d2
            return bx, by
        return f
    charges = _charges(state)

    def f(x, y):
        ex = ey = 0.0
        for q, cx, cy in charges:
            dx, dy = x - cx, y - cy
            d3 = (dx * dx + dy * dy) ** 1.5 + 1e-9
            ex += q * dx / d3
            ey += q * dy / d3
        return ex, ey
    return f


def _charges(state):
    if state.get("magnet"):
        half = 1.2
        return [(1.0, half, 0.0), (-1.0, -half, 0.0)]     # its poles: N right (field lines leave it), S left
    return [(c["q"], c["x"], c["y"]) for c in state.get("charges") or []]


def _trace(f, x, y, sign, stop, closed=False, ds=0.03, steps=1400):
    points, start = [(x, y)], (x, y)
    for i in range(steps):
        def unit(px, py):
            fx, fy = f(px, py)
            n = math.hypot(fx, fy) or 1e-12
            return sign * fx / n, sign * fy / n
        k1 = unit(x, y)
        k2 = unit(x + ds / 2 * k1[0], y + ds / 2 * k1[1])
        k3 = unit(x + ds / 2 * k2[0], y + ds / 2 * k2[1])
        k4 = unit(x + ds * k3[0], y + ds * k3[1])
        x += ds / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        y += ds / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        points.append((x, y))
        if abs(x) > FIELD_BOX[0] or abs(y) > FIELD_BOX[1] or stop(x, y):
            break
        if closed and i > 30 and math.hypot(x - start[0], y - start[1]) < ds * 1.2:
            points.append(start)
            break
    return points


def field_lines(state):
    """[[(x, y)...]] in scene units, each oriented along the field."""
    f = _field(state)
    if state.get("wires"):
        lines = []
        wires = state["wires"]
        for w in wires:
            others = [o for o in wires if o is not w]
            away = (1.0 if not others or w["x"] >= sum(o["x"] for o in others) / len(others) else -1.0)
            for radius in (0.45, 0.9, 1.5, 2.2):
                lines.append(_trace(f, w["x"] + away * radius, w["y"], 1, lambda x, y: False, closed=True, steps=2600))
        return lines
    charges = _charges(state)
    sources = [c for c in charges if c[0] > 0] or [c for c in charges if c[0] < 0]
    sign = 1 if sources[0][0] > 0 else -1
    near = lambda x, y: any(math.hypot(x - cx, y - cy) < 0.22 for q, cx, cy in charges if (q < 0) == (sign > 0))
    lines = []
    for q, cx, cy in sources:
        n = int(round(8 * min(abs(q), 3))) if not state.get("magnet") else 14
        for k in range(n):
            a = 2 * math.pi * (k + 0.5) / n
            line = _trace(f, cx + 0.2 * math.cos(a), cy + 0.2 * math.sin(a), sign, near)
            if state.get("magnet") and all(abs(x) < 1.25 and abs(y) < 0.3 for x, y in line[:8]):
                continue                                  # leaving into the magnet's body: not drawn
            lines.append(line if sign > 0 else line[::-1])
    if state.get("magnet"):              # the S side: the lines coming in from the left, traced back from it
        q, cx, cy = charges[1]
        for k in range(14):
            a = 2 * math.pi * (k + 0.5) / 14
            if math.cos(a) < -0.2:
                line = _trace(f, cx + 0.2 * math.cos(a), cy + 0.2 * math.sin(a), -1,
                              lambda x, y: math.hypot(x - charges[0][1], y) < 0.22)
                lines.append(line[::-1])
    elif sign > 0:                       # what comes from far away to a − charge: nothing was drawn on its other side, as if the field stopped there (part 1 on Maxwell, 2026-12-27)
        plus = [c for c in charges if c[0] > 0]
        for q, cx, cy in [c for c in charges if c[0] < 0]:
            n = int(round(8 * min(abs(q), 3)))
            for k in range(n):
                a = 2 * math.pi * (k + 0.5) / n
                back = _trace(f, cx + 0.2 * math.cos(a), cy + 0.2 * math.sin(a), -1, lambda x, y: any(math.hypot(x - px, y - py) < 0.22 for _, px, py in plus))
                if len(back) > 2 and all(math.hypot(back[-1][0] - px, back[-1][1] - py) > 0.35 for _, px, py in plus):
                    lines.append(back[::-1])
    return lines


def field_problem(state):
    if state.get("magnet"):
        return None
    if state.get("wires") is not None:
        wires = state["wires"]
        if not (isinstance(wires, list) and 1 <= len(wires) <= 3 and all(
                isinstance(w, dict) and w.get("I") in (1, -1) and number(w.get("x")) and number(w.get("y"))
                and abs(w["x"]) <= 4.5 and abs(w["y"]) <= 2 for w in wires)):
            return 'FIELD_LINES "wires": 1 to 3 {"I": 1 (out of the screen) or -1 (into it), "x": -4.5 to 4.5, "y": -2 to 2}'
        return None
    charges = state.get("charges")
    if not (isinstance(charges, list) and 1 <= len(charges) <= 4 and all(
            isinstance(c, dict) and number(c.get("q")) and c["q"] != 0 and abs(c["q"]) <= 3
            and number(c.get("x")) and number(c.get("y")) and abs(c["x"]) <= 4.5 and abs(c["y"]) <= 2 for c in charges)):
        return ('FIELD_LINES: "charges": 1 to 4 {"q": -3 to 3, not 0, "x": -4.5 to 4.5, "y": -2 to 2}, or "magnet": true, '
                'or "wires": [{"I": 1, "x": 0, "y": 0}]')
    if state.get("probe") is not None and not (isinstance(state["probe"], list) and len(state["probe"]) == 2
                                               and all(number(v) for v in state["probe"])):
        return 'FIELD_LINES "probe": [x, y], a point where the field is drawn'
    return None


def field_draw(state, width, height):
    cx, cy = width / 2, height / 2
    P = lambda x, y: (cx + x * FIELD_SCALE, cy - y * FIELD_SCALE)
    D = Drawing(width, height)
    bodies = D.layer()
    magnetic = bool(state.get("wires"))
    if state.get("magnet"):
        bodies.rect(cx - 1.25 * FIELD_SCALE, cy - 32, 1.25 * FIELD_SCALE, 64, fill=BLUE, c=BLUE, sw=0, rx=8)
        bodies.rect(cx, cy - 32, 1.25 * FIELD_SCALE, 64, fill=RED, c=RED, sw=0, rx=8)
        bodies.text(cx - 0.62 * FIELD_SCALE, cy + 11, "S", size=34, c="#FFFFFF", bold=True)
        bodies.text(cx + 0.62 * FIELD_SCALE, cy + 11, "N", size=34, c="#FFFFFF", bold=True)
    elif magnetic:
        for w in state["wires"]:
            x, y = P(w["x"], w["y"])
            bodies.circle(x, y, 24, fill="card", c="ink", w=4)
            if w["I"] > 0:
                bodies.circle(x, y, 6, fill="ink", c="ink", w=0)
            else:
                bodies.line(x - 12, y - 12, x + 12, y + 12, c="ink", w=4)
                bodies.line(x - 12, y + 12, x + 12, y - 12, c="ink", w=4)
    else:
        for c in state["charges"]:
            x, y = P(c["x"], c["y"])
            colour = RED if c["q"] > 0 else BLUE
            bodies.circle(x, y, 24 + 4 * min(abs(c["q"]), 3), fill=colour, c="card", w=3)
            bodies.text(x, y + 12, "+" if c["q"] > 0 else "−", size=38, c="#FFFFFF", bold=True)
    lines = field_lines(state)
    colour = PURPLE if magnetic or state.get("magnet") else ORANGE
    drawn = D.layer()
    for line in lines:
        pts = [P(x, y) for x, y in line]
        if len(pts) < 3:
            continue
        drawn.path(pts, c=colour, w=3)
        m = len(pts) // 2
        drawn.line(*pts[m - 1], *pts[m + 1], c=colour, w=3, arrow=True)
    flow = D.layer()
    for line in lines:
        pts = [P(x, y) for x, y in line]
        if len(pts) >= 3:
            flow.path(pts, c=colour, w=6, draw=False, flow=45)
    note = D.layer()
    name = ("Champ magnétique d'un courant" if magnetic else "Champ magnétique d'un aimant" if state.get("magnet")
            else "Champ électrique")
    note.rect(8, 4, 900, 92, fill="card", c="border", sw=2, rx=8)      # the lines went through the words
    note.text(24, 40, name, size=32, c="text", anchor="start", bold=True)
    note.text(24, 80, "Les lignes ne se croisent jamais ; serrées = champ intense", size=29, c="muted", anchor="start")
    if state.get("probe") and not magnetic and not state.get("magnet"):
        f = _field(state)
        px, py = state["probe"]
        ex, ey = f(px, py)
        n = math.hypot(ex, ey) or 1
        x, y = P(px, py)
        probe = D.layer()
        probe.circle(x, y, 7, fill="ink", c="ink", w=0)
        probe.line(x, y, x + 90 * ex / n, y - 90 * ey / n, c=GREEN, w=6, arrow=True, draw=True)
        probe.text(x + 100 * ex / n + 10, y - 100 * ey / n, "E", size=30, c=GREEN, anchor="start", bold=True)
    return D.out(lines=len(lines))


FIELD_DOC = ('{"step": n} the first n layers: 1 the charges (or the magnet, or the wires), 2 the field lines drawing '
             'themselves, 3 the field flowing along them, 4 its name, 5 (with "probe") the field at that point; '
             'initial_state {"charges": [{"q": 1, "x": -2, "y": 0}, {"q": -1, "x": 2, "y": 0}]} (x -4.5 to 4.5, '
             'y -2 to 2), or {"magnet": true} (a bar magnet, N on the right), or {"wires": [{"I": 1, "x": 0, "y": 0}]} '
             '(currents out of (1) or into (-1) the screen); optional "probe": [x, y] (the lines are worked out from '
             'Coulomb / Biot-Savart: never draw them with arrows yourself)')


# ---- OPTICS
def optics_numbers(state):
    if state.get("kind") == "refraction":
        n1, n2, a = state["n1"], state["n2"], math.radians(state["angle"])
        s = n1 * math.sin(a) / n2
        critical = math.degrees(math.asin(n2 / n1)) if n2 < n1 else None
        return {"refracted": None if s > 1 else round(math.degrees(math.asin(s)), 3), "critical": critical}
    f = state["focal"] if state.get("kind", "converging") == "converging" else -state["focal"]
    do = state["object"]
    if abs(do - f) < 1e-9:
        return {"image": None, "magnification": None}
    di = 1 / (1 / f - 1 / do)
    return {"image": round(di, 4), "magnification": round(-di / do, 4)}


def optics_problem(state):
    kind = state.get("kind", "converging")
    if kind == "refraction":
        problem = check_numbers(state, {"n1": (1, 4, True), "n2": (1, 4, True), "angle": (0, 89, True)})
        if problem:
            return "OPTICS " + problem
        media = state.get("media")
        if media is not None and not (isinstance(media, list) and len(media) == 2 and all(short_text(m, 16) for m in media)):
            return 'OPTICS "media": two short names ["Air", "Eau"]'
        return None
    if kind not in ("converging", "diverging"):
        return 'OPTICS "kind": "converging", "diverging" (a thin lens) or "refraction"'
    problem = check_numbers(state, {"focal": (0.5, 500, True), "object": (0.5, 2000, True), "height": (0.1, 100, False)})
    if problem:
        return "OPTICS " + problem
    if state["object"] > 12 * state["focal"]:
        return 'OPTICS: "object" at most 12 times "focal" (else the rays cannot be drawn)'
    return None


def optics_draw(state, width, height):
    if state.get("kind") == "refraction":
        return _refraction(state, width, height)
    converging = state.get("kind", "converging") == "converging"
    fabs, do, h = state["focal"], state["object"], state.get("height") or state["focal"] / 4
    f = fabs if converging else -fabs
    numbers = optics_numbers(state)
    di = numbers["image"]
    right = max(2 * fabs, di if di and di > 0 else 0, fabs) * 1.25
    left = max(do, -di if di and di < 0 else 0, fabs) * 1.25
    if di and abs(di) > 4 * max(do, fabs):
        right = max(right, min(abs(di), 4 * max(do, fabs)) * 1.1)
    hi = numbers["magnification"] * h if di is not None else None
    tall = max(h, abs(hi) if hi is not None and abs(hi) < 6 * h else h) * 1.3
    plot = Plot((40, 40, width - 40, height - 190), (-left, right), (-tall, tall))   # room under it for 4 lines
    X, Y = plot.X, plot.Y
    D = Drawing(width, height)
    base = D.layer()
    base.line(20, Y(0), width - 20, Y(0), c="muted", w=2)
    top, bottom = Y(tall * 0.92), Y(-tall * 0.92)
    base.line(X(0), top, X(0), bottom, c=BLUE, w=6, arrow=True)
    base.line(X(0), bottom, X(0), top, c=BLUE, w=6, arrow=True)
    if not converging:                                   # a diverging lens: the heads drawn the other way
        base.items[-2:] = []
        base.line(X(0), top, X(0), bottom, c=BLUE, w=6)
        for y, d in ((top, 1), (bottom, -1)):
            base.line(X(0), y, X(0) - 14, y - 16 * d, c=BLUE, w=5)
            base.line(X(0), y, X(0) + 14, y - 16 * d, c=BLUE, w=5)
    for x, name in ((-fabs, "F"), (fabs, "F'")):
        if not converging:
            name = "F'" if name == "F" else "F"
        base.line(X(x), Y(0) - 10, X(x), Y(0) + 10, c="ink", w=3)
        base.text(X(x), Y(0) + 40, name, size=26, c="ink", bold=True)
    base.text(X(0) + 12, Y(0) + 40, "O", size=24, c="muted", anchor="start")
    obj = D.layer()
    obj.line(X(-do), Y(0), X(-do), Y(h), c=GREEN, w=6, arrow=True)
    obj.text(X(-do), Y(h) - 16, "Objet", size=24, c=GREEN, bold=True)
    tip = (-do, h)
    x_end = right * 0.98

    def ray(at_lens, slope, colour):
        """From the tip to the lens at height at_lens, then on at `slope` (cm per cm); a virtual image: traced back, dashed."""
        layer = D.layer()
        layer.path([plot.P(*tip), plot.P(0, at_lens)], c=colour, w=4)
        stop = x_end
        if abs(at_lens + slope * stop) > tall:                     # it leaves the frame first: stopped at its edge
            stop = (math.copysign(tall, slope) - at_lens) / slope
        layer.path([plot.P(0, at_lens), plot.P(stop, at_lens + slope * stop)], c=colour, w=4, arrow=True)
        if di is not None and di < 0:
            back = di * 1.08
            layer.path([plot.P(0, at_lens), plot.P(back, at_lens + slope * back)], c=colour, w=2, dash=True, draw=False)
    # f signed (diverging < 0): the same three rays for both lenses
    ray(h, -h / f, ORANGE)                     # parallel to the axis, then through F' (or as if from it)
    ray(0, -h / do, PURPLE)                    # through the centre: straight on
    if abs(do - f) > 1e-9:
        ray(-h * f / (do - f), 0, RED)         # aimed at F (object side for a converging lens), then parallel
    image = D.layer()
    lines = [f"f' = {fr(f, 3)} cm, OA = {fr(-do, 3)} cm"]
    if di is None:
        lines.append("Objet au foyer : image à l'infini")
    else:
        real = di > 0
        image.line(X(di), Y(0), X(di), Y(hi), c=BLUE if real else "muted", w=6, arrow=True, dash=not real)
        image.text(X(di), Y(hi) + (34 if hi < 0 else -16), "Image", size=24, c=BLUE if real else "muted", bold=True)
        m = numbers["magnification"]
        lines.append(f"1/OA' − 1/OA = 1/f'  →  OA' = {fr(di, 3)} cm")
        lines.append(f"γ = {fr(m, 3)} : image {'réelle' if real else 'virtuelle'}, {'renversée' if m < 0 else 'droite'}, "
                     f"{'agrandie' if abs(m) > 1 else 'réduite'}")
        if converging and not real:          # a loupe: its power against the eye at 25 cm (the physics run of 2026-12-05
            lines.insert(1, f"Loupe : grossissement commercial G = 25 cm / f' = {fr(25 / fabs, 3)}")   # showed f' and a 3× apart)
        numbers["power"] = round(25 / fabs, 4) if converging else None
    for i, line in enumerate(lines):
        image.text(width / 2, height - 26 - 36 * (len(lines) - i), line, size=24, c="text", bold=i == len(lines) - 1)
    return D.out(**numbers)


def _refraction(state, width, height):
    n1, n2, a1 = state["n1"], state["n2"], state["angle"]
    numbers = optics_numbers(state)
    media = state.get("media") or ["Milieu 1", "Milieu 2"]
    cx, cy, L = width / 2 - 120, height / 2, 300
    D = Drawing(width, height)
    base = D.layer()
    base.rect(40, cy, width - 80, height / 2 - 30, fill="#1C9AD6", c="#1C9AD6", sw=0, rx=0, op=0.12)
    base.line(40, cy, width - 40, cy, c="ink", w=3)
    base.line(cx, cy - L, cx, cy + L * 0.9, c="muted", w=2, dash=True)
    base.text(60, cy - 24, f"{media[0]} (n₁ = {fr(n1, 3)})", size=24, c="text", anchor="start", bold=True)
    base.text(60, cy + 44, f"{media[1]} (n₂ = {fr(n2, 3)})", size=24, c="text", anchor="start", bold=True)
    rad = math.radians(a1)
    inc = D.layer()
    sx, sy = cx - L * math.sin(rad), cy - L * math.cos(rad)
    inc.path([(sx, sy), (cx, cy)], c=ORANGE, w=6, arrow=True)
    inc.text(cx - 70 * math.sin(rad / 2) - 6, cy - 100, f"{fr(a1, 3)}°", size=24, c=ORANGE, anchor="end", bold=True)
    a2 = numbers["refracted"]
    out = D.layer()
    reflected = D.layer()
    rx, ry = cx + L * math.sin(rad), cy - L * math.cos(rad)
    total = a2 is None
    reflected.path([(cx, cy), (rx, ry)], c=ORANGE, w=6 if total else 3, arrow=True)
    if total:
        out.text(cx + 40, cy + 120, "Pas de rayon réfracté", size=24, c=RED, anchor="start", bold=True)
        reflected.text(width - 60, 60, f"Réflexion totale : {fr(a1, 3)}° > {fr(numbers['critical'], 3)}°", size=26, c=RED, anchor="end", bold=True)
    else:
        r2 = math.radians(a2)
        out.path([(cx, cy), (cx + L * math.sin(r2), cy + L * math.cos(r2))], c=GREEN, w=6, arrow=True)
        out.text(cx + 70 * math.sin(r2 / 2) + 10, cy + 110, f"{fr(a2, 3)}°", size=24, c=GREEN, anchor="start", bold=True)
    law = D.layer()
    law.text(width - 60, height - 110, "n₁ sin θ₁ = n₂ sin θ₂", size=28, c="text", anchor="end", bold=True)
    law.text(width - 60, height - 70, f"{fr(n1, 3)} × sin {fr(a1, 3)}° = {fr(n1 * math.sin(rad), 3)}", size=22, c="muted", anchor="end")
    if numbers["critical"] is not None and not total:
        law.text(width - 60, height - 34, f"Angle limite : {fr(numbers['critical'], 3)}°", size=22, c="muted", anchor="end")
    return D.out(**numbers)


OPTICS_DOC = ('{"step": n} the first n layers: a lens: 1 the axis, the lens, F and F\', 2 the object, 3 the ray parallel '
              'to the axis, 4 the ray through the centre, 5 the ray through F, 6 the image and its position worked out '
              '(conjugation formula, magnification; a loupe: its power G = 25 cm / f\', so give the focal length '
              'that matches the loupe the narration names: a 3× loupe has f\' ≈ 8.3 cm); refraction: 1 the two media and the normal, 2 the incident ray, 3 '
              'the refracted ray (Snell) or none, 4 the reflected ray (total reflection when it is), 5 the law; '
              'initial_state {"kind": "converging" or "diverging", "focal": 10 (cm), "object": 25 (cm from the lens), '
              '"height": 3 (cm)} or {"kind": "refraction", "n1": 1.0, "n2": 1.33, "angle": 40 (° from the normal), '
              '"media": ["Air", "Eau"]}')


# ---- GAS: an ideal gas in a cylinder
R_GAS = 8.314


def gas_pressure(n, t, v_litres):
    return n * R_GAS * t / (v_litres / 1000) / 1000           # kPa


def gas_problem(state):
    problem = check_numbers(state, {"n": (0.001, 100, True), "temperature": (1, 5000, True), "volume": (0.01, 10000, True)})
    if problem:
        return "GAS " + problem
    change = state.get("change")
    if change is not None:
        if not (isinstance(change, dict) and set(change) <= {"temperature", "volume"} and change):
            return 'GAS "change": {"temperature": K} and/or {"volume": L}'
        problem = check_numbers(change, {"temperature": (1, 5000, False), "volume": (0.01, 10000, False)})
        if problem:
            return 'GAS "change" ' + problem
    return None


def gas_draw(state, width, height):
    n, t, v = state["n"], state["temperature"], state["volume"]
    change = state.get("change") or {}
    t2, v2 = change.get("temperature", t), change.get("volume", v)
    p1, p2 = gas_pressure(n, t, v), gas_pressure(n, t2, v2)
    vmax = max(v, v2)
    D = Drawing(width, height)
    frame = D.layer()
    x0, y0, full, h = 80, 110, width - 620, height - 230
    frame.line(x0, y0, x0 + full + 40, y0, c="ink", w=6)
    frame.line(x0, y0 + h, x0 + full + 40, y0 + h, c="ink", w=6)
    frame.line(x0, y0, x0, y0 + h, c="ink", w=6)
    frame.text(x0, y0 - 24, "P = nRT / V", size=28, c="text", anchor="start", bold=True)

    def state_layer(temp, vol, pressure, seed, fade_after=None):
        layer = D.layer(fade_after=fade_after, hide=True)
        w = full * vol / vmax
        hot = min(1, max(0, (temp - 200) / 800))
        colour = f"#{int(59 + 180 * hot):02X}{int(130 - 60 * hot):02X}{int(246 - 180 * hot):02X}"
        layer.particles((x0 + 4, y0 + 4, w - 8, h - 8), n=36, speed=70 * math.sqrt(temp / 300), radius=8, c=colour, seed=seed)
        layer.rect(x0 + w, y0 + 6, 26, h - 12, fill="muted", c="ink", sw=2, rx=4)
        layer.rect(x0 + w + 26, y0 + h / 2 - 8, full + 60 - w - 26, 16, fill="muted", c="ink", sw=0, rx=4)
        tx = x0 + full + 110
        layer.text(tx, y0 + 40, f"n = {fr(n, 3)} mol", size=26, c="text", anchor="start")
        layer.text(tx, y0 + 90, f"T = {fr(temp, 4)} K", size=26, c=RED, anchor="start", bold=True)
        layer.text(tx, y0 + 140, f"V = {fr(vol, 3)} L", size=26, c=BLUE, anchor="start", bold=True)
        layer.text(tx, y0 + 200, f"P = {fr(pressure, 3)} kPa", size=32, c="text", anchor="start", bold=True)
        return layer
    state_layer(t, v, p1, 3)
    if change:
        D.layers[1].fade_after = 2
        state_layer(t2, v2, p2, 5)
        note = D.layer()
        ratio = p2 / p1
        why = []
        if t2 != t:
            why.append(f"T × {fr(t2 / t, 3)}")
        if v2 != v:
            why.append(f"V × {fr(v2 / v, 3)}")
        note.text(x0 + full + 110, y0 + 260, f"{', '.join(why)} → P × {fr(ratio, 3)}", size=26, c="accent", anchor="start", bold=True)
        note.text(x0 + full + 110, y0 + 300, "Plus chaud : les molécules vont plus vite" if t2 > t else
                  "Plus froid : les molécules ralentissent" if t2 < t else
                  "Moins de place : plus de chocs sur les parois" if v2 < v else "Plus de place : moins de chocs",
                  size=21, c="muted", anchor="start")
    return D.out(pressure=round(p1, 4), pressure_after=round(p2, 4))


GAS_DOC = ('{"step": n} the first n layers: 1 the cylinder and the law, 2 the gas (its molecules moving, faster when hot) '
           'and P worked out, then with "change": 3 the new state (the piston moved, the molecules\' speed), 4 how P '
           'changed and why; initial_state {"n": 1 (mol), "temperature": 300 (K), "volume": 24 (L), optional "change": '
           '{"temperature": 600} or {"volume": 12}} (an ideal gas: PV = nRT)')


# ---- PV_CYCLE
TRANSFORMS = ("isobar", "isochore", "isotherm", "adiabat", "straight")


def _segment(a, b, kind, gamma, samples=60):
    (v1, p1), (v2, p2) = a, b
    if kind in ("isotherm", "adiabat") and v1 != v2:
        k = gamma if kind == "adiabat" else 1
        c = p1 * v1 ** k
        return [(v, c / v ** k) for v in (v1 + (v2 - v1) * i / (samples - 1) for i in range(samples))]
    return [(v1 + (v2 - v1) * i / (samples - 1), p1 + (p2 - p1) * i / (samples - 1)) for i in range(samples)]


def cycle_work(state):
    """The work done by the gas over the cycle, kPa·L = J (> 0: a motor, clockwise in the (V, P) diagram)."""
    points, kinds, gamma = state["points"], _kinds(state), state.get("gamma", 1.4)
    work = 0.0
    for i, kind in enumerate(kinds):
        path = _segment(points[i], points[(i + 1) % len(points)], kind, gamma, 400)
        work += sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(path, path[1:]))
    return work


def _kinds(state):
    return state.get("transforms") or ["straight"] * len(state["points"])


def cycle_problem(state):
    pts = state.get("points")
    if not (isinstance(pts, list) and 3 <= len(pts) <= 6 and all(
            isinstance(p, list) and len(p) == 2 and all(number(v) and v > 0 for v in p) for p in pts)):
        return 'PV_CYCLE "points": 3 to 6 [V (L), P (kPa)], both > 0'
    kinds = _kinds(state)
    if not (isinstance(kinds, list) and len(kinds) == len(pts) and all(k in TRANSFORMS for k in kinds)):
        return f'PV_CYCLE "transforms": one per side (from each point to the next, the last back to the first), from {list(TRANSFORMS)}'
    gamma = state.get("gamma", 1.4)
    if not (number(gamma) and 1 < gamma <= 1.7):
        return 'PV_CYCLE "gamma": 1.4 (air) or 1.67 (a monatomic gas)'
    for i, kind in enumerate(kinds):
        (v1, p1), (v2, p2) = pts[i], pts[(i + 1) % len(pts)]
        bad = {"isobar": abs(p1 - p2) > 0.01 * p1, "isochore": abs(v1 - v2) > 0.01 * v1,
               "isotherm": abs(p1 * v1 - p2 * v2) > 0.03 * p1 * v1,
               "adiabat": abs(p1 * v1 ** gamma - p2 * v2 ** gamma) > 0.03 * p1 * v1 ** gamma}.get(kind)
        if bad:
            return (f'PV_CYCLE: side {i + 1} ({pts[i]} → {pts[(i + 1) % len(pts)]}) is not an {kind} '
                    f'(isobar: same P; isochore: same V; isotherm: same P·V; adiabat: same P·V^γ)')
    return None


def cycle_draw(state, width, height):
    points, kinds, gamma = state["points"], _kinds(state), state.get("gamma", 1.4)
    vmax = max(v for v, _ in points) * 1.2
    pmax = max(p for _, p in points) * 1.2
    plot = Plot((120, 70, width - 380, height - 100), (0, vmax), (0, pmax))
    D = Drawing(width, height)
    base = D.layer()
    plot.axes(base, "V (L)", "P (kPa)")
    names = "ABCDEF"
    for i, (v, p) in enumerate(points):
        x, y = plot.P(v, p)
        base.circle(x, y, 9, fill="ink", c="card", w=2)
        base.text(x + 14, y - 14, names[i], size=26, c="ink", anchor="start", bold=True)
    french = {"isobar": "isobare", "isochore": "isochore", "isotherm": "isotherme", "adiabat": "adiabatique", "straight": ""}
    for i, kind in enumerate(kinds):
        a, b = points[i], points[(i + 1) % len(points)]
        path = [plot.P(v, p) for v, p in _segment(a, b, kind, gamma)]
        layer = D.layer()
        colour = (BLUE, RED, ORANGE, GREEN, PURPLE, "#06B6D4")[i % 6]
        layer.path(path, c=colour, w=6)
        m = len(path) // 2
        layer.line(*path[m - 1], *path[m + 1], c=colour, w=6, arrow=True)
        if french[kind]:
            layer.text(width - 350, 110 + 38 * i, f"{names[i]} → {names[(i + 1) % len(points)]} : {french[kind]}", size=22, c=colour, anchor="start", bold=True)
    work = cycle_work(state)
    area = D.layer()
    outline = [plot.P(v, p) for i, kind in enumerate(kinds) for v, p in _segment(points[i], points[(i + 1) % len(points)], kind, gamma)]
    area.poly(outline, fill="accent", op=0.18)
    y = 110 + 38 * len(kinds) + 30
    area.text(width - 350, y, f"W = {fr(abs(work), 3)} J par cycle", size=26, c="text", anchor="start", bold=True)
    area.text(width - 350, y + 38, "Cycle moteur (sens horaire)" if work > 0 else "Cycle récepteur (sens trigonométrique)",
              size=22, c="muted", anchor="start")
    area.text(width - 350, y + 72, "|W| = aire du cycle", size=22, c="muted", anchor="start")
    return D.out(work=round(work, 3))


CYCLE_DOC = ('{"step": n} the first n layers: 1 the axes and the points A, B, C..., then each side of the cycle in turn '
             '(its transformation named), then the area and the work per cycle worked out; initial_state {"points": '
             '[[V (L), P (kPa)], ...] 3 to 6, "transforms": ["isobar", "isochore", "isotherm", "adiabat" or "straight"] '
             '(one per side, the last back to the first; each checked), optional "gamma": 1.4}')


# ---- INTERFERENCE
def wavelength_colour(nm):
    """A visible wavelength as a colour (approximate, after Bruton); grey outside 380-750 nm."""
    if nm < 380 or nm > 750:
        return "#94A3B8"
    if nm < 440:
        r, g, b = (440 - nm) / 60, 0, 1
    elif nm < 490:
        r, g, b = 0, (nm - 440) / 50, 1
    elif nm < 510:
        r, g, b = 0, 1, (510 - nm) / 20
    elif nm < 580:
        r, g, b = (nm - 510) / 70, 1, 0
    elif nm < 645:
        r, g, b = 1, (645 - nm) / 65, 0
    else:
        r, g, b = 1, 0, 0
    k = 0.3 + 0.7 * (nm - 380) / 40 if nm < 420 else 0.3 + 0.7 * (750 - nm) / 50 if nm > 700 else 1
    return "#" + "".join(f"{int(255 * (c * k) ** 0.8):02X}" for c in (r, g, b))


def interference_problem(state):
    problem = check_numbers(state, {"wavelength": (100, 2000, True), "slits": (0.01, 10, True), "distance": (0.1, 20, True)})
    return "INTERFERENCE " + problem if problem else None


def interference_draw(state, width, height):
    lam, a, dist = state["wavelength"], state["slits"], state["distance"]
    i_mm = lam * 1e-9 * dist / (a * 1e-3) * 1e3
    colour = wavelength_colour(lam)
    D = Drawing(width, height)
    cy, wall, screen = height / 2 - 20, 160, width - 420
    src = D.layer()
    src.rect(wall - 10, 40, 20, cy - 60, fill="ink", c="ink", sw=0, rx=2)
    src.rect(wall - 10, cy - 10, 20, 20, fill="ink", c="ink", sw=0, rx=2)
    src.rect(wall - 10, cy + 30, 20, height - 120 - (cy + 30), fill="ink", c="ink", sw=0, rx=2)
    sources = [(wall + 10, cy - 20), (wall + 10, cy + 20)]
    src.rings(sources, speed=90, spacing=42, c=colour, reach=screen - wall, clip=(wall + 10, 30, screen - wall - 10, height - 140))
    src.text(wall, height - 70, f"Deux fentes, a = {fr(a, 3)} mm", size=22, c="muted")
    fringes = D.layer()
    spacing = 64
    top, bottom = 50, height - 140
    y = top
    while y < bottom:
        k = math.cos(math.pi * (y - cy) / spacing) ** 2
        fringes.rect(screen, y, 46, 4, fill=colour, c=colour, sw=0, rx=0, op=round(k, 2))
        y += 4
    fringes.line(screen + 60, top, screen + 60, bottom, c="ink", w=3)
    fringes.text(screen + 23, height - 110, "Écran", size=22, c="muted")
    curve = D.layer()
    pts = [(screen + 70 + 110 * math.cos(math.pi * (y - cy) / spacing) ** 2, y) for y in range(top, bottom, 3)]
    curve.path(pts, c=colour, w=4)
    note = D.layer()
    y1, y2 = cy, cy + spacing
    note.line(screen + 210, y1, screen + 210, y2, c="accent", w=4)
    note.line(screen + 200, y1, screen + 220, y1, c="accent", w=4)
    note.line(screen + 200, y2, screen + 220, y2, c="accent", w=4)
    note.text(screen + 232, (y1 + y2) / 2 + 9, f"i = {fr(i_mm, 3)} mm", size=26, c="accent", anchor="start", bold=True)
    note.text(width - 30, height - 80, "i = λ D / a", size=28, c="text", anchor="end", bold=True)
    note.text(width - 30, height - 42, f"{fr(lam, 3)} nm × {fr(dist, 3)} m ÷ {fr(a, 3)} mm", size=21, c="muted", anchor="end")
    return D.out(fringe=round(i_mm, 6))


INTERFERENCE_DOC = ('{"step": n} the first n layers: 1 the two slits and their waves (spreading, overlapping), 2 the '
                    'fringes on the screen, 3 the light\'s intensity, 4 the fringe spacing worked out (i = λD/a); '
                    'initial_state {"wavelength": 600 (nm), "slits": 0.2 (mm apart), "distance": 2 (m to the screen)} '
                    '(the waves drawn wider than life: the spacing given is the real one)')


# ---- DOPPLER
def doppler_numbers(state):
    f, v, c = state["frequency"], state["speed"], state.get("sound", 340)
    return {"front": round(f * c / (c - v), 3), "behind": round(f * c / (c + v), 3)}


def doppler_problem(state):
    problem = check_numbers(state, {"frequency": (1, 1e6, True), "speed": (0, 300, True), "sound": (100, 2000, False)})
    if problem:
        return "DOPPLER " + problem
    if not 100 <= state["frequency"] <= 10000:         # « 2 Hz », the « pulses » the plan counted: nobody hears it (trial « sirene », 2026-12-26)
        return 'DOPPLER "frequency": a note that is heard, 100 to 10 000 Hz (a siren: 440)'
    if state["speed"] >= 0.8 * state.get("sound", 340):
        return 'DOPPLER "speed" below 0.8 × the speed of sound (else a shock wave, not drawn)'
    if not short_text(state.get("source"), 24):
        return 'DOPPLER "source": a short name ("L\'ambulance")'
    return None


def doppler_draw(state, width, height):
    numbers = doppler_numbers(state)
    f, v, c = state["frequency"], state["speed"], state.get("sound", 340)
    D = Drawing(width, height)
    cy = height / 2 - 30
    speed = 110
    rings = D.layer()
    rings.rings([(width * 0.36, cy)], speed=speed, spacing=55, c=BLUE, move=speed * v / c, reach=width * 0.42,
                clip=(40, 30, width - 80, height - 150))
    if v:
        rings.text(width / 2 - 20, 26, f"{state.get('source') or 'La source'} avance à {fr(v, 3)} m/s", size=24, c="text", anchor="end", bold=True)
        rings.line(width / 2, 18, width / 2 + 110, 18, c="ink", w=4, arrow=True)
    else:                                       # « l'ambulance est arrêtée », refused, came back at 0,1 m/s (trial of 2026-12-26)
        rings.text(width / 2, 26, f"{state.get('source') or 'La source'} : vitesse 0", size=24, c="text", bold=True)
        rings.circle(width * 0.36, cy, 14, fill=BLUE, c=BLUE)
    front = D.layer()
    front.image(width - 170, cy - 50, 100, 100, "ear")
    front.text(width - 120, cy + 90, f"{fr(numbers['front'], 4)} Hz", size=30, c=RED, bold=True)
    front.text(width - 120, cy + 126, "plus aigu" if v else "même note", size=22, c=RED)
    behind = D.layer()
    behind.image(70, cy - 50, 100, 100, "ear")
    behind.text(120, cy + 90, f"{fr(numbers['behind'], 4)} Hz", size=30, c=BLUE, bold=True)
    behind.text(120, cy + 126, "plus grave" if v else "même note", size=22, c=BLUE)
    law = D.layer()
    law.text(width / 2, height - 76, f"Émis : {fr(f, 4)} Hz" + ("   ·   f' = f × c / (c ∓ v)" if v else ""), size=26, c="text", bold=True)
    law.text(width / 2, height - 38, f"c = {fr(c, 3)} m/s : " + ("devant, les ondes se serrent ; derrière, elles s'étirent" if v else "les ondes sont aussi espacées devant que derrière"), size=21, c="muted")
    return D.out(**numbers)


DOPPLER_DOC = ('{"step": n} the first n layers: 1 the moving source and its waves (crowded in front, stretched behind, '
               'to scale), 2 the frequency heard in front, 3 the frequency heard behind, 4 the formula; initial_state '
               '{"frequency": 440 (Hz), "speed": 30 (m/s, the source; 0: it stands still, the same note everywhere), "sound": 340 (m/s), "source": "L\'ambulance"}')


# ---- ATOM_SPECTRUM: hydrogen (Bohr's levels, Rydberg's formula)
RYDBERG_H = 1.09678e7          # m⁻¹, hydrogen's Rydberg constant (reduced mass)


def hydrogen_line(n1, n2):
    """The wavelength (nm) between levels n1 < n2."""
    return 1e9 / (RYDBERG_H * (1 / n1 ** 2 - 1 / n2 ** 2))


def spectrum_problem(state):
    t = state.get("transitions")
    if not (isinstance(t, list) and 1 <= len(t) <= 5 and all(
            isinstance(p, list) and len(p) == 2 and all(isinstance(n, int) and 1 <= n <= 7 for n in p) and p[0] != p[1] for p in t)):
        return 'ATOM_SPECTRUM "transitions": 1 to 5 [from level, to level], levels 1 to 7 (hydrogen), e.g. [[3, 2], [4, 2]]'
    if state.get("mode", "emission") not in ("emission", "absorption"):
        return 'ATOM_SPECTRUM "mode": "emission" or "absorption"'
    return None


def spectrum_draw(state, width, height):
    absorption = state.get("mode") == "absorption"
    D = Drawing(width, height)
    levels = D.layer()
    x0, x1, top, bottom = 60, 560, 70, height - 80
    # n = 1 at the bottom, n = 7 near the top, 0 eV above it: a scale stretched for the high levels (not linear)
    Y = lambda n: bottom - (bottom - top - 40) * (1 - n ** -0.6) / (1 - 7 ** -0.6)
    for n in range(1, 8):
        levels.line(x0, Y(n), x1, Y(n), c="ink" if n <= 6 else "muted", w=3 if n < 7 else 1)
        if n <= 6:
            levels.text(x0 - 10, Y(n) + 7, f"n = {n}", size=19 if n < 5 else 16, c="text", anchor="end")
            levels.text(x1 + 10, Y(n) + 7, f"{fr(-13.6 / n ** 2, 3)} eV", size=18 if n < 5 else 15, c="muted", anchor="start")
    levels.line(x0, top, x1, top, c="muted", w=2, dash=True)
    levels.text(x1 + 10, top - 10, "0 eV (ionisé)", size=19, c="muted", anchor="start")
    sx0, sx1, sy, sh = 760, width - 60, height / 2 - 40, 90
    strip = D.layer()
    lo, hi = 380, 750
    step = (sx1 - sx0) / 74
    for k in range(74):
        nm = lo + (hi - lo) * (k + 0.5) / 74
        strip.rect(sx0 + k * step, sy, step + 0.6, sh, fill=wavelength_colour(nm) if absorption else "#0B1120",
                   c="#0B1120", sw=0, rx=0)
    for nm in (400, 500, 600, 700):
        x = sx0 + (nm - lo) / (hi - lo) * (sx1 - sx0)
        strip.text(x, sy + sh + 34, f"{nm} nm", size=19, c="muted")
    strip.text((sx0 + sx1) / 2, sy - 76, "Spectre d'absorption" if absorption else "Spectre d'émission", size=24, c="text", bold=True)
    lines = []
    for i, (a, b) in enumerate(state["transitions"]):
        n1, n2 = sorted((a, b))
        nm = hydrogen_line(n1, n2)
        lines.append(round(nm, 2))
        colour = wavelength_colour(nm)
        layer = D.layer()
        x = x0 + 70 + 80 * i
        down = not absorption
        layer.line(x, Y(n2) if down else Y(n1), x, Y(n1) if down else Y(n2), c=colour if nm <= 750 and nm >= 380 else "muted", w=6, arrow=True, draw=True)
        layer.text(x + 8, (Y(n1) + Y(n2)) / 2, f"{fr(nm, 3)} nm", size=18, c="text", anchor="start")
        if lo <= nm <= hi:
            sx = sx0 + (nm - lo) / (hi - lo) * (sx1 - sx0)
            layer.rect(sx - 3, sy, 6, sh, fill="#0B1120" if absorption else colour, c=colour, sw=0, rx=0)
            layer.text(sx, sy - 6 - 22 * (i % 2), f"{fr(nm, 3)}", size=18, c="text")
        else:
            layer.text(sx0 if nm < lo else sx1, sy + sh + 66 + 24 * i, f"{fr(nm, 3)} nm : {'UV' if nm < lo else 'IR'}, invisible",
                       size=19, c="muted", anchor="start" if nm < lo else "end")
    law = D.layer()
    law.text((sx0 + sx1) / 2, height - 60, "1/λ = R_H (1/n₁² − 1/n₂²)", size=26, c="text", bold=True)
    law.text((sx0 + sx1) / 2, height - 24, "Chaque raie : un saut entre deux niveaux (échelle des niveaux non linéaire)", size=20, c="muted")
    return D.out(lines=lines)


SPECTRUM_DOC = ('{"step": n} the first n layers: 1 the levels of the hydrogen atom (eV), 2 the spectrum strip, then each '
                'transition (an arrow between levels, its line in the spectrum at its wavelength worked out), then the '
                'law; initial_state {"transitions": [[3, 2], [4, 2], [5, 2]] (from, to: hydrogen levels 1 to 7), '
                '"mode": "emission" (bright lines on black) or "absorption" (dark lines in the rainbow)}')


PIECES = {
    "FIELD_LINES": Piece((1400, 700), field_problem, field_draw, FIELD_DOC),
    "OPTICS": Piece((1500, 680), optics_problem, optics_draw, OPTICS_DOC),
    "GAS": Piece((1500, 600), gas_problem, gas_draw, GAS_DOC),
    "PV_CYCLE": Piece((1500, 660), cycle_problem, cycle_draw, CYCLE_DOC),
    "INTERFERENCE": Piece((1500, 640), interference_problem, interference_draw, INTERFERENCE_DOC),
    "DOPPLER": Piece((1500, 600), doppler_problem, doppler_draw, DOPPLER_DOC),
    "ATOM_SPECTRUM": Piece((1550, 640), spectrum_problem, spectrum_draw, SPECTRUM_DOC),
}
