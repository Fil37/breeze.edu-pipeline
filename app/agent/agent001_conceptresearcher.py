"""
INPUT:  app/schemas/routes.json (channel_id, name, domain, target_age_band, persona)
        + app/instance/analytics.json (optional: top_topics, saturated_topics)
OUTPUT: app/instance/{channel_id}/research.json = {concept, misconceptions[], analogies[],
        sources[{title, url, accessed}], difficulty_assessment, why_now}
NOTES:  Never states a fact without a source URL. Never picks a topic listed in
        analytics.saturated_topics. Never reads another channel's folder.
        Imposed topic: if LBREEZE_TOPIC is set and not empty (the orchestrator's --topic, or this
        agent's own --topic), the LLM researches that topic instead of choosing one, the saturated
        check is skipped (the topic was asked for), and research.json records it as "imposed_topic".
        Without it, the LLM chooses freely, as before.
        Novelty: the topic is checked against the channel's topics already made into a video (breeze.db,
        runs that ended healthy or not_healthy): first word by word (the same key words), then by the
        LLM, asked whether it is the same subject in other words or from another angle. A repeat is
        sent back with the reason, up to TOPIC_ATTEMPTS answers; research.json records the check in
        "novelty". An imposed topic is checked too, but only reported.
        Curriculum: a channel whose route names a "curriculum" (app/schemas/german_curriculum.json) takes no
        topic from the LLM: its next episode is the first one not made yet (its id, "a1_01", starts the
        topics in breeze.db), skipping the ones marked "review"; --topic set to an episode id picks that
        one. research.json carries the episode, the next one (for the video's ending) and whether the
        level changes. No LLM call, no sources (the examples are the curriculum's).
        Live research (2026-12-05, app/web_research.py): the LLM's draft is rewritten from Wikipedia articles
        read at the time of the run, every cited URL is opened, and "live_research" records the queries, the
        pages read and the sources verified. Story mode (LBREEZE_STORY=1, --story): the history sections are
        read first and research.json gets "format": "story", a "timeline" (each event with its phase and its quote,
        app/story_contract.py) and a "story_hook".
HEALTH: not_healthy if fewer than 2 sources verified live, if the live research failed, if an imposed topic repeats one already made,
        or if the novelty check could not run (LLM error);
        critical if a story's timeline breaks its contract after one retry, llm_call fails, the answer is not valid JSON, the topic it chose is saturated, or
        every answer repeats a topic already made.
"""

import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # standalone runs

from app.agent import (ask_json, INSTANCE_DIR, channel_dir, db_connect, find_route, finish, llm_call,
                       load_json, parse_llm_json, run_standalone, save_json, skill_active)
from app import provenance, series, story_contract
from app.agent import decide
from app.pieces.show import drawn_channel
from app import web_research

AGENT = "agent001"
# What this agent can do (the studio kit's skills, registered by agent000 at start: "proposed" until the
# user approves their activation on the standup).
SKILLS = [
    {"skill_id": "topic_research", "version": "1.0", "objective": "Choose a topic the channel has not made, with sourced facts",
     "summary": "LLM proposal checked for novelty against breeze.db (key words, then the LLM)."},
    {"skill_id": "curriculum_episode", "version": "1.0", "objective": "Take the next episode of a channel's programme",
     "summary": "No LLM: the first episode not made yet in app/schemas/german_curriculum.json, reviews left out."},
    {"skill_id": "wider_sources", "version": "1.0",
     "objective": "Read more than Wikipedia: your files, official pages and datasheets of the domain, research papers",
     "summary": "app/web_research.py: files in app/assets/sources/ (or its <domain>/ folder), the pages and datasheets "
                "of settings.json research.seeds chosen by keyword (public-page fetches use the configured robots.txt check), abstracts from OpenAlex "
                "and HAL for the sciences; pages kept 30 days in app/instance/research_library/. "
                "Seen in research.json live_research.pages (kind)."},
    {"skill_id": "quote_check", "version": "1.0",
     "objective": "Keep a fact only if the sentence it comes from is really in the page it cites",
     "summary": "From research_planner (QUOTE_FOUND, NUMBER_IN_QUOTE): each fact carries its quote, 25 characters or "
                "more, found in its page, with every figure of the fact in it; the others go to unsourced_facts "
                "and are never said. Seen in research.json live_research.facts_kept / facts_dropped."},
    {"skill_id": "publication_status", "version": "1.0",
     "objective": "Tell a published paper from a preprint or a deposit (Crossref)",
     "summary": "app/web_research.py: each paper of the dossier and each cited source with a DOI is checked on Crossref "
                "(public API, no key): published in a journal, proceedings or book; a preprint; or a deposit (Zenodo, "
                "arXiv: not registered by a publisher). The dossier tells the LLM never to present a preprint or a "
                "deposit as an established result. Seen in research.json live_research.pages[].publication and "
                "sources[].publication."},
    {"skill_id": "story_dates", "version": "1.0",
     "objective": "Give a story its people and dates from Wikidata",
     "summary": "Story mode only: the Wikidata item of the first French article read, with its dates (discovery, "
                "creation, publication), the people it is named after or was discovered, made or written by, and "
                "their birth and death dates, as a dossier page (kind wikidata) the facts can quote."},
]
EMPTY_ANALYTICS = {"top_topics": [], "saturated_topics": [], "by_channel": {}}
TOPIC_ENV = "LBREEZE_TOPIC"      # an imposed topic (set by --topic), for reproducible runs

PROMPT = """You research topics for an educational video channel.
Channel: {name} (domain: {domain}). Audience: age {age}, persona: {persona}.
{scope}
{choice}
Every factual claim must come from a source with a real, public URL. If you cannot cite it, leave it out.
"facts": the 4 to 8 facts a viewer needs to know what is being talked about, each with the figures and
its source. For a measure, a law, a tax, a policy or a news event, ALWAYS: what it is, who proposed it
and when, where it stands now (proposed, voted, rejected, in force), who is concerned (the thresholds,
how many people), what it would bring or cost, the main argument for and against. (A video on the
Zucman tax never said who Zucman is, nor that it concerns fortunes over a threshold, nor where the law
stands: viewers did not know what it was about.)
IMPORTANT: The target audience is French. You MUST write all your output (text, explanations, titles, descriptions, tags) in PERFECT FRENCH. The JSON keys must remain in English, but the VALUES must be in French.
Answer with JSON only:
{{"concept": "...", "misconceptions": ["..."], "analogies": ["..."],
  "facts": [{{"fact": "...", "source": "https://..."}}],
  "sources": [{{"title": "...", "url": "https://..."}}],
  "difficulty_assessment": "...", "why_now": "...",
  "search_terms": ["<the 1 or 2 exact titles of the Wikipedia articles on this concept, in French>"]}}"""
# Live research (app/web_research.py): the draft above is checked against the articles read NOW, and its
# facts and sources rewritten from them only (the Riemann video of 2026-12 came from the LLM's memory alone).
GROUND_PROMPT = """You check and rewrite the research of an educational video against sources read LIVE today.
Draft research (written from memory, NOT trusted): {draft}
LIVE SOURCES (fetched from the web at {queried_at}):
{dossier}
Rewrite the research so that EVERY fact comes from the live sources above: keep a fact of the draft only if a
live source says it (correct its figures to the source's), drop any fact the sources do not support, add the
facts a viewer needs that the sources give. Each fact is {{"fact": "...", "source": "<the URL of the live source
it comes from, exactly as given>", "quote": "<the sentence of that source that says it, copied word for word, 25
characters or more>"}}: a program checks that the quote is in that source and that every figure of the fact is in
the quote; a fact that fails is dropped and never said. Prefer an official page [official], a datasheet
[datasheet] or one of the user's files [yours] for a figure, a rule or a threshold, a paper [paper] for a result.
"sources": the live sources you used (title and URL as given). Keep "concept", "misconceptions", "analogies",
"difficulty_assessment" and "why_now" (correct them if a source contradicts them).
{story}
IMPORTANT: all VALUES in PERFECT FRENCH, the JSON keys in English.
Answer with JSON only, the same keys as the draft{story_keys}."""
# The phases are checked by app/story_contract.py, the quotes by web_research.verify_timeline.
STORY_GROUND = """STORY MODE: the video tells the HISTORY that leads to this subject, explains it, then says what came of
it. Add "timeline": 6 to 12 events in chronological order (fewer if the sources give fewer: never one added to
reach a number), each {"when": "<year or period, as the source writes it>", "who": "<the people>", "label": "<3 to 5 words for
a timeline, 32 characters at most>", "event": "<what was found, asked or tried, one or two sentences>",
"phase": "origin" | "turning_point" | "after", "opens_question": "<the question it leaves open for the next event, or null>",
"source": "<live source URL>", "quote": "<the sentence of that source, or two sentences in a row, copied word for word>"}.
The phases, in this order:
- "origin": 2 to 6 events from BEFORE the subject existed, the older questions and discoveries it grew out of;
- "turning_point": exactly ONE, when the subject itself is stated, found or born;
- "after": up to 5, what came of it (progress, recognition, prizes, where it stands today).
A program checks each quote: it must be in the source, with the year of "when" and every figure of "event" in it;
an event that fails is dropped. Only dates, names and events the live sources give: never a date from memory. An
announcement is said as an announcement, never as a settled result unless the source says it is settled.
Then "story_hook": the one human moment of that history that makes a viewer want to know the rest, ending on the
question the video answers (one or two sentences). It never says the last "after" event nor how the story ends."""
STORY_TERMS = """
This video tells the HISTORY that leads to the subject. "search_terms": up to 5 exact titles of French Wikipedia
articles: the FIRST is the subject's own; the 3 or 4 others are NOT about the subject nor its author, but about what is
OLDER than it: the first question people asked (often centuries before), the problems and discoveries it grew out of,
each by its own article (for the transistor: "Galène (radio)", "Tube électronique", "Semi-conducteur")."""
STORY_RETRY = """

Your previous answer's timeline was refused:
{problems}
Answer again in full, with a timeline that corrects this, from the live sources only."""
STORY_ENV = "LBREEZE_STORY"      # "1": story mode (the orchestrator's --story, the site's "Histoire" button)
# What each domain covers: the concept stays inside it (a "math" channel never gets the seasons).
DOMAIN_SCOPES = {
    "math": "Stay strictly in MATHEMATICS: numbers, fractions, percentages, proportionality, algebra, functions "
            "and their graphs, sequences, probability, statistics, geometry, trigonometry. Never a physics, "
            "astronomy or biology topic, even one that uses some maths.",
    "physics_math": "Stay in PHYSICS (mechanics, energy, waves, fluids, astronomy), with the maths it needs.",
    "electronics": "Stay in ELECTRONICS and electricity: circuits, voltage, current, resistance, components.",
    "economics": "Stay in ECONOMICS: prices, money, inflation, markets, trade, public finance, personal finance.",
    "language": "Stay in the GERMAN LANGUAGE, taught to French speakers preparing the Goethe-Zertifikat or telc "
                "B1/B2: pick ONE error French speakers commonly make there (word order and connectors: obwohl, "
                "weil, damit, um...zu, the passive; cases and prepositions: Wechselpräpositionen, verbs with the "
                "dative or accusative, the genitive; false friends and exam vocabulary: bekommen, aktuell, "
                "eventuell, Nomen-Verb-Verbindungen). The explanation is in French, every example is a short, "
                "correct German sentence with its French meaning.",
}
FREE_CHOICE = """Pick ONE concept that people commonly misunderstand and that can reach an "aha moment" in 90-180 seconds.
Topics that performed well recently: {top}. NEVER pick any of these saturated topics: {saturated}."""
# A topic to BUILD ("réaliser un banc", "construire", "monter", "projet", "pas à pas"): the video is a
# project made step by step, not one concept explained; agent002 and agent003 then plan and write it
# as build stages (research "format": "project").
# A build ("réaliser un banc"), in a channel where things are built: "pas à pas" alone is not one (the maths
# run "le pivot de Gauss pas à pas" of 2026-11-06 became "a solver mounted on a board, switched on").
# Only what the maker does: « comment la pluie et le soleil fabriquent-ils un arc-en-ciel » became a glass ball on an optical bench, in 8 scenes (2026-12-26).
PROJECT_WORDS = re.compile(r"\b(?:réaliser|réalisons|réalisation|construire|construisons|fabriquer|fabriquons|fabrication|monter|montage|projet|banc)\b", re.IGNORECASE)
PROJECT_DOMAINS = ("electronics", "physics_math")
# A question about the world is explained, whatever verb it holds: « comment un GPS arrive-t-il à trouver sa position » was a problem to solve, « pourquoi les différents métaux... » a
# course (2026-12-26). « Comment calcule-t-on... » stays: someone does it.
EXPLAINED = re.compile(r"^\s*(?:pourquoi|quel(?:le)?s?\s+(?:est|sont)|qu['’]est-ce)\b|\w-(?:t-)?(?:ils?|elles?)\b", re.IGNORECASE)


def is_project(topic, route):
    return bool(topic and route.get("domain") in PROJECT_DOMAINS and PROJECT_WORDS.search(topic) and not EXPLAINED.search(topic))


# A worked problem ("résoudre un problème", "trouver le prix"): the problem is stated, set up and solved,
# not turned into one misconception (the cinema problem of 2026-11-07 became "why row operations keep the
# solutions", its statement never given). A course on several things ("les différents montages", or a
# list: "suiveur, inverseur, non inverseur et comparateur"): one scene each, none left out (the AOP
# video of 2026-11-07 was built around "why does it saturate" and dropped the inverter).
PROBLEM_WORDS = re.compile(r"\b(?:résoudre|résolution|problème|trouver|calculer)\b", re.IGNORECASE)
COURSE_WORDS = re.compile(r"\b(?:les\s+différent\w*|cours\s+sur|panorama|tour\s+d['’]horizon|les\s+types\s+de|les\s+familles\s+de)\b",
                          re.IGNORECASE)


def topic_items(topic):
    """The things a topic lists after its colon ("suiveur, inverseur, non inverseur et comparateur, leurs
    gains"): 3 or more short names (a longer tail, "leurs formules de gain", is not one), else []."""
    tail = re.split(r"\s:\s", str(topic or ""), maxsplit=1)[-1]
    items = [i.strip(" .") for i in re.split(r",|\bet\b", tail) if i.strip(" .")]
    items = [i for i in items if len(i.split()) <= 3 and not re.match(r"(?:leurs?|ses|les)\b", i, re.IGNORECASE)]
    return items if len(items) >= 3 else []


def video_format(topic, route):
    """The video's format: "project" (a build), "problem" (a worked problem), "course" (several things,
    one scene each), else None (one concept explained, from its misconception)."""
    if is_project(topic, route):
        return "project"
    if topic and re.match(r"\s*pourquoi\b|(?!\s*quel).*\w-(?:t-)?(?:ils?|elles?)\b", topic, re.IGNORECASE):
        return None
    if topic and PROBLEM_WORDS.search(topic):
        return "problem"
    if topic and (COURSE_WORDS.search(topic) or topic_items(topic)):
        return "course"
    return None
IMPOSED_PROBLEM = """Le sujet est imposé, et c'est un PROBLÈME À RÉSOUDRE : {topic}. Ne pas en choisir un autre.
The concept IS solving this problem. Write a concrete statement a student of the level could be given
(realistic everyday values, ONE solution, whole numbers or simple decimals), its unknowns, the equations
it gives, how the method solves them step by step, and how the answer is checked. The misconceptions are
the mistakes students make solving it (a sign lost, a row operation applied to one side only)."""
IMPOSED_COURSE = """Le sujet est imposé, et c'est un COURS sur plusieurs éléments : {topic}. Ne pas en choisir un autre.
The concept IS the set of these elements, every one of them (none left out): for each, what it is, how it
works, its key formula with typical values (worked out), and a concrete use. The misconceptions are the
confusions between them."""
IMPOSED_PROJECT = """Le sujet est imposé, et c'est un PROJET À RÉALISER pas à pas : {topic}. Ne pas en choisir un autre.
The concept IS this project: what is built and what it does once finished. Research its stages in the
order they are built (the parts of each, with real values, and what each does), how they are wired,
how each stage is checked, and the mistakes a beginner makes building it (they are the misconceptions).
Add to the JSON "stages": ["...", "..."], the build stages in order."""
IMPOSED = """Le sujet est imposé : {topic}. Ne pas en choisir un autre.
Within this topic, find the concept people commonly misunderstand, that can reach an "aha moment" in 90-180 seconds."""

# A subject that becomes a series is studied whole: the line above asked for ONE misunderstood concept in it, « Les équations de Maxwell » became « le courant de déplacement »
# (half of the fourth one) twice, and the plan cut from it left the subject asked (2026-12-27).
IMPOSED_WHOLE = """Le sujet est imposé : {topic}. Ne pas en choisir un autre.
Study this subject WHOLE, as its title names it: a series of short videos will be cut from your research. "concept" is the subject itself, in the words above, never one of its parts, nor a detail of it or a
more expert question. "facts" cover every main thing the subject is made of (each law of a set, each piece of a machine, each step of a process), one or two facts each, in the order a beginner meets them, up to 10
facts here; "misconceptions": what beginners get wrong about these main things. "search_terms": the article on the whole subject first."""


COVERED = """Topics this channel has ALREADY made a video on: {past}.
NEVER pick one of them again, nor the same idea in other words or from another angle (the same
misconception explained again): pick a different concept."""
REJECTED = """Already refused because the channel has covered them: {rejected}."""
TOPIC_ATTEMPTS = 3
NOVELTY_PROMPT = """You check that a new educational video does not repeat one the channel has already made.
Channel: {name}. Topics already made into a video:
{past}
New topic: {concept}
Its misconceptions: {misconceptions}
Is the new topic the SAME subject as one already made: the same idea or the same misconception,
even in other words or from another angle, so that a viewer would feel they had already seen this
video? Another concept of the same field is NOT the same subject.
Answer with JSON only: {{"duplicate_of": "<the topic already made, copied exactly>" or null,
"reason": "<one sentence, in French>"}}"""
DRIFT_PROMPT = """An educational video channel chose a subject; its research was then rewritten from web pages, and must still be on that subject.
The channel's field: {scope}
Subject chosen: {chosen}
Research rewritten, its subject: {concept}
Its facts: {facts}
Two questions. "in_field": is what the rewritten research EXPLAINS inside the channel's field? A quantity of the field used in a study of
another one (a pressure in a study of eye cells) does not make it so. "same_subject": is it still the subject chosen, said more exactly or corrected, and
not another one met in a page?
Answer with JSON only: {{"in_field": true or false, "same_subject": true or false, "reason": "<one sentence, in French>"}}"""
DRIFT_RETRY = """
YOUR FIRST ANSWER WENT OFF THE SUBJECT: {reason}
The subject is « {chosen} » and stays it. The channel's field: {scope}
Leave out every source about something else, even when no source is left: then "facts" and "sources" are empty lists."""
# Word-by-word repeat: the key words (4 letters or more, accents and endings dropped) of the shorter
# topic mostly found in the other.
STOPWORDS = {"pour", "dans", "avec", "sans", "mais", "plus", "moins", "tres", "comme", "quoi", "pourquoi",
             "comment", "vraiment", "cest", "est-ce", "sont", "elle", "elles", "leur", "leurs", "cette",
             "entre", "tout", "tous", "toute", "toutes", "faut", "fait", "font", "peut", "pas", "une", "des"}
WORDS_OVERLAP = 0.6


def past_topics(channel_id):
    """The channel's topics already made into a video (newest first, each once)."""
    with db_connect() as conn:
        rows = conn.execute("SELECT topic FROM runs WHERE channel = ? AND topic IS NOT NULL AND topic != '' "
                            "AND overall_status IN ('healthy', 'not_healthy') ORDER BY started_at DESC", (channel_id,))
        return list(dict.fromkeys(row["topic"] for row in rows))


def key_words(text):
    plain = unicodedata.normalize("NFKD", str(text).lower()).encode("ascii", "ignore").decode()
    return {w[:6] for w in re.findall(r"[a-z]{4,}", plain) if w not in STOPWORDS}


def same_words(concept, past):
    """The topic already made whose key words the new one mostly repeats, or None."""
    new = key_words(concept)
    for topic in past:
        old = key_words(topic)
        if len(new) >= 2 and len(old) >= 2 and len(new & old) / min(len(new), len(old)) >= WORDS_OVERLAP:
            return topic
    return None


def novelty(research, past, route):
    """None when the topic is new; else {"duplicate_of", "reason", "by"}. Raises RuntimeError /
    ValueError when the LLM cannot be asked (the caller reports the check as not run)."""
    concept = str(research.get("concept") or "")
    if not past:
        return None
    match = same_words(concept, past)
    if match:
        return {"duplicate_of": match, "reason": "mêmes mots-clés qu'un sujet déjà traité", "by": "words"}
    answer = ask_json(llm_call, (NOVELTY_PROMPT.format(
        name=route["name"], past="\n".join(f"- {t}" for t in past), concept=concept,
        misconceptions=research.get("misconceptions", []))))
    duplicate = answer.get("duplicate_of") if isinstance(answer, dict) else None
    if isinstance(duplicate, str) and duplicate.strip() and duplicate.strip().lower() not in ("null", "none"):
        return {"duplicate_of": duplicate.strip(), "reason": str(answer.get("reason") or ""), "by": "llm"}
    return None


# ---- a curriculum (the German channel's 90 episodes, A1 to B2): the next episode, no LLM
EPISODE_ID = re.compile(r"^([a-z]\d_\d{2})\b")


def curriculum_episodes(path):
    """Every episode of a curriculum file, in order, with its level's code and title."""
    full = path if os.path.isabs(path) else os.path.join(os.path.dirname(INSTANCE_DIR), path)
    data = load_json(full)
    if not data or not data.get("levels"):
        raise ValueError(f"curriculum {path!r} missing or empty")
    return [{**t, "level": level["level"], "level_title": level.get("title", "")}
            for level in data["levels"] for t in level.get("topics") or []]


def next_episode(episodes, past, imposed=None):
    """(episode to make, the one after it or None): the episode --topic names by its id, else the first
    one whose id starts no topic already made, the ones marked "review" left out (their examples wait
    for a check). (None, None) when every episode is made."""
    done = {m.group(1) for m in (EPISODE_ID.match(str(t)) for t in past) if m}
    ready = [e for e in episodes if not e.get("review")]
    pick = next((e for e in episodes if imposed and e["id"] == imposed.strip()), None) \
        or next((e for e in ready if e["id"] not in done), None)
    if pick is None:
        return None, None
    later = [e for e in ready if episodes.index(e) > episodes.index(pick) and e["id"] not in done]
    return pick, (later[0] if later else None)


def curriculum_research(episode, following):
    """research.json for an episode: what agent002 and agent003 build the video on."""
    brief = lambda e: {k: e.get(k) for k in ("id", "level", "variant", "type", "topic", "wrong_example", "right_example")}
    return {"concept": f"{episode['id']} · {episode['topic']}", "episode": {**brief(episode), "level_title": episode.get("level_title")},
            "next_episode": brief(following) if following else None,
            "level_change": bool(following and following["level"] != episode["level"]),
            "misconceptions": [f"« {episode['wrong_example']} »"], "analogies": [], "facts": [], "sources": [],
            "difficulty_assessment": f"niveau {episode['level']}", "why_now": "épisode suivant du programme"}


EPISODE_FACTS_PROMPT = """You prepare the sources of a German lesson video for French speakers (Goethe / telc exam).
Episode: {topic}
Wrong or clumsy sentence: {wrong}    Correct sentence: {right}
LIVE SOURCES (fetched from the web at {queried_at}; grammar pages in French, dictionary entries in German or French):
{dossier}
Give the 3 to 6 facts the video needs, ONLY from these sources: the rule and its exceptions, what the German words
mean (for a false friend: its real meaning), the case or the word order they require. Each fact is {{"fact": "<in
PERFECT FRENCH, one sentence>", "source": "<the URL of the source it comes from, exactly as given>", "quote": "<the
sentence of that source that says it, copied word for word in its own language, 25 characters or more>"}}: a
program checks that the quote is in that source and that every figure of the fact is in the quote; a fact that
fails is dropped and never said. "sources": the sources you used (title and URL as given).
Answer with JSON only: {{"facts": [...], "sources": [{{"title": "...", "url": "https://..."}}]}}"""


def ground_episode(research, episode, config, gather=None, ask=None):
    """An episode of the German programme with its facts from live sources (skill wider_sources, see
    web_research.gather_episode): (research, dossier). No source or no answer: the episode as it was."""
    gather = gather or web_research.gather_episode
    ask = ask or (lambda prompt: ask_json(llm_call, prompt))
    dossier = gather(episode, config)
    if not dossier.get("pages"):
        return research, dossier
    answer = ask(EPISODE_FACTS_PROMPT.format(topic=episode.get("topic"), wrong=episode.get("wrong_example"),
                                             right=episode.get("right_example"), queried_at=dossier["queried_at"],
                                             dossier=web_research.dossier_text(dossier)))
    if not isinstance(answer, dict) or not isinstance(answer.get("facts"), list):
        dossier["error"] = "the facts from the live sources came back empty: the episode is kept as it was"
        return research, dossier
    return {**research, "facts": answer["facts"], "sources": answer.get("sources") or []}, dossier


def stamp_sources(research, dossier):
    """The facts checked against their quotes (skill quote_check), the sources opened, live_research written:
    (facts kept, facts dropped)."""
    ran = skill_active("quote_check")                                                              # QUOTE_FOUND,
    if ran:                                                                                        # NUMBER_IN_QUOTE
        kept, dropped = web_research.verify_facts(research, dossier)
    else:
        # FACT_CHECK_VISIBLE (audit 2026-12-16, non-blocking): the citation check did NOT run, so no fact is proven.
        # Keep the facts but record the status and list them as unverified, so the review and the publish preview
        # can flag them; nothing is dropped and nothing is blocked.
        kept, dropped = len(research.get("facts") or []), 0
        research["unverified_facts"] = [f for f in (research.get("facts") or []) if isinstance(f, dict)]
    if dropped:
        print(f"--- {AGENT}: {dropped} fact(s) dropped, their quote not found in the page they cite "
              f"(research.json unsourced_facts)", file=sys.stderr, flush=True)
    today = date.today().isoformat()
    research["sources"] = [
        {"title": s.get("title", ""), "url": s["url"], "accessed": today}
        for s in research.get("sources", []) if isinstance(s, dict) and str(s.get("url", "")).startswith(("http://", "https://"))
    ]
    web_research.verify_sources(research["sources"], dossier,
                                publisher=web_research.publication if skill_active("publication_status") else None)
    research["live_research"] = {**web_research.summary(dossier, research["sources"]),
                                 "facts_kept": kept, "facts_dropped": dropped,
                                 "fact_check_status": "ran" if ran else "not_run",
                                 "facts_unverified": 0 if ran else len(research.get("unverified_facts") or [])}
    return kept, dropped


def imposed_topic():
    """The topic LBREEZE_TOPIC imposes, or None (the LLM chooses)."""
    return os.environ.get(TOPIC_ENV, "").strip() or None


def story_mode():
    """Whether LBREEZE_STORY asks for the story mode (the chronology up to the subject, then the explanation)."""
    return os.environ.get(STORY_ENV, "").strip() in ("1", "true", "yes")


def settle_timeline(research, dossier):
    """The story's timeline proven by its quotes, cut to the limits, its events numbered; the ones dropped kept apart
    with why. Sets and returns research["story_problems"], what still breaks the contract (app/story_contract.py)."""
    kept, dropped = web_research.verify_timeline(research.get("timeline"), dossier)
    research["timeline"], left_out = story_contract.trimmed(kept)
    research["unsourced_events"] = dropped
    if left_out:
        print(f"--- {AGENT}: {len(left_out)} event(s) over the timeline's limits left out: {left_out}", file=sys.stderr, flush=True)
    contract = story_contract.timeline_problems(research["timeline"])
    research["story_problems"] = contract + ([
        f'{e.get("when")} "{e.get("label")}" was dropped: {e["why_dropped"]}' for e in dropped] if contract else [])
    hook = research.get("story_hook")
    found = story_contract.gives_away(hook.get("text") if isinstance(hook, dict) else hook, research["timeline"])
    if found:                                          # asked again, but not a reason to stop: agent003 is held to it too
        research["story_problems"].append(f'"story_hook" gives the ending away ({found!r}): tell the question, not how it ends')
    return research["story_problems"]


def drift(chosen, grounded, domain, ask, imposed=False):
    """Why the research rewritten is no longer on the subject chosen, or None. The physics run of 2026-12-24 chose its subject, met one paper on
    « pression hydrostatique » and became six videos on the cells of the cornea: nothing looked at the subject after the rewrite.
    A subject the user imposed may be outside the field: only leaving it counts."""
    if not chosen or domain not in DOMAIN_SCOPES:
        return None
    facts = [f.get("fact") if isinstance(f, dict) else f for f in (grounded.get("facts") or [])][:8]
    try:
        answer = ask(DRIFT_PROMPT.format(scope=DOMAIN_SCOPES[domain], chosen=chosen, concept=grounded.get("concept"), facts=facts))
    except (RuntimeError, ValueError) as exc:          # the check could not run: said, the research goes on
        print(f"--- {AGENT}: subject not checked after the live research: {str(exc)[:200]}", file=sys.stderr, flush=True)
        return None
    if not isinstance(answer, dict) or ((imposed or answer.get("in_field") is not False) and answer.get("same_subject") is not False):
        return None
    return str(answer.get("reason") or "another subject")[:300]


def ground(research, topic, story, gather=None, ask=None, domain=None, config=None):
    """The research rewritten from live sources: (research, live_research summary). The dossier is searched
    with the LLM's search_terms (Wikipedia titles), else the topic, else the concept. No page found (offline,
    nothing on Wikipedia): the draft is kept as it is, and the summary says why."""
    gather = gather or web_research.gather
    ask = ask or (lambda prompt: ask_json(llm_call, prompt))
    terms = [str(t).strip() for t in (research.get("search_terms") or []) if str(t).strip()][:5 if story else 2]
    query = terms[0] if terms else (topic or str(research.get("concept") or ""))
    wider = skill_active("wider_sources")
    config = {**(config or {}), "crossref": skill_active("publication_status"), "wikidata": skill_active("story_dates")}
    dossier = gather(query, story=story, domain=domain, config=config, extras=wider)
    bare = re.sub(r"\s*\([^)]*\)", "", query).strip()
    if not dossier.get("pages") and not dossier.get("error") and bare and bare != query:      # « Condensateur (électricité) » is no title: « Condensateur » is
        dossier = gather(bare, story=story, domain=domain, config=config, extras=wider)
    for term in terms[1:] if not dossier.get("error") else []:
        extra = gather(term, story=story, max_pages=1 if story else 2, domain=domain, config=config, extras=False)
        known = {p["url"] for p in dossier["pages"]}
        dossier["pages"] += [p for p in extra.get("pages", []) if p["url"] not in known]
        dossier["queries"] += extra.get("queries", [])
    if not dossier.get("pages"):
        dossier["error"] = dossier.get("error") or f"no live page found for {query!r}"
        return research, dossier
    draft = {k: v for k, v in research.items() if k not in ("search_terms", "novelty")}
    prompt = GROUND_PROMPT.format(
        draft=draft, queried_at=dossier["queried_at"], dossier=web_research.dossier_text(dossier),
        story=STORY_GROUND if story else "", story_keys=', plus "timeline" and "story_hook"' if story else "")
    grounded = ask(prompt)
    if story and isinstance(grounded, dict) and grounded.get("concept"):
        problems = settle_timeline(grounded, dossier)
        if problems:                                   # once more, told what
            print(f"--- {AGENT}: the story's timeline asked again: {problems}", file=sys.stderr, flush=True)
            again = ask(prompt + STORY_RETRY.format(problems="\n".join(f"- {p}" for p in problems)))
            if isinstance(again, dict) and again.get("concept") and len(settle_timeline(again, dossier)) <= len(grounded["story_problems"]):
                grounded = again
    if not isinstance(grounded, dict) or not grounded.get("concept"):
        dossier["error"] = "the rewrite from the live sources came back empty: the draft is kept"
        return research, dossier
    chosen = topic or str(research.get("concept") or "")
    why = drift(chosen, grounded, domain, ask, bool(topic))
    if why:
        print(f"--- {AGENT}: the live research left the subject {chosen!r} ({why}): asked again", file=sys.stderr, flush=True)
        again = ask(prompt + DRIFT_RETRY.format(reason=why, chosen=chosen, scope=DOMAIN_SCOPES[domain]))
        usable = isinstance(again, dict) and again.get("concept") and not (story and settle_timeline(again, dossier))
        why = drift(chosen, again, domain, ask, bool(topic)) if usable else "the second rewrite does not hold"
        if why:
            dossier["error"] = f"the live sources are on another subject ({why}): the draft is kept"
            return {**research, "chosen_concept": chosen}, dossier
        grounded = again
    for key in ("novelty", "search_terms"):
        if key in research:
            grounded[key] = research[key]
    grounded["chosen_concept"] = chosen                # what was chosen before the web pages: a drift can be traced
    return grounded, dossier


def run(channel_id: str, settings: dict, routes: list) -> dict:
    output_path = os.path.join(channel_dir(channel_id), "research.json")
    run_id = provenance.check_inputs(channel_id, AGENT, [])          # no input in the channel's folder
    route = find_route(routes, channel_id)
    if route is None:
        return finish(channel_id, AGENT, "research", "critical", output_path, error="channel not in routes.json")

    # Global file written by agent009; missing on the very first run.
    analytics = load_json(os.path.join(INSTANCE_DIR, "analytics.json")) or EMPTY_ANALYTICS
    saturated = analytics.get("saturated_topics", [])

    topic = imposed_topic()
    past = past_topics(channel_id)
    if route.get("curriculum"):                       # the programme decides, not the LLM
        try:
            episode, following = next_episode(curriculum_episodes(route["curriculum"]), past, topic)
        except ValueError as exc:
            return finish(channel_id, AGENT, "research", "critical", output_path, error=str(exc))
        if episode is None:
            return finish(channel_id, AGENT, "research", "critical", output_path, error="every episode of the curriculum is made")
        research = curriculum_research(episode, following)
        live = {}
        if skill_active("wider_sources"):              # Lingolia, DWDS, Wiktionnaire (2026-12-07)
            try:
                research, dossier = ground_episode(research, episode, settings.get("research"))
            except (RuntimeError, ValueError) as exc:  # the LLM failed: the episode as it was, and said
                dossier = {"queried_at": None, "queries": [], "pages": [], "error": f"facts failed: {str(exc)[:200]}"}
            kept, dropped = stamp_sources(research, dossier)
            live = {"live_pages": len(dossier.get("pages", [])), "facts_kept": kept, "facts_dropped": dropped,
                    **({"live_error": dossier["error"]} if dossier.get("error") else {})}
            print(f"--- {AGENT}: live sources: {live['live_pages']} page(s), {kept} fact(s) kept, {dropped} dropped"
                  + (f" ({dossier['error']})" if dossier.get("error") else ""), file=sys.stderr, flush=True)
        save_json(output_path, research)
        provenance.register_artifact(run_id, channel_id, "research.json", AGENT)
        print(f"--- {AGENT}: episode {episode['id']} ({episode['level']}, {episode['variant']}, {episode.get('type')}); "
              f"next: {following['id'] if following else 'none'}", file=sys.stderr, flush=True)
        return finish(channel_id, AGENT, "research", "healthy", output_path,
                      data={"concept": research["concept"], "episode": episode["id"], **live})
    # a series under way (app/series.py): its next part, on the research already done, before any new subject
    in_parts = (series.enabled(settings) and route.get("domain") != "language" and drawn_channel(channel_id) and not story_mode())
    waiting = (series.asked(channel_id, topic) if topic else series.pending(channel_id, past)) if in_parts else None      # a part's question as the topic: that part again
    if waiting:
        research = series.part_research(*waiting)
        save_json(output_path, research)
        provenance.register_artifact(run_id, channel_id, "research.json", AGENT)
        part = research["series"]
        print(f"--- {AGENT}: {research['concept']}", file=sys.stderr, flush=True)
        return finish(channel_id, AGENT, "research", "healthy", output_path,
                      data={"concept": research["concept"], "series_part": part["part"], "series_of": part["of"]})
    rejected = []
    check = {"checked_against": len(past), "attempts": 0, "rejected": rejected, "verdict": "new"}
    for attempt in range(1, (1 if topic else TOPIC_ATTEMPTS) + 1):
        kind = video_format(topic, route)
        imposed = {"project": IMPOSED_PROJECT, "problem": IMPOSED_PROBLEM, "course": IMPOSED_COURSE}.get(kind, IMPOSED_WHOLE if in_parts else IMPOSED)
        choice = (imposed.format(topic=topic) if topic
                  else FREE_CHOICE.format(top=analytics.get("top_topics", []), saturated=saturated))
        if past and not topic:
            choice += "\n" + COVERED.format(past=past)
        if rejected:
            choice += "\n" + REJECTED.format(rejected=[f"{r['concept']} ({r['reason']})" for r in rejected])
        prompt = PROMPT.format(name=route["name"], domain=route["domain"], scope=DOMAIN_SCOPES.get(route["domain"], ""),
                               age=route["target_age_band"],
                               persona=route["persona"], choice=choice + (STORY_TERMS if story_mode() else ""))
        try:
            research = ask_json(llm_call, prompt)
        except (RuntimeError, ValueError) as exc:
            return finish(channel_id, AGENT, "research", "critical", output_path, error=str(exc))
        check["attempts"] = attempt
        try:
            repeat = novelty(research, past, route)
        except (RuntimeError, ValueError) as exc:      # the check could not run: keep the topic, say so
            check["verdict"], check["error"] = "unchecked", str(exc)[:200]
            break
        if repeat is None:
            check["verdict"] = "new"
            break
        rejected.append({"concept": research.get("concept"), **repeat})
        print(f"--- {AGENT}: topic {research.get('concept')!r} repeats {repeat['duplicate_of']!r} "
              f"({repeat['by']}: {repeat['reason']})" + ("" if topic else ": asking for another one"),
              file=sys.stderr, flush=True)
        check["verdict"] = "duplicate"
    if check["verdict"] == "duplicate" and not topic:
        return finish(channel_id, AGENT, "research", "critical", output_path, data={"novelty": check},
                      error=f"every topic proposed repeats one already made ({TOPIC_ATTEMPTS} attempts)")
    research["novelty"] = check                        # an imposed topic that repeats one: kept, reported

    if not topic and research.get("concept", "").lower() in [t.lower() for t in saturated]:
        return finish(channel_id, AGENT, "research", "critical", output_path,
                      data={"concept": research.get("concept")}, error="LLM picked a saturated topic")

    # Live research: the facts and sources rewritten from the pages read now (app/web_research.py).
    story = story_mode()
    try:
        research, dossier = ground(research, topic, story, domain=route.get("domain"), config=settings.get("research"))
    except (RuntimeError, ValueError) as exc:          # the rewrite failed: the draft is kept, and said
        dossier = {"queried_at": None, "queries": [], "pages": [], "error": f"rewrite failed: {str(exc)[:200]}"}
    print(f"--- {AGENT}: live research: {len(dossier.get('pages', []))} page(s) read"
          + (f" ({dossier['error']})" if dossier.get("error") else ""), file=sys.stderr, flush=True)

    # Keep only sources that carry a URL, and stamp the date we collected them.
    if topic:
        research["imposed_topic"] = topic
    kind = video_format(topic, route)
    if kind:                                           # a build, a worked problem, a course: the topic itself
        research.update(format=kind, concept=topic)
        if kind == "course" and topic_items(topic):
            research["items"] = topic_items(topic)     # every one gets its scene (agent002)
    hook = research.get("story_hook")
    if isinstance(hook, dict):                         # {"text", "source"} instead of a sentence: the sentence
        research["story_hook"] = str(hook.get("text") or hook.get("event") or "")
    if story:                                          # the chronology first, then the explanation (agent002, 003)
        research["story_of"] = research.get("format")
        research["format"] = "story"
        research["story_schema_version"] = story_contract.STORY_SCHEMA_VERSION
        problems = story_contract.timeline_problems(research.get("timeline"))
        if problems:                                   # no origins or no turning point: no story to tell
            save_json(output_path, research)           # kept to be read; the next agents do not run
            return finish(channel_id, AGENT, "research", "critical", output_path,
                          data={"concept": research.get("concept"), "story": True, "live_error": dossier.get("error"),
                                "events_dropped": len(research.get("unsourced_events") or [])},
                          error=("the story's timeline breaks its contract: " + "; ".join(problems))[:600])
    kept, dropped = stamp_sources(research, dossier)
    live = research["live_research"]
    if in_parts and not research.get("format"):        # too much for one video: one idea each, this run makes the first
        try:
            for turn in (1, 2):                        # a badly formed answer twice: the old long video was made instead of the series (2026-12-25)
                try:
                    planned = series.plan(research, route["target_age_band"], route["domain"], (settings.get("series") or {}).get("max_parts", series.MAX_PARTS),
                                          strays=lambda state: decide.refused(decide.ON_SUBJECT, state),
                                          prepares=lambda state: decide.refused(decide.ANSWERS_FIRST, state))
                    break
                except json.JSONDecodeError:
                    if turn == 2:
                        raise
            if planned:
                try:                                   # what the cutting drops is said (app/series.py: left_out); never worth stopping for
                    planned["left_out"] = series.left_out(planned, research, route["domain"])
                except (RuntimeError, ValueError, KeyError, TypeError) as exc:
                    print(f"--- {AGENT}: what the parts leave out could not be asked: {str(exc)[:200]}", file=sys.stderr, flush=True)
                series.report(planned)
                research = series.part_research(series.add(channel_id, planned, research), 0)
        except series.OffSubject as exc:               # another subject than the one asked, or the old long video: neither is wanted
            save_json(output_path, research)
            return finish(channel_id, AGENT, "research", "critical", output_path, data={"concept": research.get("concept")}, error=str(exc)[:900])
        except (RuntimeError, ValueError) as exc:      # one video, as before, and said
            print(f"--- {AGENT}: not split into parts: {str(exc)[:300]}", file=sys.stderr, flush=True)
    save_json(output_path, research)
    provenance.register_artifact(run_id, channel_id, "research.json", AGENT)

    status = ("healthy" if live["verified"] >= 2 and not live["error"] and check["verdict"] == "new"
              and (kept >= 3 or not dropped) else "not_healthy")   # most facts unproven: said
    return finish(channel_id, AGENT, "research", status, output_path,
                  data={"concept": research.get("concept"), "source_count": len(research["sources"]),
                        "live_pages": len(live["pages"]), "verified_sources": live["verified"],
                        "unverified_sources": live["unverified"], "facts_kept": kept, "facts_dropped": dropped,
                        **({"live_error": live["error"]} if live["error"] else {}),
                        **({"story": True, "timeline_steps": len(research.get("timeline") or [])} if story else {}),
                        "novelty": {k: check[k] for k in ("verdict", "attempts", "checked_against")},
                        **({"imposed_topic": topic} if topic else {})})


if __name__ == "__main__":
    # --topic "..." sets LBREEZE_TOPIC; the other options are run_standalone's (--channel, --run-id).
    topic_parser = argparse.ArgumentParser(add_help=False)
    topic_parser.add_argument("--topic", help="impose the topic (sets LBREEZE_TOPIC)")
    topic_parser.add_argument("--story", action="store_true", help="story mode (sets LBREEZE_STORY)")
    known, sys.argv[1:] = topic_parser.parse_known_args()
    if known.topic:
        os.environ[TOPIC_ENV] = known.topic
    if known.story:
        os.environ[STORY_ENV] = "1"
    run_standalone(run)
