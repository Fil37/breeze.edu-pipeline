"""
When a QA reject to agent004 is a renderer limitation (agent000 stops instead of redoing agent004), and when it is not
(the chalk trial of 2026-12-07 stopped without a video on « Les scènes 2 et 9 ne dessinent pas ce que le plan
annonce … nécessiteraient l'ajout d'entités PRIME_GRID/COMPLEX_PLANE … Renvoi à agent004 »: agent004 could draw it).
  1. a reject naming an existing component as the fix, or saying what the scenes miss, is redone
  2. a reject saying the components cannot show it is a limitation, with what cannot be drawn
Offline.

  .venv/bin/python app/tests/test_renderer_limit.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
from app.agent import agent000_breeze as agent000                       # noqa: E402

TRIAL = ("Les scènes 2 et 9 ne dessinent pas ce que le plan annonce : le lien zéros-nombres premiers et le prolongement "
         "analytique avec pôle en s = 1 nécessiteraient l’ajout d’entités PRIME_GRID/COMPLEX_PLANE, ce qui n’est pas "
         "permis par les patches autorisés. Renvoi à agent004 pour corriger les visuels.")


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def qa(text, unsupported=()):
    return {"reject_to": "agent004", "rejection_notes": text, "unsupported": list(unsupported),
            "issues": [{"severity": "blocking", "text": text}]}


def case_fixable():
    problems = []
    for text in (TRIAL, "La scène 4 ne dessine pas la courbe annoncée : ajouter un CURVE_PLOT.",
                 "Ce n'est pas représentable avec un CARD_SCENE : utiliser un TIMELINE."):
        if agent000.renderer_limitation(qa(text)):
            problems.append(f"stopped on a fixable reject: {text[:80]}")
    return report("1. a reject agent004 can fix (a component named, scenes missing something) is redone", problems)


def case_limit():
    problems = []
    for text in ("Le gradient thermique n'est pas représentable avec les composants disponibles.",
                 "Aucun composant ne montre une onde stationnaire en 3D.", "renderer limitation: no fluid flow"):
        if not agent000.renderer_limitation(qa(text, ["onde stationnaire"])):
            problems.append(f"not a limitation: {text[:80]}")
    if agent000.renderer_limitation({**qa("Aucun composant ne montre cela."), "reject_to": "agent003"}):
        problems.append("a reject to agent003 taken for a renderer limitation")
    return report("2. what the components cannot show stops the run", problems)


if __name__ == "__main__":
    results = [case_fixable(), case_limit()]
    sys.exit(0 if all(results) else 1)
