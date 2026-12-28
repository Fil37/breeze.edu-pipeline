"""
Each step of a drawing on the word that says it (the user, 2026-12-23, part 2: « il y a un retard, l'image ne suit pas les paroles »).
The storyboard's model chose the words itself: « la case un » was said at 46.5 s and the case lit at 48.8 s, on « les autres restent
éteintes »; the total of the next scene came after its sentence. What a step shows is known here, so its word is found here.

  bit_steps(state, narration)   BIT_VALUES: (state with "worths" when the voice names them, the word of each step)
  on_the_words(brief, narration, duration)   the brief's steps moved onto their words; {} of what moved, for the log
"""

import re

ONES = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf".split()
TENS = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante"}
BEFORE_ONE = {"case", "lampe", "position", "bit", "plus", "et", "vaut", "valent", "égale", "font", "fait", "donne", "chiffre"}     # « un » the number, not « un bit », nor « passe à un » (its state)
TOTAL = re.compile(r"^(font|fait|faire|donne\w*|égal\w*|total|affiche\w*|obtient|obtenons|somme|forme\w*|écri[tv]\w*)$")
SWITCHED = re.compile(r"^(allum|passe|reste|activ)")          # « la case 4 passe à un », « la case 8 reste à zéro »: what each case does
THINGS = re.compile(r"^(lampe|case|bit|interrupteur|transistor|chiffre|position|nombre|état|fois|valeur|zéro)s?$")     # « deux lampes »: how many, not the case worth 2


def said(n):
    """The words of a number, as narration_words cuts them."""
    if n < 20:
        text = ONES[n]
    elif n < 70:
        ten, one = n // 10 * 10, n % 10
        text = TENS[ten] + (" et un" if one == 1 else f" {ONES[one]}" if one else "")
    elif n < 80:
        text = "soixante " + ("et onze" if n == 71 else ONES[n - 60])
    elif n < 100:
        text = "quatre vingt " + ONES[n - 80] if n > 80 else "quatre vingts"
    else:
        text = (f"{ONES[n // 100]} " if n >= 200 else "") + "cent" + (" " + " ".join(said(n % 100)) if n % 100 else "")
    return text.replace("-", " ").split()


def find(words, n, start):
    """Index of the number n from `start`, in digits or in letters, None if it is not said."""
    wanted = said(n)
    for i in range(max(0, start), len(words)):
        if words[i] == str(n):
            if n == 1 and i and words[i - 1] in ("à", "état", "l", "un", "bit"):        # « passe à 1 », « l'état 1 »
                continue
            return i
        if words[i:i + len(wanted)] == wanted and (n != 1 or (i and words[i - 1] in BEFORE_ONE)):
            if i + len(wanted) < len(words) and THINGS.match(words[i + len(wanted)]) and (i == 0 or words[i - 1] not in ("case", "lampe")):
                continue
            if n == 2 and i and words[i - 1] == "les":              # « toutes les deux à 0 »: both, not the case worth 2
                continue
            if len(wanted) == 1 and i + 1 < len(words) and words[i + 1] in ("cent", "vingt", "vingts", "cents"):
                continue
            return i
    return None


def bit_steps(state, narration):
    from app.models.visual_brief_schema import narration_words
    words = [w for _, w in narration_words(narration)]
    n, number = state.get("bits", 4), state["number"]
    worth = [2 ** (n - 1 - k) for k in range(n)]
    lit = [w for w in worth if number & w]
    # « la case 2 passe à 1 »: the case is named just before its verb, « allumez la case 2 »: after
    turned = next((i - (i > 0 and w.startswith("passe") and words[i - 1].isdigit()) for i, w in enumerate(words)
                   if SWITCHED.match(w) and all(find(words, x, i) is not None for x in lit)), None)
    state, listed = dict(state), []
    for side, order in (("left", worth), ("right", worth[::-1])):       # « huit, quatre, deux et un », or from the right
        at, found = 0, []
        for w in order:
            at = find(words, w, at)
            if at is None or (turned is not None and at >= turned):
                break
            found.append(at)
            at += 1
        if len(found) == n:
            state["worths"], listed = side, found
            break
    at, steps = turned if turned is not None else (listed[-1] + 1 if listed else 0), []
    for w in lit:
        i = find(words, w, at)
        steps.append(i)
        at = i + 1 if i is not None else at
    steps = before_the_sum(words, steps)
    total = next((i for i in range(at, len(words)) if TOTAL.match(words[i])), None)
    if total is None:
        total = find(words, number, at)
    return state, [0, *listed, *steps, total]


def before_the_sum(words, steps):
    """« les deux lampes passent à 1, l'une après l'autre. On additionne : 2 plus 1 » (part 2, 2026-12-24): the worths are only named by the sum, and
    the cases stayed at 0 for 8 s after the voice had lit them; three revisions of the drawing could not change it. They light on the last
    « passent » or « s'allument » said before the sum, one after the other."""
    if len(steps) < 2 or None in steps or any(words[i + 1:i + 2] != ["plus"] for i in steps[:-1]):
        return steps
    verb = next((i for i in range(steps[0] - 1, -1, -1) if re.match(r"(?:allum|passe)", words[i])), None)
    if verb is None or steps[0] - verb < 6:           # said just before the sum: the sum lights them
        return steps
    return [verb + k for k in range(len(steps))]   # all lit by the end of « passent à 1 », not in the next clause


def words_decide(piece):
    """The steps of this piece are placed here, from the narration: drawn again with the same words, it comes back the same."""
    return piece == "BIT_VALUES" or piece in STEP_WORDS


def bit_problem(state, narration):
    """What the script is asked: each case lit named once, from left to right, after its worth; the drawing plays nothing else."""
    below = re.search(r"(?:\bsous (?:chac|chaque|les? |la |elles?|ces|cette)|en[- ]dessous|au[- ]dessous)[^.!?]*", str(narration or ""), re.I)
    if below and re.search(r"valeur|vaut|valent|poids|nombre|chiffre", below[0], re.I):
        return f"« {below[0].strip()[:60]} »: the drawing writes what each case is worth ABOVE it: say « au-dessus de chaque case »"
    from app.models.visual_brief_schema import narration_words
    words, steps = [w for _, w in narration_words(narration)], bit_steps(state, narration)[1][1:-1]
    together = any(i is not None and re.match(r"(?:allum|passe)", words[i]) for i in steps)      # « les deux passent à 1, l'une après l'autre »: drawn neither way
    if None not in steps and not together:
        return None
    lit = [str(2 ** k) for k in range(state.get("bits", 4) - 1, -1, -1) if state["number"] >> k & 1]
    return (f"the drawing lights the cases {' then '.join(lit)}, each ONCE and it stays lit, then the total {state['number']}: say exactly that, in this order "
            f"(« allumez la case {', puis la case '.join(lit)} : ... {' plus '.join(lit)} font {state['number']} »); never one case alone, then another alone")


# STEP_WORDS (2026-12-23, the real part 1: « agrandissons ce composant » said at 13 s, the zoom at 20 s): the pieces whose steps show one named
# thing each. Only the command's voltage for the transistor: « le courant ne passe pas » is not a step.
STEP_WORDS = {
    "CHIP_ZOOM": {2: r"agrandi\w*|zoom\w*|microscope|loupe|révèl\w*|quadrillage|à l intérieur"},
    "HAIR_SCALE": {2: r"agrandi\w*|zoom\w*|transistors?", 3: r"(?:plus de )?(?:1 ?000|mille|milliers?)"},
    "TEXT_BITS": {2: r"numéro|nombre", 3: r"bits?|cases?|binaire"},
    "TRANSISTOR_SWITCH": {2: r"(?:0|zéro) v(?:olts?)?", 3: r"(?:5|cinq) v(?:olts?)?"},
}

# The other pieces, declared one by one: the model places their steps and app/render/look.py judges each sentence on its picture. Reading the words
# off what a step writes was tried on 58 real scenes and made them worse (an image 17 s too early, « deux mille ans » for « 2 termes »). A new
# piece is in one of the two lists, or the tests fail.
JUDGED = set("""MARKET TAX_BRACKETS BREAK_EVEN COMPOUND EXCHANGE POWER_CUT CODE_RUN GATE_SWITCHES BINARY_ADD CLOCK_RACE LED_RESISTOR LAMPS VOLTAGE_DIVIDER
RC_CHARGE PWM_LIGHT AMPLIFIER FIELD_LINES OPTICS GAS PV_CYCLE INTERFERENCE DOPPLER ATOM_SPECTRUM POLYGON COMPLEX_PLANE MATRIX VECTOR_FIELD SURFACE_3D
PRIME_BLOCKS DECLENSION CONJUGATION VOCAB_CARD PRIME_SIEVE ZETA_LINE CONVERGENCE PRIME_STAIRS MAGNITUDE_BARS
CANNON PUSH ENERGY_TRACK DEPTH_PRESSURE FLOAT HEAT_FLOW MAGNIFIER AMOUNT_SPLIT BASKET LOAN PERCENT_STEPS MEAN_MEDIAN LOAN_MONEY
ANGLE_SUM SQUARES_SUM DOUBLING CHANCE SMOOTHING RATE_CHAIN WEIGHTLESS TRANSISTOR_TAP PAIRS MONEY_PRINT SKY_LIGHT HIGH_ORBIT MEMORY_LOOP SOUND_STEPS THREE_DOORS EVAPORATION TIDE_PULL HIGH_LOW HEAT_PUMP EARDRUM LIGHT_LIMIT TWO_FIELDS RAINDROP PIXEL_MIX RECTIFIER
MAXWELL_RULES MATRIX_INVERSE FIELD_BOX FIELD_SOURCES MAGNET_COIL CAPACITOR_FIELD LIGHT_WAVE""".split())


def named_steps(name, state, narration):
    """{step: index of its word} for a piece of STEP_WORDS or the closing picture; {} when the voice does not say them in the drawn order."""
    from app.models.visual_brief_schema import narration_words
    words = [w for _, w in narration_words(narration)]
    if name == "SUMMARY_FLOW":
        wanted = {k: rf"{label_word(p)}\w*" for k, p in enumerate(state.get("parts") or [], 1) if label_word(p)}
    elif name == "TRANSISTOR_SWITCH" and state.get("by") == "hand":
        return {}
    elif name in STEP_WORDS:
        wanted = STEP_WORDS[name]
    else:
        return {}
    if name == "CHIP_ZOOM":                            # « qu'y a-t-il à l'intérieur ? » asks: the inside comes with the answer, not before
        k = 0
        for sentence in re.findall(r"[^.!?…]+[.!?…]*", str(narration)):
            n = len(narration_words(sentence))
            if sentence.rstrip().endswith("?"):
                words[k:k + n] = ["·"] * n
            k += n
    text, starts, at = " ".join(words), [], 0
    for w in words:
        starts.append(at)
        at += len(w) + 1
    out, after = {}, 0
    for step, pattern in sorted(wanted.items()):
        m = re.compile(rf"(?<!\S)(?:{pattern})(?!\S)").search(text, after)
        if not m:
            return {}
        out[step] = starts.index(m.start())
        after = m.end()
    if name == "TRANSISTOR_SWITCH" and out and out[3] - out[2] < 5:       # « entre 0 V et 5 V »: both named, neither shown
        return {}
    return out


def label_word(part):
    """The word of a closing part's label to look for in the voice (« microprocesseur »), without its plural; None for « 0 V ou 5 V »."""
    found = re.findall(r"[^\W\d_]{5,}", str((part or {}).get("label") or "").lower())
    return re.sub(r"[sx]$", "", max(found, key=len)) if found else None


def summary_problem_said(state, narration):
    """The closing picture's parts said in another order than they are drawn: « microprocesseur » was heard 3 s before it came."""
    text = str(narration or "").lower()
    named = [p for p in state.get("parts") or [] if label_word(p) and label_word(p) in text]
    if len(named) < 2 or named_steps("SUMMARY_FLOW", {"parts": named}, narration):
        return None
    return f"the closing picture draws {', then '.join(str(p['label']) for p in named)}: the voice names them in this order"


def cue_at(words, i, narration):
    """The words from i on, enough of them to be found there and nowhere before."""
    from app.models.visual_brief_schema import find_cue
    for size in range(3, 9):
        cue = " ".join(w for _, w in words[i:i + size])
        if find_cue(words, cue) == i or i + size >= len(words):
            return cue
    return cue


ANNOUNCED = re.compile(r"\b(?:dans la )?prochaine (?:vidéo|partie)\b[^.?!]*?(?:verrons|voit|verra|découvrirons|:)\s*:?\s*(?P<what>[^.?!]+?)\s*[.?!]*\s*$", re.I)

# « Mais quand une matrice a-t-elle un inverse ? Réponse dans la prochaine vidéo. »: the question first; it was not seen, and the end stood still 8.7 s, twice (2026-12-28)
ASKED_FIRST = re.compile(r"(?:^|(?<=[.?!…]))\s*(?:(?:mais|et|alors|or|donc)\b,?\s*)*(?P<what>[^.?!…]+\?)\s*[^.?!…]*\bprochaine (?:vidéo|partie)\b[^.?!…]*[.!…]*\s*$", re.I)


def closing(state, narration):
    """(what the next video is about, the word that announces it, the word its sentence starts on); None for what the voice does not give.
    The closing picture was whole after 4 s and nothing moved for 13 s more (part 2, 2026-12-23): its sentence waits for the last one said
    before the announcement, and the next question is written when it is said."""
    from app.models.visual_brief_schema import narration_words
    text = str(narration or "")
    m, words = ANNOUNCED.search(text) or ASKED_FIRST.search(text), narration_words(text)
    if not m or not words or len(m["what"]) > 80:
        return None, None, None
    index = lambda at: next((i for i, (k, _) in enumerate(words) if k >= at), len(words) - 1)      # noqa: E731
    before = text[:m.start()].rstrip()
    starts = [0] + [s.end() for s in re.finditer(r"[.!?…:]\s+", before)]
    what = m["what"].strip()
    what = what[0].upper() + what[1:]
    return what + (" ?" if not what.endswith("?") and re.match(r"(?:comment|pourquoi|qu|où|quand|combien|à quoi)", what, re.I) else ""), index(m.start()), index(starts[-1])


def close_on_the_words(entity, brief, words, narration, duration):
    """The closing picture's last two steps: its sentence, then the next video's question; in place, the same when done again."""
    state = entity.get("initial_state") or {}
    mine = lambda a: a.get("action") == "set_state" and a.get("target") == entity["id"]      # noqa: E731
    step_of = lambda a: (a.get("state") or {}).get("step") if mine(a) else None               # noqa: E731
    parts, length = len(state.get("parts") or []), max(len(str(narration or "")), 1)
    what, announced, sentence = closing(state, narration)
    if what is None or not parts:
        return []
    last = parts + bool(state.get("sentence"))
    at = lambda i: round(float(duration) * words[i][0] / length, 2) if duration else None      # noqa: E731
    drawn = [a for a in brief["actions"] if isinstance(step_of(a), int) and step_of(a) <= parts]
    if state.get("sentence"):
        found = [a for a in brief["actions"] if step_of(a) == last]
        shown = max((a.get("at") or 0 for a in drawn), default=0)
        if len(found) == 1 and duration:
            if at(sentence) <= shown and (found[0].get("at") or 0) > at(announced) - 1.5:      # one sentence only: half way to the announcement, never after it
                sentence = min(range(announced + 1), key=lambda i: abs(at(i) - (shown + at(announced)) / 2))
            if at(sentence) > shown:
                found[0].update(at=at(sentence), cue=cue_at(words, sentence, narration))
    entity["initial_state"] = {**state, "next": what}
    brief["actions"] = [a for a in brief["actions"] if step_of(a) != last + 1]
    brief["actions"].append({"at": at(announced) if duration else 9.0, "action": "set_state", "target": entity["id"], "state": {"step": last + 1}, "cue": cue_at(words, announced, narration)})
    return [f"{entity['id']}: the next video's question on « {words[announced][1]} »"]


def announce(brief, narration, duration):
    """The next video's question, written under the drawing on the word that announces it. Only SUMMARY_FLOW had it: any other last drawing stood still for 8 s while it was said (three
    revisions of six, 2026-12-26). In place, the same when done again."""
    from app.models.visual_brief_schema import narration_words
    coming = lambda a: a.get("action") == "set_state" and "next" in (a.get("state") or {})      # noqa: E731
    brief["actions"] = [a for a in brief["actions"] if not coming(a)]
    words = narration_words(narration)
    what, at, _ = closing({}, narration)
    if not what or not brief["entities"] or any(e["type"] == "SUMMARY_FLOW" for e in brief["entities"]):
        return []
    when = round(float(duration) * words[at][0] / max(len(str(narration or "")), 1), 2) if duration else 9.0
    brief["actions"].append({"at": when, "action": "set_state", "target": brief["entities"][0]["id"], "state": {"next": what}, "cue": cue_at(words, at, narration)})
    brief["actions"].sort(key=lambda a: a.get("at") or 0)
    return [f"the next video's question on « {words[at][1]} »"]


def on_the_words(brief, narration, duration=None, cut=False):
    return steps_on_the_words(brief, narration, duration, cut) + announce(brief, narration, duration)


def steps_on_the_words(brief, narration, duration=None, cut=False):
    """`brief`: a dict (model_dump). The steps of BIT_VALUES, STEP_WORDS and SUMMARY_FLOW start on the words that say what they show. The other
    cut: the writer cut the voice step by step, the steps stay there (« 531 hertz » was said at 5 s and drawn at 13, on « devant et les », four revisions, 2026-12-25). The other
    pieces keep the model's words: looking for the words they write lit a lamp on « le courant ne passe pas » (tried and removed, 2026-12-23)."""
    from app.models.visual_brief_schema import narration_words
    words, length = narration_words(narration), max(len(str(narration or "")), 1)
    pieces = [e for e in brief["entities"] if e["type"] == "BIT_VALUES"]
    if not words:
        return []
    if len(pieces) != 1:
        return named_on_the_words(brief, words, narration, duration, cut)
    entity = pieces[0]
    mine = lambda a: a.get("action") == "set_state" and a.get("target") == entity["id"] and isinstance((a.get("state") or {}).get("step"), int)      # noqa: E731
    place = lambda i: round(float(duration) * words[i][0] / length, 2) if duration else None      # noqa: E731

    state, steps = bit_steps(entity.get("initial_state") or {}, narration)
    if None in steps[1:-1]:                # the voice lights them together (« allumez les deux ») or never names one: on its last « allumez »
        words_only = [w for _, w in words]
        last = max((i for i, w in enumerate(words_only) if w.startswith("allum")), default=None)
        if last is None:
            return []
        lit = bin(state["number"]).count("1")
        steps[-1 - lit:-1] = [min(len(words) - 1, last + k) for k in range(lit)]
        steps[-1] = next((i for i in range(last + 1, len(words)) if TOTAL.match(words_only[i])), None) or find(words_only, state["number"], last + 1)
    if steps[-1] is None:                  # the total not said: right after the last case
        steps[-1] = min(len(words) - 1, steps[-2] + 2)
    entity["initial_state"] = state
    brief["actions"] = [a for a in brief["actions"] if not mine(a)]
    for k, i in enumerate(steps, 1):
        brief["actions"].append({"at": place(i) if i and duration else (0.2 if k == 1 else k * 0.5), "action": "set_state", "target": entity["id"],
                                 "state": {"step": k}, **({"cue": cue_at(words, i, narration)} if k > 1 else {})})
    brief["actions"].sort(key=lambda a: a.get("at") or 0)
    return [f"{entity['id']}: {len(steps)} steps on their words"]


def named_on_the_words(brief, words, narration, duration, cut=False):
    """The steps the brief already plays, moved onto their words (never one more: the opening shows the chip and does not enlarge it)."""
    moved, length = [], max(len(str(narration or "")), 1)
    for entity in brief["entities"]:
        found = {} if cut else named_steps(entity["type"], entity.get("initial_state") or {}, narration)
        if [found[k] for k in sorted(found)] != sorted(found.values()):      # out of order: these words name something else
            found = {}
        for a in brief["actions"]:
            step = (a.get("state") or {}).get("step") if a.get("action") == "set_state" and a.get("target") == entity["id"] else None
            if step not in found:
                continue
            a["cue"] = cue_at(words, found[step], narration)
            if duration:
                a["at"] = round(float(duration) * words[found[step]][0] / length, 2)
            moved.append(f"{entity['id']}: step {step} on « {a['cue']} »")
        if entity["type"] == "SUMMARY_FLOW":
            moved += close_on_the_words(entity, brief, words, narration, duration)
    alone = [e for e in brief["entities"] if e["type"] in STEP_WORDS or e["type"] in JUDGED or e["type"] == "SUMMARY_FLOW"]
    if len(alone) == 1 == len(brief["entities"]) and words:        # the scene's only picture is there from its first word, never an empty stage
        first = min((a for a in brief["actions"] if a.get("action") == "set_state" and (a.get("state") or {}).get("step")), key=lambda a: a.get("at") or 0, default=None)
        if first and first["state"]["step"] == 1 and (first.get("at") or 0) > 0:
            first["at"], first["cue"] = 0.0, cue_at(words, 0, narration)
            moved.append(f"{alone[0]['id']}: step 1 on the first word")
    brief["actions"].sort(key=lambda a: a.get("at") or 0)
    return moved
