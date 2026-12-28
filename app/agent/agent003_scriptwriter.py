"""
INPUT:  app/instance/{channel_id}/outline.json
OUTPUT: app/instance/{channel_id}/script.json = {scenes:[{scene_id, narration_text, duration_sec,
        key_visual_moment}], plan: {narration, parts:[{scene_id, text, cue}]} | null, question | null,
        total_duration_sec, word_count}
NOTES:  Narration only, aiming at 90-180 s (story mode, outline "format": "story": 3 to 5 minutes, STORY_WORDS). Also the plan announced after the hook (agent010 shows it):
        its spoken narration and what each later scene shows; null when the LLM's plan does not
        match the scenes (agent010 then builds one from the titles). A scene that cannot be drawn as one visual is split.
        Never names a renderer or a template.
        On a drawn channel (theme chalk, app/pieces/show.py): each scene also gets "show" {piece, state, sees}, what it
        shows, chosen from the closed list with its values, and the narration says what is seen; a scene with nothing
        to show, values a piece refuses or the same picture over and over are sent back once (show_problems).
        Redone after a QA reject (reject_to agent003), it gets the QA's feedback in LBREEZE_QA_FEEDBACK
        (app/qa_feedback.py) as a "Corrections demandées par le QA" section of its prompt, with what the
        animation can show: never reads qa.json itself.
        When every blocking issue names a scene, only those scenes are asked again (TARGETED_PROMPT, the whole
        previous script given as context) and the others are kept word for word; otherwise the whole script.
        An acronym ("BIT", "PIB") is said in full the first time it is spoken (hook, plan, then the
        scenes), in the same sentence or scene: a narration using one before is sent back once.
        The narrator speaks about WORDS_PER_SEC words a second: scenes with fewer than MIN_WORDS words in
        all (a video under 90 s) are sent back once, with the acronyms if any.
HEALTH: not_healthy if total_duration_sec > 200 or < 60, the scenes still have fewer than MIN_WORDS words,
        or an acronym is still used before it is said in full;
        critical if outline.json is missing, llm_call fails, or scenes[] is empty.
"""

import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # standalone runs

from app.agent import channel_dir, find_route, finish, llm_call, load_json, ask_json, run_standalone, save_json
from app.language_examples import foreign_quotes, tokens
from app import channel_profiles, compute_catalog, provenance, series, story_contract
from app.agent import decide
from app.qa_feedback import feedback_section, targeted_scenes
from app.pieces import placed
from app.tts_manager import ELEVENLABS_SETTINGS
from app.pieces.show import drawn_channel, show_problems, show_rules, undrawable

AGENT = "agent003"
# What this agent can do (the studio kit's skills, registered by agent000 at start: "proposed" until the
# user approves their activation on the standup).
SKILLS = [
    {"skill_id": "narration_script", "version": "1.3", "objective": "Write the spoken narration, scene by scene",
     "summary": "Pace and length per channel; acronyms said in full; one example per scene for German; a QA revision aimed at some scenes rewrites only those; a value 0 or 1 said without its article (« un à un ») sent back; on a drawn channel (theme chalk) each scene chooses what it shows (a piece with its values, a timeline or a formula) and the narration says what is seen, a scene with nothing to show or the same picture again sent back once."},
]
MIN_SCENE_WORDS = 15      # below this a scene's audio is too short for its animations
WORDS_PER_SEC = 3.1       # the narrator's pace (ElevenLabs at speed 1.12: 3.0 to 3.3 measured on the run of 2026-11-02)
MIN_WORDS = 280           # in all the scenes: under this the video is shorter than 90 s at that pace
MAX_WORDS = 520           # ... and over this, longer than about 170 s
DEFAULT_SPEED = 1.12      # the ElevenLabs speed WORDS_PER_SEC was measured at


def channel_pace(settings, channel_id):
    """(words a second, least words, most words) at the channel's voice speed: a slower voice (the German
    channel speaks at 0.9, for learners to hear the pronunciation) says fewer words in the same time."""
    voice = settings.get("voice_by_channel", {}).get(channel_id) or {}
    speed = voice.get("speed") or ELEVENLABS_SETTINGS["speed"]
    factor = float(speed) / DEFAULT_SPEED
    if isinstance(voice.get("words"), list) and len(voice["words"]) == 2:     # the channel's own length
        return voice.get("words_per_sec") or round(WORDS_PER_SEC * factor, 1), int(voice["words"][0]), int(voice["words"][1])
    return round(WORDS_PER_SEC * factor, 1), round(MIN_WORDS * factor), round(MAX_WORDS * factor)
# What the animation can show, for a rewrite after the QA found the narration asked for the impossible.
DRAWABLE = ("Write narration whose key visual moments the animation can show: electric circuits, graphs and "
            "curves (orbits and circles too), force and velocity arrows, formulas, counters, icons of everyday "
            "objects, people, buildings, vehicles and planets, bodies moving along a curve, and whatever the list of pictures below "
            "offers, when there is one (a photo, a 3D part, a landscape, a table...).")

PROMPT = """You write narration for a short animated educational video (90 to 180 seconds total).
Learning outline: {outline}
Rules:
- One scene = one visual. If a scene cannot be drawn as ONE visual, split it into two scenes.
- Narration only. Never mention software, renderers or templates.
- Speaking pace is about {pace} words per second; set duration_sec accordingly. All the scenes
  together have {least} to {most} words: explain, give the example, do not rush.
- Each scene must have a narration of at least 15-20 words to ensure the audio track lasts at least
  6-8 seconds. Do not write very short sentences.
- The last scene CLOSES the video: it answers the hook's question in one clear sentence (the "aha"),
  sums up the key idea, and ends on a closing sentence. Never end on a question, a colon, "Vérifions"
  or a new example left unexplained: an example used to check the idea is given AND explained.
- Facts and figures: the outline's "facts" are the only real-world figures you may state (a threshold,
  a number of people, an amount, a date); never another one. A measure, a law, a tax, a policy or a
  news event: its first scene(s) say what it is, who proposed it and when, where it stands and who is
  concerned, before its mechanism. An illustrative example is said as one ("imaginons une fortune de
  200 millions d'euros") and respects the facts (above the threshold if there is one).
- One example, the same values all along: the same battery (6 V in one scene stays 6 V), the same
  prices, the same object, unless the change itself is what a scene shows (then say so).
- The narration is SPOKEN aloud: write every formula and symbol in words, as a teacher says it
  ("t indice n", "dix puissance moins n", "y est inférieur à 1", "zéro virgule neuf neuf neuf, à l'infini").
  No LaTeX, no _ ^ {{ }} < > ≤ ≥ in narration_text.
- A circuit with resistors or an amplifier: ONE per scene (two amplifiers in one drawing tangle into an unreadable picture);
  each resistor named with its value ("R1 de 10 kΩ"), the gain worked out with those values ("moins
  R2 sur R1 : moins 2"), and the input and output voltages said, so the drawing can show them.
- Electrical values with their prefix, written with the unit's symbol: "10 kΩ", "4,7 kΩ", "10 mA",
  "100 µF" (the voice says "dix kilo ohms"), never "mille ohms" nor "1 000 Ω".
- A temperature is written in digits followed by "degrés Celsius" ("37 degrés Celsius", never
  "trente-sept degrés" in words: the voice says the digits right).
- An acronym is said in full the first time it is spoken, so a viewer who does not know it is never
  lost, in a short sentence of its own, never as an aside inside another sentence: "Le BIT, c'est le
  Bureau international du travail.", "Le PIB, c'est le produit intérieur brut : tout ce qu'un pays produit en
  un an."; an English acronym is said with what it is: "Un FPGA, c'est une puce dont on peut recâbler les
  circuits."; after that, the acronym alone. ET, OU, NON (the logic gates) are words, not acronyms. The hook and the plan are spoken first: define it there if it is used there.
- A technical word (bourrelet, référentiel, monnaie scripturale, fiduciaire, dépôt à vue, nœud
  d'une orbite...) is explained in plain words the first time it is spoken, so the viewer pictures it, in a
  short sentence of its own, right before or right after the sentence that uses it: "La Lune soulève deux
  bourrelets. Un bourrelet, c'est une bosse d'eau.", "C'est de la monnaie scripturale : de l'argent écrit sur
  les comptes." NEVER an explanation in the middle of a sentence ("deux bourrelets, c'est-à-dire deux bosses
  d'eau, se forment...", "la zone linéaire, c'est-à-dire le réglage progressif, sert à..."): the listener
  loses the thread of the sentence (the user, 2026-12-06). Before that, say it in everyday words.
- "question": the question the whole video answers, as a curious viewer would ask it, in everyday
  words (no technical word), at most 70 characters, ending with "?": "La monnaie, ce n'est que des
  pièces et des billets ?", "Pourquoi la mer monte deux fois par jour ?". It is written on screen as
  the video's first title; the last scene answers it.
- Scene 1 is the hook (the question, the surprise). Right after it, the video announces its plan:
  write it in "plan". "narration": 2 or 3 natural spoken sentences (25 to 50 words), as a teacher
  tells the class where the lesson goes, in the order of the scenes; not a list read aloud, never
  "D'abord ... Ensuite ... Puis ... Et enfin". "parts": one per scene after scene 1, in order:
  "scene_id"; "text", what that part will show or make clear, as it is written on screen (4 to 9
  words, no final full stop: "Pourquoi une pile a 6 volts sans courant"); "cue", the exact words of
  "narration" (2 to 4 words, copied as written) where that part is announced.
IMPORTANT: The target audience is French. You MUST write all your output (text, explanations, titles, descriptions, tags) in PERFECT FRENCH. The JSON keys must remain in English, but the VALUES must be in French.
Answer with JSON only:
{{"question": "...?", "scenes": [{{"scene_id": 1, "narration_text": "...", "duration_sec": 15, "key_visual_moment": "..."}}],
  "plan": {{"narration": "...", "parts": [{{"scene_id": 2, "text": "...", "cue": "..."}}]}}}}"""
PLAN_TEXT_MAX = 80        # characters of a part's text on screen
QUESTION_MAX = 80         # characters of the video's question, its first title


def checked_question(question):
    """The video's question as agent004 writes it as the hook's title, or None: a short line ending
    with "?"."""
    if not isinstance(question, str):
        return None
    question = " ".join(question.split())
    return question if question.endswith("?") and 15 <= len(question) <= QUESTION_MAX else None


def checked_plan(plan, scenes):
    """The plan as agent010 can use it, or None (it then builds one from the scenes' titles): a spoken
    narration and one short text per scene after the hook, each on a scene of the script."""
    if not isinstance(plan, dict) or not isinstance(plan.get("narration"), str) or not plan["narration"].strip():
        return None
    later = [str(s.get("scene_id")) for s in scenes[1:]]
    parts = []
    for part in plan.get("parts") or []:
        if not isinstance(part, dict) or str(part.get("scene_id")) not in later or not isinstance(part.get("text"), str):
            continue
        text = part["text"].strip().rstrip(".")
        if text and len(text) <= PLAN_TEXT_MAX:
            parts.append({"scene_id": str(part["scene_id"]), "text": text,
                          "cue": part["cue"].strip() if isinstance(part.get("cue"), str) else ""})
    if [p["scene_id"] for p in parts] != later:       # one part per scene after the hook, in order
        return None
    return {"narration": plan["narration"].strip(), "parts": parts}


ACRONYM = re.compile(r"(?<![\w'’-])[A-ZÀ-Ý]{2,6}(?![\w'’-])")
ROMAN = re.compile(r"[IVXLCDM]+")
CAPITAL_WORDS = {"ET", "OU", "NON", "OUI", "SI"}     # words written in capitals (logic gates), not acronyms
EXPLAINED = re.compile(r"c'est-à-dire|c’est-à-dire|autrement dit|signifie|veut dire|qu'on appelle|qu’on appelle|en anglais"
                       r"|\bc['’]est\s+(?:une?|le|la|les|l['’]|ce|ça|du|des)\b",
                       re.IGNORECASE)
LINK_WORDS = {"de", "du", "des", "la", "le", "les", "l", "d", "et", "en", "à", "a", "au", "aux", "pour", "sur", "un", "une"}
# A project built step by step (outline "format": "project", agent002): one build stage a scene.
PROJECT_RULES = """
This video is a PROJECT BUILT STEP BY STEP, not a lesson on one concept:
- The hook starts from what it is FOR, in everyday life, before naming the project: where the need
  comes from and the problem it solves (for a temperature regulation: a chick incubator, an aquarium,
  a 3D printer's bed, a proofing dough must stay at the right temperature, and by hand we keep
  forgetting or overshooting). The question is about that need ("Comment garder une couveuse à 37
  degrés sans y penser ?"); only then does it say what we will build to answer it.
- Then each scene is ONE build stage, in the order of the build: it names the parts it adds, with
  their values ("une résistance de dix kilo-ohms"), says what each does, says exactly what is connected
  to what ("la CTN va de l'entrée moins au zéro volt"), then how to check this stage works.
- The second to last scene builds it on a breadboard, part after part, in the same order.
- The last scene powers it up and shows it doing its job, and closes the video.
"""
PROBLEM_RULES = """
This video SOLVES A PROBLEM, not a lesson on why the method works:
- The hook states the situation and asks its question ("Au cinéma, combien coûte une place adulte ?").
- One scene states the problem IN FULL, every number of it, then one scene names the unknowns and writes
  the equations, each from one sentence of the statement.
- Then one scene per step of the method, saying the operation and what it eliminates ("je retire deux
  fois la première ligne à la deuxième : les adultes disparaissent"), the system shown after it.
- Then the back substitution, the check (the values put back into the statement), and the last scene
  gives the answer in the situation's words ("une place adulte coûte 12 euros") and closes the video.
"""
COURSE_RULES = """
This video is a COURSE on several things, not one idea from one angle:
- The hook says what they are all for (the need they share) and announces them.
- Then ONE scene per item of the outline, every one (none left out, none merged): what it is, how it
  works, its key formula with values and the result worked out aloud, a concrete use.
- The last scene compares them (when to use which) and closes the video.
"""
# Story mode (outline "format": "story"): the history up to the subject, then the explanation; longer allowed.
STORY_RULES = """
This video TELLS THE STORY that leads to the subject, then explains it (the viewer asked for the history):
- Follow the outline's "beats", in their order: ONE scene per beat (two for a rich one), none left out, each scene
  with "beat_id": the id of the beat it tells ("b1", "b2"...).
- "hook": a human moment of the history (a person, a year, a question they could not answer), told as a story,
  ending on the question the video answers. Never its answer.
- "origin" and "turning_point": say the year and the person, what they were trying to do, what they found, shown
  on a small example the viewer can follow, and what it left open for the next: a question at 2 turns of the story, a plain link elsewhere. Only
  the dates, names and events of the timeline: never one from memory. Make the people alive (what they wanted,
  what blocked them) without inventing quotes or anecdotes, and never give an ancient author a modern method.
- "turning_point" brings the hook's question back, then arrives at the subject itself: "et c'est là que naît ...".
- "explanation": what the subject says in plain words, what it does not say, the key idea, an example worked through.
- "after": what came of it, only now. NEVER say or hint at one of these events in an earlier scene: not a proof, a
  prize or how it ends. An announcement stays an announcement: say "annonce", not "a prouvé", unless the event says so. Never talk about "the sources": tell the fact.
- "closing": answers the hook and ties the story and the explanation together.
- The plan announces three parts at most, not the scenes: where the question comes from, what it really says, what
  became of it ("puis ce qu'elle est devenue"). It names no event that comes after the explanation, nor the ending.
- This video is LONGER than the usual ones: {least} to {most} words in all. Take the time the story needs.
"""
STORY_WORDS = (520, 950)      # about 3 to 5 minutes at the usual pace (agent003's 280-520 for the others)
STORY_MAX_SEC = 330


# Physics and maths (routes.json domain): the key relation of the topic is said, so it can be written
# (the standing waves of 2026-11-05 had none: all words, no formula on screen).
FORMULA_DOMAINS = ("math", "physics_math")
# German taught in French (routes.json domain "language"): the examples are said in German, then in French.
LANGUAGE_RULES = """
- German taught to French speakers: explain in French; every example is a short, correct German sentence
  written exactly as it is said ("Ich lerne Deutsch, weil ich nach Berlin gehe."), followed by its
  French meaning. Build each rule on an example the viewer sees change: first the plain sentence, then
  the same sentence transformed. Name the conjugated verb and where it goes ("le verbe conjugué, gehe,
  part à la fin"). Each scene has its own example, the one its point needs: never the same German
  sentence in two scenes (an earlier one may come back only transformed, or in the last scene's recap);
  a scene that names dass or wenn gives an example with it ("Ich weiß, dass du müde bist." : je sais que
  tu es fatigué). A wrong sentence is said as wrong ("l'erreur fréquente : ..."), never as a plain example.
- Every German word or sentence in the narration is written between « » (« Obwohl ich müde bin », « bin »,
  « trotzdem »): the voice says what is between « » in German, the rest in French. A whole German sentence
  is NOT translated aloud: its French meaning is written under it on screen; say a meaning only when it IS the
  point (a false friend: « bekommen » veut dire recevoir, pas devenir). The voice explains the error, it does
  not read the subtitles of the examples.
- The wrong sentence is really wrong German, not a correct sentence with another meaning: « Ich gehe im
  Park » is correct (je me promène dans le parc), so it is never "the error"; for the two-case prepositions,
  use a verb of placing or going to a place (« Ich lege das Buch auf dem Tisch » is the error, « auf den
  Tisch » the right one).
- No comparison with English (« ressemble à l'anglais become »): the viewer learns German from French.
- Never describe a drawing (« un point bleu », « une flèche rouge »): the screen shows the German sentences
  themselves; the memo is a sentence to remember, not a picture.
"""
# The language channel's contract (agent002 "format": "exam_error", its "acts"): one scene per act.
EXAM_ERROR_RULES = """
- EXACTLY FIVE scenes, one per act of the outline's "acts", in that order (scene_id 1 to 5), each its own
  example: 1. the exam error (« the wrong sentence » next to « the right one », what it costs at the Goethe
  or telc exam); 2. the French trap (the French sentence copied word for word, why the reflex is logical);
  3. the mechanism (by the outline's "kind": syntax, the words that move; cases, the article or ending that
  changes and the question that decides it; vocabulary, the wrong word replaced by the right one); 4. the
  B2 version (a plain B1 sentence, then the B2 one an examiner rewards); 5. the memo for the exam day (the
  one image to remember, a closing sentence wishing good luck for the exam).
- The plan has one part per scene after the hook (scenes 2 to 5, the memo too), in everyday words (the
  episode a1_01 of 2026-11-20 announced three of the four: its plan was dropped, the video had none).
"""
# An episode of the programme (agent001 "curriculum"): its pair, its level, and the video's ending.
EPISODE_RULES = """
- This is episode {id}, level {level}. Scene 1 says the curriculum's pair word for word: « {wrong} » {type_said},
  then « {right} ». {level_rule}
- The LAST scene ends, after the memo, in three short sentences: the one reflex to keep from this lesson; {teaser};
  then « Abonnez-vous pour ne pas rater la suite du programme jusqu'au B2. »
"""
TYPE_SAID = {"error": "(the error)", "upgrade": "(correct but less natural: NEVER called an error)"}


def episode_rules(outline):
    """The prompt section for an episode of the programme, "" for any other video."""
    episode, following = outline.get("episode"), outline.get("next_episode")
    if not episode:
        return ""
    level = episode.get("level", "")
    if not following:
        teaser = "a sentence saying the programme is complete"
    elif outline.get("level_change"):
        teaser = (f"a sentence celebrating the end of level {level} and announcing that the next video starts "
                  f"level {following['level']} with « {following['topic']} »")
    else:
        teaser = (f"one question that makes the viewer want the next episode, on its trap: « {following['topic']} » "
                  f"(« Dans le prochain épisode, ... »)")
    level_rule = ("Never mention B1, B2 or a later level: the viewer is at " + level + "."
                  if level in ("A1", "A2") else "")
    return EPISODE_RULES.format(id=episode["id"], level=level, wrong=episode["wrong_example"], right=episode["right_example"],
                                type_said=TYPE_SAID.get(episode.get("type"), TYPE_SAID["error"]), level_rule=level_rule,
                                teaser=teaser)


def episode_problems(scenes, outline):
    """What an episode's script must hold (the programme of 2026-11-20): the pair in scene 1, no higher level
    named at A1/A2, the ending (the next episode, the call to subscribe)."""
    episode = outline.get("episode")
    if not episode or not scenes:
        return []
    problems, first, last = [], str(scenes[0].get("narration_text") or ""), str(scenes[-1].get("narration_text") or "")
    said = [tokens(q) for _, _, q in foreign_quotes(first, "de", tokens(episode["wrong_example"] + " " + episode["right_example"]))]
    for name in ("wrong_example", "right_example"):
        if tokens(episode[name]) not in said:
            problems.append(f"scene 1 does not say « {episode[name]} » word for word, between « »: it is the episode's "
                            f"{'error' if name == 'wrong_example' else 'right sentence'}")
    if episode.get("level") in ("A1", "A2"):
        # the call to subscribe names the programme's goal ("jusqu'au B2"): the only place a higher level is said
        aside = lambda text: re.sub(r"[^.!?]*abonn[^.!?]*[.!?]?", "", str(text or ""), flags=re.IGNORECASE)
        higher = [s.get("scene_id") for s in scenes if re.search(r"\b(B1|B2|C1)\b", aside(s.get("narration_text")))]
        higher += ["plan"] if re.search(r"\b(B1|B2|C1)\b", json.dumps(outline.get("plan") or "")) else []
        if higher:
            problems.append(f"scenes {higher} name a level above {episode['level']}: the viewer is at {episode['level']}, "
                            f"say « une phrase plus riche », never B1 / B2")
    if "abonn" not in last.lower():
        problems.append("the last scene does not end with « Abonnez-vous pour ne pas rater la suite du programme jusqu'au B2. »")
    if outline.get("next_episode") and not re.search(r"prochain|prochaine|suite|niveau", last, re.IGNORECASE):
        problems.append("the last scene does not announce the next episode")
    return problems
FORMULA_RULES = """
- Physics and maths: say the KEY RELATION of the topic at least once, in words as a teacher says it,
  with the values of the example ("la longueur d'onde vaut deux fois la longueur de la corde divisée par
  n : pour une corde de 60 centimètres et n égal 2, 60 centimètres"); it is written on screen as a
  formula in that scene. One relation in the video, two at most, explained, not a list of formulas.
- Never read a whole system, matrix or table aloud number after number: the screen shows it; say the
  operation and what it changes ("j'ajoute la première ligne à la troisième : les x disparaissent"),
  at most one or two numbers per sentence, and one idea per scene.
- Never a measure out of nowhere ("l'arc mesure 1 200 kilomètres"): a number said comes with where it
  comes from (a given of the example, or worked out aloud from one). Prefer how many times more
  ("deux fois plus loin, une force de gravité quatre fois plus faible"), only when the law gives exactly that, to invented distances.
"""
RETRY_NOTE = """

Your previous answer has these problems; rewrite it without them (same JSON shape):
{problems}"""
LONG_NOTE = ("the scenes have {words} words in all: too long for this video; write at most "
             "{most} words: cut what does not serve the question, keep the example")
SHORT_NOTE = ("the scenes have {words} words in all: at about {pace} words per second the video is too short; "
              "write at least {least} words (the example worked through more slowly, within the limits of words and scenes given above)")


def said_in_full(acronym, text):
    """Whether `text` says the words the acronym stands for: consecutive words (linking words such as
    "du", "de la" skipped) whose initials spell it ("Bureau international du travail": BIT), or, in
    the sentence where it first comes, what it is ("un FPGA, c'est-à-dire une puce...")."""
    first = text.find(acronym)
    # the sentence where it first comes, and the next one ("On mesure le PIB. Le PIB, c'est ...": 2026-12-06,
    # an explanation in its own sentence, never in the middle of one)
    sentence = " ".join(re.split(r"(?<=[.!?…])\s+", text[first:])[:2]) if first >= 0 else ""
    if EXPLAINED.search(text[max(0, text.rfind(".", 0, first) + 1):first] + sentence):
        return True
    initials = "".join(unicodedata.normalize("NFD", w)[0].upper() for w in re.findall(r"[^\W\d_]+", text)
                       if w.lower() not in LINK_WORDS and w != acronym)
    return acronym in initials


def undefined_acronyms(scenes, plan):
    """["<where>: \"BIT\" ..."] for each acronym whose first spoken use (hook, plan, then the scenes)
    is not said in full in the same text."""
    spoken = [(f"scene {scenes[0].get('scene_id')}", scenes[0].get("narration_text"))] if scenes else []
    spoken += [("plan", (plan or {}).get("narration"))] + [(f"scene {s.get('scene_id')}", s.get("narration_text")) for s in scenes[1:]]
    seen, problems = set(), []
    for where, text in spoken:
        text = str(text or "")
        for acronym in ACRONYM.findall(text):
            if acronym in seen or ROMAN.fullmatch(acronym) or acronym in CAPITAL_WORDS:
                continue
            seen.add(acronym)
            if not said_in_full(acronym, text):
                problems.append(f'{where}: "{acronym}" is spoken before it is said in full: say what it stands for '
                                f'(or what it is) the first time ("le produit intérieur brut, le PIB"; "un FPGA, c\'est-à-dire une puce '
                                f'dont on peut recâbler les circuits")')
    return problems


def word_count(scenes):
    return sum(len(str(s.get("narration_text", "")).split()) for s in scenes)


def repeated_examples(scenes, language="de"):
    """A language channel: the same German sentence said in two scenes (the German run of 2026-11-16:
    « weil ich krank bin » in scenes 1, 3, 4 and 5, one example all along); the last scene, a recap, may
    say an earlier one again. Sentences of 3 words or more."""
    where = {}
    for scene in scenes[:-1]:
        for _, _, quote in foreign_quotes(scene.get("narration_text"), language):
            if len(tokens(quote)) >= 3:
                where.setdefault(tokens(quote), []).append(str(scene.get("scene_id")))
    return [f"scenes {sorted(set(ids))} all say « {' '.join(said)} »: give each scene its own example, the one its "
            f"point needs (another verb, a sentence with dass or wenn where the scene names them, the clause in front); "
            f"an earlier sentence comes back only transformed" for said, ids in where.items() if len(set(ids)) > 1]


def acts_problems(scenes, acts):
    """The language channel's five acts: one scene each (the contract of 2026-11-20); [] for other formats."""
    if not acts or len(scenes) == len(acts):
        return []
    return [f"{len(scenes)} scenes: the video has EXACTLY {len(acts)}, one per act in this order: " + "; ".join(
        f"{i}. {act}" for i, act in enumerate(acts, start=1))]


# A digit said as a word without its article reads as another phrase (the microprocessor video of 2026-12-07:
# "zéro correspond à un état électrique bas, un à un état électrique haut" was heard "un à un", one by one).
BARE_DIGIT = re.compile(r"(?:^|[,;:]\s*|\bet\s+)(zéro|un)\s+à\s+(?:un|une|zéro)\b", re.IGNORECASE)


def bare_digits(scenes, plan=None):
    """Scenes where a value 0 or 1 said without its article runs into what follows ("…, un à un état haut")."""
    texts = [(f"scene {s.get('scene_id')}", str(s.get("narration_text") or "")) for s in scenes]
    texts += [("plan", str((plan or {}).get("narration") or ""))] if isinstance(plan, dict) else []
    return [f"{where}: « {m.group(0).strip(' ,;:')} » is heard as another phrase (« un à un » = one by one): say the "
            f"value with its article, « le {m.group(1).lower()} correspond à … »"
            for where, text in texts for m in BARE_DIGIT.finditer(text)]


def story_problems(scenes, outline):
    """A story's scenes against the outline's beats (app/story_contract.py); nothing for the other videos."""
    if not story_contract.is_contract(outline):
        return []
    beats = outline.get("beats") or []
    return story_contract.script_problems(story_contract.stamp_scenes(scenes, beats), beats)


COMPUTED_RULES = """
- Worked examples: the outline's "computed" gives examples already calculated by a program. "beat" is the place of its beat in
  "learning_outline" (from 1): follow the example in that beat's scene, from its inputs to its result, and say the
  result with the figure of "say", in words: two decimals at most are said ("un virgule cinquante-cinq"), the screen shows the
  others. These results are exact: never change one, never calculate another in its place. "data" gives the steps you may mention.
"""
UNSAID = "the worked example"     # how compute_catalog.unsaid's lines start
SOFT = (UNSAID, "style:")         # asked again once, but not a reason to hold the video
ABOUT_SOURCES = re.compile(r"\b(?:les|la|nos|des|cette|ces) sources?(?: \w+)? (?:rapport|indiqu|précis|consult|dis|affirm|présent)\w*", re.IGNORECASE)

# the narration telling what the picture does (the Riemann run of 2026-12-15: 10 scenes of 14 opened on it)
ABOUT_SCREEN = re.compile(r"\b(?:voyez|regardez|observez)\b|\b(?:à|sur) l['’]écran\b|\bse colore|\bapparaissent? (?:sur|à)\b|\best barrée?\b|\bsont barrée?s\b",
                          re.IGNORECASE)

# « Un crible, c'est une méthode qui... »: fine once, a dictionary when it comes back in every scene (11 times on 2026-12-15)
DEFINITION = re.compile(r"(?:^|[.!?:]\s+)(?:Une?|Les?|La|L['’])\s?[^.,!?]{2,60}, c['’](?:est|étai(?:t|ent)|e sont)\b|, ce sont\b")


def style_problems(scenes):
    """A story that ends nearly every scene on a question (the Riemann trial of 2026-12-15: 13 of 15), or that talks to the
    viewer about its sources."""
    asking = [s.get("scene_id") for s in scenes if str(s.get("narration_text") or "").rstrip(" »\"").endswith("?")]
    problems = [] if len(scenes) < 6 or len(asking) <= len(scenes) / 2 else [
        f"style: {len(asking)} scenes of {len(scenes)} end on a question ({', '.join(str(a) for a in asking)}): keep it for the hook and "
        "3 or 4 turns of the story; the others end on their result or on a plain link to the next scene"]
    showing = [s.get("scene_id") for s in scenes if ABOUT_SCREEN.search(str(s.get("narration_text") or ""))]
    if len(showing) > 2:
        problems.append(f"style: {len(showing)} scenes ({', '.join(str(a) for a in showing)}) describe the screen (« Voyez », « Regardez », "
                        "« À l'écran », « se colore de vert »): the viewer sees it; start on the person, the year or the idea")
    defined = sum(len(DEFINITION.findall(str(s.get("narration_text") or ""))) for s in scenes)
    if defined > 3:
        problems.append(f"style: {defined} definitions on the same model (« Un crible, c'est une méthode qui… »): show the thing at work first, "
                        "then name it (« on barre les multiples : c'est le crible »), or vary the sentence")
    return problems + [f"style: scene {s.get('scene_id')} talks about its sources (« {m.group(0)} »): say the fact itself, as a storyteller"
                       for s in scenes for m in [ABOUT_SOURCES.search(str(s.get("narration_text") or ""))] if m]


def style_rules(outline, domain):
    """The channel's way of telling (app/channel_profiles.py) and the results already calculated."""
    return channel_profiles.section(domain, "script") + (COMPUTED_RULES if outline.get("computed") else "")


def script_problems(answer, domain=None, acts=None, outline=None, drawn=False):
    """(problems: acronyms used before being said in full, a language channel's repeated examples and acts, a drawn
    channel's pictures (show_problems); the scenes' word count): what a retry is asked to fix."""
    scenes = answer.get("scenes") or []
    return (undefined_acronyms(scenes, answer.get("plan")) + bare_digits(scenes, answer.get("plan"))
            + (repeated_examples(scenes) if domain == "language" else [])
            + series.made_problems(scenes, outline) + series.length_problems(scenes, outline) + series.opening_problems(scenes, outline)
            + (show_problems(scenes, domain, in_series=(outline or {}).get("series") or False) if drawn else [])
            + acts_problems(scenes, acts) + episode_problems(scenes, outline or {})
            + story_problems(scenes, outline)
            + (style_problems(scenes) if story_contract.is_contract(outline) else [])
            + compute_catalog.unsaid((outline or {}).get("computed"), [s.get("narration_text") for s in scenes])
            + (story_contract.ending_problems(scenes, answer.get("plan"), outline.get("beats") or [], outline.get("timeline"))
               if story_contract.is_contract(outline) else []), word_count(scenes))


# The copy-edit (2026-12-06, the user on the German video of 2026-12-05: "les maladresses du texte français":
# « L'ajout ne change pas le mécanisme, il l'entraîne », « au Goethe ou au telc, l'erreur d'examen est
# fréquente », the suitcase "au terminus" three times, "imagine" then "abonnez-vous"). A second call reads the
# script as an editor; its text is kept only if it changed nothing but the French (edit_problems).
EDIT_PROMPT = """You are the French copy editor of a spoken educational video. Here are its narration texts, scene
by scene, and the plan announced after the hook (JSON): {texts}
Rewrite each text in natural, idiomatic spoken French, as a good teacher says it to a class, and fix:
- a sentence that is clumsy, too dense, or means nothing on its own ("L'ajout ne change pas le mécanisme, il
  l'entraîne"): say plainly what it means;
- an image, a metaphor or a phrase repeated: at most twice in the whole video (then say it plainly); but the NAME of a thing stays the same word all along,
  never a synonym for variety;
- the viewer addressed one way all along: "vous" (never "tu", never an imperative in the "tu" form: "imagine", "retiens" become
  "imaginez", "retenez");
- an awkward opening ("Au Goethe ou au telc, l'erreur est fréquente" -> "À l'examen du Goethe ou du telc, c'est
  une erreur fréquente");
- a word or a calque that is not French, a wrong preposition or agreement;
- an explanation in the middle of a sentence ("la zone linéaire, c'est-à-dire le réglage progressif, sert à
  amplifier"; "le BIT, Bureau international du travail, publie..."): the listener loses the thread. Move it
  into a short sentence of its own, right before or after ("La zone linéaire, c'est le réglage progressif. Elle
  sert à amplifier.").
Keep EXACTLY: every « quoted » text, character for character (they are German examples or exact words the
screen shows); every number, unit and name; every fact; the order of the ideas; what each scene explains and
its example; the words in the plan that announce each part; about the same length (within 10 %).
IMPORTANT: PERFECT FRENCH. Answer with JSON only, the same shape:
{{"scenes": [{{"scene_id": 1, "narration_text": "..."}}], "plan": "..."}}"""
PLAN_LOST = "the plan lost the words announcing its parts"
EDIT_LENGTH = 0.15         # the edited script's words: within this share of the original's


def numbers_of(text):
    return sorted(re.findall(r"\d+(?:[.,]\d+)?", str(text or "")))


def quotes_of(text):
    return sorted(re.findall(r"«[^«»]*»", str(text or "")))


def edit_problems(before, after, plan_cues=()):
    """Why the edited texts cannot replace the originals (a list), or []: one text per scene, the same « » quotes
    and numbers in each, the plan's cues kept, about the same length."""
    old, new = before["scenes"], after.get("scenes")
    if not isinstance(new, list) or len(new) != len(old):
        return [f"{len(new) if isinstance(new, list) else 'no'} scenes for {len(old)}"]
    problems = []
    for a, b in zip(old, new):
        text = b.get("narration_text") if isinstance(b, dict) else None
        if not isinstance(text, str) or not text.strip():
            problems.append(f"scene {a.get('scene_id')}: no text")
            continue
        if quotes_of(text) != quotes_of(a.get("narration_text")):
            problems.append(f"scene {a.get('scene_id')}: the « » quotes changed")
        if numbers_of(text) != numbers_of(a.get("narration_text")):
            problems.append(f"scene {a.get('scene_id')}: the numbers changed")
    plan = after.get("plan")
    if before.get("plan") is not None and (not isinstance(plan, str) or any(c.lower() not in plan.lower() for c in plan_cues)):
        problems.append(PLAN_LOST)
    words = lambda texts: sum(len(str(t).split()) for t in texts)
    w0, w1 = words(s.get("narration_text") for s in old), words(b.get("narration_text") for b in new if isinstance(b, dict))
    if w0 and abs(w1 - w0) > EDIT_LENGTH * w0:
        problems.append(f"{w1} words for {w0}")
    return problems


def copy_edit(answer, domain, acts, outline, drawn=False):
    """The script's French, read again by an editor (EDIT_PROMPT): the edited answer if it passes edit_problems
    and script_problems finds nothing new, else the original. Returns (answer, a note for the log)."""
    plan = answer.get("plan") if isinstance(answer.get("plan"), dict) else None
    before = {"scenes": [{"scene_id": s.get("scene_id"), "narration_text": s.get("narration_text", "")} for s in answer.get("scenes") or []],
              "plan": plan.get("narration") if plan else None}
    try:
        after = ask_json(llm_call, EDIT_PROMPT.format(texts=json.dumps(before, ensure_ascii=False)))
    except Exception as exc:               # the edit is a bonus: never the reason a script is lost
        return answer, f"copy-edit skipped ({type(exc).__name__}: {exc})"
    cues = [str(p.get("cue") or "") for p in (plan or {}).get("parts") or [] if p.get("cue")]
    given, texts = isinstance(after, dict) and after.get("scenes"), before["scenes"]
    if isinstance(given, list) and len(given) == len(texts):      # a scene whose figures, quotes or length changed stays as it was, not the seven others with it
        size = lambda t: len(str(t).split())      # noqa: E731
        right = lambda a, b: isinstance(b, dict) and not [p for p in edit_problems({"scenes": [a]}, {"scenes": [b]}) if p.startswith("scene")] \
            and abs(size(b["narration_text"]) - size(a["narration_text"])) <= max(3, EDIT_LENGTH * size(a["narration_text"]))      # noqa: E731
        after = {**after, "scenes": [b if right(a, b) else {**a} for a, b in zip(texts, given)]}
    problems = edit_problems(before, after if isinstance(after, dict) else {}, cues)
    if PLAN_LOST in problems:                  # only the plan stays as it was: every correction of the scenes was thrown away for it, on each trial of 2026-12-25
        problems, after = [p for p in problems if p != PLAN_LOST], {**after, "plan": before["plan"]}
    edited, back = json.loads(json.dumps(answer)), []
    if not problems:
        count = lambda script: len(script_problems(script, domain, acts, outline, drawn)[0])      # noqa: E731
        for number, (scene, text) in enumerate(zip(edited["scenes"], after["scenes"])):
            was = json.loads(json.dumps(scene))
            again = placed.retold(scene, text["narration_text"].strip()) if scene.get("told") else None
            if scene.get("told") and again is None:       # its passages cannot be found again: this scene stays as it was
                continue
            scene["narration_text"] = text["narration_text"].strip()
            if again:
                scene["told"] = again
                placed.join_told(scene)
            if scene["narration_text"] != was["narration_text"]:        # scene by scene: one that says a word too many on a step had every correction thrown away (13 times of 16, 2026-12-27)
                alone = {**edited, "scenes": [*edited["scenes"][:number], was, *edited["scenes"][number + 1:]]}
                if count(edited) > count(alone):
                    edited["scenes"][number] = was
                    back.append(str(scene.get("scene_id")))
        if plan:
            spoken, edited["plan"]["narration"] = edited["plan"]["narration"], after["plan"].strip()
            if count(edited) > count({**edited, "plan": {**edited["plan"], "narration": spoken}}):
                edited["plan"]["narration"] = spoken
    if problems:
        return answer, f"copy-edit dropped: {problems}"
    changed = sum(a.get("narration_text") != b["narration_text"] for a, b in zip(answer["scenes"], edited["scenes"]))
    return edited, f"copy-edit: {changed} scene(s) rewritten" + (f", scene(s) {', '.join(back)} kept as they were (new problems)" if back else "")


TRUE_PROMPT = """You check the facts of a short French educational video for beginners BEFORE anything is drawn. Its voice, scene by scene, cut in passages; DRAWN: what each step's picture shows, worked
out by the program, exact.
{scenes}
Find ONLY the passages that say something false, or stronger than the truth: an absolute that is not (« instantanément », « parfaitement régulière », « toujours », « garantit », « complètes »), a figure
rounded and said as exact, a cause that is not the cause, a maximum said as the final value, a certainty about what is only likely, a sentence that does not agree with DRAWN at that step.
Not a fault: a simplification that stays true, what is left out, a round figure said with « environ », style, a question, the announcement of the next video.
For each: the passage's scene and number, and "say": the WHOLE passage again with the least change (take the word out, or soften it: « presque », « environ », « peut », « jusqu'à »), as short,
the same figures, no new object, no new idea. Answer with JSON only: {{"wrong": [{{"scene_id": "2", "passage": 1, "why": "...", "say": "..."}}]}}, {{"wrong": []}} when all is right."""


def made_true(answer, domain, outline, drawn):
    """The facts read before the drawings: « instantanément », « parfaitement régulière », « le prix final » were found once everything was drawn, a revision each (5 of the 19 of
    2026-12-27). A passage is replaced only when it keeps its figures and brings no new problem; the reading is a bonus, never the reason a script is lost."""
    scenes = [s for s in answer.get("scenes") or [] if isinstance(s, dict) and s.get("told")]
    if not scenes:
        return answer
    listed = "\n".join(f"scene {s.get('scene_id')}, DRAWN: {placed.listed(placed.due(s) or []) or 'one picture'}\n" + "\n".join(f"   passage {n} (step {t['step']}): {t['say']}" for n, t in enumerate(s["told"], 1)) for s in scenes)
    try:
        found = ask_json(llm_call, TRUE_PROMPT.format(scenes=listed))
        rows = [r for r in found.get("wrong") or [] if isinstance(r, dict)]
    except Exception as exc:
        print(f"--- {AGENT}: facts not read ({type(exc).__name__}: {str(exc)[:120]})", file=sys.stderr, flush=True)
        return answer
    figures = lambda t: sorted(re.findall(r"\d+(?:[.,]\d+)?", t))      # noqa: E731
    count = lambda script: len(script_problems(script, domain, outline.get("acts"), outline, drawn)[0])      # noqa: E731
    for row in rows:
        scene = next((s for s in answer["scenes"] if str(s.get("scene_id")) == str(row.get("scene_id"))), None)
        n, say = row.get("passage"), str(row.get("say") or "").strip()
        if not scene or not isinstance(n, int) or not 1 <= n <= len(scene.get("told") or []) or not say:
            continue
        was = scene["told"][n - 1]["say"]
        if say == was or figures(say) != figures(was) or ("?" in was) != ("?" in say) or len(say.split()) > len(was.split()) + 4:
            continue
        new = json.loads(json.dumps(scene))
        new["told"][n - 1]["say"] = say
        placed.join_told(new)
        one = {**answer, "scenes": [new if s is scene else s for s in answer["scenes"]]}
        if count(one) <= count(answer):
            answer = one
            print(f"--- {AGENT}: scene {row['scene_id']}, made true: « {was} » -> « {say} » ({str(row.get('why'))[:160]})", file=sys.stderr, flush=True)
    return answer


TARGETED_PROMPT = """You revise the narration of a short animated educational video. Here is its whole script (JSON):
{script}

The QA asked for corrections on scene(s) {ids} only. Rewrite ONLY those scenes:
- fix exactly what the QA asked, nothing else, with the least change: take out or soften the words that are wrong; what is missing is never added by naming a thing that this scene's picture does not show (a regulator named at the end, and drawn nowhere, cost another revision);
- keep each scene's role in the video, the facts and the words the other scenes rely on, and the language;
- keep about the same length; the narrator speaks about {pace} words per second: set duration_sec accordingly;
- never change, return or renumber the other scenes.
{rules}
Answer with JSON only:
{{"scenes": [{{"scene_id": ..., "narration_text": "...", "duration_sec": 15, "key_visual_moment": "..."{show}}}]}}
A scene that has "told": rewrite "told" ([{{"step": 1, "say": "..."}}], what is said while each step of its drawing appears, in order, 0 for what an earlier scene already showed; narration_text is made of them), not narration_text."""
TARGETED_DROP = """- a scene (never the first nor the last) whose idea another scene already shows is left out rather than rewritten: answer {"scene_id": ..., "drop": true} for it;
"""
# « 98,6 % : vitesse plafonnée » sent back three times: the voice was corrected each time, the label stayed in the video (2026-12-27)
TARGETED_PICTURE = """- the words written in the scene's own picture ("show"."state": labels, symbols, sentence) are read by the viewer too: when what the QA found wrong is written there, or means the same thing there, correct it there, and return the whole "show" with the same "piece". Otherwise leave "show" out;
"""
TARGETED_SHOW = ', "show": {"piece": "...", "state": {...}, "need": "...", "why": "...", "idea": "...", "sees": "...", "result": "..."}'


def targeted_script(previous, targets, rules, pace, drawn=False, in_series=False, domain=None):
    """A revision the QA aimed at some scenes asks the model for those scenes only (user request 2026-12-07: the
    Riemann revision for one word of scene 9 rewrote all 14 scenes, renumbered them, and agent004 redrew all 14).
    Returns the previous script with the rewritten scenes, or None (the full rewrite is then asked) when there is
    no previous script, a target is not one of its scenes, or the answer misses a target."""
    old = [s for s in (previous or {}).get("scenes") or [] if isinstance(s, dict)]
    ids = [str(s.get("scene_id")) for s in old]
    if not old or not targets or not set(targets) <= set(ids):
        return None
    wanted = [i for i in ids if i in targets]
    script = {"scenes": old, "plan": (previous.get("plan") or {}).get("narration") if isinstance(previous.get("plan"), dict) else None}
    answer = ask_json(llm_call, TARGETED_PROMPT.format(script=json.dumps(script, ensure_ascii=False), ids=", ".join(wanted),
                                                            pace=pace, rules=(TARGETED_DROP if in_series else "") + (TARGETED_PICTURE if drawn else "") + rules, show=TARGETED_SHOW if drawn else ""))
    for scene in (answer or {}).get("scenes") or []:
        if isinstance(scene, dict):
            placed.join_told(scene)
    gone = [str(s.get("scene_id")) for s in (answer or {}).get("scenes") or [] if in_series and isinstance(s, dict) and s.get("drop") is True]
    gone = [i for i in gone if i in wanted and i not in (ids[0], ids[-1])][:max(0, len(ids) - series.SCENES[0])]
    new = {str(s.get("scene_id")): s for s in (answer or {}).get("scenes") or []
           if isinstance(s, dict) and isinstance(s.get("narration_text"), str) and s["narration_text"].strip()}
    if not set(wanted) <= set(new) | set(gone):
        return None
    scenes = []
    for scene in old:
        sid = str(scene.get("scene_id"))
        if sid in gone:
            continue
        if sid in targets:
            done = dict(scene, narration_text=new[sid]["narration_text"].strip(), told=new[sid].get("told"))
            placed.join_told(done)
            try:
                done["duration_sec"] = float(new[sid].get("duration_sec") or 0) or len(done["narration_text"].split()) / pace
            except (TypeError, ValueError):
                done["duration_sec"] = len(done["narration_text"].split()) / pace
            if isinstance(new[sid].get("key_visual_moment"), str) and new[sid]["key_visual_moment"].strip():
                done["key_visual_moment"] = new[sid]["key_visual_moment"].strip()
            if isinstance(new[sid].get("film"), dict):
                done["film"] = new[sid]["film"]
            if isinstance(new[sid].get("show"), dict):          # a drawn channel's picture, chosen again
                done["show"] = new[sid]["show"]
                if in_series and domain and undrawable([done], domain, False) and not undrawable([scene], domain, False):      # a piece that does not exist (POTENTIOMETER): the picture it had
                    done["show"] = scene["show"]
            scene = done
        scenes.append(scene)
    plan = previous.get("plan")
    if gone:
        print(f"--- {AGENT}: scene(s) {', '.join(gone)} left out: their idea is already shown", file=sys.stderr, flush=True)
        if isinstance(plan, dict) and isinstance(plan.get("parts"), list):
            plan = {**plan, "parts": [p for p in plan["parts"] if str(p.get("scene_id")) not in gone]}
    return {"scenes": scenes, "plan": plan, "question": previous.get("question")}


RECHECKS = 3


def named(problem):
    """The scenes a problem speaks of."""
    head = problem.split(":")[0]
    return set(re.findall(r"\bscenes? (\d\w*)", head)) | set(re.findall(r"(?:\band|,) (\d\w*)\b", head) if head.startswith("scenes") else [])


def with_answer(answer, rules, pace, drawn, domain, outline):
    """The voice says the answer in words before it stops: the eardrum bent on screen and « that is the pain » was never said, the review let it through (trial « plongeur », 2026-12-26).
    The last scene alone is asked again, once, and kept only when it brings no new problem."""
    part = outline.get("series") or {}
    voice = lambda a: {"question": part.get("question"), "voice_of_the_video": " ".join(str(s.get("narration_text") or "") for s in a["scenes"])}      # noqa: E731
    if not part.get("question") or not answer.get("scenes") or not decide.refused(decide.ANSWERED, voice(answer)):
        return answer
    last = str(answer["scenes"][-1].get("scene_id"))
    print(f"--- {AGENT}: the answer is never said: scene {last} asked again", file=sys.stderr, flush=True)
    again = targeted_script(answer, {last}, rules + f"\nThis last scene stops before the answer. The video's question: « {part['question']} ». Say its answer in plain words on the last step of the drawing"
                            f" (the idea: {part.get('idea') or ''}), every step of the drawing told, nothing named that is not drawn.\n", pace, drawn, True, domain)
    if not again:
        return answer
    again = series.impose(again, outline)
    hard = lambda a: [p for p in script_problems(a, domain, outline.get("acts"), outline, drawn)[0] if not p.startswith(SOFT)]      # noqa: E731
    return again if len(hard(again)) <= len(hard(answer)) else answer


def recheck(answer, rules, pace, drawn, domain, outline, targets=None):
    """Scenes read by the script's checks after the QA had them rewritten, or (targets) still wrong in a first text: what is wrong in them is asked again,
    only there, the other scenes untouched. The best answer is kept."""
    mine = targets is not None
    targets = targets if mine else targeted_scenes() or set()

    def wrong(script):
        return [p for p in script_problems(script, domain, outline.get("acts"), outline, drawn)[0] if not p.startswith((*((SOFT,) if isinstance(SOFT, str) else SOFT), "plan:")) and (not named(p) or named(p) & targets)]      # "plan:": no scene can repair it
    problems, tried = wrong(answer), []
    for _ in range(RECHECKS):
        left = {str(s.get("scene_id")) for s in answer["scenes"]} & targets
        if not problems or not left:
            break
        print(f"--- {AGENT}: the rewritten scene(s) asked again: {problems}", file=sys.stderr, flush=True)
        again = targeted_script(answer, left, rules + "\nYour rewriting of these scenes still has these problems, fix them all:\n" + "\n".join(f"- {p}" for p in [*problems, *tried])
                                + "\n", pace, drawn, bool(outline.get("series")), domain)
        if again and mine:                     # a first text: its pictures were made with the plan
            again = series.impose(again, outline)
        tried = []
        for sid in sorted(left) if again else []:              # scene by scene: a right one was thrown away with a wrong one, and the same list asked again, word for word
            new = next((s for s in again["scenes"] if str(s.get("scene_id")) == sid), None)
            one = {**answer, "scenes": [new if str(s.get("scene_id")) == sid else s for s in answer["scenes"] if new or str(s.get("scene_id")) != sid], "plan": again.get("plan") if not new else answer.get("plan")}
            more = wrong(one)
            if len(more) < len(problems):
                answer, problems = one, more
            else:                              # what was wrong in the refused try, told too
                tried += [f"(your last try) {p}" for p in more if p not in problems]
    if problems:
        print(f"--- {AGENT}: the rewritten scene(s) still have: {problems}", file=sys.stderr, flush=True)
    return answer


def kept_words(scenes, previous):
    """A revision rewrites only the scenes the QA named (qa_feedback.targeted_scenes): the others keep their previous
    words and length, so agent004 keeps their drawings. Only when the new script has the same scenes as the previous
    one (same ids, same order); otherwise the new script is taken whole. Returns (scenes, ids kept)."""
    targets = targeted_scenes()
    old = [s for s in (previous or {}).get("scenes") or [] if isinstance(s, dict)]
    if targets is None or [str(s.get("scene_id")) for s in old] != [str(s.get("scene_id")) for s in scenes]:
        return scenes, []
    merged = [o if str(o.get("scene_id")) not in targets else n for n, o in zip(scenes, old)]
    return merged, [str(o.get("scene_id")) for o in old if str(o.get("scene_id")) not in targets]


def run(channel_id: str, settings: dict, routes: list) -> dict:
    folder = channel_dir(channel_id)
    output_path = os.path.join(folder, "script.json")
    run_id = provenance.check_inputs(channel_id, AGENT, ["outline.json"])
    outline = load_json(os.path.join(folder, "outline.json"))
    if not outline:
        return finish(channel_id, AGENT, "script", "critical", output_path, error="missing outline.json")

    try:
        qa_section, qa_feedback = feedback_section(AGENT, "script", DRAWABLE)
        if qa_feedback:
            print(f"--- {AGENT}: QA feedback (revision {qa_feedback['revision']}): {qa_feedback['blocking_issues']} "
                  f"blocking issue(s): added to the prompt", file=sys.stderr, flush=True)
        pace, least, most = channel_pace(settings, channel_id)
        story = outline.get("format") == "story"
        if story:                          # the story is told in full: a longer video is fine (2026-12-05)
            factor = pace / WORDS_PER_SEC
            least, most = round(STORY_WORDS[0] * factor), round(STORY_WORDS[1] * factor)
        domain = (find_route(routes, channel_id) or {}).get("domain")
        drawn = domain != "language" and drawn_channel(channel_id)      # the picture is chosen with the words
        drawing = show_rules(domain, about=json.dumps(outline, ensure_ascii=False), built=not outline.get("series"),
                             made=None if qa_feedback else outline.get("pictures") if outline.get("drawings") else None) + series.script_rules(outline) + series.made_note(outline) if drawn else ""
        if outline.get("series"):          # one idea, about two minutes, for a beginner (app/series.py)
            least, most = (round(n * pace / WORDS_PER_SEC) for n in series.WORDS)
            least = min(least, series.room(outline)) if series.room(outline) < series.THIN else least       # 110 words asked twice of drawings that had room for 60: refused, never repaired (trial « epargne », 2026-12-27)
        rules = drawing + qa_section + style_rules(outline, domain) + (FORMULA_RULES if domain in FORMULA_DOMAINS else "") + (LANGUAGE_RULES if domain == "language" else "")
        answer = targeted_script(load_json(output_path), targeted_scenes(), rules, pace, drawn, bool(outline.get("series")), domain) if qa_feedback else None
        if answer:
            print(f"--- {AGENT}: targeted revision: only scene(s) {', '.join(sorted(targeted_scenes()))} asked again",
                  file=sys.stderr, flush=True)
        prompt = (PROMPT.replace("(90 to 180 seconds total)", "(3 to 5 minutes: a story, then an explanation)") if story
                  else PROMPT).format(outline=outline, pace=pace, least=least, most=most).replace(
            "\nAnswer with JSON only", qa_section + {"project": PROJECT_RULES, "problem": PROBLEM_RULES, "course": COURSE_RULES}.get(outline.get("format"), "")
            + (FORMULA_RULES if (find_route(routes, channel_id) or {}).get("domain") in FORMULA_DOMAINS else "")
            + (LANGUAGE_RULES if (find_route(routes, channel_id) or {}).get("domain") == "language" else "")
            + (EXAM_ERROR_RULES if outline.get("format") == "exam_error" else "")
            + episode_rules(outline)
            + style_rules(outline, domain)
            + (STORY_RULES.format(least=least, most=most) if story else "")
            + drawing + "\nAnswer with JSON only", 1)
        if drawn:
            if outline.get("drawings"):
                prompt = prompt.replace('"narration_text": "...", "duration_sec"', '"told": [{"step": 1, "say": "..."}, {"step": 2, "say": "..."}], "duration_sec"')
            prompt = prompt.replace('"key_visual_moment": "..."}]', '"key_visual_moment": "...", "show": {"piece": "...", '
                                    '"state": {...}, "need": "...", "why": "...", "idea": "...", "sees": "...", "result": "..."}}]')
        shorter = lambda script: {**script, "scenes": [placed.tightened(s, lambda p: ask_json(llm_call, p)) if isinstance(s, dict) else s for s in script.get("scenes") or []]} if outline.get("series") else script      # noqa: E731
        if answer:
            answer = shorter(series.announced(answer, outline))
        if answer:                         # checked too: a scene rewritten for the QA went on with its mistakes, and came back as one more revision (2026-12-25)
            answer = recheck(answer, rules, pace, drawn, domain, outline)
        targeted, built = bool(answer), not outline.get("series")        # a part of a series shows ready drawings only
        answer = answer or shorter(series.impose(ask_json(llm_call, prompt), outline))
        acronyms, words = script_problems(answer, domain, outline.get("acts"), outline, drawn)
        # a channel with its own length (the German run 5 of 2026-11-20: 419 words for 270 to 330) is held to it
        capped = isinstance((settings.get("voice_by_channel", {}).get(channel_id) or {}).get("words"), list)
        capped = capped or story or bool(outline.get("series"))               # a story stays under about 5 minutes
        too_long = capped and words > most
        # once more, told what: a viewer never lost on a word, nor rushed. A part of a series: up to three times, correcting its own
        # script (2026-12-22: written again from nothing, the same picture came back twice)
        for _ in range(2 if outline.get("series") else 1):
            too_long = capped and words > most
            if targeted or not (acronyms or words < least or too_long):
                break
            notes = acronyms + ([SHORT_NOTE.format(words=words, pace=pace, least=least)] if words < least else []) \
                + ([LONG_NOTE.format(words=words, most=most)] if too_long else [])
            print(f"--- {AGENT}: asked again: {notes}", file=sys.stderr, flush=True)
            before = f"\nYour previous answer, to correct (keep what is right):\n{json.dumps(answer, ensure_ascii=False)}\n" if outline.get("series") else ""
            again = series.impose(ask_json(llm_call, prompt + before + RETRY_NOTE.format(problems="\n".join(notes))), outline)
            again = shorter(again)
            left, more = script_problems(again, domain, outline.get("acts"), outline, drawn)
            shortfall = lambda n: max(0, least - n) + (max(0, n - most) if capped else 0)
            if again.get("scenes") and len(left) <= len(acronyms) and (len(left), shortfall(more)) < (len(acronyms), shortfall(words)):
                answer, acronyms, words = again, left, more
        hard = [p for p in acronyms if not p.startswith(SOFT)]
        if outline.get("series") and not targeted and hard and answer.get("scenes"):      # what is left after a whole rewriting: only the scenes concerned
            ids = {str(s.get("scene_id")) for s in answer["scenes"]}
            answer = recheck(answer, rules, pace, drawn, domain, outline, set().union(*map(named, hard)) & ids or ids)
            acronyms, words = script_problems(answer, domain, outline.get("acts"), outline, drawn)
        stuck = undrawable(answer.get("scenes") or [], domain, built) if drawn else []
        if stuck:                              # the same impossible picture after every attempt: the stronger model, once
            print(f"--- {AGENT}: pictures that cannot be drawn, asked to the stronger model: {stuck}", file=sys.stderr, flush=True)
            again = ask_json(llm_call, prompt + f"\nYour previous answer, to correct (keep what is right):\n{json.dumps(answer, ensure_ascii=False)}\n"
                                            + RETRY_NOTE.format(problems="\n".join(stuck + [a for a in acronyms if a not in stuck])), difficult=True)
            again = series.impose(again, outline)              # its text comes in passages, as everywhere else (trial « pwm » crashed on it)
            for scene in again.get("scenes") or []:
                placed.join_told(scene)
            if again.get("scenes") and all(s.get("narration_text") for s in again["scenes"]) and len(undrawable(again["scenes"], domain, built)) < len(stuck):
                answer = again
                acronyms, words = script_problems(answer, domain, outline.get("acts"), outline, drawn)
                stuck = undrawable(answer["scenes"], domain, built)
            if stuck:
                raise ValueError("pictures that cannot be drawn: " + "; ".join(stuck)[:500])
        if answer.get("scenes"):
            answer, note = copy_edit(answer, domain, outline.get("acts"), outline, drawn)
            print(f"--- {AGENT}: {note}", file=sys.stderr, flush=True)
            answer = with_answer(answer, rules, pace, drawn, domain, outline)
            if outline.get("series") and drawn:
                answer = made_true(answer, domain, outline, drawn)
            acronyms, words = script_problems(answer, domain, outline.get("acts"), outline, drawn)
    except (RuntimeError, ValueError) as exc:
        return finish(channel_id, AGENT, "script", "critical", output_path, error=str(exc))

    scenes = answer.get("scenes", [])
    if not scenes:
        return finish(channel_id, AGENT, "script", "critical", output_path, error="scenes[] is empty")
    scenes, kept = kept_words(scenes, load_json(output_path) if qa_feedback else None)
    if kept:
        print(f"--- {AGENT}: targeted revision: scene(s) {', '.join(kept)} kept word for word", file=sys.stderr, flush=True)

    soft = [a for a in acronyms if a.startswith(SOFT)]
    soft += [a for a in acronyms if "nothing is said on step(s)" in a]      # asked again up to three times by then: a label may be wrong, the voice is read by the review
    acronyms = [a for a in acronyms if a not in soft]
    if soft:
        print(f"--- {AGENT}: left as it is: {soft}", file=sys.stderr, flush=True)
    broken = story_problems(scenes, outline)
    if broken:                             # an event told before the subject is explained: never drawn, never voiced
        return finish(channel_id, AGENT, "script", "critical", output_path,
                      error=("the story's script breaks its contract: " + "; ".join(broken))[:600])

    # Totals are computed here, never trusted from the LLM.
    script = {
        "scenes": scenes,
        "plan": checked_plan(answer.get("plan"), scenes),
        "question": checked_question(answer.get("question")),
        "total_duration_sec": sum(float(s.get("duration_sec", 0)) for s in scenes),
        "word_count": word_count(scenes),
    }
    for key in ("episode", "next_episode", "level_change", "series"):    # the storyboard and the ending read them (agent004, agent010)
        if outline.get(key) is not None:
            script[key] = outline[key]
    if outline.get("computed"):            # the storyboard draws these values, the QA checks against them
        beat_ids = {n: b.get("id") for n, b in enumerate(outline.get("beats") or [], 1)}
        script["computed"] = [{**c, "scene_ids": [s.get("scene_id") for s in scenes if s.get("beat_id") and s["beat_id"] == beat_ids.get(c["beat"])]}
                              for c in outline["computed"]]
    if outline.get("format") == "story":   # before the file is written: agent004 reads them there (2026-12-15)
        script["format"] = "story"
        script["timeline"] = outline.get("timeline") or []
        for key in ("story_schema_version", "beats"):
            if outline.get(key) is not None:
                script[key] = outline[key]
    save_json(output_path, script)
    provenance.register_artifact(run_id, channel_id, "script.json", AGENT)

    longest = STORY_MAX_SEC if outline.get("format") == "story" else 200
    shortest = 50 if outline.get("series") else 60        # a part of a series: one idea; its real length is held by its words (series.WORDS)
    status = "healthy" if shortest <= script["total_duration_sec"] <= longest and not acronyms and words >= least else "not_healthy"
    short = [s.get("scene_id") for s in scenes if len(str(s.get("narration_text", "")).split()) < MIN_SCENE_WORDS]
    return finish(channel_id, AGENT, "script", status, output_path,
                  data={"scenes": len(scenes), "total_duration_sec": script["total_duration_sec"],
                        "word_count": script["word_count"], "short_scenes": short, "acronyms_undefined": acronyms,
                        "pictures": [s.get("show", {}).get("piece") for s in scenes] if drawn else None})


if __name__ == "__main__":
    run_standalone(run)
