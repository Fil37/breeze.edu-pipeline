"""
German pieces (2026-12-05: the German channel had only SENTENCE): DECLENSION (the article by case and gender, from
the grammar's tables, never from the LLM: definite, indefinite, kein and the possessives, with the adjective's ending
after der or kein), CONJUGATION (the present tense by rule: the stem and its endings, the extra e, the vowel change
of the strong verbs, the irregular verbs from a table; the perfect with its auxiliary), VOCAB_CARD (words as cards,
the article coloured by gender: der blue, die red, das green, the plural).
"""

from app.pieces.draw import BLUE, GREEN, ORANGE, PURPLE, RED, Drawing, Piece, short_text

GENDERS = ("m", "f", "n", "pl")
GENDER_COLOURS = {"m": BLUE, "f": RED, "n": GREEN, "pl": PURPLE}
GENDER_NAMES = {"m": "maskulin", "f": "feminin", "n": "neutrum", "pl": "Plural"}
CASES = ("nominativ", "akkusativ", "dativ", "genitiv")
CASE_NAMES = {"nominativ": "Nominativ", "akkusativ": "Akkusativ", "dativ": "Dativ", "genitiv": "Genitiv"}

ARTICLES = {
    "definite": {"nominativ": ("der", "die", "das", "die"), "akkusativ": ("den", "die", "das", "die"),
                 "dativ": ("dem", "der", "dem", "den"), "genitiv": ("des", "der", "des", "der")},
    "indefinite": {"nominativ": ("ein", "eine", "ein", "–"), "akkusativ": ("einen", "eine", "ein", "–"),
                   "dativ": ("einem", "einer", "einem", "–"), "genitiv": ("eines", "einer", "eines", "–")},
}
POSSESSIVE_ENDINGS = {"nominativ": ("", "e", "", "e"), "akkusativ": ("en", "e", "", "e"),
                      "dativ": ("em", "er", "em", "en"), "genitiv": ("es", "er", "es", "er")}
POSSESSIVES = ("kein", "mein", "dein", "sein", "ihr", "unser", "euer", "Ihr")
# the adjective's ending: weak after der (and after kein / a possessive in the plural), mixed after ein / kein
WEAK = {"nominativ": ("e", "e", "e", "en"), "akkusativ": ("en", "e", "e", "en"),
        "dativ": ("en", "en", "en", "en"), "genitiv": ("en", "en", "en", "en")}
MIXED = {"nominativ": ("er", "e", "es", "en"), "akkusativ": ("en", "e", "es", "en"),
         "dativ": ("en", "en", "en", "en"), "genitiv": ("en", "en", "en", "en")}


def article(kind, case, column):
    if kind in ARTICLES:
        return ARTICLES[kind][case][column]
    ending = POSSESSIVE_ENDINGS[case][column]
    stem = "eur" if kind == "euer" and ending else kind
    return stem + ending


def declension_table(state):
    kind = state.get("article", "definite")
    adjective = state.get("adjective")
    rows = {}
    for case in CASES:
        cells = []
        for column in range(4):
            art = article(kind, case, column)
            if adjective and art != "–":
                ending = (WEAK if kind == "definite" else MIXED)[case][column]
                cells.append(f"{art} {adjective}{ending}")
            else:
                cells.append(art)
        rows[case] = cells
    return rows


def declension_problem(state):
    kind = state.get("article", "definite")
    if kind not in ("definite", "indefinite") + POSSESSIVES:
        return f'DECLENSION "article": "definite" (der), "indefinite" (ein), or one of {list(POSSESSIVES)}'
    adjective = state.get("adjective")
    if adjective is not None and not (isinstance(adjective, str) and adjective.isalpha() and adjective.islower() and len(adjective) <= 14):
        return 'DECLENSION "adjective": the adjective without an ending, in lowercase ("groß", "klein")'
    if adjective and kind == "indefinite":
        return 'DECLENSION "adjective": with "definite" or "kein" / a possessive (after "ein" the plural has no article)'
    nouns = state.get("nouns")
    if nouns is not None and not (isinstance(nouns, dict) and set(nouns) <= set(GENDERS) and all(short_text(v, 16) for v in nouns.values())):
        return 'DECLENSION "nouns": {"m": "Hund", "f": "Katze", "n": "Haus", "pl": "Kinder"} (shown over the columns)'
    highlight = state.get("highlight")
    if highlight is not None and not (isinstance(highlight, list) and len(highlight) <= 4 and all(
            isinstance(h, list) and len(h) == 2 and h[0] in CASES and h[1] in GENDERS for h in highlight)):
        return f'DECLENSION "highlight": [[case, gender]] with a case of {list(CASES)} and a gender of {list(GENDERS)}'
    return None


def declension_draw(state, width, height):
    rows = declension_table(state)
    nouns = state.get("nouns") or {}
    D = Drawing(width, height)
    head = D.layer()
    x0, col, top, row = 260, (width - 300) / 4, 40, 92
    for j, g in enumerate(GENDERS):
        x = x0 + col * (j + 0.5)
        head.rect(x0 + col * j + 6, top, col - 12, 64, fill=GENDER_COLOURS[g], c=GENDER_COLOURS[g], sw=0, rx=14, op=0.9)
        head.text(x, top + 42, GENDER_NAMES[g], size=27, c="#FFFFFF", bold=True)
        if nouns.get(g):
            head.text(x, top + 98, nouns[g], size=24, c=GENDER_COLOURS[g], bold=True)
    first = top + (124 if nouns else 92)
    for i, case in enumerate(CASES):
        layer = D.layer()
        y = first + row * i
        layer.rect(20, y, width - 40, row - 10, fill="card", c="border", sw=2, rx=14)
        layer.text(x0 - 24, y + row / 2 + 4, CASE_NAMES[case], size=28, c="text", anchor="end", bold=True)
        for j, cell in enumerate(rows[case]):
            layer.text(x0 + col * (j + 0.5), y + row / 2 + 6, cell, size=32, c=GENDER_COLOURS[GENDERS[j]] if cell != "–" else "muted", bold=True)
    if state.get("highlight"):
        mark = D.layer()
        for case, g in state["highlight"]:
            i, j = CASES.index(case), GENDERS.index(g)
            mark.rect(x0 + col * j + 8, first + row * i + 4, col - 16, row - 18, fill="none", c="accent", sw=6, rx=14)
    return D.out(table=rows)


DECLENSION_DOC = ('{"step": n} the first n layers: 1 the genders (maskulin blue, feminin red, neutrum green, Plural '
                  'purple), 2 to 5 the rows Nominativ, Akkusativ, Dativ, Genitiv, 6 the cells highlighted; the articles '
                  '(and endings) come from the grammar\'s tables, never write them; initial_state {"article": "definite" '
                  '| "indefinite" | "kein" | "mein" | "dein" | "sein" | "ihr" | "unser" | "euer" | "Ihr", optional '
                  '"adjective": "groß" (its endings added), "nouns": {"m": "Hund", "f": "Katze", "n": "Haus", "pl": '
                  '"Kinder"}, "highlight": [["akkusativ", "m"]]}')


# ---- CONJUGATION
PRONOUNS = ("ich", "du", "er/sie/es", "wir", "ihr", "sie/Sie")
IRREGULAR = {
    "sein": ("bin", "bist", "ist", "sind", "seid", "sind"), "haben": ("habe", "hast", "hat", "haben", "habt", "haben"),
    "werden": ("werde", "wirst", "wird", "werden", "werdet", "werden"), "wissen": ("weiß", "weißt", "weiß", "wissen", "wisst", "wissen"),
    "können": ("kann", "kannst", "kann", "können", "könnt", "können"), "müssen": ("muss", "musst", "muss", "müssen", "müsst", "müssen"),
    "dürfen": ("darf", "darfst", "darf", "dürfen", "dürft", "dürfen"), "wollen": ("will", "willst", "will", "wollen", "wollt", "wollen"),
    "sollen": ("soll", "sollst", "soll", "sollen", "sollt", "sollen"), "mögen": ("mag", "magst", "mag", "mögen", "mögt", "mögen"),
    "tun": ("tue", "tust", "tut", "tun", "tut", "tun"),
}
# strong verbs: the du and er forms' changed stem (a → ä, e → i / ie, au → äu)
VOWEL_CHANGE = {"fahren": "fähr", "schlafen": "schläf", "tragen": "träg", "laufen": "läuf", "waschen": "wäsch", "fallen": "fäll",
                "halten": "hält", "lassen": "läss", "schlagen": "schläg", "wachsen": "wächs", "fangen": "fäng", "raten": "rät",
                "sprechen": "sprich", "helfen": "hilf", "geben": "gib", "nehmen": "nimm", "essen": "iss", "treffen": "triff",
                "sehen": "sieh", "lesen": "lies", "vergessen": "vergiss", "werfen": "wirf", "sterben": "stirb", "brechen": "brich",
                "empfehlen": "empfiehl", "stehlen": "stiehl", "befehlen": "befiehl", "messen": "miss", "treten": "tritt",
                "gelten": "gilt", "werben": "wirb"}
# their du / er forms that are not stem + st / t
VOWEL_FORMS = {"halten": ("hältst", "hält"), "raten": ("rätst", "rät"), "nehmen": ("nimmst", "nimmt"), "treten": ("trittst", "tritt"),
               "gelten": ("giltst", "gilt"), "lassen": ("lässt", "lässt"), "essen": ("isst", "isst"), "vergessen": ("vergisst", "vergisst"),
               "messen": ("misst", "misst"), "lesen": ("liest", "liest"), "wachsen": ("wächst", "wächst"), "waschen": ("wäschst", "wäscht")}


def present(verb):
    """[(stem, ending)] for the six persons, and how it was made: "regular", "vowel" or "irregular"."""
    if verb in IRREGULAR:
        return [(f, "") for f in IRREGULAR[verb]], "irregular"
    if verb.endswith("eln") or verb.endswith("ern"):
        stem = verb[:-1]                                   # sammel-, wander-
        first = stem[:-2] + stem[-1] if verb.endswith("eln") else stem
        return [(first, "e"), (stem, "st"), (stem, "t"), (stem, "n"), (stem, "t"), (stem, "n")], "regular"
    stem = verb[:-2] if verb.endswith("en") else verb[:-1]
    extra = stem.endswith(("d", "t")) or (stem.endswith(("m", "n")) and len(stem) > 1 and stem[-2] not in "aeiouäöülrhm" and stem[-2:] not in ("mm", "nn"))
    hiss = stem.endswith(("s", "ß", "z", "x"))
    e = "e" if extra else ""
    forms = [(stem, "e"), (stem, e + ("t" if hiss else "st")), (stem, e + "t"), (stem, "en"), (stem, e + "t"), (stem, "en")]
    if verb in VOWEL_CHANGE:
        changed = VOWEL_CHANGE[verb]
        if verb in VOWEL_FORMS:
            du, er = VOWEL_FORMS[verb]
            forms[1], forms[2] = (du, ""), (er, "")
        else:
            forms[1] = (changed, "t" if changed.endswith(("s", "ß", "z", "x")) else "st")
            forms[2] = (changed, "t")
        return forms, "vowel"
    return forms, "regular"


def conjugation_problem(state):
    verb = state.get("verb")
    if not (isinstance(verb, str) and verb.isalpha() and verb.islower() and 3 <= len(verb) <= 20 and verb.endswith("n")):
        return 'CONJUGATION "verb": the infinitive in lowercase ("spielen", "fahren", "sein")'
    tense = state.get("tense", "präsens")
    if tense not in ("präsens", "perfekt"):
        return 'CONJUGATION "tense": "präsens" or "perfekt"'
    if tense == "perfekt":
        if state.get("auxiliary") not in ("haben", "sein") or not (isinstance(state.get("participle"), str) and 3 <= len(state["participle"]) <= 24):
            return 'CONJUGATION "perfekt" needs "auxiliary": "haben" or "sein" and "participle": "gespielt"'
    forms = state.get("forms")
    if forms is not None and not (isinstance(forms, list) and len(forms) == 6 and all(short_text(f, 24) and f for f in forms)):
        return 'CONJUGATION "forms": the six present forms (ich to sie), only for an irregular verb the piece does not know'
    return None


def conjugation_draw(state, width, height):
    verb, tense = state["verb"], state.get("tense", "präsens")
    D = Drawing(width, height)
    head = D.layer()
    if tense == "perfekt":
        aux, _ = present(state["auxiliary"])
        rows = [(f"{a[0]}", f" … {state['participle']}") for a in aux]
        kind = "perfekt"
        head.text(width / 2, 52, f"{verb} : Perfekt = {state['auxiliary']} + {state['participle']}", size=34, c="text", bold=True)
    elif state.get("forms"):
        rows, kind = [(f, "") for f in state["forms"]], "irregular"
        head.text(width / 2, 52, f"{verb} : Präsens", size=34, c="text", bold=True)
    else:
        rows, kind = present(verb)
        stem = verb[:-2] if verb.endswith("en") else verb[:-1]
        head.text(width / 2, 52, f"{verb} : Präsens", size=34, c="text", bold=True)
        if kind != "irregular":
            head.text(width / 2, 92, f"radical {stem}-  +  terminaison", size=22, c="muted")
    top, row = 130, 66
    x_pron, x_form = width * 0.36, width * 0.40
    for i, ((stem, ending), pronoun) in enumerate(zip(rows, PRONOUNS)):
        layer = D.layer()
        y = top + row * i
        layer.rect(width * 0.16, y, width * 0.68, row - 10, fill="card", c="border", sw=2, rx=12)
        layer.text(x_pron, y + row / 2 + 6, pronoun, size=28, c="muted", anchor="end", bold=True)
        changed = kind == "vowel" and i in (1, 2)
        colour = ORANGE if kind == "irregular" or changed else "text"
        if tense == "perfekt":
            layer.text(x_form, y + row / 2 + 6, stem, size=32, c=BLUE, anchor="start", bold=True)
            layer.text(x_form + 150, y + row / 2 + 6, state["participle"], size=32, c=GREEN, anchor="start", bold=True)
        else:
            text = layer.text(x_form, y + row / 2 + 6, stem + ending, size=32, c=colour, anchor="start", bold=True)
            if ending:
                text["s"] = stem
                text["parts"] = [[stem, colour if colour != "text" else "var(--text)"], [ending, RED]]
    note = D.layer()
    message = {"regular": "Verbe régulier : les terminaisons -e, -st, -t, -en, -t, -en",
               "vowel": "Verbe fort : la voyelle change à du et er/sie/es",
               "irregular": "Verbe irrégulier : à apprendre par cœur",
               "perfekt": f"L'auxiliaire {state.get('auxiliary')} se conjugue, le participe reste à la fin"}[kind]
    note.text(width / 2, top + row * 6 + 34, message, size=24, c="accent", bold=True)
    return D.out(forms=["".join(r) if tense != "perfekt" else f"{r[0]} {state['participle']}" for r in rows], kind=kind)


CONJUGATION_DOC = ('{"step": n} the first n layers: 1 the verb, 2 to 7 ich, du, er/sie/es, wir, ihr, sie/Sie (the stem, '
                   'the ending in red; a changed vowel or an irregular form in orange), 8 the rule; the forms come from '
                   'the grammar\'s rules and tables (sein, haben, werden, the modals, wissen, tun, the strong verbs like '
                   'fahren, sprechen, lesen): never write them; initial_state {"verb": "spielen", "tense": "präsens"} or '
                   '{"verb": "gehen", "tense": "perfekt", "auxiliary": "sein", "participle": "gegangen"}; "forms": [six '
                   'forms] only for an irregular verb not in those tables')


# ---- VOCAB_CARD
ARTICLE_OF = {"m": "der", "f": "die", "n": "das"}


def _icons():
    from app.models.visual_brief_schema import OBJECT_ICONS
    return {icon for icons in OBJECT_ICONS.values() for icon in icons}


def vocab_problem(state):
    cards = state.get("cards")
    if not (isinstance(cards, list) and 1 <= len(cards) <= 3 and all(isinstance(c, dict) for c in cards)):
        return 'VOCAB_CARD "cards": 1 to 3 {"word": "Hund", "gender": "m", "plural": "Hunde", "translation": "le chien", "icon": "dog"}'
    for c in cards:
        if not (isinstance(c.get("word"), str) and 1 <= len(c["word"]) <= 20) or c.get("gender") not in ARTICLE_OF:
            return 'VOCAB_CARD: each card a "word" (a noun, capitalised) and its "gender": "m", "f" or "n"'
        for key, limit in (("plural", 22), ("translation", 30), ("example", 60)):
            if not short_text(c.get(key), limit):
                return f'VOCAB_CARD "{key}": a short text ({limit} characters at most)'
        if c.get("icon") is not None and c["icon"] not in _icons():
            return f'VOCAB_CARD "icon": one of the OBJECT icons, got {c["icon"]!r}'
    return None


def vocab_draw(state, width, height):
    cards = state["cards"]
    n = len(cards)
    gap = 40
    w = min(460, (width - gap * (n + 1)) / n)
    x0 = (width - (n * w + (n - 1) * gap)) / 2
    D = Drawing(width, height)
    plural_layer, example_layer = None, None
    for i, c in enumerate(cards):
        layer = D.layer()
        x = x0 + i * (w + gap)
        colour = GENDER_COLOURS[c["gender"]]
        layer.rect(x, 20, w, height - 40, fill="card", c=colour, sw=5, rx=26)
        layer.rect(x, 20, w, 16, fill=colour, c=colour, sw=0, rx=8)
        if c.get("icon"):
            layer.image(x + w / 2 - 70, 60, 140, 140, c["icon"])
        y = 250 if c.get("icon") else 140
        layer.text(x + w / 2, y, f"{ARTICLE_OF[c['gender']]} {c['word']}", size=44, c=colour, bold=True)
        if c.get("translation"):
            layer.text(x + w / 2, y + 48, c["translation"], size=26, c="muted")
        if c.get("plural"):
            plural_layer = plural_layer or D.layer()
            plural_layer.text(x + w / 2, y + 110, f"die {c['plural']}", size=32, c=PURPLE, bold=True)
            plural_layer.text(x + w / 2, y + 142, "Plural", size=20, c="muted")
        if c.get("example"):
            example_layer = example_layer or D.layer()
            example_layer.text(x + w / 2, height - 70, c["example"], size=22, c="text")
    # the plurals and the examples come after every card: put those layers last, in that order
    for extra in (plural_layer, example_layer):
        if extra is not None:
            D.layers.remove(extra)
            D.layers.append(extra)
    return D.out()


VOCAB_DOC = ('{"step": n} the first n layers: each card in turn (its picture, the article coloured by gender: der blue, '
             'die red, das green, the French meaning), then the plurals, then the examples; initial_state {"cards": [{"word": '
             '"Hund", "gender": "m", "plural": "Hunde", "translation": "le chien", "icon": "dog", "example": "Der Hund '
             'schläft."}] (1 to 3 cards; "icon" one of the OBJECT icons)')


PIECES = {
    "DECLENSION": Piece((1400, 600), declension_problem, declension_draw, DECLENSION_DOC),
    "CONJUGATION": Piece((1200, 640), conjugation_problem, conjugation_draw, CONJUGATION_DOC),
    "VOCAB_CARD": Piece((1500, 560), vocab_problem, vocab_draw, VOCAB_DOC),
}
