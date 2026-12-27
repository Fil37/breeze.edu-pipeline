"""
What an economics video for beginners must be able to show (2026-12-24, as app/pieces/motion.py): an amount taken apart or built up (a payslip, the
price of a loaf), prices that rise while the money stays the same, a loan, percentages one after the other, the mean and the median, the money a loan
creates. The figures are worked out here; the ones given (rates, contributions, wages) come from the research.
"""

import math

from app.pieces import draw
from app.pieces import economics_tall as phone
from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, check_numbers, fr, number, short_text


def unit_of(state):
    return str(state.get("unit") or "€")[:8]


def money(value, unit):
    """« 60 € », not « 60,00 € », when it is a round amount."""
    return f"{fr(round(value), 12)} {unit}" if abs(value - round(value)) < 0.005 else draw.money(value, unit)


def rounded(value, total):
    """To the hundred on a big loan: « ≈ 51 801 € » written, « 51 800 € » said, and a revision for one euro (trial « credit », 2026-12-26)."""
    return round(value / 100) * 100 if total >= 50000 and abs(value - round(value / 100) * 100) > 0.005 else round(value)


def about(value):
    """« ≈ 524 € » for 523,81 €: written next to a payment in cents, « 524 € » was taken for a wrong sum."""
    return "" if abs(value - round(value)) < 0.005 else "≈ "


def cents(value, unit):
    """« 193,33 € »: 60 times 193 is not what is paid back, and the review counted it."""
    return money(value, unit) if abs(value - round(value)) < 0.005 else f"{value:,.2f}".replace(",", " ").replace(".", ",") + f" {unit}"


def _parts(v, most):
    return (isinstance(v, list) and 1 <= len(v) <= most
            and all(isinstance(p, dict) and p.get("label") and short_text(p["label"], 26) and number(p.get("value")) and 0 < p["value"] < 1e12 for p in v))


# ---- AMOUNT_SPLIT: what is taken off an amount, or what builds it up
def split_problem(state):
    if state.get("mode", "take") not in ("take", "add"):
        return 'AMOUNT_SPLIT "mode": "take" (parts taken off a total) or "add" (parts that build it)'
    if not _parts(state.get("parts"), 5):
        return 'AMOUNT_SPLIT "parts": 1 to 5 {"label": "Cotisations", "value": 550}'
    if not (state.get("whole") and short_text(state["whole"], 26) and short_text(state.get("left"), 26) and short_text(state.get("unit"), 8)):
        return 'AMOUNT_SPLIT "whole" (the total\'s name), "left" (what is left\'s name): short texts'
    if state.get("mode", "take") == "take":
        problem = check_numbers(state, {"total": (0.01, 1e12, True)})
        if problem:
            return "AMOUNT_SPLIT " + problem
        if sum(p["value"] for p in state["parts"]) >= state["total"]:
            return "AMOUNT_SPLIT: the parts taken off reach the total: nothing is left"
    return None


def split_draw(state, width, height):
    if phone.is_tall(width, height):
        return phone.split(state, width, height, money, unit_of(state))
    parts, unit, take = state["parts"], unit_of(state), state.get("mode", "take") == "take"
    total = state["total"] if take else sum(p["value"] for p in parts)
    D, x0, k = Drawing(width, height), 400, (width - 660) / total
    rows = len(parts) + (2 if take else 1)
    gap = (height - 40) / rows
    tall, y = min(82, gap * 0.66), lambda i: 30 + gap * i      # noqa: E731
    row = lambda layer, i, name, colour="text": layer.text(x0 - 30, y(i) + tall / 2 + 10, name, size=28, c=colour, anchor="end", bold=True)      # noqa: E731
    at = total if take else 0.0
    if take:
        first = D.layer()
        first.rect(x0, y(0), k * total, tall, fill=BLUE, c=BLUE, sw=0, rx=8)
        first.text(x0 + k * total + 18, y(0) + tall / 2 + 11, money(total, unit), size=32, c="text", anchor="start", bold=True)
        row(first, 0, state["whole"])
    for i, p in enumerate(parts):
        layer, line = D.layer(), i + (1 if take else 0)
        x = at - p["value"] if take else at
        colour = (RED, ORANGE, PURPLE, "#EC4899", "#06B6D4")[i] if take else (BLUE, ORANGE, PURPLE, "#06B6D4", "#EC4899")[i]
        edge = at if take else x
        if line:
            layer.line(x0 + k * edge, y(line) - (gap - tall), x0 + k * edge, y(line) + tall, c="muted", w=2, dash=True)
        layer.rect(x0 + k * x, y(line), max(4, k * p["value"]), tall, fill=colour, c=colour, sw=0, rx=8)["from"] = [0, -gap]
        layer.text(x0 + k * (x + p["value"]) + 18, y(line) + tall / 2 + 10, ("− " if take else "+ ") + money(p["value"], unit), size=28, c=colour, anchor="start", bold=True)
        row(layer, line, p["label"], colour)
        at = x if take else at + p["value"]
    end = D.layer()
    value = at if take else total
    end.rect(x0, y(rows - 1), k * value, tall, fill=GREEN, c=GREEN, sw=0, rx=8)
    end.text(x0 + k * value + 18, y(rows - 1) + tall / 2 + 11, money(value, unit), size=34, c=GREEN, anchor="start", bold=True)
    row(end, rows - 1, state.get("left") or "Ce qui reste" if take else state["whole"], GREEN)
    return D.out(result=round(value, 4))


SPLIT_DOC = ('{"step": n} the first n layers: "take": 1 the total, then one step for each part taken off, last what is left, worked out; "add": one step for each part put '
             'after the one before, last the total; initial_state {"mode": "take", "total": 2500, "whole": "Salaire brut", "parts": [{"label": "Cotisations", "value": 550}, '
             '{"label": "Impôt", "value": 60}], "left": "Net versé", "unit": "€"} or {"mode": "add", "whole": "Prix du pain", "parts": [{"label": "Le blé", "value": 0.2}, ...]} '
             '(1 to 5 parts, bars to scale: a payslip, a price, a budget, the value added at each stage; amounts FROM THE RESEARCH or said to be an example)')


# ---- BASKET: the same money, prices that rise
def basket_problem(state):
    problem = check_numbers(state, {"money": (1, 1e6, True), "price": (0.01, 1e6, True), "rate": (0.1, 60, True), "raise": (0, 60, False)})
    if problem:
        return "BASKET " + problem
    years = state.get("years", [0, 5, 10])
    if not (isinstance(years, list) and 2 <= len(years) <= 3 and all(isinstance(v, int) and 0 <= v <= 60 for v in years) and years[0] == 0 and years == sorted(set(years))):
        return 'BASKET "years": 2 or 3 dates from 0 ([0, 5, 10])'
    if not 2 <= state["money"] / state["price"] <= 12:
        return 'BASKET "money" / "price": 2 to 12 things bought at the start, so that they can be counted'
    if any(state["money"] * (1 + state.get("raise", 0) / 100) ** y / (state["price"] * (1 + state["rate"] / 100) ** y) > 12 for y in years):
        return 'BASKET: more than 12 things at the end: a smaller "raise"'
    return None if short_text(state.get("item"), 18) and short_text(state.get("unit"), 8) else 'BASKET "item": a short name'


def whole(cash, price):
    """(how many, the price): a rate said with one decimal gave 20,04 € for « 20 € », then five things for 100,20 € and two revisions (trial « epargne », 2026-12-26).
    Only a gap nobody can check: at 1 % the drawing itself wrote 1,11 € for « + 10 % » on 1 €, that no revision could repair (r27, 2026-12-27)."""
    n = cash / price
    return (round(n), cash / round(n)) if round(n) and abs(n - round(n)) <= 0.0025 * n else (n, price)


def basket_draw(state, width, height):
    unit, years, item, D = unit_of(state), state.get("years", [0, 5, 10]), state.get("item") or "paniers", Drawing(width, height)
    if phone.is_tall(width, height):
        cash, prices = [state["money"] * (1 + state.get("raise", 0) / 100) ** y for y in years], [state["price"] * (1 + state["rate"] / 100) ** y for y in years]
        return phone.basket(state, width, height, money, unit, [round(whole(c, p)[0], 4) for c, p in zip(cash, prices)], [round(whole(c, p)[1], 4) for c, p in zip(cash, prices)], cash, years, item)
    gap, counts, prices = (height - 110) / len(years), [], []
    for i, year in enumerate(years):
        cash = state["money"] * (1 + state.get("raise", 0) / 100) ** year
        price = state["price"] * (1 + state["rate"] / 100) ** year
        n, price = whole(cash, price)
        y, layer = 20 + gap * i, D.layer()
        counts.append(round(n, 4))
        prices.append(round(price, 4))
        layer.text(40, y + 62, "Aujourd'hui" if year == 0 else f"Dans {year} an" + ("s" if year > 1 else ""), size=30, c="text", anchor="start", bold=True)
        layer.rect(280, y + 12, 190, 84, fill=GREEN, c="ink", sw=3, rx=8)
        layer.text(375, y + 65, money(cash, unit), size=32, c="#FFFFFF", bold=True)
        layer.text(560, y + 65, f"÷ {money(price, unit)}", size=30, c=RED if i else "text", bold=True)
        for j in range(math.ceil(n - 1e-9)):
            share, x = min(1.0, n - j), 690 + 60 * j
            layer.rect(x, y + 22, 50, 64, fill="card", c="border", sw=2, rx=6)
            layer.rect(x, y + 22, 50 * share, 64, fill=ORANGE, c=ORANGE, sw=0, rx=6)["delay"] = 0.3 + 0.12 * j
        layer.text(690, y + 128, f"{fr(n, 2 if n < 10 else 3, item)}", size=26, c=ORANGE, anchor="start", bold=True)
    end, change = D.layer(), (counts[-1] / counts[0] - 1) * 100
    end.text(width / 2, height - 24, f"Prix : + {fr(state['rate'], 3)} % par an" + (f", argent : + {fr(state['raise'], 3)} % par an" if state.get("raise") else ", même argent")
             + f"  →  on achète {fr(abs(change), 2)} % de {'moins' if change < 0 else 'plus'}", size=30, c="accent", bold=True)
    return D.out(counts=counts, prices=prices)


BASKET_DOC = ('{"step": n} the first n layers: one date a step (today, then « dans 5 ans »: the voice says the later price of that date, never « maintenant »; the money, the price of one thing then, how many it buys, counted on screen), last the change worked out; '
              'initial_state {"money": 100, "price": 20, "item": "paniers", "rate": 5 (% a year, the prices: a yearly rise, never a doubling), "money" / "price": 2 to 12 things at the start, "years": [0, 5, 10], optional "raise": 2 (% a year, the money: a '
              'wage, a savings rate), "unit": "€"} (inflation, buying power, a real rate: the same note buys less; about inflation the item is a whole basket, "paniers de courses", never one product: one price that rises is not inflation)')


# ---- LOAN: what a monthly payment is made of
def loan_numbers(state):
    """(monthly payment, [(interest, capital, still owed)] a year)."""
    times = 1 if state.get("payments") == "year" else 12
    owed, i, n = float(state["amount"]), state["rate"] / 100 / times, state["years"] * times
    pay, years = owed * i / (1 - (1 + i) ** -n), []
    for _ in range(state["years"]):
        interest = 0.0
        for _ in range(times):
            interest += owed * i
            owed -= pay - owed * i
        years.append((interest, pay * times - interest, max(0.0, owed)))
    return pay, years


def loan_problem(state):
    problem = check_numbers(state, {"amount": (10, 1e8, True), "rate": (0.1, 40, True), "years": (1, 30, True)})
    if problem:
        return "LOAN " + problem
    if state.get("payments") not in (None, "month", "year"):
        return 'LOAN "payments": "month" (the usual one) or "year"'
    return None if isinstance(state["years"], int) and short_text(state.get("unit"), 8) else 'LOAN "years": a whole number'


def loan_draw(state, width, height):
    unit, (pay, years), D = unit_of(state), loan_numbers(state), Drawing(width, height)
    if phone.is_tall(width, height):
        return phone.loan(state, width, height, money, unit, pay, years)
    x0, base, tall, step = 60, height - 90, height - 230, (width - 560) / len(years)
    a_year = pay * (1 if state.get("payments") == "year" else 12)
    k, bar = tall / a_year, max(8, step * 0.74)
    first = D.layer()
    first.text(x0, 50, f"Emprunt : {money(state['amount'], unit)} à {fr(state['rate'], 3)} % sur {state['years']} an" + ("s" if state["years"] > 1 else ""), size=32, c="text", anchor="start", bold=True)
    first.text(x0, 96, f"{'Payé chaque année' if state.get('payments') == 'year' else 'Mensualité'} : {cents(pay, unit)}", size=32, c="accent", anchor="start", bold=True)
    first.line(x0 - 10, base, x0 + step * len(years) + 10, base, c="ink", w=4)
    for i in range(len(years)):                 # the same payment every year, before what it is made of: « sur vingt-cinq ans » was said over an empty axis (two revisions, 2026-12-26)
        first.rect(x0 + step * i, base - tall, bar, tall, fill="card", c="muted", sw=2, rx=2)
    cost, back = D.layer(), D.layer()
    for i, (interest, capital, _) in enumerate(years):
        x = x0 + step * i
        cost.rect(x, base - k * (interest + capital), bar, k * interest, fill=RED, c=RED, sw=0, rx=2)["delay"] = 0.05 * i
        back.rect(x, base - k * capital, bar, k * capital, fill=BLUE, c=BLUE, sw=0, rx=2)["delay"] = 0.05 * i
    for i in sorted({0, len(years) - 1}):
        cost.text(x0 + step * i + bar / 2, base + 34, f"An {i + 1}", size=24, c="muted")
        due = state["amount"] - sum(c for _, c, _ in years[:i])         # what the interest is worked out on
        owed_then = cost.text(x0 + step * i + bar / 2, base + 70, f"dette : {about(due)}{money(rounded(due, a_year * state['years']), unit)}", size=26, c="text", bold=True)
    tx = width - 440
    # paid once a year, « 10 % de 100 € » is what a beginner works out: it is written
    cost.text(tx, 210, f"Intérêts, an 1 : {cents(years[0][0], unit)}" if state.get("payments") == "year" else "Intérêts", size=30, c=RED, anchor="start", bold=True)
    back.text(tx, 262, "Dette remboursée", size=30, c=BLUE, anchor="start", bold=True)
    total, end = a_year * state["years"], D.layer()
    if len(years) > 1:                          # « la dette est remboursée » said over the 11 693 € of the last year (2026-12-26)
        owed_then["until"] = 3
        end.text(x0 + step * (len(years) - 1) + bar / 2, base + 70, f"à la fin : {money(0, unit)}".replace("0,00", "0"), size=26, c="text", bold=True)
    for j, (name, value, colour) in enumerate((("Emprunté", state["amount"], BLUE), ("Coût du crédit", total - state["amount"], RED), ("Remboursé en tout", total, "text"))):
        end.text(tx, 360 + 84 * j, name, size=26, c="muted", anchor="start")
        end.text(tx, 398 + 84 * j, (cents(value, unit) if total < 1000 else about(value) + money(rounded(value, total), unit)), size=34, c=colour, anchor="start", bold=True)
    return D.out(monthly=round(pay, 2), cost=round(total - state["amount"], 2), first_interest=round(years[0][0], 2))


LOAN_DOC = ('{"step": n} the first n layers: 1 the loan and its monthly payment worked out, 2 year by year the interest in each payment (large at first, then less) over the debt left at the start of the first and of the last year, 3 the debt '
            'paid back in the rest of it, 4 the debt at 0 at the end, what was borrowed, what the credit cost, what is paid in all; initial_state {"amount": 10000, "rate": 5 (% a year), "years": 5, '
            '"unit": "€", optional "payments": "year"} (without insurance or fees: say it; the debt goes down every month, so 100 € at 10 % over 1 year cost 5,50 €, not 10: when the voice works out « 10 % of 100 € = 10 € », "payments": "year", paid back once a year)')


# ---- PERCENT_STEPS: percentages one after the other do not add up
def percent_problem(state):
    changes = state.get("changes")
    if not (isinstance(changes, list) and 1 <= len(changes) <= 4 and all(number(c) and -95 <= c <= 400 and c for c in changes)):
        return 'PERCENT_STEPS "changes": 1 to 4 changes in % ([20, -20])'
    problem = check_numbers(state, {"start": (0.01, 1e9, True)})
    return "PERCENT_STEPS " + problem if problem else None if short_text(state.get("unit"), 8) else 'PERCENT_STEPS "unit": a short text'


def percent_draw(state, width, height):
    unit, values, D = unit_of(state), [state["start"]], Drawing(width, height)
    for c in state["changes"]:
        values.append(values[-1] * (1 + c / 100))
    if phone.is_tall(width, height):
        return phone.percent(state, width, height, money, unit, values)
    n, base = len(values), height - 90
    gap, k = (width - 120) / n, (height - 280) / max(values)
    w, X = min(200, gap * 0.5), lambda i: 60 + gap * (i + 0.5)      # noqa: E731
    first = D.layer()
    first.line(40, base, width - 40, base, c="ink", w=4)
    for i, v in enumerate(values):
        layer = first if i == 0 else D.layer()
        c = state["changes"][i - 1] if i else 0
        colour = BLUE if not i else GREEN if c > 0 else RED
        layer.rect(X(i) - w / 2, base - k * v, w, k * v, fill=colour, c=colour, sw=0, rx=6)
        inside = k * v > 90                # in its bar: over it, the dashed starting level would cross it
        layer.text(X(i), base - k * v + (50 if inside else -20), money(v, unit), size=34, c="#FFFFFF" if inside else "text", bold=True)
        if i:
            layer.line(X(i - 1) + w / 2 + 12, base + 40, X(i) - w / 2 - 12, base + 40, c=colour, w=4, arrow=True)
            layer.text((X(i - 1) + X(i)) / 2, base - 24, f"{'+' if c > 0 else '−'} {fr(abs(c), 3)} %", size=30, c=colour, bold=True)
            layer.text((X(i - 1) + X(i)) / 2, base + 76, f"× {fr(1 + c / 100, 4)}", size=26, c="muted")
    if n < 3:                              # one change: « en tout » said the answer before the question (2026-12-25)
        return D.out(values=[round(v, 4) for v in values], whole=round((values[-1] / values[0] - 1) * 100, 4))
    end, whole = D.layer(), (values[-1] / values[0] - 1) * 100
    end.line(X(0) - w / 2, base - k * values[0], X(n - 1) + w / 2 + 20, base - k * values[0], c="accent", w=4, dash=True)
    end.text(width / 2, 50, "En tout : " + ("retour au départ" if abs(whole) < 0.005 else f"{'+' if whole > 0 else '−'} {fr(abs(whole), 3)} %"), size=36, c="accent", bold=True)
    return D.out(values=[round(v, 4) for v in values], whole=round(whole, 4))


PERCENT_DOC = ('{"step": n} the first n layers: 1 the starting amount, then one change a step (its bar, its %, what it multiplies by), last, from two changes on, the whole change worked out, against the '
               'starting level; initial_state {"start": 100, "changes": [20, -20], "unit": "€"} (1 to 4: a price up 20 % then down 20 % does not come back)')


# ---- MEAN_MEDIAN: one very rich person moves the mean, not the middle one
def mean_problem(state):
    v = state.get("values")
    if not (isinstance(v, list) and 3 <= len(v) <= 9 and all(number(x) and 0 < x < 1e9 for x in v)):
        return 'MEAN_MEDIAN "values": 3 to 9 amounts, one for each person before the rich one comes'
    problem = check_numbers(state, {"newcomer": (1, 1e12, True)})
    if problem:
        return "MEAN_MEDIAN " + problem
    return None if state["newcomer"] > max(v) and short_text(state.get("unit"), 8) else 'MEAN_MEDIAN "newcomer": richer than all the others'


def mean_draw(state, width, height):
    if phone.is_tall(width, height):
        return phone.mean(state, width, height, money, unit_of(state))
    unit, before, D = unit_of(state), sorted(state["values"]), Drawing(width, height)
    after = [*before, state["newcomer"]]
    gap = (width - 160) / len(after)
    X, r, found = lambda i: 80 + gap * (i + 0.5), min(34, gap * 0.24), {}      # noqa: E731

    def person(layer, i, y, value, colour):
        layer.circle(X(i), y - r * 1.5, r * 0.62, fill=colour, c="ink", w=2)
        layer.path([(X(i) - r, y + r * 1.2), (X(i) - r * 0.8, y - r * 0.5), (X(i) + r * 0.8, y - r * 0.5), (X(i) + r, y + r * 1.2)], c="ink", w=2, fill=colour, draw=False, close=True)
        layer.text(X(i), y + r * 1.2 + 34, money(value, unit), size=24 if gap > 150 else 20, c="text", bold=True)

    def row(values, y, people, newcomer=False):
        if not newcomer:
            for i, v in enumerate(values):
                person(people, i, y, v, BLUE)
        n, mean = len(values), sum(values) / len(values)
        middle = values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2
        mx, below = X((n - 1) / 2), sum(v < mean for v in values)
        mark = mx if min(values) == max(values) else X(below - 0.5) if below < n else X(n - 1)
        layer = D.layer()
        layer.line(mx, y - 122, mx, y - 88, c=GREEN, w=6, arrow=True)
        layer.text(mx, y - 134, f"Médiane : {money(middle, unit)}", size=28, c=GREEN, bold=True)
        layer = D.layer()
        layer.line(mark, y + 142, mark, y + 92, c=RED, w=6, arrow=True)
        layer.text(min(max(mark, 200), width - 200), y + 174, f"Moyenne : {money(mean, unit)}", size=28, c=RED, bold=True)
        return middle, mean, below
    found["before"] = row(before, 175, D.layer())
    second = D.layer()
    for i, v in enumerate(before):
        person(second, i, 545, v, BLUE)
    start = len(second.items)
    person(second, len(before), 545, state["newcomer"], ORANGE)
    for item in second.items[start:]:
        item["from"] = [260, 0]
    found["after"] = row(after, 545, second, newcomer=True)
    return D.out(before=[round(v, 4) for v in found["before"]], after=[round(v, 4) for v in found["after"]])


MEAN_DOC = ('{"step": n} the first n layers: 1 the people in a line, from the poorest to the richest, 2 the median (the one in the middle), 3 the mean, 4 a very rich person joins them, '
            '5 the new median, hardly moved, 6 the new mean, far above almost everyone; initial_state {"values": [1500, 1700, 1800, 2000, 2500] (3 to 9), "newcomer": 100000 (one MORE person: ten people in all are 9 values and the newcomer, the same count and amounts as the other drawings of the video), '
            '"unit": "€"}')


# ---- LOAN_MONEY: a bank loan writes new money on an account, paying it back erases it
def bank_problem(state):
    problem = check_numbers(state, {"amount": (1, 1e9, True)})
    return "LOAN_MONEY " + problem if problem else None if short_text(state.get("name"), 14) and short_text(state.get("unit"), 8) else 'LOAN_MONEY "name": a first name'


def bank_draw(state, width, height):
    amount, who, D = money(state["amount"], unit_of(state)), state.get("name") or "Léa", Drawing(width, height)
    if phone.is_tall(width, height):
        return phone.bank(state, width, height, amount, who, "0 €" if unit_of(state) == "€" else f"0 {unit_of(state)}")
    boxes, y, w = D.layer(), 110, (width - 180) / 2
    for i, name in enumerate(("Ce qu'on doit à la banque", "Les comptes des clients")):
        x = 60 + (w + 60) * i
        boxes.rect(x, y, w, 300, fill="card", c="border", sw=3, rx=12)
        boxes.text(x + w / 2, y - 26, name, size=30, c="text", bold=True)
    for i, (text, colour) in enumerate(((f"Dette de {who}", RED), (f"Compte de {who}", GREEN))):
        x, layer = 60 + (w + 60) * i, D.layer(fade_after=4, hide=True)
        layer.rect(x + 40, y + 60, w - 80, 170, fill=colour, c="ink", sw=3, rx=10)["from"] = [0, -60]
        layer.text(x + w / 2, y + 126, text, size=30, c="#FFFFFF", bold=True)["from"] = [0, -60]
        layer.text(x + w / 2, y + 190, f"+ {amount}", size=42, c="#FFFFFF", bold=True)["from"] = [0, -60]
    made = D.layer(fade_after=4, hide=True)
    made.text(width / 2, height - 60, f"Argent en plus dans l'économie : {amount}", size=36, c="accent", bold=True)
    end = D.layer()
    for i in (0, 1):
        x = 60 + (w + 60) * i
        end.rect(x + 40, y + 60, w - 80, 170, fill="card", c="muted", sw=3, rx=10)
        end.text(x + w / 2, y + 160, "0 €" if unit_of(state) == "€" else f"0 {unit_of(state)}", size=42, c="muted", bold=True)
    end.text(width / 2, height - 60, "Prêt remboursé : cet argent disparaît", size=36, c="accent", bold=True)
    return D.out(created=state["amount"])


BANK_DOC = ('{"step": n} the first n layers: 1 the bank\'s two columns, 2 the loan: what the client owes, 3 the same amount written at the same time on the client\'s account, 4 that much '
            'more money in the economy, 5 paid back: both are erased; initial_state {"amount": 10000, "name": "Léa", "unit": "€"} (money created by a loan; the interest and the '
            'rules that limit it are said, not drawn)')

# ---- RATE_CHAIN: the central bank's rate, the bank's margin on top, the rate of a loan; then the first one moves
def chain_problem(state):
    rates = state.get("rates", [1, 2])
    if not (isinstance(rates, list) and 1 <= len(rates) <= 2 and all(number(v) and 0 < v <= 20 for v in rates)):
        return 'RATE_CHAIN "rates": the central bank\'s rate in %, before and after ([1, 2]), or [1]: before it moves'
    problem = check_numbers(state, {"margin": (0.1, 15, True), "amount": (100, 1e7, True)})
    if problem:
        return "RATE_CHAIN " + problem
    return None if short_text(state.get("unit"), 8) else 'RATE_CHAIN "unit": a short text'


def chain_draw(state, width, height):
    rates = list(dict.fromkeys(state.get("rates", [1, 2])))
    (r0, r1), margin, amount, unit = (rates[0], rates[-1]), state["margin"], state["amount"], unit_of(state)
    up = phone.is_tall(width, height)
    D, base = Drawing(width, height), height - (170 if up else 90)
    k, bar = (base - 90) / (max(r0, r1) + margin), 110 if up else 190
    xs = (width * 0.27, width * 0.7) if up else (width * 0.2, width * 0.52)
    pc = lambda v: f"{fr(v, 3)} %"      # noqa: E731
    says, layers = [], []
    for i, rate in enumerate(rates):
        x, colour, word = xs[i], (BLUE, RED)[i], ("Avant", "Après")[i]
        low, top = D.layer(), D.layer()
        if not i:
            low.line(30, base, (width - 30) if up else width * 0.68, base, c="ink", w=4)
        else:
            low.line(xs[0] + bar / 2, base - k * r0, x - bar / 2, base - k * r1, c=RED, w=4, dash=True, arrow=True)
        low.rect(x - bar / 2, base - k * rate, bar, k * rate, fill=colour, c=colour, sw=0, rx=4)
        low.text(x, base - k * rate / 2 + 14, pc(rate), size=34 if up else 40, c="#FFFFFF", bold=True)
        if len(rates) > 1:
            low.text(x, base + 42, word, size=28, c="muted", bold=True)
        if i:
            top.line(xs[0] + bar / 2, base - k * (r0 + margin), x - bar / 2, base - k * (r1 + margin), c=ORANGE, w=4, dash=True, arrow=True)
        top.rect(x - bar / 2, base - k * (rate + margin), bar, k * margin, fill=ORANGE, c=ORANGE, sw=0, rx=4)["from"] = [0, -60]
        if not up:                             # whose share each colour is: a red bar at 6 % was read as the loan (2026-12-25)
            side, anchor = (x - bar / 2 - 16, "end") if not i else (x + bar / 2 + 16, "start")
            low.text(side, base - k * rate / 2 + 10, "Banque centrale", size=24, c=colour, anchor=anchor, bold=True)
            top.text(side, base - k * (rate + margin / 2) + 10, "Marge", size=24, c=ORANGE, anchor=anchor, bold=True)
        top.text(x, base - k * (rate + margin / 2) + 12, f"+ {pc(margin)}", size=30 if up else 34, c="#FFFFFF", bold=True)
        top.text(x, base - k * (rate + margin) - 18, f"Crédit : {pc(rate + margin)}", size=30 if up else 34, c="text", bold=True)
        says += [f"the central bank lends to the banks at {pc(rate)}" if not i else f"the central bank moves its rate to {pc(rate)}",
                 f"the bank adds its own {pc(margin)}: the loan costs {pc(rate + margin)}" if not i else f"the bank still adds {pc(margin)}: the loan now costs {pc(rate + margin)}"]
    if len(rates) == 1:
        cost, pay = amount * (r0 + margin) / 100, D.layer()
        px, py = (width * 0.7, base - 250) if up else (width * 0.68, 200)
        for j, (line, size, colour) in enumerate(((money(amount, unit), 34 if up else 44, "text"), ("pendant 1 an", 28, "muted"), (money(cost, unit), 40 if up else 56, RED), ("d'intérêts", 28, "muted"))):
            pay.text(px, py + 66 * j, line, size=size, c=colour, bold=colour != "muted")
        return D.out(credit=[r0 + margin], cost=[cost], says=says + [f"on {money(amount, unit)} for one year, the interest is {money(cost, unit)}"])
    end, cost = D.layer(), [amount * (r + margin) / 100 for r in (r0, r1)]
    if up:
        end.text(width / 2, height - 70, f"{money(amount, unit)} pendant 1 an :", size=28, c="text", bold=True)
        end.text(width / 2, height - 26, f"{money(cost[0], unit)} → {money(cost[1], unit)} d'intérêts", size=30, c=RED, bold=True)
    else:
        tx = width * 0.84
        for j, (line, size, colour) in enumerate(((f"{money(amount, unit)}", 40, "text"), ("pendant 1 an", 30, "muted"), (f"{money(cost[0], unit)}", 44, BLUE), ("puis", 28, "muted"), (f"{money(cost[1], unit)}", 52, RED), ("d'intérêts", 30, "muted"))):
            end.text(tx, 150 + 66 * j, line, size=size, c=colour, bold=colour != "muted")
    return D.out(credit=[r0 + margin, r1 + margin], cost=cost, says=says + [f"on {money(amount, unit)} for one year, the interest goes from {money(cost[0], unit)} to {money(cost[1], unit)}"])


CHAIN_DOC = ('{"step": n} the first n layers: 1 the central bank\'s rate, 2 the bank\'s margin on top of it: the rate of the loan, 3 the central bank\'s rate moved, 4 the loan\'s rate that follows it, '
             '5 the interest of one year on an amount, before and after; initial_state {"rates": [1, 2] (before, after, in %; [1]: steps 1 and 2, then the interest of one year), "margin": 3 (what the bank adds, in %), "amount": 1000, "unit": "€"}')


PIECES = {
    "RATE_CHAIN": Piece((1500, 660), chain_problem, chain_draw, CHAIN_DOC, (640, 680)),
    "AMOUNT_SPLIT": Piece((1500, 640), split_problem, split_draw, SPLIT_DOC, (640, 680)),
    "BASKET": Piece((1500, 640), basket_problem, basket_draw, BASKET_DOC, (640, 660)),
    "LOAN": Piece((1500, 660), loan_problem, loan_draw, LOAN_DOC, (640, 680)),
    "PERCENT_STEPS": Piece((1500, 660), percent_problem, percent_draw, PERCENT_DOC, (640, 640)),
    "MEAN_MEDIAN": Piece((1500, 740), mean_problem, mean_draw, MEAN_DOC, (640, 760)),
    "LOAN_MONEY": Piece((1500, 560), bank_problem, bank_draw, BANK_DOC, (640, 540)),
}
WHAT = {
    "RATE_CHAIN": "a central bank raising (or lowering) its rate, and the loans that follow: its rate, the bank's margin on top, what the borrower pays, before and after",
    "AMOUNT_SPLIT": "an amount taken apart or built up, part by part: a payslip from gross to net, what a price is made of, the value added at each stage",
    "BASKET": "inflation and buying power: the same money buys fewer things as prices rise",
    "LOAN": "a loan: what each payment is made of, interest and debt paid back, and what the credit costs in all",
    "PERCENT_STEPS": "percentages one after the other: up 20 % then down 20 % does not come back",
    "MEAN_MEDIAN": "the mean and the median: one very rich person moves the mean, hardly the person in the middle",
    "LOAN_MONEY": "how a bank loan creates money, and paying it back erases it",
}
