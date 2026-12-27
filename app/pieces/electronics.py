"""
The electronics channel's demonstrations (DEMO_FIRST, the user, 2026-12-22, on the processor video of 2026-12-07: three
boxes « Code source lisible → Traduction → Code machine » while the voice said the same words: « au lieu de me dire ce
qui est écrit je dois voir un exemple »). Each piece works ONE real case out: a word turned into its bits, a line of code
into the real machine code of an Arduino Uno's processor (AVR) and run, the current in an LED for each resistor...

The LLM chooses the case (the word, the values); the program gives every bit, current and voltage. Pictures only:
short labels, numbers and units, never a sentence.
"""

import math

from app.pieces.draw import BLUE, CYAN, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, Plot, fr, number

SIZE = (1700, 760)
TALL = (640, 680)        # the vertical video: composed again in height (the trial of 2026-12-22: figures too small to read)


def tall(width, height):
    return height > 0.8 * width


def between(v, low, high):
    return number(v) and low <= v <= high


def values_list(state, key, default, low, high, most=3, least=2):
    values = state.get(key, default)
    return values if isinstance(values, list) and least <= len(values) <= most and all(between(v, low, high) for v in values) else None


def ohms(v):
    return fr(v / 1e6, 3, "MΩ") if v >= 1e6 else fr(v / 1000, 3, "kΩ") if v >= 1000 else fr(v, 3, "Ω")


def seconds(v):
    for unit, size in (("s", 1), ("ms", 1e-3), ("µs", 1e-6), ("ns", 1e-9)):
        if v >= size:
            return fr(v / size, 3, unit)
    return fr(v / 1e-9, 3, "ns")


def farads(v):
    for unit, size in (("mF", 1e-3), ("µF", 1e-6), ("nF", 1e-9)):
        if v >= size:
            return fr(v / size, 3, unit)
    return fr(v / 1e-12, 3, "pF")


def bits_row(layer, x, y, bits, cell=58, size=34):
    for i, bit in enumerate(bits):
        on = bit == "1"
        layer.rect(x + i * cell, y, cell - 8, cell - 4, fill=GREEN if on else "card", c=GREEN if on else "border", rx=8)
        layer.text(x + i * cell + (cell - 8) / 2, y + cell * 0.66, bit, size=size, c="#FFFFFF" if on else "muted", bold=True)


def resistor(layer, x, y, label, w=110):
    layer.rect(x - w / 2, y - 18, w, 36, fill="card", c="ink", sw=3, rx=4)
    layer.text(x, y - 30, label, size=26, bold=True)


def glow(layer, x, y, level, colour=ORANGE, radius=34):
    """A light whose halo follows `level` (0 off, 1 full)."""
    level = max(0.0, min(1.0, level))
    if level > 0.02:
        for k in (2.4, 1.8, 1.35):
            layer.circle(x, y, radius * (1 + (k - 1) * (0.4 + 0.6 * level)), fill=colour, c=None, w=0, op=0.08 + 0.2 * level)
    layer.circle(x, y, radius, fill=colour if level > 0.02 else "card", c="ink", w=3, op=0.35 + 0.65 * level if level > 0.02 else 1)


# ---- TEXT_BITS: a word becomes bits, then voltages
def text_problem(state):
    text = state.get("text")
    if not isinstance(text, str) or not 1 <= len(text) <= 6 or not all(33 <= ord(c) < 127 for c in text):
        return 'TEXT_BITS "text": 1 to 6 letters, digits or signs without accent nor space (e.g. "Salut")'
    return None


def text_draw(state, width, height):
    text, up = state["text"], tall(width, height)
    D = Drawing(width, height)
    n = len(text)
    row = min(150, 470 / n)
    left, box, code_x, bits_x, pitch, top = (0, 66, 122, 172, 58, 60) if up else (190, 80, 440, 640, 104, 60)
    cell = min(56 if up else 96, row - 8)
    letter, small = min(46, row * 0.55), 20 if up else 24
    word = D.layer()
    word.text(left + box / 2, 34, "touche", size=small, c="muted")
    for i, c in enumerate(text):
        y = top + i * row
        word.rect(left, y, box, row - 12, fill="card", c="accent", sw=3, rx=10)
        word.text(left + box / 2, y + (row - 12) * 0.5 + letter * 0.36, c, size=letter, bold=True)
    codes = D.layer()
    codes.text(code_x, 34, "numéro" if up else "son numéro", size=small, c="muted")
    for i, c in enumerate(text):
        y = top + i * row + (row - 12) / 2
        if not up:
            codes.line(left + 96, y, 372, y, c="muted", w=3, arrow=True)
            codes.line(505, y, bits_x - 22, y, c="muted", w=3, arrow=True)
        codes.text(code_x, y + 14, ord(c), size=34 if up else 40, bold=True)
    for i, c in enumerate(text):
        layer = D.layer()
        if i == 0:
            for k in range(8):
                layer.text(bits_x + (k + 0.5) * pitch, 34, 2 ** (7 - k), size=small, c="muted")
        for k, bit in enumerate(f"{ord(c):08b}"):
            bits_row(layer, bits_x + k * pitch + (pitch - cell + 8) / 2, top + i * row + (row - 8 - cell) / 2, bit, cell=cell, size=min(48, cell * 0.6))
    wire = D.layer()
    bits, high, low = f"{ord(text[0]):08b}", 590, 650 if up else 690
    x0, x1 = (90, 634) if up else (200, width - 260)
    step, points = (x1 - x0) / 8, []
    for k, bit in enumerate(bits):
        level = high if bit == "1" else low
        points += [(x0 + k * step, level), (x0 + (k + 1) * step, level)]
        wire.text(x0 + (k + 0.5) * step, 676 if up else 742, bit, size=24 if up else 28, c=GREEN if bit == "1" else "muted", bold=True)
    wire.text(x0 - 24, high + 8, "5 V", size=26, c=GREEN, anchor="end", bold=True)
    wire.text(x0 - 24, low + 8, "0 V", size=26, c="muted", anchor="end", bold=True)
    wire.path(points, c=GREEN, w=6)
    if up:
        wire.text((x0 + x1) / 2, 566, f"« {text[0]} » sur le fil", size=26, bold=True)
    else:
        wire.text(x1 + 26, (high + low) / 2 + 10, f"« {text[0]} » sur le fil", size=28, anchor="start", bold=True)
    return D.out()


# ---- CODE_RUN: a line of code, its real AVR machine code, and the registers as it runs
OPS = {"+": ("ADD", 0b000011, lambda a, b: a + b), "-": ("SUB", 0b000110, lambda a, b: a - b),
       "&": ("AND", 0b001000, lambda a, b: a & b), "|": ("OR", 0b001010, lambda a, b: a | b)}


# in plain words for a beginner. « Tiroir », never « case »: the cases are the ones holding a 0 or a 1 (part 2), and the user was lost when one held a whole number (2026-12-27)
OP_WORDS = {"+": "Additionne les deux", "-": "Tiroir 1 moins tiroir 2", "&": "Tiroir 1 ET tiroir 2", "|": "Tiroir 1 OU tiroir 2"}
OP_KEPT = "résultat dans le tiroir 1"
OP_SHORT = {"+": "additionne", "-": "soustrais", "&": "combine (ET)", "|": "combine (OU)"}
CODE_KINDS = ("translate", "board", "bits", "run")


def code_problem(state):
    a, b, op = state.get("a", 2), state.get("b", 3), state.get("op", "+")
    if state.get("kind", "translate") not in CODE_KINDS:
        return f'CODE_RUN "kind": one of {" ".join(CODE_KINDS)}'
    if op not in OPS:
        return f'CODE_RUN "op": one of {" ".join(OPS)}'
    if not all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 255 for v in (a, b)) or not 0 <= OPS[op][2](a, b) <= 255:
        return 'CODE_RUN "a" and "b": whole numbers from 0 to 255, their result from 0 to 255 too'
    return None


def avr_ldi(d, k):
    """LDI Rd, K: 1110 KKKK dddd KKKK (registers 16 to 31)."""
    return 0b1110 << 12 | (k >> 4) << 8 | (d - 16) << 4 | (k & 15)


def avr_op(op, d, r):
    """ADD / SUB / AND / OR Rd, Rr: oooo oord dddd rrrr."""
    return OPS[op][1] << 10 | (r >> 4) << 9 | (d >> 4) << 8 | (d & 15) << 4 | (r & 15)


def code_steps(state):
    """[(the order in words, its 16 bits)] for the three orders."""
    a, b, op = state.get("a", 2), state.get("b", 3), state.get("op", "+")
    return [(f"Mets {a} dans le tiroir 1", avr_ldi(24, a)), (f"Mets {b} dans le tiroir 2", avr_ldi(25, b)), (OP_WORDS[op], avr_op(op, 24, 25))]


def code_order(layer, x, y, w, h, n, name, size, lit=False):
    """One order, numbered; the last one says where its result goes: it replaces what the drawer held."""
    layer.rect(x, y, w, h, fill="card", c=ORANGE if lit else "border", sw=5 if lit else 2, rx=12)
    layer.circle(x + 40, y + h / 2, 24, fill=ORANGE if lit else "accent", c=None)
    layer.text(x + 40, y + h / 2 + 10, n, size=28, c="#FFFFFF", bold=True)
    if n == 3:
        layer.text(x + 80, y + h / 2 - 6, name + ",", size=size, anchor="start", bold=True)
        layer.text(x + 80, y + h / 2 + size - 2, OP_KEPT, size=size, anchor="start", bold=True)
    else:
        layer.text(x + 80, y + h / 2 + size * 0.36, name, size=size, anchor="start", bold=True)


def code_draw(state, width, height):
    a, b, op = state.get("a", 2), state.get("b", 3), state.get("op", "+")
    total, kind, up = OPS[op][2](a, b), state.get("kind", "translate"), tall(width, height)
    D, steps = Drawing(width, height), code_steps(state)
    names = [name for name, _ in steps]
    if kind == "translate":
        w, x = (600, 20) if up else (760, 230)
        middle = width / 2 if up else x + w / 2
        first = D.layer()
        first.text(middle, 34, "ce que vous tapez", size=30, c="muted")
        first.rect(middle - 260, 54, 520, 110, fill="card", c="accent", sw=4, rx=14)
        first.text(middle, 128, f"c = {a} {op} {b}", size=60, bold=True)
        y0, row, h = (270, 98, 88) if up else (300, 154, 130)
        for n, name in enumerate(names, 1):
            order = D.layer()
            if n == 1:
                order.line(middle, 172, middle, y0 - 16, c=ORANGE, w=6, arrow=True)
                for k, words in enumerate(("un programme", "traduit") if up else ("un programme traduit",)):
                    order.text(middle + 30, (204 if up else 232) + 36 * k, words, size=32, c=ORANGE, anchor="start", bold=True)
            code_order(order, x, y0 + (n - 1) * row, w, h, n, name, 34 if up else 36)
            if n == 1:                                   # the drawers are seen as soon as they are named (named at 7 s, drawn at 34 s only, 2026-12-27)
                for k in (0, 1):
                    dx, dy, dw, dh = (20 + k * 310, 576, 290, 96) if up else (1090, 300 + k * 230, 360, 208)
                    order.rect(dx, dy, dw, dh, fill="card", c="border", sw=3, rx=14)
                    order.text(dx + dw / 2, dy + (52 if up else 96), f"tiroir {k + 1}", size=34, c="muted", bold=True)
                    order.rect(dx + dw / 2 - 40, dy + dh - (24 if up else 44), 80, 12, fill="muted", c=None, rx=6)
        says = [f"what is typed on the keyboard, c = {a} {op} {b}: the processor does not understand this text",
                f"another program translates it into orders; order 1: put {a} in drawer 1 (« un tiroir » is a small place where the processor keeps ONE number: the voice says it here, the two drawers are drawn)",
                f"order 2: put {b} in drawer 2", f"order 3: « {OP_WORDS[op]} », and put the result in drawer 1"]
    elif kind == "board":
        # what an order is made of, in words, before a single 0 or 1 (asked by the user, 2026-12-27: « une planche qui explique les différents trucs »)
        rows = (("quoi faire ?", BLUE, "mets", OP_SHORT[op]), ("quel tiroir ?", PURPLE, "tiroir 1", "tiroirs 1 et 2"), ("quel nombre ?", ORANGE, str(a), "aucun"))
        left, first, second, wide = (0, 236, 442, 196) if up else (90, 560, 1100, 480)
        y0, row, h, size = (150, 150, 124, 27) if up else (190, 176, 146, 46)
        ask_w = 226 if up else 430

        def head(layer, x, n, words):
            layer.circle(x + wide / 2, 40 if up else 44, 28, fill="accent", c=None)
            layer.text(x + wide / 2, 51 if up else 55, n, size=32, c="#FFFFFF", bold=True)
            for k, line in enumerate(words):
                layer.text(x + wide / 2, (104 if up else 122) + k * 32 - (16 if up and len(words) > 1 else 0) + (0 if up else 14), line, size=24 if up else 34, bold=True)

        def cell_of(layer, x, k, words, colour):
            layer.rect(x, y0 + k * row, wide, h, fill="card", c=colour, sw=4, rx=12)
            layer.text(x + wide / 2, y0 + k * row + h / 2 + size * 0.36, words, size=size if len(words) < 14 or not up else 25, c=colour if words != "aucun" else "muted", bold=True)
        for k, (asked, colour, mine, _) in enumerate(rows):
            layer = D.layer()
            if k == 0:
                head(layer, first, 1, ("ordre 1",) if up else (names[0],))
            layer.text(left + (0 if up else 0), y0 + k * row + h / 2 + 12, asked, size=30 if up else 44, c=colour, anchor="start", bold=True)
            cell_of(layer, first, k, mine, colour)
        last = D.layer()
        head(last, second, 3, ("ordre 3",) if up else (names[2],))
        for k, (_, colour, _, other) in enumerate(rows):
            cell_of(last, second, k, other, colour)
        says = [f"an order answers three questions; the first one, in blue: what to do? order 1 says « {rows[0][2]} »", "the second one, in purple: which drawer? drawer 1", f"the third one, in orange: which number? {a}",
                f"order 3 is another kind of order: « {OP_SHORT[op]} », with two drawers, 1 and 2, and no number: the numbers are already in the drawers"]
    elif kind == "bits":
        # the 16 cases in groups, each with what it says: four explained and twelve left without a word, then the third line (« je ne comprends pas », the user, 2026-12-27)
        w, h, size = (600, 70, 28) if up else (600, 120, 34)
        cell, x0 = (38, 6) if up else (62, 660)
        top = (0, 226, 446) if up else (10, 250, 490)
        at = lambda k: x0 + k * cell + (k // 4) * (8 if up else 12)      # noqa: E731
        bits_y = lambda n: top[n - 1] + (h + 14 if up else 30)      # noqa: E731
        words = 26 if up else 32

        def group(layer, n, first, last, colour):
            layer.rect(at(first) - 6, bits_y(n) - 7, at(last) + cell - at(first) + 4, cell + 10, fill="none", c=colour, sw=5, rx=10)

        def label(layer, n, first, last, text, colour):
            layer.text((at(first) + at(last) + cell) / 2, bits_y(n) + cell + (34 if up else 44), text, size=words, c=colour, bold=True)

        def write(layer, n):
            y = bits_y(n)
            if not up:
                layer.line(608, y + 28, 650, y + 28, c="muted", w=4, arrow=True)
            for k, bit in enumerate(f"{steps[n - 1][1]:016b}"):
                bits_row(layer, at(k), y, bit, cell=cell, size=24 if up else 32)

        def explain(layer, n):
            if n == 3:                                   # ADD Rd, Rr: the ten last cases are the two drawers; 1000 and 1001 are the ones of the orders above
                group(layer, 3, 0, 5, BLUE)
                group(layer, 3, 6, 15, PURPLE)
                label(layer, 3, 0, 5, OP_SHORT[op], BLUE)
                label(layer, 3, 8, 11, "tiroir 1", PURPLE)
                label(layer, 3, 12, 15, "tiroir 2", PURPLE)
                return
            below = bits_y(n) + cell + (34 if up else 44)
            group(layer, n, 0, 3, BLUE)
            group(layer, n, 8, 11, PURPLE)
            label(layer, n, 0, 3, "mets", BLUE)
            label(layer, n, 8, 11, f"tiroir {n}", PURPLE)
            for first in (4, 12):
                group(layer, n, first, first + 3, ORANGE)
                layer.line(at(first) + 2 * cell, below - 18, at(first) + 2 * cell, below + 20, c=ORANGE, w=4)
            layer.line(at(4) + 2 * cell, below + 20, at(12) + 2 * cell, below + 20, c=ORANGE, w=4)
            layer.text(at(8) + 2 * cell, below + (46 if up else 56), f"le nombre {(a, b)[n - 1]}", size=words, c=ORANGE, bold=True)
        one, coloured, two, three = D.layer(), D.layer(), D.layer(), D.layer()
        for n, name in enumerate(names, 1):
            code_order(one, 20 if up else 0, top[n - 1], w, h, n, name, size)
        write(one, 1)
        explain(coloured, 1)
        for n, layer in ((2, two), (3, three)):
            write(layer, n)
            explain(layer, n)
        says = ["order 1 becomes a row of 16 cases, 0 or 1: the processor only reads that", f"the same three colours: in blue « mets », in purple drawer 1, in orange the number {a}, in two pieces",
                f"order 2 is written the same way: « mets », drawer 2, the number {b}",
                f"order 3 is cut in another way: the first six cases, in blue, say « {OP_SHORT[op]} »; all the others, in purple, name the two drawers, 1 and 2, as in the orders above; no orange: no number; these three rows are the machine code (« code machine »)"]
    else:
        w, h, size = (600, 74, 30) if up else (640, 126, 36)
        row, y0 = (84, 4) if up else (166, 60)
        box = lambda k: (10 + k * 320, 292, 300, 250) if up else (760 + k * 480, 90, 430, 330)      # noqa: E731

        def drawer(layer, k, value, lit=False, old=None):
            x, y, bw, bh = box(k)
            layer.rect(x, y, bw, bh, fill="card", c=ORANGE if lit else "border", sw=6 if lit else 3, rx=16)
            layer.text(x + bw / 2, y + 48, f"tiroir {k + 1}", size=34, c="muted", bold=True)
            layer.rect(x + bw / 2 - 46, y + bh - 34, 92, 14, fill="muted", c=None, rx=7)
            layer.text(x + bw / 2, y + bh / 2 + (46 if value is not None else 24), "vide" if value is None else value, size=36 if value is None else 110, c="muted" if value is None else ORANGE if lit else "text", bold=value is not None)
            if old is not None:
                big = 58 if not up else 44 if old < 100 else 30      # read on a screen as on a phone
                half = 10 + big * 0.29 * len(str(old))   # beside the handle, never over the new number
                layer.text(x + bw - 14 - half, y + bh - 32 + big * 0.35, old, size=big, c="muted", bold=True)
                layer.line(x + bw - 14 - 2 * half, y + bh - 32, x + bw - 14, y + bh - 32, c=RED, w=5)

        base = D.layer()
        for n, name in enumerate(names, 1):
            code_order(base, 20 if up else 0, y0 + (n - 1) * row, w, h, n, name, size)
        held = [(None, None), (a, None), (a, b), (total, b)]
        for n, values in enumerate(held):                # each order: the drawers as it leaves them, the order lit
            now = base if n == 0 else D.layer(fade_after=None if n == 3 else n + 1, hide=True)
            if n:
                code_order(now, 20 if up else 0, y0 + (n - 1) * row, w, h, n, names[n - 1], size, lit=True)
            for k, value in enumerate(values):
                drawer(now, k, value, lit=n > 0 and k == (0, 1, 0)[n - 1], old=a if n == 3 and k == 0 else None)
            if n == 3:
                x, y, bw, bh = box(0)
                now.text(width / 2 if up else 1215, y + bh + 48, f"{a} {op} {b} = {total}", size=44, bold=True)
        end = D.layer()
        end.text(width / 2 if up else 1215, box(0)[1] + box(0)[3] + (116 if up else 150), f"c vaut {total}", size=60 if up else 76, c=GREEN, bold=True)
        says = ["the three orders, and two drawers of the processor, empty", f"order 1 is done: {a} goes in drawer 1", f"order 2 is done: {b} goes in drawer 2",
                f"order 3 is done: {a} {op} {b} = {total}; the {total} goes in drawer 1 and replaces the {a}", f"back to the line typed: c is worth {total} (« c vaut {total} »)"]
    # what the picture is not understood without, wherever the writer puts it: (words of the voice, what to say). A text written on screen was « said » as soon as one of its words was
    must = {"translate": [(r"\btradui\w+", "« un programme le traduit en trois ordres »"),
                          (r"tiroirs?\b[^.!?]{0,60}\b(?:gard\w+|retien\w+|conserv\w+|contien\w+|petit\w*)|(?:petites? places?|rangements?|endroits?)\b[^.!?]{0,60}\btiroirs?", "with order 1, « un tiroir garde un nombre »")],
            "board": [(r"\b(?:trois|3) (?:questions|choses|informations|parties)", "« un ordre répond à trois questions »"), (r"\b(?:aucun|pas de|sans|ni) nombres?|déjà", "order 3 has no number: the numbers are already in the drawers")],
            "bits": [(r"code machine", "« c'est le code machine »")], "run": [(r"remplace|à la place", "the result replaces the first number in drawer 1")]}[kind]
    add = [(r"\bne (?:comprend|lit|sait|conna)\w* (?:pas|rien|que)|incompréhensible", 1, "Le processeur ne comprend pas ce texte.")] if kind == "translate" else []
    return D.out(result=total, says=says, must=must, add=add)


# ---- GATE_SWITCHES: two transistors as switches, the four cases, the lamp
def gate_problem(state):
    return None if state.get("gate", "and") in ("and", "or") else 'GATE_SWITCHES "gate": "and" (in series) or "or" (side by side)'


def gate_row(layer, y, gate, a, b, lit):
    """One case of a gate on the phone: 640 x 160."""
    mid, wire = y + 74, GREEN if lit else "muted"
    colours = [GREEN if on else "muted" for on in (a, b)]

    def switch(x, sy, name, on, text_y):
        c = GREEN if on else "muted"
        layer.circle(x - 34, sy, 6, fill=c, c=None)
        layer.circle(x + 34, sy, 6, fill=c, c=None)
        layer.line(x - 34, sy, x + (34 if on else 24), sy if on else sy - 32, c=c, w=6)
        layer.text(x, text_y, f"{name} = {int(on)}", size=26, c=c, bold=True)

    layer.rect(0, y, 640, 160, fill="card", c=ORANGE if lit else "border", sw=4 if lit else 2, rx=16)
    layer.text(46, mid + 10, "5 V", size=28, bold=True)
    if gate == "and":
        layer.line(80, mid, 126, mid, c=colours[0], w=5)
        switch(160, mid, "A", a, mid + 48)
        layer.line(194, mid, 276, mid, c=GREEN if a and b else "muted", w=5)
        switch(310, mid, "B", b, mid + 48)
        layer.line(344, mid, 446, mid, c=wire, w=5)
    else:
        for name, on, sy, c in (("A", a, y + 46, colours[0]), ("B", b, y + 118, colours[1])):
            layer.path([(80, mid), (110, mid), (110, sy), (156, sy)], c=c, w=5, draw=False)
            switch(190, sy, name, on, sy + 32)
            layer.path([(224, sy), (360, sy), (360, mid)], c=c, w=5, draw=False)
        layer.line(360, mid, 446, mid, c=wire, w=5)
    glow(layer, 480, mid, 1 if lit else 0, radius=30)
    layer.text(582, mid + 22, int(lit), size=62, c=ORANGE if lit else "muted", bold=True)


def gate_draw(state, width, height):
    gate = state.get("gate", "and")
    D = Drawing(width, height)

    def switch(layer, x, y, name, on):
        colour = GREEN if on else "muted"
        layer.circle(x - 44, y, 7, fill=colour, c=None)
        layer.circle(x + 44, y, 7, fill=colour, c=None)
        layer.line(x - 44, y, x + (44 if on else 30), y if on else y - 44, c=colour, w=7)
        layer.text(x, y + 44, f"{name} = {int(on)}", size=28, c=colour, bold=True)

    up = tall(width, height)
    for n, (a, b) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        layer = D.layer()
        x, y = (-60, n * 172) if up else (40 + (n % 2) * 850, 20 + (n // 2) * 375)
        lit = bool(a and b) if gate == "and" else bool(a or b)
        if up:                                         # one case under the other
            gate_row(layer, y, gate, a, b, lit)
            continue
        layer.rect(x, y, 780, 345, fill="card", c=ORANGE if lit else "border", sw=4 if lit else 2, rx=18)
        wire, mid = GREEN if lit else "muted", y + 160
        layer.text(x + 62, mid + 10, "5 V", size=30, bold=True)
        layer.line(x + 100, mid, x + 160, mid, c=wire, w=5)
        if gate == "and":
            switch(layer, x + 230, mid, "A", a)
            layer.line(x + 274, mid, x + 366, mid, c=GREEN if a and b else "muted", w=5)
            switch(layer, x + 410, mid, "B", b)
            layer.line(x + 160, mid, x + 186, mid, c=wire, w=5)
            layer.line(x + 454, mid, x + 566, mid, c=wire, w=5)
        else:
            for name, on, sy in (("A", a, mid - 80), ("B", b, mid + 80)):
                c = GREEN if on else "muted"
                layer.path([(x + 160, mid), (x + 160, sy), (x + 276, sy)], c=c, w=5, draw=False)
                switch(layer, x + 320, sy, name, on)
                layer.path([(x + 364, sy), (x + 480, sy), (x + 480, mid)], c=c, w=5, draw=False)
            layer.line(x + 480, mid, x + 566, mid, c=wire, w=5)
        glow(layer, x + 602, mid, 1 if lit else 0, radius=36)
        layer.text(x + 706, mid + 22, int(lit), size=64, c=ORANGE if lit else "muted", bold=True)
    return D.out()


# ---- BINARY_ADD: an addition in base 2, column by column, with its carries
def add_problem(state):
    a, b = state.get("a", 6), state.get("b", 7)
    if not all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 255 for v in (a, b)) or not 1 <= a + b <= 255:
        return 'BINARY_ADD "a" and "b": whole numbers from 0 to 255, their sum from 1 to 255'
    return None


def add_draw(state, width, height):
    a, b = state.get("a", 6), state.get("b", 7)
    n = max(4, (a + b).bit_length())
    D = Drawing(width, height)
    cell = min(120, 500 / n) if tall(width, height) else 120
    x0 = width - n * cell - 6 if tall(width, height) else width / 2 - n * 60 + 40
    side = (x0 - 30) / (0.6 * 5)            # the numbers in base 10 at the left: "+ 255" fits
    digit, half = min(72, cell * 0.72), min(50, cell * 0.44)
    top = D.layer()
    for row, (value, y) in enumerate(((a, 210), (b, 350))):
        top.text(x0 - 26, y + 24, f"{'+ ' if row else ''}{value}", size=min(52, side), c="muted", anchor="end", bold=True)
        for k in range(n):
            bit = value >> (n - 1 - k) & 1
            top.text(x0 + (k + 0.5) * cell, y + 28, bit, size=digit, c=GREEN if bit else "muted", bold=True)
    for k in range(n):
        top.text(x0 + (k + 0.5) * cell, 56, 2 ** (n - 1 - k), size=min(28, cell * 0.4), c="muted")
    top.line(max(0, x0 - 190), 430, x0 + n * cell, 430, c="ink", w=5)
    carry = 0
    for k in range(n):
        total = (a >> k & 1) + (b >> k & 1) + carry
        layer, x = D.layer(), x0 + (n - k - 0.5) * cell
        layer.rect(x - half, 470, 2 * half, 116, fill=ORANGE if total & 1 else "card", c=ORANGE, sw=3, rx=12)
        layer.text(x, 554, total & 1, size=digit, c="#FFFFFF" if total & 1 else "text", bold=True)
        carry = total >> 1
        if carry:
            layer.circle(x - cell, 122, min(27, half), fill=BLUE, c=None)
            layer.text(x - cell, 134, "1", size=min(34, half * 1.2), c="#FFFFFF", bold=True)
            layer.path([(x - half * 0.6, 164), (x - cell + half * 0.8, 134)], c=BLUE, w=4, arrow=True)
    end = D.layer()
    end.text(x0 - 26, 554, f"= {a + b}", size=min(60, side), c=ORANGE, anchor="end", bold=True)
    end.text(width / 2, 660, " + ".join(str(2 ** k) for k in range(n - 1, -1, -1) if (a + b) >> k & 1) + f" = {a + b}", size=min(40, width / 17), bold=True)
    return D.out(result=a + b)


# ---- CLOCK_RACE: two processors over the same time: ticks and instructions done
def race_problem(state):
    chips = state.get("chips")
    if not isinstance(chips, list) or len(chips) != 2 or not all(
            isinstance(c, dict) and between(c.get("mhz"), 1, 6000) and between(c.get("per_tick"), 0.25, 8) for c in chips):
        return ('CLOCK_RACE "chips": two {"mhz": 400, "per_tick": 4} (its frequency in MHz, 1 to 6000; the instructions it '
                'finishes at each tick, 0.25 to 8)')
    if max(c["mhz"] for c in chips) / min(c["mhz"] for c in chips) > 8:
        return "CLOCK_RACE: frequencies at most 8 times apart (the slow one would not tick on screen)"
    return None


def per_tick(chip):
    """0.333 is meant as 1/3 (one instruction in three ticks): 12 ticks finish 4 of them, not 3."""
    v = chip["per_tick"]
    return 1 / round(1 / v) if v < 1 and abs(v * round(1 / v) - 1) < 0.02 else v


def race_counts(state):
    """(the window in seconds, [(ticks, instructions)]): the window lasts 10 to 16 ticks of the faster one, the number for
    which the slower one ends on a whole tick too (or nearly): neither is cut in the middle of its work."""
    chips = state["chips"]
    fast, slow = max(c["mhz"] for c in chips), min(c["mhz"] for c in chips)
    ticks = min(range(10, 17), key=lambda n: (round(n * slow / fast % 1, 3), n))
    window = ticks / (fast * 1e6)
    out = []
    for c in chips:
        ticks = int(window * c["mhz"] * 1e6 + 1e-6)
        out.append((ticks, int(ticks * per_tick(c) + 1e-9)))
    return window, out


RACE_MOMENTS = 5           # the race seen at five moments, both processors together


def race_draw(state, width, height):
    """Both clocks tick together; at each moment what each processor has finished SO FAR (a square at the end of the tick
    that finishes it), under one line for « now »: a race, never one processor then the other."""
    window, counts = race_counts(state)
    up = tall(width, height)
    D = Drawing(width, height)
    x0, x1 = (10, 520) if up else (300, width - 250)
    best = max(n for _, n in counts)
    lanes = D.layer()
    lane_y = (50, 370) if up else (40, 390)
    done = []
    for i, (chip, (ticks, total)) in enumerate(zip(state["chips"], counts)):
        y, colour = lane_y[i], (BLUE, ORANGE)[i]
        name = fr(chip["mhz"] / 1000, 3, "GHz") if chip["mhz"] >= 1000 else fr(chip["mhz"], 3, "MHz")
        if up:
            lanes.text(x0, y - 10, name, size=38, c=colour, anchor="start", bold=True)
        else:
            lanes.text(x0 - 30, y + 74, name, size=40, c=colour, anchor="end", bold=True)
        step, points = (x1 - x0) / (window * chip["mhz"] * 1e6), []
        for k in range(ticks):
            x = x0 + k * step
            points += [(x, y + 90), (x, y + 20), (x + step / 2, y + 20), (x + step / 2, y + 90), (x + step, y + 90)]
        lanes.path(points, c=colour, w=5)
        rate = per_tick(chip)
        size = min(34, step / 2 - 4, 150 / max(1, math.ceil(rate / 2)))
        marks, at = [], 0
        for k in range(ticks):
            upto = int((k + 1) * rate + 1e-9)
            for m in range(upto - at):
                marks.append(((k + 1) * step, x0 + (k + 1) * step - (2 - m % 2) * (size + 3), y + 112 + (m // 2) * (size + 4), size))
            at = upto
        done.append((y, total, colour, marks))
    before = 0
    for moment in range(1, RACE_MOMENTS + 1):
        now = (x1 - x0) * moment / RACE_MOMENTS
        layer = D.layer()
        for _, _, colour, marks in done:
            for end_x, x, y, size in marks:
                if before + 0.5 < end_x <= now + 0.5:
                    layer.rect(x, y, size, size, fill=colour, c=None, sw=0, rx=5)
        for y in lane_y:                               # the time gone by
            layer.rect(x0 + before, y + 96, now - before, 8, fill="ink", c=None, sw=0, rx=0, op=0.55)
        before = now
    end = D.layer()
    for y, total, colour, _ in done:
        end.text(x1 + (62 if up else 120), y + 130, total, size=(84 if up else 96) if total == best else 66, c=colour, bold=True)
        end.text(x1 + (62 if up else 120), y + 172, "instructions", size=20 if up else 26, c="muted")
    end.text((x0 + x1) / 2, 672 if up else 745, f"en {seconds(window)}", size=32, c="muted", bold=True)
    return D.out(counts=[c[1] for c in counts])


# ---- LED_RESISTOR: the same LED with two or three resistors, its real current and light
LED_BURNS_MA = 30


def led_problem(state):
    if not between(state.get("voltage", 5), 2.5, 24) or not between(state.get("led", 2), 1.5, 3.5) \
            or state.get("voltage", 5) <= state.get("led", 2):
        return 'LED_RESISTOR "voltage": the supply, 2.5 to 24 V, above "led", the LED\'s own voltage (1.5 to 3.5 V; red: 2)'
    if values_list(state, "resistors", [47, 220, 1000], 10, 100_000) is None:
        return 'LED_RESISTOR "resistors": 2 or 3 values in ohms, 10 to 100000 (e.g. [47, 220, 1000])'
    return None


def led_currents(state):
    drop = state.get("voltage", 5) - state.get("led", 2)
    return [drop / r * 1000 for r in state.get("resistors", [47, 220, 1000])]


def led_tall(state, width, height):
    """The phone: a circuit a row, its current beside it."""
    volts, values = state.get("voltage", 5), state.get("resistors", [47, 220, 1000])
    D = Drawing(width, height)
    row = height / len(values)
    for k, (r, ma) in enumerate(zip(values, led_currents(state))):
        y, burnt = k * row, ma > LED_BURNS_MA
        top, low, x0, x1 = y + 58, y + min(196, row - 26), 40, 350
        mid, level = (x0 + x1) / 2, (top + low) / 2
        loop = [(x0, level - 12), (x0, top), (x1, top), (x1, low), (x0, low), (x0, level + 12)]
        circuit = D.layer()
        circuit.path(loop, c="ink", w=4, draw=False)
        circuit.line(x0 - 30, level - 12, x0 + 30, level - 12, c="ink", w=5)
        circuit.line(x0 - 16, level + 12, x0 + 16, level + 12, c="ink", w=9)
        circuit.text(x0 + 42, level + 12, fr(volts, 3, "V"), size=30, anchor="start", bold=True)
        circuit.text(mid, top - 26, ohms(r), size=34, bold=True)
        circuit.circle(x1, level, 30, fill="card", c=RED, w=4)
        circuit.text(x1 - 42, level + 9, "LED", size=24, c=RED, anchor="end", bold=True)
        light = D.layer()
        if not burnt:
            light.path(loop, c=ORANGE, w=5, flow=1, draw=False)
        light.rect(mid - 56, top - 18, 112, 36, fill="card", c="ink", sw=4, rx=5)
        if burnt:
            light.circle(x1, level, 30, fill="#3F3F46", c=RED, w=5)
            light.line(x1 - 21, level - 21, x1 + 21, level + 21, c=RED, w=7)
            light.line(x1 + 21, level - 21, x1 - 21, level + 21, c=RED, w=7)
        else:
            light.circle(x1, level, 32, fill="card", c=None, w=0)
            glow(light, x1, level, (ma / 20) ** 0.6 if ma < 20 else 1, colour=RED, radius=30)
        light.text(528, level + 6, fr(ma, 3, "mA"), size=46, c=RED if burnt else "text", bold=True)
        light.text(528, level + 46, "grillée" if burnt else f"limite {LED_BURNS_MA} mA", size=28 if burnt else 22, c=RED if burnt else "muted", bold=burnt)
    return D.out()


def led_draw(state, width, height):
    if tall(width, height):
        return led_tall(state, width, height)
    volts, values = state.get("voltage", 5), state.get("resistors", [47, 220, 1000])
    D = Drawing(width, height)
    wide = width / len(values)
    for k, (r, ma) in enumerate(zip(values, led_currents(state))):
        x0, x1 = k * wide + 80, (k + 1) * wide - 80
        mid, burnt = (x0 + x1) / 2, ma > LED_BURNS_MA
        circuit = D.layer()
        circuit.path([(x0, 260), (x0, 90), (x1, 90), (x1, 230)], c="ink", w=4, draw=False)
        circuit.path([(x1, 300), (x1, 450), (x0, 450), (x0, 290)], c="ink", w=4, draw=False)
        circuit.line(x0 - 34, 260, x0 + 34, 260, c="ink", w=5)
        circuit.line(x0 - 18, 290, x0 + 18, 290, c="ink", w=9)
        circuit.text(x0 + 48, 288, fr(volts, 3, "V"), size=30, anchor="start", bold=True)
        circuit.add("rect", x=mid - 62, y=70, w=124, h=40, fill="var(--card)", c="var(--ink)", sw=4, rx=5, op=1)
        circuit.text(mid, 52, ohms(r), size=38, bold=True)
        circuit.circle(x1, 266, 36, fill="card", c=RED, w=4)       # the LED, not lit yet: the voice names it, the circuit had a hole there (two revisions, 2026-12-26)
        circuit.text(x1 - 52, 276, "LED", size=28, c=RED, anchor="end", bold=True)
        light = D.layer()
        colour = RED
        if burnt:
            light.circle(x1, 266, 36, fill="#3F3F46", c=RED, w=5)
            light.line(x1 - 26, 240, x1 + 26, 292, c=RED, w=7)
            light.line(x1 + 26, 240, x1 - 26, 292, c=RED, w=7)
        else:
            light.path([(x0, 260), (x0, 90), (mid - 62, 90)], c=ORANGE, w=5, flow=1, draw=False)
            light.path([(mid + 62, 90), (x1, 90), (x1, 230)], c=ORANGE, w=5, flow=1, draw=False)
            light.path([(x1, 302), (x1, 450), (x0, 450), (x0, 294)], c=ORANGE, w=5, flow=1, draw=False)
            glow(light, x1, 266, (ma / 20) ** 0.6 if ma < 20 else 1, colour=colour, radius=36)
        light.text(mid, 560, fr(ma, 3, "mA"), size=60, c=RED if burnt else "text", bold=True)
        bar = min(1, ma / 60) * (x1 - x0)
        light.rect(x0, 600, x1 - x0, 26, fill="card", c="border", rx=13)
        light.rect(x0, 600, max(12, bar), 26, fill=RED if burnt else GREEN, c=None, sw=0, rx=13)
        limit = x0 + LED_BURNS_MA / 60 * (x1 - x0)
        light.line(limit, 590, limit, 636, c=RED, w=4)
        light.text(limit, 668, f"{LED_BURNS_MA} mA", size=22, c="muted")
        if burnt:
            light.text(mid, 720, "grillée", size=34, c=RED, bold=True)
    return D.out()


# ---- LAMPS: the same lamps in series, then in parallel: voltage, current, light
def lamps_problem(state):
    if not between(state.get("voltage", 12), 1, 230) or not between(state.get("ohms", 24), 1, 10_000):
        return 'LAMPS "voltage": 1 to 230 (V), "ohms": each lamp\'s resistance, 1 to 10000'
    if state.get("count", 2) not in (2, 3):
        return 'LAMPS "count": 2 or 3 lamps'
    return None


def lamps_values(state):
    """((volts, amps of a lamp, amps of the supply) in series, the same in parallel)."""
    u, r, n = state.get("voltage", 12), state.get("ohms", 24), state.get("count", 2)
    return (u / n, u / (n * r), u / (n * r)), (u, u / r, n * u / r)


def amps(i):
    return fr(i, 3, "A") if i >= 1 else fr(i * 1000, 3, "mA")


def lamps_tall(state, width, height):
    """The phone: in series above, in parallel below."""
    u, n = state.get("voltage", 12), state.get("count", 2)
    D = Drawing(width, height)
    for side, (name, (volts, _, total)) in enumerate(zip(("en série", "en parallèle"), lamps_values(state))):
        y0, x0, x1 = side * 350, 40, 430
        top, low, level = y0 + 90, y0 + 290, y0 + 190
        layer = D.layer()
        layer.text((x0 + x1) / 2, y0 + 32, name, size=36, bold=True)
        light, bright = D.layer(), (volts / u) ** 1.7
        loop = [(x0, level - 12), (x0, top), (x1, top), (x1, low), (x0, low), (x0, level + 12)]
        layer.path(loop, c="ink", w=4, draw=False)
        layer.line(x0 - 30, level - 12, x0 + 30, level - 12, c="ink", w=5)
        layer.line(x0 - 16, level + 12, x0 + 16, level + 12, c="ink", w=9)
        layer.text(x0 + 40, level + 12, fr(u, 3, "V"), size=30, anchor="start", bold=True)
        light.path(loop, c=ORANGE, w=4, flow=1, draw=False)
        for k in range(n):
            if side == 0:
                x, y = x0 + (k + 1) * (x1 - x0) / (n + 1), top
            else:
                x, y = x1 - (n - 1 - k) * (110 if n == 3 else 170), level
                if k < n - 1:
                    layer.line(x, top, x, low, c="ink", w=4)
                    light.path([(x, top), (x, low)], c=ORANGE, w=4, flow=1, draw=False)
            light.circle(x, y, 31, fill="card", c="ink", w=4)
            glow(light, x, y, bright, radius=30)
            light.text(x, y + 66, fr(volts, 3, "V"), size=28, bold=True)["halo"] = True
        light.text(552, level + 8, amps(total), size=48, c=ORANGE, bold=True)
        light.text(552, level + 44, "de la source", size=22, c="muted")
    return D.out()


def lamps_draw(state, width, height):
    if tall(width, height):
        return lamps_tall(state, width, height)
    u, n = state.get("voltage", 12), state.get("count", 2)
    D = Drawing(width, height)
    for side, (name, (volts, one, total)) in enumerate(zip(("en série", "en parallèle"), lamps_values(state))):
        x0, x1 = 90 + side * 860, 770 + side * 860
        layer = D.layer()
        layer.text((x0 + x1) / 2, 44, name, size=38, bold=True)
        layer.line(x0 - 34, 330, x0 + 34, 330, c="ink", w=5)
        layer.line(x0 - 18, 360, x0 + 18, 360, c="ink", w=9)
        layer.text(x0 + 46, 358, fr(u, 3, "V"), size=32, anchor="start", bold=True)
        light = D.layer()
        level = (volts / u) ** 1.7
        if side == 0:
            layer.path([(x0, 330), (x0, 150), (x1, 150), (x1, 560), (x0, 560), (x0, 360)], c="ink", w=4, draw=False)
            light.path([(x0, 330), (x0, 150), (x1, 150), (x1, 560), (x0, 560), (x0, 360)], c=ORANGE, w=4, flow=1, draw=False)
            for k in range(n):
                x = x0 + (k + 1) * (x1 - x0) / (n + 1)
                layer.circle(x, 150, 38, fill="card", c="ink", w=4)
                glow(light, x, 150, level, radius=38)
                light.text(x, 250, fr(volts, 3, "V"), size=34, bold=True)
        else:
            layer.path([(x0, 330), (x0, 150), (x1, 150)], c="ink", w=4, draw=False)
            layer.path([(x1, 560), (x0, 560), (x0, 360)], c="ink", w=4, draw=False)
            for k in range(n):
                x = x1 - (n - 1 - k) * (190 if n == 3 else 240)
                layer.line(x, 150, x, 560, c="ink", w=4)
                layer.circle(x, 355, 38, fill="card", c="ink", w=4)
                light.path([(x0, 330), (x0, 150), (x, 150), (x, 560), (x0, 560), (x0, 360)], c=ORANGE, w=4, flow=1, draw=False)
                glow(light, x, 355, level, radius=38)
                light.text(x + 16, 250, fr(volts, 3, "V"), size=34, anchor="start" if k == n - 1 else "start", bold=True)
        light.text((x0 + x1) / 2, 660, amps(total), size=60, c=ORANGE, bold=True)
        light.text((x0 + x1) / 2, 704, "sortent de la source", size=24, c="muted")
    return D.out()


# ---- VOLTAGE_DIVIDER: how a voltage splits between two resistors, for two or three values of the second
def divider_problem(state):
    if not between(state.get("voltage", 5), 1, 400) or not between(state.get("r1", 10_000), 10, 1e6):
        return 'VOLTAGE_DIVIDER "voltage": 1 to 400 (V), "r1": 10 to 1000000 (ohms, the upper resistor)'
    if values_list(state, "r2", [1000, 10_000, 40_000], 10, 1e6) is None:
        return 'VOLTAGE_DIVIDER "r2": 2 or 3 values in ohms of the lower resistor (a sensor in the dark, then in the light...)'
    return None


def divider_outputs(state):
    u, r1 = state.get("voltage", 5), state.get("r1", 10_000)
    return [u * r / (r1 + r) for r in state.get("r2", [1000, 10_000, 40_000])]


def divider_tall(state, width, height):
    """The phone: each case a row, the two resistors end to end and the supply split under them in the same order."""
    u, r1, r2 = state.get("voltage", 5), state.get("r1", 10_000), state.get("r2", [1000, 10_000, 40_000])
    D = Drawing(width, height)
    row = height / len(r2)
    for k, (r, out) in enumerate(zip(r2, divider_outputs(state))):
        y, x0, x1 = k * row + (row - 190) / 2, 70, 570
        wire = y + 62
        layer = D.layer()
        layer.line(x0, wire, x1, wire, c="ink", w=4)
        layer.text(x0 - 10, wire + 10, fr(u, 3, "V"), size=28, anchor="end", bold=True)
        layer.text(x1 + 10, wire + 10, "0 V", size=28, c="muted", anchor="start", bold=True)
        for x, value, colour in ((195, r1, BLUE), (445, r, ORANGE)):
            layer.rect(x - 60, wire - 22, 120, 44, fill="card", c=colour, sw=5, rx=6)
            layer.text(x, wire - 34, ohms(value), size=30, bold=True)
        level = D.layer()
        cut = x1 - (x1 - x0) * out / u
        level.rect(x0, y + 112, cut - x0, 34, fill=BLUE, c=None, sw=0, rx=6, op=0.85)
        level.rect(cut, y + 112, x1 - cut, 34, fill=ORANGE, c=None, sw=0, rx=6)
        level.circle(320, wire, 9, fill=GREEN, c=None)
        level.path([(320, wire), (320, y + 98), (cut, y + 98), (cut, y + 112)], c=GREEN, w=5)
        level.text(min(max((cut + x1) / 2, 130), 510), y + 188, fr(out, 3, "V"), size=40, c=GREEN, bold=True)
    return D.out()


def divider_draw(state, width, height):
    if tall(width, height):
        return divider_tall(state, width, height)
    u, r1, r2 = state.get("voltage", 5), state.get("r1", 10_000), state.get("r2", [1000, 10_000, 40_000])
    D = Drawing(width, height)
    wide = width / len(r2)
    for k, (r, out) in enumerate(zip(r2, divider_outputs(state))):
        x = k * wide + wide * 0.36
        layer = D.layer()
        layer.line(x, 50, x, 660, c="ink", w=4)
        for y, value, colour in ((190, r1, BLUE), (490, r, ORANGE)):
            layer.rect(x - 26, y - 70, 52, 140, fill="card", c=colour, sw=5, rx=6)
            layer.text(x - 44, y + 12, ohms(value), size=32, anchor="end", bold=True)
        layer.text(x, 34, fr(u, 3, "V"), size=32, bold=True)
        layer.text(x, 704, "0 V", size=30, c="muted", bold=True)
        level = D.layer()
        bx, top, bottom = x + 150, 60, 660
        cut = bottom - (bottom - top) * out / u
        level.rect(bx, top, 74, cut - top, fill=BLUE, c=None, sw=0, rx=6, op=0.85)
        level.rect(bx, cut, 74, bottom - cut, fill=ORANGE, c=None, sw=0, rx=6)
        level.path([(x, 340), (bx - 34, 340), (bx - 34, cut), (bx - 4, cut)], c=GREEN, w=5)
        level.circle(x, 340, 9, fill=GREEN, c=None)
        level.text(bx + 92, min(bottom - 6, max(top + 30, cut + 14)), fr(out, 3, "V"), size=44, c=GREEN, anchor="start", bold=True)
    return D.out()


# ---- RC_CHARGE: a capacitor filling through a resistor, read at each time constant
def rc_problem(state):
    if not between(state.get("r", 10_000), 1, 1e7) or not between(state.get("c", 1e-4), 1e-12, 0.1) or not between(state.get("voltage", 5), 1, 400):
        return 'RC_CHARGE "r" in ohms (1 to 1e7), "c" in farads (1e-12 to 0.1: 100 µF is 0.0001), "voltage" 1 to 400 (V)'
    return None


def rc_tall(state, width, height):
    """The phone: the capacitor filling above (left to right), its voltage against time below."""
    r, c, u = state.get("r", 10_000), state.get("c", 1e-4), state.get("voltage", 5)
    tau, D = r * c, Drawing(width, height)
    plot = Plot((74, 220, width - 20, 620), (0, 5), (0, u * 1.12))
    base = D.layer()
    base.line(60, 90, 330, 90, c="ink", w=4)
    base.text(40, 100, fr(u, 3, "V"), size=30, bold=True)
    base.rect(130, 70, 120, 40, fill="card", c="ink", sw=4, rx=5)
    base.text(190, 52, ohms(r), size=30, bold=True)
    base.rect(330, 40, 290, 100, fill="card", c="ink", sw=4, rx=12)
    base.text(475, 26, farads(c), size=30, bold=True)
    plot.axes(base, "temps", "", ticks=False)
    base.line(plot.X(0), plot.Y(u), plot.X(5), plot.Y(u), c="muted", w=3, dash=True)
    base.text(plot.X(0) - 12, plot.Y(u) + 10, fr(u, 3, "V"), size=26, c="muted", anchor="end")
    at = lambda t: u * (1 - math.exp(-t))
    previous = 0
    for t in (1, 2, 3, 5):
        layer = D.layer()
        layer.path([(plot.X(previous + (t - previous) * k / 24), plot.Y(at(previous + (t - previous) * k / 24))) for k in range(25)], c=GREEN, w=7)
        low, full = 282 * at(previous) / u, 282 * at(t) / u
        layer.rect(334 + low, 44, full - low, 92, fill=GREEN, c=None, sw=0, rx=4, op=0.8)
        layer.circle(plot.X(t), plot.Y(at(t)), 10, fill=ORANGE, c="ink")
        layer.line(plot.X(t), plot.Y(at(t)), plot.X(t), plot.Y(0), c="muted", w=2, dash=True)
        layer.text(plot.X(t) + (8 if t < 5 else -8), plot.Y(at(t)) + 48, fr(at(t), 3, "V"), size=28, c=ORANGE, bold=True, anchor="start" if t < 5 else "end")
        layer.text(plot.X(t), plot.Y(0) + 38, seconds(t * tau), size=25, bold=True, anchor="middle" if t < 5 else "end")
        previous = t
    return D.out(tau=tau)


def rc_draw(state, width, height):
    if tall(width, height):
        return rc_tall(state, width, height)
    r, c, u = state.get("r", 10_000), state.get("c", 1e-4), state.get("voltage", 5)
    tau = r * c
    D = Drawing(width, height)
    plot = Plot((640, 70, width - 90, 620), (0, 5), (0, u * 1.08))
    base = D.layer()
    base.path([(110, 300), (110, 110), (430, 110), (430, 240)], c="ink", w=4, draw=False)
    base.path([(110, 340), (110, 640), (430, 640), (430, 520)], c="ink", w=4, draw=False)
    base.line(72, 300, 148, 300, c="ink", w=5)
    base.line(90, 336, 130, 336, c="ink", w=9)
    base.text(160, 330, fr(u, 3, "V"), size=32, anchor="start", bold=True)
    resistor(base, 270, 110, ohms(r), w=124)
    base.rect(360, 240, 140, 280, fill="card", c="ink", sw=4, rx=12)
    base.text(414, 572, farads(c), size=32, anchor="end", bold=True)
    plot.axes(base, "temps", "", ticks=False)
    base.line(plot.X(0), plot.Y(u), plot.X(5), plot.Y(u), c="muted", w=3, dash=True)
    base.text(plot.X(0) - 14, plot.Y(u) + 10, fr(u, 3, "V"), size=28, c="muted", anchor="end")
    at = lambda t: u * (1 - math.exp(-t))
    previous = 0
    for n, t in enumerate((1, 2, 3, 5)):
        layer = D.layer()
        layer.path([(plot.X(previous + (t - previous) * k / 24), plot.Y(at(previous + (t - previous) * k / 24))) for k in range(25)], c=GREEN, w=7)
        low, full = 280 * (at(previous) / u), 280 * (at(t) / u)
        layer.rect(364, 520 - full, 132, full - low, fill=GREEN, c=None, sw=0, rx=4, op=0.8)
        layer.circle(plot.X(t), plot.Y(at(t)), 11, fill=ORANGE, c="ink")
        layer.line(plot.X(t), plot.Y(at(t)), plot.X(t), plot.Y(0), c="muted", w=2, dash=True)
        layer.text(plot.X(t) + (14 if t < 5 else -14), plot.Y(at(t)) + 58, fr(at(t), 3, "V"), size=34, c=ORANGE, bold=True,
                   anchor="start" if t < 5 else "end")
        layer.text(plot.X(t), plot.Y(0) + 42, seconds(t * tau), size=28, bold=True)
        previous = t
    return D.out(tau=tau)


# ---- TRANSISTOR_TAP: a tiny signal opens and closes the way of a battery's current
def tap_problem(state):
    small, gain, supply = state.get("input", 0.01), state.get("gain", 100), state.get("supply", 9)
    if not (between(small, 0.001, 0.2) and between(gain, 5, 500) and between(supply, 3, 24)):
        return 'TRANSISTOR_TAP "input": the tiny signal, 0.001 to 0.2 (V), "gain": 5 to 500, "supply": the battery, 3 to 24 (V)'
    if small * gain > supply / 2:
        return f'TRANSISTOR_TAP: {fr(small * gain, 3)} V at the loudspeaker is too much for a battery of {fr(supply, 3)} V: "input" times "gain" at most half of "supply"'
    return None if state.get("upto", 4) in (1, 2, 3, 4) else 'TRANSISTOR_TAP "upto": 1 (the microphone), 2 (then battery and transistor), 3 (then it opens) or 4 (then what comes out)'


def tap_draw(state, width, height):
    small, gain, supply, upto, D = state.get("input", 0.01), state.get("gain", 100), state.get("supply", 9), state.get("upto", 4), Drawing(width, height)
    volts = lambda v: f"{fr(1000 * v, 3)} mV" if v < 1 else f"{fr(v, 3)} V"      # noqa: E731
    up = tall(width, height)
    if up:
        mic, tap, bat, out, box, size = (95, 400), (330, 400), (330, 90), (540, 400), 120, 26
    else:
        mic, tap, bat, out, box, size = (220, 430), (820, 430), (820, 110), (1330, 430), 180, 34
    wave = lambda x, y, w, a, n: [(x + w * k / 60, y - a * math.sin(2 * math.pi * n * k / 60)) for k in range(61)]      # noqa: E731
    pipe, reach = 40 if up else 56, 150 if up else 260
    one = D.layer()
    r0 = 34 if up else 50
    one.line(mic[0], mic[1] + r0, mic[0], mic[1] + r0 + 60, c="ink", w=8)
    one.circle(mic[0], mic[1], r0, fill="card", c="ink", w=5)
    for k in (-1, 0, 1):
        one.line(mic[0] - r0 * 0.62, mic[1] + k * r0 * 0.4, mic[0] + r0 * 0.62, mic[1] + k * r0 * 0.4, c="ink", w=3)
    one.text(mic[0], mic[1] - r0 - 24, "Micro", size=size, c="text", bold=True)
    one.path(wave(mic[0] - reach / 2 + (10 if up else 0), mic[1] + r0 + 110, reach * 0.8, 9, 3), c=BLUE, w=5)
    one.text(mic[0], mic[1] + r0 + 170, volts(small), size=size + 4, c=BLUE, bold=True)
    says = [f"a microphone: a voice makes a tiny signal in it, {volts(small)}"]
    if upto > 1:
        two = D.layer()
        two.line(mic[0] + r0, mic[1], tap[0] - box / 2, tap[1], c=BLUE, w=5)
        two.rect(tap[0] - pipe / 2, bat[1] + 40, pipe, tap[1] - bat[1] - 40, fill="card", c="ink", sw=4, rx=0)
        two.rect(tap[0], tap[1] - pipe / 2, out[0] - tap[0] - 60, pipe, fill="card", c="ink", sw=4, rx=0)
        two.rect(bat[0] - 80, bat[1] - 45, 160, 90, fill=GREEN, c="ink", sw=4, rx=8)
        two.rect(bat[0] + 80, bat[1] - 18, 14, 36, fill="ink", c="ink", sw=0, rx=2)
        two.text(bat[0], bat[1] + 12, f"{fr(supply, 3)} V", size=size, c="#FFFFFF", bold=True)
        two.text(bat[0] - 100, bat[1] + 12, "Pile", size=size, c="text", anchor="end", bold=True)
        two.rect(tap[0] - box / 2, tap[1] - box / 2, box, box, fill="card", c=ORANGE, sw=7, rx=14)
        two.text(tap[0], tap[1] + box / 2 + 44, "Transistor", size=size, c=ORANGE, bold=True)
        s = 0.62 if up else 1
        two.rect(out[0] - 60 * s, out[1] - 45 * s, 45 * s, 90 * s, fill="card", c="ink", sw=5, rx=4)
        two.poly([(out[0] - 15 * s, out[1] - 45 * s), (out[0] + 55 * s, out[1] - 100 * s), (out[0] + 55 * s, out[1] + 100 * s), (out[0] - 15 * s, out[1] + 45 * s)], fill="card", op=1, c="ink", w=5)
        two.text(out[0], out[1] - 100 * s - 26, "Haut-parleur" if not up else "Enceinte", size=size, c="text", bold=True)
        two.rect(tap[0] - box * 0.34, tap[1] - 9, box * 0.68, 18, fill=RED, c="ink", sw=3, rx=3)
        says.append(f"a battery of {fr(supply, 3)} volts, a loudspeaker, and between them the transistor, closed like a tap: the battery's current does not pass")
    if upto > 2:
        three, span = D.layer(), 1.6
        three.rect(tap[0] - box / 2 + 5, tap[1] - box / 2 + 5, box - 10, box - 10, fill="card", c=None, sw=0, rx=10)
        three.path([(tap[0], tap[1] - box / 2), (tap[0], tap[1]), (tap[0] + box / 2, tap[1])], c=CYAN, w=pipe * 0.5, draw=False, op=0.35)
        slide = [box * 0.13 * abs(math.sin(math.pi * k / 16)) for k in range(17)]
        three.anim("rect", {"x": [tap[0] - box * 0.34 - v for v in slide]}, span, loop=True, delay=0, y=tap[1] - 9, w=box * 0.34, h=18, rx=3, fill=RED, c="ink", sw=3)
        three.anim("rect", {"x": [tap[0] + v for v in slide]}, span, loop=True, delay=0, y=tap[1] - 9, w=box * 0.34, h=18, rx=3, fill=RED, c="ink", sw=3)
        down, along = tap[1] - bat[1] - 50, out[0] - 60 - tap[0]
        for j in range(7):                     # the battery's current, by puffs
            place = []
            for k in range(33):
                d = (down + along) * ((k / 32 + j / 7) % 1)
                place.append((tap[0], bat[1] + 50 + d) if d < down else (tap[0] + d - down, tap[1]))
            seen = [0 if abs(((k / 32 + j / 7) % 1) - 0.5) > 0.455 else 1 for k in range(33)]      # gone while it comes back to the battery
            three.anim("circle", {"cx": [p[0] for p in place], "cy": [p[1] for p in place], "opacity": seen}, 2 * span, loop=True, delay=0, r=pipe * 0.22, fill=CYAN, c=None, w=0)
        three.text(tap[0] + box / 2 + 20, bat[1] + (90 if not up else 60), "gros courant" if not up else "courant", size=size, c=CYAN, anchor="start", bold=True)
        says.append("the tiny signal opens and closes the transistor in its own rhythm: the big current of the battery passes to the loudspeaker in the same rhythm")
    if upto > 3:
        four, y = D.layer(), out[1] + (150 if up else 190)
        four.path(wave(out[0] - reach * 0.62, y, reach * (0.95 if up else 1.2), 52 if up else 72, 3), c=RED, w=7)
        four.text(out[0] - (20 if up else 0), y + (100 if up else 126), f"× {fr(gain, 3)} = {volts(small * gain)}", size=size + 6, c=RED, bold=True)
        says.append(f"the loudspeaker gets the same wave, {fr(gain, 3)} times bigger: {volts(small * gain)}; its energy comes from the battery")
    return D.out(out=small * gain, says=says)


# ---- SMOOTHING: the bumps of the mains once rectified, a capacitor filling the hollows
def smooth_problem(state):
    if not between(state.get("voltage", 12), 3, 400) or not between(state.get("load", 100), 10, 10_000):
        return 'SMOOTHING "voltage": the top of the bumps, 3 to 400 (V; the mains: 325), "load": what the lamp is worth, 10 to 10000 (ohms)'
    c = state.get("c", [100, 1000])
    if not (isinstance(c, list) and len(c) <= 2 and all(between(v, 10, 10_000) for v in c) and c == sorted(set(c))):
        return 'SMOOTHING "c": [] (no capacitor yet), 1 or 2 capacitors in microfarads (µF), 10 to 10000, the small one first (e.g. [100, 1000])'
    return None


BUMP = 0.01                    # seconds: the mains at 50 Hz, both halves turned the same way


def smoothed(u, farad, load, bumps=4, per=60):
    """[volts] over the bumps, the capacitor already going: it follows a bump up, then gives back until the next one."""
    out, v = [], u
    for n in range((bumps + 2) * per + 1):
        t = n * BUMP / per
        v = max(u * abs(math.sin(math.pi * t / BUMP)), v * math.exp(-BUMP / per / (load * farad)) if farad else 0)
        out.append(v)
    return out[2 * per:]


def smooth_draw(state, width, height):
    u, load, caps = state.get("voltage", 12), state.get("load", 100), state.get("c", [100, 1000])
    D, up = Drawing(width, height), tall(width, height)
    rows = len(caps) + 1
    row, x0, x1, lamp = height / rows, 60 if up else 230, width - (170 if up else 450), width - (90 if up else 360)
    curves = [smoothed(u, c * 1e-6, load) for c in (0, *caps)]
    lows, says = [], []
    for k, curve in enumerate(curves):
        top, low = k * row + (70 if up else 46), (k + 1) * row - 34
        X, Y = lambda n: x0 + (x1 - x0) * n / (len(curve) - 1), lambda v: low - (low - top) * v / u      # noqa: B023, E731
        layer, name = D.layer(), "La tension" if not k else fr(caps[k - 1], 4, "µF")       # as the voice says it, never « 1 mF »
        layer.line(x0, low, x1 + 10, low, c="ink", w=3)
        if up:
            layer.text(x0, top - 26, name, size=30, anchor="start", bold=True)
        else:
            for j, part in enumerate(name.split() if not k else [name]):
                layer.text(x0 - 24 if not k else 110, (top + low) / 2 + (12 + 34 * (j - 0.5) if not k else 66), part, size=28 if not k else 34, anchor="end" if not k else "middle", bold=True)
        if k:                                  # the capacitor itself: « voici un condensateur » over a curve alone was refused, three times (2026-12-25)
            cx, cy, arm = (x0 + 250, top - 36, 22) if up else (110, (top + low) / 2 - 14, 44)
            layer.line(cx, cy - arm, cx, cy - 8, c="ink", w=4)
            layer.line(cx, cy + 8, cx, cy + arm, c="ink", w=4)
            for side in (-8, 8):
                layer.line(cx - arm * 0.9, cy + side, cx + arm * 0.9, cy + side, c=GREEN, w=7)
            layer.text(cx + 40 if up else cx, cy + 10 if up else cy - arm - 12, "Condensateur", size=24, c=GREEN, anchor="start" if up else "middle", bold=True)
            layer.path([(X(n), Y(v)) for n, v in enumerate(curves[0])], c="muted", w=2, dash=True, draw=False)
            spare = [(X(n), Y(v)) for n, v in enumerate(curve)] + [(X(n), Y(v)) for n, v in reversed(list(enumerate(curves[0])))]
            layer.poly(spare, fill=GREEN, op=0.3)
        layer.path([(X(n), Y(v)) for n, v in enumerate(curve)], c=GREEN if k else BLUE, w=6)
        lows.append(max(0.0, round(min(curve), 2)))
        wide, mid = 26 if up else 38, (top + low) / 2           # a bulb, its cap below, its name: a plain disc was never seen as a lamp (2026-12-25)
        layer.rect(lamp - wide * 0.42, mid + wide - 4, wide * 0.84, wide * 0.6, fill="#94A3B8", c="ink", sw=3, rx=4)
        if not k:                              # once: the halos of the others need the room
            layer.text(lamp, mid - wide - (16 if up else 24), "Lampe", size=24 if up else 28, bold=True)
        if k:
            glow(layer, lamp, (top + low) / 2, lows[-1] / u, radius=26 if up else 38)
        else:                                  # off and on, over and over: the lamp flickers
            layer.circle(lamp, (top + low) / 2, 26 if up else 38, fill="card", c="ink", w=3)
            layer.anim("circle", {"opacity": [1, 0.6, 0, 0.6, 1]}, 0.5, loop=True, cx=lamp, cy=(top + low) / 2, r=26 if up else 38, fill=ORANGE)
        layer.text(lamp + (0 if up else 96), (top + low) / 2 + (78 if up else 14), f"{fr(lows[-1], 2)} à {fr(u, 3, 'V')}", size=24 if up else 36, c="text", anchor="middle" if up else "start", bold=True)
        says.append(f"no capacitor: the voltage goes in bumps, from 0 to {fr(u, 3)} volts, a hollow each time: the lamp flickers" if not k else
                    f"a capacitor of {fr(caps[k - 1], 4)} microfarads, drawn on its row: it fills at each bump and gives back in the hollow (in green): the voltage stays between {fr(lows[-1], 2)} and {fr(u, 3)} volts"
                    + (", the bigger the flatter" if k > 1 else ""))
    return D.out(lows=[round(v, 2) for v in lows], says=says)


# ---- PWM_LIGHT: a signal on part of the time, its mean voltage, the lamp
def pwm_problem(state):
    if not between(state.get("voltage", 5), 1, 48) or values_list(state, "duty", [20, 50, 90], 0, 100, least=1) is None:
        return 'PWM_LIGHT "voltage": 1 to 48 (V), "duty": a list of 1 to 3 shares of the time on, in % (e.g. [20, 50, 90])'
    return None


def pwm_draw(state, width, height):
    u, duty = state.get("voltage", 5), state.get("duty", [20, 50, 90])
    D = Drawing(width, height)
    up = tall(width, height)
    row, (x0, x1), lamp = height / len(duty), ((104, 420) if up else (200, 1180)), width - (40 if up else 150)
    for k, d in enumerate(duty):
        top, low = k * row + 46, (k + 1) * row - 52
        layer, step, points = D.layer(), (x1 - x0) / 5, []
        for n in range(5):
            x = x0 + n * step
            points += [(x, low), (x, top), (x + step * d / 100, top), (x + step * d / 100, low), (x + step, low)]
            layer.rect(x, top, step * d / 100, low - top, fill=BLUE, c=None, sw=0, rx=0, op=0.22)
        layer.path(points if 0 < d < 100 else [(x0, top if d else low), (x1, top if d else low)], c=BLUE, w=5)
        layer.text(x0 - (14 if up else 26), (top + low) / 2 + 14, f"{fr(d)} %", size=34 if up else 42, anchor="end", bold=True)
        mean = D.layer()
        y = low - (low - top) * d / 100
        mean.line(x0, y, x1 + (14 if up else 30), y, c=ORANGE, w=5, dash=True)
        mean.text(x1 + (22 if up else 46), y + 12, fr(u * d / 100, 3, "V"), size=34 if up else 38, c=ORANGE, anchor="start", bold=True)
        glow(mean, lamp, (top + low) / 2, d / 100, radius=26 if up else 42)
    return D.out()


# ---- AMPLIFIER: a small sine, the same one times the gain, cut at the supply
def amp_problem(state):
    if not between(state.get("gain", 10), 1, 1000) or not between(state.get("supply", 12), 1, 50):
        return 'AMPLIFIER "gain": 1 to 1000, "supply": 1 to 50 (V: the output stays between −supply and +supply)'
    if not between(state.get("input", 0.5), 0.001, 20) or state.get("input", 0.5) * state.get("gain", 10) > 4 * state.get("supply", 12):
        return 'AMPLIFIER "input": the input\'s peak in volts, 0.001 to 20 (gain × input at most 4 times the supply)'
    return None


def amp_tall(state, width, height):
    """The phone: the input above, the amplifier, the output below, to one scale."""
    gain, vin, supply = state.get("gain", 10), state.get("input", 0.5), state.get("supply", 12)
    peak, top = gain * vin, max(supply, gain * vin) * 1.12
    volts = lambda v: fr(v, 3, "V") if v >= 1 else fr(v * 1000, 3, "mV")
    D, scale = Drawing(width, height), 170 / top           # px per volt, the same for both
    wave = lambda y, a, cut=1e9: [(100 + 400 * k / 120, y - scale * max(-cut, min(cut, a * math.sin(math.pi * k / 30)))) for k in range(121)]
    high = min(vin * scale, 60)
    first = D.layer()
    first.line(100, 70, 510, 70, c="muted", w=2)
    first.path(wave(70, vin), c=BLUE, w=6)
    first.text(522, 82, volts(vin), size=36, c=BLUE, anchor="start", bold=True)
    box = D.layer()
    box.poly([(230, 160), (370, 160), (300, 262)], fill="card", op=1, c="ink", w=5)
    box.text(300, 200, f"× {fr(gain)}", size=32, bold=True)
    box.line(300, 78 + high, 300, 154, c="ink", w=4, arrow=True)
    out = D.layer()
    out.line(100, 486, 510, 486, c="muted", w=2)
    if peak > supply:
        out.path(wave(486, peak), c="muted", w=3, dash=True, draw=False)
    out.path(wave(486, peak, supply), c=ORANGE, w=7)
    out.text(522, 498, volts(min(peak, supply)), size=36, c=ORANGE, anchor="start", bold=True)
    rails = D.layer()
    for sign in (1, -1):
        rails.line(100, 486 - sign * supply * scale, 510, 486 - sign * supply * scale, c=RED, w=4, dash=True)
        rails.text(90, 486 - sign * supply * scale + 10, f"{'+' if sign > 0 else '−'}{fr(supply)} V", size=26, c=RED, anchor="end", bold=True)
    return D.out(clipped=peak > supply)


def amp_draw(state, width, height):
    if tall(width, height):
        return amp_tall(state, width, height)
    gain, vin, supply = state.get("gain", 10), state.get("input", 0.5), state.get("supply", 12)
    peak, top = gain * vin, max(supply, gain * vin) * 1.12
    volts = lambda v: fr(v, 3, "V") if v >= 1 else fr(v * 1000, 3, "mV")
    D = Drawing(width, height)
    left, right = Plot((60, 60, 560, 700), (0, 2), (-top, top)), Plot((960, 60, 1560, 700), (0, 2), (-top, top))
    curve = lambda plot, a, cut=None: [(plot.X(k / 60), plot.Y(max(-(cut or 1e9), min(cut or 1e9, a * math.sin(math.pi * k / 60 * 2)))))
                                       for k in range(121)]
    first = D.layer()
    first.line(60, left.Y(0), 580, left.Y(0), c="muted", w=2)
    first.path(curve(left, vin), c=BLUE, w=6)
    first.text(310, left.Y(vin) - 26, volts(vin), size=42, c=BLUE, bold=True)
    box = D.layer()
    box.poly([(660, 230), (660, 530), (880, 380)], fill="card", op=1, c="ink", w=5)
    box.text(734, 396, f"× {fr(gain)}", size=44, bold=True)
    box.line(590, 380, 650, 380, c="ink", w=4, arrow=True)
    box.line(886, 380, 946, 380, c="ink", w=4, arrow=True)
    out = D.layer()
    out.line(960, right.Y(0), 1580, right.Y(0), c="muted", w=2)
    clipped = peak > supply
    if clipped:
        out.path(curve(right, peak), c="muted", w=3, dash=True, draw=False)
    out.path(curve(right, peak, supply), c=ORANGE, w=7)
    out.text(1590, right.Y(min(peak, supply)) + 14, volts(min(peak, supply)), size=42, c=ORANGE, anchor="start", bold=True)
    rails = D.layer()
    for sign in (1, -1):
        rails.line(960, right.Y(sign * supply), 1580, right.Y(sign * supply), c=RED, w=4, dash=True)
    rails.text(950, right.Y(supply) + 10, f"+{fr(supply)} V", size=30, c=RED, anchor="end", bold=True)
    rails.text(950, right.Y(-supply) + 10, f"−{fr(supply)} V", size=30, c=RED, anchor="end", bold=True)
    return D.out(clipped=clipped)


# ---- CHIP_ZOOM: a chip, what is inside (a crowd of tiny switches at work)
def zoom_problem(state):
    n = state.get("switches", 96)
    return None if n in (24, 54, 96) else 'CHIP_ZOOM "switches": how many are drawn in the zoom, 24, 54 or 96 (a real chip has billions)'


def zoom_draw(state, width, height):
    """1 the chip, large and closed, 2 the zoom on its switches, at work. No lamp here: open then closed is TRANSISTOR_SWITCH's, shown once (the
    user, 2026-12-23: « on a répété interrupteur tellement de fois avec le même schéma »)."""
    n, up = state.get("switches", 96), tall(width, height)
    D = Drawing(width, height)
    rows = {24: 4, 54: 6, 96: 8}[n]
    columns = n // rows

    def chip(layer, cx, cy, size, closed):
        for k in range(6):
            at = (k - 2.5) * size / 7
            layer.line(cx - size * 0.66, cy + at, cx + size * 0.66, cy + at, c="muted", w=max(6, size / 34))
            layer.line(cx + at, cy - size * 0.66, cx + at, cy + size * 0.66, c="muted", w=max(6, size / 34))
        layer.rect(cx - size / 2, cy - size / 2, size, size, fill="card", c=BLUE, sw=6, rx=size * 0.08)
        inner = size * (0.68 if closed else 0.4)
        layer.rect(cx - inner / 2, cy - inner / 2, inner, inner, fill="muted" if closed else BLUE, c="ink" if closed else None, sw=3 if closed else 0,
                   rx=size * 0.05, op=0.4 if closed else 0.55)
        if closed:                      # what is in it? The question beats: the closed chip stood still for 13 s (the real part 1, 2026-12-23)
            layer.text(cx, cy + size * 0.15, "?", size=size * 0.42, c=ORANGE, bold=True).update(blink=[2.2, 0, 0.6])

    big = min(width, height) * (0.72 if up else 0.74)
    chip(D.layer(fade_after=1, hide=True), width / 2, height / 2, big, True)
    cx, cy, size = (width / 2, 90, 125) if up else (170, height / 2, 230)
    gx, gy, gw, gh = (10, 230, width - 20, height - 240) if up else (430, 20, width - 450, height - 40)
    inside = D.layer()
    chip(inside, cx, cy, size, False)
    corner = size * 0.2
    for a, b in ((((cx - corner, cy + corner), (gx, gy)), ((cx + corner, cy + corner), (gx + gw, gy))) if up else
                 (((cx + corner, cy - corner), (gx, gy)), ((cx + corner, cy + corner), (gx, gy + gh)))):
        inside.line(*a, *b, c=BLUE, w=3, dash=True)
    inside.rect(gx, gy, gw, gh, fill="card", c=BLUE, sw=4, rx=18)
    if up:                              # fewer and larger on a phone
        columns, rows = {24: (4, 6), 54: (6, 9), 96: (8, 12)}[n]
    sx, sy = gw / columns, gh / rows
    for k in range(n):
        x, y, on = gx + (k % columns + 0.5) * sx, gy + (k // columns + 0.6) * sy, (k * 7 + k // columns * 3) % 5 < 2
        half = sx * 0.34
        # at work: two in five open and close without end, each in its own time (still for 7 s in part 1, 2026-12-22)
        period, phase = 1.6 + (k * 5 % 7) * 0.3, (k * 11 % 13) * 0.31
        works = (k * 3 + k // columns) % 5 < 2
        for closed in ((False, True) if works else (on,)):
            c, share = GREEN if closed else "muted", {"blink": [period, phase + (period / 2 if closed else 0), 0.55]} if works else {}
            inside.line(x - half, y, x + half * (1 if closed else 0.75), y if closed else y - min(half * 0.9, sy * 0.45), c=c, w=4 if up else 7).update(share)
            for side in (-half, half):
                inside.circle(x + side, y, 4 if up else 6, fill=c, c=None, w=0).update(share)
    return D.out()


# ---- BIT_VALUES: a number made with cases worth 1, 2, 4, 8...
def values_problem(state):
    n, bits = state.get("number"), state.get("bits", 4)
    if bits not in (2, 3, 4, 5, 6, 8) or not isinstance(n, int) or isinstance(n, bool) or not 0 <= n < 2 ** bits:       # 0: every case off (asked by four writers, 2026-12-23)
        return 'BIT_VALUES "number": a whole number from 0, that fits in "bits" cases (2, 3, 4, 5, 6 or 8): 4 cases go up to 15'
    if state.get("worths") not in (None, "left", "right"):
        return 'BIT_VALUES "worths": "left" or "right" (set by the program, when the voice names what each case is worth)'
    return None


def values_draw(state, width, height):
    """The cases first, all off, each with what it is worth; the ones needed light up one by one, the sum growing."""
    number_, n, up = state["number"], state.get("bits", 4), tall(width, height)
    D = Drawing(width, height)
    pitch = min(230, (width - 20) / n)
    side, x0, top = pitch * 0.82, (width - n * pitch) / 2, 150 if up else 130
    middle = lambda k: x0 + (k + 0.5) * pitch
    base = D.layer()
    for k in range(n):
        base.rect(middle(k) - side / 2, top, side, side, fill="card", c="border", sw=4, rx=16)
        base.text(middle(k), top + side * 0.68, "0", size=side * 0.5, c="muted", bold=True)["halo"] = False
    # what each case is worth: there from the start, or one at a time as the voice names them (timing.py)
    named = state.get("worths")
    for k in range(n) if named != "right" else range(n - 1, -1, -1):
        (D.layer() if named else base).text(middle(k), top - 28, 2 ** (n - 1 - k), size=min(60, pitch * 0.4), bold=True)
    lit = [k for k in range(n) if number_ >> (n - 1 - k) & 1]
    line = min(height - 60, top + side + (170 if up else 200))
    for i, k in enumerate(lit):
        layer = D.layer()
        layer.rect(middle(k) - side / 2, top, side, side, fill=GREEN, c=GREEN, sw=4, rx=16)
        layer.text(middle(k), top + side * 0.68, "1", size=side * 0.5, c="#FFFFFF", bold=True)
        gap = min(190, width / (len(lit) + 0.6))
        x = width / 2 + (i - (len(lit) - 1) / 2) * gap
        layer.text(x, line, 2 ** (n - 1 - k), size=min(80, gap * 0.5), c=GREEN, bold=True)
        if i:
            layer.text(x - gap / 2, line, "+", size=min(60, gap * 0.36), c="muted", bold=True)
    end = D.layer()
    end.text(width / 2, line + (110 if up else 120), f"= {number_}", size=96, c=ORANGE, bold=True)
    return D.out(result=sum(2 ** (n - 1 - k) for k in lit))


# ---- POWER_CUT: a file on the disk, its copy in memory, one sign in the processor; then the power goes
def cut_problem(state):
    text = state.get("text")
    if not isinstance(text, str) or not 2 <= len(text) <= 4 or not all(33 <= ord(c) < 127 for c in text):
        return 'POWER_CUT "text": 2 to 4 letters, digits or signs without accent nor space, what the file holds (e.g. "2+3")'
    return None


def cut_draw(state, width, height):
    text, up = state["text"], tall(width, height)
    D = Drawing(width, height)
    places = [("disque", len(text)), ("mémoire", len(text)), ("processeur", 1)]
    box = (lambda i: (190, i * 200, 450, 160)) if up else (lambda i: (30 + i * 570, 130, 500, 440))
    pitch = 104 if up else min(112, 440 / len(text))

    def cells(layer, i, n, on):
        x, y, w, h = box(i)
        side = min(88, pitch - 14)
        start = x + (w - n * pitch) / 2
        for k in range(n):
            cx, cy = start + (k + 0.5) * pitch, y + h / 2
            layer.rect(cx - side / 2, cy - side / 2, side, side, fill=GREEN if on else "card", c=GREEN if on else "border", sw=3, rx=10)
            if on:
                # the sign itself, never its code: 50, 43, 51 lost the user (part 1, 2026-12-22); TEXT_BITS is what explains the codes
                layer.text(cx, cy + 18, text[k], size=52, c="#FFFFFF", bold=True)

    frame = D.layer()
    for i, (name, n) in enumerate(places):
        x, y, w, h = box(i)
        frame.rect(x, y, w, h, fill="card", c="border", sw=3, rx=18)
        if up:
            frame.text(176, y + h / 2 + 10, name, size=30, anchor="end", bold=True)
        else:
            frame.text(x + w / 2, 96, name, size=40, bold=True)
        if i:
            cells(frame, i, n, False)
    cells(frame, 0, len(text), True)
    for i in (1, 2):
        copy = D.layer(fade_after=3, hide=True)
        x, y, w, h = box(i)
        if up:
            copy.line(x + w / 2, y - 36, x + w / 2, y - 6, c=GREEN, w=6, arrow=True)
        else:
            copy.line(x - 64, y + h / 2, x - 8, y + h / 2, c=GREEN, w=6, arrow=True)
        cells(copy, i, places[i][1], True)
    cut = D.layer()
    for i in (1, 2):
        x, y, w, h = box(i)
        cut.rect(x, y, w, h, fill=RED, c=RED, sw=5, rx=18, op=0.16)
    cut.text(width / 2, 650 if up else 690, "0 V : courant coupé", size=36 if up else 46, c=RED, bold=True)
    kept = D.layer()
    x, y, w, h = box(0)
    kept.rect(x - 6, y - 6, w + 12, h + 12, fill=GREEN, c=GREEN, sw=7, rx=22, op=0.2)
    return D.out()


# ---- TRANSISTOR_SWITCH: one transistor, the switch that a voltage moves
def switch_problem(state):
    return None if state in ({}, {"by": "hand"}) else 'TRANSISTOR_SWITCH takes {} (a transistor, its command goes from 0 V to 5 V) or {"by": "hand"} (an ordinary switch)'


def switch_draw(state, width, height):
    """1 the circuit, its switch open, and its command, 2 0 V on the command: blocked, lamp off, 3 5 V: the current goes through, lamp lit."""
    up, hand = tall(width, height), state.get("by") == "hand"
    D = Drawing(width, height)
    y, x0, x1, half, foot, size = (190, 70, 510, 80, 480, 34) if up else (190, 330, 1290, 130, 520, 46)
    radius = 46 if up else 64
    lamp, middle = x1 + (50 if up else 70), (x0 + x1) / 2

    def circuit(layer, on):
        """The whole of it, from its supply back to the ground, drawn open (steps 1 and 2) then closed: the transistor's box was empty for 4 s, the
        lamp a circle without a name, and nothing brought the current back (2026-12-23)."""
        c = GREEN if on else "muted"
        layer.text(x0 - 14, y + 14, "5 V", size=size, anchor="end", bold=True)
        layer.line(x0, y, middle - half, y, c=GREEN, w=9)
        layer.rect(middle - half - 34, y - 130, 2 * half + 68, 190, fill="none", c=BLUE, sw=4, rx=20)
        layer.line(middle + half, y, x1, y, c=c, w=9)
        layer.line(middle - half, y, middle + half * (1 if on else 0.75), y if on else y - 100, c=c, w=14)
        for side in (-half, half):
            layer.circle(middle + side, y, 13, fill=GREEN if on or side < 0 else "muted", c=None, w=0)
        layer.text(middle, y - 150, "l'interrupteur" if hand else "le transistor", size=size, c=BLUE, bold=True)
        layer.line(middle, y + 64, middle, foot - 54, c="muted", w=6, dash=True)
        layer.text(middle - (106 if up else 120), foot + 14, "la main" if hand else "commande", size=size, c="muted", anchor="end", bold=True)
        low = y + radius + (90 if up else 110)
        layer.line(lamp, y + radius, lamp, low, c=c, w=9)
        for k in range(3):                    # the ground
            layer.line(lamp - 36 + 12 * k, low + 15 * k, lamp + 36 - 12 * k, low + 15 * k, c=c, w=7)
        if on:
            layer.path([(x0, y), (x1, y)], c=ORANGE, w=5, flow=1, draw=False)
            layer.path([(lamp, y + radius), (lamp, low)], c=ORANGE, w=5, flow=1, draw=False)
        glow(layer, lamp, y, 1 if on else 0, radius=radius)
        d = radius * 0.7
        layer.line(lamp - d, y - d, lamp + d, y + d, c="ink", w=4)
        layer.line(lamp - d, y + d, lamp + d, y - d, c="ink", w=4)
        layer.text(lamp, y - (150 if up else 180), "la lampe", size=size - (6 if up else 0), c=ORANGE if on else "muted", bold=True)

    circuit(D.layer(fade_after=2, hide=True), False)
    for on in (False, True):
        layer = D.layer(fade_after=None if on else 2, hide=not on)
        if on:
            circuit(layer, True)
        c = GREEN if on else "muted"
        layer.rect(middle - 90, foot - 48, 180, 96, fill="card", c=c, sw=6, rx=18)
        layer.text(middle, foot + (14 if hand else 20), ("fermé" if on else "ouvert") if hand else "5 V" if on else "0 V", size=42 if hand else 56, c=c, bold=True)
        layer.text(width / 2, foot + (130 if up else 150), "le courant passe" if on else "le courant est bloqué", size=size + 8, c=c, bold=True)
    return D.out()


# ---- HAIR_SCALE: how small a transistor is, beside a hair
HAIR_ACROSS = 1500          # a hair about 80 µm wide, transistors about 51 nm apart (gate pitch of the "5 nm" process): 80 000 / 51


def hair_problem(state):
    return None if state == {} else "HAIR_SCALE takes {} (a hair, then the transistors that fit across it)"


def hair_draw(state, width, height):
    """1 a hair, seen very large, 2 its width enlarged: transistors, 3 how many fit side by side: more than 1 000."""
    up = tall(width, height)
    D = Drawing(width, height)
    hx, hw, size = (110, 90, 34) if up else (230, 150, 46)
    top, bottom = (40, height - 60) if up else (20, height - 70)

    def one_hair(layer, x, w, high, low, name):
        layer.rect(x - w / 2, high, w, low - high, fill=ORANGE, c=ORANGE, sw=5, rx=min(w * 0.3, 45), op=0.55)
        for k in range(7):          # the scales of a hair
            y = high + (k + 0.6) * (low - high) / 7.6
            layer.path([(x - w / 2, y), (x, y + min(w * 0.17, 44)), (x + w / 2, y)], c="muted", w=4)
        layer.text(x, low + 50, "un cheveu", size=name, c=ORANGE, bold=True)

    # alone, it fills the middle: a thin bar at the left and nothing else for 8 s (2026-12-23)
    one_hair(D.layer(fade_after=1, hide=True), width / 2, 250 if up else 420, top, bottom, size)
    gx, gw = (230, width - 250) if up else (520, width - 580)
    gy, gh, cy = (170, 150, 245) if up else (210, 190, 305)
    zoom = D.layer()
    one_hair(zoom, hx, hw, top, bottom, size)
    zoom.line(hx - hw / 2, cy, hx + hw / 2, cy, c=BLUE, w=8)
    zoom.line(hx + hw / 2, cy - 6, gx, gy, c=BLUE, w=3, dash=True)
    zoom.line(hx + hw / 2, cy + 6, gx, gy + gh, c=BLUE, w=3, dash=True)
    zoom.rect(gx, gy, gw, gh, fill="card", c=BLUE, sw=4, rx=18)
    n = 9 if up else 20
    step = gw / (n + 2.2)
    for k in range(n):          # drawn as a transistor is on the chip: a gate over a strip, not the switch once more
        x = gx + (k + 0.9) * step
        zoom.rect(x, gy + gh * 0.55, step * 0.72, gh * 0.16, fill=BLUE, c=None, sw=0, rx=3, op=0.7)
        zoom.rect(x + step * 0.24, gy + gh * 0.25, step * 0.24, gh * 0.28, fill=GREEN, c=None, sw=0, rx=3)
    zoom.text(gx + gw - step * 0.95, gy + gh * 0.62, "…", size=size, c="muted", bold=True)
    zoom.text(gx + gw / 2, gy + gh + size * 1.5, "des transistors", size=28 if up else size, c=BLUE, bold=True)
    many = D.layer()
    many.text(gx + gw / 2, gy - (50 if up else 60), "plus de 1 000 côte à côte", size=29 if up else 66, c=GREEN, bold=True)
    return D.out()


PIECES = {
    "TRANSISTOR_TAP": Piece(SIZE, tap_problem, tap_draw,
                            '{"step": n} the first n layers: 1 a microphone and its tiny signal, 2 a battery, a loudspeaker and between them the transistor, closed like a tap, 3 the tiny signal opens and closes it: '
                            'the battery\'s big current passes in the same rhythm, 4 the same wave, bigger, at the loudspeaker; initial_state {"input": 0.01 (V), "gain": 100, "supply": 9 (V, the battery), '
                            '"upto": 4 (1 to 4: the steps wanted)}', TALL),
    "HAIR_SCALE": Piece(SIZE, hair_problem, hair_draw,
                        '{"step": n}: 1 a hair, seen very large, 2 its width enlarged: transistors, 3 « plus de 1 000 côte à côte »: '
                        'how small a transistor is (recent chips); initial_state {}', TALL),
    "TRANSISTOR_SWITCH": Piece(SIZE, switch_problem, switch_draw,
                               '{"step": n}: 1 one transistor, open, between a 5 V supply and a lamp, its command below, 2 the command at 0 V: the current is '
                               'blocked, the lamp off, 3 the command at 5 V: the current goes through, the lamp lights; with {"by": "hand"}, the same picture with an ordinary switch « ouvert » then « fermé » by '
                               '« la main », INSTEAD of the transistor when the video is not about it, never both; initial_state {} or {"by": "hand"}', TALL),
    "CHIP_ZOOM": Piece(SIZE, zoom_problem, zoom_draw,
                       '{"step": n}: 1 the chip, large and closed, a « ? » on it, 2 the zoom: what is inside, rows of tiny switches that open and close; initial_state {"switches": 96} (24, 54 or 96 drawn; '
                       'a real chip has millions or billions of them)', TALL),
    "BIT_VALUES": Piece(SIZE, values_problem, values_draw,
                        '{"step": n}: 1 the cases, all at 0, each with what it is worth (8, 4, 2, 1), then each case needed goes to 1 in turn, '
                        'left to right, and its worth is added, last the total; initial_state {"number": 5, "bits": 4} (bits: 2, 3, 4, 5, 6 or 8 cases)', TALL),
    "POWER_CUT": Piece(SIZE, cut_problem, cut_draw,
                       '{"step": n}: 1 a file on the disk (its signs), the memory and the processor empty, 2 the file copied '
                       'to the memory, 3 one sign taken by the processor, 4 the power is cut: memory and processor are empty, 5 the disk '
                       'still holds the file; initial_state {"text": "2+3"} (2 to 4 signs without accent nor space)', TALL),
    "TEXT_BITS": Piece(SIZE, text_problem, text_draw,
                       '{"step": n} the layers in turn: 1 the word\'s letters, 2 each letter\'s number, then one row of bits per '
                       'letter, then the first letter as voltages on the wire (0 V, 5 V); initial_state {"text": "Salut"} (1 to '
                       '6 signs without accent nor space)', TALL),
    "CODE_RUN": Piece(SIZE, code_problem, code_draw,
                      '{"step": n} the first n layers. Four pictures, in this order: kind "translate": 1 the line typed, c = 2 + 3, 2 another program translates it: order 1, put 2 in drawer 1, 3 order 2, put 3 in drawer 2, '
                      '4 order 3, add both, the result in drawer 1; kind "board": what an order is made of, before any 0 and 1: 1 what to do, 2 which drawer, 3 which number, 4 order 3: two drawers, no number; '
                      'kind "bits": 1 the three orders and the real 16 bits of order 1 (an Arduino Uno\'s processor), 2 its groups in the same colours, 3 order 2, 4 order 3, what to do then the two drawers: the machine code '
                      '(never read the drawer\'s cases as a number: this processor has 32 drawers, « tiroir 1 » is only its name here); '
                      'kind "run": 1 two empty drawers, 2 to 4 each order done, the drawers changing (the 5 replaces the 2), 5 « c vaut 5 »; '
                      'initial_state {"kind": "translate", "a": 2, "b": 3, "op": "+" | "-" | "&" | "|"} (0 to 255, the result too), the same values in the whole video; the voice says « tiroir » for these places, never « case »: a case holds a 0 or a 1', TALL),
    "GATE_SWITCHES": Piece(SIZE, gate_problem, gate_draw,
                           '{"step": n} one more of the four cases (A, B = 00, 01, 10, 11): the two switches open or closed, the '
                           'lamp lit or not; initial_state {"gate": "and" (in series) | "or" (side by side)}', TALL),
    "BINARY_ADD": Piece(SIZE, add_problem, add_draw,
                        '{"step": n}: 1 the two numbers in base 2, then one column at a time from the right with its carry, '
                        'last the result in base 10; initial_state {"a": 6, "b": 7} (their sum 1 to 255)', TALL),
    "CLOCK_RACE": Piece(SIZE, race_problem, race_draw,
                        '{"step": n}: 1 the ticks of both processors, 2 to 6 the race: what BOTH have finished at five '
                        'moments of the same time, 7 the counts; initial_state {"chips": [{"mhz": 400, "per_tick": 4}, {"mhz": 1000, '
                        '"per_tick": 1}]} (per_tick: instructions finished at each tick, 0.25 to 8; 0.33: one in three ticks; also: several cores); '
                        'what is compared is how many each finishes in the same time', TALL),
    "LED_RESISTOR": Piece(SIZE, led_problem, led_draw,
                          '{"step": n} for each resistor in turn: its circuit, then the current and the light (over 30 mA the LED '
                          'burns out); initial_state {"voltage": 5, "led": 2, "resistors": [47, 220, 1000]} (ohms, 2 or 3)', TALL),
    "LAMPS": Piece(SIZE, lamps_problem, lamps_draw,
                   '{"step": n}: 1 the series circuit, 2 it is lit (volts on each lamp, current of the supply), 3 the parallel '
                   'one, 4 it is lit; initial_state {"voltage": 12, "ohms": 24, "count": 2 | 3}', TALL),
    "VOLTAGE_DIVIDER": Piece(SIZE, divider_problem, divider_draw,
                             '{"step": n} for each lower resistor in turn: the two resistors, then how the voltage splits and '
                             'the output read; initial_state {"voltage": 5, "r1": 10000, "r2": [1000, 10000, 40000]} (ohms)', TALL),
    "RC_CHARGE": Piece(SIZE, rc_problem, rc_draw,
                       '{"step": n}: 1 the circuit and the axes, then the capacitor filled up to 1, 2, 3 and 5 time constants, '
                       'its voltage and the time read; initial_state {"r": 10000, "c": 0.0001, "voltage": 5} (ohms, farads)', TALL),
    "SMOOTHING": Piece(SIZE, smooth_problem, smooth_draw,
                       '{"step": n}: 1 the rectified mains, its bumps and hollows, the lamp flickering, then for each capacitor the voltage it holds up, what it gives back in the '
                       'hollows in green, the lamp steadier; initial_state {"voltage": 12, "load": 100 (ohms), "c": [100, 1000] ([] : the bumps alone; 1 or 2 values in µF, the small one first)}', TALL),
    "PWM_LIGHT": Piece(SIZE, pwm_problem, pwm_draw,
                       '{"step": n} for each share in turn: the signal on and off, then its mean voltage and the lamp; '
                       'initial_state {"voltage": 5, "duty": [20, 50, 90]} (% of the time on, 2 or 3)', TALL),
    "AMPLIFIER": Piece(SIZE, amp_problem, amp_draw,
                       '{"step": n}: 1 the input signal, 2 the amplifier and its gain, 3 the output to the same scale (cut flat '
                       'at the supply when gain × input is over it), 4 the supply\'s two limits; initial_state {"gain": 10, '
                       '"input": 0.5 (peak, V), "supply": 12}', TALL),
}
# what each one is for, as the script writer chooses it (app/pieces/show.py)
WHAT = {
    "TRANSISTOR_TAP": "how a transistor amplifies a sound: a tiny signal from a microphone opens and closes the way of a battery's big current to a loudspeaker",
    "TRANSISTOR_SWITCH": "what ONE transistor does: a switch moved by a voltage, 0 V blocks, 5 V lets the current through to a lamp",
    "HAIR_SCALE": "how small a transistor is: more than 1 000 side by side across a hair",
    "CHIP_ZOOM": "what is inside a chip: a crowd of tiny switches (transistors) at work",
    "BIT_VALUES": "how zeros and ones write a number: cases worth 8, 4, 2, 1, the ones lit are added (each worth doubles from RIGHT to left: say « 1, 2, 4, 8 », or « 8, 4, 2 et 1 » without « en doublant »; 4 cases stop at 15; it lights each case needed ONCE, from left to right, then the total: never a case alone, then another alone)",
    "POWER_CUT": "what a processor, a memory and a disk each keep: a file loaded, then the power cut, only the disk still holds it",
    "TEXT_BITS": "how a machine receives a text: real letters, their numbers, their bits, the voltages on a wire (never for a number: the character « 5 » is 53, not 5: a number is BIT_VALUES)",
    "CODE_RUN": "how a program is translated and run, four pictures, all of them for this subject: a real line of code translated into three orders (kind translate), what an order is made of: what to do, which drawer, which number (kind board), these orders in 0 and 1 (kind bits), then done one by one in two drawers, down to « c vaut 5 » (kind run); it may open the video: its first image is only the line typed",
    "GATE_SWITCHES": "how two commands decide, drawn as two ordinary switches (no transistor drawn): the four cases, the lamp (AND in series, OR side by side)",
    "BINARY_ADD": "how a machine counts: an addition in base 2 with its carries",
    "CLOCK_RACE": "clock and frequency: two processors over the same time, their ticks, what each finishes (no cores drawn)",
    "LED_RESISTOR": "Ohm's law on an LED: what each resistor does to the current and the light, the LED that burns out",
    "LAMPS": "series and parallel: the same lamps wired both ways, volts, amps and light",
    "VOLTAGE_DIVIDER": "a voltage split in two by two resistors, the output read (no sensor, no microcontroller drawn)",
    "RC_CHARGE": "a capacitor filling slowly through a resistor, a delay, the time constant (it only fills: smoothing is SMOOTHING)",
    "SMOOTHING": "a capacitor smoothing a voltage: the bumps of the mains, the hollows it fills by giving back what it stored, a small one then a big one",
    "PWM_LIGHT": "dimming a lamp by switching on and off (PWM; no motor drawn)",
    "AMPLIFIER": "a signal amplified, and cut when the supply is reached (saturation, AOP, transistor)",
}
