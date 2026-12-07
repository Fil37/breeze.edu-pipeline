"""The drawn pieces (app/pieces/draw.py): {TYPE: Piece}, by channel."""

from app.pieces import economics, german, maths, numbers, physics

DRAWN = {**economics.PIECES, **physics.PIECES, **maths.PIECES, **numbers.PIECES, **german.PIECES}
