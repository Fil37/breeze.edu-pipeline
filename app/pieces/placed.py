"""
A ready drawing is put on screen by the program, never drawn again by a model.

The income tax run of 2026-12-24: every scene had its ready drawing, and the storyboard's model was still given the whole catalogue (360,000 tokens,
1.17 $ of the 1.64 $): it swapped one drawing for another, added formulas over two of them and put the steps on the wrong words; stopped at the ceiling,
no video. The drawing and its values are the script's; what is left to choose is the word each step comes on, and a title: one short question for all
the scenes, checked here word for word.

  steps_of(scene)              [what step 1 puts on screen, step 2...]; None: not a ready drawing, the storyboard's model draws it
  place(scenes, ask, notes)    {scene_id: its brief}, for the ready ones; ValueError when the answer does not hold twice
"""

import json
import re

EARLY_WORDS = 3                # words a step may come before the number it writes
LEAD = 0.15                    # seconds a step comes before its first word
STEP_WORDS_MAX = 24            # words said on one step: about 8 s, after that the viewer waits (app/render/quality.py STILL_SEC)

POURS = re.compile(r"(?:vers(?:e|ent|ons|ez)|continue\w*|coul(?:e|ent)|rempli(?:t|ssent)|entr(?:e|ent)|débord(?:e|ent)|tomb(?:e|ent))\b", re.I)

PROMPT = """You place the steps of ready drawings on the voice of a short educational video. The drawings are made: you change nothing in them.
For each scene: the voice's text, and its steps in order with what each one puts on screen (the texts it writes; "what" says how the drawing works).
For each step, give the words of the voice at which it must appear: 2 to 6 consecutive words COPIED EXACTLY from the text, where the voice STARTS saying
what this step shows (an action: on its verb; an amount: when the sentence about it starts, not after it). Never earlier: nothing is shown before it is said.
A sentence that announces the movement (« l'argent continue de couler », « on verse la suite ») STARTS that step: its words, not the next sentence's.
Step 1 is on the first words. The steps go in order, each on words that come after the ones of the step before, and the voice never goes on for more than
8 seconds (20 words) without a step when one is left to show: then the step comes at the first words that speak of it.
"title": 2 to 6 words in French, what this scene shows, no figure that the scene has not said.
{notes}Scenes:
{scenes}
Answer with JSON only: {{"scenes": [{{"scene_id": "1", "title": "...", "steps": ["words of step 1", "words of step 2"]}}]}}"""


def texts_of(layer):
    out = []
    for item in layer.get("items") or []:
        if item.get("parts"):
            out.append("".join(str(p[0]) for p in item["parts"]))
        elif item.get("s"):
            out.append(str(item["s"]))
    return " | ".join(dict.fromkeys(out)).replace("\u202f", " ").replace("\xa0", " ") or "a drawing without text"


def steps_of(scene):
    from app.pieces import DRAWN, show
    name, state = show.shown(scene) or ("", {})
    if name == "TABLE":
        rows = state.get("rows")
        if not isinstance(rows, list) or not rows or not all(isinstance(r, list) for r in rows):
            return None
        return ["the table's head: " + " | ".join(map(str, state.get("columns") or []))] + ["the row: " + " | ".join(map(str, r)) for r in rows]
    if name not in DRAWN or DRAWN[name].problem(state):
        return None
    piece = DRAWN[name]
    drawn = piece.draw(state, *piece.size)
    if drawn.get("says"):                              # the piece tells its own steps (one of them writes nothing)
        return [s.replace("\u202f", " ").replace("\xa0", " ") for s in drawn["says"]]
    return [texts_of(layer) for layer in drawn["layers"]] or None


def cues(answer, scene, steps):
    """([index of each step's first word], None) or (None, why)."""
    from app.models.visual_brief_schema import find_cue, narration_words
    words, at, found = narration_words(scene["narration_text"]), 0, []
    given = answer.get("steps") if isinstance(answer, dict) else None
    tax = scene["show"].get("piece") == "TAX_BRACKETS"
    if not isinstance(given, list) or len(given) != len(steps):
        return None, f"scene {scene['scene_id']}: {len(steps)} steps, one passage of the voice for each"
    for n, text in enumerate(given, 1):
        where = 0 if n == 1 else find_cue(words, str(text), at)
        if where is None:
            return None, f"scene {scene['scene_id']}, step {n}: « {text} » is not in the voice after step {n - 1}'s words: copy 2 to 6 of its words, in order"
        if n == 2 and tax:                             # « On y verse 30 000 euros »: it pours on the verb, not at the sentence after
            pours = [i for i, w in enumerate(words) if i and POURS.match(scene["narration_text"][w[0]:])]
            where = pours[0] if pours else min(where, 1) if (scene["show"].get("state") or {}).get("already") else where
        found.append(where)
        at = where + 1
    for n in range(1, len(found)):                     # a result never comes before it is said (the first tax video: the whole tax 8 s early)
        before = " ".join(steps[:n])                   # said twice: the time after the step before, if there is one (nothing moved for 8.6 s)
        said = first_said(words, steps[n], before, found[n - 1] + 1)
        said = first_said(words, steps[n], before) if said is None else said
        if said is not None and not tax:               # from the start of the clause that says it: held until « 5 fois », the magnifier came after « à travers
            said = clause(scene["narration_text"], words, said)          # la loupe, vous la voyez », and three revisions were paid for it (2026-12-25)
        found[n] = max(found[n - 1] + 1, said if said is not None and (said - found[n] > (EARLY_WORDS if tax else 0) or tax) else found[n])
    if tax and steps[-1].startswith("the whole tax") and first_said(words, steps[-1], "") is None:       # said in the next scene: written there
        found.pop()
    if found[-1] >= len(words):
        return None, f"scene {scene['scene_id']}: the voice ends before the drawing's last steps"
    return found, None


UNITS = {"cm": r"cm|centim", "mm": r"mm|millim", "fois": r"fois"}      # « cinq millimètres » is not « 5 cm » (the magnifier's run of 2026-12-25)
AMOUNT = re.compile(r"\d[\d \u202f\xa0]*(?:,\d+)?(?: ?(?:€|%|(?:cm|mm|fois)\b))?")


def clause(text, words, i):
    """Index of the first word of the clause that holds word i (after a . ! ? : or ;)."""
    while i and not re.search(r"[.!?:;…]", text[words[i - 1][0]:words[i][0]]):
        i -= 1
    return i


def first_said(words, text, before, start=0):
    """Index of the first of this step's new numbers in the voice, in figures or in words (« mille neuf cent soixante-dix-huit euros »); None if not said."""
    from num2words import num2words
    from app.models.visual_brief_schema import narration_words
    plain = lambda s: {" ".join(m.replace("\u202f", " ").replace("\xa0", " ").split()) for m in AMOUNT.findall(s)}      # noqa: E731
    spoken, places = [w for _, w in words], []
    for number in plain(text) - plain(before):
        unit = next((u for u in UNITS if number.endswith(u)), None)
        number = number.removesuffix(unit).strip() if unit else number
        digits, _, decimals = re.sub(r"[ €%]", "", number).partition(",")
        if decimals:
            forms = [[digits, decimals]]
        else:
            forms = [[w for _, w in narration_words(number.strip(" €%"))], [digits], [w for _, w in narration_words(num2words(int(digits), lang="fr"))]]
        for form in forms:
            for i in range(start, len(spoken) - len(form) + 1):
                after = spoken[i + len(form):i + len(form) + 1]
                if unit and not (after and re.match(UNITS[unit], after[0])):
                    continue
                if spoken[i:i + len(form)] == form and not ("€" in number and after == ["pour"]) and not (after and after[0].isdigit() and len(after[0]) == 3):
                    places.append(i)
                    break
    return min(places, default=None)


def unsaid(scene):
    """Why this text cannot go with its drawing: a figure the drawing writes is never said, or None. The writer chose three distances and spoke of one
    (the magnifier's run of 2026-12-25): the steps had no words to come on, and the run stopped after the script. Only the drawings that tell their own
    steps ("says"): the others also write the graduations of their axes, that nobody reads aloud."""
    from app.models.visual_brief_schema import narration_words
    from app.pieces import DRAWN, show
    name, state = show.shown(scene) or ("", {})
    if name not in DRAWN or DRAWN[name].problem(state) or not DRAWN[name].draw(state, *DRAWN[name].size).get("says"):
        return None
    steps, words, missing, before = steps_of(scene), narration_words(str(scene.get("narration_text") or "")), [], ""
    for n, text in enumerate(steps):
        if name == "TAX_BRACKETS" and text.startswith("the whole tax"):           # said in the next scene, written there (cues)
            break
        for figure in dict.fromkeys(" ".join(m.replace("\u202f", " ").replace("\xa0", " ").split()) for m in AMOUNT.findall(text)):
            if first_said(words, figure, before) is None and first_said(words, figure, "") is None:
                missing.append(f"« {figure} » (step {n + 1})")
        before += " " + text
    if not missing:
        if name == "TAX_BRACKETS":
            return None
        places, before = [], ""                        # said, but not in the drawing's order: a figure is on screen long before its words
        for n, text in enumerate(steps):
            at = first_said(words, text, before, places[-1][0] if places else 0)
            if at is None and first_said(words, text, before) is not None:
                return (f"scene {scene.get('scene_id')}: {name}'s step {n + 1} ({text}) is told before step {places[-1][1]}: tell the steps in the drawing's order: "
                        + " / ".join(f"{k}. {t}" for k, t in enumerate(steps, 1)))
            places += [(at, n + 1)] if at is not None else []
            before += " " + text
        return None
    return (f"scene {scene.get('scene_id')}: {name} writes {', '.join(missing)}, the voice never says it: tell the drawing's steps in their order, one short sentence each, with "
            "its figures and their units: " + " / ".join(f"{n}. {t}" for n, t in enumerate(steps, 1)) + "; or choose values the voice does say")


def brief(scene, answer, found):
    from app.models.visual_brief_schema import SceneVisualBrief, narration_words
    from app.pieces import show
    from app.pieces.timing import cue_at
    name, state = show.shown(scene)
    text = scene["narration_text"]
    words, length, seconds = narration_words(text), max(len(text), 1), float(scene["duration_sec"] or 10)
    key = (lambda n: {"fill": n}) if name == "TABLE" else (lambda n: {"step": n + 1})      # a table: its head, then its rows
    actions = [{"at": 0.0 if not n else round(max(0.0, seconds * words[i][0] / length - LEAD), 2), "action": "set_state", "target": "drawing", "state": key(n), "cue": cue_at(words, i, text)}
               for n, i in enumerate(found)]
    title = str(answer.get("title") or "").strip()
    return SceneVisualBrief.model_validate({"scene_id": str(scene["scene_id"]), "text_overlay": {"title": title[:60] or None} if title else None, "connections": [],
                                            "entities": [{"id": "drawing", "type": name, "position": [0, 0, 0], "initial_state": state}], "actions": actions})


def place(scenes, ask, notes=""):
    ready = {str(s["scene_id"]): (s, steps) for s in scenes if (steps := steps_of(s))}
    if not ready:
        return {}
    from app.pieces import DRAWN, show
    listed = [{"scene_id": i, "voice": s["narration_text"], "what": DRAWN[show.shown(s)[0]].doc.split("initial_state")[0] if show.shown(s)[0] in DRAWN else "a table, row by row",
               "steps": {str(n): text for n, text in enumerate(steps, 1)}} for i, (s, steps) in ready.items()]
    prompt = PROMPT.format(scenes=json.dumps(listed, ensure_ascii=False, indent=0), notes=notes)
    problems = []
    for _ in range(3):
        answer = ask(prompt + ("\nYour answer had to be fixed: " + "; ".join(problems) if problems else ""))
        given = {str(a.get("scene_id")): a for a in (answer.get("scenes") if isinstance(answer, dict) else None) or [] if isinstance(a, dict)}
        out, problems = {}, []
        for i, (scene, steps) in ready.items():
            found, why = cues(given.get(i), scene, steps)
            if why:
                problems.append(why)
            else:
                out[i] = brief(scene, given[i], found)
        if not problems:
            return out
    raise ValueError("the steps of the drawings could not be put on the voice: " + "; ".join(problems)[:500])


def told(scene, storyboard_scene):
    """A placed scene as the reviewer reads it: at which words each step comes, and what THIS drawing then writes. Given the steps' numbers and the piece's
    general notice, it counted one tank too many and refused a right scene (the trial of 2026-12-24)."""
    actions = [a for a in storyboard_scene["visual_brief"]["actions"] if a.get("action") == "set_state" and ({"step", "fill"} & set(a.get("state") or {}))]
    steps = steps_of(scene) or []
    return {"scene_id": str(scene.get("scene_id")), "title": (storyboard_scene["visual_brief"].get("text_overlay") or {}).get("title"),
            "ready drawing (right by construction, no patch but its title; something wrong in its values or its choice: reject_to agent003)": (scene.get("show") or {}).get("piece"),
            "what appears": [{"on the words": a.get("cue"), "at": a.get("at"), "appears": text} for a, text in zip(actions, steps)]}


def repeated_table(scenes):
    """A table that writes again the amounts a drawing has just worked out: small, still, and one more place to be wrong (the tax trials, 2026-12-24)."""
    amount = lambda text: {re.sub(r"\D", "", m) for m in re.findall(r"\d[\d ]*\d", str(text).replace("\u202f", " ").replace("\xa0", " "))}      # noqa: E731
    from app.pieces import show
    seen, found = set(), []
    for scene in scenes:
        if (show.shown(scene) or ("",))[0] == "TABLE":
            mine = set().union(*[amount(c) for row in (show.shown(scene)[1].get("rows") or []) if isinstance(row, list) for c in row] or [set()])
            if len(mine) >= 3 and len(mine & seen) >= 0.6 * len(mine):
                found.append(f"scene {scene.get('scene_id')}: this TABLE writes again the amounts the drawings have just shown: SUMMARY_FLOW instead (2 to 4 \"symbol\" with the "
                             "amounts that matter, and the idea as its sentence), or something new")
        else:
            seen |= set().union(*[amount(t) for t in steps_of(scene) or []] or [set()])
    return found


def too_long(scene):
    """The voice goes on after the drawing has shown everything: told to the script, before anything is drawn. None when it fits."""
    steps, said = steps_of(scene), len(str(scene.get("narration_text") or "").split())
    if steps and said > STEP_WORDS_MAX * len(steps):
        return (f"scene {scene.get('scene_id')}: {said} words on a drawing of {len(steps)} step(s): the screen would stay still; {STEP_WORDS_MAX * len(steps)} words at most, "
                "or values with more steps to show, or join it with the scene that shows the rest")
    return None
