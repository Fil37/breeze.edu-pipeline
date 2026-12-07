"""
Number theory pieces (the user, 2026-12-07, after a maths video drawn from real data: show the numbers themselves,
never a card saying what they do), every figure worked out here: PRIME_GRID (the numbers up to n, the sieve of
Eratosthenes crossing out the multiples, the primes left), PRIME_COUNT (π(x), the primes counted up to x, against
Gauss's x / ln x and the logarithmic integral Li(x)), PRIME_BLOCKS (the primes in each block of numbers: fewer and
fewer), ZETA_ZEROS (the first zeros of ζ at their true heights, on the critical line), ZETA_SUM (the partial sums
of ζ(s) = 1 + 1/2^s + 1/3^s + ... reaching their limit, or not).

The LLM chooses what to show (how far, which comparison); the program gives every value.
"""

import math

from app.pieces.draw import Drawing, Piece, Plot, fr, number

SIZE = (1700, 760)          # wide and tall: the object takes the screen (the "chapter" titles leave it the room)
SECOND = "second"           # the value it is compared with (chalk: gold)

# The first zeros of ζ on the critical line, 1/2 + i·t: the heights t (A. Odlyzko's tables of the zeros of the
# Riemann zeta function, https://www-users.cse.umn.edu/~odlyzko/zeta_tables/), to 6 decimals.
ZETA_ZERO_HEIGHTS = (14.134725, 21.022040, 25.010858, 30.424876, 32.935062,
                     37.586178, 40.918719, 43.327073, 48.005151, 49.773832)


def whole(n):
    """78498 -> "78 498" (every digit: a count is never rounded)."""
    return f"{int(n):,}".replace(",", " ")


def sieve(n):
    """is_prime[0..n]."""
    flags = bytearray([1]) * (n + 1)
    flags[0] = flags[1] = 0
    for p in range(2, int(n ** 0.5) + 1):
        if flags[p]:
            flags[p * p::p] = bytearray(len(range(p * p, n + 1, p)))
    return flags


def prime_count(n):
    return sum(sieve(n))


def li(x):
    """The logarithmic integral li(x) = γ + ln ln x + Σ (ln x)^n / (n · n!), for x > 1; Li(x) = li(x) − li(2)."""
    L, term, total = math.log(x), 1.0, 0.0
    for n in range(1, 200):
        term *= L / n                      # (ln x)^n / n!
        total += term / n
        if term / n < 1e-15 * abs(total):
            break
    return 0.5772156649015329 + math.log(L) + total


def big_li(x):
    return li(x) - li(2)


# ---- PRIME_GRID
def grid_problem(state):
    n = state.get("up_to", 100)
    if not (isinstance(n, int) and 20 <= n <= 200):
        return 'PRIME_GRID "up_to": a whole number from 20 to 200 (e.g. 100)'
    if state.get("sieve") is not None and not isinstance(state["sieve"], bool):
        return 'PRIME_GRID "sieve": true (the multiples crossed out, prime by prime) or false'
    return None


def grid_numbers(state):
    n = state.get("up_to", 100)
    flags = sieve(n)
    primes = [k for k in range(2, n + 1) if flags[k]]
    crossers = [p for p in primes if p * p <= n]
    return {"primes": primes, "count": len(primes), "crossers": crossers}


def grid_draw(state, width, height):
    n = state.get("up_to", 100)
    numbers = grid_numbers(state)
    cols = 10 if n <= 100 else 20
    rows = math.ceil(n / cols)
    cell = min((height - 40) / rows, (width * 0.6) / cols)
    x0, y0 = 20, (height - rows * cell) / 2
    size = max(14, min(30, cell * 0.42))
    where = {k: (x0 + ((k - 1) % cols + 0.5) * cell, y0 + ((k - 1) // cols + 0.5) * cell) for k in range(1, n + 1)}
    side = x0 + cols * cell + 70
    D = Drawing(width, height)
    base = D.layer()
    for k, (x, y) in where.items():
        base.text(x, y + size * 0.35, k, size=size, c="muted" if k == 1 else "ink")
    if state.get("sieve", True):
        for i, p in enumerate(numbers["crossers"]):
            step = D.layer()
            x, y = where[p]
            step.circle(x, y, cell * 0.4, fill="none", c="accent" if i % 2 == 0 else SECOND, w=3)
            for m in range(2 * p, n + 1, p):
                if any(m % q == 0 for q in numbers["crossers"][:i]):
                    continue                     # crossed once, by its smallest prime: twice hid it
                mx, my = where[m]
                step.rect(mx - cell * 0.45, my - cell * 0.3, cell * 0.9, cell * 0.6, fill="bg", c=None, sw=0, rx=0, op=0.8)
                step.line(mx - cell * 0.3, my + cell * 0.18, mx + cell * 0.3, my - cell * 0.18, c="muted", w=2)
            step.text(side, 120 + 50 * i, f"les multiples de {p} rayés", size=26,
                      c="accent" if i % 2 == 0 else SECOND, anchor="start")
    lit = D.layer()
    for p in numbers["primes"]:
        x, y = where[p]
        lit.text(x, y + size * 0.35, p, size=size, c="accent", bold=True)
    lit.text(side, height - 170, whole(numbers["count"]), size=72, c="accent", anchor="start", bold=True)
    lit.text(side, height - 120, f"nombres premiers jusqu'à {whole(n)}", size=28, c="text", anchor="start")
    return D.out(count=numbers["count"], primes=numbers["primes"])


GRID_DOC = ('{"step": n} the layers in turn: 1 the numbers 1 to "up_to", then (with the sieve) one layer per prime p '
            'with p² ≤ up_to (2, 3, 5, 7 up to 100): its multiples crossed out, then the last layer: the primes lit and '
            'how many there are (counted by the program); initial_state {"up_to": 100 (20 to 200), optional "sieve": false}')


# ---- PRIME_COUNT
COMPARISONS = ("gauss", "li")


def count_problem(state):
    n = state.get("up_to", 1000)
    if not (isinstance(n, int) and 30 <= n <= 1_000_000):
        return 'PRIME_COUNT "up_to": a whole number from 30 to 1000000 (e.g. 1000)'
    compare = state.get("compare", ["gauss"])
    if not (isinstance(compare, list) and set(compare) <= set(COMPARISONS)):
        return f'PRIME_COUNT "compare": a list of {list(COMPARISONS)} (e.g. ["gauss", "li"])'
    return None


def count_numbers(state):
    n = state.get("up_to", 1000)
    pi = prime_count(n)
    return {"pi": pi, "gauss": n / math.log(n), "li": big_li(n)}


def count_draw(state, width, height):
    n = state.get("up_to", 1000)
    compare = state.get("compare", ["gauss"])
    flags = sieve(n)
    values = count_numbers(state)
    top = max(values["pi"], values["li"] if "li" in compare else 0) * 1.12
    plot = Plot((110, 50, width - 520, height - 90), (0, n), (0, top))
    D = Drawing(width, height)
    axes = D.layer()
    plot.axes(axes, "x", "nombre de premiers ≤ x", xfmt=lambda v: whole(v), yfmt=lambda v: whole(v))
    # the staircase π(x): every step up to 2000, else sampled (a step per pixel would be a fill)
    stairs, count, sample = [plot.P(0, 0)], 0, max(1, n // 1500)
    for k in range(2, n + 1):
        if flags[k]:
            if n <= 2000:
                stairs.append(plot.P(k, count))
            count += 1
            if n <= 2000 or k % sample == 0:
                stairs.append(plot.P(k, count))
        elif n > 2000 and k % sample == 0:
            stairs.append(plot.P(k, count))
    stairs.append(plot.P(n, count))
    side = width - 470
    pi_layer = D.layer()
    pi_layer.path(stairs, c="accent", w=4)
    pi_layer.text(side, 110, f"π({whole(n)}) = {whole(values['pi'])}", size=36, c="accent", anchor="start", bold=True)
    pi_layer.text(side, 148, "les premiers comptés un par un", size=22, c="muted", anchor="start")
    row = 220
    if "gauss" in compare:
        g = D.layer()
        g.path([plot.P(x, x / math.log(x)) for x in [2 + (n - 2) * i / 200 for i in range(201)]], c=SECOND, w=3)
        g.text(side, row, f"x / ln x ≈ {fr(values['gauss'], 4)}", size=32, c=SECOND, anchor="start", bold=True)
        gap = (values["pi"] - values["gauss"]) / values["pi"] * 100
        g.text(side, row + 38, f"la règle de Gauss : {fr(abs(gap), 2)} % trop bas", size=22, c="muted", anchor="start")
        row += 110
    if "li" in compare:
        l = D.layer()
        l.path([plot.P(x, big_li(x)) for x in [2 + (n - 2) * i / 200 for i in range(201)]], c="#E5E5E5", w=3, dash=True)
        l.text(side, row, f"Li(x) ≈ {fr(values['li'], 4)}", size=32, c="text", anchor="start", bold=True)
        gap = (values["li"] - values["pi"]) / values["pi"] * 100
        l.text(side, row + 38, f"l'intégrale de Gauss : {fr(abs(gap), 2)} % d'écart", size=22, c="muted", anchor="start")
    return D.out(pi=values["pi"], gauss=round(values["gauss"], 3), li=round(values["li"], 3))


COUNT_DOC = ('{"step": n} the layers in turn: 1 the axes, 2 the staircase π(x) drawn (the primes counted up to x), then '
             'each comparison asked: x / ln x (Gauss), Li(x) (the logarithmic integral), each with its value at "up_to" '
             'and its gap, all worked out; initial_state {"up_to": 1000 (30 to 1000000), optional "compare": '
             '["gauss", "li"]}')


# ---- PRIME_BLOCKS
def blocks_problem(state):
    block, count = state.get("block", 1000), state.get("count", 8)
    if not (isinstance(block, int) and 10 <= block <= 100_000):
        return 'PRIME_BLOCKS "block": a whole number from 10 to 100000 (e.g. 1000)'
    if not (isinstance(count, int) and 3 <= count <= 10) or block * count > 1_000_000:
        return 'PRIME_BLOCKS "count": 3 to 10 blocks, block × count at most 1000000'
    return None


def blocks_numbers(state):
    block, count = state.get("block", 1000), state.get("count", 8)
    flags = sieve(block * count)
    return [sum(flags[k * block + 1:(k + 1) * block + 1]) for k in range(count)]


def blocks_draw(state, width, height):
    block, count = state.get("block", 1000), state.get("count", 8)
    values = blocks_numbers(state)
    top = max(values) * 1.18
    plot = Plot((110, 60, width - 470, height - 110), (0, count), (0, top))
    D = Drawing(width, height)
    axes = D.layer()
    axes.line(plot.X(0) - 10, plot.Y(0), plot.X(count) + 20, plot.Y(0), c="ink", w=3)
    axes.text(plot.X(count) + 20, plot.Y(0) + 76, f"tranches de {whole(block)} nombres", size=22, c="muted", anchor="end")
    w = (plot.X(1) - plot.X(0)) * 0.6
    for k, v in enumerate(values):
        bar = D.layer()
        x = plot.X(k + 0.5)
        last = k == count - 1
        bar.rect(x - w / 2, plot.Y(v), w, plot.Y(0) - plot.Y(v), fill=SECOND if last else "accent", c=None, sw=0, rx=4)
        bar.text(x, plot.Y(v) - 14, whole(v), size=26, c="text", bold=True)
        bar.text(x, plot.Y(0) + 34, whole(k * block + 1), size=19, c="muted")
    side = width - 420
    end = D.layer()
    end.text(side, 130, f"{whole(values[0])} → {whole(values[-1])}", size=40, c="text", anchor="start", bold=True)
    end.text(side, 172, "premiers par tranche : de moins en moins", size=22, c="muted", anchor="start")
    end.text(side, 222, f"vers {whole(block * count)} : environ 1 sur {fr(math.log(block * count), 3)}", size=24,
             c=SECOND, anchor="start", bold=True)
    end.text(side, 256, "(1 sur ln x)", size=22, c="muted", anchor="start")
    return D.out(counts=values)


BLOCKS_DOC = ('{"step": n} the layers in turn: 1 the axis, then one bar per block (its count above it), then the '
              'conclusion (first and last count, about 1 in ln x), all counted by the program; initial_state '
              '{"block": 1000 (10 to 100000), "count": 8 (3 to 10)}')


# ---- ZETA_ZEROS
def zeros_problem(state):
    count = state.get("count", 5)
    if not (isinstance(count, int) and 1 <= count <= len(ZETA_ZERO_HEIGHTS)):
        return f'ZETA_ZEROS "count": 1 to {len(ZETA_ZERO_HEIGHTS)} (the first zeros on the critical line)'
    if state.get("trivial") is not None and not isinstance(state["trivial"], bool):
        return 'ZETA_ZEROS "trivial": true (the zeros −2, −4, −6 too) or false'
    return None


def zeros_draw(state, width, height):
    count, trivial = state.get("count", 5), state.get("trivial", False)
    heights = ZETA_ZERO_HEIGHTS[:count]
    left = -7 if trivial else -1
    plot = Plot((110, 40, width - 520, height - 80), (left, 2), (-4 if trivial else 0, heights[-1] * 1.12))
    D = Drawing(width, height)
    axes = D.layer()
    plot.axes(axes, "partie réelle", "partie imaginaire", xfmt=lambda v: fr(v), yfmt=lambda v: fr(v))
    strip = D.layer()
    y_top, y_bottom = plot.Y(plot.yr[1]), plot.Y(plot.yr[0])
    strip.poly([(plot.X(0), y_top), (plot.X(1), y_top), (plot.X(1), y_bottom), (plot.X(0), y_bottom)], fill="accent", op=0.10)
    strip.line(plot.X(0), y_top, plot.X(0), y_bottom, c="muted", w=1, dash=True)
    strip.line(plot.X(1), y_top, plot.X(1), y_bottom, c="muted", w=1, dash=True)
    side = width - 470
    strip.text(side, 110, "la bande critique : 0 < Re(s) < 1", size=24, c="muted", anchor="start")
    line = D.layer()
    line.line(plot.X(0.5), y_bottom, plot.X(0.5), y_top, c=SECOND, w=3, draw=True)
    line.text(side, 160, "la droite critique : Re(s) = 1/2", size=26, c=SECOND, anchor="start", bold=True)
    if trivial:
        tl = D.layer()
        for v in (-2, -4, -6):
            tl.circle(plot.X(v), plot.Y(0), 9, fill="#E5E5E5", c=None, w=0)
        tl.text(plot.X(-4), plot.Y(0) - 22, "zéros triviaux : −2, −4, −6...", size=22, c="muted")
    dots = D.layer()
    for i, t in enumerate(heights):
        x, y = plot.X(0.5), plot.Y(t)
        dots.circle(x, y, 8, fill="accent", c=None, w=0)
        dots.text(x + 18, y + 8, f"{fr(t, 4)}", size=22, c="text", anchor="start")   # right: the axis' numbers are left
    dots.text(side, 230, f"les {count} premiers zéros : 1/2 + i·t" if count > 1 else "le premier zéro : 1/2 + i·t",
              size=26, c="accent", anchor="start", bold=True)
    dots.text(side, 266, f"t = {fr(heights[0], 6)}" + (f", {fr(heights[1], 6)}..." if count > 1 else ""), size=22,
              c="text", anchor="start")
    dots.text(side, 300, "tous sur la droite critique", size=22, c="muted", anchor="start")
    return D.out(heights=list(heights))


ZEROS_DOC = ('{"step": n} the layers in turn: 1 the axes, 2 the critical strip 0 < Re(s) < 1, 3 the critical line '
             'Re(s) = 1/2, (with "trivial": 4 the trivial zeros −2, −4, −6), then the first "count" zeros at their true '
             'heights (14,13; 21,02; 25,01...: from the published tables, never yours); initial_state {"count": 5 '
             '(1 to 10), optional "trivial": true}')


# ---- ZETA_SUM
def sum_problem(state):
    s, terms = state.get("s", 2), state.get("terms", 20)
    if not (number(s) and 0.5 <= s <= 4):
        return 'ZETA_SUM "s": a real number from 0.5 to 4 (e.g. 2: 1 + 1/4 + 1/9 + ...)'
    if not (isinstance(terms, int) and 5 <= terms <= 60):
        return 'ZETA_SUM "terms": 5 to 60 terms added'
    return None


def zeta_real(s):
    """ζ(s) for a real s > 1: the sum to N and the Euler-Maclaurin tail (exact to 1e-12 here)."""
    N = 1000
    head = sum(k ** -s for k in range(1, N))
    return head + N ** (1 - s) / (s - 1) + 0.5 * N ** -s + s * N ** (-s - 1) / 12


def sum_numbers(state):
    s, terms = state.get("s", 2), state.get("terms", 20)
    partial, total = [], 0.0
    for k in range(1, terms + 1):
        total += k ** -s
        partial.append(total)
    return {"partial": partial, "limit": zeta_real(s) if s > 1 else None}


def sum_draw(state, width, height):
    s, terms = state.get("s", 2), state.get("terms", 20)
    values = sum_numbers(state)
    partial, limit = values["partial"], values["limit"]
    top = max(partial[-1], limit or 0) * 1.15
    plot = Plot((110, 50, width - 520, height - 90), (0, terms + 1), (0, top))
    D = Drawing(width, height)
    axes = D.layer()
    plot.axes(axes, "termes ajoutés", "somme", xfmt=lambda v: whole(v), yfmt=lambda v: fr(v))
    side = width - 470
    power = {2: "²", 3: "³", 4: "⁴"}.get(s) if float(s).is_integer() else None
    name = ("1 + 1/2 + 1/3 + ..." if s == 1 else f"1 + 1/2{power} + 1/3{power} + ..." if power
            else f"1 + 1/2^{fr(s)} + 1/3^{fr(s)} + ...")
    head = D.layer()
    head.text(side, 110, f"ζ({fr(s)}) = {name}", size=26, c="text", anchor="start", bold=True)
    sums = D.layer()
    pts = [plot.P(k + 1, v) for k, v in enumerate(partial)]
    sums.path(pts, c="accent", w=3)
    for x, y in pts:
        sums.circle(x, y, 6, fill="accent", c=None, w=0)
    sums.text(side, 170, f"après {terms} termes : {fr(partial[-1], 5)}", size=28, c="accent", anchor="start", bold=True)
    end = D.layer()
    if limit is not None:
        end.line(plot.X(0), plot.Y(limit), plot.X(terms + 1), plot.Y(limit), c=SECOND, w=3, dash=True)
        exact = " = π²/6" if s == 2 else ""
        end.text(side, 230, f"la limite : {fr(limit, 5)}{exact}", size=28, c=SECOND, anchor="start", bold=True)
        end.text(side, 266, f"il manque encore {fr(limit - partial[-1], 2)}", size=22, c="muted", anchor="start")
    else:
        end.text(side, 230, "aucune limite : la somme grandit sans fin", size=26, c=SECOND, anchor="start", bold=True)
        end.text(side, 266, "(lentement, mais sans s'arrêter)", size=22, c="muted", anchor="start")
    return D.out(partial=[round(v, 6) for v in partial], limit=round(limit, 9) if limit else None)


SUM_DOC = ('{"step": n} the layers in turn: 1 the axes, 2 the series written, 3 the partial sums one by one, 4 the '
           'limit ζ(s) (s > 1, worked out: π²/6 for s = 2) or "no limit" (s ≤ 1); initial_state {"s": 2 (0.5 to 4), '
           '"terms": 20 (5 to 60)}')


PIECES = {
    "PRIME_GRID": Piece(SIZE, grid_problem, grid_draw, GRID_DOC),
    "PRIME_COUNT": Piece(SIZE, count_problem, count_draw, COUNT_DOC),
    "PRIME_BLOCKS": Piece(SIZE, blocks_problem, blocks_draw, BLOCKS_DOC),
    "ZETA_ZEROS": Piece(SIZE, zeros_problem, zeros_draw, ZEROS_DOC),
    "ZETA_SUM": Piece(SIZE, sum_problem, sum_draw, SUM_DOC),
}
