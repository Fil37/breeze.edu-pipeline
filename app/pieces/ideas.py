"""
Nine ideas that no drawing could show (trials of 2026-12-25: the plan forced another piece on them, with values it could not have, and stopped):
  MONEY_PRINT   more banknotes for as many goods: the prices rise, nobody is richer
  PAIRS         a few people make many pairs (the birthday paradox)
  SKY_LIGHT     why the sky is blue at noon and red in the evening
  HIGH_ORBIT    a satellite near the Earth, and the one that turns with it
  MEMORY_LOOP   a circuit that keeps a 0 or a 1: two inverters, each one holding the other
  SOUND_STEPS   binary numbers that become a sound
  EVAPORATION   a liquid that evaporates cools what it lies on: the fast particles leave, the others are slower on average
  TIDE_PULL     two high tides at once: the Moon pulls the near water more than the Earth, and the Earth more than the far water
  HEAT_PUMP     a fridge: a fluid takes the heat inside, a compressor pushes it, it gives it up outside
  HIGH_LOW      a low sound and a high one: how many vibrations in the same time
  TWO_FIELDS    what an electric field and a magnetic field do to a charge, and a current to compasses
  LIGHT_LIMIT   the speed of light as a limit: the same push again and again, never 100 %
  EARDRUM       an ear under water: the pressure outside pushes the eardrum in
  RAINDROP      a rainbow: white light split by a drop, one colour from each drop to the eye
  THREE_DOORS   the game of the three doors: changing wins two times out of three
"""

import math

from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, _Random, check_numbers, fr, short_text

WIDE, TALL = (1500, 660), (640, 680)


def is_tall(width, height):
    return width < height * 1.3


def upto_problem(state, name, most):
    return None if state.get("upto", most) in range(1, most + 1) and not isinstance(state.get("upto"), bool) else f'{name} "upto": how many steps are drawn, 1 to {most}'


# ---- MONEY_PRINT
def print_problem(state):
    wrong = check_numbers(state, {"goods": (2, 10, False), "money": (2, 1e6, False), "times": (2, 5, False)})
    if wrong:
        return "MONEY_PRINT " + wrong
    goods, money, times = state.get("goods", 5), state.get("money", 100), state.get("times", 2)
    if goods != int(goods) or times != int(times) or abs(money / goods - round(money / goods)) > 1e-9:
        return 'MONEY_PRINT "goods" and "times": whole numbers, "money": a multiple of "goods" (100 € for 5 loaves: 20 € each)'
    if state.get("item", "pains") not in ("pains", "pommes") or not short_text(state.get("unit", "€"), 4):
        return 'MONEY_PRINT "item": "pains" or "pommes" (what it can draw), "unit": "€"'
    return upto_problem(state, "MONEY_PRINT", 4)


def print_draw(state, width, height):
    goods, money, times, item, unit, upto = int(state.get("goods", 5)), state.get("money", 100), int(state.get("times", 2)), state.get("item", "pains"), state.get("unit", "€"), state.get("upto", 4)
    up, D, price = is_tall(width, height), Drawing(width, height), money / goods
    y_goods, y_notes = (90, 340) if up else (120, 390)
    x0, x1, big = (20, width - 20, 32) if up else (300, 1080, 36)
    step = (x1 - x0) / goods
    loaf = min(step * 0.7, 96)
    amount = lambda v: f"{fr(v, 9)} {unit}"      # noqa: E731

    def notes(layer, row, colour):
        """One banknote under each thing, for its share of the money."""
        for k in range(goods):
            x, y, w = x0 + step * (k + 0.5), y_notes + row * (46 if up else 48), min(step * 0.84, 130)
            layer.rect(x - w / 2, y, w, 38, fill=colour, c="ink", sw=2, rx=5)
            said = amount(price) if 0.62 * len(amount(price)) * 22 < w else fr(price, 9)      # ten notes across the phone: the figure alone
            layer.text(x, y + 27, said, size=min(24, w / (0.62 * len(said))), c="#FFFFFF", bold=True)
    one = D.layer()
    for k in range(goods):
        x = x0 + step * (k + 0.5)
        if item == "pommes":
            one.circle(x, y_goods + loaf * 0.33, loaf * 0.31, fill=RED, c="ink", w=3)
            one.line(x, y_goods + loaf * 0.06, x + loaf * 0.08, y_goods - loaf * 0.1, c="ink", w=4)
            continue
        one.rect(x - loaf / 2, y_goods, loaf, loaf * 0.62, fill=ORANGE, c="ink", sw=3, rx=loaf * 0.28)
        for j in (-0.2, 0, 0.2):
            one.line(x + loaf * (j - 0.05), y_goods + loaf * 0.42, x + loaf * (j + 0.05), y_goods + loaf * 0.18, c="ink", w=3)
    side, anchor = (x0, "start") if up else (40, "start")
    one.text(side, 50 if up else y_goods + 42, f"{goods} {item}", size=big, anchor=anchor, bold=True)
    notes(one, 0, GREEN)
    total = lambda layer, v, c, y: layer.text(side, y, amount(v) + " en tout", size=big if up else 32, c=c, anchor=anchor, bold=True)      # noqa: E731
    total(one, money, GREEN, y_notes - 22 if up else y_notes + 28)
    says = [f"a very small economy: {goods} {item} in a row, all there is to buy, and {amount(money)} in all (no island, no people drawn)"]
    tag_y = y_goods + loaf * 0.62 + (52 if up else 62)
    if upto > 1:
        two = D.layer()
        two.text((x0 + x1) / 2, tag_y, f"prix : {amount(price)} pièce", size=big + 4, c="text", bold=True)
        says.append(f"the money is shared over the {item}: each is worth {amount(price)}")
    if upto > 2:
        three = D.layer()
        for row in range(1, times):
            notes(three, row, RED)
        y = y_notes + times * (46 if up else 48) + (40 if up else 30)
        three.text(width / 2 if up else (x0 + x1) / 2, y + 8, f"billets × {times} : {amount(money * times)}", size=big, c=RED, bold=True)
        says.append(f"more notes are printed, a second row of them: {times} times more money, {amount(money * times)}, still {goods} {item}")
    if upto > 3:
        four = D.layer()
        if up:
            y += 62
            four.text(width / 2, y + 8, f"prix : {amount(price)} → {amount(price * times)}", size=38, c=RED, bold=True)
            four.text(width / 2, y + 54, f"toujours {goods} {item}", size=32, c="text", bold=True)
        else:
            four.text(1290, y_goods + 34, "nouveau prix", size=30, c="muted")
            four.text(1290, y_goods + 98, amount(price * times), size=60, c=RED, bold=True)
            four.text(1290, y_goods + 144, "pièce", size=30, c="muted")
            four.text(1290, y_notes + 40, f"toujours {goods} {item}", size=34, c="text", bold=True)
        says.append(f"all this money buys the same {goods} {item}: each now costs {amount(price * times)}: everybody eats exactly as much as before, nobody is richer")
    return D.out(price=price, after=price * times, says=says)


PRINT_DOC = ('{"step": n} the first n layers: 1 a few things to buy and all the money there is, 2 the price of one, 3 the State prints notes: more money, as many things, 4 the new price: as many '
             'times higher, nobody richer; initial_state {"goods": 5, "item": "pains" (or "pommes"), "money": 100, "times": 2, "unit": "€", "upto": 4} ("money" a multiple of "goods"; "upto": how many steps)')


# ---- PAIRS
def pairs_problem(state):
    wrong = check_numbers(state, {"few": (3, 6, False), "people": (7, 60, False), "days": (12, 366, False)})
    if wrong:
        return "PAIRS " + wrong
    if any(state.get(k, 5) != int(state.get(k, 5)) for k in ("few", "people", "days")):
        return 'PAIRS "few", "people", "days": whole numbers'
    return upto_problem(state, "PAIRS", 3)


def same_day(people, days):
    apart = 1.0
    for k in range(people):
        apart *= max(0, days - k) / days
    return 1 - apart


def pairs_draw(state, width, height):
    few, people, days, upto = int(state.get("few", 4)), int(state.get("people", 23)), int(state.get("days", 365)), state.get("upto", 3)
    up, D = is_tall(width, height), Drawing(width, height)
    count = lambda n: n * (n - 1) // 2      # noqa: E731

    def ring(layer, n, cx, cy, radius, dot, colour, w):
        at = [(cx + radius * math.sin(2 * math.pi * k / n), cy - radius * math.cos(2 * math.pi * k / n)) for k in range(n)]
        for i in range(n):
            for j in range(i):
                layer.line(*at[i], *at[j], c=colour, w=w)
        for x, y in at:
            layer.circle(x, y, dot, fill=ORANGE, c="ink", w=2)
    one = D.layer()
    a, b, y, small, large = (150, 455, 200, 105, 150) if up else (220, 720, 280, 150, 235)
    ring(one, few, a, y, small, 17, BLUE, 4)
    low = y + large + (54 if up else 70)
    one.text(a, low, f"{few} personnes", size=30 if up else 36, bold=True)
    one.text(a, low + 48, f"{count(few)} paires", size=34 if up else 42, c=BLUE, bold=True)
    says = [f"{few} people, a line for each pair: {count(few)} pairs"]
    if upto > 1:
        two = D.layer()
        ring(two, people, b, y, large, 11 if up else 14, BLUE, 1.5)
        two.text(b, low, f"{people} personnes", size=30 if up else 36, bold=True)
        two.text(b, low + 48, f"{count(people)} paires", size=34 if up else 42, c=BLUE, bold=True)
        says.append(f"{people} people: {count(people)} pairs, far more than people: as many chances of the same day")
    if upto > 2:
        share, three = same_day(people, days), D.layer()
        said = f"{fr(100 * share, 3)} %"
        if up:
            three.rect(40, 520, width - 80, 44, fill="card", c="ink", sw=3, rx=8)
            three.rect(40, 520, (width - 80) * share, 44, fill=GREEN, c=GREEN, sw=0, rx=8)
            three.text(width / 2, 618, f"{said} : deux le même jour", size=36, c=GREEN, bold=True)
        else:
            three.rect(1080, 60, 90, 440, fill="card", c="ink", sw=3, rx=8)
            three.rect(1080, 60 + 440 * (1 - share), 90, 440 * share, fill=GREEN, c=GREEN, sw=0, rx=8)
            three.text(1200, 60 + 440 * (1 - share) + 20, said, size=60, c=GREEN, anchor="start", bold=True)
            three.text(1200, 60 + 440 * (1 - share) + 66, "deux le même jour", size=30, c="text", anchor="start")
        says.append(f"the chance that two of them share a day: {said}")
    return D.out(pairs=count(people), share=round(same_day(people, days), 4), says=says)


PAIRS_DOC = ('{"step": n} the first n layers: 1 a few people in a ring, a line for each pair, 2 many people and all their pairs, 3 the chance that two were born on the same day, worked out; '
             'initial_state {"few": 4, "people": 23, "days": 365, "upto": 3} ("upto": how many steps)')


# ---- SKY_LIGHT
def sky_problem(state):
    return None if state.get("kind", "day") in ("day", "evening", "both") else 'SKY_LIGHT "kind": "day", "evening" or "both"'


def sky_both(width, height):
    """Noon and evening, one above the other: the same light, a short way or a long way through the air."""
    up, D, half = is_tall(width, height), Drawing(width, height), (height - 20) / 2
    x0, x1, small = 130 if up else 200, width - (60 if up else 90), 26 if up else 32
    ends, rows = D.layer(), []
    for i, (name, share) in enumerate((("À midi", 0.3), ("Le soir", 1.0))):
        layer, y = (ends if i == 0 else D.layer()), 20 + half * i + half * 0.5
        start = x1 - (x1 - x0 - 70) * share
        layer.text(20, y - half * 0.33, name, size=small + 6, anchor="start", bold=True)
        layer.rect(start, y - half * 0.22, x1 - start, half * 0.44, fill=BLUE, c=None, sw=0, rx=8, op=0.14)
        layer.text((start + x1) / 2, y - half * 0.28, "peu d'air" if i == 0 else "beaucoup d'air", size=small, c="muted", bold=True)
        layer.circle(start - 60, y, 34, fill=ORANGE, c="ink", w=3)
        layer.line(start - 20, y, x1 - 26, y, c="muted", w=12)
        layer.circle(x1, y, 14, fill="ink", c="ink", w=0)
        layer.text(x1, y + 46, "toi", size=small - 2, bold=True)
        rows.append((start, y))
    last = D.layer()
    for i, (start, y) in enumerate(rows):
        reach = x1 - 30 if i == 0 else start + (x1 - start) * 0.55         # how far the blue goes on
        last.line(start - 20, y + 9, x1 - 26, y + 9, c=RED, w=7)
        last.line(start - 20, y - 7, reach, y - 7, c=BLUE, w=7)
        for k in range(2 if i == 0 else 4):
            px = start + (reach - start) * (k + 0.6) / (2.4 if i == 0 else 4.2)
            last.line(px, y - 10, px + 26, y - half * 0.19, c=BLUE, w=4, arrow=True)
        last.text((x0 + x1) / 2, y + half * 0.38, "il reste du bleu : ciel bleu" if i == 0 else "le bleu est perdu : ciel rouge", size=small + 2, c=BLUE if i == 0 else RED, bold=True)
    return D.out(says=["at noon the light goes through little air before it reaches you", "in the evening it goes through much more air",
                       "at noon there is blue left: the sky is blue; in the evening the blue is lost on the way: the sky is red"])


def sky_draw(state, width, height):
    """The light of the Sun through the air: its blue bounces everywhere, its red goes straight on; in the evening the way through the air is long."""
    if state.get("kind") == "both":
        return sky_both(width, height)
    evening, up, D, rng = state.get("kind", "day") == "evening", is_tall(width, height), Drawing(width, height), _Random(5)
    ground, small = height - 90, 26 if up else 32
    top = 210 if up else 190
    eye = (width * (0.86 if evening else 0.5), ground - 70)
    sun = (width * 0.10, ground - (130 if up else 120)) if evening else (width * 0.5, 66)
    start = (width * (0.2 if up else 0.16), sun[1]) if evening else (width * 0.5, top)
    left = start[0] if evening else 0            # in the evening the Sun is beyond the air, never in it
    one = D.layer()
    one.rect(left, top, width - left, ground - top, fill=BLUE, c=None, sw=0, rx=0, op=0.10)
    one.line(0, ground, width, ground, c="ink", w=6)
    one.text(left + 16, top + 40, "air", size=small, c="muted", anchor="start", bold=True)
    one.circle(*sun, 52 if up else 58, fill=ORANGE, c="ink", w=3)
    one.text(sun[0] + (0 if evening else 78), sun[1] + (-74 if evening else 12), "Soleil", size=small, anchor="middle" if evening else "start", bold=True)
    x, y = eye
    one.circle(x, y, 16, fill="ink", c="ink", w=0)
    one.line(x, y + 14, x, ground, c="ink", w=12)
    edge = (sun[0] + 66, sun[1]) if evening else (sun[0], sun[1] + 66)
    aim = (x - 26, y - 4) if evening else (x, y - 26)
    one.line(*edge, *start, c="ink", w=18)          # white, with a dark edge: it was grey while the voice says white
    one.line(*edge, *start, c="#FFFFFF", w=12)
    one.text(eye[0] + (0 if evening else 30), eye[1] - 40 if evening else eye[1] + 52, "toi", size=small, bold=True, anchor="middle" if evening else "start")
    says = ["the Sun low in the evening, its white light goes in sideways: a long way through the air to reach you" if evening else
            "the Sun high at noon, its white light comes down through the air: a short way to reach you"]
    two = D.layer()
    two.line(*start, *aim, c=RED, w=8, arrow=True)
    lost = 5 if evening else 4
    for k in range(lost):                       # on its way, the blue is thrown in every direction
        f = (k + 0.5) / lost * (0.62 if evening else 0.8)
        px, py = start[0] + (aim[0] - start[0]) * f, start[1] + (aim[1] - start[1]) * f
        for j in range(5):
            angle, reach = 2 * math.pi * (j + rng()) / 5, (70 if up else 100) + 60 * rng()
            ex, ey = px + reach * math.cos(angle) * (1.6 if not evening else 0.8), py + reach * math.sin(angle)
            ex, ey = min(max(ex, left + 20), width - 20), min(max(ey, top + 10), ground - 12)
            two.line(px, py, ex, ey, c=BLUE, w=4, arrow=True)
            two.anim("circle", {"cx": [px, ex], "cy": [py, ey], "opacity": [1, 1, 0]}, 1.8, loop=True, delay=0.1 * j, r=8, fill=BLUE)
    label = (width * 0.5, top - 26) if evening else (width * (0.5 if up else 0.78), top - 26)
    two.text(label[0] if not up or evening else width * 0.76, label[1], "le bleu part de tous côtés", size=small if not up or evening else 20, c=BLUE, bold=True)
    says.append("the air throws the blue light in every direction all along this long way; the red goes straight on" if evening else "the air throws the blue light in every direction; the red goes straight on")
    three = D.layer()
    three.rect(left, top, width - left, ground - top, fill=ORANGE if evening else BLUE, c=None, sw=0, rx=0, op=0.38)
    if not evening:                             # from the whole sky, not only from the Sun
        for dx, dy in ((-0.4, -150), (-0.36, -60), (0.4, -150), (0.36, -60)):
            sx, sy = x + dx * width, max(y + dy, top + 20)
            far = math.hypot(sx - x, sy - y)
            three.line(sx, sy, x + 34 * (sx - x) / far, y + 34 * (sy - y) / far, c=BLUE, w=6, arrow=True)
            three.anim("circle", {"cx": [sx, x], "cy": [sy, y], "opacity": [1, 1, 0]}, 1.6, loop=True, r=10, fill=BLUE)
    three.text(width / 2, ground + 62, "le bleu est perdu en route : il reste le rouge" if evening else "le bleu arrive de partout : ciel bleu", size=28 if up and not evening else 26 if up else 40, c=RED if evening else BLUE, bold=True)
    says.append("the blue is lost on the way: mostly red reaches your eyes, the sky looks red" if evening else "blue light reaches your eyes from everywhere: the whole sky looks blue")
    return D.out(says=says)


SKY_DOC = ('{"step": n} the first n layers: 1 the Sun, the air, somebody looking, 2 the air throws the blue every way, the red goes straight, 3 the colour the sky then has; '
           'initial_state {"kind": "day"} (Sun high, short way through the air: blue) or {"kind": "evening"} (Sun low, long way: red) or {"kind": "both"} (after the two: noon and evening one above the other, step 1 the short way, step 2 the long way, step 3 what is left of the blue)')


# ---- HIGH_ORBIT
EARTH, GM, GEO = 6371.0, 398600.44, 35786


def turn_time(height):
    """Seconds for one turn at that height (km)."""
    return 2 * math.pi * math.sqrt((EARTH + height) ** 3 / GM)


def orbit_problem(state):
    wrong = check_numbers(state, {"height": (200, 20000, False)})
    return "HIGH_ORBIT " + wrong + " (the low satellite, in km; the high one is always at 35 786 km)" if wrong else upto_problem(state, "HIGH_ORBIT", 3)


def orbit_draw(state, width, height):
    """Seen from above the North Pole, distances to scale: a day lasts 12 s, each satellite turns at its true pace."""
    low, upto, day = state.get("height", 400), state.get("upto", 3), 12.0
    up, D = is_tall(width, height), Drawing(width, height)
    cx, cy, big = (width / 2, 268, 250) if up else (380, height / 2, 306)
    k = big / (EARTH + GEO)
    small, tx, size = k * EARTH, 780, 28 if up else 38
    minutes = round(turn_time(low) / 60)
    pace = f"{minutes // 60} h {minutes % 60:02d}"
    frames = lambda radius, n, turns=1: ([cx + radius * math.sin(2 * math.pi * turns * i / n) for i in range(n + 1)], [cy - radius * math.cos(2 * math.pi * turns * i / n) for i in range(n + 1)])      # noqa: E731

    def row(layer, n, head, tail, colour):
        if up:
            layer.text(14, 566 + 44 * n, f"{head} : {tail}", size=26, c=colour, anchor="start", bold=True)
        else:
            layer.text(tx, 130 + 190 * n, head, size=size, c=colour, anchor="start", bold=True)
            layer.text(tx, 180 + 190 * n, tail, size=32, c="text", anchor="start")
    one = D.layer()
    one.circle(cx, cy, small, fill=BLUE, c="ink", w=3)
    xs, ys = frames(small * 0.82, 60)
    one.anim("circle", {"cx": xs, "cy": ys}, day, loop=True, delay=0, r=8, fill=RED)
    row(one, 0, "Une ville (en rouge)", "1 tour en 24 h", RED)
    says = ["the Earth seen from above the pole, it turns on itself: a town, in red, makes one turn in 24 hours"]
    ring = lambda layer, radius, c: layer.path([(cx + radius * math.cos(2 * math.pi * i / 90), cy + radius * math.sin(2 * math.pi * i / 90)) for i in range(91)], c=c, w=2, draw=False, dash=True)      # noqa: E731
    if upto > 1:
        two, radius = D.layer(), k * (EARTH + low)
        ring(two, radius, ORANGE)
        xs, ys = frames(radius, 48)
        two.anim("circle", {"cx": xs, "cy": ys}, day * turn_time(low) / 86400, loop=True, delay=0, r=9, fill=ORANGE, c="ink", w=2)
        row(two, 1, f"Satellite à {fr(low, 5)} km", f"1 tour en {pace}", ORANGE)
        says.append(f"a satellite {fr(low, 5)} km up goes round in {pace}: it passes over the town and leaves it behind")
    if upto > 2:
        three = D.layer()
        ring(three, big, GREEN)
        xs, ys = frames(big, 60)
        tx0, ty0 = frames(small * 0.82, 60)
        three.anim("line", {"x1": tx0, "y1": ty0, "x2": xs, "y2": ys}, day, loop=True, delay=0, with_layer=0, c=GREEN, w=3)
        three.anim("circle", {"cx": xs, "cy": ys}, day, loop=True, delay=0, with_layer=0, r=15, fill=GREEN, c="ink", w=3)
        row(three, 2, "Satellite à 35 786 km", "24 h, au-dessus de la ville" if up else "1 tour en 24 h : toujours au-dessus de la ville", GREEN)
        says.append("35 786 km up, one turn takes 24 hours, as long as the Earth: it stays above the same town all the time")
    return D.out(low_minutes=minutes, says=says)


ORBIT_DOC = ('{"step": n} the first n layers: 1 the Earth seen from above the pole, turning, a town on it, 2 a low satellite, many turns a day, its true time worked out, 3 the geostationary one, 35 786 km '
             'up, that turns with the town; initial_state {"height": 400 (km, the low one, 200 to 20000), "upto": 3} ("upto": how many steps)')

# ---- MEMORY_LOOP
def memory_problem(state):
    return upto_problem(state, "MEMORY_LOOP", 4)


def memory_draw(state, width, height):
    """Two inverters in a loop. What a step changes is drawn again on it, the old one leaves ("until": the layer that takes its place)."""
    upto, up, D = state.get("upto", 4), is_tall(width, height), Drawing(width, height)
    x0, x1, top, low = (70, 370, 150, 370) if up else (420, 960, 150, 430)
    lamp, size = ((560, 260) if up else (1270, 290)), 28 if up else 32
    says, stay = [], {}
    pushes = [None, 1, None, 0]                                   # what a finger does on each step
    for n, bit in list(enumerate((0, 1, 1, 0)))[:upto]:
        layer = D.layer()
        if n == 0:
            for y, away in ((top, 1), (low, -1)):                  # the two inverters, the upper one to the right, the lower one back
                cx = (x0 + x1) / 2
                layer.poly([(cx - 46 * away, y - 46), (cx - 46 * away, y + 46), (cx + 40 * away, y)], fill="card", op=1, c="ink", w=4)
                layer.circle(cx + 52 * away, y, 11, fill="card", c="ink", w=4)
                layer.text(cx, y - 62 if away > 0 else y + 88, "inverseur", size=size, bold=True)
            layer.line(x1, (top + low) / 2, lamp[0] - 50, lamp[1], c="muted", w=4)
        if n in (0, 1, 3):                                        # the values on the wires
            for key in stay:
                stay[key]["until"] = n
            left, right = (1 - bit, bit)
            colour = lambda v: GREEN if v else "muted"      # noqa: E731
            cx = (x0 + x1) / 2
            wires = [([(x0, low), (x0, top), (cx - 46, top)], left), ([(cx + 64, top), (x1, top), (x1, low), (cx + 46, low)], right), ([(cx - 64, low), (x0, low)], left)]
            made = [layer.path(points, c=colour(v), w=8 if v else 5, draw=False) for points, v in wires]
            for x, v in ((x0, left), (x1, right)):
                made.append(layer.circle(x, (top + low) / 2, 40, fill=GREEN if v else "card", c="ink", w=3))
                made.append(layer.text(x, (top + low) / 2 + 17, str(v), size=48, c="#FFFFFF" if v else "text", bold=True))
            made.append(layer.circle(*lamp, 50, fill=ORANGE if bit else "card", c="ink", w=4))
            made.append(layer.text(lamp[0], lamp[1] + 96, "allumée" if bit else "éteinte", size=size, c=ORANGE if bit else "muted", bold=True))
            stay = dict(enumerate(made))
        said_y = height - (150 if up else 60)
        if n:
            note.update(until=n)
        push = pushes[n]
        if push is not None:                                      # the push was told, « un doigt appuie », and never drawn (audit of 2026-12-26)
            pushed = layer.line(x1 + 118, (top + low) / 2 - 92, x1 + 40, (top + low) / 2 - 34, c=RED, w=12, arrow=True)
            pushed.update({"until": n + 1} if n + 1 < upto else {})
        note = layer.text(width / 2, said_y, ("la boucle garde le 0" if n == 0 else f"on appuie : on force un {push}" if push is not None else "on relâche : le 1 reste"),
                          size=32 if up else 42, c=RED if push is not None else GREEN if n else "text", bold=True)
        says.append(["two inverters in a loop, each one gives the other its value back: the circuit holds a 0, the lamp is off",
                     "a red arrow pushes on the wire: it is forced to 1, the other inverter follows, the lamp lights",
                     "the arrow is gone, nothing pushes any more: the loop still gives itself the 1 back, the circuit remembers",
                     "another push, the red arrow again, forces it back to 0: the lamp goes off, and the circuit now remembers the 0"][n])
    return D.out(says=says)


MEMORY_DOC = ('{"step": n} the first n layers: 1 two inverters in a loop that hold a 0, a lamp shows the value, 2 a push forces a 1, 3 the push is over and the 1 stays: it remembers, 4 a push puts it back to 0; '
              'initial_state {"upto": 4} ("upto": how many steps, 1 to 4: fewer in a first scene, then the next ones)')


# ---- SOUND_STEPS
def sound_problem(state):
    if state.get("bits", 4) not in (3, 4):
        return 'SOUND_STEPS "bits": 3 or 4'
    return upto_problem(state, "SOUND_STEPS", 3)


def sound_draw(state, width, height):
    bits, upto, up, D = int(state.get("bits", 4)), state.get("upto", 3), is_tall(width, height), Drawing(width, height)
    count, most, x0, x1, base, tall = 8, 2 ** bits - 1, 20 if up else 90, width - (20 if up else 90), height - (170 if up else 120), 380 if up else 400
    codes = [round(most / 2 + most / 2 * math.sin(2 * math.pi * k / count) + 1e-6) for k in range(count)]
    step, k = (x1 - x0) / count, tall / most
    one = D.layer()
    one.line(x0, base, x1, base, c="muted", w=4)
    for n, code in enumerate(codes):
        one.text(x0 + step * (n + 0.5), base + (40 + 34 * (n % 2) if up else 44), format(code, f"0{bits}b"), size=27 if up else 38, bold=True)
    one.text(width / 2, height - (50 if up else 24), "des nombres, écrits avec des 0 et des 1", size=28 if up else 32, c="muted", bold=True)
    says = [f"a row of numbers written with 0s and 1s, {bits} digits each: the sound as a file keeps it (only the numbers are drawn, no phone)"]
    if upto > 1:
        two = D.layer()
        for n, code in enumerate(codes):
            two.rect(x0 + step * n + 4, base - k * code - 3, step - 8, k * code + 3, fill=BLUE, c=BLUE, sw=0, rx=3)["delay"] = 0.2 * n
        two.text(width / 2, 40, "plus le nombre est grand, plus la tension est haute", size=30, c=BLUE, bold=True) if not up else two.text(width / 2, 40, "grand nombre, haute tension", size=30, c=BLUE, bold=True)
        says.append("each number becomes a voltage, one after the other: a large number, a high voltage: stairs")
    if upto > 2:
        three = D.layer()
        wave = [(x0 + (x1 - x0) * q / 160, base - k * (most / 2 + most / 2 * math.sin(2 * math.pi * (q / 160 * count - 0.5) / count))) for q in range(161)]
        three.path(wave, c=ORANGE, w=9)
        three.anim("circle", {"cx": [p[0] for p in wave[::4]], "cy": [p[1] for p in wave[::4]]}, 3, loop=True, delay=1.2, r=14, fill=ORANGE, c="ink", w=3)
        three.text(width / 2, 90 if up else 84, "les marches lissées : une onde, un son", size=28 if up else 34, c=ORANGE, bold=True)
        says.append("the stairs are smoothed: a smooth wave: a sound (the wave alone is drawn, no earphone)")
    return D.out(codes=codes, says=says)


SOUND_DOC = ('{"step": n} the first n layers: 1 a row of 8 binary numbers, 2 each one becomes a voltage: stairs, 3 the stairs smoothed into a wave, the sound; '
             'initial_state {"bits": 4 (3 or 4), "upto": 3} ("upto": how many steps, 1 to 3: fewer in a first scene, then the next ones)')


# ---- THREE_DOORS
def doors_problem(state):
    return upto_problem(state, "THREE_DOORS", 4)


def doors_draw(state, width, height):
    upto, up, D = state.get("upto", 4), is_tall(width, height), Drawing(width, height)
    w, h, gap, y = (150, 240, 40, 110) if up else (210, 330, 110, 110)
    x0, small = (width - 3 * w - 2 * gap) / 2, 28 if up else 34
    X = lambda n: x0 + n * (w + gap)      # noqa: E731
    one = D.layer()
    for n in range(3):
        door = one.rect(X(n), y, w, h, fill=BLUE if n else GREEN, c="ink", sw=4, rx=6)
        knob, name = one.circle(X(n) + w - 24, y + h / 2 + 30, 9, fill=ORANGE, c="ink", w=2), one.text(X(n) + w / 2, y + 74, str(n + 1), size=56, c="#FFFFFF", bold=True)
        if n == 2 and upto > 1:
            for item in (door, knob, name):
                item["until"] = 1
    one.text(X(0) + w / 2, y - 26, "ton choix", size=small, c=GREEN, bold=True)
    low = y + h + (52 if up else 58)
    one.text(X(0) + w / 2, low, "1 sur 3", size=small + 6, c=GREEN, bold=True)
    pair = [one.line(X(1), low - 36, X(2) + w, low - 36, c=BLUE, w=5), one.text((X(1) + X(2) + w) / 2, low + 6, "2 sur 3", size=small + 6, c=BLUE, bold=True)]
    says = ["three closed doors, one of them wins (nothing is seen behind); you choose door 1: 1 chance out of 3 for it, 2 out of 3 for the two others together"]
    if upto > 1:
        two = D.layer()
        two.rect(X(2), y, w, h, fill="card", c="ink", sw=4, rx=6)
        two.text(X(2) + w / 2, y + h / 2, "perdu", size=small + 4, c=RED, bold=True)
        two.text(X(2) + w / 2, y - 26, "ouverte", size=small, c=RED, bold=True)
        says.append("door 3 opens, empty: always a losing door, never yours, because the host knows (the host is not drawn)")
    if upto > 2:
        for item in pair:
            item["until"] = 2
        three = D.layer()
        three.text(X(1) + w / 2, low, "2 sur 3", size=small + 12, c=BLUE, bold=True)
        three.path([(X(1) - 9, y - 9), (X(1) + w + 9, y - 9), (X(1) + w + 9, y + h + 9), (X(1) - 9, y + h + 9)], c=ORANGE, w=8, close=True, draw=False)
        says.append("your door still has 1 chance out of 3; the 2 out of 3 are now all on door 2")
    if upto > 3:
        four = D.layer()
        four.text(width / 2, height - (80 if up else 28), "Changer : gagné 2 fois sur 3", size=38 if up else 46, c=ORANGE, bold=True)
        says.append("so changing wins 2 times out of 3")
    return D.out(says=says)


DOORS_DOC = ('{"step": n} the first n layers: 1 three doors, yours has 1 chance out of 3, the two others 2 out of 3 together, 2 the host opens a losing one, 3 the 2 out of 3 are all on the last door, '
             '4 changing wins 2 times out of 3; initial_state {"upto": 4} ("upto": how many steps, 1 to 4: fewer in a first scene, then the next ones; the car and the empty door are said, no goat is drawn)')

# ---- EVAPORATION
def evaporation_problem(state):
    wrong = check_numbers(state, {"from": (-20, 100, False), "to": (-60, 99, False)})
    if wrong:
        return "EVAPORATION " + wrong
    if state.get("to", 30) >= state.get("from", 33):
        return 'EVAPORATION "to": the surface\'s temperature at the end, lower than "from"'
    if "peau" in str(state.get("surface", "La peau")).lower() and not 28 <= state.get("from", 33) <= 38:
        return 'EVAPORATION "from": the skin is at about 33 °C (28 to 38)'
    if not all(short_text(state.get(k), 16) for k in ("surface", "liquid")):
        return 'EVAPORATION "surface" and "liquid": their names, 16 characters at most ("La peau", "L\'alcool")'
    return upto_problem(state, "EVAPORATION", 4)


def evaporation_draw(state, width, height):
    """A liquid lying on a surface: its fastest particles fly away, those left are slower on average, so it is colder and takes heat from the surface."""
    upto, up, D = state.get("upto", 4), is_tall(width, height), Drawing(width, height)
    warm, cool = state.get("from", 33), state.get("to", 30)
    left, right, top, floor, deep = (20, width - 20, 250, 400, 110) if up else (250, 1250, 300, 440, 120)
    size, says, rng = 26 if up else 32, [], _Random(5)
    one = D.layer()
    one.rect(left, floor, right - left, deep, fill=ORANGE, c="ink", sw=3, rx=6, op=0.85)
    one.rect(left, top, right - left, floor - top, fill=BLUE, c=BLUE, sw=3, rx=6, op=0.18)
    box = (left + 8, top + 8, right - left - 16, floor - top - 16)
    one.particles(box, n=16 if up else 26, speed=45, radius=9, c=BLUE, seed=4)
    fast = one.particles(box, n=5 if up else 8, speed=260, radius=9, c=RED, seed=9)
    one.text(left, top - 22, state.get("liquid") or "Le liquide", size=size, c=BLUE, anchor="start", bold=True)
    one.text(left + 20, floor + deep / 2 + 12, state.get("surface") or "La surface", size=size, c="#FFFFFF", anchor="start", bold=True)
    before = one.text(right - 20, floor + deep / 2 + 12, f"{fr(warm, 3)} °C", size=size + 8, c="#FFFFFF", anchor="end", bold=True)
    says.append(f"a thin layer of liquid lies on a surface at {fr(warm, 3)} °C; its particles all move, a few are much faster than the others (red)")
    if upto > 1:
        fast["until"] = 1
        two = D.layer()
        for i in range(6 if up else 10):
            x = left + (right - left) * (0.3 + 0.65 * (i + 0.5) / (6 if up else 10))
            two.anim("circle", {"cx": [x, x + 60 * (rng() - 0.5)], "cy": [top - 62, 80 + 30 * rng()], "opacity": [1, 1, 0]}, 2.2, loop=True, delay=0.25 * i, r=9, fill=RED)
        two.text(width / 2, 44, "les plus rapides s'envolent", size=size, c=RED, bold=True)
        says.append("the fastest particles leave the liquid and fly away into the air: it evaporates")
    if upto > 2:
        three = D.layer()
        three.text(right, top - 22, "celles qui restent : plus lentes en moyenne", size=size if not up else 21, c=BLUE, anchor="end", bold=True)
        says.append("the particles left still have various speeds, but are slower on average: the liquid is now colder")
    if upto > 3:
        four = D.layer()
        before["until"] = 3
        for x in (0.42, 0.55, 0.68):
            x = left + (right - left) * x
            four.line(x, floor + deep - 14, x, floor - 34, c="ink", w=9, arrow=True)
        four.text(right - 20, floor + deep / 2 + 12, f"{fr(cool, 3)} °C", size=size + 8, c="#FFFFFF", anchor="end", bold=True)
        four.text(width / 2, floor + deep + 56, f"la chaleur monte dans le liquide : {fr(warm, 3)} → {fr(cool, 3)} °C", size=size if not up else 25, c="text", bold=True)
        says.append(f"heat goes from the surface up into the colder liquid: the surface cools from {fr(warm, 3)} to {fr(cool, 3)} °C")
    return D.out(says=says)


EVAPORATION_DOC = ('{"step": n} the first n layers: 1 a liquid on a surface, its particles, a few faster ones, 2 the fastest fly away, 3 those left are slower on average (never « only the slow ones »): the liquid is colder, 4 it takes heat from the '
                   'surface, which cools; initial_state {"surface": "La peau", "liquid": "L\'alcool", "from": 33, "to": 30 (°C, the surface before and after), "upto": 4} (sweat, alcohol on the skin; '
                   'a fridge is HEAT_PUMP, that shows its fluid evaporating with its own figures; "upto": how many steps, 1 to 4: fewer in a first scene, then the next ones)')

# ---- TIDE_PULL
def tide_problem(state):
    return upto_problem(state, "TIDE_PULL", 4)


def tide_draw(state, width, height):
    """The instrument TIDES said nothing of its steps to the writer, and could hold two scenes only: the middle one, the three pulls, became a field of vectors (trials « marée », 2026-12-25)."""
    upto, up, D, says = state.get("upto", 4), is_tall(width, height), Drawing(width, height), []
    x, y, earth, water, moon, far = (230, 330, 88, 122, (575, 34), 26) if up else (560, 320, 125, 168, (1330, 62), 34)
    size, wide, high = 24 if up else 30, water * 1.42, water * 0.86

    def globe(layer):
        layer.circle(x, y, earth, fill=GREEN, c="ink", w=3)
        return layer.text(x, y - earth * 0.45, "Terre", size=size, c="#FFFFFF", bold=True)
    one = D.layer()
    calm = [one.circle(x, y, water, fill=BLUE, c=BLUE, w=3, op=0.35)]
    globe(one)
    one.circle(moon[0], y, moon[1], fill="card", c="ink", w=3)
    one.text(moon[0], y + moon[1] + 40, "Lune", size=size, bold=True)
    calm.append(one.text(x, y - water - 22, "l'océan", size=size, c=BLUE, bold=True))
    says.append("the Earth with its ocean all around, as deep everywhere, and the Moon on the right")
    points = [(x - water + 8, "faible"), (x, "moyenne"), (x + water - 8, "forte")]
    if upto > 1:
        two, pulls = D.layer(), []
        for (px, name), long in zip(points, (0.32, 0.55, 0.8)):
            pulls += [two.circle(px, y, 9, fill=RED, c=RED), two.line(px, y, px + long * water, y, c=RED, w=9, arrow=True), two.text(px, y + water + far + 16, name, size=size, c=RED, bold=True)]
        pulls.append(two.text(x, y + water + 2 * far + 34, "la traction de la Lune (écarts agrandis)", size=size, c=RED, bold=True))
        says.append("the Moon pulls the near water hard, the Earth less, the far water even less: three arrows, a long, a middle and a short one (the gaps made bigger than they are)")
    if upto > 2:
        for item in calm + pulls:
            item["until"] = 2
        three = D.layer()
        three.path([(x + wide * math.cos(math.pi * k / 36), y + high * math.sin(math.pi * k / 36)) for k in range(72)], c=BLUE, w=4, fill=BLUE, op=0.35, close=True, draw=False)
        globe(three)
        for way in (-1, 1):
            three.line(x + way * (earth + 6), y, x + way * (wide + far), y, c=ORANGE, w=10, arrow=True)
        three.text(x, y + water + far + 16, "l'eau proche part devant, l'eau lointaine reste en arrière" if not up else "l'eau proche part devant,", size=size, c=ORANGE, bold=True)
        if up:
            three.text(x, y + water + far + 48, "l'eau lointaine reste en arrière", size=size, c=ORANGE, bold=True)
        says.append("compared with the centre of the Earth, the near water goes ahead and the far water stays behind: the ocean is stretched on both sides, two bulges")
    if upto > 3:
        four = D.layer()
        turn = [2 * math.pi * k / 48 for k in range(49)]
        four.anim("circle", {"cx": [x + earth * math.cos(a) for a in turn], "cy": [y - earth * math.sin(a) for a in turn]}, 8, loop=True, delay=0, r=15 if not up else 12, fill=RED, c="#FFFFFF", w=3)
        four.text(x, y - high - 20, "marée basse", size=size, c="text", bold=True)
        four.text(x, y + water + far + (90 if up else 62), "un port fait un tour par jour : 2 marées hautes" if not up else "un tour par jour : 2 marées hautes", size=size, c=RED, bold=True)
        says.append("a harbour (red dot) turns with the Earth once a day: in this simplified picture it goes through both bulges, two high tides (most coasts have two, not all), and low tide in between")
    return D.out(says=says)


TIDE_DOC = ('{"step": n} the first n layers: 1 the Earth, its ocean, the Moon, 2 the pull of the Moon: strong on the near water, middle on the Earth, weak on the far water, 3 the ocean stretched on both sides, '
            '4 the Earth turns: two high tides a day; initial_state {"upto": 4} ("upto": how many steps, 1 to 4: fewer in a first scene, then the next ones)')

# ---- HIGH_LOW
def high_low_problem(state):
    wrong = check_numbers(state, {"low": (100, 600, False), "high": (200, 1500, False)})
    if wrong:
        return "HIGH_LOW " + wrong
    low, high = state.get("low", 200), state.get("high", 800)
    if low % 100 or high % 100 or high < 1.5 * low:
        return 'HIGH_LOW "low" and "high": two notes in whole hundreds of Hz, "high" at least 1.5 times "low" (200 and 800)'
    return upto_problem(state, "HIGH_LOW", 3)


def high_low_draw(state, width, height):
    """« Un son aigu, des vagues rapprochées » was said over waves on water that never changed (trial « sirene », 2026-12-26): no drawing compared two notes."""
    low, high, upto, up, D, says = state.get("low", 200), state.get("high", 800), state.get("upto", 3), is_tall(width, height), Drawing(width, height), []
    left, right, size = (20, width - 20, 27) if up else (250, 1250, 34)
    rows = ((0.24 * height, low, BLUE, "Son grave"), (0.62 * height, high, RED, "Son aigu"))
    for y, hertz, colour, name in rows[:max(1, min(upto, 2))]:
        layer, count = D.layer(), int(hertz / 100)
        layer.line(left, y, right, y, c="muted", w=2, dash=True)
        layer.path([(left + (right - left) * k / 480, y - 0.085 * height * math.sin(2 * math.pi * count * k / 480)) for k in range(481)], c=colour, w=6)
        layer.text(left, y - 0.115 * height, f"{name} : {fr(hertz, 4)} Hz", size=size, c=colour, anchor="start", bold=True)
        layer.text(right, y + 0.15 * height, f"{count} vibration{'s' if count > 1 else ''} en 1/100 de seconde", size=size - 4, c=colour, anchor="end", bold=True)
        says.append(f"{'a low' if hertz == low else 'a high'} sound, {fr(hertz, 4)} Hz: the air vibrates {count} time(s) in a hundredth of a second" + ("" if hertz == low else ", in the same width: the waves are closer together"))
    if upto > 2:
        D.layer().text(width / 2, height * 0.93, "Plus de vibrations par seconde : plus aigu", size=size + (0 if up else 6), c=ORANGE, bold=True)
        says.append("more vibrations each second, that is a higher frequency: a higher note")
    return D.out(says=says)


HIGH_LOW_DOC = ('{"step": n} the first n layers: 1 a low sound, its vibrations in 1/100 of a second, 2 a high sound under it, in the same time: more vibrations, closer together, 3 more vibrations per second, higher note; '
                'initial_state {"low": 200, "high": 800 (Hz, whole hundreds), "upto": 3} ("upto": how many steps, 1 to 3)')

# ---- HEAT_PUMP
def pump_problem(state):
    wrong = check_numbers(state, {"from": (-10, 40, False), "to": (-30, 39, False), "warm": (-10, 50, False), "taken": (1, 9, False), "work": (1, 9, False)})
    if wrong:
        return "HEAT_PUMP " + wrong
    if state.get("to", 4) >= state.get("from", 20):
        return 'HEAT_PUMP "to": the temperature inside at the end, lower than "from"'
    if state.get("taken", 3) < state.get("work", 1):
        return 'HEAT_PUMP "taken": the heat taken inside for "work" of electricity, at least as much (3 for 1)'
    if not all(short_text(state.get(k), 12) for k in ("inside", "outside")):
        return 'HEAT_PUMP "inside" and "outside": two places, 12 characters at most ("Frigo", "Cuisine")'
    return upto_problem(state, "HEAT_PUMP", 6)


def pump_draw(state, width, height):
    """How a fridge makes cold: the plan asked for this circuit in so many words, found none, and took a pressure-volume graph (trials « frigo », 2026-12-26)."""
    upto, up, D, says = state.get("upto", 6), is_tall(width, height), Drawing(width, height), []
    before, after, warm, taken, work = state.get("from", 20), state.get("to", 4), state.get("warm", 25), state.get("taken", 3), state.get("work", 1)
    inside, outside = state.get("inside") or "Frigo", state.get("outside") or "Cuisine"
    a, b, c, d, top, low = (10, 262, 378, 630, 150, 500) if up else (120, 640, 860, 1380, 140, 520)
    left, right, high, deep, r_ = (190, 450, 235, 415, 36) if up else (500, 1000, 235, 425, 48)
    size, small, mid, y = 24 if up else 32, 20 if up else 28, width / 2, (high + deep) / 2
    one = D.layer()
    one.rect(a, top, b - a, low - top, fill=BLUE, c=BLUE, sw=4, rx=8, op=0.14)
    one.rect(c, top, d - c, low - top, fill=ORANGE, c=ORANGE, sw=4, rx=8, op=0.14)
    one.text((a + b) / 2, top - 18, inside, size=size + 2, c=BLUE, bold=True)
    one.text((c + d) / 2, top - 18, outside, size=size + 2, c=ORANGE, bold=True)
    at_first = one.text(a + 20, low - 22, f"{fr(before, 3)} °C", size=size + 6, c=BLUE, anchor="start", bold=True)
    one.text(d - 20, low - 22, f"{fr(warm, 3)} °C", size=size + 6, c=ORANGE, anchor="end", bold=True)
    one.path([(left, high), (right, high), (right, deep), (left, deep)], c="ink", w=12, close=True, draw=False)
    says.append(f"two places: {inside} at {fr(before, 3)} °C and {outside} at {fr(warm, 3)} °C, and a closed pipe that goes through both, with a fluid in it")
    if upto > 1:
        two = D.layer()
        two.line(a + 24, y, left - 16, y, c=RED, w=10, arrow=True)
        two.text((a + left) / 2, y - 24, "chaleur", size=size, c=RED, bold=True)
        two.text((a + left) / 2, y + 44, "le fluide s'évapore" if not up else "il s'évapore", size=small, c=BLUE, bold=True)
        says.append(f"the cold fluid takes heat from {inside}, and becomes a gas (it evaporates)")
    if upto > 2:
        three = D.layer()
        three.circle(mid, high, r_, fill="card", c=GREEN, w=6)
        three.line(mid, high - r_ - 62, mid, high - r_ - 8, c=GREEN, w=9, arrow=True)
        three.text(mid, high - r_ - 78, "électricité", size=size, c=GREEN, bold=True)
        three.text(mid, high + r_ + 34, "compresseur", size=size - 2 if not up else 20, c=GREEN, bold=True)
        ring = [(left, deep), (left, high), (right, high), (right, deep), (left, deep)]
        long = 2 * (right - left + deep - high)
        turn, steps = [], 40
        for k in range(steps + 1):
            far = long * k / steps
            for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
                side = abs(x1 - x0) + abs(y1 - y0)
                if far <= side + 1e-6:
                    turn.append((x0 + (x1 - x0) * far / side, y0 + (y1 - y0) * far / side))
                    break
                far -= side
        for k in range(4):
            path = turn[k * 10:-1] + turn[:k * 10 + 1]
            three.anim("circle", {"cx": [p[0] for p in path], "cy": [p[1] for p in path]}, 6, loop=True, delay=0, r=10 if not up else 8, fill="#FFFFFF", c=GREEN, w=4)
        says.append("electricity runs the compressor: it squeezes the gas, which becomes hotter than the room, and makes the fluid go round")
    if upto > 3:
        four = D.layer()
        four.line(right + 16, y, d - 24, y, c=RED, w=14, arrow=True)
        four.text((right + d) / 2, y - 26, "chaleur", size=size, c=RED, bold=True)
        four.text((right + d) / 2, y + 44, "il se liquéfie", size=small, c=ORANGE, bold=True)
        says.append(f"the hot gas gives its heat up to {outside} and becomes liquid again")
    if upto > 4:
        five = D.layer()
        five.path([(mid - 26, deep - 20), (mid + 26, deep + 20), (mid + 26, deep - 20), (mid - 26, deep + 20)], c=BLUE, w=5, fill="card", close=True, draw=False)
        five.text(mid, deep + 54, "détente : il refroidit", size=small, c=BLUE, bold=True)
        says.append("the liquid goes through a very narrow passage: its pressure drops, it becomes very cold, and the tour starts again")
    if upto > 5:
        at_first["until"] = 5
        six = D.layer()
        six.text(a + 20, low - 22, f"{fr(after, 3)} °C", size=size + 6, c=BLUE, anchor="start", bold=True)
        lines = [f"Exemple : pour {fr(work, 3)} J d'électricité,", f"{fr(taken, 3)} J pris dedans, {fr(taken + work, 3)} J rejetés dehors"]      # « 3 J + 1 J = 4 J » beside 20 → 4 °C read as what the whole cooling takes (two revisions, 2026-12-26)
        for j, line in enumerate(lines if up else [" ".join(lines)]):
            six.text(mid, low + (50 if up else 62) + 34 * j, line, size=size + 2, c="text", bold=True)
        says.append(f"{inside} goes from {fr(before, 3)} to {fr(after, 3)} °C: no cold is made, heat is moved; an example of the exchange, not the total of this cooling: for {fr(work, 3)} J of electricity, {fr(taken, 3)} J taken inside, {fr(taken + work, 3)} J given up outside")
    return D.out(says=says)


PUMP_DOC = ('{"step": n} the first n layers: 1 the inside, the outside and the closed pipe, 2 the fluid takes heat inside and evaporates, 3 electricity runs the compressor, the fluid goes round, 4 the hot gas gives the heat up outside and becomes liquid, '
            '5 the narrow passage where it drops in pressure and gets cold, 6 the inside is colder, and the count: heat taken + electricity = heat given up; initial_state {"inside": "Frigo", "outside": "Cuisine", "from": 20, "to": 4 (°C inside, before and after), "warm": 25 (°C outside), '
            '"taken": 3, "work": 1 (J: for 1 J of electricity, 3 J of heat moved), "upto": 6} (a fridge, a freezer, an air conditioner; "upto": how many steps, 1 to 6: fewer in a first scene, then the next ones)')

# ---- EARDRUM
def eardrum_problem(state):
    wrong = check_numbers(state, {"depth": (1, 40, False)})
    return "EARDRUM " + wrong if wrong else upto_problem(state, "EARDRUM", 4)


def eardrum_draw(state, width, height):
    """The plan said « le tympan se courbe », no drawing had an eardrum: refused three times (trial « plongeur », 2026-12-26)."""
    depth, upto, up, D, says = state.get("depth", 2), state.get("upto", 4), is_tall(width, height), Drawing(width, height), []
    bar = 1 + depth / 10
    a, drum, b, top, low = (14, 330, 626, 210, 470) if up else (150, 760, 1330, 170, 490)
    size, mid, bend = 27 if up else 34, (top + low) / 2, 58 if up else 90
    skin = lambda deep: [(drum + deep * math.cos(math.pi * (k / 24 - 0.5)), top + (low - top) * k / 24) for k in range(25)]      # noqa: E731
    one = D.layer()
    one.rect(drum, top, b - drum, low - top, fill=ORANGE, c=None, sw=0, rx=0, op=0.16)
    for y in (top, low):
        one.line(a, y, b, y, c="ink", w=7)
    one.line(b, top, b, low, c="ink", w=7)
    one.text((a + drum) / 2, top - 24, "conduit de l'oreille", size=size, c="text", bold=True)
    one.text((drum + b) / 2 + (20 if up else 0), top - 24, "oreille moyenne : air", size=size, c=ORANGE, bold=True)
    flat = [one.path(skin(0), c=RED, w=10, draw=False), one.text(drum, low + 48, "tympan", size=size, c=RED, bold=True)]
    calm = [one.text((a + drum) / 2, mid + 12, "1 bar", size=size + 8, c="text", bold=True)]
    one.text((drum + b) / 2 + bend / 2, mid + 12, "1 bar", size=size + 8, c=ORANGE, bold=True)
    says.append("the ear at the surface: air on both sides of the eardrum, a thin skin, 1 bar on each side: it stays flat")
    if upto > 1:
        for item in calm:
            item["until"] = 1
        two = D.layer()
        two.rect(a, top + 4, drum - a - 6, low - top - 8, fill=BLUE, c=None, sw=0, rx=0, op=0.25)
        two.text((a + drum) / 2 - 20, mid - 52, f"eau à {fr(depth, 3)} m", size=size, c=BLUE, bold=True)
        strong = [two.text((a + drum) / 2 - 20, mid + 6, f"{fr(bar, 3)} bar", size=size + 8, c=BLUE, bold=True)]
        two.line(a + 60, mid + 56, drum - 22, mid + 56, c=BLUE, w=14, arrow=True)
        says.append(f"{fr(depth, 3)} m down, water fills the canal: it presses with about {fr(bar, 3)} bar, the air behind is still at about 1 bar")
    if upto > 2:
        for item in flat[:1]:
            item["until"] = 2
        three = D.layer()
        hurt = [three.path(skin(bend), c=None, w=0, fill=BLUE, op=0.3, close=True, draw=False), three.path(skin(bend), c=RED, w=10, draw=False),
                three.text(width / 2, low + (104 if up else 112), "poussé vers l'intérieur, il s'étire : douleur", size=size, c=RED, bold=True)]
        says.append("the push is stronger outside: the eardrum bends inwards and is stretched, that is the pain (the bend is drawn bigger than it is)")
    if upto > 3:
        for item in hurt:
            item["until"] = 3
        four = D.layer()
        four.path(skin(0), c=GREEN, w=10, draw=False)
        four.line(b - 90, low + 92, b - 90, low + 12, c=GREEN, w=12, arrow=True)
        four.text(b - 120, low + (104 if up else 92), "air qu'on ajoute", size=size, c=GREEN, anchor="end", bold=True)
        four.text((drum + b) / 2 + bend / 2, mid + 66, f"→ {fr(bar, 3)} bar", size=size + 4, c=GREEN, bold=True)
        says.append(f"air is added behind the eardrum, a green arrow (it comes from the back of the nose when the diver blows gently, nose pinched; no nose is drawn): about {fr(bar, 3)} bar on both sides, it is flat again")
    return D.out(says=says)


EARDRUM_DOC = ('{"step": n} the first n layers: 1 the ear canal, the eardrum, the air behind it: 1 bar on both sides, 2 water in the canal presses harder, 3 the eardrum bends inwards: pain, 4 the diver sends air behind it: flat again; '
               'initial_state {"depth": 2 (metres, 1 to 40), "upto": 4} ("upto": how many steps, 1 to 4: fewer in a first scene, then the next ones)')


# ---- RAINDROP
def raindrop_problem(state):
    return upto_problem(state, "RAINDROP", 6)


def in_drop(x, y, radius, index, hit=0.86):
    """A ray going right into a round drop: where it enters, bounces and leaves, and the way it leaves (the real laws: refraction, one reflection, refraction)."""
    entry = math.asin(hit)
    inside = math.asin(hit / index)
    first = math.pi - entry                                # the angles of the three points, seen from the centre (y up)
    second = first - (math.pi - 2 * inside)
    third = second - (math.pi - 2 * inside)
    at = lambda t: (x + radius * math.cos(t), y - radius * math.sin(t))      # noqa: E731
    way = third - entry                                    # leaves on the other side of the normal
    return at(first), at(second), at(third), (math.cos(way), -math.sin(way))


def raindrop_draw(state, width, height):
    """A rainbow had no drawing: a glass ball on a bench, in 8 scenes, was invented for it (trial « arcenciel », 2026-12-26)."""
    upto, up, D, says = state.get("upto", 6), is_tall(width, height), Drawing(width, height), []
    x, y, radius, size = (440, 200, 130, 27) if up else (980, 210, 160, 34)
    violet, shades = "#7C3AED", ((RED, 1.30), ("#7C3AED", 1.38))      # the gap of the two colours is made bigger: 1.331 and 1.343 in water
    goes = [(c, *in_drop(x, y, radius, n)) for c, n in shades]
    start, items = goes[0][1], []
    one = D.layer()
    items += [one.circle(x, y, radius, fill=BLUE, c=BLUE, w=5, op=0.16), one.line(10 if up else 120, start[1], start[0], start[1], c="ink", w=16), one.line(12 if up else 122, start[1], start[0] - 2, start[1], c="#FFFFFF", w=10),
              one.text(10 if up else 120, start[1] - 26, "lumière blanche" if up else "lumière blanche du Soleil", size=size, c="text", anchor="start", bold=True), one.text(x, y - radius - 14, "goutte de pluie", size=size, c=BLUE, bold=True)]
    says.append("a ray of sunlight, drawn white, reaches a raindrop, near its top")
    if upto > 1:
        two = D.layer()
        items += [two.line(*start, *back, c=c, w=7) for c, _, back, _, _ in goes]
        says.append("entering the water, the light bends, and each colour bends by its own amount: red less, violet more (the gap is drawn bigger than it is)")
    if upto > 2:
        three = D.layer()
        items += [three.line(*back, *leave, c=c, w=7) for c, _, back, leave, _ in goes]
        says.append("a part of the light bounces off the back of the drop")
    if upto > 3:
        four = D.layer()
        for (c, _, _, leave, way), name, long in zip(goes, ("rouge : 42°", "violet : 40°"), (0.98, 1.0)):
            far = (height - 60 - leave[1]) / way[1] * long if c == RED else min((leave[0] - (60 if up else 240)) / -way[0], (height - 120 - leave[1]) / way[1])
            end = (leave[0] + far * way[0], leave[1] + far * way[1])
            items += [four.line(*leave, *end, c=c, w=9, arrow=True),
                      four.text(end[0] + (34 if c == RED else -4), end[1] + (4 if c == RED else -34), name, size=size, c=c, anchor="start" if c == RED else "middle" if up else "end", bold=True)]
        says.append("it leaves towards the ground, the colours apart: red at about 42° from the line of the sunlight, violet at about 40° (for the ray drawn)")
    if upto > 4:
        for item in items:
            item["until"] = 4
        five, items = D.layer(), []
        eye, wide = (70, height - 90) if up else (330, height - 100), 440 if up else 880
        for c, tall_, name in ((RED, 0.80, "rouge" if up else "goutte haute : rouge"), (violet, 0.42, "violet" if up else "goutte basse : violet")):
            drop = (eye[0] + wide, eye[1] - tall_ * (height - 160))
            items += [five.line(20 if up else 120, drop[1], drop[0] - 24, drop[1], c="muted", w=5, dash=True), five.line(drop[0] - 14, drop[1] + 14, eye[0] + 26, eye[1] - 12, c=c, w=8, arrow=True),
                      five.circle(*drop, 24, fill=BLUE, c=BLUE, w=4, op=0.5)]
            items.append(five.text(drop[0] + 40, drop[1] - 38, name, size=size, c=c, anchor="end" if up else "middle", bold=True))
        items += [five.circle(*eye, 20, fill="card", c="ink", w=5), five.circle(*eye, 8, fill="ink", c="ink", w=0),
                  five.text(eye[0], eye[1] + 56, "œil, dos au Soleil", size=size, c="text", anchor="start" if up else "middle", bold=True)]
        says.append("the eye, its back to the Sun, gets mostly red from the higher drop and mostly violet from the lower one (the gap is drawn bigger than it is)")
    if upto > 5:                               # asked four times by the review: « l'arc manque » (trial « arcenciel », 2026-12-26)
        for item in items:
            item["until"] = 5
        six = D.layer()
        mid, ground, wide, band = width / 2, height - 90, min(width / 2 - 20, height - 150), 15 if up else 24
        for n, shade in enumerate((RED, ORANGE, "#EAB308", GREEN, BLUE, violet)):
            far = wide - band * (n + 0.5)
            six.path([(mid + far * math.cos(math.pi * q / 60), ground - far * math.sin(math.pi * q / 60)) for q in range(61)], c=shade, w=band)
        six.line(10, ground, width - 10, ground, c="ink", w=5)
        six.circle(mid, ground - 62, 15, fill="ink", c="ink", w=0)
        six.line(mid, ground - 46, mid, ground - 4, c="ink", w=14)
        six.text(mid, ground + 52, "toutes les gouttes à 42° : un arc rouge", size=size, c=RED, bold=True)
        says.append("the arc itself above a person, red outside, violet inside: all the drops seen at about 42° around the point opposite the Sun send red: together they draw an arc")
    return D.out(says=says)


RAINDROP_DOC = ('{"step": n} the first n layers: 1 white sunlight reaches a drop, 2 it bends in the water, red and violet part, 3 it bounces off the back, 4 it leaves, red at 42°, violet at 40°, 5 many drops: the eye gets red from the high ones, violet from the low ones, 6 the whole arc above a person; '
                'initial_state {"upto": 6} ("upto": how many steps, 1 to 6: fewer in a first scene, then the next ones)')

# ---- PIXEL_MIX
def pixel_problem(state):
    mix = state.get("mix", [255, 128, 0])
    if not (isinstance(mix, list) and len(mix) == 3 and all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 255 for v in mix) and sum(mix)):
        return 'PIXEL_MIX "mix": the red, the green and the blue of the last colour, whole numbers from 0 to 255 ([255, 128, 0]: orange)'
    if not short_text(state.get("name", "orange"), 12):
        return 'PIXEL_MIX "name": the name of this colour, one word ("orange")'
    return upto_problem(state, "PIXEL_MIX", 5)


def pixel_draw(state, width, height):
    """« Des millions de couleurs avec trois petites lampes »: no drawing had a colour, the video became a dimmed lamp (trial « ecran », 2026-12-26)."""
    mix, name, upto, up, D, says = state.get("mix", [255, 128, 0]), state.get("name") or "orange", state.get("upto", 5), is_tall(width, height), Drawing(width, height), []
    x0, y0, w, h, gap = (30, 90, 100, 230, 16) if up else (190, 110, 150, 340, 24)
    ex, ey, er = (505, 205, 105) if up else (1130, 280, 165)
    size, dark = 27 if up else 34, "#1F2937"
    lamps, stay = ("rouge", "vert", "bleu"), []
    hexa = lambda r_, g_, b_: "#%02X%02X%02X" % (r_, g_, b_)      # noqa: E731

    def shown(layer, values, seen, figures):
        """The three lamps at these levels, and what the eye sees of them from afar."""
        for old in stay:
            old["until"] = len(D.layers) - 1
        stay.clear()
        for n, v in enumerate(values):
            x, own = x0 + n * (w + gap), [0, 0, 0]
            own[n] = v
            stay.append(layer.rect(x, y0, w, h, fill=hexa(*own) if v else dark, c="muted", sw=3, rx=12))
            if figures:
                stay.append(layer.text(x + w / 2, y0 + h + 84, str(v), size=size + 6, c="text", bold=True))
        stay.append(layer.circle(ex, ey, er, fill=hexa(*values) if any(values) else dark, c="muted", w=4))
        stay.append(layer.text(ex, ey + er + 50, seen, size=size, c="text", bold=True))
    one = D.layer()
    one.text(x0 + 1.5 * w + gap, y0 - 34, "un point de l'écran, agrandi", size=size, c="text", bold=True)
    one.text(ex, ey - er - 34, "vu de loin", size=size, c="text", bold=True)
    for n, lamp in enumerate(lamps):
        one.text(x0 + n * (w + gap) + w / 2, y0 + h + 44, lamp, size=size, c=(RED, GREEN, BLUE)[n], bold=True)
    shown(one, [0, 0, 0], "éteint", False)
    says.append("one dot of a screen, seen very large: three tiny lamps, one red, one green, one blue, all off; beside it, what the eye sees from afar: a dark dot")
    if upto > 1:
        shown(D.layer(), [255, 255, 0], "jaune", False)
        says.append("the red and the green are lit, the blue is off: they are too close to be told apart, the eye mixes them and sees yellow")
    if upto > 2:
        shown(D.layer(), [255, 255, 255], "blanc", False)
        says.append("the three lamps fully lit: the eye sees white")
    if upto > 3:
        shown(D.layer(), mix, name, True)
        says.append(f"each lamp has a level, from 0 (off) to 255 (full): here red {mix[0]}, green {mix[1]}, blue {mix[2]}: the eye sees {name}")
    if upto > 4:
        D.layer().text(width / 2, height - (60 if up else 24), "256 × 256 × 256 = 16 777 216 couleurs", size=30 if up else 44, c=ORANGE, bold=True)
        says.append("256 levels for each lamp: 256 times 256 times 256, that is 16 777 216 colours, more than sixteen million")
    return D.out(says=says)


PIXEL_DOC = ('{"step": n} the first n layers: 1 one dot of a screen seen very large, its three lamps off, 2 red and green lit: yellow, 3 all three: white, 4 each lamp at its own level from 0 to 255: another colour, 5 the count of the colours; '
             'initial_state {"mix": [255, 128, 0] (red, green, blue of step 4, 0 to 255), "name": "orange" (this colour in French, the true one), "upto": 5} ("upto": how many steps, 1 to 5: fewer in a first scene, then the next ones)')

# ---- RECTIFIER
def rectifier_problem(state):
    v = state.get("voltage", 12)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 3 <= v <= 325:
        return 'RECTIFIER "voltage": the top of the alternating voltage, 3 to 325 (V)'
    return upto_problem(state, "RECTIFIER", 4)


def rectifier_draw(state, width, height):
    """The bridge of four diodes, its source in the middle so that no wire crosses another; the lamp's current always goes down (asked for by the trial « chargeur », 2026-12-26)."""
    v, upto, up, D, says = state.get("voltage", 12), state.get("upto", 4), is_tall(width, height), Drawing(width, height), []
    k, ox, oy, size = (0.72, 16, 20, 26) if up else (1.0, 70, 60, 30)
    X, Y = (lambda x: ox + k * x), (lambda y: oy + k * y)
    top, mid, low, a, b, load, volts = 30, 250, 470, 90, 430, 640, f"{fr(v, 3)} V"
    line = lambda layer, pts, **o: layer.path([(X(x), Y(y)) for x, y in pts], **o)      # noqa: E731

    def diode(layer, x, y, c, w=5, op=0.0):
        """A diode that lets the current go up."""
        layer.poly([(X(x - 28), Y(y + 24)), (X(x + 28), Y(y + 24)), (X(x), Y(y - 22))], fill=c if op else "card", op=op or 1, c=c, w=w)
        return layer.items[-1], layer.line(X(x - 28), Y(y - 24), X(x + 28), Y(y - 24), c=c, w=w + 2)
    one = D.layer()
    for pts in ([(a, low), (a, top), (load, top), (load, low), (a, low)], [(b, low), (b, top)], [(a, mid), (b, mid)]):
        line(one, pts, c="ink", w=5, draw=False)
    for x in (a, b):
        for y in ((top + mid) / 2, (mid + low) / 2):
            diode(one, x, y, "ink")
    one.circle(X((a + b) / 2), Y(mid), 52 * k, fill="card", c="ink", w=5)
    one.path([(X((a + b) / 2 - 30 + 2 * q), Y(mid - 18 * math.sin(math.pi * q / 15))) for q in range(31)], c=BLUE, w=5, draw=False)
    one.text(X((a + b) / 2), Y(mid + 92), "courant alternatif", size=size - 4, c=BLUE, bold=True)
    one.circle(X(load), Y(mid), 44 * k, fill="card", c="ink", w=5)
    for s in (-1, 1):
        one.line(X(load - 30), Y(mid - 30 * s), X(load + 30), Y(mid + 30 * s), c="ink", w=4)
    one.text(X(load) + 56 * k, Y(mid) - 40 * k, "lampe", size=size - 4, c="text", anchor="start", bold=True)
    gx0, gx1, y_in, y_out, amp = (60, 620, 452, 640, 52) if up else (930, 1470, 160, 540, 100)
    period = (gx1 - gx0) / 2
    one.line(gx0, y_in, gx1, y_in, c="muted", w=3)
    one.text(gx0, y_in - amp - 14, f"entrée : + et − {volts}", size=size - (0 if up else 2), c=BLUE, anchor="start", bold=True)
    wave = lambda f, t0, t1: [(gx0 + period * t, f(math.sin(2 * math.pi * t))) for t in (t0 + (t1 - t0) * q / 60 for q in range(61))]      # noqa: E731
    one.path(wave(lambda s: y_in - amp * s, 0, 2), c=BLUE, w=6)
    says.append(f"an alternating voltage, from plus to minus {fr(v, 3)} volts (blue curve): it pushes one way, then the other; four diodes, each lets the current go only upwards; a lamp")

    def half(first):
        """One way of the source: the two diodes that pass, the current's path, the lamp crossed downwards."""
        layer, own = D.layer(), []
        here, there = (b, a) if first else (a, b)
        c = GREEN if first else ORANGE
        path = [((a + b) / 2 + (52 if first else -52), mid), (here, mid), (here, top), (load, top), (load, low), (there, low), (there, mid), ((a + b) / 2 + (-52 if first else 52), mid)]
        own.append(line(layer, path, c=c, w=9, flow=60, draw=False))
        own += [*diode(layer, here, (top + mid) / 2, c, 6, 0.9), *diode(layer, there, (mid + low) / 2, c, 6, 0.9)]
        own.append(layer.circle(X(load), Y(mid), 44 * k, fill="#FACC15", c="ink", w=5))
        own.append(layer.line(X(load) + 74 * k, Y(mid) + 0 * k, X(load) + 74 * k, Y(mid) + 100 * k, c=c, w=8, arrow=True))
        t0, t1 = (0, 0.5) if first else (0.5, 1)
        layer.path(wave(lambda s: y_in - amp * s, t0, t1), c=c, w=11)
        if first:
            layer.line(gx0, y_out, gx1, y_out, c="muted", w=3)
            layer.text(gx0, y_out - amp - 14, "sortie, sur la lampe", size=size - (0 if up else 2), c="text", anchor="start", bold=True)
        layer.path(wave(lambda s: y_out - amp * abs(s), t0, t1), c=c, w=9)
        return own
    if upto > 1:
        first = half(True)
        says.append("the source pushes to the right: two diodes pass (green), the two others block; the current goes down through the lamp; on the curve, the voltage ACROSS the lamp draws a first bump")
    if upto > 2:
        for item in first:
            item["until"] = 2
        half(False)
        says.append("the source pushes to the left: the two other diodes pass (orange); the current still goes down through the lamp: its voltage draws a second bump, on the same side as the first")
    if upto > 3:
        four = D.layer()
        four.path(wave(lambda s: y_out - amp * abs(s), 1, 2), c=GREEN, w=9)
        four.text((gx0 + gx1) / 2, y_out + (34 if up else 56), "toujours le même sens, en bosses", size=size, c=GREEN, bold=True)
        says.append("the output never goes below zero: always the same way, but in bumps, not yet a steady voltage (what the diodes themselves keep, about 1.4 V, is left out)")
    return D.out(says=says)


RECTIFIER_DOC = ('{"step": n} the first n layers: 1 the alternating source, four diodes in a bridge, a lamp, the input curve, 2 the source pushes one way: two diodes pass, the voltage across the lamp draws a bump on its curve, 3 it pushes the other way: the two others pass, the lamp is crossed the same way, 4 bumps all on the same side; '
                 'initial_state {"voltage": 12 (the top of the input, 3 to 325 V), "upto": 4} ("upto": how many steps, 1 to 4: fewer in a first scene, then the next ones)')

# ---- LIGHT_LIMIT
def speed_after(pushes):
    """The speed, in % of light's, after that many pushes of one rest energy each (exact: special relativity)."""
    return 100 * math.sqrt(1 - 1 / (1 + pushes) ** 2)


def light_limit_problem(state):
    kind = state.get("kind", "pushes")
    if kind not in ("pushes", "cost"):
        return 'LIGHT_LIMIT "kind": "pushes" or "cost"'
    return upto_problem(state, "LIGHT_LIMIT", 5 if kind == "pushes" else 4)


def light_limit_draw(state, width, height):
    """« La vitesse de la lumière est une limite »: no drawing showed a speed that stops growing (2026-12-27)."""
    kind, up, D, says = state.get("kind", "pushes"), is_tall(width, height), Drawing(width, height), []
    upto = state.get("upto", 5 if kind == "pushes" else 4)
    size = 26 if up else 34
    if kind == "pushes":
        x0, x1, top, low = (20, 560, 150, 500) if up else (190, 1330, 120, 500)
        row, X = (low - top) / 5, lambda p: x0 + (x1 - x0) * p / 100      # noqa: E731
        one = D.layer()
        one.line(x0, top - 10, x0, low + 10, c="ink", w=4)
        one.line(x1, top - 30, x1, low + 24, c=RED, w=9)
        one.text(width - 4 if up else x1, top - 82, "vitesse de la lumière", size=size, c=RED, anchor="end" if up else "middle", bold=True)
        one.text(width - 4 if up else x1, top - 44, "300 000 km/s", size=size, c=RED, anchor="end" if up else "middle", bold=True)
        one.text(x0, top - 44, "0", size=size, c="muted", bold=True)
        rest = [one.circle(x0, top + row / 2, 17, fill=BLUE, c="ink", w=3), one.text(x0 + 34, top + row / 2 + 10, "électron arrêté", size=size, c=BLUE, anchor="start", bold=True)]
        says.append("an electron at rest on the left (speed 0), and a red line on the right: the speed of light, 300 000 km/s; the further right, the faster")

        def push(layer, n):
            y, p = top + row * (n - 0.5), speed_after(n)
            before = speed_after(n - 1)
            layer.rect(x0, y - 15, X(before) - x0, 30, fill=BLUE, c=None, sw=0, rx=0, op=0.3)
            layer.anim("rect", {"width": [X(before) - x0, X(p) - x0]}, 1.5, x=x0, y=y - 15, height=30, fill=BLUE, c=None, sw=0, rx=0, op=0.3)
            layer.anim("circle", {"cx": [X(before), X(p)]}, 1.5, cy=y, r=max(4, min(17, X(100) - X(p) - 6)), fill=BLUE, c="ink", w=3)
            layer.text(x0 + 16, y + 11, f"poussée {n}", size=size - 2, c="text", anchor="start", bold=True)
            layer.text(X(62), y + 11, f"{fr(p, 3)} %", size=size, c=BLUE, bold=True)
        if upto > 1:
            for item in rest:
                item["until"] = 1
            push(D.layer(), 1)
            says.append(f"a first push: the electron goes to {fr(speed_after(1), 3)} % of the speed of light")
        if upto > 2:
            push(D.layer(), 2)
            says.append(f"a second push, the same energy again: only {fr(speed_after(2), 3)} %, it gains much less speed")
        if upto > 3:
            four = D.layer()
            for n in (3, 4, 5):
                push(four, n)
            says.append(f"three more pushes, always the same energy: {', '.join(fr(speed_after(n), 3) + ' %' for n in (3, 4, 5))}: closer and closer to the red line")
        if upto > 4:
            D.layer().text(width / 2, low + (90 if up else 84), "toujours plus près, jamais 100 %", size=size + (2 if up else 8), c=RED, bold=True)
            says.append("the red line is never reached, whatever the number of pushes")
        return D.out(says=says)
    base, top = height - 130, 110
    aims, wide = (90, 99, 99.9), 96 if up else 150
    doses = [1 / math.sqrt(1 - (a / 100) ** 2) - 1 for a in aims]
    k, gap = (base - top - 60) / doses[-1], (width - 40) / 4
    x = lambda i: 20 + gap * (i + 0.5)      # noqa: E731
    for i, (aim, dose) in enumerate(zip(aims, doses)):
        if upto > i:
            layer = D.layer()
            if not i:
                layer.line(10, base, width - 10, base, c="ink", w=4)
                layer.text(10, 40, "énergie à donner, en poussées", size=size, c="text", anchor="start", bold=True)
                layer.text(width / 2, height - 14, "vitesse à atteindre, en % de celle de la lumière", size=size - 4, c="muted")
            layer.anim("rect", {"y": [base, base - k * dose], "height": [0, k * dose]}, 1.4, x=x(i) - wide / 2, width=wide, fill=BLUE, c=None, sw=0, rx=0, op=0.75)
            layer.text(x(i), base - k * dose - 20, fr(dose, 2), size=size + 6, c=BLUE, bold=True)
            layer.text(x(i), base + 46, f"{fr(aim, 3)} %", size=size, c="text", bold=True)
            says.append(("bars: the energy to give the electron, counted in the pushes seen before; " if not i else "") + f"for {fr(aim, 3)} % of the speed of light, {fr(dose, 2)} pushes")
    if upto > 3:
        four = D.layer()
        four.rect(x(3) - wide * 0.25, 90, wide * 0.5, base - 90, fill=RED, c=None, sw=0, rx=0)
        four.poly([(x(3) - wide * 0.55, 92), (x(3), 20), (x(3) + wide * 0.55, 92)], fill=RED, op=1)
        four.text(x(3), base + 46, "100 %", size=size, c=RED, bold=True)
        four.text(x(3) - wide * 0.4, (base + top) / 2, "sans fin", size=size + 2, c=RED, anchor="end", bold=True)
        says.append("for 100 %, a red arrow going out of the top: the energy asked for has no end, nobody can give it")
    return D.out(says=says)


LIGHT_LIMIT_DOC = ('{"step": n} the first n layers; kind "pushes": 1 an electron at rest, the speed of light as a red line on the right, 2 one push: 86,6 % of the speed of light, 3 the same push again: 94,3 % only, 4 three more: 96,8 %, 98 %, 98,6 %, '
                   '5 never 100 %; kind "cost" (after "pushes"): 1 the energy for 90 % of the speed of light, as a bar, 2 for 99 %, 3 for 99,9 %, 4 for 100 %: without end; '
                   'initial_state {"kind": "pushes", "upto": 5} ("upto": how many steps, 1 to 5, 1 to 4 for "cost": fewer in a first scene, then the next ones). Every push gives the electron the same energy; '
                   'light itself is not drawn, and nothing in it is a rocket')


# ---- TWO_FIELDS
def two_fields_problem(state):
    return None if state.get("kind", "rest") in ("rest", "thrown", "recap", "wire") else 'TWO_FIELDS "kind": "rest", "thrown", "recap" or "wire"'


def two_fields_draw(state, width, height):
    """The same charge, the same test, in an electric field and in a magnetic field, side by side. (The first version drew one field after the other: the parallel was never seen, the
    user did not understand it, 2026-12-27.) And what a current does to compasses."""
    kind, up, D, says = state.get("kind", "rest"), is_tall(width, height), Drawing(width, height), []
    size, ball = (25, 17) if up else (32, 21)
    if kind == "wire":
        cx, cy, ring, needle = width / 2, height / 2 + (0 if up else 10), 205 if up else 215, 40
        spots = [math.radians(a) for a in range(30, 390, 60)]
        where = [(cx + ring * math.cos(a), cy - ring * math.sin(a)) for a in spots]
        tip = lambda x, y, a, way: (x + way * needle * math.cos(a), y - way * needle * math.sin(a))      # noqa: E731

        def needles(layer, before, after):
            made = []
            for (x, y), a, b in zip(where, before, after):
                turn = (b - a + math.pi) % (2 * math.pi) - math.pi
                angles = [a + turn * n / 12 for n in range(13)]
                for way, tint in ((-1, "muted"), (1, RED)):
                    made.append(layer.anim("line", {"x2": [tip(x, y, t, way)[0] for t in angles], "y2": [tip(x, y, t, way)[1] for t in angles]}, 1.2, x1=float(x), y1=float(y), c=tint, w=9))
            return made
        north = [math.pi / 2] * 6
        turned, back = [a + math.pi / 2 for a in spots], [a - math.pi / 2 for a in spots]
        stages = ((north, north, "pas de courant", "ink", None, "a wire seen from above, no current; six compasses around it, their red tips all pointing north"),
                  (north, turned, "courant vers nous", PURPLE, "dot", "the current is switched on, coming towards us: the needles turn and go around the wire, a magnetic field circles it"),
                  (turned, back, "courant inversé", PURPLE, "cross", "the current is reversed: every needle turns right round, the field circles the other way"),
                  (back, north, "courant coupé", "ink", None, "the current is cut: the needles go back to the north, the field around the wire is gone"))
        for n, (before, after, name, tint, mark, say) in enumerate(stages, 1):
            layer = D.layer()
            if n == 1:
                for x, y in where:
                    layer.circle(x, y, needle + 12, fill="card", c="ink", w=3)
                layer.circle(cx, cy, 30, fill="card", c="ink", w=5)
                layer.text(cx, cy + 66, "fil", size=size, c="text", bold=True)
            gone = needles(layer, before, after)
            gone.append(layer.text(width / 2 if up else cx + 330, 36 if up else cy + 10, name, size=size + 4, c=tint, anchor="middle" if up else "start", bold=True))
            if mark == "dot":
                gone.append(layer.circle(cx, cy, 9, fill="ink", c="ink", w=0))
            elif mark:
                gone += [layer.line(cx - 14, cy - 14, cx + 14, cy + 14, c="ink", w=5), layer.line(cx - 14, cy + 14, cx + 14, cy - 14, c="ink", w=5)]
            if mark:
                gone.append(layer.path([(cx + 116 * math.cos(t), cy - (1 if mark == "dot" else -1) * 116 * math.sin(t)) for t in [math.pi * k / 24 for k in range(49)]], c=PURPLE, w=4, draw=False, flow=60))
            if n < 4:
                for item in gone:
                    item["until"] = n
            says.append(say)
        return D.out(says=says)
    half = width / 2
    left, right = (12, half - 14), (half + 14, width - 12)
    if not up:
        left, right = (60, half - 40), (half + 40, width - 60)
    middle_of = lambda box: (box[0] + box[1]) / 2      # noqa: E731

    def moving(layer, xs, ys, span, **more):
        layer.anim("circle", {"cx": xs, "cy": ys}, span, r=ball, fill=RED, c="ink", w=3, **more)
        layer.anim("text", {"x": xs, "y": [y + 10 for y in ys]}, span, s="+", size=30, c="#FFFFFF", anchor="middle", bold=True, **more)

    def still(layer, x, y):
        return [layer.circle(x, y, ball, fill=RED, c="ink", w=3), layer.text(x, y + 10, "+", size=30, c="#FFFFFF", bold=True)]

    if kind == "recap":
        first = 0 if up else 230
        across = [(first + (width - first) * n / 2, first + (width - first) * (n + 1) / 2) for n in (0, 1)]
        foot = 84 if up else 62
        head, tall = 56, (height - 56 - foot) / 2
        strip = 42 if up else 0
        one = D.layer()
        for box, name, tint in zip(across, ("champ électrique", "champ magnétique"), (ORANGE, PURPLE)):
            one.text(middle_of(box), 34, name, size=size + 1, c=tint, bold=True)
        one.line(across[1][0], 8, across[1][0], height - foot, c="muted", w=3)
        for n, name in enumerate(("charge posée", "charge lancée")):
            y = head + tall * n
            one.line(6, y, width - 6, y, c="muted", w=3)
            if up:
                one.rect(half - 120, y + 5, 240, 38, fill="card", c="border", sw=2, rx=8)
            one.text(half if up else first / 2, y + (33 if up else tall / 2 + 10), name, size=size - (0 if up else 3), c="text", bold=True)
        spot = lambda col, row: (middle_of(across[col]), head + tall * row + strip + (tall - strip - 56) / 2 + 4)      # noqa: E731
        reach = (tall - strip - 56) / 2 - ball - 8
        cell = lambda layer, col, row, words: layer.text(middle_of(across[col]), head + tall * (row + 1) - 18, words, size=size - 1, c=(ORANGE, PURPLE)[col], bold=True)      # noqa: E731
        steps = [n / 20 for n in range(21)]
        x, y = spot(0, 0)
        moving(one, [x for _ in steps], [y - reach + 2 * reach * t * t for t in steps], 1.6, loop=True)
        cell(one, 0, 0, "elle part")
        two = D.layer()
        still(two, *spot(1, 0))
        cell(two, 1, 0, "rien ne se passe")
        three, (x, y) = D.layer(), spot(0, 1)
        way = [(x - 100 + 200 * t, y - reach + 2 * reach * t * t) for t in steps]
        three.path(way, c=RED, w=3, dash=True, draw=False)
        moving(three, [a for a, _ in way], [b for _, b in way], 1.6, loop=True)
        cell(three, 0, 1, "plus vite" if up else "route courbée, plus vite")
        four, (x, y) = D.layer(), spot(1, 1)
        turn = [2 * math.pi * n / 60 for n in range(61)]
        ring = [(x + reach * math.sin(t), y + reach * math.cos(t)) for t in turn]
        four.path(ring, c=RED, w=3, dash=True, draw=False)
        moving(four, [a for a, _ in ring], [b for _, b in ring], 2.6, loop=True)
        cell(four, 1, 1, "même vitesse" if up else "elle tourne, même vitesse")
        five = D.layer()
        lines = ("l'électrique pousse toujours la charge,", "le magnétique seulement si elle bouge")
        for n, line in enumerate(lines if up else (" ".join(lines),)):
            five.text(half, height - (44 if up else 14) + 34 * n, line, size=size + (1 if up else 2), c="text", bold=True)
        return D.out(says=["the two fields side by side, electric on the left, magnetic on the right; first line, the charge put down: in the electric field it leaves by itself", "the charge put down in the magnetic field: nothing happens",
                           "second line, the charge thrown: in the electric field its path bends and it goes faster", "the charge thrown in the magnetic field: it goes round, always at the same speed (never « sans accélérer »)",
                           "the difference, written below: the electric field always pushes the charge, the magnetic field only when it moves"])
    top, low = 124, height - (150 if kind == "thrown" else 100)
    ys = (top, low)

    def electric(layer):
        layer.text(middle_of(left), 48, "champ électrique", size=size + 2, c=ORANGE, bold=True)
        for y, tint, sign in ((top - 32, RED, "+"), (low, BLUE, "−")):
            layer.rect(left[0], y, left[1] - left[0], 32, fill=tint, c=None, sw=0, rx=4)
            for n in range(5):
                layer.text(left[0] + (left[1] - left[0]) * (n + 0.5) / 5, y + 26, sign, size=30, c="#FFFFFF", bold=True)
        for n in range(4):
            x = left[0] + 12 + (left[1] - left[0] - 24) * n / 3
            layer.line(x, top + 12, x, low - 12, c=ORANGE, w=4, arrow=True)

    def magnetic(layer):
        layer.text(middle_of(right), 48, "champ magnétique", size=size + 2, c=PURPLE, bold=True)
        across, down = (4, 5) if up else (7, 5)
        for i in range(across):
            for j in range(down):
                x, y = right[0] + 14 + (right[1] - right[0] - 28) * i / (across - 1), top - 10 + (low + 20 - top) * j / (down - 1)
                layer.line(x - 8, y - 8, x + 8, y + 8, c=PURPLE, w=3)
                layer.line(x - 8, y + 8, x + 8, y - 8, c=PURPLE, w=3)

    one = D.layer()
    electric(one)
    if kind == "rest":
        says.append("on the left, an electric field between two plates, orange arrows from + to −")
        magnetic(D.layer())
        says.append("on the right, a magnetic field, purple crosses: it goes straight into the screen")
        middle, fall = sum(ys) / 2, [(n / 20) ** 2 for n in range(21)]
        for box, words, tint in ((left, "elle part toute seule", ORANGE), (right, "elle ne bouge pas", PURPLE)):
            layer, x = D.layer(), middle_of(box)
            if box is left:
                moving(layer, [x for _ in fall], [middle - 60 + (low - ball - 4 - middle + 60) * t for t in fall], 1.8, delay=1.4)
            else:
                still(layer, x, middle)
            layer.text(x, low + 76, words, size=size, c=tint, bold=True)
        says += ["« premier test » (said by the voice, the second one is announced too), a + charge put down at rest in the electric field: it leaves by itself, towards the − plate", "the same charge put down at rest in the magnetic field: it does not move, nothing pushes it"]
        return D.out(says=says)
    magnetic(one)
    wide = left[1] - left[0]
    start, radius = (left[0] + wide * 0.12, top + ball + 10), min((low - top) / 2 - ball - 6, (right[1] - right[0]) / 2 - ball - 12)
    ring = [(middle_of(right) + radius * math.sin(t), sum(ys) / 2 + radius * math.cos(t)) for t in [2 * math.pi * n / 60 for n in range(61)]]
    way = [(start[0] + wide * 0.74 * t, start[1] + (low - ball - 4 - start[1]) * t * t) for t in [n / 20 for n in range(21)]]
    for n, (x, y) in enumerate((start, ring[0]), 1):
        for item in [*still(one, x, y), one.line(x + ball + 4, y, x + ball + (56 if up else 90), y, c=GREEN, w=8, arrow=True)]:
            item["until"] = n
    one.text(half, height - 14, "même charge, même vitesse au départ", size=size, c=GREEN, bold=True)["until"] = 3
    says.append("second test, the same + charge thrown sideways, at the same speed (green arrows), in the two fields")
    two = D.layer()
    two.path(way, c=RED, w=4, dash=True, draw=False)
    moving(two, [x for x, _ in way], [y for _, y in way], 1.8, delay=0.8)
    two.text(middle_of(left), low + 74, "sa route se courbe", size=size, c=ORANGE, bold=True)
    three = D.layer()
    three.path(ring, c=RED, w=4, dash=True, draw=False)
    moving(three, [x for x, _ in ring], [y for _, y in ring], 2.6, loop=True)
    three.text(middle_of(right), low + 74, "elle tourne en rond", size=size, c=PURPLE, bold=True)
    says += ["in the electric field its path bends towards the − plate", "in the magnetic field it goes round in a circle (never « sans accélérer »: its direction changes; say « sans aller plus vite »)"]
    four, long = D.layer(), 90 if up else 220
    gain = math.hypot(wide * 0.74, 2 * (low - ball - 4 - start[1])) / (wide * 0.74)      # its speed at the end over its speed at the start
    long = min(long, (wide - 20) / gain)
    for box, end, tint, words in ((left, long * gain, ORANGE, "vitesse : elle augmente"), (right, long, PURPLE, "vitesse : la même")):
        four.anim("rect", {"width": [long, end]}, 1.8, x=box[0] + 10, y=height - 58, height=18, fill=tint, c=None, sw=0, rx=0)
        four.text(box[0] + 10, height - 12, words, size=size - 1, c=tint, anchor="start", bold=True)
    says.append("two bars under the fields (bars, not a counter), its speed: in the electric field it grows, in the magnetic field it stays the same")
    return D.out(says=says)


TWO_FIELDS_DOC = ('{"step": n} the first n layers; the two fields always side by side, electric on the left, magnetic on the right, and the same + charge in both. In this order: kind "rest" (first test): 1 the electric field between two plates, 2 the magnetic field, crosses going into the '
                  'screen, 3 the charge put down at rest in the electric field: it leaves by itself, 4 at rest in the magnetic field: it does not move; '
                  'kind "thrown" (second test): 1 the same charge thrown at the same speed in both, 2 electric: its path bends, 3 magnetic: it goes round, 4 its speed: grows in the electric field, stays the same in the magnetic one; '
                  'kind "recap" (the closing picture of the comparison, no SUMMARY_FLOW after it): the two tests in lines, the two fields in columns, 1 put down, electric, 2 put down, magnetic, 3 thrown, electric, 4 thrown, magnetic, 5 the difference in one sentence; '
                  'kind "wire" (another subject: a current makes a magnetic field): 1 a wire seen from above and six compasses pointing north, 2 the current on: the needles go around the wire, 3 the current reversed: they turn right round, 4 the current cut: north again; '
                  'initial_state {"kind": "rest"}. No figure is written; no magnet and no hand is drawn. The charge is thrown at a right angle to the magnetic field: one moving along the field would not be deviated')


MATHS = {"PAIRS": Piece(WIDE, pairs_problem, pairs_draw, PAIRS_DOC, TALL), "THREE_DOORS": Piece(WIDE, doors_problem, doors_draw, DOORS_DOC, TALL)}
CIRCUITS = {"MEMORY_LOOP": Piece(WIDE, memory_problem, memory_draw, MEMORY_DOC, TALL), "SOUND_STEPS": Piece(WIDE, sound_problem, sound_draw, SOUND_DOC, TALL),
            "PIXEL_MIX": Piece(WIDE, pixel_problem, pixel_draw, PIXEL_DOC, TALL), "RECTIFIER": Piece(WIDE, rectifier_problem, rectifier_draw, RECTIFIER_DOC, TALL)}
MONEY = {"MONEY_PRINT": Piece(WIDE, print_problem, print_draw, PRINT_DOC, TALL)}
NATURE = {"SKY_LIGHT": Piece(WIDE, sky_problem, sky_draw, SKY_DOC, TALL), "HIGH_ORBIT": Piece(WIDE, orbit_problem, orbit_draw, ORBIT_DOC, TALL),
          "EVAPORATION": Piece(WIDE, evaporation_problem, evaporation_draw, EVAPORATION_DOC, TALL),
          "HEAT_PUMP": Piece(WIDE, pump_problem, pump_draw, PUMP_DOC, TALL),
          "EARDRUM": Piece(WIDE, eardrum_problem, eardrum_draw, EARDRUM_DOC, TALL), "RAINDROP": Piece(WIDE, raindrop_problem, raindrop_draw, RAINDROP_DOC, TALL),
          "HIGH_LOW": Piece(WIDE, high_low_problem, high_low_draw, HIGH_LOW_DOC, TALL),
          "TIDE_PULL": Piece(WIDE, tide_problem, tide_draw, TIDE_DOC, TALL),
          "LIGHT_LIMIT": Piece(WIDE, light_limit_problem, light_limit_draw, LIGHT_LIMIT_DOC, TALL),
          "TWO_FIELDS": Piece(WIDE, two_fields_problem, two_fields_draw, TWO_FIELDS_DOC, TALL)}
WHAT = {
    "MEMORY_LOOP": "how a circuit remembers a 0 or a 1: two inverters in a loop, a push changes the value, it stays when the push is over (no other drawing can loop a gate back)",
    "SOUND_STEPS": "how binary numbers become a sound: numbers, stairs of voltage, a smooth wave (digital to analogue)",
    "THREE_DOORS": "the game of the three doors (Monty Hall): why changing wins two times out of three",
    "EVAPORATION": "why a liquid that evaporates cools what it lies on: sweat, alcohol on the skin (a whole fridge: HEAT_PUMP; HEAT_FLOW only warms and cools two bodies in contact)",
    "HEAT_PUMP": "how a fridge, a freezer or an air conditioner makes cold: a fluid takes the heat inside, a compressor pushes it, it gives the heat up outside",
    "EARDRUM": "why the ears hurt under water (or in a plane): the pressure pushes the eardrum in (DEPTH_PRESSURE shows only the water)",
    "LIGHT_LIMIT": "why nothing goes faster than light: an electron pushed again and again with the same energy, faster by less each time, never 100 % (kind pushes), then the energy each speed asks for, without end at 100 % (kind cost)",
    "TWO_FIELDS": "the difference between an electric and a magnetic field: the same charge, the same test in both, side by side: put down (kind rest), thrown (kind thrown), then the two tests in a table (kind recap); or compasses turning around a wire when the current passes (kind wire, another subject); FIELD_LINES only draws the shape of a field",
    "RAINDROP": "how a rainbow is made: white light split inside a raindrop, one colour from each drop to the eye, then the arc",
    "RECTIFIER": "how a charger turns alternating current into a current that always goes the same way: four diodes, two pass at a time, the voltage across the lamp is a row of bumps (then SMOOTHING fills the hollows)",
    "PIXEL_MIX": "how a screen makes every colour: one dot of it seen very large, its red, green and blue lamps, lit more or less, what the eye sees, and the 16 777 216 mixes",
    "HIGH_LOW": "what makes a sound low or high (its frequency, in hertz): two notes, their vibrations counted in the same time (WAVE on water shows neither a sound nor a frequency)",
    "TIDE_PULL": "why there are two high tides at once: the Moon pulls the near water, the Earth and the far water unequally, the ocean is stretched on both sides",
    "PAIRS": "how fast the pairs grow with the people: the birthday paradox (23 people, one chance in two)",
    "MONEY_PRINT": "why printing money makes nobody richer: more notes for as many goods, the prices rise as much",
    "SKY_LIGHT": "why the sky is blue at noon (kind day) and red at sunset (kind evening): the air throws the blue every way",
    "HIGH_ORBIT": "why a geostationary satellite stays above the same town: a low one goes round in about an hour and a half, the one at 35 786 km turns with the Earth",
}
