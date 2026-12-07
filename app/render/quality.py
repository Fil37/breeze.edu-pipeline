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


def scene_metrics(brief, entry):
    """The metrics of one scene, from its visual brief and agent010's entry."""
    duration = float(entry.get("duration_sec") or entry.get("voice_sec") or 0)
    times = sorted(float(a.get("at", 0)) for a in brief.get("actions") or [] if isinstance(a, dict))
    marks = [0.0] + [t for t in times if 0 <= t <= duration] + [duration]
    still = max((b - a for a, b in zip(marks, marks[1:])), default=duration)
    return {"scene_id": str(entry.get("scene_id") or brief.get("scene_id")), "template": entry.get("layout_template"),
            "entities": len(brief.get("entities") or []), "actions": len(times),
            "conflicts": len(entry.get("layout_conflicts") or []), "duration_sec": round(duration, 2),
            "still_sec": round(still, 2)}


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
    for row in quality.get("scenes") or []:
        if row.get("scene_id") in (quality.get("still") or []):
            found.append(f"scene {row['scene_id']}: nothing new on screen for {row['still_sec']:.1f} s in the video "
                         f"(more than {STILL_SEC:g} s)")
    return found
