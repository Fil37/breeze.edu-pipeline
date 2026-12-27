"""
The economics drawings composed again for the phone (the vertical video): the same steps, the same figures, one thing under the other. Only shrunk to the
phone's width, their amounts were 13 to 20 px high on 1080 (2026-12-25). Each function has as many layers as the wide drawing it replaces: the steps of
the storyboard are the same for both. The curves (MARKET, BREAK_EVEN, COMPOUND) stay in economics.py: only their frame changes.
"""

import math

from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, fr


def coin(code):
    """« l'euro », « le dollar »: what a beginner calls it."""
    return {"EUR": "l'euro", "€": "l'euro", "USD": "le dollar", "$": "le dollar", "GBP": "la livre", "JPY": "le yen", "CHF": "le franc suisse"}.get(str(code).strip().upper(), f"le {code}")


def is_tall(width, height):
    return height > 0.8 * width


def fit(text, size, room):
    """The size at which this text holds in `room` px."""
    return round(min(size, room / (0.58 * max(1, len(text)))), 1)


def split(state, width, height, money, unit):
    parts, take = state["parts"], state.get("mode", "take") == "take"
    total = state["total"] if take else sum(p["value"] for p in parts)
    D, k, rows = Drawing(width, height), (width - 20) / total, len(parts) + (2 if take else 1)
    gap = min(150, height / rows)
    bar, y = min(64, gap - 50), lambda i: gap * i      # noqa: E731

    def row(layer, i, name, amount, start, value, colour, slide=False):
        layer.text(10, y(i) + 30, name, size=fit(name, 28, 370), c="text" if colour == BLUE and take else colour, anchor="start", bold=True)
        layer.text(width - 10, y(i) + 30, amount, size=fit(amount, 30, 230), c="text" if colour == BLUE and take else colour, anchor="end", bold=True)
        item = layer.rect(10 + k * start, y(i) + 42, max(4, k * value), bar, fill=colour, c=colour, sw=0, rx=8)
        if slide:
            item["from"] = [0, -gap]
    at = total if take else 0.0
    if take:
        row(D.layer(), 0, state["whole"], money(total, unit), 0, total, BLUE)
    for i, p in enumerate(parts):
        colour = (RED, ORANGE, PURPLE, "#EC4899", "#06B6D4")[i] if take else (BLUE, ORANGE, PURPLE, "#06B6D4", "#EC4899")[i]
        x = at - p["value"] if take else at
        row(D.layer(), i + (1 if take else 0), p["label"], ("− " if take else "+ ") + money(p["value"], unit), x, p["value"], colour, True)
        at = x if take else at + p["value"]
    value = at if take else total
    row(D.layer(), rows - 1, (state.get("left") or "Ce qui reste") if take else state["whole"], money(value, unit), 0, value, GREEN)
    return D.out(result=round(value, 4))


def basket(state, width, height, money, unit, counts, prices, cash, years, item):
    D, gap = Drawing(width, height), (height - 120) / len(years)
    for i, year in enumerate(years):
        layer, y, n = D.layer(), gap * i, counts[i]
        layer.text(10, y + 32, "Aujourd'hui" if year == 0 else f"Dans {year} an" + ("s" if year > 1 else ""), size=29, c="text", anchor="start", bold=True)
        said = f"{money(cash[i], unit)} ÷ {money(prices[i], unit)}"
        layer.text(width - 10, y + 32, said, size=fit(said, 29, 370), c=RED if i else GREEN, anchor="end", bold=True)
        for j in range(math.ceil(n - 1e-9)):
            share, x = min(1.0, n - j), 10 + 52 * j
            layer.rect(x, y + 52, 44, 58, fill="card", c="border", sw=2, rx=6)
            layer.rect(x, y + 52, 44 * share, 58, fill=ORANGE, c=ORANGE, sw=0, rx=6)["delay"] = 0.3 + 0.12 * j
        layer.text(10, y + 146, f"{fr(n, 2 if n < 10 else 3, item)}", size=30, c=ORANGE, anchor="start", bold=True)
    end, change = D.layer(), (counts[-1] / counts[0] - 1) * 100
    first = f"Prix : + {fr(state['rate'], 3)} % par an, " + (f"argent : + {fr(state['raise'], 3)} % par an" if state.get("raise") else "même argent")
    end.text(width / 2, height - 60, first, size=fit(first, 30, width - 20), c="accent", bold=True)
    end.text(width / 2, height - 18, f"On achète {fr(abs(change), 2)} % de {'moins' if change < 0 else 'plus'}", size=34, c="accent", bold=True)
    return D.out(counts=counts, prices=prices)


def loan(state, width, height, money, unit, pay, years):
    from app.pieces.daily import about, rounded
    D, base, step = Drawing(width, height), 420, (width - 20) / len(years)
    yearly = state.get("payments") == "year"
    a_year = pay * (1 if yearly else 12)
    k, bar = 270 / a_year, max(8, step * 0.78)
    head = f"{money(state['amount'], unit)} à {fr(state['rate'], 3)} % sur {state['years']} an" + ("s" if state["years"] > 1 else "")
    first = D.layer()
    first.text(10, 34, head, size=fit(head, 34, width - 20), c="text", anchor="start", bold=True)
    first.text(10, 80, f"{'Payé chaque année' if yearly else 'Mensualité'} : {money(pay, unit)}", size=34, c="accent", anchor="start", bold=True)
    first.line(4, base, width - 4, base, c="ink", w=4)
    for i in range(len(years)):
        first.rect(10 + step * i + (step - bar) / 2, base - 270, bar, 270, fill="card", c="muted", sw=2, rx=2)
    cost, back = D.layer(), D.layer()
    for i, (interest, capital, _) in enumerate(years):
        x = 10 + step * i + (step - bar) / 2
        cost.rect(x, base - k * (interest + capital), bar, k * interest, fill=RED, c=RED, sw=0, rx=2)["delay"] = 0.05 * i
        back.rect(x, base - k * capital, bar, k * capital, fill=BLUE, c=BLUE, sw=0, rx=2)["delay"] = 0.05 * i
    ends = sorted({0, len(years) - 1})
    for i in ends:
        cost.text(10 if i == 0 and len(ends) > 1 else width - 10 if i else width / 2, base + 34, f"An {i + 1}", size=25, c="muted", anchor="start" if i == 0 and len(ends) > 1 else "end" if i else "middle")
    cost.text(10, base + 84, f"Intérêts, an 1 : {money(years[0][0], unit)}" if yearly else "Intérêts", size=30, c=RED, anchor="start", bold=True)
    back.text(width - 10, base + 84, "Remboursé" if yearly else "Dette remboursée", size=30, c=BLUE, anchor="end", bold=True)
    total, end = a_year * state["years"], D.layer()
    for j, (name, value, colour) in enumerate((("Emprunté", state["amount"], BLUE), ("Coût du crédit", total - state["amount"], RED), ("Remboursé en tout", total, "text"))):
        end.text(10, base + 146 + 48 * j, name, size=30, c="text", anchor="start")
        shown = about(value) + money(rounded(value, total), unit) if total >= 1000 else money(value, unit)
        end.text(width - 10, base + 146 + 48 * j, shown, size=fit(shown, 36, 300), c=colour, anchor="end", bold=True)
    return D.out(monthly=round(pay, 2), cost=round(total - state["amount"], 2), first_interest=round(years[0][0], 2))


def percent(state, width, height, money, unit, values):
    D, n, base = Drawing(width, height), len(values), height - 130
    gap, k = (width - 20) / n, (base - 100) / max(values)
    w, X = gap * 0.7, lambda i: 10 + gap * (i + 0.5)      # noqa: E731
    big = min(fit(money(v, unit), 36, w - 8) for v in values)
    first = D.layer()
    first.line(4, base, width - 4, base, c="ink", w=4)
    for i, v in enumerate(values):
        layer, c = first if i == 0 else D.layer(), state["changes"][i - 1] if i else 0
        colour = BLUE if not i else GREEN if c > 0 else RED
        layer.rect(X(i) - w / 2, base - k * v, w, k * v, fill=colour, c=colour, sw=0, rx=6)
        inside = k * v > 90
        layer.text(X(i), base - k * v + (54 if inside else -18), money(v, unit), size=big, c="#FFFFFF" if inside else "text", bold=True)
        if i:
            said, times = f"{'+' if c > 0 else '−'} {fr(abs(c), 3)} %", f"× {fr(1 + c / 100, 4)}"
            layer.line(X(i - 1) + 10, base + 28, X(i) - 10, base + 28, c=colour, w=4, arrow=True)
            layer.text((X(i - 1) + X(i)) / 2, base + 72, said, size=fit(said, 34, gap - 6), c=colour, bold=True)
            layer.text((X(i - 1) + X(i)) / 2, base + 112, times, size=fit(times, 30, gap - 6), c="text")
    if n < 3:
        return D.out(values=[round(v, 4) for v in values], whole=round((values[-1] / values[0] - 1) * 100, 4))
    end, whole = D.layer(), (values[-1] / values[0] - 1) * 100
    end.line(X(0) - w / 2, base - k * values[0], X(n - 1) + w / 2, base - k * values[0], c="accent", w=4, dash=True)
    end.text(width / 2, 40, "En tout : " + ("retour au départ" if abs(whole) < 0.005 else f"{'+' if whole > 0 else '−'} {fr(abs(whole), 3)} %"), size=40, c="accent", bold=True)
    return D.out(values=[round(v, 4) for v in values], whole=round(whole, 4))


def mean(state, width, height, money, unit):
    before, D = sorted(state["values"]), Drawing(width, height)
    after = [*before, state["newcomer"]]
    gap = width / len(after)
    X, r = lambda i: gap * (i + 0.5), min(34, gap * 0.36)      # noqa: E731
    big = min(27, *[fit(money(v, unit), 27, 1.9 * gap) for v in after])
    where = lambda x, text, size: min(max(x, 0.3 * size * len(text) + 4), width - 0.3 * size * len(text) - 4)      # noqa: E731

    def person(layer, i, y, value, colour):       # the amounts on two lines in turn: side by side they would touch
        layer.circle(X(i), y - r * 1.5, r * 0.62, fill=colour, c="ink", w=2)
        layer.path([(X(i) - r, y + r * 1.2), (X(i) - r * 0.8, y - r * 0.5), (X(i) + r * 0.8, y - r * 0.5), (X(i) + r, y + r * 1.2)], c="ink", w=2, fill=colour, draw=False, close=True)
        layer.text(where(X(i), money(value, unit), big), y + r * 1.2 + (32 if i % 2 == 0 else 64), money(value, unit), size=big, c=ORANGE if colour == ORANGE else "text", bold=True)

    def marks(values, y):
        n, average = len(values), sum(values) / len(values)
        middle = values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2
        mx, below = X((n - 1) / 2), sum(v < average for v in values)
        mark, layer = mx if min(values) == max(values) else X(below - 0.5) if below < n else X(n - 1), D.layer()
        text = f"Médiane : {money(middle, unit)}"
        layer.line(mx, y - 112, mx, y - 78, c=GREEN, w=6, arrow=True)
        layer.text(where(mx, text, 32), y - 124, text, size=32, c=GREEN, bold=True)
        layer, text = D.layer(), f"Moyenne : {money(average, unit)}"
        layer.line(mark, y + 168, mark, y + 124, c=RED, w=6, arrow=True)
        layer.text(where(mark, text, 32), y + 202, text, size=32, c=RED, bold=True)
    one = D.layer()
    for i, v in enumerate(before):
        person(one, i, 158, v, BLUE)
    marks(before, 158)
    second = D.layer()
    for i, v in enumerate(before):
        person(second, i, 548, v, BLUE)
    start = len(second.items)
    person(second, len(before), 548, state["newcomer"], ORANGE)
    for item in second.items[start:]:
        item["from"] = [200, 0]
    marks(after, 548)
    return D.out()


def bank(state, width, height, amount, who, zero):
    D, y, w = Drawing(width, height), 96, (width - 24) / 2
    boxes, x = D.layer(), lambda i: (w + 24) * i      # noqa: E731
    for i, lines in enumerate((("Ce qu'on doit", "à la banque"), ("Les comptes", "des clients"))):
        boxes.rect(x(i) + 2, y, w - 4, 270, fill="card", c="border", sw=3, rx=12)
        for j, line in enumerate(lines):
            boxes.text(x(i) + w / 2, 34 + 38 * j, line, size=32, c="text", bold=True)
    for i, (text, colour) in enumerate(((f"Dette de {who}", RED), (f"Compte de {who}", GREEN))):
        layer = D.layer(fade_after=4, hide=True)
        layer.rect(x(i) + 16, y + 50, w - 32, 170, fill=colour, c="ink", sw=3, rx=10)["from"] = [0, -60]
        layer.text(x(i) + w / 2, y + 116, text, size=fit(text, 30, w - 48), c="#FFFFFF", bold=True)["from"] = [0, -60]
        layer.text(x(i) + w / 2, y + 180, f"+ {amount}", size=fit(f"+ {amount}", 42, w - 48), c="#FFFFFF", bold=True)["from"] = [0, -60]
    made = D.layer(fade_after=4, hide=True)
    made.text(width / 2, y + 340, "Argent en plus dans l'économie :", size=34, c="accent", bold=True)
    made.text(width / 2, y + 396, amount, size=48, c="accent", bold=True)
    end = D.layer()
    for i in (0, 1):
        end.rect(x(i) + 16, y + 50, w - 32, 170, fill="card", c="muted", sw=3, rx=10)
        end.text(x(i) + w / 2, y + 152, zero, size=46, c="muted", bold=True)
    end.text(width / 2, y + 340, "Prêt remboursé :", size=36, c="accent", bold=True)
    end.text(width / 2, y + 392, "cet argent disparaît", size=36, c="accent", bold=True)
    return D.out(created=state["amount"])


def exchange(state, width, height):
    a, rate, src, dst = state["amount"], state["rate"], state["from"], state["to"]
    D, x = Drawing(width, height), width / 2

    def box(layer, y, name, value, colour):
        layer.rect(120, y, width - 240, 140, fill="card", c=colour, sw=4, rx=24)
        layer.text(x, y + 48, name, size=32, c=colour, bold=True)
        layer.text(x, y + 112, value, size=fit(value, 54, width - 270), c="text", bold=True)
    box(D.layer(), 4, src, fr(a, 4), BLUE)
    arrow, text, sums = D.layer(), f"1 {src} = {fr(rate, 4)} {dst}", f"{fr(a, 4)} × {fr(rate, 4)}"
    arrow.line(150, 160, 150, 288, c="accent", w=6, arrow=True, draw=True)
    arrow.text(190, 214, text, size=fit(text, 36, width - 200), c="accent", anchor="start", bold=True)
    arrow.text(190, 264, sums, size=fit(sums, 32, width - 200), c="text", anchor="start")
    box(D.layer(), 306, dst, fr(a * rate, 4), GREEN)
    out = {"converted": round(a * rate, 6)}
    if state.get("new_rate"):
        new, later = state["new_rate"], D.layer()
        change = (new - rate) / rate * 100
        lines = (f"Puis 1 {src} = {fr(new, 4)} {dst}", f"({'+' if change >= 0 else ''}{fr(change, 2)} %)", f"{fr(a, 4)} {src} → {fr(a * new, 4)} {dst}",
                 f"{coin(src)} {'monte' if change >= 0 else 'baisse'}, {coin(dst)} {'baisse' if change >= 0 else 'monte'}")
        for j, line in enumerate(lines):
            later.text(x, 500 + 44 * j, line, size=fit(line, 34, width - 20), c=(GREEN if change >= 0 else RED) if j != 2 else "text", bold=j != 2)
        out["new_converted"] = round(a * new, 6)
    return D.out(**out)
