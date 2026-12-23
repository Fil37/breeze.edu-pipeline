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
    turned = next((i for i, w in enumerate(words) if SWITCHED.match(w) and all(find(words, x, i) is not None for x in lit)), None)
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
    total = next((i for i in range(at, len(words)) if TOTAL.match(words[i])), None)
    if total is None:
        total = find(words, number, at)
    return state, [0, *listed, *steps, total]


def bit_problem(state, narration):
    """What the script is asked: each case lit named once, from left to right, after its worth; the drawing plays nothing else."""
    if None not in bit_steps(state, narration)[1][1:-1]:
        return None
    lit = [str(2 ** k) for k in range(state.get("bits", 4) - 1, -1, -1) if state["number"] >> k & 1]
    return (f"the drawing lights the cases {' then '.join(lit)}, each ONCE and it stays lit, then the total {state['number']}: say exactly that, in this order "
            f"(« allumez la case {', puis la case '.join(lit)} : ... {' plus '.join(lit)} font {state['number']} »); never one case alone, then another alone")


def cue_at(words, i, narration):
    """The words from i on, enough of them to be found there and nowhere before."""
    from app.models.visual_brief_schema import find_cue
    for size in range(3, 9):
        cue = " ".join(w for _, w in words[i:i + size])
        if find_cue(words, cue) == i or i + size >= len(words):
            return cue
    return cue


def on_the_words(brief, narration, duration=None):
    """`brief`: a dict (model_dump). BIT_VALUES' steps start on the words that say what they show. The other pieces keep the model's words:
    looking for the words they write lit a lamp on « le courant ne passe pas » (tried and removed, 2026-12-23)."""
    from app.models.visual_brief_schema import narration_words
    words, length = narration_words(narration), max(len(str(narration or "")), 1)
    pieces = [e for e in brief["entities"] if e["type"] == "BIT_VALUES"]
    if len(pieces) != 1 or not words:
        return []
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
