"""The drawn pieces (app/pieces/draw.py): {TYPE: Piece}, by channel."""

from app.pieces import economics, electronics, german, maths, numbers, physics, story

DRAWN = {**economics.PIECES, **electronics.PIECES, **physics.PIECES, **maths.PIECES, **numbers.PIECES, **german.PIECES, **story.PIECES}
