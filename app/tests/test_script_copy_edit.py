"""
Check agent003's copy-edit (2026-12-06: the clumsy French of the German video of 2026-12-05), offline (the LLM
stubbed):
  1. a good edit replaces the narration and the plan's narration
  2. an edit that changes a « » German example, a number, drops a plan cue, or changes the length is dropped:
     the original stays
  3. an acronym explained in a sentence of its own counts as said in full
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_script_copy_edit.py
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app.agent import agent003_scriptwriter as agent003       # noqa: E402

SCRIPT = {"scenes": [
    {"scene_id": 1, "narration_text": "Au Goethe ou au telc, l'erreur d'examen est fréquente: «Der Kurs anfängt um 9 Uhr.» est faux."},
    {"scene_id": 2, "narration_text": "On enrichit la phrase avec «heute». L'ajout ne change pas le mécanisme, il l'entraîne."}],
    "plan": {"narration": "Nous allons voir le réflexe français, puis un mot de temps.",
             "parts": [{"scene_id": 2, "text": "Un mot de temps", "cue": "un mot de temps"}]}}

GOOD = {"scenes": [
    {"scene_id": 1, "narration_text": "À l'examen du Goethe ou du telc, c'est une erreur fréquente : «Der Kurs anfängt um 9 Uhr.» est faux."},
    {"scene_id": 2, "narration_text": "Ajoutez maintenant «heute» à la phrase. La règle ne change pas pour autant."}],
    "plan": "Nous verrons le réflexe français, puis un mot de temps."}


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def edited_with(answer):
    agent003.llm_call = lambda prompt: json.dumps(answer, ensure_ascii=False)
    return agent003.copy_edit(json.loads(json.dumps(SCRIPT)), "language", None, {})


def case_good():
    new, note = edited_with(GOOD)
    problems = []
    if [s["narration_text"] for s in new["scenes"]] != [s["narration_text"] for s in GOOD["scenes"]]:
        problems.append(f"not replaced: {note}")
    if new["plan"]["narration"] != GOOD["plan"] or new["plan"]["parts"] != SCRIPT["plan"]["parts"]:
        problems.append(f"plan: {new['plan']}")
    return report("1. a good copy-edit replaces the narration and the plan's", problems)


def case_plan_kept():
    """The plan rewritten without the words that announce its parts: it stays as it was, the scenes' corrections are kept (2026-12-25)."""
    answer = json.loads(json.dumps(GOOD))
    answer["plan"] = "Nous verrons le réflexe français."
    new, note = edited_with(answer)
    problems = [] if [s["narration_text"] for s in new["scenes"]] == [s["narration_text"] for s in GOOD["scenes"]] else [f"the scenes' corrections were lost: {note}"]
    if new["plan"] != SCRIPT["plan"]:
        problems.append(f"the plan changed: {new['plan']}")
    return report("4. a plan that lost its words stays, the scenes are corrected", problems)


def case_refused():
    problems = []
    for why, change in (("a German example changed", lambda a: a["scenes"][0].update(narration_text=a["scenes"][0]["narration_text"].replace("anfängt", "fängt"))),
                        ("a number changed", lambda a: a["scenes"][0].update(narration_text=a["scenes"][0]["narration_text"].replace("9", "10"))),
                        ("a scene dropped", lambda a: a["scenes"].pop()),
                        ("twice as long", lambda a: a["scenes"][1].update(narration_text=a["scenes"][1]["narration_text"] * 3))):
        bad = json.loads(json.dumps(GOOD))
        change(bad)
        new, note = edited_with(bad)
        kept = {"a German example changed": 0, "a number changed": 0, "twice as long": 1}.get(why)      # that scene stays as it was, the other one is still corrected (2026-12-27)
        if (new["scenes"] != SCRIPT["scenes"]) if kept is None else (new["scenes"][kept] != SCRIPT["scenes"][kept] or new["scenes"][1 - kept]["narration_text"] != GOOD["scenes"][1 - kept]["narration_text"]):
            problems.append(f"{why}: kept ({note})")
    return report("2. an edit that changes an example, a number, a cue or the length is dropped", problems)


def case_own_sentence():
    """An acronym explained in a sentence of its own (the user, 2026-12-06: no explanation in the middle of a
    sentence) counts as said in full; one never explained does not."""
    problems = [f"{text!r}: {expected} expected" for text, expected in (
        ("Un FPGA, c'est une puce dont on peut recâbler les circuits.", True),
        ("On programme un FPGA. C'est une puce dont on peut recâbler les circuits.", True),
        ("On programme un FPGA. Le reste suit. Il va vite.", False))
        if agent003.said_in_full("FPGA", text) != expected]
    return report("3. an acronym explained in its own sentence counts as said in full", problems)


if __name__ == "__main__":
    results = [case_good(), case_refused(), case_own_sentence(), case_plan_kept()]
    sys.exit(0 if all(results) else 1)
