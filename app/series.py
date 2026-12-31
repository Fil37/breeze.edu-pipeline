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
import math
import os
import re
import sys
import unicodedata

from app import short_text

FILE = "series.json"
MAX_PARTS = 6
NEW_WORDS_MAX = 2          # new technical words in one video
SCENES = (4, 6)            # one minute at least (the user, 2026-12-27): four pictures of three or four steps; never a scene filled with something else (2026-12-24)
SHOWS_MAX = 3              # the drawings one part is made with
WORDS = (215, 360)         # ONE_MINUTE (the user, 2026-12-27: « au moins 01 minute »). Measured on finished videos: 153 words in 45.6 s, 180 in 50.3 s: up to 3.6 words a second, faster than WORDS_PER_SEC
IDEA_WORDS = 30
# part 1 on the processor (2026-12-22): its idea ended on « sans pièce mécanique ni rangement de fichiers », so a whole scene went to the
# disk and the memory: there the user dropped out
BESIDE = re.compile(r"\bni\b|;|\bmais pas\b|\bet non\b", re.IGNORECASE)
PLAN_TRIES = 3             # corrections of a plan: one part's sentence was too long, and the whole subject went back to the old long video (2026-12-25)
TITLE_MAX = 70             # YouTube's title, agent007's MAX_TITLE
YOUTUBE_TITLE = 100        # what YouTube accepts

TWO_THINGS = re.compile(r"différence|différen[ct]|distingu|\bcompar", re.IGNORECASE)      # its answer says one thing of each: « one fact » cannot be asked of it
COMPARE = ("The question asks for a DIFFERENCE between two things: nobody understands it from one thing explained, then the other. Name the two things at once, then do THE SAME test on both, with the same object, and say it is the same test (« on refait la "
           "même expérience »); the result on one is told right beside the result on the other; then a second test, again on both. Every test done on one is done on the other. Nothing comes between the two halves of a test, and what serves no test (where one "
           "of them comes from, its shape, its history) is left out. The end puts the results side by side, test by test, in everyday words: never a chain of arrows (one does not cause the other), never a letter for a name. ")


def compares(part):
    """This question asks for a difference: « Quelle différence entre électricité et magnétisme ? » showed one field, its lines, the other field, a wire, then E → v → B; every rule wanted one
    idea, on one example, each picture different: none said to do the same test on both, and the user did not see the parallel (2026-12-27)."""
    return bool(TWO_THINGS.search(str((part or {}).get("question") or "")))


WORDING = "its idea says"      # how a sentence is written: asked again, never a reason to stop a video (« quelle est la différence entre un champ électrique et un champ magnétique », 2026-12-27)
PLAN_PROMPT = """You split a subject into short videos for COMPLETE BEGINNERS (French speakers, age {age}): people who never studied it.
Subject and research: {research}
One video = ONE idea, explained slowly on ONE example, in one minute at least: an idea that is told in a few seconds is joined to the next one. If the subject needs several ideas to be understood (each one a
step the next one rests on), give one part per idea, in the order a beginner needs them: 2 to {max_parts} parts. If a beginner gets it all
from one idea, give exactly 1 part. As FEW parts as possible: what one drawing shows at once is one part, and its consequences belong to it.
No word stronger than the truth in a question or an idea (« toutes les couleurs », « toujours », « jamais »): the subject says « des millions de couleurs », so do you.
When the subject is itself a question (« Comment marchent les tranches d'impôt ? »), part 1 ANSWERS IT, on the simplest case with round numbers; what comes before
or around it in real life (a deduction, a special case, a household's situation, the name of a rate) comes after, or is left out. An earlier step is a part
only when nobody could understand the answer without it. A subtraction or a division alone is never a part.
When the question asks for a DIFFERENCE between two things, these lines come before the others: the "idea" says what each one does in the same case (« dans le premier ..., dans le second ... », 30 words); the "example" is ONE object put through the same one or two tests in
both; "shows" is first the drawing that has both side by side. It is one part when these tests are enough; where one of the two comes from is another subject.
Leave out what the main question does not need (history, records, side topics).
A method that works for one case only (one size, one shape) is not the answer to a general subject: the general case is a part too, after the simple one, when a drawing of the list shows it.
For each part:
- "question": the one question it answers, said aloud (never « -t-on », « -t-il »), in everyday words, no technical word the earlier parts did not explain (60 characters at most);
- "idea": the one sentence a beginner must be able to say after it: what the thing IS or DOES, one fact, 25 words at most. Never what it is
  not (no « ni ... ni », no « sans ... »), never a second fact joined to it: a false belief of the research is left out, not answered;
- "example": the one concrete case followed from start to end, small numbers, nothing in it beside the idea; the same case from part to part when possible;
- "analogy": one thing of daily life that works the same way (or "" when none is exact);
- "new_words": the technical words it introduces, {new_words} at most;
- "shows": enough to look at for one minute (a drawing of 3 or 4 steps alone is too little: two or three of them, or join two parts): the 1 to {shows} drawings of the list below that SHOW this idea happening on this example, by their exact names, the main one first. An idea no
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
        if (BESIDE.search(idea) and not TWO_THINGS.search(str(part.get("question") or ""))) or len(idea.split()) > IDEA_WORDS:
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
    return problems or (small_parts(planned) if ready else [])


def small_parts(planned):
    """Parts whose drawings have too few steps for one minute, told while the subject is being cut: found at the outline only, no plan could repair it (trial « chargeur »,
    2026-12-27: the diodes alone, 4 steps, the capacitor kept for a second video)."""
    from app.pieces.show import holds
    parts, need = planned.get("parts") or [], math.ceil(THIN / STEP_WORDS)
    return [f"part {n}: {SMALL} ({', '.join(p['shows'])}: {holds(p['shows'])} steps with the closing picture, {need} at least): "
            + ("join it with the part beside it, one idea that says both (« d'abord..., puis... »), their drawings together in \"shows\"" if len(parts) > 1 else "add to \"shows\" another drawing of the list that shows the same idea further")
            for n, p in enumerate(parts, 1) if holds(p["shows"]) < need]


SMALL = "too little to show for one minute"


def same_drawing(planned):
    """Parts that would show the same main drawing, asked once to be joined: six parts on the income tax, four of them one picture, and the first one
    not on the question at all (the check of 2026-12-24). Asked, never imposed: a drawing may carry two ideas."""
    first, found = {}, []
    for n, part in enumerate((planned.get("parts") if isinstance(planned, dict) else None) or [], 1):
        main = (part.get("shows") or [None])[0] if isinstance(part, dict) and isinstance(part.get("shows"), list) else None
        if main and main in first and not several_kinds(main):      # the 2 × 2 and the 3 × 3 were joined, and the 3 × 3 was lost (2026-12-28)
            found.append(f"parts {first[main]} and {n} have the same main drawing, {main}: join them in one part, or leave one out")
        first.setdefault(main, n)
    return found


def several_kinds(name):
    """A drawing made of several, one an idea (MATRIX_INVERSE: undo, flat, compute, rows...): two parts may well both use it."""
    from app.pieces.show import STAGES
    kinds = [s.get("kind") for s in STAGES.get(name) or []]
    return len(kinds) > 1 and None not in kinds and len(set(kinds)) == len(kinds)


LEFT_OUT_MAX = 3
LEFT_OUT_PROMPT = """A subject was cut into short videos for beginners. The cutting goes for few parts, and leaves things out WITHOUT SAYING SO. Say what it left out that somebody learning this subject will need.
Subject asked: {asked}
What the research found: {facts}
The parts: {parts}
Look first for a part that is true or works for ONE case only (one size, one shape, one range) while the research, or the subject itself, has the general case: « l'inverse d'une matrice 2 × 2 » leaves out the 3 × 3 and larger ones. Then for
a step without which the question asked is not fully answered. Not a matter of history, a proof, a curiosity, an exception nobody meets, nor something a part already says. Often there is nothing: answer [].
{most} at most, the most useful first. For each, a part ready to be added after the others: "question" (60 characters at most, everyday words), "idea" (one fact, 25 words at most), "example" (one concrete case with small numbers, worked out and RIGHT),
"analogy" ("" when none is exact), "new_words" ({new_words} at most), "shows" (1 to {shows} names of the drawings below that show it, exactly as written; [] when none can), "why" (what is missing without it, 20 words at most).
The drawings:
{shown}
Everything in PERFECT FRENCH (JSON keys in English). Answer with JSON only: {{"left_out": [{{"question": "...", "idea": "...", "example": "...", "analogy": "...", "new_words": ["..."], "shows": ["..."], "why": "..."}}]}}"""


def left_out(planned, research, domain, ask=None):
    """What the cutting left out, told to the user on the page, who adds it or not (the 3 × 3 matrix was in the research, dropped without a word: the user, 2026-12-28)."""
    from app.agent import ask_json, llm_call
    from app.pieces.show import ready_names
    ask, ready = ask or (lambda prompt: ask_json(llm_call, prompt)), ready_names(domain)
    parts = [{k: p.get(k) for k in ("question", "idea", "example")} for p in planned["parts"]]
    answer = ask(LEFT_OUT_PROMPT.format(asked=research.get("imposed_topic") or research.get("concept"), facts=json.dumps(research.get("facts") or [], ensure_ascii=False)[:9000], parts=json.dumps(parts, ensure_ascii=False),
                                        most=LEFT_OUT_MAX, new_words=NEW_WORDS_MAX, shows=SHOWS_MAX, shown=_listed(ready)))
    found, asked = [], {str(p.get("question") or "").strip().casefold() for p in planned["parts"]}
    for one in (answer.get("left_out") if isinstance(answer, dict) else None) or []:
        if not isinstance(one, dict) or not all(str(one.get(k) or "").strip() for k in ("question", "idea", "example")) or str(one["question"]).strip().casefold() in asked:
            continue
        shows = [s for s in one.get("shows") or [] if s in ready][:SHOWS_MAX] if isinstance(one.get("shows"), list) else []
        words = one.get("new_words") if isinstance(one.get("new_words"), list) else []
        found.append({**{k: str(one.get(k) or "").strip() for k in ("question", "idea", "example", "analogy", "why")}, "new_words": [str(w) for w in words][:NEW_WORDS_MAX], "shows": shows})
    return found[:LEFT_OUT_MAX]


def add_part(channel_id, subject, question):
    """The user's « add this part »: it goes from "left_out" to the end of the series. The part added, or None (not there, no drawing, the series is full)."""
    from app.agent import save_json
    kept = load(channel_id)
    series = next((s for s in kept if s.get("subject") == subject), None)
    one = next((p for p in (series or {}).get("left_out") or [] if p.get("question") == question), None)
    if not one or not one.get("shows") or len(series["parts"]) >= MAX_PARTS:
        return None
    series["left_out"] = [p for p in series["left_out"] if p is not one]
    series["parts"].append({k: v for k, v in one.items() if k != "why"})
    save_json(_path(channel_id), {"series": kept})
    return one


def recount(channel_id):
    """The video under way or prepared says « (1/4) »: its files follow the series, that has one part more."""
    from app.agent import channel_dir, load_json, save_json
    folder = channel_dir(channel_id)
    for name in ("research.json", "outline.json", "script.json"):
        data = load_json(os.path.join(folder, name)) or {}
        mine = data.get("series") or {}
        for series in load(channel_id):
            at = next((i for i, p in enumerate(series["parts"]) if p["question"] == mine.get("question")), None)
            if series.get("subject") != mine.get("subject") or at is None:
                continue
            now = part_research(series, at)
            data["series"] = {**mine, **{k: now["series"][k] for k in ("part", "of", "known", "others", "next_question")}}
            if name == "research.json":
                data["concept"] = now["concept"]
            save_json(os.path.join(folder, name), data)


class OffSubject(ValueError):
    """The subject asked cannot be shown with the drawings that exist: said, never replaced by another one."""


def without_drawing(planned):
    """The whole subject cut into its parts and the drawings some of them lack, in one sentence, or None. The answer used to be the missing drawing alone: the cutting was thrown away, and
    it was done by hand after « Les équations de Maxwell » (« pourquoi c'est toi qui dois le diviser et pas lui ? », the user, 2026-12-27)."""
    parts = [p for p in (planned.get("parts") if isinstance(planned, dict) else None) or [] if isinstance(p, dict)]
    lacks = [(n, " ".join(str(p["missing_drawing"]).split()[:22])) for n, p in enumerate(parts, 1) if p.get("missing_drawing")]
    if not lacks:
        return None
    return (f"drawings to make first ({len(lacks)}), the subject in {len(parts)} part(s): " + " ; ".join(f"{n}. {str(p.get('question') or '')[:70]}" for n, p in enumerate(parts, 1))
            + ". Missing: " + " ; ".join(f"part {n}: {what}" for n, what in lacks))


def plan(research, age, domain, most=MAX_PARTS, ask=None, strays=None, prepares=None):
    """The subject split for a beginner, in 1 to `most` parts. Asked once more when the answer does not hold."""
    from app.agent import ask_json, llm_call
    from app.pieces.show import ready_names
    ask = ask or (lambda prompt: ask_json(llm_call, prompt))
    told = {k: research.get(k) for k in ("concept", "misconceptions", "analogies", "facts", "imposed_topic") if research.get(k)}
    ready = ready_names(domain)
    prompt = PLAN_PROMPT.format(age=age, research=json.dumps(told, ensure_ascii=False), max_parts=most, new_words=NEW_WORDS_MAX, shows=SHOWS_MAX,
                                shown=_listed(ready))
    planned = ask(prompt)
    problems = plan_problems(planned, most, ready) + same_drawing(planned)
    for _ in range(PLAN_TRIES):
        if not problems:
            break
        planned = ask(prompt + f"\nYour answer:\n{json.dumps(planned, ensure_ascii=False)}\nIt had to be fixed, keep the rest: " + "; ".join(problems))
        problems = plan_problems(planned, most, ready)
    left = lambda p: [x for x in plan_problems(p, most, ready) if SMALL not in x and WORDING not in x]      # noqa: E731      # asked for above; still small, the outline finds its other drawings: never « off the subject » for it
    if any(WORDING in x for x in problems):
        print(f"--- series: kept as it is: {[x for x in problems if WORDING in x]}", file=sys.stderr, flush=True)
    problems = [x for x in problems if SMALL not in x and WORDING not in x]
    asked = research.get("imposed_topic")
    apart = lambda: bool(strays and asked and not problems and strays({"subject_asked": asked, "video": {k: planned["parts"][0].get(k) for k in ("question", "idea", "example")},      # noqa: E731
                                                                       "next_parts": [p.get("question") for p in planned["parts"][1:]]}))
    if apart():                             # « des millions de couleurs avec trois petites lampes » became « comment faire varier une lampe », no colour anywhere (2026-12-26)
        planned = ask(prompt + f"\nYour answer:\n{json.dumps(planned, ensure_ascii=False)}\nIt had to be fixed: these parts leave the subject asked, « {asked} ». Part 1 answers THAT question, with the drawing that shows it; "
                      f"keep the subject cut into its 1 to {most} parts, in order, even when no drawing of the list can show one of them: that part keeps its question, idea and example, with \"shows\": [] and \"missing_drawing\": \"<what the drawing should show, 15 words>\".")
        if without_drawing(planned):         # one expert part without a drawing (« deux surfaces, 0,2 A et 0 A ») stopped the four others, all drawn (2026-12-27)
            again = ask(prompt + f"\nYour answer:\n{json.dumps(planned, ensure_ascii=False)}\nIt had to be fixed: {without_drawing(planned)}. A beginner often understands the subject without such a part: leave it out, or say its idea in the part beside it "
                        "whose drawing shows it. Keep it, with its \"missing_drawing\", only when the subject cannot be understood without it.")
            planned = again if isinstance(again, dict) and again.get("parts") else planned
        lacking, parts = without_drawing(planned), [p for p in planned.get("parts") or [] if isinstance(p, dict)] if isinstance(planned, dict) else []
        drawn = [p for p in parts if not p.get("missing_drawing")]
        if lacking and parts and drawn and drawn[0] is parts[0] and 2 * len(drawn) > len(parts):
            print(f"--- series: goes on without the part(s) that have no drawing yet: {lacking}", file=sys.stderr, flush=True)
            planned, lacking = {**planned, "parts": drawn}, None
        if lacking:
            print(f"--- series: {lacking}", file=sys.stderr, flush=True)      # whole here: an incident keeps its first 500 characters
            raise OffSubject(lacking[:900])
        if isinstance(planned, dict) and planned.get("missing_drawing"):
            raise OffSubject(f"a drawing is missing for this subject, it must be made first: {planned['missing_drawing']}"[:900])
        problems = left(planned)
        if problems:                        # a name of drawing misspelt here stopped the video: asked once, as for the first answer
            planned = ask(prompt + f"\nYour answer:\n{json.dumps(planned, ensure_ascii=False)}\nIt had to be fixed, keep the rest: " + "; ".join(problems))
            problems = left(planned)
        if problems or apart():
            raise OffSubject(f"no plan answers the subject asked with the drawings that exist: {'; '.join(problems) or (planned['parts'][0].get('question'))}"[:900])
    early = lambda p: bool(prepares and asked and prepares({"question_asked": asked, "first_video": {k: p["parts"][0].get(k) for k in ("question", "idea", "example")}}))      # noqa: E731
    if not problems and len(planned["parts"]) > 1 and early(planned):
        # « pourquoi 23 personnes suffisent » opened on « combien de duos dans un groupe », « pourquoi les oreilles font mal » on the water: the answer was for later (2026-12-26)
        again = ask(prompt + f"\nYour answer:\n{json.dumps(planned, ensure_ascii=False)}\nIt had to be fixed: part 1 only prepares the answer to « {asked} ». Its question must be that question, and its idea the answer, with the drawing that shows it; "
                    "what prepares it is one sentence of that same part, or is left out. One part is right when it says it all.")
        if not left(again) and not early(again):
            planned = again
    if problems:
        raise ValueError("the series plan does not hold: " + "; ".join(problems)[:300])
    return planned                          # one part too: the same rules for a beginner, ready drawings only (2026-12-25: such a subject fell back on the old long video)


def label(series, index):
    """A part's topic, how a finished run is recognised: « Le processeur (2/5) · Comment une machine additionne ? »."""
    place = f" ({index + 1}/{len(series['parts'])})" if len(series["parts"]) > 1 else ""
    return f"{series['subject']}{place} · {series['parts'][index]['question']}"


def bare(topic):
    """A part's topic without its « (1/4) »: one part more in the series, and those already made were no longer recognised."""
    return re.sub(r" \(\d+/\d+\)(?= · )", "", str(topic))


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
    series = {"subject": planned["subject"].strip(), "parts": planned["parts"], "research": base, **({"left_out": planned["left_out"]} if planned.get("left_out") else {})}
    save_json(_path(channel_id), {"series": [s for s in load(channel_id) if s.get("subject") != series["subject"]] + [series]})
    return series


def pending(channel_id, past):
    """(series, index) of the next part to make; None when all are over. `past`: the subjects made, newest first."""
    return next(iter(waiting(channel_id, past)), None)


def waiting(channel_id, past):
    """[(series, index)] of every part still to make: the series worked on last goes on first, those never begun after, the oldest first. The oldest
    came first whatever had just been published: after Maxwell 1/4, an empty subject went to a series on the Moon (the user, 2026-12-28)."""
    past = [bare(p) for p in past]
    name = lambda series, i: bare(label(series, i))      # noqa: E731

    def last_made(series):
        return min((past.index(name(series, i)) for i in range(len(series["parts"])) if name(series, i) in past), default=len(past))
    return [(s, i) for s in sorted(load(channel_id), key=last_made) for i in range(len(s["parts"])) if name(s, i) not in past]


def to_come(channel_id, domain, settings):
    """The page's « empty: … »: [{"subject", "part", "parts", "question"}] in the order agent001 takes them; [] when it would look for a new subject."""
    from app.agent.agent001_conceptresearcher import past_topics
    from app.pieces.show import drawn_channel
    if not enabled(settings) or domain == "language" or not drawn_channel(channel_id) or not load(channel_id):
        return []
    return [{"subject": s["subject"], "part": i + 1, "parts": len(s["parts"]), "question": s["parts"][i]["question"]} for s, i in waiting(channel_id, past_topics(channel_id))]


def asked(channel_id, topic):
    """(series, index) of the part whose question or whole title is the topic given: it is made again. None for any other topic."""
    def plain(text):
        return " ".join("".join(c.lower() if c.isalnum() else " " for c in str(text or "").replace("’", "'")).split())
    for series in load(channel_id):
        for index, part in enumerate(series["parts"]):
            if plain(topic) and plain(topic) in (plain(part.get("question")), plain(label(series, index)), plain(bare(label(series, index)))):
                return series, index
    return None


def _listed(ready):
    return "\n".join(f"- {name}: {what}" for name, what in ready.items())


def unpair(outline):
    """Each beat is answered with its picture beside it ({"beat", "picture"}); the two lists the other agents read are made here. Asked as two lists, a
    model gave more beats than pictures twice in a row (2026-12-25)."""
    beats = outline.get("learning_outline")
    if isinstance(beats, list) and beats and all(isinstance(b, dict) and b.get("beat") for b in beats):
        outline["learning_outline"], outline["pictures"] = [str(b["beat"]) for b in beats], [str(b.get("picture") or "").strip() for b in beats]
    return outline


def outline_problems(outline, ready, most=None, part=None):
    """Each beat of a part has its picture, named, ready, and no picture carries more than two beats: checked before a word is written."""
    if outline.get("missing_drawing"):
        return ["you say no drawing shows it: read the list once more, name by name; if one shows this very thing happening, give the beats; if really none does, answer the same \"missing_drawing\" again"]
    beats, pictures = outline.get("learning_outline") or [], outline.get("pictures")
    if not isinstance(pictures, list) or len(pictures) != len(beats):
        return ['"learning_outline": a list of {"beat": "...", "picture": "<one name of the list of drawings>"}, one picture for each beat']
    problems = [f"beat {n}: no drawing is named {name!r}: take one of the list, or leave the beat out" for n, name in enumerate(pictures, 1) if name not in ready]
    from app.pieces.show import beats_of as usual
    beats_of = lambda name: min(usual(name), (most or {}).get(name, 99))      # noqa: E731 (fewer after a plan whose values failed)
    problems += [f"{name} in {pictures.count(name)} beats ({beats_of(name)} at most): keep {beats_of(name)} of them; for the others, another drawing of the list (SUMMARY_FLOW closes a video), or leave them out; {SCENES[0]} beats at least stay"
                 for name in sorted(set(map(str, pictures))) if pictures.count(name) > beats_of(name)]
    if "TABLE" in pictures and "TAX_BRACKETS" in pictures and "SUMMARY_FLOW" in ready:     # the writer was asked three times for what the plan imposed on it
        problems.append("TABLE after TAX_BRACKETS writes again the same amounts: SUMMARY_FLOW for the last beat")
    if "MAGNIFIER" in pictures and "OPTICS" in pictures:
        problems.append("OPTICS beside MAGNIFIER: rays and formulas a beginner cannot read: MAGNIFIER, its three pictures, then SUMMARY_FLOW")
    if compares(part):                      # the lines of a field, a wire, then a phase plane, came between the two halves of the comparison (2026-12-27)
        problems += [f"beat {n + 1}: {name} comes between two beats of {pictures[n - 1]}, the comparison is lost: leave it out, or do this test on both things with {pictures[n - 1]}" for n, name in enumerate(pictures)
                     if 0 < n and name != pictures[n - 1] and pictures[n - 1] in pictures[n + 1:]]
    from app.pieces.show import CONFUSED, NO_OPENING
    if pictures and pictures[0] in NO_OPENING:       # these four were only checked once the text was written, when no picture could change any more
        problems.append(f"beat 1: {pictures[0]} opens the video on a curve or on codes: a thing of daily life first, or the example's simplest picture")
    problems += [f"{a} and {b} in one video: {why}: keep {b} alone" for (a, b), why in CONFUSED.items() if a in pictures and b in pictures]
    problems += [f"beat {n}: SUMMARY_FLOW is the closing picture, for the last beat only" for n, name in enumerate(pictures[:-1], 1) if name == "SUMMARY_FLOW"]
    if pictures.count("TRANSISTOR_SWITCH") > 1:
        problems.append("TRANSISTOR_SWITCH in two beats: once in the video, off then on in the same beat")
    if not SCENES[0] <= len(beats) <= SCENES[1]:
        problems.append(f"{len(beats)} beats: {SCENES[0]} to {SCENES[1]}, for one minute at least")
    return problems


SETTLE_TRIES = 4


class Stuck(ValueError):
    """No right values: with .most, how many beats each drawing that failed can still carry (0: this example is not for it)."""
    def __init__(self, message, most, missing="", beats=(), limits=()):
        """beats: the numbers of the beats it cannot show, the drawing itself being right for others; limits: the drawings whose EXAMPLE is out of their limits."""
        super().__init__(message)
        self.most, self.missing, self.beats, self.limits = most, missing, tuple(beats), tuple(limits)


def second_chance(exc, pairs, once):
    """({drawing: beats at most}, the rule told to the next plan, the (drawing, beat) that must not come back) after a refusal.
    ONE_BEAT_IS_NOT_THE_VIDEO (r26, 2026-12-27): PAIRS, made for the birthdays, could not show ONE beat (one person against 22) and was forbidden for the whole video, which
    stopped for want of a drawing; BASKET, made for savings, got a price doubling in a year (60 % at most) and was replaced by a table of one line. The first time, only the
    beat or the example changes; the second time, the drawing leaves. once: the drawings refused before (filled here). A true value bent to fit still sends it away at once."""
    most, rules, back = {}, [], set()
    for name, left in exc.most.items():
        if left or name in once or not (exc.beats or name in exc.limits):
            most[name] = left
            rules.append(f"{name} in one beat only" if left else f"{name} cannot show this example: take other drawings of the list")
            continue
        once.add(name)
        mine = [n for n, (p, _) in enumerate(pairs, 1) if p == name and (not exc.beats or n in exc.beats)]
        back |= {pairs[n - 1] for n in mine if exc.beats}      # an example out of the limits: the same sentence may stay, only its values change
        rules.append(f"{name} stays a good drawing of this video, but not for beat {', '.join(map(str, mine))} as written: leave out what it cannot show there, or say it with another drawing" if exc.beats
                     else f"keep {name} and change the EXAMPLE of its beats, so that all its values are inside its limits (an invented example is free; a real figure is never changed: then another drawing)")
    return most, rules, back


CLOSE = """The last picture of a short educational video for a complete beginner has to be corrected. The video's question: {question}
Its one idea: {idea}
What its other drawings show, worked out by the program, exact:
{shown}
The last picture, SUMMARY_FLOW: {doc}
Your last answer: {given}
Refused: {why}
Two or three parts, what led to what. A figure ONLY if it is written in the list above, copied as it is; when none fits, a sign or a word (« ↓ », « 0 », « = », « plus »), never the name of an icon. "symbol": 8 characters at most, spaces included; "label":
24 at most; the drawn "picture" names only if the other drawings showed that very thing, else "symbol". Answer with JSON only: {{"state": {{"parts": [...], "sentence": "..."}}}}"""


def close_again(pictures, found, domain, ask, part, outline):
    """The closing picture alone, asked again with the figures it may write (8 plans of 20 stopped on « 9,50 €, that the video never showed », never told
    which ones it had shown, 2026-12-25). In place."""
    from app.pieces import DRAWN, placed, show
    scenes = [{"scene_id": n, "show": {"piece": p, "state": s}} for n, (p, s) in enumerate(zip(pictures, found), 1)]
    for n, scene in enumerate(scenes):
        others = [s for s in scenes if s is not scene]
        if pictures[n] != "SUMMARY_FLOW" or show.undrawable(others, domain, built=False):
            continue
        wrong = lambda state: show.undrawable([{**scene, "show": {"piece": "SUMMARY_FLOW", "state": state}}], domain, built=False) or show.closing_problems(state, others, domain)      # noqa: E731
        why, state = wrong(found[n]), found[n]
        for _ in range(3):
            if not why:
                break
            shown = "\n".join(f"- {s['show']['piece']}: " + " / ".join(placed.steps_of(s) or [json.dumps(s["show"]["state"], ensure_ascii=False)]) for s in others)
            answer = ask(CLOSE.format(question=part.get("question") or outline.get("question") or "", idea=part.get("idea") or "", shown=shown, doc=DRAWN["SUMMARY_FLOW"].doc,
                                      given=json.dumps(state, ensure_ascii=False), why="; ".join(why)))
            state = answer.get("state") if isinstance(answer, dict) and isinstance(answer.get("state"), dict) else state
            for part_ in [p for p in state.get("parts") or [] if isinstance(p, dict) and p.get("symbol")]:
                part_.setdefault("picture", "symbol")
            why = wrong(state)
            if not why:
                found[n] = scene["show"]["state"] = state


def one_cannon(pictures, found):
    """One cannon through the video, its balls added from scene to scene, the one that goes round last: 1 km/s, then 1 and 7, then 8, refused ten times (trial « satellite »,
    2026-12-25). The speeds that land are the program's to sort: too fast ones are the last ball, that the drawing adds itself."""
    from app.pieces.motion import PIECES, round_speed
    mine = [n for n, p in enumerate(pictures) if p == "CANNON"]
    if len(mine) < 2:
        return
    first = found[mine[0]]
    height = first.get("height", 1000)
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)      # noqa: E731
    if not number(height) or PIECES["CANNON"].problem(dict(first, speeds=[4, 6])):
        return
    lands = lambda n: sorted({v for v in found[n].get("speeds") or [] if number(v) and 0 < v < round_speed(height)})      # noqa: E731
    speeds = sorted(set().union(*map(lands, mine)))[:3] or [4, 6]
    for k, n in enumerate(mine):
        last = k == len(mine) - 1
        state = {**{key: v for key, v in found[n].items() if key not in ("speeds", "height", "turn")}, "speeds": speeds[:1] if len(mine) == 3 and k == 0 else speeds, "height": height, "turn": last}
        if not PIECES["CANNON"].problem(state):
            found[n] = state


STEP_WORDS = 13            # what the voice really says on one step (its limit is 20: placed.TOLD_WORDS_MAX)
THIN = 180                 # words: under it, the drawings have too few steps for one minute (14 steps: a screen that stands still is refused, so the length comes from the steps)


def too_thin(outline):
    """Why the drawings of this plan cannot fill one minute, or None: told to the plan, before a word is written."""
    made = outline.get("drawings") or []
    if room(outline) >= THIN:
        return None
    steps = [len(d.get("steps") or []) or 3 for d in made]      # drawn from its description: room() counts 35 words for it
    counts = ", ".join(f"beat {n} ({d['piece']}): {k} step(s)" for n, (d, k) in enumerate(zip(made, steps), 1))
    return (f"too little to show for a video of one minute: {counts}, {sum(steps)} steps in all, {math.ceil(THIN / STEP_WORDS)} at least. "
            f"Up to {SCENES[1]} beats: add what the SAME idea still needs with another drawing of the list (a second case beside the first, what it changes in daily life, how it is seen or measured), or a drawing with more steps; never the same thing said again")


def length_problems(scenes, outline):
    """The scenes to lengthen when the whole text is under one minute: said scene by scene, so that a revision or the copy-edit never brings it back under."""
    outline = outline or {}
    total = sum(len(str(s.get("narration_text") or "").split()) for s in scenes)
    if not outline.get("series") or not outline.get("drawings") or room(outline) < THIN or total >= WORDS[0]:
        return []
    rows = [(s, len(str(s.get("narration_text") or "").split()), len(s.get("told") or []) or 1) for s in scenes]
    short = [r for r in rows if r[1] < 16 * r[2]] or [min(rows, key=lambda r: r[1] / r[2])]
    return [f"scene {s.get('scene_id')}: {n} words on {k} step(s), and the whole video has {total}, under one minute ({WORDS[0]} at least): about {17 * k} words here, 20 at most on a step: say what is seen, "
            "then why, on the same example; nothing said twice, nothing that is not drawn" for s, n, k in short]


def opening_problems(scenes, outline):
    """The first words are far from the question asked: « les spires du ressort se resserrent » for the lightning and the thunder, named after 40 words only (trial « orage », 2026-12-27)."""
    question = ((outline or {}).get("series") or {}).get("question") if isinstance((outline or {}).get("series"), dict) else None
    told = scenes[0].get("told") if scenes else None
    if not question or not told or not isinstance(told[0], dict):
        return []
    flat = lambda t: unicodedata.normalize("NFD", str(t).lower()).encode("ascii", "ignore").decode()      # noqa: E731
    roots = lambda t: {w[:4] for w in re.findall(r"[a-z]{4,}", flat(t))} - {"pour", "quan", "comm", "avan", "apre", "plus", "moin", "tout", "cett", "dans", "avec", "fait", "fair", "quel", "sont", "cela", "devi"}      # noqa: E731
    first = " ".join(str(t.get("say")) for t in told[:2])
    if roots(question) & roots(first):
        return []
    return [f"style: scene {scenes[0].get('scene_id')} opens on « {str(told[0].get('say'))[:80]} », far from the question « {question} »: its first sentence names what the question is about, then what is on screen as its simple picture"]


def room(outline):
    """The words the drawings of the plan have room for; a scene drawn from its description takes what it needs."""
    made = outline.get("drawings") or []
    return round(sum(STEP_WORDS * len(d.get("steps") or []) or 35 for d in made)) if made else 10 ** 6


def shifted(old, new):
    """[(the figure refused, the one put in its place)] when only its power of ten changed: 340 m/s became 3,4 m/s to fit the drawing, and the voice went on saying 340 (trial « orage »)."""
    flat = lambda v: [float(v)] if isinstance(v, (int, float)) and not isinstance(v, bool) else [n for x in (v if isinstance(v, list) else []) for n in flat(x)]      # noqa: E731
    out = []
    for key in old:
        rows = [(p, q) for p, q in zip(old[key], new[key]) if isinstance(p, dict) and isinstance(q, dict) and p.get("label") and p.get("label") == q.get("label")] if isinstance(old[key], list) and isinstance(new.get(key), list) else []
        out += [(0, q[k]) for p, q in rows for k, v in p.items() if v == 0 and not isinstance(v, bool) and isinstance(q.get(k), (int, float)) and q[k]]      # an electron at rest given the smallest speed allowed (2026-12-27)
        a, b = flat(old[key]), flat(new.get(key))
        for x, y in zip(a, b) if len(a) == len(b) else []:
            if x and y and x != y and abs(math.log10(abs(x / y)) - round(math.log10(abs(x / y)))) < 1e-6 and len(f"{abs(x):.6g}".replace(".", "").strip("0")) > 1:      # 1000 for 10 is an example; 340 for 3,4 is a false figure
                out.append((x, y))
    return out


def in_steps(pictures, found):
    """The same drawing with the same values in several beats: one example told in several times. Its steps are shared between them, the last beat goes to the end."""
    from app.pieces import DRAWN, general
    marks = [json.dumps([p, s], sort_keys=True) for p, s in zip(pictures, found)]
    for mark in dict.fromkeys(m for m in marks if marks.count(m) > 1):
        mine = [n for n, m in enumerate(marks) if m == mark]
        piece, state = pictures[mine[0]], found[mine[0]]
        if piece in general.STEPS and "upto" not in state:
            most = len(general.steps(piece, state))
        elif piece not in DRAWN or piece in ("SUMMARY_FLOW", "TAX_BRACKETS") or "upto" in state or DRAWN[piece].problem(state):
            continue
        else:
            most = len(DRAWN[piece].draw(state, *DRAWN[piece].size)["layers"])
        if most >= len(mine):
            for k, n in enumerate(mine[:-1], 1):
                found[n] = {**state, "upto": max(k, most * k // len(mine))}


def one_siren(pictures, found):
    """One siren through the video: 400 Hz at 30 m/s, then 2 Hz at 100 m/s in the next scene, because « other values » were asked of the same drawing twice (trial « sirene »,
    2026-12-26). The first moving one gives its note, its speed and its name; the other scene shows it standing still, first: the comparison the drawing is for."""
    from app.pieces import DRAWN
    mine = [n for n, p in enumerate(pictures) if p == "DOPPLER"]
    good = next((found[n] for n in mine if not DRAWN["DOPPLER"].problem(found[n]) and found[n]["speed"]), None)
    if len(mine) != 2 or not good:
        return
    for n, speed in zip(mine, (0, good["speed"])):
        found[n] = {**good, "speed": speed}


def other_buyers(pictures, states):
    """The same buyers counted as dots, then on a demand line that says another number: 25 ready to pay 3 € in one scene, 40 on the line of the next (trial « rarete », 2026-12-27; nobody saw it)."""
    dots = [(float(m[1].replace(",", ".")), g["count"]) for p, s in zip(pictures, states) if p == "POPULATION" for g in s.get("groups") or [] if isinstance(g, dict) and isinstance(g.get("count"), (int, float))
            and re.search(r"pr[êe]te?s?\b|pai|ach[èe]t", str(g.get("label")), re.I) and (m := re.search(r"(\d+(?:,\d+)?) ?(?:€|euros?)", str(g.get("label")))) and not re.search(r"renonc|refus|pas\b|plus\b", str(g["label"]), re.I)]
    for n, (p, s) in enumerate(zip(pictures, states), 1):
        line = s.get("demand") if p == "MARKET" else None
        if not (isinstance(line, list) and len(line) == 2 and all(isinstance(v, (int, float)) for v in line) and line[1] > 0):
            continue
        odd = [(price, count, (line[0] - price) / line[1]) for price, count in dots if abs((line[0] - price) / line[1] - count) > 0.06 * max(count, 10)]
        if odd:
            points = sorted(set(dots))
            fit = ""
            if len({c for _, c in points}) >= 2 and points[-1][1] < points[0][1]:
                slope = (points[-1][0] - points[0][0]) / (points[0][1] - points[-1][1])
                fit = f' ("demand": [{points[0][0] + slope * points[0][1]:.4g}, {slope:.4g}] goes through them)'
            return [f"beat {n}: MARKET is not the same example as the dots: at {price:g} €, {count:g} buyers there, {max(0, on):.0f} on its demand line{fit}: the same buyers in both" for price, count, on in odd[:1]]
    return []


def docs_for(domain, names):
    from app.pieces import show
    return show.docs_of(domain, dict.fromkeys(names)) if names else ""


def too_many(problems, pictures):
    """{drawing: beats it can still carry} after its values were refused to the end."""
    most = {}
    for w in problems:
        n = int((re.search(r"beat (\d+)", w) or [0, 0])[1])
        name = pictures[n - 1] if 1 <= n <= len(pictures) else None
        if name and name != "SUMMARY_FLOW":
            most[name] = 1 if "the same drawing" in w and name not in most else most.get(name, 0) if "the same drawing" in w else 0
    return most

SETTLE = """You choose the values of the ready drawings of a short educational video for a complete beginner, BEFORE its voice is written.
The video's question: {question}
Its one idea: {idea}
Its beats, each with its drawing:
{beats}
What the drawings take (their "initial_state") and draw, step by step (never answer their "step": it is played by the program):
{docs}
Rules: one same example through the whole video, simple round figures, the units the drawing asks for; each beat shows ONE thing more than the one before. The same drawing in two beats keeps the SAME values, and goes further: "upto": n in its state draws only its
first n steps (a first beat "upto": 2, the next one without it; any drawing takes it); other values only when the beat compares two cases, and says so. A REAL figure of the subject (a speed, a voltage, a chance, a price) is never replaced by another one to fit a drawing (340 m/s drawn at 3.4 m/s; a chance of 50.7 % drawn as a coin): when a drawing refuses the true value or cannot show the beat, answer for that beat {{"beat": n, "impossible": "why"}} instead of a state, another drawing will be found; only the options that serve the beat (a small state is right). SUMMARY_FLOW, the last picture: two to four of its own small pictures ("picture" ONLY among the
names of its notes; "symbol" with a short text for anything else), what led to what, with the example's own figures.
{notes}Answer with JSON only: {{"drawings": [{{"beat": 1, "state": {{...}}}}]}}, one for each beat, in order."""

SEEN = """These values are accepted. Here is what each drawing will really draw and write, worked out by the program; the voice will have to tell all of it, in this order:
{steps}
Look at it as the viewer: does each one show its beat, and nothing the idea does not need (an area, a formula, a figure too many)? If yes, answer the same drawings again; else correct them, only where needed.
"""


PROMISE = """You compare the plan of a short educational video for a complete beginner with what its drawings will REALLY show, worked out by the program. No other picture will be on screen.
The video's question: {question}
Its one idea: {idea}
The beats, and what the drawing of each one shows, step by step:
{beats}
1. "beats": each beat written again, one sentence, in French, same order, same number: ONLY what its drawing shows and what that reveals. Leave out every thing, person, place, gesture or figure that is not drawn (shops facing each other over two curves, a security gate
over dots): the reviewer refuses whatever a beat promises and the picture does not show.
2. "missing": "" in most cases. Only when the very thing the ANSWER rests on is drawn in none of them (an ear that hurts, and no eardrum anywhere), name it: what should be seen, in a few words. A setting, an example or a comparison is never missing.
3. "other_example": "" if the drawings tell ONE example; else what does not agree (ten people in one drawing, five in the next; 500 € then 506 €), with the figures to keep. A comparison of two cases that says so is right.
Answer with JSON only: {{"beats": ["..."], "missing": "", "other_example": ""}}"""


def promised(outline, pictures, states, part, ask, doubts=None):
    """What the plan says against what is drawn: its beats kept the shops, the eardrum and the ten employees no picture had, and no revision could draw them
    (4 subjects of 6, 2026-12-26). {"beats", "missing", "other_example"}, or {} when the answer does not hold."""
    from app.pieces import placed
    drawn = [(" / ".join(t) if t else json.dumps(s, ensure_ascii=False)) + (f"\n   what it looks like (general notice; only the steps above exist): {look}" if (look := placed.notice(p, s)) else "")
             for p, s, t in zip(pictures, states, all_steps(pictures, states))]
    asked = PROMISE.format(question=part.get("question") or outline.get("question") or "", idea=part.get("idea") or "",
                           beats="\n".join(f"{n}. {b}\n   DRAWN ({p}): {d}" for n, (p, b, d) in enumerate(zip(pictures, outline["learning_outline"], drawn), 1)))
    right = lambda a: isinstance(a, dict) and isinstance(a.get("beats"), list) and len(a["beats"]) == len(pictures) and all(isinstance(b, str) and b.strip() for b in a["beats"])      # noqa: E731
    answer = ask(asked)
    if not right(answer):
        return {}
    odd = doubts(answer["beats"], drawn) if doubts else []            # a second look, by a model that only decides (app/agent/decide.py)
    if odd:
        print(f"--- series: beat(s) {[n + 1 for n in odd]} written again, they name what is not drawn: {[answer['beats'][n] for n in odd]}", file=sys.stderr, flush=True)
        again = ask(asked + f"\nYour answer:\n{json.dumps(answer, ensure_ascii=False)}\nBeat(s) {', '.join(str(n + 1) for n in odd)} may still name something that is not drawn: compare them word by word with DRAWN, and write them again with only what is there.")
        answer = {**answer, "beats": again["beats"]} if right(again) else answer
    beats = answer["beats"]
    return {"beats": [b.strip() for b in beats], **{k: str(answer.get(k) or "").strip() for k in ("missing", "other_example")}}


def all_steps(pictures, states):
    """The steps of each drawing, those of an earlier one of the video joined in its first step (placed.mark_seen)."""
    from app.pieces import placed
    scenes = placed.mark_seen([{"show": {"piece": p, "state": s}} for p, s in zip(pictures, states)])
    return [placed.due(s) or [] for s in scenes]


def settle(outline, domain, ask, part=None, doubts=None):
    """outline["drawings"]: [{"piece", "state", "steps"}], one for each beat, valid, before a word is written (2026-12-25: the writer chose the values with the words, learnt
    afterwards what they draw, and wrote again and again on a drawing it had never seen: most of the trials' revisions came from there)."""
    from app.pieces import DRAWN, placed, show
    part, pictures = part or {}, outline["pictures"]
    lesson = part                          # (« part » is used again below)
    docs = show.docs_of(domain, dict.fromkeys(pictures))
    prompt = lambda notes: SETTLE.format(question=part.get("question") or outline.get("question") or "", idea=part.get("idea") or "", docs=docs, notes=notes,      # noqa: E731
                                         beats="\n".join(f"{n}. {p}: {b}" for n, (p, b) in enumerate(zip(pictures, outline["learning_outline"]), 1)))

    known = lambda piece, state: {k: v for k, v in state.items() if piece not in DRAWN or k == "upto" or f'"{k}"' in DRAWN[piece].doc}      # noqa: E731 (« lamp_state »: invented, and the reviewer asked for it)

    def read(answer):
        rows = answer.get("drawings") if isinstance(answer, dict) else None
        rows = [r if isinstance(r, dict) else {} for r in rows or []]
        if len(rows) == len(pictures) + 1 and "SUMMARY_FLOW" not in pictures and "SUMMARY_FLOW" in show.docs_of(domain, ["SUMMARY_FLOW"]) and len(rows) <= SCENES[1] and isinstance((rows[-1].get("state") or {}).get("parts"), list):
            pictures.append("SUMMARY_FLOW")              # told of a closing picture, it adds one the plan had left out (three runs stopped on « 4 drawings for 3 beats », 2026-12-25)
            outline["learning_outline"].append(f"What the video showed, in one picture: {part.get('idea') or 'its idea'}")
        states = [r.get("state") if isinstance(r.get("state"), dict) else r.get("initial_state") for r in rows]
        states = [s["initial_state"] if isinstance(s, dict) and isinstance(s.get("initial_state"), dict) else s for s in states]      # {"drawing": "TABLE", "initial_state": {...}}
        if len(states) > len(pictures):
            by = {r.get("beat"): s for r, s in zip(rows, states)}
            states = [by[n] for n in range(1, len(pictures) + 1)] if set(range(1, len(pictures) + 1)) <= set(by) else states[:len(pictures)]
        states = [{k: v for k, v in (s if isinstance(s, dict) else {}).items() if k != "step"} for s in states]
        if compares({"question": (outline.get("series") or {}).get("question") or outline.get("question") or (lesson or {}).get("question")}):      # two things side by side: an arrow would say that one causes the other
            states = [{**s, "parts": [{**p, "apart": True} if isinstance(p, dict) else p for p in s["parts"]]} if p_ == "SUMMARY_FLOW" and isinstance(s.get("parts"), list) else s for p_, s in zip([*pictures, "SUMMARY_FLOW"], states)]
        refused = {pictures[r["beat"] - 1]: str(r["impossible"]) for r in rows if r.get("impossible") and isinstance(r.get("beat"), int) and 1 <= r["beat"] <= len(pictures) and pictures[r["beat"] - 1] != "SUMMARY_FLOW"}
        if refused:
            raise Stuck("; ".join(f"{p} cannot show this: {why}" for p, why in refused.items())[:900], dict.fromkeys(refused, 0), beats=[r["beat"] for r in rows if r.get("impossible") and isinstance(r.get("beat"), int)])
        for part_ in [q for s in states for q in (s.get("parts") if isinstance(s.get("parts"), list) else []) if isinstance(q, dict) and q.get("symbol")]:
            part_.setdefault("picture", "symbol")
        return [known(p, s) for p, s in zip(pictures, states)] if len(states) == len(pictures) else states

    def wrong(states):
        if len(states) != len(pictures):
            return [f"{len(states)} drawings for {len(pictures)} beats: one for each, in order"]
        scenes = [{"scene_id": n, "show": {"piece": p, "state": s}} for n, (p, s) in enumerate(zip(pictures, states), 1)]
        problems = [w.replace("scene ", "beat ", 1) + f"; you gave {json.dumps(scenes[int(re.search(r'[0-9]+', w).group()) - 1]['show']['state'], ensure_ascii=False)[:300]}"
                    for w in show.undrawable(scenes, domain, built=False)]
        marks = [json.dumps([p, s], sort_keys=True) for p, s in zip(pictures, states)]
        closing = [(n, s) for n, (p, s) in enumerate(zip(pictures, states), 1) if p == "SUMMARY_FLOW"]
        for n, state in closing:                         # refused once written, when nobody could change it any more (a switch and a lamp to close a video on the central bank)
            problems += [f"beat {n}: {w}" for w in show.closing_problems(state, [s for s in scenes if s["scene_id"] != n], domain)]
        problems += [w.replace("scene ", "beat ", 1) for w in placed.repeated_table(scenes)] + loan_table(pictures, states)
        prices = [(n, s) for n, (p, s) in enumerate(zip(pictures, states), 1) if p == "PERCENT_STEPS" and isinstance(s.get("changes"), list)]
        for (m, a), (n, b) in zip(prices, prices[1:]):   # +20 % in one scene, then −20 % first in the next: « notre prix de 80 euros », that nobody had seen (2026-12-25)
            if b.get("start") != a.get("start") or b["changes"][:len(a["changes"])] != a["changes"]:
                problems.append(f"beat {n}: PERCENT_STEPS goes on from beat {m}: the same \"start\", and its \"changes\" first ({a.get('start')}, {a['changes']}), then the new one")
        problems += other_buyers(pictures, states)
        lines = [(n, s) for n, (p, s) in enumerate(zip(pictures, states), 1) if p == "CODE_RUN"]
        order = [k for k in ("translate", "board", "bits", "run") if k in [s.get("kind", "translate") for _, s in lines]]
        if [s.get("kind", "translate") for _, s in lines] != order or len({(s.get("a", 2), s.get("b", 3), s.get("op", "+")) for _, s in lines}) > 1:
            problems.append(f"beat {lines[0][0]}: CODE_RUN follows ONE line of code: the same \"a\", \"b\" and \"op\" in its beats, and its kinds once each, in this order: translate, board, bits, run")
        return problems + [f"beat {n}: the same drawing with the same values as beat {marks.index(m) + 1}: the same values, and \"upto\" smaller in the first one: how many of its steps are drawn" for n, m in enumerate(marks, 1) if marks.index(m) < n - 1]

    states, notes, looked, tries, opened, refused = [], "", False, 0, None, []
    for _ in range(SETTLE_TRIES + 1):
        found = read(ask(prompt(notes)))
        problems = wrong(found)
        for w in problems if tries else []:              # refused again: an option its own reason names is left out when the drawing is right without it (« endless », one letter too long, four times)
            n = int((re.search(r"beat (\d+)", w) or [0, 0])[1])
            if n and found[n - 1:] and pictures[n - 1] in DRAWN:
                for key in [k for k, v in found[n - 1].items() if f'"{k}"' in w.split("; you gave")[0] and (isinstance(v, (bool, str)) or v is None)]:      # never a figure of the example: a million doors became the drawing's own dice
                    less = {k: v for k, v in found[n - 1].items() if k != key}
                    if DRAWN[pictures[n - 1]].problem(found[n - 1]) and not DRAWN[pictures[n - 1]].problem(less):
                        found[n - 1] = less
        if len(found) == len(pictures):        # the same picture twice: each time one thing more, in the order the drawing itself has (three runs stopped there, 2026-12-25)
            for piece, stages in show.STAGES.items():
                mine = [n for n, p in enumerate(pictures) if p == piece]
                marks = [json.dumps(found[n], sort_keys=True) for n in mine]
                if len(set(marks)) < len(marks):
                    for k, n in enumerate(mine):
                        grown = {**found[n], **stages[k + len(stages) - len(mine) if k else 0]} if len(mine) <= len(stages) else found[n]
                        found[n] = grown if not DRAWN[piece].problem(grown) else found[n]
        if len(found) == len(pictures):
            in_steps(pictures, found)
        if tries and len(found) == len(pictures):        # still the same twice: the first one takes one value less, the next adds it
            marks = [json.dumps([p, s], sort_keys=True) for p, s in zip(pictures, found)]
            for n, m in enumerate(marks):
                first = marks.index(m)
                if first < n and marks.count(m) == 2 and pictures[n] in DRAWN:
                    for key in [k for k, v in found[n].items() if isinstance(v, list) and len(v) > 1 and k != "parts"]:
                        less = {**found[n], key: found[n][key][:-1]}
                        if not DRAWN[pictures[n]].problem(less):
                            found[first] = less
                            break
        if tries and len(found) == len(pictures):        # the same picture twice, asked once already: one beat (three angles measured twice, and the run stopped there)
            marks = [json.dumps([p, s], sort_keys=True) for p, s in zip(pictures, found)]
            twice = [n for n, m in enumerate(marks) if m in marks[:n]]
            if twice and len(marks) - len(twice) >= SCENES[0]:
                print(f"--- series: beat(s) {[n + 1 for n in twice]} joined to the same picture before", file=sys.stderr, flush=True)
                for n in reversed(twice):
                    first, beats = marks.index(marks[n]), outline["learning_outline"]
                    beats[first] = f"{beats[first]} {beats[n]}"
                    del pictures[n], beats[n], found[n]
        if len(found) == len(pictures):
            for piece, state in zip(pictures, found):
                if piece == "PRIME_SIEVE" and isinstance(state.get("n"), int) and state["n"] < 20:
                    state["n"] = 20                      # its smallest grid
            one_cannon(pictures, found)
            one_siren(pictures, found)
            loan_as_said(outline, pictures, found)
            one_loan(pictures, found)
            for state in [f for p, f in zip(pictures, found) if p == "SUMMARY_FLOW"]:
                for part in [q for q in state.get("parts") or [] if isinstance(q, dict) and q.get("picture") == "bars"]:
                    amount = re.fullmatch(r"(\d[\d ]{0,6}(?:,\d+)?(?: ?[€%])?) ([^\d]{3,})", str(part.get("label")).strip())
                    if amount:                           # « 23 personnes » under four growing bars: the figure itself
                        part.update(picture="symbol", symbol=amount[1], label=amount[2])
        if len(found) == len(pictures):                  # a drawing that grows from beat to beat: ONE example, each time further, to its end (20 € already there in the next scene; 23 people, their chance never shown)
            for piece, kind, stages in show.growing():
                mine = [n for n, p in enumerate(pictures) if p == piece and kind in (None, found[n].get("kind", show.STAGES[piece][0].get("kind")))]
                if not mine or DRAWN[piece].problem(found[mine[0]]):
                    continue
                base, steps_ = {k: v for k, v in found[mine[0]].items() if k != "upto"}, [found[n].get("upto") or stages[-1]["upto"] for n in mine]
                if len(mine) <= len(stages) and any(b <= a for a, b in zip(steps_, steps_[1:])):
                    steps_ = [stages[k + len(stages) - len(mine) if k else 0]["upto"] for k in range(len(mine))]
                if piece in ("PAIRS", "MONEY_PRINT", "TRANSISTOR_TAP", "TIDE_PULL", "THREE_DOORS", "EVAPORATION", "HEAT_PUMP", "HIGH_LOW", "RAINDROP", "PIXEL_MIX"):      # their last step is the answer
                    steps_[-1] = stages[-1]["upto"]
                for n, upto in zip(mine, steps_):
                    grown = {**base, "upto": upto}
                    found[n] = grown if not DRAWN[piece].problem(grown) else found[n]
        if len(found) == len(pictures):
            as_drawn(pictures, found)
            close_again(pictures, found, domain, ask, part, outline)
        before, problems, tries = [w.split("; you gave")[0] for w in problems], wrong(found), tries + 1
        if opened is None:
            opened = [(w, dict(s)) for w, s in ((next((w for w in problems if w.startswith(f"beat {n}:") and "cannot be drawn this way" in w), None), s) for n, s in enumerate(found, 1))]
        elif not problems and len(opened) == len(found):
            bent = {pictures[n]: f"{was} became {now}" for n, ((why, old), new) in enumerate(zip(opened, found)) if why for was, now in shifted(old, new)}
            if bent:
                raise Stuck("; ".join(f"{p}: the true value was changed to fit the drawing ({how})" for p, how in bent.items())[:900], dict.fromkeys(bent, 0))
        if problems:
            if looked:                     # its second thoughts are wrong: the first ones, valid, stay, with their own pictures and beats (one more, or one joined, since)
                pictures[:], outline["learning_outline"][:] = kept
                break
            print(f"--- series: the drawings' values asked again: {problems}", file=sys.stderr, flush=True)
            if tries > 2 and [w.split("; you gave")[0] for w in problems] == before:
                break                      # the same refusal again: this drawing cannot carry it, another plan
            notes = f"Your last answer: {json.dumps(found, ensure_ascii=False)}\nIt had to be fixed, keep the rest: " + "; ".join(problems) + "\n"
            notes += "Already refused before, never come back to it: " + "; ".join(refused) + "\n" if refused else ""      # the third answer was the first one again (2026-12-28)
            refused += [w for w in (p.split("; you gave")[0] for p in problems) if w not in refused]
            continue
        states, kept = found, (list(pictures), list(outline["learning_outline"]))
        if looked:
            break
        looked, steps = True, "\n".join(f"{n}. {p}: " + " / ".join(t or ["as its notes say"]) for n, (p, t) in enumerate(zip(pictures, all_steps(pictures, states)), 1))
        odd = [n for n, t in enumerate(all_steps(pictures, states), 1) if len(re.findall(r"\d,\d", " ".join(t))) > 2]
        steps += f"\nBeat(s) {', '.join(map(str, odd))}: many figures with decimals to say aloud: rounder values if the drawing can (its notes give another way to set it)." if odd else ""
        if room({"drawings": [{"steps": t} for t in all_steps(pictures, states)]}) < THIN and "SUMMARY_FLOW" not in pictures and len(pictures) < SCENES[1]:
            closing = show.docs_of(domain, ["SUMMARY_FLOW"])
            steps += f"\nToo few steps in all for a video: answer one drawing MORE, the last one, SUMMARY_FLOW ({{\"beat\": {len(pictures) + 1}, \"state\": {{\"parts\": ...}}}}): {closing}" if closing else ""
        apart = promised(outline, pictures, states, lesson, ask).get("other_example")
        steps += f"\nThe drawings do not tell the same example: {apart}. Correct the values so that they do." if apart else ""
        notes = f"Your last answer: {json.dumps(states, ensure_ascii=False)}\n" + SEEN.format(steps=steps)
    if not states and len(found) == len(pictures):       # only the closing picture is still wrong: its wrong parts are left out
        for n, (p, s) in enumerate(zip(pictures, found)):
            if p == "SUMMARY_FLOW" and isinstance(s.get("parts"), list):
                others = [{"scene_id": k, "show": {"piece": q, "state": t}} for k, (q, t) in enumerate(zip(pictures, found)) if k != n]
                right, kinds = [part_ for part_ in s["parts"] if not show.closing_problems({"parts": [part_]}, others, domain)], []
                s["parts"] = [part_ for part_ in right if part_.get("picture") == "symbol" or not (part_.get("picture") in kinds or kinds.append(part_.get("picture")))]
        states = found if not wrong(found) else []
        if not states and pictures[-1] == "SUMMARY_FLOW" and len(pictures) > SCENES[0] and not show.undrawable([{"scene_id": 1, "show": {"piece": p, "state": s}} for p, s in zip(pictures[:-1], found)], domain, built=False):
            print("--- series: the closing picture left out, the last drawing gives the answer", file=sys.stderr, flush=True)
            last, beats = pictures.pop(), outline["learning_outline"]
            beats[-2:] = [f"{beats[-2]} {beats[-1]}"]
            states = found[:-1] if not wrong(found[:-1]) else []
            if not states:
                pictures.append(last)
    if not states:
        raise Stuck(("the drawings of this part have no right values: " + "; ".join(problems))[:900], too_many(problems, pictures), limits=[p for p, left in too_many(problems, pictures).items() if not left])
    said = promised(outline, pictures, states, lesson, ask, doubts)
    if said.get("missing"):
        raise Stuck(f"no drawing shows what the answer rests on: {said['missing']}"[:600], {}, said["missing"])
    outline["learning_outline"] = said.get("beats") or outline["learning_outline"]
    outline["scene_count_target"] = len(pictures)       # a beat joined to another: the writer still wrote its scene, the pictures fell on the wrong ones and the run stopped (2026-12-25)
    for old in (part or {}).get("kept") or []:
        states = [dict(old["state"]) if same_picture(old, {"piece": p, "state": s}) else s for p, s in zip(pictures, states)]
    outline["drawings"] = [{"piece": p, "state": s, "steps": t} for p, s, t in zip(pictures, states, all_steps(pictures, states))]
    return outline


def made_note(outline):
    """What the writer is told of the pictures already made."""
    from app.pieces import placed
    made = outline.get("drawings")
    if not made:
        return ""
    looks = lambda d: (lambda t: f"\n   what these steps look like (its general notice; only the steps listed exist): {t}" if t else "")(placed.notice(d["piece"], d["state"]))      # noqa: E731
    return ("\nTHE PICTURES OF THIS VIDEO ARE ALREADY MADE. One scene for each, in this order, no other one; copy its \"piece\" and \"state\" in the scene's \"show\". The voice is written ON "
            "the picture: it tells every step, in this order, each in its own short sentence, with the figures written there (and no other figure), and names nothing that is not drawn "
            "(no arrow, no colour, no object, no other gesture: what is folded on screen is never « déchiré »). « Voici », « regarde », « on voit » go ONLY with something of the steps below: the example's own object, when it is not drawn, is named without being shown (« un pantalon vaut 100 euros », never « voici un pantalon »; « un mètre à parcourir », never « voici une porte »), and no character is made to act on a graph. A unit or a technical word the viewer may not know comes with what it measures, in three or four plain words, the first time (« 100 microfarads, la taille du réservoir »). What a step gives as already there was seen before: one word of it at most.\n"
            "WRITE EACH SCENE STEP BY STEP: \"told\": [{\"step\": 1, \"say\": \"one or two short sentences\"}, {\"step\": 2, \"say\": \"...\"}]: what is said while this step is what has just appeared. The program shows a step "
            "exactly when its first passage starts, and makes the narration of the passages, one after the other: write it only there. Every step below has at least one passage, in this order; an opening, a remark or the "
            "question goes with the step on screen then. 20 words at most on one step. Step 0, when there is one, is what an earlier scene showed, still there: say nothing on it, or one short sentence that names nothing new; what is new is said on step 1:\n"
            + "\n".join(f"scene {n}: {d['piece']} {json.dumps(d['state'], ensure_ascii=False)}\n   its steps: " + (placed.listed(d["steps"]) or "one picture") + looks(d)
                        for n, d in enumerate(made, 1)) + "\n")


def paired(scenes, made):
    """As many scenes as pictures: those whose own picture is the one planned, in order; the ones too many are left out."""
    from itertools import combinations
    named = lambda s: ((s.get("show") or {}).get("piece") if isinstance(s, dict) else None)      # noqa: E731
    if len(scenes) > 12:
        return scenes
    keep = max(combinations(range(len(scenes)), len(made)), key=lambda c: sum((named(scenes[i]) == d["piece"]) + 0.1 * bool(isinstance(scenes[i], dict) and scenes[i].get("told"))
                                                                              for i, d in zip(c, made)))
    if len(keep) < len(scenes):
        print(f"--- series: scene(s) {[i + 1 for i in range(len(scenes)) if i not in keep]} without a picture of the plan left out", file=sys.stderr, flush=True)
    return [scenes[i] for i in keep]


def add_needed(scene):
    """The sentences a drawing cannot do without and brings itself ("add": [(words that say it, step, sentence)]): « le processeur ne comprend pas ce texte » was asked for five times and
    never written, another rule forbidding to say what a thing is not (2026-12-27)."""
    from app.pieces import DRAWN, placed
    piece, state = DRAWN.get(scene["show"]["piece"]), scene["show"].get("state") or {}
    if piece is None or piece.problem(state) or not scene.get("told"):
        return
    for words, step, sentence in piece.draw(state, *piece.size).get("add") or []:
        at = [t for t in scene["told"] if t["step"] == step]
        if at and not re.search(words, str(scene.get("narration_text")), re.I):
            at[-1]["say"] = f"{at[-1]['say']} {sentence}"
            placed.join_told(scene)


def same_picture(old, new):
    """The same drawing, of the same kind (the closing picture is one a video)."""
    return old["piece"] == new["piece"] and (old["state"].get("kind"), old["state"].get("upto")) == (new["state"].get("kind"), new["state"].get("upto"))


def keep(channel_id, question, scene_ids):
    """The scenes of the last video that its next making takes again word for word (the user, 2026-12-27: « garde les scènes déjà bonnes »): the whole text was written again each time, and
    what was good was lost. No scene: nothing is kept any more. Returns how many are kept."""
    from app.agent import INSTANCE_DIR
    folder = os.path.join(INSTANCE_DIR, channel_id)
    with open(os.path.join(folder, "script.json"), encoding="utf-8") as f:
        script = json.load(f)
    if (script.get("series") or {}).get("question") != question:
        raise ValueError(f"the last video of {channel_id} is not « {question} »")
    kept = [{"piece": s["show"]["piece"], "state": s["show"]["state"], "told": s["told"]} for s in script["scenes"] if s.get("scene_id") in scene_ids and s.get("told")]
    with open(os.path.join(folder, FILE), encoding="utf-8") as f:
        saved = json.load(f)
    for part in [p for one in saved["series"] for p in one["parts"] if p["question"] == question]:
        part.pop("kept", None)
        if kept:
            part["kept"] = kept
    with open(os.path.join(folder, FILE), "w", encoding="utf-8") as f:
        json.dump(saved, f, ensure_ascii=False, indent=2)
    return len(kept)


def impose(script, outline):
    """The pictures made with the plan put in the writer's scenes, whatever it answered; a script with another number of scenes is left as it is (made_problems says it)."""
    from app.pieces import DRAWN, choice, placed
    made, scenes = outline.get("drawings"), (script or {}).get("scenes")
    if made and isinstance(scenes, list) and len(scenes) > len(made):
        scenes = script["scenes"] = paired(scenes, made)
    if made and isinstance(scenes, list) and len(scenes) == len(made):
        for scene, d in zip(scenes, made):
            if isinstance(scene, dict):
                placed.join_told(scene)
                scene["show"] = {**(scene["show"] if isinstance(scene.get("show"), dict) else {}), "piece": d["piece"], "state": d["state"]}
                scene["show"].setdefault("need", choice.need_of(d["piece"])[0])          # left out, asked again six times: it is known from the picture
                scene["show"].setdefault("sees", " / ".join(d.get("steps") or []) or d["piece"])
                if scene["show"].get("need") not in choice.need_of(d["piece"]):      # chosen with the plan: only its label was wrong
                    scene["show"]["need"] = "happens" if "happens" in choice.need_of(d["piece"]) else choice.need_of(d["piece"])[0]
        for scene, d in zip(scenes, made):                # the scenes the user liked, word for word: their voice is paid for already
            for old in (outline.get("series") or {}).get("kept") or []:
                if isinstance(scene, dict) and same_picture(old, d):
                    scene["told"] = [dict(t) for t in old["told"]]
                    placed.join_told(scene)
        question = str((outline.get("series") or {}).get("question") or "").strip()
        if question and isinstance(scenes[0], dict) and scenes[0].get("told"):
            question_first(scenes[0], question)
        for scene in [s for s in scenes if isinstance(s, dict)]:
            add_needed(scene)
    return announced(script, outline)


def spoken_question(question):
    """« Comment le processeur lit un programme ? » has the words of a statement, and the voice read it as one (2026-12-27): « Comment est-ce que le processeur lit un programme ? »."""
    found = re.match(r"\s*(comment|pourquoi|quand|où|combien) (?=(?:les?|la|des?|du|une?|ces?|cette|cet|on|mon|son|sa|ses|nos|notre|deux|trois|plusieurs)\b|l['’])", str(question), re.I)
    if not found or re.search(r"\w-(?:t-)?(?:il|elle|on|ils|elles|ce)\b|est-ce", question, re.I):
        return question
    return f"{question[:found.end()]}est-ce {"qu'" if question[found.end():found.end() + 1].lower() in 'aeiouéèêh' else 'que '}{question[found.end():]}"


def question_first(scene, question):
    """The question asked on the first image, before the explanation. Left out by the writer, the program wrote it as the scene's last words: « Comment le processeur lit un programme ? »
    came at 14 s, once the translation was told (2026-12-27). A question written further than the second passage comes back there too."""
    from app.pieces import placed
    told = scene["told"]
    late = next((k for k, t in enumerate(told) if "?" in t["say"]), None)
    if late is not None and (late < 2 or scene.get("film")):
        return
    if late is not None:
        asked = re.search(r"[^.!?…]*\?", told[late]["say"])
        rest = " ".join((told[late]["say"][:asked.start()] + " " + told[late]["say"][asked.end():]).split())
        if not re.search(r"\w", rest):                   # this step has no other words: left where it is
            return
        told[late]["say"], question = rest, asked[0].strip()
    question = spoken_question(question)
    told[0]["say"] = f"{told[0]['say']} {question if question.endswith('?') else question + ' ?'}"
    placed.join_told(scene)


def announced(script, outline):
    """The last scene announces the next video: asked for in every script, forgotten in five trials of sixteen (2026-12-25), so the program writes it. The next video's
    question asked bare (« Comment le circuit décide-t-il ? », no word of a next video) becomes the announcement."""
    from app.pieces import placed
    after, scenes = str((outline.get("series") or {}).get("next_question") or "").strip(), (script or {}).get("scenes") or []
    last = scenes[-1] if scenes and isinstance(scenes[-1], dict) else {}
    if not after or not last.get("told") or re.search(r"prochaine|la suite|(?:partie|vidéo) suivante", str(last.get("narration_text")), re.I):
        return script
    letters = lambda t: re.sub(r"\W+", " ", t.lower()).strip()      # noqa: E731
    end = last["told"][-1]
    if letters(end["say"]).endswith(letters(after)):
        end["say"] = re.sub(r"[^.!?…]*\?\s*$", "", end["say"]).strip()
    after = spoken_question(after)
    end["say"] = f"{end['say']} Dans la prochaine vidéo : {after[0].lower() + after[1:] if after[1:2] in " '’" or after[1:2].islower() else after}{'' if after.endswith('?') else ' ?'}".strip()
    placed.join_told(last)
    return script


MONTHS = "Mensualité du mois "


def as_drawn(pictures, found):
    """The closing picture writes a figure as the video drew it: « 482 Hz » and « 405 Hz » after 482,6 and 404,3 (a revision for it, 2026-12-26)."""
    from app.pieces import DRAWN, figures
    from app.pieces.draw import fr
    drawn = {n for p, s in zip(pictures, found) if p != "SUMMARY_FLOW" for n in figures.drawn_numbers({"scene_id": 1, "show": {"piece": p, "state": s}}) or []}
    for state in [s for p, s in zip(pictures, found) if p == "SUMMARY_FLOW"]:
        for part in [q for q in state.get("parts") or [] if isinstance(q, dict) and isinstance(q.get("symbol"), str)]:
            whole = re.fullmatch(r"(\d{2,4})( ?\D{0,5})", part["symbol"].strip())
            near = [n for n in drawn if whole and n != round(n) and abs(n - int(whole[1])) < 1 and abs(n - int(whole[1])) < 0.005 * n]
            if whole and float(whole[1]) not in drawn and len(near) == 1:
                exact = {**part, "symbol": f"{fr(near[0], 5)}{whole[2]}"}
                if not DRAWN["SUMMARY_FLOW"].problem({**state, "parts": [exact if q is part else q for q in state["parts"]]}):
                    part.update(exact)


def loan_as_said(outline, pictures, found):
    """« 10 % de 100 € : 10 € d'intérêts la première année » beside a loan paid back every month, that costs 5,50 € (trial « crédit », refused three times, 2026-12-25): paid once a year, both are right."""
    text = " ".join(str(line) for line in outline.get("learning_outline") or []).replace("\u202f", " ").replace("\xa0", " ")
    for n, (piece, state) in enumerate(zip(pictures, found)):
        if piece == "LOAN" and isinstance(state, dict) and not state.get("payments") and all(isinstance(state.get(k), (int, float)) for k in ("amount", "rate", "years")):
            first = round(state["amount"] * state["rate"] / 100, 2)
            said = f"{first:,.2f}".removesuffix(".00").replace(",", " ").replace(".", ",")
            if state["amount"] <= 10000 and re.search(rf"(?<![\d,]){re.escape(said)}(?:,0+)? ?(?:€|euros?)[^.]{{0,25}}intérêt|intérêts?[^.]{{0,30}}?(?<![\d,]){re.escape(said)}(?:,0+)? ?(?:€|euro)", text):
                found[n] = {**state, "payments": "year"}


def one_loan(pictures, found):
    """A loan's payment split in interest and capital is worked out from the loan drawn before it (trial « crédit », 2026-12-25: 8,38 € a month, then 10 € in
    the next scene, refused four times). The first month, then halfway: the interest has visibly gone down."""
    from app.pieces import DRAWN
    from app.pieces.daily import loan_numbers
    loan = next((s for p, s in zip(pictures, found) if p == "LOAN" and not DRAWN["LOAN"].problem(s)), None)      # before it too: 1 000 € a month, then 993,55 € (five revisions, 2026-12-26)
    split = [n for n, (p, s) in enumerate(zip(pictures, found)) if p == "AMOUNT_SPLIT" and re.search(r"mensualit", str(s.get("whole")), re.I)] if loan and loan.get("payments") != "year" else []
    for k, n in enumerate(split):
        asked = re.search(r"\d+", str(found[n].get("whole")))
        month = 1 + k * (loan["years"] * 12 // 2) // max(1, len(split) - 1) if not asked or not 1 <= int(asked[0]) <= loan["years"] * 12 else int(asked[0])
        pay, i, owed = loan_numbers(loan)[0], loan["rate"] / 1200, float(loan["amount"])
        for _ in range(month - 1):
            owed -= pay - owed * i
        state = {**{key: v for key, v in found[n].items() if key != "mode"}, "whole": f"{MONTHS}{month}", "total": round(pay, 2), "parts": [{"label": "Intérêts", "value": round(owed * i, 2)}], "left": "Dette remboursée", "unit": loan.get("unit") or "€"}
        if not DRAWN["AMOUNT_SPLIT"].problem(state):
            found[n] = state
    for state in [s for p, s in zip(pictures, found) if p == "BAR_CHART" and loan and loan.get("payments") != "year"]:      # three bars of 150 € for « la même mensualité », 88,85 € a scene before (2026-12-26)
        bars = [b for b in state.get("bars") or [] if isinstance(b, dict)]
        if len(bars) > 1 and all(re.match(r"mois|mensualit", str(b.get("label")), re.I) for b in bars) and len({b.get("value") for b in bars}) == 1:
            for b in bars:
                b["value"] = round(loan_numbers(loan)[0], 2)


def loan_table(pictures, found):
    """A table that works out a payment of the loan drawn in the video, with another payment: 500 € « to be simple » between two scenes at 506 € (trial « credit », 2026-12-26)."""
    from app.pieces import DRAWN
    from app.pieces.daily import cents, loan_numbers
    loan = next((s for p, s in zip(pictures, found) if p == "LOAN" and not DRAWN["LOAN"].problem(s)), None)
    if not loan:
        return []
    pay, interest = loan_numbers(loan)[0], loan["amount"] * loan["rate"] / 100 / (1 if loan.get("payments") == "year" else 12)
    unit, wrong = loan.get("unit") or "€", []
    for n, (piece, state) in enumerate(zip(pictures, found), 1):
        text = " ".join(str(c) for r in (state.get("rows") or [] if piece == "TABLE" else []) if isinstance(r, list) for c in r)
        amounts = {float(re.sub(r"\s", "", m).replace(",", ".")) for m in re.findall(r"\d[\d\s]*(?:,\d+)?", text)}
        if [a for a in amounts if 0.5 < abs(a - pay) < 0.05 * pay] and not [a for a in amounts if abs(a - pay) <= 0.5]:
            wrong.append(f"beat {n}: this table counts another payment than the loan of the video: {cents(round(pay, 2), unit)} paid, {cents(round(interest, 2), unit)} of interest the first time, "
                         f"{cents(round(pay - interest, 2), unit)} of debt paid back, {cents(round(loan['amount'] - pay + interest, 2), unit)} still owed")
    return wrong


def made_problems(scenes, outline):
    made = (outline or {}).get("drawings")
    return [f"the script has {len(scenes)} scenes for {len(made)} pictures already made: one scene for each, in their order"] if made and len(scenes) != len(made) else []


def part_research(series, index):
    """research.json of a part: the subject's facts, and the one idea of this video."""
    parts = series["parts"]
    return {**(series.get("research") or {}), "concept": label(series, index), "why_now": "partie suivante de la série" if index else "première partie de la série",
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


def beats_most(part, ready):
    """The beats the drawings planned for this part can carry, the closing picture included: the plan gave one drawing, the outline was asked for five
    beats on it, then refused for them (« Pourquoi un bateau en acier flotte-t-il ? », 2026-12-25)."""
    from app.pieces.show import beats_of
    names = [n for n in part.get("shows") or [] if n in (ready or {})]
    if not names:
        return SCENES[1]
    return max(SCENES[0] + 1, min(SCENES[1], sum(beats_of(n) for n in names if n != "SUMMARY_FLOW") + ("SUMMARY_FLOW" in ready)))


def outline_note(research, ready=None):
    part = research.get("series")
    if not part:
        return ""
    from app.pieces.show import SEVERAL
    most = beats_most(part, ready)
    ending = (f"then the next part's question, « {part['next_question']} »" if part.get("next_question")
              else "then the whole path of the series in one picture: this is its last part" if part["of"] > 1 else "in one picture: nothing is announced after it")
    return ("\n" + _facts_of(part) + f"The video lasts ONE MINUTE at least: {SCENES[0]} beats, {most} at most, whose drawings have about {math.ceil(THIN / STEP_WORDS) + 1} steps in all, ALL on that one idea (a beat that answers a false belief, or says what the thing is not, is another subject: leave it out); the rest of the research belongs to the other parts: leave it out.\n"
            + (COMPARE + "So a beat is one test on both things, the same drawing may come back in every beat, and the last beat is the results side by side (a drawing that has this table, else SUMMARY_FLOW, one part for each thing).\n" if compares(part) else "") +
            "These rules come before the ones above: no beat on a misconception. The viewer is a complete beginner. The beats go in small steps on the same example: 1. a thing everybody knows, and the question"
            + ("" if part["part"] == 1 else " (one short reminder of the part before)") + "; 2. the simplest case possible, seen slowly; "
            "3. one step more; 4. the full example; 5. the answer, " + ending + ".\n"
            "Each beat is ONE picture of the list, that no other beat shows; the same one comes back only to go further on the same example, its values unchanged (its next steps), or to compare a second case, "
            "never to repeat it. A beat no picture of the list can show is left out, as are dates, records and names.\n"
            + ("When the very thing this part is about happens in NO picture of the list, never force another one on it (a lamp dimmed by pulses is not a current smoothed): answer only "
               "{\"missing_drawing\": \"what the drawing should show, step by step\"}.\n" if ready else "") +
            f'"scene_count_target": the number of beats, {SCENES[0]} to {most}.\n'
            + (f"THE DRAWINGS THAT EXIST, no other will be made. \"learning_outline\" is here a list of {{\"beat\": \"what the viewer sees and what it reveals\", \"picture\": \"one exact name of this list\"}}, the same picture in two beats at most ({", ".join(sorted(SEVERAL))} in three, with another \"kind\" or \"mode\" each time, TAX_BRACKETS when each beat fills the next tank)"
               + (f" (this part was planned with {', '.join(part['shows'])})" if part.get("shows") else "") + f":\n{_listed(ready)}\n" if ready else ""))


def script_rules(outline):
    part = outline.get("series")
    if not part:
        return ""
    return ("\n" + _facts_of(part) + f"""FOR A COMPLETE BEGINNER, these rules come before the others:
{"- " + COMPARE + chr(10) if compares(part) else ""}- The video lasts one minute at least: {WORDS[0]} words or more in all, about 16 on each step of a drawing (20 at most). The time goes to what is seen and why it happens, never to a repetition.
- {SCENES[0]} to {SCENES[1]} scenes, all on the one idea. A subject of another part is not even mentioned, but for the last sentence.
- Before anything moves, say in plain words what is on screen (« ces huit cases », « à gauche, une pile »); then what happens; then what it means.
- Say what the thing IS and DOES, never what it is not: no scene for a false belief, no « ni ... ni ». What does not happen on screen, or what a thing cannot do and the picture needs (« le processeur ne comprend pas ce texte », « la charge ne bouge pas »), is a fact: it is said.
- One thing, one name: once « le carré » is named « le microprocesseur », the voice and the picture both use that name.
- One name, one thing: a word that already means something in this video or in an earlier part never takes a second meaning (a « case » holds a 0 or a 1: the place that keeps a whole number is a « tiroir »); two things that look alike on screen: the voice says how they differ.
- Every word and every number written on screen is said by the voice; a piece that writes others (its list line says it) is not for this video.
- One step at a time: each sentence rests on the one before (« donc », « alors »); a step left out loses the viewer.
- No technical word outside the new words and the ones already explained: an everyday word instead. Never an abbreviation, a unit prefix
  or a code name left unsaid (say « la case 1 », never « r24 »).
- Scene 1 opens on a thing seen in daily life, never on a curve or a measure; then its question, at once; then a first look, that does not answer yet.
- No calculation, no ohm, no milliamp unless the one idea is that calculation: what is SEEN proves it (the lamp lights, the case fills).
- A question is WRITTEN as one: « lit-il », or « est-ce que » (« Comment le processeur lit un programme ? » is read aloud as a statement); no list read in one breath: each sentence says one thing and ends.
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
            "a word used with two meanings here or since an earlier part; two things that look alike and that nobody tells apart; "
            "a second idea opened, above all one RESERVED to another part"
            + ("; a comparison that is not one: a test done on one of the two things and not on the other, or a parallel the voice never says. Its two halves are ONE idea" if compares(part) else "") + ". What the other parts explain is not missing here. "
            "The last scene announces the next video, or recalls the path of the series (nothing when the video is alone): asked for, neither a second idea nor an unfinished end. Lower \"simplicity\" for it.")


def title_room(script, most=TITLE_MAX):
    """What is left to the title once its place in the series is added: the model is told this number, not the whole 70."""
    part = (script or {}).get("series")
    return most - (len(f" ({part['part']}/{part['of']})") if part and part["of"] > 1 else 0)


def title(text, script, most=TITLE_MAX):
    """The YouTube title with its place in the series, at the end: « Comment une machine lit « 2 » ? (1/4) ». WHOLE_SENTENCE: too
    long, it becomes its own question without what surrounds it, else the part's question, else it stays whole (YouTube takes 100)."""
    part, text = (script or {}).get("series"), " ".join(str(text).split())
    place = f" ({part['part']}/{part['of']})" if part and part["of"] > 1 else ""
    if place:      # « … | Microprocesseurs 1/6 (1/6) », « … — Partie 1/4 (1/4) »
        text = re.sub(rf"\s*\(?(?:\b(?:partie|épisode|part)\s+)?\b{part['part']}\s*/\s*{part['of']}\b\)?", "", text, flags=re.I).strip(" |·-–—")
    room = most - len(place)
    if len(text) > room:
        own = [p for p in short_text.pieces(text) if len(p) <= room]
        asked = [p for p in [*own, str((part or {}).get("question") or "")] if p.endswith("?") and len(p) <= room]
        text = (asked or own or [short_text.shortened(text, YOUTUBE_TITLE - len(place))])[0]
    return text + place


def report(planned):
    for one in planned.get("left_out") or []:
        print(f"--- series: left out, said on the page: {one['question']} ({one['why']})", file=sys.stderr, flush=True)
    print(f"--- series: « {planned['subject']} » in {len(planned['parts'])} parts: " + " | ".join(p["question"] for p in planned["parts"]),
          file=sys.stderr, flush=True)
