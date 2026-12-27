"""
NAME: decide.py
ROLE: A second look at the plan by Jev (TypeSafe AI, on Neon's gateway): it writes nothing, it gives the probability that a sentence is true of what it is shown.
INPUT: the beats of a plan, what each drawing really shows (series.promised)
OUTPUT: the beats that name something not drawn; whether the plan is on the subject asked, whether the voice says the answer
NOTES: Measured on 2026-12-26: 16 absences found of 16 on short plan sentences, 1 alarm of 19 on right ones (0.0007 $ in all). On the real voices it flagged 74 sentences of 163, many
       right (questions, conclusions, figures said in words): never use it on the voice. It only asks for a beat to be written again: no answer, no key, an error: nothing changes.
"""
import os
import sys

from app import costs

MODEL = "typesafeai-jev-1-14-0"
DOUBT = 0.3
QUESTION = ("Is everything this French sentence names (each object, person, place, gesture and figure) present in what is drawn on screen? SENTENCE: « {beat} »")
CRITERIA = {"true": "Every object, person and figure of the sentence is in the drawing's description",
            "false": "The sentence names at least one object, person, place, gesture or figure that is not drawn, or a different figure"}


ANSWERED = ("Does the voice of this video explicitly give the answer to its question, down to the final cause or result?",
            {"true": "A viewer who only listens hears the answer said in words", "false": "The voice stops before the answer, or the viewer must guess it"}, 0.4)
ON_SUBJECT = ("Do this video and its next parts together answer the subject that was asked?",
              {"true": "The very thing asked is explained", "false": "They explain another thing, or only a side of it, and the thing asked is never explained"}, 0.35)


ANSWERS_FIRST = ("Does the first video, alone, give the answer to the question that was asked?",
                 {"true": "A viewer who watches only this video knows the answer to the question asked",
                  "false": "This video only prepares the answer, or answers another question: the answer comes in a later video or never"}, 0.4)      # 70 past plans: the preparations 0.05 to 0.36, the answers 0.57 to 0.96


COMPARED = ("Is the same test done on both of the things that are compared, so that a beginner sees the difference?",
            {"true": "Each test is done on both things, and the two results are seen together", "false": "One thing is explained, then the other, each with its own demonstration: the beginner must find the parallel alone"}, 0.4)      # not measured yet: a « no » only asks the outline again, once


def refused(asked, state):
    """True when Jev clearly says no to one of the two questions above; False when it does not, or cannot be asked. On 38 past scripts (2026-12-26): the voice that stopped before « that is
    the pain » 0.31, the screen's colours become a dimmed lamp 0.28, the good ones 0.85 to 0.98."""
    question, criteria, limit = asked
    base, key = os.environ.get("NEON_AI_GATEWAY_BASE_URL"), os.environ.get("NEON_AI_GATEWAY_TOKEN")
    if not (base and key):
        return False
    import requests
    try:
        answer = requests.post(base.rstrip("/") + "/typesafe/v1/systemone", headers={"Authorization": f"Bearer {key}"}, timeout=30, json={
            "model": MODEL, "state": state, "questions": {"it": {"type": "noul", "instructions": question, "criteria": criteria}}})
        answer.raise_for_status()
        data = answer.json()
        costs.record_llm("neon", MODEL, sum(v for k, v in (data.get("usage") or {}).items() if "input" in k.lower() and isinstance(v, int)), 0)
        print(f"--- decide: {question[:46]}... {data['answers']['it']['noul']:.2f}", file=sys.stderr, flush=True)
        return data["answers"]["it"]["noul"] < limit
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
        print(f"--- decide: no second look: {type(exc).__name__}", file=sys.stderr, flush=True)
        return False


def not_shown(beats, drawn):
    """The numbers (from 0) of the beats that name what the drawings up to them do not show; [] when it cannot be asked."""
    base, key = os.environ.get("NEON_AI_GATEWAY_BASE_URL"), os.environ.get("NEON_AI_GATEWAY_TOKEN")
    if not (base and key):
        return []
    import requests
    found = []
    try:
        for n, beat in enumerate(beats):
            answer = requests.post(base.rstrip("/") + "/typesafe/v1/systemone", headers={"Authorization": f"Bearer {key}"}, timeout=30, json={
                "model": MODEL, "state": {"drawn_on_screen": drawn[n], "drawn_before": drawn[:n]},
                "questions": {"shown": {"type": "noul", "instructions": QUESTION.format(beat=beat), "criteria": CRITERIA}}})
            answer.raise_for_status()
            data = answer.json()
            costs.record_llm("neon", MODEL, sum(v for k, v in (data.get("usage") or {}).items() if "input" in k.lower() and isinstance(v, int)), 0)
            if data["answers"]["shown"]["noul"] < DOUBT:
                found.append(n)
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:      # a second look, never a reason to stop
        print(f"--- decide: no second look: {type(exc).__name__}", file=sys.stderr, flush=True)
        return []
    return found
