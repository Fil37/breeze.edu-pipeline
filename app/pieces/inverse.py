"""
MATRIX_INVERSE, the inverse of a matrix (asked by the user, 2026-12-28), one idea a kind, the numbers worked out here:
  undo     a picture bent by a matrix, put back by its inverse
  flat     a matrix that squashes the plane on a line: two points land on the same place, no way back
  compute  the inverse of a 2 × 2 matrix: the determinant, the swap, the signs, the division
  rows     the inverse of a 3 × 3 or 4 × 4 matrix by Gauss-Jordan, one operation on the rows a step (« tu es resté uniquement à deux par deux ? », the user)
  check    the matrix times its inverse, cell by cell: the identity
"""

from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, Plot, cut, fr
from app.pieces.ideas import TALL, WIDE, is_tall, upto_problem
from app.pieces.draw import number

KINDS = {"undo": 4, "flat": 4, "compute": 5, "check": 4, "rows": 6}
EXAMPLE = [[4, 2], [1, 1]]
ROWS = [[1, 0, 1], [1, 1, 1], [0, 1, 1]]      # three operations, whole numbers all the way
BENDS, FLAT = ((2, 1), (0, 1)), ((1, 1), (0.5, 0.5))
SHAPE = [(0, 0), (0.45, 0), (0.45, 1), (1, 1), (1, 1.4), (0.45, 1.4), (0.45, 1.6), (1.5, 1.6), (1.5, 2), (0, 2)]      # an F: turned or leaning, it is seen at once
A, B = (0, 2), (1, 1)                 # two corners of it that FLAT sends to the same point


def inverse_of(m):
    (a, b), (c, d) = m
    det = a * d - b * c
    return det, [[d / det, -b / det], [-c / det, a / det]] if det else None


def problem(state):
    kind = state.get("kind", "undo")
    if kind not in KINDS:
        return 'MATRIX_INVERSE "kind": ' + " or ".join(f'"{k}"' for k in KINDS)
    m = state.get("matrix")
    if m is not None:
        if kind == "rows":
            if not (isinstance(m, list) and len(m) in (3, 4) and all(isinstance(r, list) and len(r) == len(m) and all(number(v) and v == int(v) and abs(v) <= 9 for v in r) for r in m)):
                return 'MATRIX_INVERSE "rows": "matrix" 3 × 3 or 4 × 4, whole numbers from -9 to 9'
            done = operations(m)
            if done is None or len(done) not in range(2, 5):
                return 'MATRIX_INVERSE "rows": a matrix solved in 2 to 4 operations on its rows, in whole numbers: [[1, 0, 1], [1, 1, 1], [0, 1, 1]] or [[1, 0, 0, 1], [1, 1, 0, 1], [0, 1, 1, 0], [0, 0, 1, 1]]'
            return upto_problem(state, "MATRIX_INVERSE", len(done) + 2)
        if kind not in ("compute", "check"):
            return 'MATRIX_INVERSE "matrix": only with the kinds "compute", "check" and "rows"'
        if not (isinstance(m, list) and len(m) == 2 and all(isinstance(r, list) and len(r) == 2 and all(number(v) and v == int(v) and 1 <= abs(v) <= 9 for v in r) for r in m)):
            return 'MATRIX_INVERSE "matrix": 2 × 2, whole numbers from -9 to 9, none of them 0'
        det, inv = inverse_of(m)
        if not det:
            return 'MATRIX_INVERSE "matrix": its determinant is 0, it has no inverse (kind "flat" shows that)'
        if any(abs(v * 100 - round(v * 100)) > 1e-9 for r in inv for v in r):
            return 'MATRIX_INVERSE "matrix": its inverse has endless decimals; choose a determinant of 1, 2, 4, 5 or 10, as [[4, 2], [1, 1]]'
    return upto_problem(state, "MATRIX_INVERSE", len(operations(ROWS)) + 2 if kind == "rows" else KINDS[kind])


def operations(m):
    """Gauss-Jordan: [(the row changed, the row used or None, the number, all the rows after it)], the zeros below the diagonal first, then above.
    None: no inverse this way, or a number that is not whole."""
    n = len(m)
    rows, done = [list(r) + [int(i == j) for j in range(n)] for i, r in enumerate(m)], []
    for col, others in [(c, range(c + 1, n)) for c in range(n)] + [(c, range(c)) for c in range(n - 1, 0, -1)]:
        pivot = rows[col][col]
        if not pivot:
            return None
        if pivot != 1:
            if any(v % pivot for v in rows[col]):
                return None
            rows = [[v // pivot for v in r] if i == col else r for i, r in enumerate(rows)]
            done.append((col, None, pivot, rows))
        for i in others:
            k = rows[i][col]
            if k:
                rows = [[v - k * u for v, u in zip(r, rows[col])] if j == i else r for j, r in enumerate(rows)]
                done.append((i, col, k, rows))
    return done if all(abs(v) <= 99 for r in rows for v in r) else None


def through(m):
    return lambda p: (m[0][0] * p[0] + m[0][1] * p[1], m[1][0] * p[0] + m[1][1] * p[1])


def rule(layer, D, up, lines, formula):
    lines, foot = lines if up else [" ".join(lines)], D.height - 14
    layer.text(D.width / 2, foot, formula, size=30 if up else 38, c="muted", bold=True)
    for n, line in enumerate(reversed(lines)):
        layer.text(D.width / 2, foot - (46 if up else 56) - 36 * n, line, size=28 if up else 38, c="text", bold=True)


def plane(D, up, right):
    """A squared plane from -1 to `right`, and the place of each point on it."""
    one = (D.width - 40) / (right + 1)
    one = min(one, (D.height - (230 if up else 190)) / 3)
    x0, y0 = (D.width - one * (right + 1)) / 2, 60 if up else 50
    P = Plot((x0, y0, x0 + one * (right + 1), y0 + one * 3), (-1, right), (-0.5, 2.5)).P
    base = D.layer()
    for k in range(-1, right + 1):
        base.line(*P(k, -0.5), *P(k, 2.5), c="ink" if k == 0 else "border", w=2)
    for k in range(3):
        base.line(*P(-1, k), *P(right, k), c="ink" if k == 0 else "border", w=2)
    return base, P


def undo(state, D, up):
    base, P = plane(D, up, 6)
    bent, size, top = through(BENDS), 28 if up else 34, 34
    here, there = [P(*q) for q in SHAPE], [P(*bent(q)) for q in SHAPE]
    base.path(here, c="muted", w=3, dash=True, close=True, draw=False)
    base.poly(here, fill=BLUE, op=0.55, c=BLUE, w=4)["until"] = 1
    base.text(D.width / 2, top, "une image", size=size, c=BLUE, bold=True)["until"] = 1
    out = D.layer(fade_after=2, hide=True)
    out.morph(here, there, c=ORANGE, w=4, fill=ORANGE, op=0.5, close=True)
    out.text(D.width / 2, top, "la matrice M la déforme", size=size, c=ORANGE, bold=True)
    back = D.layer()
    back.morph(there, here, c=GREEN, w=4, fill=GREEN, op=0.5, close=True)
    back.text(D.width / 2, top, "son inverse la remet en place", size=size, c=GREEN, bold=True)
    rule(D.layer(), D, up, ["l'inverse défait", "ce que la matrice a fait"], "M puis M⁻¹ : comme au départ")
    return ["une image sur un quadrillage", "la matrice déforme l'image", "son inverse la remet exactement en place", "l'inverse défait ce que la matrice a fait"]


def flat(state, D, up):
    base, P = plane(D, up, 5)
    f, size, top = through(FLAT), 28 if up else 34, 34
    here, there = [P(*q) for q in SHAPE], [P(*f(q)) for q in SHAPE]
    base.path(here, c="muted", w=3, dash=True, close=True, draw=False)
    base.poly(here, fill=BLUE, op=0.4, c=BLUE, w=4)["until"] = 1
    base.text(D.width / 2, top, "deux points de l'image : A et B", size=size, c="text", bold=True)["until"] = 1
    for (px, py), tint, name in ((P(*A), PURPLE, "A"), (P(*B), RED, "B")):
        base.circle(px, py, 13, fill=tint, c=None, w=0)["until"] = 1
        base.text(px + 28, py - 14, name, size=size, c=tint, bold=True)["until"] = 1
    squash = D.layer()
    squash.morph(here, there, c=BLUE, w=6, fill=BLUE, op=0.4, close=True)
    for q, tint in ((A, PURPLE), (B, RED)):
        (x1, y1), (x2, y2) = P(*q), P(*f(q))
        squash.anim("circle", {"cx": [x1, x2], "cy": [y1, y2]}, 1.4, r=13.0, fill=tint, c=None)
    said = squash.text(D.width / 2, top, "cette matrice écrase tout sur une droite", size=size, c=BLUE, bold=True)
    said["until"] = 2
    same = D.layer()
    x, y = P(*f(A))
    same.circle(x, y, 26, fill="none", c=RED, w=5)
    same.text(x + 40, y + 44, "A et B", size=size, c=RED, anchor="start", bold=True)
    same.text(D.width / 2, top, "A et B sont au même endroit", size=size, c=RED, bold=True)
    rule(D.layer(), D, up, ["impossible de revenir en arrière :", "pas d'inverse"], "déterminant = 0")
    return ["deux points de l'image, A et B", "cette matrice écrase tout sur une droite", "A et B arrivent au même endroit", "on ne peut pas revenir en arrière : il n'y a pas d'inverse"]


def brackets(layer, x, y, cell):
    for side, way in ((x, 1), (x + 2 * cell, -1)):
        layer.path([(side + 14 * way, y), (side, y), (side, y + 2 * cell), (side + 14 * way, y + 2 * cell)], c="ink", w=4, draw=False)


def spot(x, y, cell, i, j):
    return x + (j + 0.5) * cell, y + (i + 0.5) * cell + cell * 0.14


def signed(v):
    return f"({fr(v, 3)})" if v < 0 else fr(v, 3)


def fit(v, size):
    """« -0,5 » is kept off the brackets."""
    return round(size * (0.8 if len(fr(v, 3)) > 3 else 1))


def compute(state, D, up):
    m = state.get("matrix") or EXAMPLE
    (a, b), (c, d) = m
    det, inv = inverse_of(m)
    cell, size, note = (100, 42, 25) if up else (125, 52, 30)
    y = 60 if up else 90
    places = [(40, y), (D.width - 40 - 2 * cell, y), ((D.width - 2 * cell) / 2, 400)] if up else [(110, y), (625, y), (1140, y)]
    under = lambda k: (places[k][0] + cell, places[k][1] + 2 * cell + (36 if up else 50))
    write = lambda layer, k, i, j, v, tint: layer.text(*spot(*places[k], cell, i, j), fr(v, 3), size=fit(v, size), c=tint, bold=True)
    one = D.layer()
    brackets(one, *places[0], cell)
    for i, j, v, tint in ((0, 0, a, BLUE), (0, 1, b, ORANGE), (1, 0, c, ORANGE), (1, 1, d, BLUE)):
        write(one, 0, i, j, v, tint)
    one.text(places[0][0] + cell, y - 20, "M", size=note + 4, c="text", bold=True)
    two = D.layer()
    line = f"déterminant : {signed(a)}×{signed(d)} − {signed(b)}×{signed(c)} = {fr(det, 3)}"
    two.text(D.width / 2, 362 if up else 470, line, size=28 if up else 38, c=PURPLE, bold=True)
    three = D.layer()
    brackets(three, *places[1], cell)
    (x1, y1), (x2, y2) = spot(*places[1], cell, 0, 0), spot(*places[1], cell, 1, 1)
    for (xa, ya), (xb, yb), v in (((x1, y1), (x2, y2), a), ((x2, y2), (x1, y1), d)):
        arch = 0.45 * cell * (1 if xa < xb else -1)      # each goes its own side: they never cross on one another
        three.anim("text", {"x": [xa + (xb - xa) * k / 10 + arch * 4 * k / 10 * (1 - k / 10) for k in range(11)], "y": [ya + (yb - ya) * k / 10 - arch * 4 * k / 10 * (1 - k / 10) for k in range(11)]},
                   1.6, s=fr(v, 3), size=size, c=BLUE, anchor="middle", bold=True)
    for i, j, v in ((0, 1, b), (1, 0, c)):
        write(three, 1, i, j, v, "muted")["until"] = 3
    three.text(*under(1), "on échange", size=note, c=BLUE, bold=True)["until"] = 3
    four = D.layer()
    for i, j, v in ((0, 1, -b), (1, 0, -c)):
        write(four, 1, i, j, v, ORANGE)
    four.text(*under(1), "on change les signes", size=note, c=ORANGE, bold=True)
    five = D.layer()
    brackets(five, *places[2], cell)
    for i in range(2):
        for j in range(2):
            write(five, 2, i, j, inv[i][j], GREEN)
    if up:
        five.text(places[2][0] - 20, places[2][1] + cell + 12, f"÷ {signed(det)}", size=38, c=PURPLE, anchor="end", bold=True)
        five.text(places[2][0] + 2 * cell + 24, places[2][1] + cell + 12, "M⁻¹", size=38, c=GREEN, anchor="start", bold=True)
        five.text(D.width / 2, D.height - 24, "recette des matrices 2 × 2 seulement", size=28, c="text", bold=True)
    else:
        five.line(900, y + cell, 1110, y + cell, c=PURPLE, w=5, arrow=True)
        five.text(1005, y + cell - 24, f"÷ {signed(det)}", size=38, c=PURPLE, bold=True)
        five.text(places[2][0] + cell, y - 20, "M⁻¹", size=note + 4, c=GREEN, bold=True)
        five.text(D.width / 2, D.height - 76, "échanger, changer les signes, diviser par le déterminant", size=38, c="text", bold=True)
        five.text(D.width / 2, D.height - 20, "seulement pour une matrice 2 × 2", size=36, c=RED, bold=True)
    return ["la matrice à inverser", f"son déterminant vaut {fr(det, 3)} : il n'est pas nul, l'inverse existe", f"on échange le {fr(a, 3)} et le {fr(d, 3)}", "on change le signe des deux autres",
            f"on divise tout par le déterminant, {fr(det, 3)} ; cette recette ne marche que pour une matrice deux par deux"]


def check(state, D, up):
    m = state.get("matrix") or EXAMPLE
    _, inv = inverse_of(m)
    cell, size, note = (92, 36, 25) if up else (125, 48, 34)
    y = 60 if up else 80
    places = [(50, y), (D.width - 50 - 2 * cell, y), ((D.width - 2 * cell) / 2, 300)] if up else [(140, y), (625, y), (1110, y)]
    one = D.layer()
    for k, (values, name, tint) in enumerate(((m, "M", BLUE), (inv, "M⁻¹", GREEN))):
        brackets(one, *places[k], cell)
        one.text(places[k][0] + cell, y - 20, name, size=note + 2, c=tint, bold=True)
        for i in range(2):
            for j in range(2):
                one.text(*spot(*places[k], cell, i, j), fr(values[i][j], 3), size=fit(values[i][j], size), c=tint, bold=True)
    one.text(D.width / 2 if up else 507, y + cell + 14, "×", size=44, c="muted", bold=True)
    brackets(one, *places[2], cell)
    one.text(places[2][0] - 40 if up else 992, places[2][1] + cell + 14, "=", size=44, c="muted", bold=True)
    for i in range(2):
        row = D.layer()
        lit = row.rect(places[0][0] + 6, y + i * cell + 8, 2 * cell - 12, cell - 16, fill=BLUE, c=BLUE, sw=2, rx=12, op=0.16)
        lit["until"] = i + 2
        for j in range(2):
            row.text(*spot(*places[2], cell, i, j), str(i == j and 1 or 0), size=size, c=PURPLE, bold=True)
            text = f"{signed(m[i][0])}×{signed(inv[0][j])} + {signed(m[i][1])}×{signed(inv[1][j])} = {1 if i == j else 0}"
            row.text(D.width / 2, (532 if up else 430) + 42 * j if up else 430 + 56 * j, text, size=28 if up else 38, c="text", bold=True)["until"] = i + 2
    last = D.layer()
    rule(last, D, up, ["des 1 sur la diagonale, des 0 ailleurs :", "la matrice qui ne change rien"], "M × M⁻¹ = identité")
    return ["la matrice multipliée par son inverse", "la première ligne donne 1 et 0", "la deuxième ligne donne 0 et 1", "c'est la matrice identité, celle qui ne change rien : l'inverse est juste"]


def by_rows(state, D, up):
    m = state.get("matrix") or ROWS
    n, done = len(m), operations(m)
    wide, high = (min(92, 592 // (2 * n)), 78 if n == 3 else 70) if up else (125 if n == 3 else 110, 96 if n == 3 else 84)
    size, note = (38 if n == 3 else 32) if up else 46, 28 if up else 38
    gap = 16 if up else 40
    x, y = (D.width - 2 * n * wide - gap) / 2, 70
    at = lambda i, j: (x + (j + 0.5) * wide + (gap if j >= n else 0), y + (i + 0.62) * high)
    end, foot = x + 2 * n * wide + gap, y + n * high
    changed = {i: [k for k, op in enumerate(done, 1) if op[0] == i] for i in range(n)}      # the steps where each row changes

    def write(layer, i, row, step):
        later = next((k for k in changed[i] if k > step), None)
        for j, v in enumerate(row):
            right = j < n and v == int(i == j)
            item = layer.text(*at(i, j), fr(v, 3), size=fit(v, size), c=GREEN if j >= n and step == max(changed[i], default=0) else BLUE if right else "text" if j >= n else ORANGE, bold=True)
            if later:
                item["until"] = later
    one = D.layer()
    for side, way in ((x, 1), (end, -1)):
        one.path([(side + 14 * way, y), (side, y), (side, foot), (side + 14 * way, foot)], c="ink", w=4, draw=False)
    middle = x + n * wide + gap / 2
    one.line(middle, y, middle, foot, c="ink", w=4)
    for centre, words, tint in ((x + n * wide / 2, "M", "text"), (end - n * wide / 2, "identité", "muted")):
        one.text(centre, y - 22, words, size=note, c=tint, bold=True)["until"] = len(done) + 1      # at the end each side has another name
    for i, r in enumerate(m):
        write(one, i, list(r) + [int(i == j) for j in range(n)], 0)
    says = ["la matrice à gauche, la matrice identité à droite"]
    for k, (row, used, by, rows) in enumerate(done, 1):
        layer = D.layer()
        band = {"x": float(x + 8), "width": float(end - x - 16), "height": float(high - 10), "rx": 12, "op": 0.18}
        layer.rect(band["x"], y + row * high + 5, band["width"], band["height"], fill=ORANGE, c=ORANGE, sw=2, rx=12, op=0.16)["until"] = k + 1
        if used is not None:
            layer.rect(band["x"], y + used * high + 5, band["width"], band["height"], fill=BLUE, c=BLUE, sw=2, rx=12, op=0.16)["until"] = k + 1
        write(layer, row, rows[row], k)
        words = (f"ligne {row + 1} ÷ {signed(by)}" if used is None else f"ligne {row + 1} {'−' if by > 0 else '+'} {'' if abs(by) == 1 else f'{abs(by)} × '}ligne {used + 1}")
        layer.text(D.width / 2, foot + (56 if up else 70), words, size=note + 4, c=PURPLE, bold=True)["until"] = k + 1
        says.append(words.replace("−", "moins").replace("+", "plus").replace("×", "fois").replace("÷", "divisée par"))
    last = D.layer()
    last.text(x + n * wide / 2, foot + (40 if up else 50), "identité", size=note, c=BLUE, bold=True)
    last.text(end - n * wide / 2, foot + (40 if up else 50), "l'inverse de M", size=note, c=GREEN, bold=True)
    rule(last, D, up, ["l'identité est passée à gauche :", "l'inverse est à droite"], "la même méthode pour toutes les tailles")
    return says + ["l'identité est à gauche, l'inverse est apparue à droite ; la même méthode marche pour toutes les tailles"]


MUST = {"compute": [(r"deux par deux|2\s*[×x]\s*2|deux fois deux", "« cette recette ne marche que pour une matrice deux par deux »")],
        "rows": [(r"toutes les tailles|n'importe quelle taille|plus grand", "« la même méthode marche pour toutes les tailles »")]}


def draw(state, width, height):
    kind, D = state.get("kind", "undo"), Drawing(width, height)
    says = {"undo": undo, "flat": flat, "compute": compute, "check": check, "rows": by_rows}[kind](state, D, is_tall(width, height))
    out = D.out(says=says, must=MUST.get(kind, []) if "upto" not in state else [])
    return cut(out, state["upto"]) if "upto" in state else out


PIECES = {"MATRIX_INVERSE": Piece(WIDE, problem, draw,
    '{"step": n} the first n layers; in this order: kind "undo": 1 a picture on a squared plane, 2 a matrix bends it, 3 its inverse puts it back exactly, 4 the rule: the inverse undoes what the matrix did; '
    'kind "flat": 1 the picture and two of its points, A and B, 2 a matrix squashes everything on a line, 3 A and B land on the same place, 4 the rule: no way back, so no inverse, the determinant is 0; '
    'kind "compute": 1 the matrix, 2 its determinant worked out, not 0, 3 the two numbers of the diagonal change places, 4 the two others change sign, 5 all divided by the determinant: the inverse (this recipe is for a 2 × 2 matrix only); '
    'kind "check": 1 the matrix times its inverse, 2 the first row of the product: 1 and 0, 3 the second: 0 and 1, 4 the identity matrix, which changes nothing; '
    'kind "rows" (Gauss-Jordan, any size): 1 the 3 × 3 matrix with the identity on its right, then one operation on the rows a step (three with the ready example: row 2 minus row 1, row 3 minus row 2, row 1 minus row 3), last: the identity is on the left, the inverse on the right; '
    'initial_state {"kind": "undo"}; optional "matrix" for "compute" and "check", the same in both: [[4, 2], [1, 1]] (whole numbers from -9 to 9, no 0, a determinant of 1, 2, 4, 5 or 10); for "rows", leave it out, or a 4 × 4: [[1, 0, 0, 1], [1, 1, 0, 1], [0, 1, 1, 0], [0, 0, 1, 1]]; all worked out', TALL)}
WHAT = {"MATRIX_INVERSE": "what the inverse of a matrix is: a picture bent by a matrix then put back by its inverse (kind undo), why some matrices have none: the plane squashed on a line, two points at the same place (kind flat), "
        "the inverse of a 2 × 2 matrix worked out step by step: determinant, swap, signs, division (kind compute), checked by the product that gives the identity (kind check), the inverse of a 3 × 3 or larger matrix by operations on its rows (Gauss-Jordan, kind rows)"}
