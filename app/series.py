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
SCENES = (3, 5)            # as few as the idea needs: six for part 3, its one drawing showed everything, two scenes filled with something else (2026-12-24)
SHOWS_MAX = 3              # the drawings one part is made with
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
from one idea, give exactly 1 part. As FEW parts as possible: what one drawing shows at once is one part, and its consequences belong to it.
When the subject is itself a question (« Comment marchent les tranches d'impôt ? »), part 1 ANSWERS IT, on the simplest case with round numbers; what comes before
or around it in real life (a deduction, a special case, a household's situation, the name of a rate) comes after, or is left out. An earlier step is a part
only when nobody could understand the answer without it. A subtraction or a division alone is never a part.
Leave out what the main question does not need (history, records, side topics).
For each part:
- "question": the one question it answers, said aloud (never « -t-on », « -t-il »), in everyday words, no technical word the earlier parts did not explain (60 characters at most);
- "idea": the one sentence a beginner must be able to say after it: what the thing IS or DOES, one fact, 25 words at most. Never what it is
  not (no « ni ... ni », no « sans ... »), never a second fact joined to it: a false belief of the research is left out, not answered;
- "example": the one concrete case followed from start to end, small numbers, nothing in it beside the idea; the same case from part to part when possible;
- "analogy": one thing of daily life that works the same way (or "" when none is exact);
- "new_words": the technical words it introduces, {new_words} at most;
- "shows": the 1 to {shows} drawings of the list below that SHOW this idea happening on this example, by their exact names, the main one first. An idea no
  drawing of the list can show is not a part: join it to another, or choose the example a drawing can show.
The first part starts from what everybody has already seen or touched. No part needs a word explained in a LATER part.
The drawings that exist, no other will be made:
{shown}
Everything in PERFECT FRENCH (JSON keys in English). Answer with JSON only:
{{"subject": "<the subject in 2 to 5 words>", "parts": [{{"question": "...", "idea": "...", "example": "...", "analogy": "...", "new_words": ["..."], "shows": ["..."]}}]}}"""


def plan_problems(planned, most=MAX_PARTS, ready=None):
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
        shows = part.get("shows")
        if ready and not (isinstance(shows, list) and 1 <= len(shows) <= SHOWS_MAX and set(map(str, shows)) <= set(ready)):
            problems.append(f'part {n}: "shows": 1 to {SHOWS_MAX} names of the list of drawings, exactly as written, got {shows!r}')
        question = str(part.get("question") or "").strip().casefold()
        if question in seen:
            problems.append(f"part {n}: the same question as an earlier part")
        seen.add(question)
    return problems


def same_drawing(planned):
    """Parts that would show the same main drawing, asked once to be joined: six parts on the income tax, four of them one picture, and the first one
    not on the question at all (the check of 2026-12-24). Asked, never imposed: a drawing may carry two ideas."""
    first, found = {}, []
    for n, part in enumerate((planned.get("parts") if isinstance(planned, dict) else None) or [], 1):
        main = (part.get("shows") or [None])[0] if isinstance(part, dict) and isinstance(part.get("shows"), list) else None
        if main and main in first:
            found.append(f"parts {first[main]} and {n} have the same main drawing, {main}: join them in one part, or leave one out")
        first.setdefault(main, n)
    return found


def plan(research, age, domain, most=MAX_PARTS, ask=None):
    """The subject split for a beginner, in 1 to `most` parts. Asked once more when the answer does not hold."""
    from app.agent import llm_call, parse_llm_json
    from app.pieces.show import ready_names
    ask = ask or (lambda prompt: parse_llm_json(llm_call(prompt)))
    told = {k: research.get(k) for k in ("concept", "misconceptions", "analogies", "facts", "imposed_topic") if research.get(k)}
    ready = ready_names(domain)
    prompt = PLAN_PROMPT.format(age=age, research=json.dumps(told, ensure_ascii=False), max_parts=most, new_words=NEW_WORDS_MAX, shows=SHOWS_MAX,
                                shown=_listed(ready))
    planned = ask(prompt)
    problems = plan_problems(planned, most, ready) + same_drawing(planned)
    if problems:
        planned = ask(prompt + "\nYour answer had to be fixed: " + "; ".join(problems))
        problems = plan_problems(planned, most, ready)
    if problems:
        raise ValueError("the series plan does not hold: " + "; ".join(problems)[:300])
    return planned                          # one part too: the same rules for a beginner, ready drawings only (2026-12-25: such a subject fell back on the old long video)


def label(series, index):
    """A part's topic, how a finished run is recognised: « Le processeur (2/5) · Comment une machine additionne ? »."""
    place = f" ({index + 1}/{len(series['parts'])})" if len(series["parts"]) > 1 else ""
    return f"{series['subject']}{place} · {series['parts'][index]['question']}"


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


def _listed(ready):
    return "\n".join(f"- {name}: {what}" for name, what in ready.items())


def outline_problems(outline, ready):
    """Each beat of a part has its picture, named, ready, and no picture carries more than two beats: checked before a word is written."""
    beats, pictures = outline.get("learning_outline") or [], outline.get("pictures")
    if not isinstance(pictures, list) or len(pictures) != len(beats):
        return ['"pictures": one name of the list of drawings for each beat, in the same order']
    problems = [f"beat {n}: no drawing is named {name!r}: take one of the list, or leave the beat out" for n, name in enumerate(pictures, 1) if name not in ready]
    from app.pieces.show import CONTINUED
    problems += [f"{name} in {pictures.count(name)} beats (2 at most): the idea is already shown, leave a beat out" for name in sorted(set(map(str, pictures)))
                 if pictures.count(name) > (3 if name in CONTINUED or name == "MAGNIFIER" else 2)]        # its three kinds are three pictures
    if "TABLE" in pictures and "TAX_BRACKETS" in pictures and "SUMMARY_FLOW" in ready:     # the writer was asked three times for what the plan imposed on it
        problems.append("TABLE after TAX_BRACKETS writes again the same amounts: SUMMARY_FLOW for the last beat")
    if "MAGNIFIER" in pictures and "OPTICS" in pictures:
        problems.append("OPTICS beside MAGNIFIER: rays and formulas a beginner cannot read: MAGNIFIER, its three pictures, then SUMMARY_FLOW")
    if not SCENES[0] <= len(beats) <= SCENES[1]:
        problems.append(f"{len(beats)} beats: {SCENES[0]} to {SCENES[1]}, as few as the idea needs")
    return problems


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
    place = f"THIS VIDEO IS PART {part['part']} OF {part['of']} of the series" if part["of"] > 1 else "THIS VIDEO IS ALONE, there is no other part, on the subject"
    return (f"{place} « {part['subject']} ». It answers ONE question: « {part['question']} ».\n"
            f"The one idea: {part['idea']}\nThe one example: {part['example']}\nDaily life: {part.get('analogy') or 'none'}\n"
            f"New words allowed (each shown, then named): {words}\nAlready explained in the earlier parts: {known}\n"
            + (f"RESERVED to the other parts, no scene and no example on them: {' | '.join(part['others'])}\n" if part.get("others") else ""))


def outline_note(research, ready=None):
    part = research.get("series")
    if not part:
        return ""
    ending = (f"then the next part's question, « {part['next_question']} »" if part.get("next_question")
              else "then the whole path of the series in one picture: this is its last part" if part["of"] > 1 else "in one picture: nothing is announced after it")
    return ("\n" + _facts_of(part) + f"Give {SCENES[0]} beats, {SCENES[1]} at most when the example really has more steps, as few as the idea needs, ALL on that one idea (a beat that answers a false belief, or says what the thing is not, is another subject: leave it out); the rest of the research belongs to the other parts: leave it out.\n"
            "These rules come before the ones above: no beat on a misconception. The viewer is a complete beginner. The beats go in small steps on the same example: 1. a thing everybody knows, and the question"
            + ("" if part["part"] == 1 else " (one short reminder of the part before)") + "; 2. the simplest case possible, seen slowly; "
            "3. one step more; 4. the full example; 5. the answer, " + ending + ".\n"
            "Each beat is ONE picture of the list, that no other beat shows; the same one comes back only with other values (more cases, a bigger number), "
            "never to repeat it. A beat no picture of the list can show is left out, as are dates, records and names.\n"
            f'"scene_count_target": the number of beats, {SCENES[0]} to {SCENES[1]}.\n'
            + (f"THE DRAWINGS THAT EXIST, no other will be made. Also answer \"pictures\": one exact name of this list for each beat, in order, the same one in two beats at most (MAGNIFIER and TAX_BRACKETS in three, MAGNIFIER with another \"kind\" each time, TAX_BRACKETS when each beat fills the next tank)"
               + (f" (this part was planned with {', '.join(part['shows'])})" if part.get("shows") else "") + f":\n{_listed(ready)}\n" if ready else ""))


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
- The same piece may come back once, its values changed (never TRANSISTOR_SWITCH: once in the video): first the smallest case, then the full example. A third time bores: another picture (MAGNIFIER with another "kind" is another picture). Only TAX_BRACKETS
  may take three scenes, one income poured further each time ("already" one more than the scene before): the last one fills the last tank and shows the whole tax.
- A TABLE comes row after row: the voice says its rows in their order, the total last, never the total first; its bounds leave no gap (« de 11 601 à 29 579 », then
  « à partir de 29 580 »). A drawing that already wrote every amount and the total needs no table after it: close on the drawing, or on SUMMARY_FLOW.
- Only the pieces of the list: nothing is built for this video. An idea already shown by one scene does not get a second one.
- The last scene is short (45 words at most): it says the idea in one or two simple sentences{", then announces the next video, with the words « prochaine vidéo »: « " + part["next_question"] + " »" if part.get("next_question") else ", and recalls the path of the series" if part["of"] > 1 else ", and announces nothing"}.
""")


def qa_note(script):
    part = (script or {}).get("series")
    if not part:
        return ""
    return ("\n\n7. " + _facts_of(part) + "   It is for a COMPLETE BEGINNER. Read it as one: report as \"factual\", with reject_to \"agent003\", a text starting with « débutant : », "
            "only for a scene where that person is lost: a technical word neither new here, nor explained earlier, nor shown; a step missing between two sentences; "
            "a second idea opened, above all one RESERVED to another part. What the other parts explain is not missing here. "
            "The last scene announces the next video, or recalls the path of the series (nothing when the video is alone): asked for, neither a second idea nor an unfinished end. Lower \"simplicity\" for it.")


def title(text, script, most=TITLE_MAX):
    """The YouTube title with its place in the series, at the end: « Comment une machine lit « 2 » ? (1/4) »."""
    part = (script or {}).get("series")
    if not part or part["of"] == 1:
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
