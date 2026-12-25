"""
What a physics video for beginners must be able to show (2026-12-24, the user: « trouver les impératifs qu'on doit savoir montrer pour chaque
chaîne, et les faire »), from the lycée programmes: a satellite that falls and misses the Earth, a body that keeps going, a force on two masses, two
bodies pushing each other, energy changing form, the pressure under water, what floats, heat going from hot to cold.

Every motion is worked out here, second by second, and handed to the page as "anim" shapes (draw.py): the Moon's run of 2026-12-24 left its motions
to the model, and the ball rose while the voice said it fell.
"""

import math

from app.pieces.draw import BLUE, GREEN, ORANGE, RED, Drawing, Piece, Plot, check_numbers, fr, number, short_text

G = 9.8
FRAMES = 60


def frames(f, span, n=FRAMES):
    return [f(span * i / n) for i in range(n + 1)]


# ---- CANNON: thrown faster and faster, a ball ends up falling all around the Earth
EARTH_R, EARTH_GM = 6371.0, 398600.0        # km, km³/s²


def cannon_path(speed, height):
    """[(t, x, y)] in s and km from the centre, thrown level from `height` km up; it stops at the ground, or after one turn."""
    x, y, vx, vy, t, dt, turned, out = 0.0, EARTH_R + height, float(speed), 0.0, 0.0, 5.0, 0.0, []
    while t < 60000:
        out.append((t, x, y))
        r = math.hypot(x, y)
        if r < EARTH_R:
            return out, True
        if turned >= 2 * math.pi:
            return out, False
        vx, vy = vx - EARTH_GM * x / r ** 3 * dt / 2, vy - EARTH_GM * y / r ** 3 * dt / 2       # leapfrog: the orbit closes
        nx, ny = x + vx * dt, y + vy * dt
        turned += abs(math.atan2(x * ny - y * nx, x * nx + y * ny))
        x, y, t = nx, ny, t + dt
        r = math.hypot(x, y)
        vx, vy = vx - EARTH_GM * x / r ** 3 * dt / 2, vy - EARTH_GM * y / r ** 3 * dt / 2
    return out, False


def round_speed(height):
    return math.sqrt(EARTH_GM / (EARTH_R + height))


def cannon_problem(state):
    problem = check_numbers(state, {"height": (200, 3000, False)})
    speeds = state.get("speeds", [4, 6])
    if problem:
        return "CANNON " + problem
    if not (isinstance(speeds, list) and 1 <= len(speeds) <= 3 and all(number(v) and 1 <= v for v in speeds) and speeds == sorted(set(speeds))):
        return 'CANNON "speeds": 1 to 3 speeds in km/s, rising ([4, 6])'
    if speeds[-1] >= round_speed(state.get("height", 1000)):
        return f'CANNON "speeds": under {fr(round_speed(state.get("height", 1000)), 2)} km/s (the last throw, that goes all around, is added by the drawing)'
    return None


def cannon_draw(state, width, height):
    up, D = state.get("height", 1000), Drawing(width, height)
    k, cx, cy = (height / 2 - 40) / (EARTH_R + up), height / 2 + 60, height / 2
    turn = round_speed(up)
    sky = D.layer()
    sky.circle(cx, cy, EARTH_R * k, fill=BLUE, c="ink", w=3, op=0.75)
    sky.text(cx, cy + 10, "Terre", size=32, c="#FFFFFF", bold=True)
    sky.line(cx, cy - EARTH_R * k, cx, cy - (EARTH_R + up) * k, c="muted", w=3, dash=True)
    sky.circle(cx, cy - (EARTH_R + up) * k, 9, fill=ORANGE, c="ink", w=2)
    x, falls, period = height + 150, [], 2 * math.pi * (EARTH_R + up) / turn
    for i, speed in enumerate([*state.get("speeds", [4, 6]), turn]):
        path, hits = cannon_path(speed, up)
        layer, colour = D.layer(), (RED, ORANGE, "#8B5CF6")[i % 3] if hits else GREEN
        points = [(cx + px * k, cy - py * k) for _, px, py in path]
        layer.path(points[::max(1, len(points) // 90)] + [points[-1]], c=colour, w=4, draw=False, dash=True)
        picked = [points[round(j * (len(points) - 1) / FRAMES)] for j in range(FRAMES + 1)]
        layer.anim("circle", {"cx": [p[0] for p in picked], "cy": [p[1] for p in picked]}, 7 * path[-1][0] / period, r=11, fill=colour, c="ink", w=2, loop=not hits)
        layer.text(x, 130 + 130 * i, f"{fr(speed, 2)} km/s", size=36, c=colour, anchor="start", bold=True)
        layer.text(x, 172 + 130 * i, "la balle retombe" if hits and not falls else "elle retombe plus loin" if hits else "elle tombe, mais rate la Terre", size=28, c="text", anchor="start")
        falls.append(hits)
    return D.out(turn=round(turn, 3), falls=falls)


CANNON_DOC = ('{"step": n} the first n layers: 1 the Earth and a point high above it, then one ball a step, thrown level faster each time: its fall drawn and '
              'the ball following it, « elle retombe », « elle retombe plus loin »; last, at the speed worked out, the ball falls all around the Earth and '
              'never lands; initial_state {"speeds": [4, 6] (km/s, 1 to 3, rising, each one lands), optional "height": 1000 (km)} (why the Moon or a satellite '
              'does not fall down: it falls, and misses the Earth; say « tomber autour de la Terre », never « il n\'y a plus de gravité »; no air up there)')


# ---- PUSH: a body that keeps going, the same force on two masses, two bodies that push each other
def push_problem(state):
    kind = state.get("kind")
    if kind == "inertia":
        s = state.get("surfaces", [["Tapis", 0.4], ["Parquet", 0.2]])
        if not (isinstance(s, list) and 1 <= len(s) <= 3 and all(isinstance(x, list) and len(x) == 2 and short_text(x[0], 16) and number(x[1]) and 0.02 <= x[1] <= 1 for x in s)):
            return 'PUSH "surfaces": 1 to 3 ["Parquet", 0.2] (its friction coefficient, 0.02 to 1)'
        problem = check_numbers(state, {"speed": (0.5, 20, False)})
    elif kind in ("masses", "reaction"):
        m = state.get("masses")
        if not (isinstance(m, list) and len(m) == 2 and all(number(v) and 0.1 <= v <= 10000 for v in m)):
            return 'PUSH "masses": two masses in kg ([5, 20])'
        if not 0.05 <= m[0] / m[1] <= 20:
            return 'PUSH "masses": at most 20 times apart, or one of them does not move on screen'
        problem = check_numbers(state, {"force": (0.1, 1e6, True), "time": (0.05, 60, False)})
    else:
        return 'PUSH "kind" is "inertia", "masses" or "reaction"'
    return "PUSH " + problem if problem else None


def _body(layer, x, y, w, h, colour, name, xs=None, span=0, delay=0.6):
    """A block and its name; with xs (its centre's places, in time) they move together."""
    if xs is None:
        layer.rect(x - w / 2, y - h, w, h, fill=colour, c="ink", sw=3, rx=10)
        return layer.text(x, y - h / 2 + 10, name, size=26, c="#FFFFFF", bold=True)
    layer.anim("rect", {"x": [v - w / 2 for v in xs]}, span, y=y - h, w=w, h=h, fill=colour, c="ink", sw=3, rx=10, delay=delay)
    return layer.anim("text", {"x": xs}, span, y=y - h / 2 + 10, s=name, size=26, c="#FFFFFF", bold=True, delay=delay)


def push_draw(state, width, height):
    D, kind = Drawing(width, height), state["kind"]
    if kind == "inertia":
        v, rows = state.get("speed", 3), state.get("surfaces", [["Tapis", 0.4], ["Parquet", 0.2]])
        stops = [(name, mu, v * v / (2 * mu * G), v / (mu * G)) for name, mu in rows]
        far, long = max(s[2] for s in stops), max(s[3] for s in stops)
        x0, x1, k, gap = 330, width - 120, (width - 620) / far, height / (len(rows) + 1.35)
        for i, (name, mu, d, t) in enumerate([*stops, ("Aucun frottement", 0, None, None)]):
            y, layer = 100 + gap * (i + 0.35), D.layer()
            layer.line(x0 - 60, y, x1, y, c="muted", w=5)
            layer.text(x0 - 80, y - 14, name, size=26, c="text", anchor="end", bold=True)
            if mu:
                xs = frames(lambda s: x0 + k * (v * min(s, t) - mu * G * min(s, t) ** 2 / 2), long)
                layer.line(x0 + k * d, y - 80, x0 + k * d, y - 52, c="muted", w=3, dash=True)["delay"] = stop = 0.6 + 4.5 * t / long          # its distance once it has stopped, not before
                _body(layer, x0, y, 70, 48, (RED, ORANGE, BLUE)[i % 3], "", xs, 4.5)
                layer.text(x0 + k * d + 52, y - 34, f"{fr(d, 2)} m", size=28, c="text", anchor="start", bold=True)["delay"] = stop
            else:
                span = 4.5 * (x1 - x0 - 60) / (k * v) / long
                _body(layer, x0, y, 70, 48, GREEN, "", [x0, x1 - 60], span)
                layer.line(x1 - 20, y - 24, x1 + 60, y - 24, c=GREEN, w=6, arrow=True)["delay"] = 0.6 + span
                layer.text(x1 + 20, y - 70, "il continue sans s'arrêter", size=26, c=GREEN, anchor="end", bold=True)["delay"] = 0.6 + span
        return D.out(stops=[round(s[2], 3) for s in stops])
    (m1, m2), force, time = state["masses"], state["force"], state.get("time", 2 if kind == "masses" else 0.5)
    tall = lambda m: 90 + 70 * math.sqrt(m / max(m1, m2))      # noqa: E731
    start = D.layer()
    if kind == "masses":
        x0, a = 200, [force / m1, force / m2]
        d = [q * time ** 2 / 2 for q in a]
        k, push = (width - 520) / max(d), D.layer()
        move, end = D.layer(), D.layer()
        for i, m in enumerate((m1, m2)):
            y, h, colour = 270 + 290 * i, tall(m), (BLUE, ORANGE)[i]
            start.line(60, y, width - 60, y, c="muted", w=5)
            name = f"{fr(m)} kg"
            layer = _body(start, x0, y, h * 1.15, h, colour, name)
            for item in start.items[-2:]:
                item["until"] = 2
            push.line(x0 - h * 0.6 - 120, y - h / 2, x0 - h * 0.6 - 12, y - h / 2, c=RED, w=8, arrow=True)["until"] = 2
            push.text(x0 - h * 0.6 - 66, y - h / 2 - 22, f"{fr(force)} N", size=26, c=RED, bold=True)["until"] = 2
            xs = frames(lambda t: x0 + k * a[i] * t * t / 2, time)
            _body(move, x0, y, h * 1.15, h, colour, name, xs, 3)
            move.anim("line", {"x1": [x - h * 0.6 - 120 for x in xs], "x2": [x - h * 0.6 - 12 for x in xs]}, 3, y1=y - h / 2, y2=y - h / 2, c=RED, w=8, arrow=True, delay=0.6)
            move.anim("text", {"x": [x - h * 0.6 - 66 for x in xs]}, 3, y=y - h / 2 - 22, s=f"{fr(force)} N", size=26, c=RED, bold=True, delay=0.6)
            end.text(x0 + k * d[i], y + 44, f"{fr(d[i], 2)} m en {fr(time)} s", size=28, c=colour, bold=True)
        return D.out(accelerations=[round(q, 4) for q in a], distances=[round(q, 4) for q in d])
    y, mid, v = height - 230, width / 2, [force * time / m1, force * time / m2]
    k, w = (width / 2 - 260) / max(v), [tall(m1), tall(m2)]
    start.line(60, y, width - 60, y, c="muted", w=5)
    places = [mid - w[0] / 2 - 4, mid + w[1] / 2 + 4]
    push, move, end = D.layer(), D.layer(), D.layer()
    for i, m in enumerate((m1, m2)):
        side, colour = (-1, 1)[i], (BLUE, ORANGE)[i]
        _body(start, places[i], y, w[i], w[i] * 1.2, colour, f"{fr(m)} kg")
        for item in start.items[-2:]:
            item["until"] = 2
        push.line(places[i], y - w[i] * 1.2 - 40, places[i] + side * 170, y - w[i] * 1.2 - 40, c=RED, w=8, arrow=True)["until"] = 2
        push.text(places[i] + side * 85, y - w[i] * 1.2 - 62, f"{fr(force)} N", size=28, c=RED, bold=True)["until"] = 2
        _body(move, places[i], y, w[i], w[i] * 1.2, colour, f"{fr(m)} kg", [places[i], places[i] + side * k * v[i]], 3)
        end.text(places[i] + side * k * v[i], y + 50, f"{fr(v[i], 2)} m/s", size=30, c=colour, bold=True)
    end.text(mid, y + 130, "La même force pour les deux, chacun de son côté", size=28, c="text", bold=True)
    return D.out(speeds=[round(q, 4) for q in v])


PUSH_DOC = ('{"step": n} the first n layers; initial_state {"kind": "inertia", "speed": 3 (m/s), "surfaces": [["Tapis", 0.4], ["Parquet", 0.2]] (1 to 3, their friction)}: '
            'one surface a step, the same block launched at the same speed, how far it slides worked out, then the last step without friction: it goes on '
            '(nothing is needed to keep moving); or {"kind": "masses", "force": 20 (N), "masses": [5, 20] (kg), "time": 2 (s)}: 1 the two blocks, 2 the same push '
            'on both, 3 they go, 4 how far each went (a force changes the speed, the heavier less); or {"kind": "reaction", "masses": [40, 80], "force": 80, '
            '"time": 0.5}: 1 two skaters side by side, 2 they push: the same force on each, opposite ways, 3 each glides away, 4 their speeds (the forces act on '
            'two different bodies: they never cancel)')


# ---- ENERGY_TRACK: height turns into speed and back
def track_heights(state):
    return state.get("height", 10), state.get("second", 0.6 * state.get("height", 10)), state.get("lost", 0) / 100


def track_problem(state):
    problem = check_numbers(state, {"height": (0.5, 200, False), "second": (0, 200, False), "mass": (0.1, 5000, False), "lost": (0, 60, False)})
    if problem:
        return "ENERGY_TRACK " + problem
    h, second, lost = track_heights(state)
    return None if second <= 0.95 * h * (1 - lost) else f'ENERGY_TRACK "second": the body cannot climb over {fr(0.95 * h * (1 - lost), 3)} m from there (its energy is not enough)'


def track_draw(state, width, height):
    h, second, lost = track_heights(state)
    m, D = state.get("mass", 50), Drawing(width, height)
    x0, x1, base, k = 150, width - 480, height - 90, (height - 230) / h
    hill = lambda u: h * (1 + math.cos(2 * math.pi * u)) / 2 if u < 0.5 else second * (1 - math.cos(2 * math.pi * (u - 0.5))) / 2      # noqa: E731
    spot = lambda u: (x0 + (x1 - x0) * u, base - k * hill(u))      # noqa: E731
    n, us = 400, []
    long, time, gone = 0.0, 0.0, [(0.0, 0.0, 1.0, 0.0, 0.0)]            # t, u, Ep, Ec, heat (shares of the start)
    total = sum(math.dist(spot(i / n), spot((i + 1) / n)) for i in range(n))
    for i in range(1, n + 1):
        step = math.dist(spot((i - 1) / n), spot(i / n))
        long += step
        heat, ep = lost * long / total, hill(i / n) / h
        ec = max(0.0, 1 - heat - ep)
        time += step / k / max(math.sqrt(2 * G * h * ec), 0.12 * math.sqrt(2 * G * h))
        gone.append((time, i / n, ep, ec, heat))
    at = lambda t: next((g for g in gone if g[0] >= t), gone[-1])      # noqa: E731
    us = frames(at, time)
    low = min(gone, key=lambda g: g[2])
    ground, ride, bars = D.layer(), D.layer(), D.layer()
    ground.path([spot(i / 80) for i in range(81)], c="muted", w=6, draw=False)
    ground.line(x0 - 34, base, x0 - 34, base - k * h, c="muted", w=3, dash=True)
    ground.text(x0 - 48, base - k * h + 26, f"{fr(h)} m", size=28, c="text", anchor="end", bold=True)
    ground.circle(*[a - b for a, b in zip(spot(0), (0, 20))], 20, fill=ORANGE, c="ink", w=3)["until"] = 1

    def above(u):                     # the ball's centre, its radius away from the track
        (ax, ay), (bx, by) = spot(max(0, u - 0.004)), spot(min(1, u + 0.004))
        x, y, long = *spot(u), math.dist((ax, ay), (bx, by))
        return x + 22 * (by - ay) / long, y - 22 * (bx - ax) / long
    spots = [above(g[1]) for g in us]
    ride.anim("circle", {"cx": [p[0] for p in spots], "cy": [p[1] for p in spots]}, 6, r=20, fill=ORANGE, c="ink", w=3, loop=True)
    tall, bx = height - 230, x1 + 110
    names = [("Hauteur", BLUE, 2), ("Vitesse", GREEN, 3)] + ([("Chaleur", RED, 4)] if lost else [])
    for i, (name, colour, j) in enumerate(names):
        x = bx + 115 * i
        bars.rect(x, base - tall, 78, tall, fill="card", c="border", sw=2, rx=6)
        bars.anim("rect", {"y": [base - tall * g[j] for g in us], "height": [tall * g[j] for g in us]}, 6, x=x, w=78, fill=colour, c=colour, sw=0, rx=6, loop=True, with_layer=1)
        bars.text(x + 39, base + 38, name, size=24, c=colour, bold=True)
    bars.text(bx, base - tall - 26, "Énergie", size=26, c="text", anchor="start", bold=True)
    end = D.layer()
    fast = math.sqrt(2 * G * h * low[3])
    end.text(spot(low[1])[0], base + 56, f"En bas : {fr(fast, 3)} m/s ({fr(fast * 3.6, 2)} km/h)", size=28, c=GREEN, bold=True)
    return D.out(energy=round(m * G * h, 3), fastest=round(fast, 4))


TRACK_DOC = ('{"step": n} the first n layers: 1 a track with two hills and the body at the top, 2 it goes down and up again (its speed worked out all the way), 3 its energy '
             'in bars that follow it: the height\'s, the speed\'s (and the heat\'s with "lost"), their sum always the same, 4 its speed at the bottom; initial_state '
             '{"height": 10 (m), "second": 6 (m, the second hill, lower), optional "lost": 20 (% turned into heat by friction on the way)} (energy changes form, it is '
             'never used up)')


# ---- DEPTH_PRESSURE and FLOAT: a fluid at rest
def depth_problem(state):
    d = state.get("depths", [0, 10, 20])
    if not (isinstance(d, list) and 2 <= len(d) <= 4 and all(number(v) and 0 <= v <= 11000 for v in d) and d == sorted(set(d))):
        return 'DEPTH_PRESSURE "depths": 2 to 4 depths in metres, going down ([0, 10, 20])'
    problem = check_numbers(state, {"density": (500, 14000, False)})
    return "DEPTH_PRESSURE " + problem if problem else None


def depth_draw(state, width, height):
    depths, rho = state.get("depths", [0, 10, 20]), state.get("density", 1000)
    bars = [1.013 + rho * G * d / 1e5 for d in depths]
    D = Drawing(width, height)
    top, low, sea = 150, height - 140, D.layer()
    sea.rect(60, top, width - 560, height - top - 20, fill=BLUE, c=BLUE, sw=0, rx=6, op=0.22)
    sea.line(60, top, width - 500, top, c=BLUE, w=5)
    sea.text(width - 510, top - 22, "Surface", size=26, c="text", anchor="end", bold=True)
    for i, (d, p) in enumerate(zip(depths, bars)):
        y, cx, layer = top + (low - top) * d / depths[-1], 200 + (width - 860) * i / (len(depths) - 1), D.layer()
        layer.circle(cx, y, 24, fill=ORANGE, c="ink", w=3)
        size = 22 + 62 * p / bars[-1]
        for j in range(8):
            a = math.pi / 4 * j
            layer.line(cx + (34 + size) * math.cos(a), y + (34 + size) * math.sin(a), cx + 34 * math.cos(a), y + 34 * math.sin(a), c=RED, w=5, arrow=True)
        row = 170 + 95 * i
        layer.text(width - 460, row, "En surface" if d == 0 else f"À {fr(d, 5)} m", size=28, c="text", anchor="start", bold=True)
        layer.text(width - 200, row, f"{fr(p, 3)} bar" + ("s" if round(p, 2) >= 2 else ""), size=30, c=RED, anchor="start", bold=True)
    end = D.layer()
    end.text(width - 460, 190 + 95 * len(depths), "Elle pousse de tous les côtés", size=26, c="accent", anchor="start", bold=True)
    return D.out(pressures=[round(p, 4) for p in bars])


DEPTH_DOC = ('{"step": n} the first n layers: 1 the water, then one depth a step: a ball pressed from EVERY side, the arrows longer deeper, the pressure worked out in bars '
             '(the air counted), last « elle pousse de tous les côtés »; initial_state {"depths": [0, 10, 20] (m, 2 to 4, going down), optional "density": 1000}')


def float_problem(state):
    o = state.get("objects")
    if not (isinstance(o, list) and 1 <= len(o) <= 3 and all(isinstance(x, dict) and short_text(x.get("label"), 16) and x.get("label") and number(x.get("density")) and 20 <= x["density"] <= 20000 for x in o)):
        return 'FLOAT "objects": 1 to 3 {"label": "Bois", "density": 600} (kg/m³)'
    problem = check_numbers(state, {"liquid_density": (500, 14000, False)})
    return "FLOAT " + problem if problem else None if short_text(state.get("liquid"), 16) else 'FLOAT "liquid": a short name'


def float_draw(state, width, height):
    objects, rho, D = state["objects"], state.get("liquid_density", 1000), Drawing(width, height)
    top, floor, size, shares = 270, height - 80, 130, []
    tank = D.layer()
    tank.rect(60, top, width - 120, floor - top, fill=BLUE, c=BLUE, sw=0, rx=4, op=0.22)
    tank.line(60, floor, width - 60, floor, c="ink", w=6)
    tank.text(80, floor + 46, f"{state.get('liquid') or 'Eau'} : {fr(rho, 5)} kg/m³", size=26, c="text", anchor="start", bold=True)
    weight = lambda d: 34 + 70 * min(1.6, d / rho)      # noqa: E731
    for i, o in enumerate(objects):
        cx, share = width * (i + 1) / (len(objects) + 1), o["density"] / rho
        sinks = share > 1
        y = floor - size - 3 if sinks else top - size * (1 - share)
        shares.append(round(min(share, 1.0), 4))
        drop, push = D.layer(), D.layer()
        ys = [20.0, *[y + (0 if sinks else 26 * math.exp(-s / 7) * math.cos(s / 2.2)) for s in range(0, 30)]]
        drop.anim("rect", {"y": ys}, 2.6 if sinks else 3.4, x=cx - size / 2, w=size, h=size, fill=(ORANGE, GREEN, "#8B5CF6")[i], c="ink", sw=3, rx=8, delay=0.2)
        drop.text(cx, floor + 46, f"{o['label']} : {fr(o['density'], 5)} kg/m³", size=24, c=(ORANGE, GREEN, "#8B5CF6")[i], bold=True)
        mid = y + size / 2
        down = size - 20 if sinks else weight(o["density"])              # a sinking block: its arrows to scale, down to one that can still be seen
        up, foot = max(38, down / share) if sinks else down, floor - 14 - down if sinks else mid
        push.line(cx + size / 2 + 34, foot, cx + size / 2 + 34, foot + down, c=RED, w=7, arrow=True)
        push.line(cx - size / 2 - 34, mid, cx - size / 2 - 34, mid - up, c=GREEN, w=7, arrow=True)
        push.text(cx + size / 2 + 52, mid + 10, "poids", size=22, c=RED, anchor="start", bold=True)
        push.text(cx - size / 2 - 52, mid + 10, "poussée", size=22, c=GREEN, anchor="end", bold=True)
        push.text(cx, y - 26, "coule" if sinks else f"flotte, {fr(100 * share, 2)} % sous l'eau" if rho == 1000 else f"flotte, {fr(100 * share, 2)} % dedans", size=26, c="text", bold=True)
    return D.out(under=shares)


FLOAT_DOC = ('{"step": n} the first n layers: 1 the tank of liquid, then for each object, two steps: it is dropped and sinks or bobs up to its true level, then its weight and the '
             'push of the liquid as arrows (equal when it floats), and the share under the surface worked out; initial_state {"objects": [{"label": "Bois", "density": 600}, '
             '{"label": "Acier", "density": 7850}] (1 to 3, blocks of the SAME size, kg/m³), optional "liquid": "Eau", "liquid_density": 1000}')


# ---- HEAT_FLOW: heat goes from the hot body to the cold one, until they are as warm
def heat_problem(state):
    problem = check_numbers(state, {"hot": (-50, 1500, True), "cold": (-50, 1500, True), "mass_hot": (0.01, 1000, False), "mass_cold": (0.01, 1000, False)})
    if problem:
        return "HEAT_FLOW " + problem
    if state["hot"] - state["cold"] < 5:
        return 'HEAT_FLOW "hot" at least 5 °C over "cold"'
    return None if short_text(state.get("hot_name"), 18) and short_text(state.get("cold_name"), 18) else 'HEAT_FLOW "hot_name", "cold_name": short names'


def heat_draw(state, width, height):
    hot, cold, m1, m2 = state["hot"], state["cold"], state.get("mass_hot", 1), state.get("mass_cold", 1)
    end = (m1 * hot + m2 * cold) / (m1 + m2)
    D, w, h, y, x1, x2 = Drawing(width, height), 330, 300, 130, 50, 400
    speed = lambda t: 40 + 190 * (t - cold) / (hot - cold)      # noqa: E731

    def boxes(layer, a, b, ca, cb, seeds):
        for x, t, colour, seed in ((x1, a, ca, seeds[0]), (x2, b, cb, seeds[1])):
            layer.rect(x, y, w, h, fill="card", c=colour, sw=5, rx=8)
            layer.particles((x + 5, y + 5, w - 10, h - 10), n=24, speed=speed(t), radius=9, c=colour, seed=seed)
            layer.text(x + w / 2, y + h + 52, f"{fr(t, 3)} °C", size=36, c=colour, bold=True)
    names = D.layer()
    names.text(x1 + w / 2, y - 28, state.get("hot_name") or "Chaud", size=28, c="text", bold=True)
    names.text(x2 + w / 2, y - 28, state.get("cold_name") or "Froid", size=28, c="text", bold=True)
    boxes(D.layer(fade_after=4, hide=True), hot, cold, RED, BLUE, (3, 8))
    flow = D.layer(fade_after=4, hide=True)
    flow.line(x1 + w - 60, y + h / 2, x2 + 70, y + h / 2, c=ORANGE, w=12, arrow=True)
    flow.text((x1 + w + x2) / 2, y + h / 2 - 30, "chaleur", size=28, c=ORANGE, bold=True)
    plot, curve = Plot((870, 110, width - 70, height - 150), (0, 10), (min(cold, 0) if cold < 0 else 0, hot * 1.12 if hot > 0 else 5)), D.layer()
    plot.axes(curve, "temps", "°C", ticks=False)
    for start, colour in ((hot, RED), (cold, BLUE)):
        curve.path([plot.P(s / 8, end + (start - end) * math.exp(-s / 16)) for s in range(77)], c=colour, w=5)
        curve.text(plot.X(0) - 14, plot.Y(start) + 8, fr(start, 3), size=22, c=colour, anchor="end", bold=True)
    last = D.layer()
    boxes(last, end, end, "#8B5CF6", "#8B5CF6", (3, 8))
    last.line(plot.X(0), plot.Y(end), plot.X(10), plot.Y(end), c="#8B5CF6", w=3, dash=True)
    last.text(plot.X(10), plot.Y(end) - 22, f"{fr(end, 3)} °C pour les deux", size=26, c="#8B5CF6", anchor="end", bold=True)
    return D.out(final=round(end, 4))


HEAT_DOC = ('{"step": n} the first n layers: 1 the two bodies named, 2 their particles, the hot one\'s moving fast, the cold one\'s slowly, 3 the heat going from hot to cold, 4 the two '
            'temperatures drawing nearer, 5 both at the same one, worked out, their particles as fast; initial_state {"hot": 80, "cold": 20 (°C), optional "mass_hot": 1, '
            '"mass_cold": 1 (kg), "hot_name": "Café", "cold_name": "Lait"} (the same matter on both sides; the cold never « goes in »)')

PIECES = {
    "CANNON": Piece((1350, 680), cannon_problem, cannon_draw, CANNON_DOC),
    "PUSH": Piece((1500, 660), push_problem, push_draw, PUSH_DOC),
    "ENERGY_TRACK": Piece((1500, 660), track_problem, track_draw, TRACK_DOC),
    "DEPTH_PRESSURE": Piece((1500, 660), depth_problem, depth_draw, DEPTH_DOC),
    "FLOAT": Piece((1500, 640), float_problem, float_draw, FLOAT_DOC),
    "HEAT_FLOW": Piece((1500, 620), heat_problem, heat_draw, HEAT_DOC),
}
WHAT = {
    "CANNON": "why a satellite or the Moon does not fall down: a ball thrown faster and faster, until its fall goes all around the Earth",
    "PUSH": "what a force does: a block that keeps going without friction, the same push on two masses, or two bodies pushing each other",
    "ENERGY_TRACK": "energy changing form: height into speed and back on a track, with its bars (and the heat of friction)",
    "DEPTH_PRESSURE": "the pressure under water: from every side, bigger deeper",
    "FLOAT": "what floats and what sinks: blocks dropped in a liquid, weight against push",
    "HEAT_FLOW": "heat going from a hot body to a cold one until both are as warm, their particles seen",
}
