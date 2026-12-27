"""
Economics pieces (roadmap §21), worked out exactly from the brief's figures (which come from the live research):
MARKET (supply and demand, the equilibrium, a shift, a tax, a price ceiling or floor), TAX_BRACKETS (a progressive
tax, bracket by bracket: marginal and average rates), BREAK_EVEN (costs, revenue, the break-even quantity),
COMPOUND (compound interest year by year), EXCHANGE (an amount converted, the rate moving).
"""

import math

from app.pieces import economics_tall as phone
from app.pieces.draw import (BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, Plot, check_numbers, fr, money, number,
                             short_text)


def _unit(state, key="unit", default="€"):
    v = state.get(key)
    return str(v)[:8 if key == "unit" else 16] if isinstance(v, str) and v.strip() else default        # « abonnements » was written « abonneme »


# ---- MARKET: demand P = d0 - d1 Q, supply P = s0 + s1 Q (P up, Q across, as economists draw them)
def _pair(v):
    return isinstance(v, list) and len(v) == 2 and all(number(x) for x in v)


def market_numbers(state):
    d0, d1 = state["demand"]
    s0, s1 = state["supply"]
    q = (d0 - s0) / (d1 + s1)
    return q, d0 - d1 * q


def fixed_problem(state):
    demand, fixed, after = state.get("demand"), state["fixed"], state.get("fixed_after")
    if not _pair(demand) or demand[1] <= 0 or not 0 < demand[0] <= 1e7:
        return 'MARKET "demand": [price at zero quantity, slope > 0] (P = a - b·Q)'
    most = demand[0] / demand[1]
    if any(state.get(k) is not None for k in ("supply", "shift", "tax", "surplus", "ceiling", "floor")):
        return 'MARKET "fixed": the quantity on sale, whatever the price: with "demand" and "fixed_after" only (no "supply", "shift", "tax", "surplus", "ceiling" nor "floor")'
    for key, v in (("fixed", fixed), ("fixed_after", after)):
        if (key == "fixed" or v is not None) and not (number(v) and 0 < v < most):
            return f'MARKET "{key}": how many are on sale, between 0 and {fr(most, 4)} (where the demand falls to nothing), got {v!r}'
    if after == fixed:
        return 'MARKET "fixed_after": another quantity than "fixed"'
    return next((f'MARKET "{k}": a short text' for k in ("product", "unit", "quantity_unit") if not short_text(state.get(k), 30)), None)


def fixed_draw(state, width, height):
    """So many tickets on sale, whatever the price: the supply stands upright. With a slope only, « 1 billet » was a flat line and its price a false one, refused four times (trial « rarete », 2026-12-27)."""
    (d0, d1), unit, qunit = state["demand"], _unit(state), _unit(state, "quantity_unit", "")
    before, after = state["fixed"], state.get("fixed_after")
    price = lambda q: d0 - d1 * q      # noqa: E731
    euros = lambda v: money(round(v), unit).replace(",00", "") if abs(v - round(v)) < 0.005 else money(v, unit)      # noqa: E731
    count = lambda q: fr(q, 4, qunit)      # noqa: E731
    tall, D, says, qmax, pmax = phone.is_tall(width, height), Drawing(width, height), [], d0 / d1 * 1.05, d0 * 1.15
    plot = Plot((84, 70, width - 30, height - 200) if tall else (110, 60, width - 60, height - 90), (0, qmax), (0, pmax))
    base = D.layer()
    plot.axes(base, f"Quantité{(' (' + qunit + ')') if qunit else ''}", f"Prix ({unit})", below=100 if tall else 66)
    layer, pts = D.layer(), plot.clip_line(price, 0, d0 / d1, 60)
    layer.path(pts, c=BLUE, w=7)
    clear = lambda a: min(abs(a + 0.15 - q / qmax) for q in (before, after) if q is not None)      # noqa: E731
    at = max((0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65), key=lambda a: (min(clear(a), 0.2), -abs(a - 0.4)))      # over its line, clear of the upright ones
    layer.text(plot.X(at * qmax) + 14, plot.Y(price(at * qmax)) - 16, "Demande" if tall else "Demande : les acheteurs", size=28, c=BLUE, anchor="start", bold=True)
    says += [f"two axes: how many {qunit or 'are sold'} (across) and the price in {unit} (up)", "the demand, a line that goes down: the higher the price, the fewer buyers are left"]

    def supply(q, colour, name, old=None):
        lay = D.layer()
        line = lay.line(*plot.P(q, 0), *plot.P(q, pmax), c=ORANGE, w=8)
        if old is not None:
            line["from"] = [plot.X(old) - plot.X(q), 0]
        right = plot.X(q) < (plot.X(0) + plot.X(qmax)) / 2 if old is None or q < old else plot.X(q) + 330 < width      # away from the old one's name
        if tall:                                  # the phone: under the curves, no room beside the lines
            lay.text(10, height - (62 if old is None else 14), f"{name} : {count(q)}", size=30, c=ORANGE, anchor="start", bold=True)
        else:
            lay.text(plot.X(q) + (18 if right else -18), plot.Y(pmax) + 30, f"{name} : {count(q)}", size=28, c=ORANGE, anchor="start" if right else "end", bold=True)
        spot, (x, y) = D.layer(), plot.P(q, price(q))
        spot.line(x, y, plot.X(0), y, c=colour, w=3, dash=True)
        spot.circle(x, y, 13, fill=colour, c="card", w=3)
        if tall:
            spot.text(width - 10, height - (62 if old is None else 14), f"jusqu'à {euros(price(q))}", size=32, c=colour, anchor="end", bold=True)
        else:
            spot.text(x + 22, y - 20, f"jusqu'à {euros(price(q))}", size=34, c=colour, anchor="start", bold=True)
        return lay, spot
    first = supply(before, GREEN, "En vente")
    says += [f"what is on sale: {count(before)}, an upright line: that many whatever the price",
             f"where the two lines cross: with {count(before)}, the price can go up to {euros(price(before))}, above it some would be left unsold"]
    if after is not None:
        for lay in first:
            lay.fade_after = len(D.layers)
        supply(after, PURPLE, "Maintenant", before)
        less = after < before
        says += [f"{'fewer' if less else 'more'} on sale: the upright line slides to {count(after)}, the demand has not moved",
                 f"the new crossing, {'higher' if less else 'lower'}: with {count(after)}, the price can go up to {euros(price(after))}" + (", what the most willing buyers would still pay" if less else "")]
    return D.out(price=round(price(before), 4), quantity=before, says=says)


def market_problem(state):
    if state.get("fixed") is not None:
        return fixed_problem(state)
    if not (_pair(state.get("demand")) and _pair(state.get("supply"))):
        return 'MARKET "demand": [price at zero quantity, slope > 0] (P = a - b·Q), "supply": [price at zero quantity, slope >= 0] (P = c + d·Q)'
    (d0, d1), (s0, s1) = state["demand"], state["supply"]
    if d1 <= 0 or s1 < 0 or d0 <= max(s0, 0) or d0 > 1e7:
        return f'MARKET: the demand must start above the supply and slope down (got demand {state["demand"]}, supply {state["supply"]})'
    for key in ("tax", "shift"):
        if state.get(key) is not None and not number(state[key]):
            return f'MARKET "{key}": a number (a price change per unit), got {state[key]!r}'
    shift = (state.get("tax") or 0) + (state.get("shift") or 0)
    if shift and state.get("shifted", "supply") not in ("supply", "demand"):
        return 'MARKET "shifted": "supply" or "demand"'
    if shift:
        moved = dict(state)
        key = state.get("shifted", "supply") if not state.get("tax") else "supply"
        moved[key] = [state[key][0] + shift, state[key][1]]
        if market_problem({k: v for k, v in moved.items() if k not in ("tax", "shift")}):
            return "MARKET: after the shift (or the tax) the curves no longer cross at a positive quantity"
    for key in ("ceiling", "floor"):
        if state.get(key) is not None and not (number(state[key]) and 0 < state[key] < d0):
            return f'MARKET "{key}": a price between 0 and {d0}, got {state[key]!r}'
    for key in ("product", "unit", "quantity_unit"):
        if not short_text(state.get(key), 30):
            return f'MARKET "{key}": a short text'
    return None


def market_draw(state, width, height):
    if state.get("fixed") is not None:
        return fixed_draw(state, width, height)
    (d0, d1), (s0, s1) = state["demand"], state["supply"]
    unit, qunit = _unit(state), _unit(state, "quantity_unit", "")
    q, p = market_numbers(state)
    shift = (state.get("tax") or 0) + (state.get("shift") or 0)
    moved = "supply" if state.get("tax") else state.get("shifted", "supply")
    qmax = d0 / d1
    pmax = d0 * 1.15 + max(shift, 0)
    tall = phone.is_tall(width, height)               # the phone: the curves on the whole width, what they give under them
    plot = Plot((84, 70, width - 30, height - 270) if tall else (110, 70, width - 300, height - 90), (0, qmax * 1.05), (0, pmax))
    D = Drawing(width, height)
    base = D.layer()
    plot.axes(base, f"Quantité{(' (' + qunit + ')') if qunit else ''}", f"Prix ({unit})", below=100 if tall else 66)
    if state.get("product"):
        base.text(width - 20, 40, state["product"], size=28, c="muted", anchor="end", bold=True)
    demand = lambda x: d0 - d1 * x
    supply = lambda x: s0 + s1 * x
    layer = D.layer()
    pts = plot.clip_line(demand, 0, qmax, 60)
    layer.path(pts, c=BLUE, w=6)
    layer.text(pts[-1][0] - 10, pts[-1][1] - 22, "Demande", size=26, c=BLUE, anchor="end", bold=True)
    old_supply = D.layer(fade_after=None)
    pts = plot.clip_line(supply, 0, qmax * 1.05, 60)
    old_supply.path(pts, c=ORANGE, w=6)
    old_supply.text(pts[-1][0] - 10, pts[-1][1] + 36, "Offre", size=26, c=ORANGE, anchor="end", bold=True)
    eq = D.layer()
    _equilibrium(eq, plot, q, p, unit, qunit, GREEN, "Équilibre")
    summary = [f"P* = {money(p, unit)}", f"Q* = {fr(q, 3, qunit)}"]
    if state.get("surplus"):
        sur = D.layer()
        sur.poly([plot.P(0, d0), plot.P(0, p), plot.P(q, p)], fill=BLUE, op=0.18)
        sur.poly([plot.P(0, max(s0, 0)), plot.P(0, p), plot.P(q, p)], fill=ORANGE, op=0.18)
        cs, ps = 0.5 * q * (d0 - p), 0.5 * q * (p - s0) if s0 >= 0 else None
        sur.text(plot.X(0) + 16, plot.Y(p + (d0 - p) * 0.6) + 8, f"Surplus des consommateurs {money(cs, unit)}", size=20, c=BLUE, anchor="start")
        if ps is not None:
            sur.text(plot.X(0) + 16, plot.Y(p - (p - s0) * 0.6) + 8, f"Surplus des producteurs {money(ps, unit)}", size=20, c=ORANGE, anchor="start")
    if shift:
        new = dict(state)
        new[moved] = [state[moved][0] + shift, state[moved][1]]
        q2, p2 = market_numbers(new)
        index = 1 if moved == "demand" else 2
        D.layers[index].fade_after = len(D.layers)
        D.layers[3].fade_after = len(D.layers)
        if state.get("surplus"):
            D.layers[4].fade_after = len(D.layers)
        shifted = D.layer()
        f = (lambda x: d0 + shift - d1 * x) if moved == "demand" else (lambda x: s0 + shift + s1 * x)
        pts = plot.clip_line(f, 0, qmax * 1.05 + (shift / d1 if moved == "demand" else 0), 60)
        colour = BLUE if moved == "demand" else ORANGE
        item = shifted.path(pts, c=colour, w=6)
        item["from"] = [0, plot.Y(0) - plot.Y(shift)]          # slides from where the old curve was
        name = ("Offre avec la taxe" if state.get("tax") else "Nouvelle offre") if moved == "supply" else "Nouvelle demande"
        shifted.text(pts[-1][0] - 10, pts[-1][1] - 22, name, size=24, c=colour, anchor="end", bold=True)
        eq2 = D.layer()
        eq2.line(*plot.P(q, p), *plot.P(q2, p2), c="accent", w=4, arrow=True)
        _equilibrium(eq2, plot, q2, p2, unit, qunit, PURPLE, "Nouvel équilibre")
        change = (p2 - p) / p * 100
        summary = [f"Prix : {money(p, unit)} → {money(p2, unit)} ({'+' if change >= 0 else ''}{fr(change, 2)} %)",
                   f"Quantité : {fr(q, 3)} → {fr(q2, 3, qunit)}"]
        if state.get("tax"):
            consumer = p2 - p
            summary.append(f"Taxe {money(state['tax'], unit)} : {money(consumer, unit)} payés par les acheteurs")
    for key, name in (("ceiling", "Prix plafond"), ("floor", "Prix plancher")):
        if state.get(key) is not None:
            level = state[key]
            lay = D.layer()
            lay.line(plot.X(0), plot.Y(level), plot.X(qmax * 1.02), plot.Y(level), c=RED, w=4, dash=True)
            lay.text(plot.X(qmax * 1.02), plot.Y(level) - 12, f"{name} {money(level, unit)}", size=22, c=RED, anchor="end", bold=True)
            qd, qs = (d0 - level) / d1, ((level - s0) / s1 if s1 else math.inf)
            if (key == "ceiling" and level < p) or (key == "floor" and level > p):
                a, b = sorted((qd, min(qs, qmax)))
                lay.line(plot.X(a), plot.Y(level) + 26, plot.X(b), plot.Y(level) + 26, c=RED, w=6)
                gap = "Pénurie" if key == "ceiling" else "Excédent"
                lay.text((plot.X(a) + plot.X(b)) / 2, plot.Y(level) + 60, f"{gap} : {fr(b - a, 3, qunit)}", size=22, c=RED, bold=True)
                summary.append(f"{gap} de {fr(b - a, 3, qunit)}")
    out = D.layer()
    for i, line in enumerate(summary):
        if tall:
            out.text(10, height - 116 + 40 * i, line, size=phone.fit(line, 29, width - 20), c="text", anchor="start", bold=i == 0)
        else:
            out.text(width - 270, height * 0.42 + 40 * i, line, size=23, c="text", anchor="start", bold=i == 0)
    return D.out(price=round(p, 4), quantity=round(q, 4))


def _equilibrium(layer, plot, q, p, unit, qunit, colour, name):
    x, y = plot.P(q, p)
    layer.line(x, y, x, plot.Y(0), c=colour, w=2, dash=True)
    layer.line(x, y, plot.X(0), y, c=colour, w=2, dash=True)
    layer.circle(x, y, 11, fill=colour, c="card", w=3)
    layer.text(plot.X(0) + 12, y - 10, money(p, unit), size=21, c=colour, anchor="start", bold=True)
    layer.text(x, plot.Y(0) + 58, fr(q, 3, qunit), size=21, c=colour, bold=True)
    layer.text(x + 18, y - 18, name, size=22, c=colour, anchor="start", bold=True)


MARKET_DOC = ('{"step": n} the first n layers: 1 the axes, 2 the demand, 3 the supply, 4 the equilibrium (P*, Q* worked out), '
              'then the surplus areas if "surplus", then the shifted curve, then (its own step) the new equilibrium (an arrow from the old one) '
              'if "shift" or "tax", then the price ceiling / floor and the shortage / surplus it makes, then the summary; '
              'initial_state {"demand": [a, b] (P = a - b·Q), "supply": [c, d] (P = c + d·Q), "unit": "€", '
              '"quantity_unit": "t", "product": "Le café", optional "surplus": true, "shift": +2 (the price of the '
              '"shifted": "supply" or "demand" curve moves by that, per unit), "tax": 1.5 (a tax per unit: the supply '
              'goes up by it, who pays it worked out), "ceiling": price or "floor": price} (supply and demand, the '
              'equilibrium worked out exactly: never write P* or Q* yourself); or, when the quantity on sale does not depend on the price (tickets, seats, a work of art, one single object), '
              'an upright supply, the voice saying first a LOW price and how many want it there, more than there are, so that the price has a reason to rise: {"demand": [a, b], "fixed": 10, "fixed_after": 1, "unit": "€", "quantity_unit": "billets"} (steps: 1 the axes, 2 the demand, 3 what is on sale, 4 the price it can '
              'reach, then with "fixed_after" the line slides and the new price)')


# ---- TAX_BRACKETS: a progressive tax, the income cut by the brackets
def tax_numbers(brackets, income):
    """[(low, high, rate %, taxed part, tax)], total tax."""
    rows, total = [], 0.0
    for i, (low, rate) in enumerate(brackets):
        high = brackets[i + 1][0] if i + 1 < len(brackets) else math.inf
        part = max(0.0, min(income, high) - low)
        rows.append((low, high, rate, part, part * rate / 100))
        total += part * rate / 100
    return rows, total


def _tanks(state):
    """(tanks the income reaches, full from the start, filled at the end): one income over two scenes, the second one going on from the first."""
    n = sum(state["income"] > low for low, _ in state["brackets"])
    return n, state.get("already", 0), state.get("filled", n)


def tax_problem(state):
    b = state.get("brackets")
    if not (isinstance(b, list) and 2 <= len(b) <= 7 and all(isinstance(x, list) and len(x) == 2 and all(number(v) for v in x) for x in b)):
        return 'TAX_BRACKETS "brackets": 2 to 7 [threshold, rate %] from the lowest ([[0, 0], [10000, 10], [30000, 30]...])'
    if b[0][0] != 0 or any(b2[0] <= b1[0] for b1, b2 in zip(b, b[1:])) or any(not 0 <= x[1] <= 100 for x in b):
        return 'TAX_BRACKETS "brackets": the first threshold 0, thresholds rising, rates from 0 to 100'
    problem = check_numbers(state, {"income": (1, 1e9, True)})
    if problem:
        return "TAX_BRACKETS " + problem
    if sum(state["income"] > low for low, _ in b) > 5:
        return 'TAX_BRACKETS "income": 5 brackets reached at most, to be read'
    n, already, filled = _tanks(state)
    if not (isinstance(already, int) and isinstance(filled, int) and 0 <= already < filled <= n):
        return f'TAX_BRACKETS "already", "filled": tanks out of the {n} this income reaches, "already" under "filled"'
    if not short_text(state.get("unit"), 8) or not short_text(state.get("title"), 40):
        return 'TAX_BRACKETS "unit", "title": short texts'
    return None


def tax_draw(state, width, height):
    """One tank a bracket, the income poured from the first to the last: each fills up before the next one gets a euro. The curve of the rates it was
    until 2026-12-24 showed neither the 0 % bracket nor the money (looked at before the first video on the subject)."""
    brackets, income, unit = state["brackets"], state["income"], _unit(state)
    rows, total = tax_numbers(brackets, income)
    reached = [r for r in rows if r[3] > 0]
    n, D = len(reached), Drawing(width, height)
    euros = lambda v: money(round(v), unit) if v >= 100 or not v else money(v, unit)      # noqa: E731
    zero = f"0 {unit}"
    full = max([r[3] for r in reached[:-1]] + [1.25 * reached[-1][3]])      # the last one keeps room over its money: no end
    tall = height > 0.8 * width                       # the phone: narrower tanks, their texts on two lines, larger for the drawing's size
    top, floor, left, right = 150, height - 165, 50, width - (390 if state.get("rates") else 50)
    if tall:
        top, floor, left, right = 190, height - (270 if state.get("rates") else 175), 0, width
    gap = (right - left) / n
    wide, k, X = min(250, gap * (0.8 if tall else 0.74)), (floor - top) / full, lambda i: left + gap * (i + 0.5)      # noqa: E731
    colours, big = (GREEN, BLUE, ORANGE, RED, PURPLE, "#06B6D4", "#EC4899"), (30 if n <= 3 else 24 if n == 4 else 19) if tall else 30 if n <= 4 else 22
    small = (27 if n <= 3 else 23 if n == 4 else 19) if tall else 24 if n <= 4 else 17
    empty = D.layer()
    edge_l, edge_r = X(0) - wide / 2, max(X(n - 1) + wide / 2, X(0) - wide / 2 + 700)
    if tall:
        edge_l = min(edge_l, 20)
    says = ["the empty tanks with their rates, and the income to pour"]
    empty.text(edge_l, 46, f"{euros(income)} à taxer", size=34, c="accent", anchor="start", bold=True)
    for i, (low, high, rate, part, _) in enumerate(reached):
        x, open_ = X(i), i == n - 1                                  # the last one reached is not full: open at the top
        y = floor - k * (part if not open_ else max(1.25 * part, 0.62 * full))
        empty.path([(x - wide / 2, y), (x - wide / 2, floor), (x + wide / 2, floor), (x + wide / 2, y)], c="muted", w=5, draw=False)
        low_tank = not open_ and k * part <= 70                       # its amount is written over it: the rate goes above
        empty.text(x, y - 20 - (big * 1.3 if low_tank else 0), f"{fr(rate, 3)} %", size=big + 6, c=colours[i], bold=True)
        first, second = ("au-delà de", euros(low)) if open_ and i else ("jusqu'à", euros(high)) if high < math.inf else ("tout", "")
        if tall:
            empty.text(x, floor + 34, first, size=small, c="text")
            empty.text(x, floor + 34 + small * 1.15, second, size=small, c="text")
        else:
            empty.text(x, floor + 44, f"{first} {second}".strip(), size=small, c="text")
    _, already, filled = _tanks(state)
    for i, (low, high, rate, part, tax) in enumerate(reached[:filled]):
        layer, x, h = empty if i < already else D.layer(), X(i), max(6, k * part)
        if i < already:
            layer.rect(x - wide / 2 + 4, floor - h, wide - 8, h, fill=colours[i], c=colours[i], sw=0, rx=2)
        else:
            layer.anim("rect", {"y": [floor - h * j / 20 for j in range(21)], "height": [h * j / 20 for j in range(21)]}, 1.4, delay=0.1, x=x - wide / 2 + 4, w=wide - 8,
                       fill=colours[i], c=colours[i], sw=0, rx=2)
        if i:                                                     # what goes over the tank before falls in this one (« aucun débordement visible », twice)
            brim, land = floor - k * reached[i - 1][3], floor - h
            edge = X(i - 1) + wide / 2
            peak, inlet = min(brim, floor - k * (part if i < n - 1 else max(1.25 * part, 0.62 * full))) - 14, x - wide / 2 + min(22, wide * 0.1)
            layer.path([(edge - 26, brim - 4), (edge - 6, peak), (inlet - 10, peak), (inlet, peak + 14), (inlet, max(land - 6, peak + 30))], c=colours[i], w=7, draw=False)
        inside = h > 70
        amount = layer if i < already else D.layer()              # each when the voice says it: with the money, « impôt : 1 978 € » came 8 s early
        amount.text(x, floor - h / 2 + 10 if inside else floor - h - 16, euros(part), size=big, c="#FFFFFF" if inside else colours[i], bold=True)
        due = layer if i < already else D.layer()
        if tall:
            due.text(x, floor + 118, "impôt", size=small, c=colours[i], bold=True)
            due.text(x, floor + 118 + big * 1.15, euros(tax) if tax else zero, size=big, c=colours[i], bold=True)
        else:
            due.text(x, height - 40, f"impôt : {euros(tax) if tax else zero}", size=big - 2, c=colours[i], bold=True)
        if i >= already:
            says += [f"the money pours into tank number {'one two three four five'.split()[i]}, nothing written yet", f"the amount poured in it: {euros(part)}", f"its tax: impôt : {euros(tax) if tax else zero}"]
    marginal = next(rate for low, high, rate, _, _ in rows if low <= income < high)
    average = total / income * 100
    if filled < n:                                            # the other scene goes on
        return D.out(tax=round(total, 2), average=round(average, 3), marginal=marginal, says=says)
    end, x = D.layer(), width - 350
    says.append(f"the whole tax: {euros(total) if total else zero}")
    end.text(edge_l if tall else edge_r, 96 if tall else 46, f"Impôt en tout : {euros(total) if total else zero}", size=34, c="accent", anchor="start" if tall else "end", bold=True)
    if state.get("rates"):
        last = D.layer()
        says.append("the marginal rate and the average one")
        for m, (name, value, colour) in enumerate((("Taux marginal", marginal, RED), ("Taux moyen", average, GREEN))):
            if tall:
                last.text(width * (0.25 + 0.5 * m), height - 62, name, size=27, c="text", bold=True)
                last.text(width * (0.25 + 0.5 * m), height - 18, f"{fr(value, 3)} %", size=38, c=colour, bold=True)
                continue
            last.text(x, 410 + 90 * m, name, size=26, c="text", anchor="start", bold=True)
            last.text(x, 452 + 90 * m, f"{fr(value, 3)} %", size=38, c=colour, anchor="start", bold=True)
    return D.out(tax=round(total, 2), average=round(average, 3), marginal=marginal, says=says)


TAX_DOC = ('{"step": n} the first n layers: 1 one empty tank for each bracket the income reaches, its rate over it, and the income to pour; then three steps for each tank: it fills up '
           'with its part of the income (the next one only gets what goes over), then the amount poured, then its tax under it; last the whole tax; initial_state {"brackets": [[0, 0], [10000, 10], '
           '[30000, 30]] (invented here: thresholds and rates % FROM THE RESEARCH, with their year in the narration), "income": 40000, "unit": "€", optional "filled": 1 (stop after that many tanks, no total yet) and "already": 1 (that many are full from the start): ONE income over two scenes, '
           'the first {"filled": 1}, the next {"already": 1}, never another income to show a part of it; a threshold is the last euro of the bracket before, 11600 and not 11601; optional "rates": true (one more '
           'step: the marginal rate and the average one, only when the video explains them)} (amounts written to the euro: say them so, never the cents; the voice says « bac » or '
           '« tranche », as they fill; the tanks drawn are the brackets THIS income reaches, never « tous les taux du barème »; the voice says once the year of the scale and that it is one person alone, « une personne seule »)')


# ---- BREAK_EVEN: cost = fixed + variable × Q, revenue = price × Q
def break_even_problem(state):
    problem = check_numbers(state, {"fixed": (0, 1e10, True), "variable": (0, 1e8, True), "price": (0, 1e8, True)})
    if problem:
        return "BREAK_EVEN " + problem
    if state["price"] <= state["variable"]:
        return 'BREAK_EVEN "price" above "variable" (else every unit sold loses money: no break-even)'
    if state.get("at") is not None and not (number(state["at"]) and state["at"] > 0):
        return 'BREAK_EVEN "at": a quantity sold (> 0)'
    if not short_text(state.get("unit"), 8) or not short_text(state.get("quantity_unit"), 16):
        return 'BREAK_EVEN "unit", "quantity_unit": short texts'
    return None


def break_even_draw(state, width, height):
    F, v, p, unit = state["fixed"], state["variable"], state["price"], _unit(state)
    qunit = _unit(state, "quantity_unit", "")
    q0 = F / (p - v)
    qmax = max(q0 * 2, (state.get("at") or 0) * 1.15)
    tall = phone.is_tall(width, height)
    plot = Plot((92, 70, width - 30, height - 280) if tall else (130, 70, width - 320, height - 100), (0, qmax), (0, p * qmax * 1.05))
    tx, ty = (10, height - 278) if tall else (width - 290, 0)        # the result: beside the curves, under them on the phone
    D = Drawing(width, height)
    base = D.layer()
    plot.axes(base, f"Quantité vendue{(' (' + qunit + ')') if qunit else ''}", f"Montant ({unit})", xfmt=lambda x: fr(x, 3), yfmt=lambda y: fr(y, 3), below=100 if tall else 66)
    fixed = D.layer()
    fixed.line(*plot.P(0, F), *plot.P(qmax, F), c="muted", w=3, dash=True)
    fixed.text(plot.X(qmax), plot.Y(F) - 12, f"Coûts fixes {money(F, unit)}", size=22, c="muted", anchor="end")
    cost = D.layer()
    end = plot.P(qmax, F + v * qmax)
    cost.path([plot.P(0, F), end], c=RED, w=6)
    cost.text(end[0] - 10, end[1] + 38, "Coût total", size=24, c=RED, anchor="end", bold=True)
    revenue = D.layer()
    end = plot.P(qmax, p * qmax)
    revenue.path([plot.P(0, 0), end], c=GREEN, w=6)
    revenue.text(end[0] - 30, end[1] - 6, "Chiffre d'affaires", size=24, c=GREEN, anchor="end", bold=True)
    zones = D.layer()
    zones.poly([plot.P(0, 0), plot.P(0, F), plot.P(q0, p * q0)], fill=RED, op=0.16)
    zones.poly([plot.P(q0, p * q0), plot.P(qmax, F + v * qmax), plot.P(qmax, p * qmax)], fill=GREEN, op=0.16)
    zones.text(plot.X(q0 * 0.35), plot.Y(F * 0.55), "Perte", size=26, c=RED, bold=True)
    zones.text(plot.X(q0 + (qmax - q0) * 0.8), plot.Y((F + v * qmax * 0.9 + p * qmax * 0.9) / 2) + 10, "Bénéfice", size=26, c=GREEN, bold=True)
    point = D.layer()
    x, y = plot.P(q0, p * q0)
    point.line(x, y, x, plot.Y(0), c="accent", w=2, dash=True)
    point.circle(x, y, 12, fill="accent", c="card")
    point.text(x, plot.Y(0) + 58, fr(q0, 3, qunit), size=22, c="accent", bold=True)
    point.text(tx, ty + 140, "Seuil de rentabilité", size=30 if tall else 26, c="accent", anchor="start", bold=True)
    point.text(tx, ty + 182, f"Q = {money(F, unit)} ÷ ({money(p, unit)} − {money(v, unit)})", size=28 if tall else 21, c="text", anchor="start")
    point.text(tx, ty + 220, f"Q = {fr(q0, 3, qunit)}", size=30 if tall else 24, c="text", anchor="start", bold=True)
    if state.get("at"):
        at = state["at"]
        profit = p * at - F - v * at
        lay = D.layer()
        xa = plot.X(at)
        lay.line(xa, plot.Y(F + v * at), xa, plot.Y(p * at), c=GREEN if profit >= 0 else RED, w=6)
        result = f"{'Bénéfice' if profit >= 0 else 'Perte'} {money(abs(profit), unit)}"
        if tall:
            lay.text(tx, ty + 264, f"À {fr(at, 3, qunit)} : {result}", size=phone.fit(f"À {fr(at, 3, qunit)} : {result}", 30, width - 20), c=GREEN if profit >= 0 else RED, anchor="start", bold=True)
        else:
            lay.text(tx, 290, f"À {fr(at, 3, qunit)} :", size=22, c="text", anchor="start")
            lay.text(tx, 328, result, size=24, c=GREEN if profit >= 0 else RED, anchor="start", bold=True)
    return D.out(break_even=round(q0, 4))


BREAK_EVEN_DOC = ('{"step": n} the first n layers: 1 the axes, 2 the fixed costs, 3 the total cost, 4 the revenue, 5 the loss '
                  'and profit zones, 6 the break-even point worked out, then (with "at") the profit at that quantity; '
                  'initial_state {"fixed": 2000, "variable": 5, "price": 15, "unit": "€", "quantity_unit": "pizzas", '
                  'optional "at": 300} (a firm: when does it start earning?)')


# ---- COMPOUND: a sum growing at a rate, with or without a yearly payment
def compound_numbers(state):
    start, rate, years, yearly = state["start"], state["rate"] / 100, int(state["years"]), state.get("yearly") or 0
    rows, value, paid = [], start, start
    for _ in range(years):
        value = value * (1 + rate) + yearly
        paid += yearly
        rows.append((value, paid))
    return rows


def compound_problem(state):
    problem = check_numbers(state, {"start": (0, 1e10, True), "rate": (-50, 100, True), "years": (1, 60, True),
                                    "yearly": (0, 1e9, False)})
    if problem:
        return "COMPOUND " + problem
    if state["start"] == 0 and not state.get("yearly"):
        return 'COMPOUND: a "start" or a "yearly" payment above 0'
    if not short_text(state.get("unit"), 8):
        return 'COMPOUND "unit": a short text'
    return None


def compound_draw(state, width, height):
    rows, unit = compound_numbers(state), _unit(state)
    years = len(rows)
    top = max(max(v for v, _ in rows), state["start"]) * 1.12
    tall = phone.is_tall(width, height)
    plot = Plot((92, 70, width - 30, height - 240) if tall else (130, 80, width - 330, height - 100), (0, years + 1), (0, top))
    tx, ty, more = (10, height - 246, 1.35) if tall else (width - 290, 0, 1)
    D = Drawing(width, height)
    base = D.layer()
    plot.axes(base, "Années", f"Valeur ({unit})", xfmt=lambda x: fr(x, 2) if abs(x - round(x)) < 1e-9 else "", yfmt=lambda y: fr(y, 3))
    bar = max(6, (plot.X(1) - plot.X(0)) * 0.7)
    base.rect(plot.X(0) + 2, plot.Y(state["start"]), bar * 0.45, plot.Y(0) - plot.Y(state["start"]), fill=BLUE, c=BLUE, sw=0, rx=2)      # « voici un placement de 100 € », said on empty axes
    base.text(plot.X(0) + 6, plot.Y(state["start"]) - 16, f"Départ : {money(state['start'], unit)}", size=26, c=BLUE, anchor="start", bold=True)["until"] = 1
    size = math.ceil(years / 5)                       # the years in at most 5 groups, one layer each
    for first in range(1, years + 1, size):
        layer = D.layer()
        for year in range(first, min(years, first + size - 1) + 1):
            value, paid = rows[year - 1]
            x = plot.X(year)
            layer.rect(x - bar / 2, plot.Y(paid), bar, plot.Y(0) - plot.Y(paid), fill=BLUE, c=BLUE, sw=0, rx=2)
            if value > paid:
                layer.rect(x - bar / 2, plot.Y(value), bar, plot.Y(paid) - plot.Y(value), fill=ORANGE, c=ORANGE, sw=0, rx=2)      # not green: on this channel's page BLUE is a green too
    end = D.layer()
    value, paid = rows[-1]
    end.rect(tx, ty + 110, 26, 26, fill=BLUE, c=BLUE, sw=0, rx=4)
    exact = lambda v: money(v, unit) if abs(v) >= 1000 or abs(v - round(v)) < 0.005 else f"{v:.2f} {unit}".replace(".", ",")      # noqa: E731  « Intérêts : 10,25 € » beside « Après 2 ans : 110 € »
    end.text(tx + 36, ty + 132, f"Versé : {exact(paid)}", size=22 * more, c="text", anchor="start")
    end.rect(tx, ty + 152, 26, 26, fill=ORANGE, c=ORANGE, sw=0, rx=4)
    end.text(tx + 36, ty + 174, f"Intérêts : {exact(value - paid)}", size=22 * more, c="text", anchor="start")
    end.text(tx, ty + (214 if tall else 232), f"Après {years} an{'s' if years > 1 else ''} : {exact(value)}", size=25 * more, c="text", anchor="start", bold=True)
    if state["rate"] > 0:
        double = math.log(2) / math.log(1 + state["rate"] / 100)
        end.text(width - 10 if tall else tx, ty + (132 if tall else 274), f"Doublement en {fr(double, 2)} ans", size=20 if tall else 22, c="muted", anchor="end" if tall else "start")
    return D.out(final=round(value, 2))


COMPOUND_DOC = ('{"step": n} the first n layers: 1 the axes and the amount placed at the start, then the years in groups (what was paid in, blue; the interest '
                'on top, in another colour), then the final value and the doubling time worked out; initial_state {"start": 1000, '
                '"rate": 5 (% a year), "years": 30, optional "yearly": 1200 (paid in each year), "unit": "€"} (compound '
                'interest: the interest earns interest)')


# ---- EXCHANGE: an amount converted at a rate, then at a new rate
def exchange_problem(state):
    problem = check_numbers(state, {"amount": (0.01, 1e12, True), "rate": (1e-6, 1e6, True), "new_rate": (1e-6, 1e6, False)})
    if problem:
        return "EXCHANGE " + problem
    if not all(isinstance(state.get(k), str) and 1 <= len(state[k]) <= 12 for k in ("from", "to")):
        return 'EXCHANGE "from", "to": the two currencies ("EUR", "USD", "€", "$")'
    return None


def exchange_draw(state, width, height):
    if phone.is_tall(width, height):
        return phone.exchange(state, width, height)
    a, rate, src, dst = state["amount"], state["rate"], state["from"], state["to"]
    D = Drawing(width, height)
    mid = height / 2 - 30
    left = D.layer()
    left.rect(60, mid - 90, 340, 180, fill="card", c=BLUE, sw=4, rx=24)
    left.text(230, mid - 20, src, size=28, c=BLUE, bold=True)
    left.text(230, mid + 40, fr(a, 4), size=44, c="text", bold=True)
    arrow = D.layer()
    arrow.line(430, mid, width - 450, mid, c="accent", w=6, arrow=True, draw=True)
    arrow.text(width / 2, mid - 26, f"1 {src} = {fr(rate, 4)} {dst}", size=28, c="accent", bold=True)
    arrow.text(width / 2, mid + 50, f"{fr(a, 4)} × {fr(rate, 4)}", size=24, c="muted")
    right = D.layer()
    right.rect(width - 420, mid - 90, 340, 180, fill="card", c=GREEN, sw=4, rx=24)
    right.text(width - 250, mid - 20, dst, size=28, c=GREEN, bold=True)
    right.text(width - 250, mid + 40, fr(a * rate, 4), size=44, c="text", bold=True)
    out = {"converted": round(a * rate, 6)}
    if state.get("new_rate"):
        new = state["new_rate"]
        change = (new - rate) / rate * 100
        later = D.layer(fade_after=None)
        later.text(width / 2, mid + 150, f"Puis 1 {src} = {fr(new, 4)} {dst} ({'+' if change >= 0 else ''}{fr(change, 2)} %)", size=28,
                   c=GREEN if change >= 0 else RED, bold=True)
        later.text(width / 2, mid + 196, f"{fr(a, 4)} {src} → {fr(a * new, 4)} {dst} : {phone.coin(src)} {'monte' if change >= 0 else 'baisse'}, {phone.coin(dst)} {'baisse' if change >= 0 else 'monte'}",
                   size=24, c="text")
        out["new_converted"] = round(a * new, 6)
    return D.out(**out)


EXCHANGE_DOC = ('{"step": n} the first n layers: 1 the amount, 2 the rate and the arrow, 3 the amount converted, 4 (with '
                '"new_rate") the new rate, the change in % and what the same amount gives now; initial_state {"amount": 100, '
                '"from": "EUR", "to": "USD", "rate": 1.08, optional "new_rate": 1.15} (the rates FROM THE RESEARCH, dated)')


PIECES = {
    "MARKET": Piece((1500, 720), market_problem, market_draw, MARKET_DOC, (640, 720)),
    "TAX_BRACKETS": Piece((1500, 680), tax_problem, tax_draw, TAX_DOC, (640, 690)),
    "BREAK_EVEN": Piece((1500, 680), break_even_problem, break_even_draw, BREAK_EVEN_DOC, (640, 720)),
    "COMPOUND": Piece((1500, 660), compound_problem, compound_draw, COMPOUND_DOC, (640, 680)),
    "EXCHANGE": Piece((1400, 520), exchange_problem, exchange_draw, EXCHANGE_DOC, (640, 650)),
}
