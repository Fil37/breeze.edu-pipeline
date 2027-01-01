"""
Check the roadmap's P0 measures (docs/ROADMAP_EXCELLENCE.md, 2026-12-05), offline:
  1. app/render/quality.py: a varied, moving video scores 100; one template everywhere, conflicts, a scene with
     nothing moving for long and an overloaded scene each lose points; the plan scene (no brief) is left out
  2. app/provenance.py: each file written gets its sha256, the manifest the code's commit
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_visual_quality.py
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app import provenance                                  # noqa: E402
from app.render.quality import visual_quality               # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def board(sid, template, transition, entities=3, times=(1, 3, 5, 7)):
    return {"scene_id": sid, "layout_template": template, "transition_in": transition,
            "visual_brief": {"entities": [{}] * entities, "actions": [{"at": t} for t in times]}}


def case_quality():
    problems = []
    good = {"scenes": [board("1", "circuit", "fade"), board("2", "comparison", "cut"),
                       board("3", "analogy_fullscreen", "wipe"), board("4", "circuit", "fade")]}
    entries = [{"scene_id": s, "duration_sec": 9, "layout_conflicts": []} for s in ("1", "plan", "2", "3", "4")]
    q = visual_quality(good, entries)
    if q["score"] != 100 or len(q["scenes"]) != 4:
        problems.append(f"a good video: {q['score']}, {q['penalties']}, {len(q['scenes'])} scenes")
    flat = {"scenes": [board(str(i), "circuit", "fade") for i in range(1, 5)]}
    flat["scenes"][0]["visual_brief"]["entities"] = [{}] * 8
    flat["scenes"][1]["visual_brief"]["actions"] = [{"at": 0.5}]
    entries = [{"scene_id": str(i), "duration_sec": 15, "layout_conflicts": ["x"] if i == 3 else []} for i in range(1, 5)]
    q = visual_quality(flat, entries)
    for key in ("one_template", "one_transition", "conflict", "still", "overloaded"):
        if not q["penalties"].get(key):
            problems.append(f"no penalty for {key}: {q['penalties']}")
    if not 0 <= q["score"] < 100 or visual_quality({"scenes": []}, []) is not None:
        problems.append(f"score {q['score']}")
    return report("1. visual quality: a varied video 100, a flat one loses points, the plan left out", problems)


def case_provenance():
    problems = []
    with tempfile.TemporaryDirectory() as root:
        channel = "breeze_(math)"
        provenance.new_manifest("r1", channel, root=root)
        with open(os.path.join(root, channel, "script.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        provenance.register_artifact("r1", channel, "script.json", "agent003", root=root)
        manifest = provenance.load_manifest(channel, root)
        entry = manifest["artifacts"]["script.json"]
        if entry.get("sha256") != "44136fa355b3678a" or entry["history"][-1].get("sha256") != entry["sha256"]:
            problems.append(f"sha256: {entry}")
        if not manifest.get("pipeline_version", {}).get("commit"):
            problems.append(f"no commit in the manifest: {manifest.get('pipeline_version')}")
    return report("2. provenance: each file's sha256, the code's commit", problems)


if __name__ == "__main__":
    sys.exit(0 if all([case_quality(), case_provenance()]) else 1)
