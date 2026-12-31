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
import sys

from app.short_text import shortened

TOLD_WORDS_MAX = 20            # words said on one step: 8 s of the estimated voice (app/render/look.py), after that the picture is refused as still
HELD_WORDS_MAX = 8             # words an action may wait for its figure (« le câble casse... il affiche zéro »: the lift fell three sentences late, 2026-12-25)
EARLY_WORDS = 3                # words a step may come before the number it writes
LEAD = 0.15                    # seconds a step comes before its first word
STEP_WORDS_MAX = 24            # words said on one step: about 8 s, after that the viewer waits (app/render/quality.py STILL_SEC)

POURS = re.compile(r"(?:vers(?:e|ent|ons|ez)|continue\w*|coul(?:e|ent)|rempli(?:t|ssent)|entr(?:e|ent)|débord(?:e|ent)|tomb(?:e|ent))\b", re.I)

PROMPT = """You place the steps of ready drawings on the voice of a short educational video. The drawings are made: you change nothing in them.
For each scene: the voice's text, and its steps in order with what each one puts on screen (the texts it writes; "what" says how the drawing works).
For each step, give the words of the voice at which it must appear: 2 to 6 consecutive words COPIED EXACTLY from the text, where the voice STARTS saying
what this step shows (an action: on its verb; an amount: when the sentence about it starts, not after it). Never earlier: nothing is shown before it is said.
A sentence that announces the movement (« l'argent continue de couler », « on verse la suite ») STARTS that step: its words, not the next sentence's.
Step 1 is on the first words. When step 1 is « already there », step 2 may be on the first words too: what is new comes as soon as the voice speaks of it. The steps go in order, each on words that come after the ones of the step before, and the voice never goes on for more than
8 seconds (20 words) without a step when one is left to show: then the step comes at the first words that speak of it.
"title": 2 to 6 words in French, what this scene shows, no figure that the scene has not said.
{notes}Scenes:
{scenes}
Answer with JSON only: {{"scenes": [{{"scene_id": "1", "title": "...", "steps": ["words of step 1", "words of step 2"]}}]}}"""


THERE = "already there, seen in an earlier scene: "


def mark_seen(scenes):
    """show["seen"]: how many first steps of a drawing an earlier scene already played. They are there from the first word, and the voice does not tell them again (2026-12-25:
    a capacitor added to the bumps of the scene before had the voice say the bumps again, scene after scene, and the reviewer refuse it). In place, and returned."""
    before = {}
    for scene in scenes:
        show, steps = scene.get("show"), steps_of(scene) if isinstance(scene.get("show"), dict) else None
        if not steps:
            continue
        show.pop("seen", None)
        name = f"{str(show.get('piece')).strip().upper()} {(show.get('state') or {}).get('gate', '')}".strip()      # side by side, then one after the other: another circuit, never « already there »
        same = max((next((k for k, (a, b) in enumerate(zip(steps, old)) if a != b), min(len(steps), len(old))) for old in before.get(name, [])), default=0)
        if name not in ("TAX_BRACKETS", "TABLE") and 1 <= same < len(steps):
            show["seen"] = same
        before.setdefault(name, []).append(steps)
    return scenes


def due(scene):
    """The steps the voice has to tell: those already seen are joined in the first one."""
    steps, seen = steps_of(scene), (scene.get("show") or {}).get("seen") if isinstance(scene.get("show"), dict) else None
    if not steps or not isinstance(seen, int) or not 1 <= seen < len(steps):
        return steps
    return [THERE + " / ".join(steps[:seen])] + steps[seen:]


def of_the_script(scenes, ids):
    """Whether one of these scenes shows a ready drawing: chosen with its values by the script and put on screen by the program, the storyboard alone draws the very same one
    again (4 revisions of 19 paid for nothing on 2026-12-27; only the pieces whose steps follow the words were sent to the writer)."""
    from app.pieces import timing
    return any(timing.words_decide((s.get("show") or {}).get("piece")) or steps_of(s) for s in scenes if str(s.get("scene_id")) in ids)


def alive(scene):
    """Whether something on this drawing keeps moving by itself once drawn (a lamp that flickers): the screen is not still."""
    from app.pieces import DRAWN, show
    name, state = show.shown(scene) or ("", {})
    return name in DRAWN and not DRAWN[name].problem(state) and any(i.get("loop") for layer in DRAWN[name].draw(state, *DRAWN[name].size)["layers"] for i in layer["items"])


def texts_of(layer, scale=True):
    """scale: the grey texts too (an axis's numbers, a case's place)."""
    out = []
    for item in layer.get("items") or []:
        if not scale and item.get("c") == "var(--muted)":
            continue
        if item.get("parts"):
            out.append("".join(str(p[0]) for p in item["parts"]))
        elif item.get("s"):
            out.append(str(item["s"]))
    return " | ".join(dict.fromkeys(out)).replace("\u202f", " ").replace("\xa0", " ") or "a drawing without text"


def greys_of(layer):
    """The grey texts of a layer (a unit, a constant, an axis's numbers), without what is also written in colour."""
    colour = texts_of(layer, scale=False).split(" | ")
    return " | ".join(t for t in texts_of(layer).split(" | ") if t not in colour and t != "a drawing without text")


def steps_of(scene):
    from app.pieces import DRAWN, general, show
    name, state = show.shown(scene) or ("", {})
    if name == "TABLE":
        rows = state.get("rows")
        if not isinstance(rows, list) or not rows or not all(isinstance(r, list) for r in rows):
            return None
        return ["the table's head: " + " | ".join(map(str, state.get("columns") or []))] + ["the row: " + " | ".join(map(str, r)) for r in rows]
    if name in general.STEPS:
        return [text for text, _ in general.steps(name, state)] or None
    if name not in DRAWN or DRAWN[name].problem(state):
        return None
    piece = DRAWN[name]
    drawn = piece.draw(state, *piece.size)
    if drawn.get("says"):                              # the piece tells its own steps (one of them writes nothing)
        return [s.replace("\u202f", " ").replace("\xa0", " ") for s in drawn["says"]]
    texts, described = [texts_of(layer) for layer in drawn["layers"]], {}
    for first, last, text in re.findall(r"(?:^|[:,;] )(\d+)(?: (?:to|and) (\d+))? (?!first n)([^;]*?)(?=, \d+ (?!%)|, then|, last|;|$)", piece.doc.split("initial_state")[0]):
        described.update({n: "" if n in described else text for n in range(int(first), int(last or first) + 1)})      # numbered twice: a piece with several kinds, whose is it?
    return [(f"{described[n]} (drawn, no text on it)" if described.get(n) else "the drawing goes on, no new text") if t == "a drawing without text" else t for n, t in enumerate(texts, 1)] or None      # « a drawing without text »: the reviewer refused what the voice said of it


def notice(name, state):
    """What the steps of a drawing LOOK like, for the plan and the writer. 53 drawings of 77 only listed the words written on each step (« 5 V 10 Ω »): the voice guessed the rest, and named
    what was not there (audit of 2026-12-26). "" for a piece that tells its own steps. Never for the reviewer: beside the exact steps, it counted one too many (told())."""
    from app.pieces import DRAWN, show
    if name in DRAWN:
        return "" if DRAWN[name].problem(state) or DRAWN[name].draw(state, *DRAWN[name].size).get("says") else (short if len(short := DRAWN[name].doc.split("initial_state")[0].split("}", 1)[-1].strip(" ;:")) > 40 else DRAWN[name].doc)
    return next((str(t[name]) for t in show.INSTRUMENTS.values() if name in t), show.WHAT.get(name) or "")


def listed(steps):
    """The steps as the writer reads and numbers them: 0 is what an earlier scene already showed, 1 is what is new."""
    return " / ".join(f"{n}. {t}" for n, t in enumerate(steps, 0 if steps and steps[0].startswith(THERE) else 1))


def figure_of(value):
    """880000.0 -> « 880 000 »."""
    return f"{value:,.0f}".replace(",", " ") if value >= 10 else f"{value:g}".replace(".", ",")


def join_told(scene):
    """scene["told"]: the voice cut by the writer, [{"step": 1, "say": "..."}]: which step of its drawing is on screen while it says this. The text IS these passages, so a step
    starts exactly on its own words (2026-12-25: written in one block, then a second model guessed where each step came: « le câble casse », and the lift fell five seconds later;
    6 trials of 8 stopped there). Several passages may speak of one step: « one passage a step » was refused again and again, a question or a remark being one more."""
    told, out = scene.get("told"), []
    for n, t in enumerate(told if isinstance(told, list) else [], 1):
        say, step = (t.get("say"), t.get("step")) if isinstance(t, dict) else (t, n)
        if isinstance(say, str) and re.search(r"\w", say):
            say = re.sub(r"\s*(?:\.\.\.|…)\s*(?=(?:\.\.\.|…|$))|^\s*(?:\.\.\.|…)\s*", " ", say).strip()      # a sentence cut over two steps: « l'intérieur... », « ...et les 64 »
            step = step if isinstance(step, int) and not isinstance(step, bool) and step >= 0 else out[-1]["step"] if out else 1
            out.append({"step": max(step, out[-1]["step"]) if out else step, "say": " ".join(say.split())})
    for one, after in zip(out, out[1:]):                   # « ... vides. Quand l'» / « ordre 1 s'exécute »: the picture changed inside a word, and the voice said « Quand l' ... ordre » (2026-12-27)
        cut = re.search(r"(?:(?<=[.!?…:;])\s+[^.!?…:;]*|\s\S*|^\S*)['’]$", one["say"])
        if cut and re.search(r"\w", one["say"][:cut.start()]):
            one["say"], after["say"] = one["say"][:cut.start()].strip(), cut[0].strip() + after["say"]
    seen, steps = (scene.get("show") or {}).get("seen") if isinstance(scene.get("show"), dict) else None, due(scene) if out else None
    if isinstance(seen, int) and steps and steps[0].startswith(THERE) and max(t["step"] for t in out) >= len(steps) and all(t["step"] == 0 or t["step"] > seen for t in out):
        out = [{**t, "step": max(0, t["step"] - seen)} for t in out]      # numbered as in the whole drawing (2, 3) and not from what is new (1, 2): « nothing is said on step 1 » asked four times for nothing, and the race left late (trial « orage », 2026-12-27)
    if out:
        scene["told"], scene["narration_text"] = out, " ".join(t["say"] for t in out)
    else:
        scene.pop("told", None)
    return scene


SPOKEN = {"WEIGHTLESS": [(r"câble (?:se |s'est |est |a )?(?:romp|cass|coup|lâch)|\btombent ensemble", "the cable is cut")]}      # what only that step shows, said without a figure


SMALL = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10}
SAID_AS = {"€": "euro", "%": "pour", "°": "degré", "V": "volt", "A": "amp", "W": "watt", "Hz": "hertz", "h": "heure"}


RECALLS = re.compile(r"^(?:revenons|reprenons|retrouvons|rappel|souvenez|au départ|au repos|tout à l'heure|avant\b|jusqu'ici|en surface)", re.I)      # what an earlier scene showed


def show_name(scene):
    from app.pieces import show
    return (show.shown(scene) or ("",))[0]


def passages(scene, count):
    """What is said on each of the `count` steps ("" for one that comes with the next), or None: not cut, or a text changed since."""
    told = scene.get("told")
    if not isinstance(told, list) or not told or " ".join(t["say"] for t in told).split() != str(scene.get("narration_text") or "").split():
        return None
    from app.models.visual_brief_schema import narration_words
    steps, out, last = due(scene) or [], [""] * count, 0

    def ahead_of(say, n):
        """It says a figure that only the step after n writes. « deux blocs » is not « 2 m en 2 s »: a small number in words counts with its unit only."""
        words = narration_words(say)
        at = first_said(words, steps[n + 1], " ".join(steps[:n + 1]))
        if at is None or words[at][1] not in SMALL:
            return at is not None
        after = words[at + 1][1] if at + 1 < len(words) else ""
        return any(after.startswith(SAID_AS.get(u, u.lower())) for u in re.findall(rf"(?<![\d,]){SMALL[words[at][1]]}\s*([^\W\d]+|[%€°])", steps[n + 1]))
    shift = 0 if steps and steps[0].startswith(THERE) else 1
    for t in told:
        n = max(last, min(max(t["step"] - shift, 0), count - 1))
        while n + 1 < count and len(steps) == count and ahead_of(t["say"], n):
            n += 1                             # it says a figure that only the next step writes: it speaks of that step, whatever its number (« un condensateur de 100 microfarads » on the step before)
        if n + 1 < count and len(steps) == count and show_name(scene) == "SUMMARY_FLOW":     # « la lampe reçoit… » said on the picture before the lamp
            said = {w[:5] for _, w in narration_words(t["say"]) if len(w) > 4}
            names = [{w[:5] for _, w in narration_words(s) if len(w) > 4} for s in steps[:-1]]
            ahead = [k for k in range(n + 1, len(names)) if said & (names[k] - set().union(*names[:k]))]
            n = ahead[0] if ahead and not said & names[n] else n
        for sign, step in SPOKEN.get(show_name(scene), []) if len(steps) == count else []:
            ahead = next((k for k in range(n + 1, count) if step in steps[k]), None)
            if ahead is not None and re.search(sign, t["say"], re.I) and "?" not in t["say"]:
                n = ahead                      # « le câble se rompt » said on the lift that still hangs
        out[n], last = f"{out[n]} {t['say']}".strip(), n
    if not shift and count > 1 and not out[0] and len(steps) == count:      # « Revenons à notre oreille, l'air des deux côtés... » said on the step where the water is in already: two revisions (trial « plongeur », 2026-12-27)
        said = re.split(r"(?<=[.!?])\s+", out[1])
        while len(said) > 1 and not ahead_of(said[0], 0) and (RECALLS.search(said[0]) or first_said(narration_words(said[0]), steps[0], "") is not None):
            out[0], said = f"{out[0]} {said[0]}".strip(), said[1:]
        out[1] = " ".join(said)
    for n in range(count):                     # steps left without a word before one that says several sentences: « Deux portes gardent 0. Un doigt force 1. » showed the 0 for one word
        bare = next((k for k in range(1 - shift, n) if not any(out[k:n])), n) if out[n] else n      # what an earlier scene showed needs no words: « le câble casse » is the fall at once
        said = re.split(r"(?<=[.!?])\s+", out[n])
        if bare < n and len(said) > n - bare and not (len(steps) == count and any(ahead_of(said[j], n - 1) for j in range(n - bare))):
            out[bare:n + 1] = said[:n - bare] + [" ".join(said[n - bare:])]
    return out


def retold(scene, text):
    """The passages found again in a text edited since (their first words, in order), or None: the editor moved them."""
    from app.models.visual_brief_schema import find_cue, narration_words
    told, words, cuts = scene.get("told") or [], narration_words(text), []
    for n, passage in enumerate(told):
        first = [w for _, w in narration_words(passage["say"])]
        where = 0 if not n else next((w for size in (4, 3, 2) if len(first) >= size and (w := find_cue(words, " ".join(first[:size]), cuts[-1] + 1)) is not None), None)
        if where is None:
            return None
        cuts.append(where)
    ends = [words[c][0] for c in cuts[1:]] + [len(text)]
    return [{**t, "say": text[words[c][0] if n else 0:end].strip()} for n, (t, c, end) in enumerate(zip(told, cuts, ends))] if told and words else None


def told_cues(scene, steps):
    """The index of each step's first word, from the writer's own passages; None when there are none."""
    from app.models.visual_brief_schema import narration_words
    said, total = passages(scene, len(steps)), len(narration_words(str(scene.get("narration_text") or "")))
    if not said or total < len(steps):
        return None
    found, at = [], 0
    for passage in said:
        found.append(max(at, found[-1] + 1) if found else 0)
        at += len(narration_words(passage))
    for n in range(len(found) - 1, -1, -1):              # steps nothing is said on, at the end: with the last words
        found[n] = min(found[n], total - (len(found) - n))
    return found


def cues(answer, scene, steps):
    """([index of each step's first word], None) or (None, why)."""
    from app.models.visual_brief_schema import find_cue, narration_words
    words, at, found = narration_words(scene["narration_text"]), 0, []
    given = answer.get("steps") if isinstance(answer, dict) else None
    if isinstance(given, dict):                        # {"1": "...", "2": "..."}: as the steps were given to it
        given = [given[k] for k in sorted(given, key=lambda k: int(re.sub(r"\D", "", str(k)) or 0))]
    given = [next((v for k, v in g.items() if k in ("words", "cue", "text") and isinstance(v, str)), "") if isinstance(g, dict) else g for g in given] if isinstance(given, list) else given
    tax = scene["show"].get("piece") == "TAX_BRACKETS"
    if not isinstance(given, list) or len(given) != len(steps):
        return None, f"scene {scene['scene_id']}: {len(steps)} steps, one passage of the voice for each"
    for n, text in enumerate(given, 1):
        where = 0 if n == 1 else find_cue(words, str(text), at)
        if where is None:                              # the words given are not the voice's: the figure this step writes, when it is said
            where = first_said(words, steps[n - 1], " ".join(steps[:n - 1]), at)
        if where is None:
            return None, f"scene {scene['scene_id']}, step {n}: « {text} » is not in the voice after step {n - 1}'s words: copy 2 to 6 of its words, in order"
        if n == 2 and tax:                             # « On y verse 30 000 euros »: it pours on the verb, not at the sentence after
            pours = [i for i, w in enumerate(words) if i and POURS.match(scene["narration_text"][w[0]:])]
            where = pours[0] if pours else min(where, 1) if (scene["show"].get("state") or {}).get("already") else where
        found.append(where)
        at = where + (0 if n == 1 and steps[0].startswith(THERE) else 1)      # « Le câble casse » opens the scene: what was there before leaves its first words free
    for n in range(1, len(found)):                     # a result never comes before it is said (the first tax video: the whole tax 8 s early)
        before = " ".join(steps[:n])                   # said twice: the time after the step before, if there is one (nothing moved for 8.6 s)
        said = first_said(words, steps[n], before, found[n - 1] + 1)
        said = first_said(words, steps[n], before) if said is None else said
        if said is not None and not tax:               # from the start of the clause that says it: held until « 5 fois », the magnifier came after « à travers
            said = clause(scene["narration_text"], words, said)          # la loupe, vous la voyez », and three revisions were paid for it (2026-12-25)
        if said is not None and not tax and found[n - 1] < found[n] < said - HELD_WORDS_MAX and re.search(r":", steps[n]):      # the step tells an action, then its figure
            said = found[n]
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
            words_of = lambda n: [w for _, w in narration_words(num2words(int(n), lang="fr"))]      # noqa: E731
            after_comma = ["zéro"] * (len(decimals) - len(decimals.lstrip("0"))) + (words_of(decimals) if decimals.strip("0") else [])
            forms = [[digits, decimals], [digits, "virgule", decimals], words_of(digits) + ["virgule"] + after_comma]      # « sept virgule quatre-vingt-cinq » (the steel block, asked again nine times, 2026-12-25)
            forms.append(words_of(digits) + ["virgule"] + [w for d in decimals for w in words_of(d)])      # « sept virgule huit cinq »
            if re.search(re.escape(number) + r"\s(milliard|million)", text):                 # « neuf milliards de milliards » for 9,2: rounded aloud
                forms += [[n, *many] for n in (digits, *words_of(digits)[:1]) for many in (["milliards"], ["millions"])]
        else:
            forms = [[w for _, w in narration_words(number.strip(" €%"))], [digits], [w for _, w in narration_words(num2words(int(digits), lang="fr"))]] + ([["une"]] if digits == "1" else [])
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
    steps, words, missing, before = due(scene), narration_words(str(scene.get("narration_text") or "")), [], ""
    base = 0 if steps and steps[0].startswith(THERE) else 1
    for n, text in enumerate(steps):
        if name == "TAX_BRACKETS" and text.startswith("the whole tax"):           # said in the next scene, written there (cues)
            break
        if text.startswith(THERE):
            before += " " + text
            continue
        for figure in dict.fromkeys(" ".join(m.replace("\u202f", " ").replace("\xa0", " ").split()) for m in AMOUNT.findall(text)):
            if AMOUNT.findall(before) and figure in [" ".join(m.replace("\u202f", " ").replace("\xa0", " ").split()) for m in AMOUNT.findall(before)]:
                continue                       # on screen since an earlier step, said then
            if first_said(words, figure, before) is None and first_said(words, figure, "") is None:
                missing.append(f"« {figure} » (step {n + base})")
        before += " " + text
    if not missing:
        if name == "TAX_BRACKETS":
            return None
        places, before = [], ""                        # said, but not in the drawing's order: a figure is on screen long before its words
        for n, text in enumerate(steps):
            if text.startswith(THERE):
                before += " " + text
                continue
            at = first_said(words, text, before, places[-1][0] if places else 0)
            if at is None and first_said(words, text, before) is not None:
                return (f"scene {scene.get('scene_id')}: {name}'s step {n + base} ({text}) is told before step {places[-1][1]}: tell the steps in the drawing's order: "
                        + listed(steps))
            places += [(at, n + base)] if at is not None else []
            before += " " + text
        return None
    return (f"scene {scene.get('scene_id')}: {name} writes {', '.join(missing)}, the voice never says it: tell the drawing's steps in their order, one short sentence each, with "
            "its figures and their units: " + listed(steps) + "; or choose values the voice does say")


def brief(scene, answer, found, steps=()):
    from app.models.visual_brief_schema import SceneVisualBrief, narration_words
    from app.pieces import general, show
    from app.pieces.timing import cue_at
    name, state = show.shown(scene)
    text = scene["narration_text"]
    words, length, seconds = narration_words(text), max(len(text), 1), float(scene["duration_sec"] or 10)
    key = (lambda n: {"fill": n}) if name == "TABLE" else (lambda n: {"step": n + 1})      # a table: its head, then its rows
    plays = [event for _, event in general.steps(name, state)] if name in general.STEPS else None
    first = (scene.get("show") or {}).get("seen")
    if isinstance(first, int):
        key = lambda n: {"step": n + first}      # noqa: E731
    if plays:                                          # {"go": true}, {"strobe": true}...: each its own word
        shift = first - 1 if isinstance(first, int) else 0
        key = lambda n: plays[n + shift] if n or not shift else {k: v for p in plays[:shift + 1] for k, v in p.items()}      # noqa: E731
    actions = [{"at": 0.0 if not n else round(max(0.0, seconds * words[i][0] / length - LEAD), 2), "action": "set_state", "target": "drawing", "state": key(n), "cue": cue_at(words, i, text)}
               for n, i in enumerate(found)]
    title = str(answer.get("title") or "").strip()
    numbers = lambda t: [n.replace(" ", "") for n in re.findall(r"\d[\d ]*(?:,\d+)?", t.replace("\u202f", " "))]      # noqa: E731  whole numbers: « 0 » is not in « 70 »
    ahead = [n.replace(" ", "") for n in numbers(title)]      # « 1000 µF » in the title, « 1 000 » on the drawing
    if len(ahead) == 1 and steps and ahead[0] not in numbers(steps[0]) and any(ahead[0] in numbers(s) for s in steps[1:]):      # « Condensateur de 1000 µF » over the one of 100 µF, drawn first
        short = re.sub(r"\s*(?:\b(?:de|à|d'|sur)\s+)?\d[\d ]*(?:,\d+)?\s*(?:[€%°Ω]|µF|\b(?:V|mA|kg|km/s|km|m|s|euros?|ans?)\b)?", "", title).strip(" :,")
        title = short if len(short) > 5 else title
    return SceneVisualBrief.model_validate({"scene_id": str(scene["scene_id"]), "text_overlay": {"title": shortened(title, 60) or None} if title else None, "connections": [],
                                            "entities": [{"id": "drawing", "type": name, "position": [0, 0, 0], "initial_state": general.bare(state) if name in general.STEPS else state}], "actions": actions})


def place(scenes, ask, notes=""):
    ready = {str(s["scene_id"]): (s, steps) for s in scenes if (steps := due(s))}
    if not ready:
        return {}
    from app.pieces import DRAWN, show
    listed = [{"scene_id": i, "voice": s["narration_text"], "what": DRAWN[show.shown(s)[0]].doc.split("initial_state")[0] if show.shown(s)[0] in DRAWN else "a table, row by row",
               "steps": {str(n): text for n, text in enumerate(steps, 1)}} for i, (s, steps) in ready.items()]
    prompt = PROMPT.format(scenes=json.dumps(listed, ensure_ascii=False, indent=0), notes=notes)
    problems, answer = [], None
    for _ in range(3):
        answer = ask(prompt + (f"\nYour answer:\n{json.dumps(answer, ensure_ascii=False)}\nIt had to be fixed: " + "; ".join(problems) if problems else ""))
        given = {str(a.get("scene_id")): a for a in (answer.get("scenes") if isinstance(answer, dict) else None) or [] if isinstance(a, dict)}
        out, problems = {}, []
        for i, (scene, steps) in ready.items():
            found = told_cues(scene, steps)
            found, why = (found, None) if found else cues(given.get(i), scene, steps)
            if why:
                problems.append(why)
            else:
                out[i] = brief(scene, given.get(i) or {}, found, steps)
        if not problems:
            return out
    for i, (scene, steps) in ready.items():            # three answers that do not hold: the program places them itself, on the sentences
        if i not in out:
            out[i] = brief(scene, given.get(i) or {}, by_sentence(scene, steps), steps)
            print(f"--- placed: scene {i}: its steps put on the sentences by the program ({'; '.join(problems)[:200]})", file=sys.stderr, flush=True)
    return out


TITLES = """The scenes of a short French video have no title. For each: 2 to 6 words in French, what its picture shows, no figure, no colon followed by a definition, not one of the titles already there.
Already there: {others}
{scenes}
Answer with JSON only: {{"scenes": [{{"scene_id": "2", "title": "..."}}]}}"""


def titled(storyboard, scenes, ask):
    """A scene left without a title gets one (the spring of the siren's trial was alone on an unnamed page, 2026-12-25). In place."""
    title = lambda s: str((s["visual_brief"].get("text_overlay") or {}).get("title") or "").strip()      # noqa: E731
    from app.pieces.show import FLAT_MATRIX
    for scene in storyboard["scenes"]:                 # « La matrice inverse : M⁻¹ = (½  0 ; 0  1) »: a matrix is written in rows, on its drawing (2026-12-28)
        if FLAT_MATRIX.search(title(scene)):
            scene["visual_brief"]["text_overlay"]["title"] = FLAT_MATRIX.sub("", title(scene)).strip(" :,=") or None
    bare = [s for s in storyboard["scenes"] if not title(s)]
    if not bare:
        return
    voice = {str(s.get("scene_id")): s.get("narration_text") or "" for s in scenes}
    try:
        answer = ask(TITLES.format(others=" / ".join(title(s) for s in storyboard["scenes"] if title(s)) or "none",
                                   scenes="\n".join(f"scene {s['scene_id']}: {', '.join(str(e.get('type')) for e in s['visual_brief'].get('entities') or [])}; the voice: {voice.get(str(s['scene_id']), '')}" for s in bare)))
        given = {str(a["scene_id"]): str(a.get("title") or "").strip() for a in answer["scenes"]}
    except (RuntimeError, ValueError, TypeError, KeyError) as exc:
        print(f"--- placed: scenes without a title stay so: {str(exc)[:120]}", file=sys.stderr, flush=True)
        return
    for scene in bare:
        if given.get(str(scene["scene_id"])):
            brief = scene["visual_brief"]
            brief["text_overlay"] = {"subtitle": None, "clear_previous": True, "duration": None, **(brief.get("text_overlay") or {}), "title": shortened(given[str(scene["scene_id"])], 60)}


def by_sentence(scene, steps):
    """The word each step comes on, without a model: the figure it writes when it is said, else the next sentence or clause, shared evenly."""
    from app.models.visual_brief_schema import narration_words
    text = scene["narration_text"]
    words = narration_words(text)
    starts = [0] + [next((i for i, (at, _) in enumerate(words) if at >= m.end()), len(words)) for m in re.finditer(r"[.!?;:,…]\s+", text)]
    starts, found = sorted({s for s in starts if s < len(words)}), [0]
    for n in range(1, len(steps)):
        said = first_said(words, steps[n], " ".join(steps[:n]), found[-1] + 1)
        free, left = [s for s in starts if s > found[-1]], len(steps) - n
        at = clause(text, words, said) if said is not None else free[max(0, len(free) // left - 1)] if len(free) >= left else found[-1] + max(1, (len(words) - found[-1]) // (left + 1))
        found.append(min(max(found[-1] + 1, at), len(words) - 1))
    return found


def told(scene, storyboard_scene):
    """A placed scene as the reviewer reads it: at which words each step comes, and what THIS drawing then writes. Given the steps' numbers and the piece's
    general notice, it counted one tank too many and refused a right scene (the trial of 2026-12-24)."""
    from app.pieces import DRAWN, general, show
    actions = [a for a in storyboard_scene["visual_brief"]["actions"] if a.get("action") == "set_state" and ({"step", "fill"} & set(a.get("state") or {}) or (show.shown(scene) or ("",))[0] in general.STEPS)]
    steps = steps_of(scene) or []
    name, state = show.shown(scene) or ("", {})
    if name in DRAWN and DRAWN[name].draw(state, *DRAWN[name].size).get("says"):          # its steps are told, not listed: what is written too (a reviewer said the weights were missing)
        layers = DRAWN[name].draw(state, *DRAWN[name].size)["layers"]
        # the grey ones apart: left out, « ε₀ is missing from the equation » was sent back three times while it was there (Maxwell, 2026-12-28)
        written = [w + (f"; and in grey, beside it (a constant, a unit, a place, an axis): {g}" if (g := greys_of(layer)) else "") for layer in layers for w in [texts_of(layer, scale=False)]]      # « 2 | 4 | 3 | 8 »: the third case's number was read as a mistake
        if len(written) == len(steps):
            steps = [text if w == "a drawing without text" else f"{text} [written on screen: {w}]" for text, w in zip(steps, written)]
    seen = (scene.get("show") or {}).get("seen")
    if isinstance(seen, int) and 1 <= seen < len(steps):
        steps = [THERE + " / ".join(steps[:seen])] + steps[seen:]
    return {"scene_id": str(scene.get("scene_id")), "title": (storyboard_scene["visual_brief"].get("text_overlay") or {}).get("title"),
            "ready drawing (right by construction, no patch but its title; something wrong in its values or its choice: reject_to agent003)": (scene.get("show") or {}).get("piece"),
            "what appears": [{"on the words": a.get("cue"), "at": a.get("at"), "appears": text} for a, text in zip(actions, steps)]}


def new_amounts(state, others):
    """The figures of a closing picture that no other scene said nor drew: « 1 kg » after a video on 10 tonnes (2026-12-25)."""
    from app.pieces import figures, show
    numbers = lambda text: {float(re.sub(r"[ \u202f\xa0]", "", m).replace(",", ".")) for m in re.findall(r"\d[\d \u202f\xa0]*(?:,\d+)?", str(text))}      # noqa: E731

    def general(scene):
        """The figures of a drawing the engine draws from its state (POPULATION, TREE, TABLE...): « 10, that the video never showed » of ten dots just drawn (trial « test », 2026-12-26)."""
        name, given = show.shown(scene) or ("", {})
        walk = lambda v: [] if isinstance(v, bool) else [float(v)] if isinstance(v, (int, float)) else list(numbers(re.sub(r"#[0-9A-Fa-f]{6}", "", v))) if isinstance(v, str) else [n for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for n in walk(x)]      # noqa: E731
        groups = [g.get("count") for g in given.get("groups") or [] if isinstance(g, dict)] if name == "POPULATION" else []
        rest = [float(given["total"] - sum(groups))] if groups and all(isinstance(c, (int, float)) for c in [given.get("total"), *groups]) else []
        return walk(given) + rest
    seen = {n for s in others for n in [*numbers(s.get("narration_text")), *(v for v, _ in figures.said(s.get("narration_text"))), *(figures.drawn_numbers(s) or []), *general(s)]}
    symbols = [str(p.get("symbol") or "") for p in state.get("parts") or [] if isinstance(p, dict) and p.get("picture") == "symbol"]
    return [f"« {text} »" for text in symbols if any(not any(abs(n - v) <= 0.005 * abs(v) for v in seen) for n in numbers(text))]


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


COMING = re.compile(r"[^.!?…]*\bprochaine (?:vidéo|partie)\b.*$", re.I | re.S)


def before_next(text):
    """What is said without the announcement of the next video: the program writes that one on the screen (timing.announce), it belongs to no step and its figures to no drawing. Counted with the
    last step, « Prochaine vidéo : pourquoi dépasse-t-on 50 % … » was refused six times over, then sent back twice for a still screen (trials « anniversaire » and « ecran », 2026-12-26)."""
    return COMING.sub("", str(text or "")).strip()


TIGHTEN = """Shorten this passage of a French educational video, heard while one step of its drawing is on screen. At most {most} words, one or two short spoken sentences.
Keep every figure, its unit, the question if there is one, and the words « prochaine vidéo » if they are there; take out what repeats, comments or adds another idea. Same language, no new fact.
PASSAGE: {text}
Answer with JSON only: {{"say": "..."}}"""


def tightened(scene, ask):
    """The steps on which too much is said, shortened one by one (2026-12-25: the whole scene was asked again up to three times for it, and came back as
    long, « 41 words on step 3 », then the screen stayed still ten seconds). The scene itself when nothing could be."""
    from app.tts_manager import normalize_text_for_tts
    steps = due(scene)
    told = passages(scene, len(steps)) if steps and not alive(scene) else None
    size = lambda t: len(normalize_text_for_tts(before_next(t)).split())      # noqa: E731
    if not told or all(size(t) <= TOLD_WORDS_MAX for t in told):
        return scene
    shift, new, figures = 0 if steps[0].startswith(THERE) else 1, [], lambda t: sorted(re.findall(r"\d+(?:[.,]\d+)?", t))      # noqa: E731
    for n, text in enumerate(told):
        if size(text) > TOLD_WORDS_MAX:
            for _ in range(2):
                try:
                    say = str((ask(TIGHTEN.format(most=TOLD_WORDS_MAX - 3, text=text)) or {}).get("say") or "").strip()
                except (RuntimeError, ValueError):
                    break
                if say and size(say) < size(text) and set(figures(say)) == set(figures(text)) and ("?" in say) == ("?" in text) and ("prochaine" in say) == ("prochaine" in text):
                    text = say
                if size(text) <= TOLD_WORDS_MAX:
                    break
        if text:
            new.append({"step": n + shift, "say": text})
    return join_told({**scene, "told": new})


def untold(scene):
    """The steps the writer gave no passage: they come on somebody else's words. The eardrum bent while the voice still spoke of the water, and nobody said why it hurts
    (trial « plongeur », 2026-12-26). Only the drawings that tell their steps: the others also cut an axis or a graduation apart."""
    from app.pieces import DRAWN, general, show
    steps, told, (name, state) = due(scene) or [], scene.get("told"), show.shown(scene) or ("", {})
    if not isinstance(told, list) or not told or not steps or (name not in general.STEPS and (name not in DRAWN or DRAWN[name].problem(state) or not DRAWN[name].draw(state, *DRAWN[name].size).get("says"))):
        return None
    base = 0 if steps and steps[0].startswith(THERE) else 1
    left = [(n, t) for n, t in enumerate(steps, base) if n and n not in {p.get("step") for p in told if isinstance(p, dict)}]
    return (f"scene {scene.get('scene_id')}: nothing is said on step(s) " + "; ".join(f"{n} ({t})" for n, t in left) + ": one short passage in \"told\" for each step, in order") if left else None


def too_long(scene):
    """The voice goes on after the drawing has shown everything: told to the script, before anything is drawn. None when it fits."""
    steps, said = due(scene), len(before_next(scene.get("narration_text")).split())
    told = passages(scene, len(steps)) if steps else None
    if told:
        from app.tts_manager import normalize_text_for_tts
        long = [] if alive(scene) else [(n, len(normalize_text_for_tts(before_next(t)).split())) for n, t in enumerate(told, 0 if steps[0].startswith(THERE) else 1)]
        long = [(n, w) for n, w in long if w > TOLD_WORDS_MAX]
        return (f"scene {scene.get('scene_id')}: " + ", ".join(f"{w} words said on step {n}" for n, w in long) + f" of its drawing, nothing moving: {TOLD_WORDS_MAX} at most on one step (figures counted as they are said); "
                "say less, or move a sentence to the step it speaks of") if long else None
    if steps and said > STEP_WORDS_MAX * len(steps) * (2 if alive(scene) else 1):
        return (f"scene {scene.get('scene_id')}: {said} words on a drawing of {len(steps)} step(s): the screen would stay still; {STEP_WORDS_MAX * len(steps)} words at most, "
                "or values with more steps to show, or join it with the scene that shows the rest")
    return None
