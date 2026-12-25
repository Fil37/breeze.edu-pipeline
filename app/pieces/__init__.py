"""The drawn pieces (app/pieces/draw.py): {TYPE: Piece}, by channel."""

from app.pieces import daily, economics, electronics, german, magnifier, maths, motion, numbers, physics, story

DRAWN = {**economics.PIECES, **electronics.PIECES, **physics.PIECES, **maths.PIECES, **numbers.PIECES, **german.PIECES, **story.PIECES,
         **motion.PIECES, **magnifier.PIECES, **daily.PIECES}
