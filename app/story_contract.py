"""
INPUT:  a story's research "timeline", outline "beats" and script "scenes" (agent001, agent002, agent003)
OUTPUT: the problems found in them, as sentences a retry can be asked to fix (empty list: the contract holds)
NOTES:  The story mode's contract (docs/ROADMAP_EXCELLENCE.md, 2026-12-15), checked by code and not by the LLM.
        The Riemann run of 2026-12-07 told no origin before 1859 and announced the 2026 proof BEFORE explaining
        what the hypothesis says. So each event has a phase: "origin" (before the subject exists, 2 or more),
        "turning_point" (the subject is born, exactly 1), "after" (what came of it). Act 1 tells the origins and
        the turning point; the subject is explained; only then come the events "after".
        A file without STORY_SCHEMA_VERSION is an older story: it is read as before, and not checked.
HEALTH: pure functions, no file and no network.
"""

import re
import unicodedata

from app.short_text import shortened

STORY_SCHEMA_VERSION = 2
PHASES = ("origin", "turning_point", "after")
BEAT_PHASES = ("hook", "origin", "turning_point", "explanation", "after", "closing")      # in this order
MIN_ORIGINS, MAX_ORIGINS, MAX_AFTER = 2, 6, 5         # 12 events at most; each act's TIMELINE stays under 8
TIMELINE_PIECE_MAX = 8                                # what the TIMELINE piece draws (visual_brief_schema)

ROMAN = {"I": 1, "V": 5, "X": 10}
BEFORE_CHRIST = re.compile(r"av(?:ant|\.)?\s*(?:J|notre|n\.)|\bBCE?\b", re.IGNORECASE)
CENTURY = re.compile(r"\b([IVX]+)\s*(?:e|ᵉ|ème|er)?\s*(?:siècle|s\.)")


def is_contract(data):
    """Whether this research, outline or script follows the contract (the older stories do not)."""
    return isinstance(data, dict) and data.get("format") == "story" and data.get("story_schema_version") == STORY_SCHEMA_VERSION


def year_of(when):
    """The year a date starts at: "1859", "20 novembre 2026", "1921-1942", "années 1980", "vers 300 av. J.-C."
    (-300), "IIIe siècle av. J.-C." (-300); None when it gives none."""
    text = " ".join(str(when or "").split())
    before = bool(BEFORE_CHRIST.search(text)) or bool(re.match(r"(?:vers\s+)?[-−–]\s*\d", text))
    century = CENTURY.search(text)
    if century:
        values = [ROMAN[c] for c in century.group(1)]
        n = sum(-v if v < max(values[i:]) else v for i, v in enumerate(values))
        return -n * 100 if before else (n - 1) * 100
    years = [int(n) for n in re.findall(r"\d+", text)]
    year = next((n for n in years if n >= 100), years[0] if before and years else None)
    return None if year is None else (-year if before else year)


def trimmed(timeline):
    """The timeline within the limits: the origins nearest to the turning point, the latest events after it, each
    event with its id ("t1", "t2"...). Returns (timeline, labels left out)."""
    events = [e for e in timeline or [] if isinstance(e, dict)]
    origins = [i for i, e in enumerate(events) if e.get("phase") == "origin"]
    after = [i for i, e in enumerate(events) if e.get("phase") == "after"]
    out = set(origins[:-MAX_ORIGINS]) | set(after[:-MAX_AFTER])
    kept = [e for i, e in enumerate(events) if i not in out]
    return ([{**e, "id": f"t{n}"} for n, e in enumerate(kept, 1)],
            [str(events[i].get("label") or events[i].get("when")) for i in sorted(out)])


def timeline_problems(timeline):
    """What breaks the contract in a research timeline."""
    events = [e for e in timeline or [] if isinstance(e, dict)]
    problems = [f'{e.get("when")} "{e.get("label")}": "phase" must be one of {", ".join(PHASES)}, not {e.get("phase")!r}'
                for e in events if e.get("phase") not in PHASES]
    count = {p: sum(e.get("phase") == p for e in events) for p in PHASES}
    if count["origin"] < MIN_ORIGINS:
        problems.append(f'{count["origin"]} "origin" event(s): at least {MIN_ORIGINS} are needed, from before the subject existed')
    if count["turning_point"] != 1:
        problems.append(f'{count["turning_point"]} "turning_point" event(s): exactly 1 is needed, when the subject is born')
    born = next((year_of(e.get("when")) for e in events if e.get("phase") == "turning_point"), None)
    older = [e for e in events if e.get("phase") == "origin" and (year_of(e.get("when")) or 0) < (born or 0)]
    if born is not None and count["origin"] >= MIN_ORIGINS > len(older):      # three dates of 1859 are no origin of 1859
        problems.append(f'{len(older)} "origin" event(s) from before the year {born}: at least {MIN_ORIGINS} are needed, '
                        "from before the subject existed")
    ranks = [PHASES.index(e["phase"]) for e in events if e.get("phase") in PHASES]
    if ranks != sorted(ranks):
        problems.append("the events are not in the order origin, turning_point, after")
    dated = [(year_of(e.get("when")), e.get("when")) for e in events]
    problems += [f"no year can be read in the date {when!r}" for year, when in dated if year is None]
    dated = [d for d in dated if d[0] is not None]
    problems += [f"{b[1]} comes after {a[1]}: not chronological" for a, b in zip(dated, dated[1:]) if b[0] < a[0]]
    return problems


def prepared_beats(beats):
    """The outline's beats with a stable id ("b1", "b2"...)."""
    return [{**b, "id": f"b{n}"} for n, b in enumerate((b for b in beats or [] if isinstance(b, dict)), 1)]


def outline_problems(beats, timeline):
    """What breaks the contract in an outline: the phases' order, and each event told once, in its own phase."""
    phases = [b.get("phase") for b in beats]
    problems = [f'beat {b.get("id")}: "phase" must be one of {", ".join(BEAT_PHASES)}, not {b.get("phase")!r}'
                for b in beats if b.get("phase") not in BEAT_PHASES]
    problems += [f'beat {b.get("id")} has no "text"' for b in beats if not str(b.get("text") or "").strip()]
    ranks = [BEAT_PHASES.index(p) for p in phases if p in BEAT_PHASES]
    if ranks != sorted(ranks):
        problems.append("the beats are not in the order " + ", ".join(BEAT_PHASES)
                        + ": what came after the subject is told only once the subject is explained")
    for phase in ("hook", "turning_point"):
        if phases.count(phase) != 1:
            problems.append(f'{phases.count(phase)} "{phase}" beat(s): exactly 1 is needed')
    if "explanation" not in phases:
        problems.append('no "explanation" beat: the subject is never explained')
    phase_of = {e.get("id"): e.get("phase") for e in timeline}
    told = []
    for beat in beats:
        for ref in beat.get("timeline_refs") or []:
            if ref not in phase_of:
                problems.append(f'beat {beat.get("id")}: {ref!r} is not an event of the timeline')
            elif beat.get("phase") in PHASES:         # the hook, the explanation and the closing may recall an event
                told.append(ref)
                if phase_of[ref] != beat["phase"]:
                    problems.append(f'beat {beat.get("id")} is "{beat["phase"]}" but tells {ref}, which is "{phase_of[ref]}"')
    order = [e.get("id") for e in timeline]
    problems += [f"event {ref} is told by no beat" for ref in order if ref not in told]
    problems += [f"event {ref} is told twice" for ref in order if told.count(ref) > 1]
    if not any("told twice" in p for p in problems) and told != [ref for ref in order if ref in told]:
        problems.append("the events are not told in the timeline's order")
    return problems


def stamp_scenes(scenes, beats):
    """The scenes with their "beat_id": the LLM's, or by position when it gave none and there is one scene per beat."""
    if beats and len(scenes) == len(beats) and not any(s.get("beat_id") for s in scenes):
        for scene, beat in zip(scenes, beats):
            scene["beat_id"] = beat["id"]
    return scenes


def script_problems(scenes, beats):
    """What breaks the contract in a script: every beat told, in the outline's order (a beat may take several scenes)."""
    order = [b["id"] for b in beats]
    given = [s.get("beat_id") for s in scenes]
    problems = [f'scene {s.get("scene_id")}: "beat_id" must be the id of a beat of the outline, not {s.get("beat_id")!r}'
                for s in scenes if s.get("beat_id") not in order]
    problems += [f"beat {b} has no scene" for b in order if b not in given]
    ranks = [order.index(b) for b in given if b in order]
    if ranks != sorted(ranks):
        problems.append(f"the scenes follow the beats {', '.join(str(b) for b in given)}: they must follow the outline's order")
    return problems


def plain(text):
    return unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()


def gives_away(text, timeline):
    """What of the story's LAST "after" event (how it ends) a text already says: its year, its people's names or its
    label's words; None when it keeps the ending. The plan of the Riemann trial of 2026-12-15 announced "la preuve
    formelle" at the first minute. The earlier "after" events may be named: a hook on Hilbert's list is a good one."""
    last = next((e for e in reversed(timeline or []) if e.get("phase") == "after"), None)
    if last is None:
        return None
    earlier = " ".join(plain(f'{e.get("who")} {e.get("label")} {e.get("event")}') for e in timeline if e is not last)
    words = set(re.findall(r"[a-z]+|\d+", plain(text)))
    year = year_of(last.get("when"))
    if year is not None and str(abs(year)) in words:
        return str(abs(year))
    names = {plain(n) for n in re.findall(r"\b[A-ZÉÈÀÎÔ][\w'-]{3,}", str(last.get("who") or ""))}
    named = sorted(n for n in names if n in words and n not in earlier)
    label = [w for w in re.findall(r"[a-z]{5,}", plain(last.get("label"))) if w not in earlier]
    said = [w for w in label if w in words]
    return named[0] if named else " ".join(said) if len(said) >= 2 else None


def ending_problems(scenes, plan, beats, timeline):
    """The plan and the scenes before the end of the explanation that already say how the story ends."""
    phase = {b.get("id"): b.get("phase") for b in beats}
    early = [(f'scene {s.get("scene_id")}', s.get("narration_text")) for s in scenes
             if phase.get(s.get("beat_id")) in ("hook", "origin", "turning_point", "explanation")]
    plan = plan if isinstance(plan, dict) else {}
    texts = [("the plan", " ".join([str(plan.get("narration") or "")] + [
        str(p.get("text") or "") for p in plan.get("parts") or [] if isinstance(p, dict)]))] + early
    return [f"{where} gives the ending away ({found!r}): how the story ends is said only in its own scene"
            for where, text in texts for found in [gives_away(text, timeline)] if found]


def scene_steps(script):
    """For the storyboard: the two timelines and where each scene stands on them.
    {"act1": [events], "after": [events], "steps": [{"scene_id", "act", "step", "focus"}]}; "step" counts from 1 and
    "focus" from 0, as the TIMELINE piece does. The second timeline starts from the turning point."""
    timeline = script.get("timeline") or []
    turning = [e for e in timeline if e.get("phase") == "turning_point"]
    lines = {"act1": [e for e in timeline if e.get("phase") == "origin"] + turning,
             "after": turning + [e for e in timeline if e.get("phase") == "after"]}
    refs = {b.get("id"): b for b in script.get("beats") or []}
    steps = []
    for scene in script.get("scenes") or []:
        beat = refs.get(scene.get("beat_id")) or {}
        if beat.get("phase") not in PHASES:
            continue
        act = "after" if beat["phase"] == "after" else "act1"
        ids = [e.get("id") for e in lines[act]]
        here = [ids.index(r) for r in beat.get("timeline_refs") or [] if r in ids]
        if here:
            steps.append({"scene_id": scene.get("scene_id"), "act": act, "step": max(here) + 1, "focus": max(here)})
    return {**lines, "steps": steps}


def short_date(when):
    """A date as the strip over the picture writes it: its year ("20 novembre 2026" -> "2026", "vers 300 av. J.-C." ->
    "−300", "années 1730" -> "vers 1730"); the text itself when it has none, or is a century."""
    text = " ".join(str(when or "").split())
    year = year_of(text)
    if year is None or CENTURY.search(text):
        return text[:16]
    if year < 0:
        return f"−{-year}"
    return f"vers {year}" if re.search(r"ann[ée]es|\bvers\b|\benviron\b", text, re.IGNORECASE) else str(year)


def story_strip(script):
    """{scene_id: {"events": [{"date", "label", "turning"}], "total", "new": [places in events]}}: the story's dates kept
    over the picture from the first origin to the end (the user's simulation of 2026-12-12), drawn by agent010 from the
    script, never by the LLM. A scene shows the events told so far, and no others: what came after the subject never
    shows before it is told. The hook, before any date, has none; {} for a script that is not a story by phases."""
    if not is_contract(script):
        return {}
    timeline = [e for e in script.get("timeline") or [] if isinstance(e, dict)]
    ids = [e.get("id") for e in timeline]
    refs = {b.get("id"): [ids.index(r) for r in b.get("timeline_refs") or [] if r in ids] for b in script.get("beats") or []}
    told, out = -1, {}
    for scene in script.get("scenes") or []:
        new = sorted(i for i in refs.get(scene.get("beat_id"), []) if i > told)
        told = max([told, *new])
        if told >= 0:
            out[scene.get("scene_id")] = {
                "events": [{"date": short_date(e.get("when")), "label": shortened(e.get("label"), 48),
                            "turning": e.get("phase") == "turning_point"} for e in timeline[:told + 1]],
                "total": len(timeline), "new": new}
    return out
