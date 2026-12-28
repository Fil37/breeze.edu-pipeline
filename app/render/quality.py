"""
The visual quality of a rendered video (roadmap P0.3, 2026-12-05), separate from the QA's teaching score:
measured from the storyboard and agent010's scene entries, written to render_manifest.json as "visual_quality".

Per scene: entities (density), actions, layout conflicts left, its template, its duration, the longest time with
nothing moving (still_sec). Over the video: the conflicts, the overloaded scenes, the still scenes, how varied the
templates and the transitions are (the roadmap found every scene of the maths, physics and economics videos on
"circuit"), and a score out of 100 that starts at 100 and loses points for each of them.

The score is for comparing runs and templates (roadmap §11). render_problems() (2026-12-07, the user after the
transistor video of 2026-12-05, score 45 and 8 conflicts, delivered anyway) lists what the orchestrator sends back
to agent004 after a render: the conflicts agent010 measured on the real page, and the still scenes.
"""

OVERLOADED = 7          # entities in one scene: more is hard to read (agent004's MAX_ENTITIES is 8, the hard cap)
STILL_SEC = 8.0         # seconds with nothing new on screen: the viewer's attention drops
PENALTIES = {"conflict": 4, "overloaded": 5, "still": 4, "no_action": 6, "one_template": 10, "one_transition": 3}


def longest_still(times, duration):
    """(start, end) of the longest stretch of a scene with nothing new on screen, from the moments things happen."""
    marks = [0.0] + sorted(t for t in times if 0 <= t <= duration) + [duration]
    return max(zip(marks, marks[1:]), key=lambda span: span[1] - span[0], default=(0.0, duration))


def moving_times(brief, times, duration):
    """`times`, and one more in the middle of each long stretch where a ready drawing moves by itself (a charge pushed again and again, a compass that
    turns): such a stretch may last twice as long. The script's check knew it (placed.alive), the render gate and agent004's did not: the pulses hid it, and once
    they were gone a finished video was refused three times for « nothing new » over a moving picture (Maxwell 1/4, 2026-12-28)."""
    from app.pieces import DRAWN
    spans = []
    for entity in (brief or {}).get("entities") or []:
        piece, state = DRAWN.get(entity.get("type")), {k: v for k, v in (entity.get("initial_state") or {}).items() if k != "step"}
        if piece is None or piece.problem(state):
            continue
        came = [(0.0, int((entity.get("initial_state") or {}).get("step") or 1))] + sorted(
            (float(a["at"]), int(a["state"]["step"])) for a in brief.get("actions") or []
            if a.get("target") == entity.get("id") and isinstance(a.get("at"), (int, float)) and isinstance(a.get("state"), dict) and isinstance(a["state"].get("step"), int))
        at = lambda layer: min((t for t, step in came if step > layer), default=None)      # noqa: E731 - when this layer (from 0) is in
        for n, layer in enumerate(piece.draw(state, *piece.size)["layers"]):
            for item in layer["items"]:
                if item.get("loop") or item.get("flow") or item.get("blink") or item["k"] in ("particles", "rings"):
                    start, ends = at(n), [at(j) for j in (item.get("until"), layer.get("fade_after") if layer.get("hide") else None) if isinstance(j, int)]
                    if start is not None:
                        spans.append((start, min([e for e in ends if e is not None], default=duration)))
    marks = [0.0] + sorted(t for t in times if 0 <= t <= duration) + [duration]
    middles = [(a + b) / 2 for a, b in zip(marks, marks[1:]) if b - a > STILL_SEC and any(s <= a + 1 and e >= b - 1 for s, e in spans)]
    return sorted([*times, *(round(m, 2) for m in middles)])


def words_between(spoken, start, end):
    """What the voice says from start to end: spoken = [(seconds, words)], as generate_voice gives it."""
    return " ".join(str(text).strip() for at, text in spoken or [] if start <= float(at) < end).strip()


def still_message(scene_id, start, end, words):
    """The problem sent back to agent004, with where it is: the moments and the words said meanwhile (it places its
    actions on words, never on seconds; the runs of 2026-12-07 were rejected 3 times for "nothing new for 10.9 s"
    without saying where, and never corrected)."""
    if len(words or "") > 300:
        words = words[:300].rsplit(" ", 1)[0] + " …"
    said = f", while the voice says « {words} »" if words else ""
    return (f"scene {scene_id}: nothing new on screen from {start:.1f} s to {end:.1f} s ({end - start:.1f} s, more than "
            f"{STILL_SEC:g} s){said}: give that part its own actions, each cued on the words that say it")


def scene_metrics(brief, entry):
    """The metrics of one scene, from its visual brief and agent010's entry."""
    duration = float(entry.get("duration_sec") or entry.get("voice_sec") or 0)
    # agent010's "action_times": when things really happen, on the spoken words; before the render (no voice yet)
    # only the brief's planned times exist, an estimate the gate does not block on (2026-12-07)
    times = sorted(float(t) for t in entry["action_times"]) if entry.get("action_times") is not None else \
        sorted(float(a.get("at", 0)) for a in brief.get("actions") or [] if isinstance(a, dict))
    start, end = (0.0, 0.0) if entry.get("footage") and entry.get("action_times") is None else longest_still(times, duration)   # agent010 counts the film as moving, only while it plays
    still = end - start
    return {"scene_id": str(entry.get("scene_id") or brief.get("scene_id")), "template": entry.get("layout_template"),
            "entities": len(brief.get("entities") or []), "actions": len(times) if entry.get("changes") is None else int(entry["changes"]),   # what changes, not what appears
            "conflicts": len(entry.get("layout_conflicts") or []), "duration_sec": round(duration, 2),
            "still_sec": round(still, 2), "still_from": round(start, 2), "still_to": round(end, 2)}


def visual_quality(storyboard, scenes):
    """{"score", "scenes": [...], "conflicts", "overloaded", "still", "no_action", "templates", "transitions",
    "penalties"} for the video; None when there is nothing to measure."""
    boards = {str(s.get("scene_id")): s for s in (storyboard or {}).get("scenes") or [] if isinstance(s, dict)}
    rows = []
    for entry in scenes or []:
        board = boards.get(str(entry.get("scene_id")))
        if not board:                  # the plan, the ending: drawn by agent010 itself, not from a brief
            continue
        entry = dict(entry, layout_template=entry.get("layout_template") or board.get("layout_template"))
        rows.append(scene_metrics(board.get("visual_brief") or {}, entry))
    if not rows:
        return None
    templates = [r["template"] for r in rows if r["template"]]
    transitions = [b.get("transition_in") for b in boards.values() if b.get("transition_in")]
    found = {"conflict": sum(r["conflicts"] for r in rows),
             "overloaded": [r["scene_id"] for r in rows if r["entities"] > OVERLOADED],
             "still": [r["scene_id"] for r in rows if r["still_sec"] > STILL_SEC],
             "no_action": [r["scene_id"] for r in rows if r["actions"] == 0]}
    penalties = {"conflict": found["conflict"] * PENALTIES["conflict"],
                 "overloaded": len(found["overloaded"]) * PENALTIES["overloaded"],
                 "still": len(found["still"]) * PENALTIES["still"],
                 "no_action": len(found["no_action"]) * PENALTIES["no_action"],
                 "one_template": PENALTIES["one_template"] if len(rows) >= 4 and len(set(templates)) <= 1 else 0,
                 "one_transition": PENALTIES["one_transition"] if len(rows) >= 4 and len(set(transitions)) <= 1 else 0}
    return {"score": max(0, 100 - sum(penalties.values())), "scenes": rows,
            "conflicts": found["conflict"], "overloaded": found["overloaded"], "still": found["still"],
            "no_action": found["no_action"],
            "templates": {t: templates.count(t) for t in sorted(set(templates))},
            "transitions": {t: transitions.count(t) for t in sorted(set(transitions))},
            "penalties": {k: v for k, v in penalties.items() if v}}


def render_problems(manifest):
    """What the rendered video still shows wrong, one line per problem (scene by scene): the conflicts agent010
    measured on the real boxes (overlaps, frame edges, wires) and the scenes with nothing new for more than STILL_SEC.
    [] when there is nothing to send back."""
    found = []
    for entry in (manifest or {}).get("scenes") or []:
        for conflict in entry.get("layout_conflicts") or []:
            found.append(f"scene {entry.get('scene_id')}: {conflict} (measured on the rendered page)")
    quality = (manifest or {}).get("visual_quality") or {}
    words = {str(e.get("scene_id")): e.get("still_words") for e in (manifest or {}).get("scenes") or []}
    for row in quality.get("scenes") or []:
        if row.get("scene_id") in (quality.get("still") or []):
            found.append(still_message(row["scene_id"], row.get("still_from", 0.0),
                                       row.get("still_to", row["still_sec"]), words.get(str(row["scene_id"]))))
    return found
