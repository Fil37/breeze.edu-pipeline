"""The drawn pieces (app/pieces/draw.py): {TYPE: Piece}, by channel."""

from app.pieces import economics, german, maths, physics

DRAWN = {**economics.PIECES, **physics.PIECES, **maths.PIECES, **german.PIECES}
