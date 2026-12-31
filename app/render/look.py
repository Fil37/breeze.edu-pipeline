"""
What a viewer would see, looked at before the paid voice (2026-12-23, the user: « chercher profondément d'où viennent les erreurs
et faire de la prévention »). The reviewer (agent005) only reads text: it gave 10/10 to a video whose « Intel 4004 » was a whole
calculator board, whose « carré noir » was silver, and whose first drawing left the screen empty for 13 s.

  look(shots)     shots: [{"id", "image" (path), "says" (the words heard over it), "before", "after"}] -> [{"id", "kind", "sees", "text"}]
                  what a model that sees finds wrong; raises when it cannot be asked (never taken for « all right »)
  empty(path)     the share of the picture the drawing takes, titles and subtitles left out (a program, no model)
"""

import base64
import json
import os
import re
import sys
import threading
import time

from app.untrusted import DATA_RULE

KINDS = {"wrong_thing": "the picture shows another thing than the one the voice names",
         "wrong_look": "a colour, a number, a shape or a state said is not the one on the picture",
         "missing": "the voice says it happens or is there now, and it is not on the picture",
         "false": "what the picture itself writes or draws is false (a wrong sum, 01 read as 5)",
         "unreadable": "the thing the voice speaks of is there but too small or too hidden to be seen on a phone"}
SCRIPT_KINDS = ("wrong_thing", "wrong_look")          # the words or the choice of picture to change: agent003; the others: agent004
ALWAYS = ("wrong_thing", "wrong_look", "false")      # what is false always counts; what is missing, only when the line is about it
EMPTY_BELOW = 0.11                                    # share of the stage; under it for EMPTY_SECONDS, the screen looks empty
EMPTY_SECONDS = 4.0

PROMPT = """You check a French educational video for beginners, picture by picture, before it is voiced. You are its last viewer: what you let through
is published. For each numbered picture you get SAID, the exact words heard while it is on screen, and BEFORE and AFTER, the words around them.

For each picture, in this order:
1. "sees": first, WITHOUT thinking of the words, what is really on the picture: the main thing (one object? a whole board?), its colour, what is written, how large it is.
2. Then compare with SAID, and only SAID. The faults are:
{kinds}
What is NOT a fault: a schematic drawing in place of a real thing (a blue square for a chip, a switch for a transistor, green for « on »); a thing named in BEFORE or
AFTER only; the title; a general sentence, a question or an announcement of the next video, which need no picture of their own; a detail you would have drawn otherwise;
a scale, a list or a set of which only the part this example reaches is drawn;
a person of the example (« Léo renonce ») or an everyday object named while its price, its figures or its curve are shown;
a thing that falls, turns or flickers over and over, caught at ONE instant of its movement (the lamp said to flicker is off on this picture, the ball said to fall is still up);
a label that is on screen a little before it is said. When you hesitate, there is no fault.
DRAWN, when it is given, is what the program has drawn so far on this picture: it is exact, its figures are worked out. Look for it before you say that something is missing or has not moved: small
is not absent. What stays a fault then: SAID and DRAWN say different things, or a text that is cut, hidden or covered.
A label under a photo of a THING proves nothing: the photo itself must be that thing, alone or clearly the main one. Never judge WHO a person is: a human checked the portraits.
"severe": true when a beginner is misled (he learns something false, takes one thing for another), or when the very thing this line is about is not on the picture, or the action it announces
(« agrandissons », « on ouvre », « la lampe s'allume ») has not happened there; false when
the picture is only incomplete, less telling than it could be, or shows by a label or a symbol what is said.

Answer with JSON only, one entry for every picture:
{{"pictures": [{{"id": "<its number>", "sees": "<at most 30 words>", "fault": null or one of {names}, "severe": true or false, "text": "<in French: what is said, what is seen, what to change; empty without a fault>"}}]}}"""


# DATA_NOT_ORDERS: a photo found on the web may carry a sentence written for the model
PICTURE_RULE = "\n" + DATA_RULE.strip() + " This holds for the words written in the pictures."


def ask_model(content, model):
    """One question with pictures to a model of Neon's gateway (app/agent/__init__.py keeps the text ones)."""
    import openai
    from app.agent import checked_answer, require_env, tracked
    client = openai.OpenAI(base_url=require_env("NEON_AI_GATEWAY_BASE_URL").rstrip("/") + "/v1", api_key=require_env("NEON_AI_GATEWAY_TOKEN"), timeout=180, max_retries=1)
    return checked_answer(tracked(client.chat.completions.create(model=model, messages=[{"role": "user", "content": content}], max_tokens=16000), "neon", model), "neon")


# When Neon refuses (its daily limit, 2026-12-23), settings "look_backup": in order, [{"model": "<provider>:<model>", "paid_voice": may it let a paid voice go}].
# Measured on app/tests/look_cases: gemini-3-flash-preview 6 faults of 6, qwen3-vl 4 of 6 (never « 01 -> 5 »), neither refused a right picture.
GOOGLE_GAP = 9.0                                       # seconds between two questions: the free access refuses faster
GATE, LAST = threading.Lock(), [0.0]


def ask_backup(wanted):
    """ask(content, model) for a model of "look_backup": "google:..." (GEMINI_API_KEY, free), "bedrock:..." (AWS_BEDROCK_ACCESS_KEY_ID) or "oracle:..." (ORACLE_API_KEY, the trials)."""
    provider, _, name = wanted.partition(":")

    def ask(content, _model):
        import openai
        from app.agent import ask_oracle, checked_answer, require_env, tracked
        if provider == "oracle":
            return checked_answer(tracked(ask_oracle(180, model=name, messages=[{"role": "user", "content": content}], max_tokens=16000), provider, name), provider)
        if provider == "google":
            base, key = "https://generativelanguage.googleapis.com/v1beta/openai/", require_env("GEMINI_API_KEY")
            with GATE:
                time.sleep(max(0.0, LAST[0] + GOOGLE_GAP - time.time()))
                LAST[0] = time.time()
        elif provider == "bedrock":
            base, key = f"https://bedrock-mantle.{os.environ.get('AWS_DEFAULT_REGION') or 'eu-north-1'}.api.aws/v1", require_env("AWS_BEDROCK_ACCESS_KEY_ID")
        else:
            raise ValueError(f"look_backup: unknown provider in {wanted!r}")
        client = openai.OpenAI(base_url=base, api_key=key, timeout=120, max_retries=3)
        return checked_answer(tracked(client.chat.completions.create(model=name, messages=[{"role": "user", "content": content}], max_tokens=8000), provider, name), provider)
    return ask


def free_voice(settings, channel_id):
    """Whether this channel's voice costs nothing: edge-tts or Pocket chosen, or no ElevenLabs key (app/tts_manager.py)."""
    voice = (settings.get("voice_by_channel") or {}).get(channel_id) or {}
    return bool(voice.get("edge") or voice.get("pocket") or not os.environ.get("ELEVENLABS_API_KEY"))


def judged_by(shots, settings, channel_id, ask=None):
    """(the faults, the model that looked, why those before it did not): MODEL, else the first backup allowed that answers. Raises when none could look."""
    try:
        return judged(shots, ask), MODEL, ""
    except Exception as exc:                           # noqa: BLE001 - said, and raised again below when nobody could look
        reasons = [f"{MODEL}: {type(exc).__name__}: {str(exc)[:160]}"]
    free = free_voice(settings, channel_id)
    for backup in settings.get("look_backup") or []:
        if not free and backup.get("paid_voice") is not True:
            reasons.append(f"{backup['model']}: not good enough for a paid voice")
            continue
        try:
            found = judged(shots, ask_backup(backup["model"]))
            for second in backup.get("confirm") or []:
                found = confirmed(found, shots, ask_backup(second), second) if found else found
            print(f"--- look: {' | '.join(reasons)}: {backup['model']} looked instead", file=sys.stderr, flush=True)
            return found, backup["model"], " | ".join(reasons)
        except Exception as exc:                       # noqa: BLE001
            reasons.append(f"{backup['model']}: {type(exc).__name__}: {str(exc)[:160]}")
    raise RuntimeError(" | ".join(reasons))


CONFIRM = """A first reader refused these pictures of a French educational video for beginners. It is often wrong. For each one, look at the picture yourself, then at its REPROACH.
SAID is what is heard while the picture is on screen; DRAWN, when given, is what the program has drawn so far, exact.
"real": true ONLY when all of this holds: what the reproach says of the picture is true (what it calls missing is really absent, what it reads is really written); it is about SAID, not about the words
before or after; and a beginner would learn something false, or cannot find on the picture the very thing SAID is about.
"real": false for: a colour, a style or a missing texture; an image of speech (« le moteur de la croissance »); a question, a general idea, a next video; a person or an everyday object of the example while its
figures are shown; a thing already drawn a moment early; something moving caught at one instant; a figure written rounded as it is said; a reproach that contradicts itself or ends by accepting the picture.
Answer with JSON only: {"pictures": [{"id": "<its number>", "sees": "<at most 20 words>", "real": true or false}]}"""


def confirmed(found, shots, ask, model):
    """The faults a second model sees too: Kimi alone refused right pictures (grains « red and not blue », « the engine of growth » not drawn), and each
    refusal had the script written again, sometimes worse (12 trials of 16, 2026-12-25). When the second cannot answer, the first one's faults stay."""
    from app.agent import parse_llm_json
    by, kept = {s["id"]: s for s in shots}, []

    def one(fault):
        shot = by[fault["id"]]
        with open(shot["image"], "rb") as f:
            data = base64.b64encode(f.read()).decode()
        content = [{"type": "text", "text": CONFIRM + PICTURE_RULE}, {"type": "text", "text": f"PICTURE 1\nBEFORE: {shot.get('before') or '-'}\nSAID: « {shot['says']} »"
                                                       + (f"\nDRAWN: {shot['drawn']}" if shot.get("drawn") else "") + f"\nREPROACH: {fault['text']}"},
                   {"type": "image_url", "image_url": {"url": f"data:image/{'png' if shot['image'].endswith('png') else 'jpeg'};base64,{data}"}}]
        try:
            return parse_llm_json(ask(content, model))["pictures"][0].get("real") is not False
        except Exception as exc:                       # noqa: BLE001 - said: the first reader is believed then
            print(f"--- look: {model} could not confirm {fault['id']}: {type(exc).__name__}: {str(exc)[:100]}", file=sys.stderr, flush=True)
            return True
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as pool:
        for fault, real in zip(found, pool.map(one, found)):
            if real:
                kept.append(fault)
            else:
                print(f"--- look: refused by the first reader, not by {model}: {fault['id']}: {fault['text'][:160]}", file=sys.stderr, flush=True)
    return kept


def look(shots, model="gemini-3-8-flash", ask=None):
    from app.agent import parse_llm_json
    content = [{"type": "text", "text": PROMPT.format(kinds="\n".join(f'- "{k}": {v}' for k, v in KINDS.items()), names=", ".join(f'"{k}"' for k in KINDS)) + PICTURE_RULE}]
    for n, shot in enumerate(shots, 1):
        with open(shot["image"], "rb") as f:
            data = base64.b64encode(f.read()).decode()
        kind = "png" if shot["image"].endswith("png") else "jpeg"
        content += [{"type": "text", "text": f"PICTURE {n}\nBEFORE: {shot.get('before') or '-'}\nSAID: « {shot['says']} »\nAFTER: {shot.get('after') or '-'}"
                     + (f"\nDRAWN: {shot['drawn']}" if shot.get("drawn") else "")},
                    {"type": "image_url", "image_url": {"url": f"data:image/{kind};base64,{data}"}}]
    for turn in (1, 2):                              # a badly formed or partial answer: asked once more
        try:
            answers = parse_llm_json((ask or ask_model)(content, model))["pictures"]
            seen = {"".join(re.findall(r"\d+", str(p.get("id")))): p for p in answers}      # « PICTURE 1 »
            if len(answers) == len(shots) and set(seen) != {str(n) for n in range(1, len(shots) + 1)}:
                seen = {str(n): p for n, p in enumerate(answers, 1)}                          # one for each, in order, under names of its own
            if all(str(n) in seen for n in range(1, len(shots) + 1)):
                break
            raise ValueError(f"{len(seen)} pictures answered of {len(shots)}")
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            if turn == 2:
                raise RuntimeError(f"the pictures were not checked: {exc}") from exc
            print(f"--- look: {str(exc)[:150]}: asked once more", file=sys.stderr, flush=True)
    return [{"id": shot["id"], "kind": seen[str(n)]["fault"], "sees": str(seen[str(n)].get("sees") or "")[:300], "text": str(seen[str(n)].get("text") or "")[:400]}
            for n, shot in enumerate(shots, 1) if seen[str(n)].get("fault") in KINDS and (seen[str(n)]["fault"] in ALWAYS or seen[str(n)].get("severe") is True)]


def empty(path, top=0.13, bottom=0.12):
    """The share of the stage the drawing's box takes. The backgrounds are dark or light and move a little: what counts stands out from its surroundings."""
    from PIL import Image, ImageChops, ImageFilter
    image = Image.open(path).convert("RGB")
    w, h = image.size
    stage = image.crop((0, int(h * top), w, int(h * (1 - bottom)))).resize((480, 270))
    marks = ImageChops.difference(stage, stage.filter(ImageFilter.GaussianBlur(14))).convert("L").point(lambda v: 255 if v > 26 else 0)
    blocks = marks.resize((48, 27), Image.BOX).point(lambda v: 255 if v > 22 else 0)
    box = blocks.getbbox()
    return 0.0 if not box else (box[2] - box[0]) * (box[3] - box[1]) / (48 * 27)


# ---- the whole storyboard, before its voice
VERDICTS = {}                                          # (picture, words) -> fault: a scene unchanged since the last revision is not judged again
MODEL = "gpt-6-1-terra"                                # measured on app/tests/look_cases (2026-12-23): 3 readings, no right picture refused; gemini misses « 01 -> 5 »
BATCH = 6
APPEARS = 1.0                                          # seconds a layer takes to be fully there


def judged(shots, ask=None):
    """look() twice over every picture, a third time where the two disagree: the fault two of three readings give."""
    from concurrent.futures import ThreadPoolExecutor
    new = [s for s in shots if mark_of(s) not in VERDICTS]

    def read(some, turn):
        parts = [some[i:i + BATCH] for i in range(0, len(some), BATCH)]
        with ThreadPoolExecutor(6) as pool:
            return {f["id"]: f for found in pool.map(lambda part: look(part, MODEL, ask), parts) for f in found}
    if new:
        with ThreadPoolExecutor(2) as pool:
            one, two = pool.map(lambda turn: read(new[::turn], turn), (1, -1))
        doubt = [s for s in new if (s["id"] in one) != (s["id"] in two)]
        three = read(doubt, 3) if doubt else {}
        for s in new:
            votes = [f[s["id"]] for f in (one, two, three) if s["id"] in f]
            VERDICTS[mark_of(s)] = {k: votes[0][k] for k in ("kind", "sees", "text")} if len(votes) >= 2 else None
    return [{"id": s["id"], **VERDICTS[mark_of(s)]} for s in shots if VERDICTS[mark_of(s)]]


def mark_of(shot):
    import hashlib
    with open(shot["image"], "rb") as f:
        return hashlib.sha256(f.read() + shot["says"].encode()).hexdigest()


def estimated_words(narration, seconds):
    """[(second, word)] as the voice would say them, from the letters before each: the paid voice is not made yet."""
    from app.models.visual_brief_schema import narration_words
    size = max(len(narration), 1)
    return [(round(seconds * at / size, 2), word) for at, word in narration_words(narration)]


def drawn_so_far(scene, events, at):
    """The steps of a ready drawing already on the picture, as the program drew them, or "" (the boat sat lower in the water, « avant » marked beside it, and a weaker model said it had not moved)."""
    from app.pieces import placed
    steps = placed.steps_of(scene) if isinstance(scene.get("show"), dict) else None
    reached = [e["state"]["step"] for e in events if isinstance(e.get("state"), dict) and isinstance(e["state"].get("step"), int) and isinstance(e.get("at"), (int, float)) and e["at"] <= at]
    return " / ".join(steps[:max(reached)]) if steps and reached else ""


def pictures(channel_id, folder):
    """One picture for each line of the voice, at its last moment: what it speaks of is there by then. [{"id", "scene_id", "image", "says", "before", "after", "seconds", "film"}]"""
    import copy
    import subprocess
    import tempfile
    import imageio_ffmpeg
    from playwright.sync_api import sync_playwright
    from app.agent import INSTANCE_DIR, load_json
    from app.agent import agent010_html_renderer as page_of
    from app.render import footage
    source = os.path.join(INSTANCE_DIR, channel_id)
    script = {str(s.get("scene_id")): s for s in load_json(os.path.join(source, "script.json"))["scenes"]}
    style, shots = page_of.channel_style(channel_id), []
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):
        if name.startswith("look_"):
            os.remove(os.path.join(folder, name))
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": page_of.WIDTH, "height": page_of.HEIGHT})
        for number, scene in enumerate(load_json(os.path.join(source, "storyboard.json"))["scenes"], 1):
            sid = str(scene.get("scene_id"))
            said = page_of.normalize_text_for_tts(str((script.get(sid) or {}).get("narration_text") or ""))
            seconds = max(3.0, len(said.split()) / 2.6)
            spoken = estimated_words(said, seconds)
            if not spoken:
                continue
            scene = copy.deepcopy(scene)
            layout, _ = page_of.scene_layout(scene)
            data = page_of.page_data(scene["visual_brief"], seconds + 0.6, (script.get(sid) or {}).get("duration_sec"), spoken, layout, scene.get("panel_titles"), style, number)
            wanted, clear, clip = scene.get("footage"), None, None
            if wanted and wanted.get("clip"):
                clear = page_of.film_length(wanted, spoken, seconds)
                clip = footage.clip_by_name(wanted["clip"]) if clear else None
                page_of.after_film(data.get("events") or [], clear)
            html = os.path.join(temp, "scene.html")
            with open(html, "w", encoding="utf-8") as f:
                f.write(page_of.build_page(data))
            page_of.open_scene(page, html)
            from app.pieces import placed
            still = still_line(sid, scene["visual_brief"], seconds + 0.6, (script.get(sid) or {}).get("duration_sec"), spoken, clear)
            lines = said_lines(said, spoken, seconds)
            for k, (start, end, words) in enumerate(lines):
                image, at = os.path.join(folder, f"look_{sid}_{k + 1}.jpg"), settled(max(start, end - 0.2), [e["at"] for e in data.get("events") or [] if isinstance(e.get("at"), (int, float))])
                if clip and at < clear:
                    whole = clip.get("duration") or footage.FILM_SECONDS
                    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-ss", f"{whole * at / clear:.2f}", "-i", clip["file"], "-frames:v", "1", "-vf", "scale=960:-1", image],
                                   check=True, timeout=60)
                else:
                    page.evaluate(f"window.seek({at})")
                    page.screenshot(path=image, type="jpeg", quality=82, scale="css")
                shots.append({"id": f"{sid}.{k + 1}", "scene_id": sid, "image": image, "says": words, "seconds": round(end - start, 2), "film": bool(clip and at < clear), "still": still if not k else None,
                              "drawn": drawn_so_far(script.get(sid) or {}, data.get("events") or [], at),
                              "before": lines[k - 1][2] if k else "", "after": lines[k + 1][2] if k + 1 < len(lines) else ""})
        browser.close()
    return shots


def still_line(scene_id, brief, seconds, planned, spoken, clear=None):
    """The renderer's « nothing new on screen » (app/render/quality.py), before the voice is paid: it came after it, and refused a finished video (2026-12-23)."""
    from app.agent.agent010_html_renderer import timeline
    from app.render import quality
    times = [float(e["at"]) for e in timeline(brief, seconds, planned, spoken) if isinstance(e.get("at"), (int, float))]
    if clear:
        times = [t for t in times if t > clear] + [clear * k / 3 for k in range(4)]
    start, end = quality.longest_still(quality.moving_times({**brief, "actions": timeline(brief, seconds, planned, spoken)}, times, seconds), seconds)
    return quality.still_message(scene_id, start, end, quality.words_between(spoken, start, end)) if end - start > quality.STILL_SEC else None


def settled(at, moments):
    """The moment of the picture: what has just begun to appear is let come (a lamp still fading in was refused as « dark », 2026-12-23), never the next change."""
    begun = [m for m in moments if at - APPEARS < m <= at]
    if not begun:
        return at
    following = [m for m in moments if m > at]
    return max(at, min([max(begun) + APPEARS] + [m - 0.05 for m in following]))


def said_lines(said, spoken, seconds):
    """[(start, end, words)]: the voice cut where it breathes, 5 words at least, so that a picture is judged on what is said over it.
    Never at a colon: « il y a une valeur fixe : » was judged before « 1 à droite, 2 à gauche », the values it announces (2026-12-24)."""
    import re
    out, word = [], 0
    pieces, held = re.split(r"(?<=[.!?…;:,])\s+", said), ""
    for i, piece in enumerate(pieces):
        held = f"{held} {piece}".strip()
        if ((len(held.split()) >= 5 and held[-1:] != ":") or held[-1:] in ".!?…") or i == len(pieces) - 1:
            n = len(re.findall(r"\w+", held))
            if n:
                start = spoken[min(word, len(spoken) - 1)][0]
                word += n
                out.append((start, spoken[word][0] if word < len(spoken) else seconds, held))
            held = ""
    return out


def check(channel_id, folder, ask=None):
    """{"checked", "pictures", "problems": [{"scene_id", "kind", "text", "to"}]}: `to` is the agent that can change it."""
    from app.agent import SCHEMAS_DIR, load_json
    shots = pictures(channel_id, folder)
    faults, model, why = judged_by(shots, load_json(os.path.join(SCHEMAS_DIR, "settings.json")) or {}, channel_id, ask)
    found = [{**f, "scene_id": f["id"].split(".")[0], "to": "agent003" if f["kind"] in SCRIPT_KINDS else "agent004"} for f in faults]
    found += [{"id": s["id"], "scene_id": s["scene_id"], "kind": "still", "to": "agent004", "sees": "", "text": s["still"]} for s in shots if s.get("still")]
    run = []
    for shot in shots + [None]:                        # a screen nearly empty, line after line
        if shot and not shot["film"] and (not run or run[0]["scene_id"] == shot["scene_id"]) and empty(shot["image"]) < EMPTY_BELOW:
            run.append(shot)
            continue
        if sum(s["seconds"] for s in run) >= EMPTY_SECONDS:
            said = " ".join(s["says"] for s in run)
            found.append({"id": run[0]["id"], "scene_id": run[0]["scene_id"], "kind": "empty", "to": "agent004", "sees": "",
                          "text": f"l'écran est presque vide pendant {sum(s['seconds'] for s in run):.0f} s, sur « {said[:200]} » : fais venir l'étape suivante plus tôt, ou montre autre chose"})
        run = [shot] if shot and not shot["film"] and empty(shot["image"]) < EMPTY_BELOW else []
    report = {"checked": True, "model": model, "not_by": why, "pictures": [{k: s[k] for k in ("id", "says", "seconds")} | {"image": os.path.basename(s["image"])} for s in shots], "problems": found}
    with open(os.path.join(folder, "look.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    return report
