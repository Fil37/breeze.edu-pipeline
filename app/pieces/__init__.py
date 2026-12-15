"""The drawn pieces (app/pieces/draw.py): {TYPE: Piece}, by channel."""

from app.pieces import economics, german, maths, physics, story

DRAWN = {**economics.PIECES, **physics.PIECES, **maths.PIECES, **german.PIECES, **story.PIECES}
