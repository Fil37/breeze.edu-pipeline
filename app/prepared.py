"""
A video prepared, not paid yet (asked by the user, 2026-12-28): the plan, the script and one picture for each sentence, made and checked, then the run
stops BEFORE the voice. The channel's page shows it; the user sends remarks back, or approves: the voice and the film then take exactly what was shown.
  agent000 --prepare              research to pictures, then prepared.json
  agent000 --remarks '{"2": "…"}'  these scenes written and drawn again, then prepared.json
  agent000 --approved             the voice, the film, the delivery
prepared.json holds the marks of the files shown: another run on the channel, or a file changed since, and there is nothing to approve any more.
"""

import hashlib
import json
import os
import re
import shutil

FILE = "prepared.json"
BEFORE = "prepared_before"                # what was shown, while remarks are being applied
SHOWN = ("script.json", "storyboard.json")
REMARK_MAX = 600
PICTURE = re.compile(r"^look_\d{1,3}_\d{1,3}\.jpg$")


def _folder(channel_id):
    from app.agent import INSTANCE_DIR
    return os.path.join(INSTANCE_DIR, channel_id)


def _json(folder, name):
    try:
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def marks(folder):
    out = {}
    for name in SHOWN:
        try:
            with open(os.path.join(folder, name), "rb") as f:
                out[name] = hashlib.sha256(f.read()).hexdigest()
        except OSError:
            return None
    return out


def mark(channel_id, run_id, spent, problems=(), folder=None):
    folder = folder or _folder(channel_id)
    before = _json(folder, FILE) or {}
    kept = {"run_id": run_id, "marks": marks(folder), "problems": list(problems), "spent": round(float(spent or 0), 4), "rounds": 1}
    if before.get("again"):                    # remarks: what this video already cost goes on being counted
        kept.update(spent=round(kept["spent"] + float(before.get("spent") or 0), 4), rounds=int(before.get("rounds") or 1) + 1)
    with open(os.path.join(folder, FILE), "w", encoding="utf-8") as f:
        json.dump(kept, f, ensure_ascii=False, indent=1)
    shutil.rmtree(os.path.join(folder, BEFORE), ignore_errors=True)
    return kept


def read(channel_id, folder=None):
    """What waits for the user's yes, or None: nothing prepared, or its files are no longer the ones shown."""
    folder = folder or _folder(channel_id)
    kept = _json(folder, FILE)
    return kept if isinstance(kept, dict) and kept.get("marks") and kept["marks"] == marks(folder) else None


def again(channel_id, folder=None):
    """Remarks are on their way: prepared.json remembers what was spent; its files are about to change, so nothing can be approved meanwhile."""
    folder = folder or _folder(channel_id)
    kept = _json(folder, FILE) or {}
    before = os.path.join(folder, BEFORE)
    shutil.rmtree(before, ignore_errors=True)
    os.makedirs(before)
    for name in (*SHOWN, "research.json", "outline.json", "qa.json", FILE):
        if os.path.isfile(os.path.join(folder, name)):
            shutil.copy2(os.path.join(folder, name), before)
    if os.path.isdir(os.path.join(folder, "look")):
        shutil.copytree(os.path.join(folder, "look"), os.path.join(before, "look"))
    kept.update(again=True, marks=None)
    with open(os.path.join(folder, FILE), "w", encoding="utf-8") as f:
        json.dump(kept, f, ensure_ascii=False, indent=1)


def restore(channel_id, why, spent=0, folder=None):
    """Remarks, or a new preparation, that did not get to their end (cancelled, a model down): what waited before comes back, it had been paid for."""
    folder = folder or _folder(channel_id)
    before = os.path.join(folder, BEFORE)
    if not os.path.isfile(os.path.join(before, FILE)):
        return False
    for name in os.listdir(before):
        there = os.path.join(folder, name)
        if name == "look":
            shutil.rmtree(there, ignore_errors=True)
            shutil.copytree(os.path.join(before, name), there)
        else:
            shutil.copy2(os.path.join(before, name), there)
    shutil.rmtree(before, ignore_errors=True)
    kept = _json(folder, FILE) or {}
    kept.update(not_applied=" ".join(str(why or "").split())[:600], spent=round(float(kept.get("spent") or 0) + float(spent or 0), 4))
    with open(os.path.join(folder, FILE), "w", encoding="utf-8") as f:
        json.dump(kept, f, ensure_ascii=False, indent=1)
    return True


def accept(channel_id, folder=None):
    """The user's yes, written where the renderer and the publisher read the review: they refused « Valider et lancer » on the reviewer's old « reject »
    (Maxwell, 2026-12-28). What it still reproached stays readable, no longer blocking."""
    folder = folder or _folder(channel_id)
    kept = _json(folder, FILE)
    if kept and kept.pop("stopped", None):                    # launched again
        with open(os.path.join(folder, FILE), "w", encoding="utf-8") as f:
            json.dump(kept, f, ensure_ascii=False, indent=1)
    qa = _json(folder, "qa.json") or {}
    if qa.get("approved_by") != "user":
        qa.update(verdict_before=qa.get("verdict"), approved_by="user")
    qa.update(verdict="pass", blocking_count=0, reject_to=None)
    qa["issues"] = [{**i, "severity": "accepted"} if isinstance(i, dict) and i.get("severity") == "blocking" else i for i in qa.get("issues") or []]
    with open(os.path.join(folder, "qa.json"), "w", encoding="utf-8") as f:
        json.dump(qa, f, ensure_ascii=False, indent=2)


def stopped(channel_id, why, folder=None):
    """An approved video that did not get to its end: the page says so and why (it went back to « waits » without a word, 2026-12-28)."""
    folder = folder or _folder(channel_id)
    kept = _json(folder, FILE)
    if kept:
        kept["stopped"] = kept.get("stopped") or " ".join(str(why or "").split())[:600]
        kept["marks"] = marks(folder)                         # a layout redone changed the storyboard: the same video, that can be launched again
        with open(os.path.join(folder, FILE), "w", encoding="utf-8") as f:
            json.dump(kept, f, ensure_ascii=False, indent=1)


def old_pictures(look):
    """The pictures of an earlier storyboard go away: they were not drawn from the one shown."""
    board = os.path.join(os.path.dirname(look), "storyboard.json")
    for name in os.listdir(look) if os.path.isdir(look) and os.path.isfile(board) else []:
        if os.path.getmtime(os.path.join(look, name)) < os.path.getmtime(board):
            os.remove(os.path.join(look, name))


def remark_marks(channel_id, change, folder=None):
    """Runs `change`, that touches only what the series says around the video (« (1/5) »), and what waited goes on waiting."""
    folder = folder or _folder(channel_id)
    waits = read(channel_id, folder)
    change()
    if waits:
        waits["marks"] = marks(folder)
        with open(os.path.join(folder, FILE), "w", encoding="utf-8") as f:
            json.dump(waits, f, ensure_ascii=False, indent=1)


def clear(channel_id, folder=None):
    try:
        os.remove(os.path.join(folder or _folder(channel_id), FILE))
    except OSError:
        pass


def remarks_of(text):
    """{"2": "…", "all": "…"} from the command line, cleaned; ValueError when there is nothing to send."""
    found = json.loads(text)
    if not isinstance(found, dict):
        raise ValueError("the remarks are {scene: text}")
    found = {str(k): " ".join(str(v).split())[:REMARK_MAX] for k, v in found.items() if str(v).strip() and re.fullmatch(r"all|\d{1,3}", str(k))}
    if not found:
        raise ValueError("no remark")
    return found


def feedback(remarks, scene_ids):
    """The remarks as the writer and the drawer already read the review's: on their scene, or on every scene for « all »."""
    issues = [{"scene_id": k, "text": f"demandé par la personne qui valide la vidéo : {v}", "kind": "factual", "severity": "blocking"} for k, v in remarks.items() if k in scene_ids]
    if remarks.get("all"):
        issues += [{"scene_id": s, "text": f"demandé pour toute la vidéo : {remarks['all']}", "kind": "factual", "severity": "blocking"} for s in scene_ids if s not in remarks]
    return {"rejection_notes": "The person who approves the video looked at each picture with its sentence and asks for this. Do exactly what is asked, keep the rest.",
            "blocking_issues": issues, "revision": 1, "tries": 1}


def free_scenes(channel_id, scene_ids, folder=None):
    """A scene kept word for word from an earlier video (series.keep) and remarked now is no longer kept: the remark would be written over."""
    from app import series
    folder = folder or _folder(channel_id)
    outline, script = _json(folder, "outline.json"), _json(folder, "script.json")
    old = ((outline or {}).get("series") or {}).get("kept")
    if not old or not script:
        return 0
    asked = [s["show"] for s in script.get("scenes") or [] if str(s.get("scene_id")) in scene_ids and isinstance(s.get("show"), dict)]
    left = [k for k in old if not any(series.same_picture(k, show) for show in asked)]
    outline["series"]["kept"] = left
    with open(os.path.join(folder, "outline.json"), "w", encoding="utf-8") as f:
        json.dump(outline, f, ensure_ascii=False, indent=2)
    return len(old) - len(left)


def usual_cost(history):
    """What a preparation usually costs in models: the median of the last runs that wrote a script, the voice left out."""
    found = sorted(float(h["total"].get("llm_cost") or 0) for h in (history or [])[-25:] if "agent003" in (h.get("by_agent") or {}))
    return round(found[len(found) // 2], 2) if found else None


def as_written(text):
    from app.render import look
    seconds = max(3.0, len(text.split()) / 2.6)
    return [words for _, _, words in look.said_lines(text, look.estimated_words(text, seconds), seconds)] if text.strip() else []


def view(channel_id, folder=None):
    """What the page shows: the parts of the series, then each scene with its pictures and the words said over each; None when nothing waits."""
    folder = folder or _folder(channel_id)
    kept = read(channel_id, folder)
    if not kept:
        return None
    script, board, look = _json(folder, "script.json") or {}, _json(folder, "storyboard.json") or {}, _json(os.path.join(folder, "look"), "look.json") or {}
    mine = script.get("series") or {}
    parts, left, saved = [], [], (_json(folder, "series.json") or {}).get("series") or []
    for one in saved:
        if any(p.get("question") == mine.get("question") for p in one.get("parts") or []):
            parts = [{"question": p.get("question"), "idea": p.get("idea"), "this": p.get("question") == mine.get("question")} for p in one["parts"]]
            left = [{k: p.get(k) for k in ("question", "idea", "why", "shows")} for p in one.get("left_out") or []]
    titles = {str(s.get("scene_id")): ((s.get("visual_brief") or {}).get("text_overlay") or {}).get("title") for s in board.get("scenes") or []}
    scenes = []
    for scene in script.get("scenes") or []:
        sid = str(scene.get("scene_id"))
        pictures = [{"image": p["image"], "says": p.get("says")} for p in look.get("pictures") or [] if str(p.get("id")).split(".")[0] == sid and PICTURE.match(str(p.get("image")))]
        written = as_written(scene.get("narration_text") or "")
        if len(written) == len(pictures):                      # the picture's words are spelt for the voice (« nabla point eu »)
            pictures = [{**p, "says": w} for p, w in zip(pictures, written)]
        scenes.append({"id": sid, "title": titles.get(sid) or "", "text": scene.get("narration_text") or "", "pictures": pictures})
    words = sum(len(s["text"].split()) for s in scenes)
    return {"title": mine.get("question") or script.get("title") or "", "subject": mine.get("subject"), "parts": parts, "left_out": left, "scenes": scenes, "problems": kept["problems"], "stopped": kept.get("stopped"), "not_applied": kept.get("not_applied"), "spent": kept["spent"],
            "rounds": kept["rounds"], "characters": sum(len(s["text"]) for s in scenes), "seconds": round(words / 2.6)}
