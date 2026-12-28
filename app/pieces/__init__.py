"""The drawn pieces (app/pieces/draw.py): {TYPE: Piece}, by channel."""

from app.pieces import basics, daily, economics, electronics, german, ideas, inverse, magnifier, maths, maxwell, motion, numbers, physics, story

DRAWN = {**economics.PIECES, **electronics.PIECES, **physics.PIECES, **maths.PIECES, **numbers.PIECES, **german.PIECES, **story.PIECES,
         **motion.PIECES, **magnifier.PIECES, **daily.PIECES, **basics.PIECES, **ideas.MATHS, **ideas.MONEY, **ideas.NATURE, **ideas.CIRCUITS, **maxwell.PIECES, **inverse.PIECES}
