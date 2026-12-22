"""
Number theory pieces of the drawn style (the user, 2026-12-07, after a maths video drawn from real data: show the
numbers themselves, never a card saying what they do), every figure worked out here. Carried onto the story pieces on
2026-12-22: the sieve, the count of primes, the zeros of zeta and the series are the story's PRIME_SIEVE, PRIME_STAIRS,
ZETA_LINE and CONVERGENCE (app/pieces/story.py); this file keeps what they do not draw: PRIME_BLOCKS (the primes in
each block of numbers, fewer and fewer).

The LLM chooses what to show (how far, how many blocks); the program gives every value.
"""

import math

from app.pieces.draw import Drawing, Piece, Plot, fr

SIZE = (1700, 760)          # wide and tall: the object takes the screen (the "chapter" titles leave it the room)
SECOND = "second"           # the value it is compared with (chalk: gold)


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


PIECES = {
    "PRIME_BLOCKS": Piece(SIZE, blocks_problem, blocks_draw, BLOCKS_DOC),
}
