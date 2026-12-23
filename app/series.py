"""
A subject too big for one video becomes a series, one idea a video (the user, 2026-12-22, on the processor trial: 8 ideas in
3 minutes, « je n'ai pas bien saisi [...] divisé en plusieurs parties pour s'assurer de bien expliquer chaque et ne pas faire
qu'un débutant se perde »).

agent001 researches the subject, then plan() asks how many ideas a beginner needs, in what order. Two ideas or more: the
series is kept in app/instance/<channel>/series.json and the video made is its part 1; the channel's next runs take the
following parts (no new subject until the series is over, unless one is imposed). One idea: an ordinary video.
A part is made when its label is the topic of a finished run, as for the German programme (agent001 past_topics).

  plan(research, age, domain)       {"subject", "parts"} or None (one idea only, or an answer that does not hold)
  add(channel_id, planned, research), pending(channel_id, past), asked(channel_id, topic)   the series file
  part_research(series, index)      research.json of a part
  outline_note(research), script_rules(outline), qa_note(script)   what the next agents are told
Settings: "series": {"enabled": true, "max_parts": 6}. Never for a story, a build, a worked problem or the language channel.
"""

import json
import os
import re
import sys

FILE = "series.json"
MAX_PARTS = 6
NEW_WORDS_MAX = 2          # new technical words in one video
SCENES = (3, 6)
WORDS = (110, 320)         # at the default pace: 45 s to two minutes; a small idea is told short, never filled (2026-12-23)
IDEA_WORDS = 30
# part 1 on the processor (2026-12-22): its idea ended on « sans pièce mécanique ni rangement de fichiers », so a whole scene went to the
# disk and the memory: there the user dropped out
BESIDE = re.compile(r"\bni\b|;|\bmais pas\b|\bet non\b", re.IGNORECASE)
TITLE_MAX = 70             # YouTube's title, agent007's MAX_TITLE

PLAN_PROMPT = """You split a subject into short videos for COMPLETE BEGINNERS (French speakers, age {age}): people who never studied it.
Subject and research: {research}
One video = ONE idea, explained slowly on ONE example. If the subject needs several ideas to be understood (each one a
step the next one rests on), give one part per idea, in the order a beginner needs them: 2 to {max_parts} parts. If a beginner gets it all
from one idea, give exactly 1 part. Leave out what the main question does not need (history, records, side topics).
For each part:
- "question": the one question it answers, said aloud (never « -t-on », « -t-il »), in everyday words, no technical word the earlier parts did not explain (60 characters at most);
- "idea": the one sentence a beginner must be able to say after it: what the thing IS or DOES, one fact, 25 words at most. Never what it is
  not (no « ni ... ni », no « sans ... »), never a second fact joined to it: a false belief of the research is left out, not answered;
- "example": the one concrete case followed from start to end, small numbers, nothing in it beside the idea; the same case from part to part when possible;
- "analogy": one thing of daily life that works the same way (or "" when none is exact);
- "new_words": the technical words it introduces, {new_words} at most.
The first part starts from what everybody has already seen or touched. No part needs a word explained in a LATER part.
What can be shown on screen, choose examples it can show:
{shown}
Everything in PERFECT FRENCH (JSON keys in English). Answer with JSON only:
{{"subject": "<the subject in 2 to 5 words>", "parts": [{{"question": "...", "idea": "...", "example": "...", "analogy": "...", "new_words": ["..."]}}]}}"""


def plan_problems(planned, most=MAX_PARTS):
    parts = planned.get("parts") if isinstance(planned, dict) else None
    if not isinstance(parts, list) or not 1 <= len(parts) <= most or not all(isinstance(p, dict) for p in parts):
        return [f'"parts": 1 to {most} parts']
    problems = [] if str(planned.get("subject") or "").strip() else ['"subject" is missing']
    seen = set()
    for n, part in enumerate(parts, 1):
        for key in ("question", "idea", "example"):
            if not str(part.get(key) or "").strip():
                problems.append(f'part {n}: "{key}" is missing')
        idea = str(part.get("idea") or "")
        if BESIDE.search(idea) or len(idea.split()) > IDEA_WORDS:
            problems.append(f"part {n}: its idea says several things or what the thing is not: one fact, {IDEA_WORDS} words at most, no « ni », no « ; »")
        words = part.get("new_words") or []
        if not isinstance(words, list) or len(words) > NEW_WORDS_MAX:
            problems.append(f"part {n}: {NEW_WORDS_MAX} new words at most; make another part, or do without them")
        question = str(part.get("question") or "").strip().casefold()
        if question in seen:
            problems.append(f"part {n}: the same question as an earlier part")
        seen.add(question)
    return problems


def plan(research, age, domain, most=MAX_PARTS, ask=None):
    """The subject split for a beginner, or None: it holds in one video. Asked once more when the answer does not hold."""
    from app.agent import llm_call, parse_llm_json
    from app.pieces.show import show_names
    ask = ask or (lambda prompt: parse_llm_json(llm_call(prompt)))
    told = {k: research.get(k) for k in ("concept", "misconceptions", "analogies", "facts", "imposed_topic") if research.get(k)}
    prompt = PLAN_PROMPT.format(age=age, research=json.dumps(told, ensure_ascii=False), max_parts=most, new_words=NEW_WORDS_MAX, shown=show_names(domain))
    planned = ask(prompt)
    problems = plan_problems(planned, most)
    if problems:
        planned = ask(prompt + "\nYour answer had to be fixed: " + "; ".join(problems))
        problems = plan_problems(planned, most)
    if problems:
        raise ValueError("the series plan does not hold: " + "; ".join(problems)[:300])
    return planned if len(planned["parts"]) > 1 else None


def label(series, index):
    """A part's topic, how a finished run is recognised: « Le processeur (2/5) · Comment une machine additionne ? »."""
    return f"{series['subject']} ({index + 1}/{len(series['parts'])}) · {series['parts'][index]['question']}"


def _path(channel_id):
    from app.agent import channel_dir
    return os.path.join(channel_dir(channel_id), FILE)


def load(channel_id):
    from app.agent import load_json
    data = load_json(_path(channel_id)) or {}
    return [s for s in data.get("series") or [] if isinstance(s, dict) and s.get("parts")]


def add(channel_id, planned, research):
    """Keeps the series with the research every part is built on. A series of the same subject is replaced."""
    from app.agent import save_json
    base = {k: v for k, v in research.items() if k not in ("series", "novelty")}
    series = {"subject": planned["subject"].strip(), "parts": planned["parts"], "research": base}
    save_json(_path(channel_id), {"series": [s for s in load(channel_id) if s.get("subject") != series["subject"]] + [series]})
    return series


def pending(channel_id, past):
    """(series, index) of the next part to make, the oldest unfinished series first; None when all are over."""
    for series in load(channel_id):
        for index in range(len(series["parts"])):
            if label(series, index) not in past:
                return series, index
    return None


def asked(channel_id, topic):
    """(series, index) of the part whose question or whole title is the topic given: it is made again. None for any other topic."""
    def plain(text):
        return " ".join("".join(c.lower() if c.isalnum() else " " for c in str(text or "").replace("’", "'")).split())
    for series in load(channel_id):
        for index, part in enumerate(series["parts"]):
            if plain(topic) and plain(topic) in (plain(part.get("question")), plain(label(series, index))):
                return series, index
    return None


def part_research(series, index):
    """research.json of a part: the subject's facts, and the one idea of this video."""
    parts = series["parts"]
    return {**series["research"], "concept": label(series, index), "why_now": "partie suivante de la série" if index else "première partie de la série",
            "series": {"subject": series["subject"], "part": index + 1, "of": len(parts), **parts[index],
                       "known": [{"question": p["question"], "idea": p["idea"], "new_words": p.get("new_words") or []} for p in parts[:index]],
                       "others": [p["question"] for k, p in enumerate(parts) if k != index],
                       "next_question": parts[index + 1]["question"] if index + 1 < len(parts) else None}}


def enabled(settings):
    return (settings.get("series") or {}).get("enabled", True) is not False


# ---- what the next agents are told

def _facts_of(part):
    known = "; ".join(f"« {k['idea']} »" for k in part.get("known") or []) or "nothing yet: this is the first video"
    words = ", ".join(part.get("new_words") or []) or "none"
    return (f"THIS VIDEO IS PART {part['part']} OF {part['of']} of the series « {part['subject']} ». It answers ONE question: « {part['question']} ».\n"
            f"The one idea: {part['idea']}\nThe one example: {part['example']}\nDaily life: {part.get('analogy') or 'none'}\n"
            f"New words allowed (each shown, then named): {words}\nAlready explained in the earlier parts: {known}\n"
            + (f"RESERVED to the other parts, no scene and no example on them: {' | '.join(part['others'])}\n" if part.get("others") else ""))


def outline_note(research):
    part = research.get("series")
    if not part:
        return ""
    ending = (f"then the next part's question, « {part['next_question']} »" if part.get("next_question")
              else "then the whole path of the series in one picture: this is its last part")
    return ("\n" + _facts_of(part) + f"Give {SCENES[0]} beats, {SCENES[1]} at most when the example really has more steps, as few as the idea needs, ALL on that one idea (a beat that answers a false belief, or says what the thing is not, is another subject: leave it out); the rest of the research belongs to the other parts: leave it out.\n"
            "These rules come before the ones above: no beat on a misconception. The viewer is a complete beginner. The beats go in small steps on the same example: 1. a thing everybody knows, and the question"
            + ("" if part["part"] == 1 else " (one short reminder of the part before)") + "; 2. the simplest case possible, seen slowly; "
            "3. one step more; 4. the full example; 5. the answer, " + ending + ".\n"
            "Each beat is ONE picture of the list, that no other beat shows; the same one comes back only with other values (more cases, a bigger number), "
            "never to repeat it. A beat no picture of the list can show is left out, as are dates, records and names.\n"
            f'"scene_count_target": the number of beats, {SCENES[0]} to {SCENES[1]}.\n')


def script_rules(outline):
    part = outline.get("series")
    if not part:
        return ""
    return ("\n" + _facts_of(part) + f"""FOR A COMPLETE BEGINNER, these rules come before the others:
- {SCENES[0]} to {SCENES[1]} scenes, as few as the idea needs, all on the one idea. A subject of another part is not even mentioned, but for the last sentence.
- Before anything moves, say in plain words what is on screen (« ces huit cases », « à gauche, une pile »); then what happens; then what it means.
- Say what the thing IS and DOES, never what it is not: no scene for a false belief, no « ni ... ni ».
- One thing, one name: once « le carré » is named « le microprocesseur », the voice and the picture both use that name.
- Every word and every number written on screen is said by the voice; a piece that writes others (its list line says it) is not for this video.
- One step at a time: each sentence rests on the one before (« donc », « alors »); a step left out loses the viewer.
- No technical word outside the new words and the ones already explained: an everyday word instead. Never an abbreviation, a unit prefix
  or a code name left unsaid (say « la case 1 », never « r24 »).
- Scene 1 opens on a thing seen in daily life, never on a curve or a measure; then its question, at once; then a first look, that does not answer yet.
- No calculation, no ohm, no milliamp unless the one idea is that calculation: what is SEEN proves it (the lamp lights, the case fills).
- One question in the whole video, the one of scene 1: the other scenes end on what was just seen.
- Short sentences, 45 words a scene about, calm: time to look.
- The same piece may come back once, its values changed (never TRANSISTOR_SWITCH: once in the video): first the smallest case, then the full example. A third time bores: another picture.
- The last scene is short (45 words at most): it says the idea in one or two simple sentences{", then announces the next video, with the words « prochaine vidéo »: « " + part["next_question"] + " »" if part.get("next_question") else ", and recalls the path of the series"}.
""")


def qa_note(script):
    part = (script or {}).get("series")
    if not part:
        return ""
    return ("\n\n7. " + _facts_of(part) + "   It is for a COMPLETE BEGINNER. Read it as one: report as \"factual\", with reject_to \"agent003\", a text starting with « débutant : », "
            "only for a scene where that person is lost: a technical word neither new here, nor explained earlier, nor shown; a step missing between two sentences; "
            "a second idea opened, above all one RESERVED to another part. What the other parts explain is not missing here. "
            "The last scene announces the next video, or recalls the path of the series: asked for, neither a second idea nor an unfinished end. Lower \"simplicity\" for it.")


def title(text, script, most=TITLE_MAX):
    """The YouTube title with its place in the series, at the end: « Comment une machine lit « 2 » ? (1/4) »."""
    part = (script or {}).get("series")
    if not part:
        return str(text)[:most].strip()
    place = f" ({part['part']}/{part['of']})"
    text = re.sub(rf"\s*\(?\b{part['part']}\s*/\s*{part['of']}\b\)?", "", str(text)).strip(" |·-–")      # « … | Microprocesseurs 1/6 (1/6) »
    room = most - len(place)
    if len(text) > room:                        # never cut inside a word (« Comment écrire un nom… »)
        text = text[:room].rsplit(" ", 1)[0].rstrip(" ,;:«(-") + ("" if not text.endswith("?") else " ?")
        text = text if len(text) <= room else text[:-2].rsplit(" ", 1)[0] + " ?"
    return text + place


def report(planned):
    print(f"--- series: « {planned['subject']} » in {len(planned['parts'])} parts: " + " | ".join(p["question"] for p in planned["parts"]),
          file=sys.stderr, flush=True)
