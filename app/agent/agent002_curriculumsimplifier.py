"""
INPUT:  app/instance/{channel_id}/research.json + app/schemas/routes.json (target_age_band)
OUTPUT: app/instance/{channel_id}/outline.json = {learning_outline[], aha_moment, prerequisites[],
        visual_metaphors[], scene_count_target, computed[] (worked examples and their results)}
NOTES:  Builds the pedagogical arc only, rewritten for the age band.
        Story mode (research "format": "story"): act 1 the origins and the turning point, act 2 the
        explanation, then what came after; outline.json carries "beats" (id, phase, timeline_refs; checked by
        app/story_contract.py), "timeline" and "story_hook".
        Never writes narration. Never picks visuals or renderers. On a drawn channel (theme chalk, app/pieces/show.py),
        each beat names the mathematical thing that can be shown (DRAWN_OUTLINE): the script then picks the piece.
HEALTH: not_healthy if aha_moment is empty;
        critical if research.json is missing, llm_call fails, fewer than 3 beats, or a story's beats break
        the contract after one retry.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # standalone runs

from app.agent import (channel_dir, find_route, finish, llm_call, load_json,
                       ask_json, run_standalone, save_json)
from app import channel_profiles, compute_catalog, provenance, series, story_contract
from app.agent import decide
from app.pieces.show import drawn_channel, ready_names, show_names

AGENT = "agent002"
# What this agent can do (the studio kit's skills, registered by agent000 at start: "proposed" until the
# user approves their activation on the standup).
SKILLS = [
    {"skill_id": "learning_outline", "version": "1.2", "objective": "Build the learning arc, from the misconception to the aha moment",
     "summary": "Formats: concept, project, problem, course, story; five acts for an exam error; on a demonstration channel each beat says what the viewer will see, two beats of dates at most."},
]

PROMPT = """You are a curriculum designer. Turn this research into a learning arc for age {age}.
Research: {research}
Start from the question a curious viewer asks (or the misconception, when there is a common one), build up step by step, and land on one clear "aha moment".
For a measure, a law, a tax, a policy or a news event, the first beats say what it is, who proposed it
and when, where it stands and who is concerned (from the research's facts), before its mechanism.
Do not write narration and do not describe visuals in detail: only the teaching steps.
IMPORTANT: The target audience is French. You MUST write all your output (text, explanations, titles, descriptions, tags) in PERFECT FRENCH. The JSON keys must remain in English, but the VALUES must be in French.
Answer with JSON only:
{{"learning_outline": ["beat 1", "beat 2", "beat 3", "..."], "aha_moment": "...",
  "prerequisites": ["..."], "visual_metaphors": ["..."], "scene_count_target": 6}}"""


# A worked problem (research "format": "problem"): stated, set up, solved, checked.
PROBLEM_PROMPT = """You are a curriculum designer. This video SOLVES A PROBLEM for age {age}.
Research: {research}
The learning outline follows the solving, in order: the statement (the situation and its numbers, said in
full), the unknowns named (with letters), the equations written from the statement (one per sentence of
it), then ONE beat per step of the method (for a system: each row operation, the unknown it eliminates),
then the back substitution, then the check (the answer put back into the statement), then the answer
said in the situation's words ("une place adulte coûte 12 €"). The aha moment is the method working on
this problem. Do not turn it into a lesson on why the method works.
IMPORTANT: The target audience is French. You MUST write all your output in PERFECT FRENCH (JSON keys in English).
Answer with JSON only:
{{"learning_outline": ["beat 1", "beat 2", "..."], "aha_moment": "...",
  "prerequisites": ["..."], "visual_metaphors": ["..."], "scene_count_target": 7}}"""
# A course on several things (research "format": "course", its "items"): one beat each, none left out.
COURSE_PROMPT = """You are a curriculum designer. This video is a COURSE on several things for age {age}.
Research: {research}
The learning outline: first what they are all FOR (the need they share), then ONE beat per item, in a
sensible order, EVERY item of the research's "items" (none left out, none merged): what it is, how it
works, its key formula with values worked out, a concrete use; then a last beat comparing them (when to
use which). The aha moment is seeing how they differ and when to pick each.
IMPORTANT: The target audience is French. You MUST write all your output in PERFECT FRENCH (JSON keys in English).
Answer with JSON only:
{{"learning_outline": ["beat 1", "beat 2", "..."], "aha_moment": "...",
  "prerequisites": ["..."], "visual_metaphors": ["..."], "scene_count_target": 7}}"""


# A project to build (research "format": "project", agent001): the arc is the build itself.
PROJECT_PROMPT = """You are a curriculum designer. This video is a PROJECT BUILT STEP BY STEP for age {age}.
Research: {research}
The learning outline is the build, in the order it is made: first what it is FOR in everyday life
(where the need comes from, the problem it solves), then the goal (the finished project working: what
it does), then ONE beat per build stage (the parts it adds with their values, what each
does, what is connected to what, how to check the stage works), then the build on a breadboard, then
powering it up and seeing it work. The aha moment is the finished project doing its job. Do not turn
it into a lesson on one concept: what is explained serves the build.
IMPORTANT: The target audience is French. You MUST write all your output in PERFECT FRENCH (JSON keys in English).
Answer with JSON only:
{{"learning_outline": ["stage 1", "stage 2", "..."], "aha_moment": "...",
  "prerequisites": ["..."], "visual_metaphors": ["..."], "scene_count_target": 8}}"""


# Story mode (research "format": "story", agent001 --story / the site's "Histoire" button, 2026-12-05): the
# history that leads to the subject, in order, from the research's live "timeline", THEN the explanation.
STORY_PROMPT = """You are a curriculum designer. This video TELLS THE STORY that leads to a subject, then explains
it, for age {age}. Research: {research}
The outline is a list of "beats", in this order and no other:
  ACT 1, the story:
  - ONE "hook" beat: the research's "story_hook", the human moment that ends on the question the video answers;
  - the "origin" events of the research's "timeline", in order: what was asked or found, shown on a small example
    easy to follow, and the question it left open ("opens_question") that the next one takes up;
  - ONE "turning_point" beat: the hook's question comes back, and the subject itself is born. Act 1 stops there.
  ACT 2, the explanation:
  - 2 to 4 "explanation" beats: what the subject says in plain words, what it does NOT say when people commonly
    confuse it, the key idea built step by step, an example worked through;
  - then the "after" events, in order: what came of it, up to where it stands today;
  - ONE "closing" beat, which answers the hook.
Every event of the timeline is told exactly once, by a beat of its own phase: its id in "timeline_refs" (two events
of one phase may share a beat when they are the same idea). NEVER say or hint at an "after" event before the
explanation: the viewer would learn how it ends before knowing what it is about.
Never a date, a name or an event the research does not give. The aha moment is in act 2: the idea that the whole
story was leading to, understood.
IMPORTANT: The target audience is French. You MUST write all your output in PERFECT FRENCH (JSON keys in English).
Answer with JSON only:
{{"beats": [{{"phase": "hook|origin|turning_point|explanation|after|closing", "timeline_refs": ["t1"],
              "text": "<what this beat teaches or tells>"}}],
  "aha_moment": "...", "prerequisites": ["..."], "visual_metaphors": ["..."]}}"""
STORY_RETRY = """

Your previous outline was refused:
{problems}
Answer again in full, corrected."""


def story_outline(prompt, timeline):
    """The outline of a story, asked once more if it breaks the contract (app/story_contract.py); ValueError if it still
    does. Its beats get their ids; learning_outline, story_beats and scene_count_target are worked out from them."""
    note = ""
    for _ in range(2):
        outline = ask_json(llm_call, prompt + note)
        beats = story_contract.prepared_beats(outline.get("beats"))
        problems = story_contract.outline_problems(beats, timeline)
        if not problems:
            break
        print(f"--- {AGENT}: the story's outline breaks its contract: {problems}", file=sys.stderr, flush=True)
        note = STORY_RETRY.format(problems="\n".join(f"- {p}" for p in problems))
    else:
        raise ValueError(("the story's outline breaks its contract: " + "; ".join(problems))[:600])
    outline.update(beats=beats, learning_outline=[b["text"] for b in beats], scene_count_target=len(beats),
                   story_beats=sum(b["phase"] in ("hook", "origin", "turning_point") for b in beats),
                   turning_point_beat_id=next(b["id"] for b in beats if b["phase"] == "turning_point"),
                   story_schema_version=story_contract.STORY_SCHEMA_VERSION)
    return outline


# A drawn channel (theme chalk): the chalk trial of 2026-12-07 got a chronology (« 1859 : Riemann… », « 1896 :
# Hadamard… », « 1900 : Hilbert… », « 1914 : Hardy… »): beats of dates and names, drawn as 6 timelines out of 12.
DRAWN_OUTLINE = """
DEMONSTRATION CHANNEL: every beat will be ONE REAL EXAMPLE the viewer watches happen (the program draws it and works its
values out). So each beat says WHAT THE VIEWER WILL SEE and what it reveals, never a definition nor a list of notions:
« Riemann relie les zéros aux nombres premiers » becomes « compter les nombres premiers jusqu'à 1000 : la marche monte
de moins en moins vite, comme x / ln x »; « le code source est traduit en code machine » becomes « la ligne c = 2 + 3 ; ses trois instructions
en bits, puis les registres passent à 2, à 3, puis à 5 ». Fewer notions, each one seen.
The beats make one small story: a question (the first beat opens on a problem or a surprising result), a first try, what is
observed, why (shown, not told), the result that answers the question. Dates and names stay in the beat
as words; at most two beats are only a matter of dates. ONE example is worked through, with its numbers, step by step.
What the program can show on this channel:
"""


# A language channel (route "domain": "language"): every video is one exam error taken apart, in five acts
# (the channel's contract, from the obwohl / trotzdem episode of 2026-11-20); act 3 depends on the kind.
LANGUAGE_ACTS = ["L'erreur d'examen", "Le piège du français", "La mécanique", "La version B2", "Le mémo du jour J"]
# act 4 by level (the curriculum, A1 to B2): at A1/A2 the sentence is enriched, never "the B2 version"
LEVEL_ACT4 = {"A1": "Enrichir la phrase", "A2": "Enrichir la phrase", "B1": "La version qui rapporte des points",
              "B2": "La version B2"}
CURRICULUM_KINDS = {"syntax": "syntax", "case": "cases", "vocab": "vocabulary"}   # the curriculum's names -> ours
EPISODE_NOTE = """
This video is episode {id} of the channel's programme, level {level} ({level_title}). Kind: {kind}.
The exam error of beat 1 is EXACTLY this pair, word for word: wrong « {wrong} », right « {right} ».
{type_note}
Beat 4 is "{act4}": {act4_note}
Never mention a level above {level} as the goal (an A1 video never talks of B1 or B2)."""
TYPE_NOTES = {"error": "The first sentence is wrong German: it is shown as the error, then corrected.",
              "upgrade": "The first sentence is CORRECT German, only clumsy or too simple: it is never called an "
                         "error; beat 1 shows it as « correct mais moins naturel » and the second as what the examiner expects."}
ACT4_NOTES = {"A1": "the plain sentence of the lesson enriched with one element of the level (a time, a place, a "
                    "negation), still correct.",
              "A2": "the sentence of the lesson enriched (the past with the Perfekt, a reason with weil), still correct.",
              "B1": "a plain sentence turned into the one an examiner rewards at B1 (a subordinate clause, a connector).",
              "B2": "a plain B1 sentence turned into the B2 one an examiner rewards."}
LANGUAGE_KINDS = ("syntax", "cases", "vocabulary")
LANGUAGE_PROMPT = """You are a curriculum designer for a German channel for French speakers preparing the Goethe or
telc exam, A1 to B2 (age {age}). Research: {research}
The video takes ONE exam error apart in exactly FIVE beats, in this order:
  1. the exam error: the wrong German sentence a French speaker writes or says at the exam, and the right one;
  2. the French trap: why a French speaker makes it (the French construction copied word for word);
  3. the mechanism, shown on the example; by the kind of error:
     syntax (word order, connectors: obwohl, weil, damit, um...zu, the passive): the words move (the verb sent to
       the end, the inversion after a clause in front);
     cases (Wechselpräpositionen, verbs with the dative or accusative, the genitive): the article or ending
       changes (in dem -> in den) with the question that decides it (wo? / wohin?);
     vocabulary (false friends, exam phrases): the wrong word replaced by the right one (bekommen is not
       "devenir": werden);
  4. (unless the episode below says otherwise) the B2 version: a plain B1 sentence turned into the B2 one an examiner rewards (two short sentences
     joined with obwohl; a simple preposition replaced by trotz / wegen + genitive; a basic verb replaced by a
     Nomen-Verb-Verbindung: entscheiden -> eine Entscheidung treffen);
  5. the memo for the exam day: the one image to remember.
Each beat names its German example (correct, short, B1/B2) with its French meaning; one example per beat.
IMPORTANT: The target audience is French. You MUST write all your output in PERFECT FRENCH (JSON keys in English);
the German examples stay German.
Answer with JSON only:
{{"kind": "syntax|cases|vocabulary", "learning_outline": ["beat 1", "beat 2", "beat 3", "beat 4", "beat 5"],
  "aha_moment": "...", "prerequisites": ["..."], "visual_metaphors": ["..."], "scene_count_target": 5}}"""


def run(channel_id: str, settings: dict, routes: list) -> dict:
    folder = channel_dir(channel_id)
    output_path = os.path.join(folder, "outline.json")
    run_id = provenance.check_inputs(channel_id, AGENT, ["research.json"])
    research = load_json(os.path.join(folder, "research.json"))
    route = find_route(routes, channel_id)
    if not research or route is None:
        return finish(channel_id, AGENT, "outline", "critical", output_path,
                      error="missing research.json or channel route")

    try:
        kind = research.get("format")
        prompt = {"project": PROJECT_PROMPT, "problem": PROBLEM_PROMPT, "course": COURSE_PROMPT,
                  "story": STORY_PROMPT}.get(kind, PROMPT)
        episode = research.get("episode") or {}
        if route.get("domain") == "language":
            kind, prompt = "exam_error", LANGUAGE_PROMPT
            if episode:                    # the programme's episode: its pair, its kind, its level
                level = episode.get("level") or "B1"
                prompt = prompt.replace("\nAnswer with JSON only", EPISODE_NOTE.format(
                    id=episode["id"], level=level, level_title=episode.get("level_title", ""),
                    kind=CURRICULUM_KINDS.get(episode.get("variant"), "syntax"), wrong=episode["wrong_example"],
                    right=episode["right_example"], type_note=TYPE_NOTES.get(episode.get("type"), TYPE_NOTES["error"]),
                    act4=LEVEL_ACT4.get(level, "La version B2"), act4_note=ACT4_NOTES.get(level, ACT4_NOTES["B2"]))
                    .replace("{", "{{").replace("}", "}}") + "\nAnswer with JSON only", 1)
        if kind == "story" and not story_contract.is_contract(research):      # before 2026-12-15: no phases to plan with
            raise ValueError("this story's research has no phases (made before 2026-12-15): run agent001 again")
        ready = None                       # a part of a series: the drawings its beats are named from
        told = research if kind != "story" else {       # what failed its proof is never offered to the story
            k: v for k, v in research.items() if k not in ("unsourced_events", "unsourced_facts", "story_problems")}
        domain = route.get("domain")
        if domain != "language" and drawn_channel(channel_id):      # the picture is chosen with the words
            ready = ready_names(domain) if research.get("series") else None
            prompt = prompt.replace("\nAnswer with JSON only", (DRAWN_OUTLINE + ("(the list below)\n" if ready else show_names(domain)) + series.outline_note(research, ready)).replace("{", "{{").replace("}", "}}")
                                    + "Answer with JSON only", 1)
        prompt = prompt.format(age=route["target_age_band"], research=told).replace(
            "\nAnswer with JSON only", channel_profiles.section(domain, "plan") + ("" if ready else compute_catalog.prompt_section(domain))      # a beginner's part: its drawings work out their own figures (a fall of 2 m was forced into the boat's video, 2026-12-25)
            + "\nAnswer with JSON only", 1)
        outline = (story_outline(prompt, research.get("timeline") or []) if kind == "story"
                   else ask_json(llm_call, prompt))
        if ready:                          # a beat no drawing shows is caught here, for cents, not at the storyboard
            series.unpair(outline)
            problems = series.outline_problems(outline, ready, part=research.get("series"))
            for _ in range(3):
                if not problems:
                    break
                print(f"--- {AGENT}: the outline asked again: {problems}", file=sys.stderr, flush=True)
                outline = ask_json(llm_call, prompt + f"\nYour answer:\n{json.dumps(outline, ensure_ascii=False)}\nIt had to be fixed: " + "; ".join(problems))
                series.unpair(outline)
                problems = series.outline_problems(outline, ready, part=research.get("series"))
            if outline.get("missing_drawing"):          # said now, for cents: forced on another drawing, the review sent it back three times (the capacitor, 2026-12-25)
                raise ValueError(f"a drawing is missing for this part, it must be made first: {outline['missing_drawing']}"[:900])
            if problems:
                raise ValueError(("the outline of this part cannot be shown with the drawings that exist: " + "; ".join(problems))[:600])
            part = research.get("series") or {}
            if series.compares(part) and decide.refused(decide.COMPARED, {"question": part.get("question"), "scenes_in_order": outline["learning_outline"]}):
                again = ask_json(llm_call, prompt + f"\nYour answer:\n{json.dumps(outline, ensure_ascii=False)}\nIt had to be fixed: the two things are explained one after the other, the parallel is not seen. {series.COMPARE}")
                series.unpair(again)
                if not again.get("missing_drawing") and not series.outline_problems(again, ready, part=part):
                    outline = again
            most, once = {}, set()
            for turn in range(5):              # a drawing that cannot say this beat: another plan, without it (the same one came back, refused again: 9 trials of 20, 2026-12-25)
                pairs = list(zip(outline["pictures"], outline["learning_outline"]))
                try:
                    series.settle(outline, domain, lambda p: ask_json(llm_call, p), research.get("series"), decide.not_shown)
                    if thin := series.too_thin(outline):
                        raise series.Stuck(thin, {})
                    break
                except series.Stuck as exc:
                    thin = str(exc) if str(exc).startswith("too little to show") else ""
                    if turn == 4 or not (exc.most or exc.missing or thin):
                        raise
                    gone, rules, back = series.second_chance(exc, pairs, once)
                    most = {**most, **gone}
                    left = {name: what for name, what in ready.items() if most.get(name) != 0}
                    print(f"--- {AGENT}: another plan, {most}: {str(exc)[:300]}", file=sys.stderr, flush=True)
                    limits = series.docs_for(domain, [name for name in exc.limits if name not in most])
                    rules += [f"{name} cannot show this example: take other drawings of the list" if n == 0 else f"{name} in one beat only" for name, n in most.items() if name not in gone]
                    rule = "; ".join(rules) + (f". Their limits:\n{limits}\n" if limits else "") or "a drawing of the list that shows this very thing, or \"missing_drawing\" if none does"
                    problems = [f"{str(exc)[:500]}. So: {rule}; change the example itself if the drawings left ask for it"]
                    if thin:
                        rule = "keep the beats that are right, add one or two" + ("; " + "; ".join(rules) if rules else "")
                        problems = [f"{thin}. {rule}"]
                    for _ in range(4):
                        outline = series.unpair(ask_json(llm_call, prompt + f"\nYour answer:\n{json.dumps({k: v for k, v in outline.items() if k != 'drawings'}, ensure_ascii=False)}\nIt had to be fixed: " + "; ".join(problems)))
                        problems = series.outline_problems(outline, left, most, research.get("series"))
                        problems += [f"beat {n}: {p} was refused for this very beat: change what the beat says" for n, (p, b) in enumerate(zip(outline.get("pictures") or [], outline.get("learning_outline") or []), 1) if (p, b) in back]
                        if not problems or outline.get("missing_drawing"):
                            break
                        problems.append(rule)
                    if outline.get("missing_drawing"):
                        raise ValueError(f"a drawing is missing for this part, it must be made first: {outline['missing_drawing']}"[:900]) from exc
                    if problems:
                        raise
        # the worked examples, calculated now: the script is written with their results (app/compute_catalog.py)
        asked = outline.pop("computed", None)
        computed, dropped = compute_catalog.resolve(None if ready else asked, len(outline.get("learning_outline") or []))
        if computed:
            outline["computed"] = computed
        if dropped:
            print(f"--- {AGENT}: {len(dropped)} worked example(s) dropped: {dropped}", file=sys.stderr, flush=True)
        if kind == "story":                # the chronology the script tells and the storyboard draws (TIMELINE)
            outline["timeline"] = research.get("timeline") or []
            outline["story_hook"] = research.get("story_hook", "")
        if kind in ("project", "problem", "course", "exam_error", "story"):
            outline["format"] = kind
        if kind == "exam_error":           # the five acts are the contract: never more, never fewer
            outline["acts"] = list(LANGUAGE_ACTS)
            outline["scene_count_target"] = len(LANGUAGE_ACTS)
            if outline.get("kind") not in LANGUAGE_KINDS:
                outline["kind"] = "syntax"
            if episode:                    # set by the programme, not by the LLM
                outline["kind"] = CURRICULUM_KINDS.get(episode.get("variant"), outline["kind"])
                outline["acts"][3] = LEVEL_ACT4.get(episode.get("level"), outline["acts"][3])
                outline.update(episode=episode, next_episode=research.get("next_episode"),
                               level_change=research.get("level_change", False))
        if research.get("series"):
            outline["series"] = research["series"]
        if research.get("items"):
            outline["items"] = research["items"]
        if research.get("facts"):          # the script says only these figures (agent003), the QA checks them (agent005)
            outline["facts"] = research["facts"]
    except (RuntimeError, ValueError) as exc:
        return finish(channel_id, AGENT, "outline", "critical", output_path, error=str(exc))

    beats = outline.get("learning_outline", [])
    if len(beats) < 3:
        return finish(channel_id, AGENT, "outline", "critical", output_path, error=f"only {len(beats)} beats")
    save_json(output_path, outline)
    provenance.register_artifact(run_id, channel_id, "outline.json", AGENT)

    status = "healthy" if str(outline.get("aha_moment", "")).strip() else "not_healthy"
    return finish(channel_id, AGENT, "outline", status, output_path,
                  data={"beats": len(beats), "computed": [c["compute_id"] for c in outline.get("computed") or []], "aha_moment": outline.get("aha_moment", "")})


if __name__ == "__main__":
    run_standalone(run)
