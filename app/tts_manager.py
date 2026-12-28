"""
French voice-overs for the renderer (agent010): generate_voice(text, mp3_path, spoken).

  1. ElevenLabs first (a livelier, more expressive voice), when ELEVENLABS_API_KEY is set (.env):
     POST /v1/text-to-speech/{voice}/with-timestamps, which returns the MP3 and when each character
     is said, so the word timings agent010 times its cues on are kept.
     A channel with "pocket" in its voice_by_channel ({"fr": "estelle", "de": "juergen"}) uses Pocket TTS instead
     (free, on this machine: app/pocket_voice.py), and edge-tts when it fails.
     ElevenLabs down on one scene: agent010 has the whole video said by "voice_stand_in" (Pocket, Estelle): one_voice.
  2. edge-tts otherwise, or when ElevenLabs fails (network, timeout, invalid key, quota): a WARNING
     on stderr, and the scene gets the edge-tts voice instead, so the render never stops for that.
     edge-tts also gives word timings (WordBoundary events).
The narration is spoken through normalize_text_for_tts first (on the fly: script.json, the
storyboard and the text on screen keep "10x" and "0,999..."), so "10x" is not read "dix-sexe" and
"0,999..." does not stutter. The word timings are those of the normalized text.
The duration is measured with ffprobe on the written file, whatever the engine. The key is read from
the environment at each call, never written anywhere; nothing else is sent but the narration text.

Settings (environment / .env, all optional):
  ELEVENLABS_API_KEY    no key: edge-tts only (said once on stderr)
  ELEVENLABS_VOICE_ID   the voice of a channel with none of its own; default ELEVENLABS_DEFAULT_VOICE below
Each channel may have its own voice: "voice_by_channel" in app/schemas/settings.json ({channel: {"voice_id",
"name"}}), passed by agent010 as generate_voice(..., voice_id=...).
  ELEVENLABS_MODEL_ID   default "eleven_v4" (chosen by ear by the user, 2026-12-28)
"""

import asyncio
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import requests

from app import costs, env, pocket_voice, voice_mend
from app.language_examples import WORD, foreign_quotes, is_foreign_word

env.load()                         # .env, but never for a test (app/env.py)

# ElevenLabs. A channel's voice is in app/schemas/settings.json ("voice_by_channel"); else ELEVENLABS_VOICE_ID,
# else this default. The voice id is in the ElevenLabs app (Voices -> the voice -> "Copy voice ID"); a
# native French voice from the Voice Library sounds the most natural, and works by its id alone.
# Default: "Olivier D" (a French voice made for cartoons: slow, the channels have their own).
ELEVENLABS_DEFAULT_VOICE = "GFj5Qf6cNQ3Lgp8VKBwc"
ELEVENLABS_DEFAULT_MODEL = "eleven_v4"
# A voice kept on the older model: the German channel's, never heard on v4 yet.
ELEVENLABS_MODEL_BY_VOICE = {"7eVMgwCnXydb3CikjV7a": "eleven_multilingual_v2"}
ELEVENLABS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"
ELEVENLABS_FORMAT = "mp3_44100_128"
# Lower stability = more expressive delivery, but below 0.5 the voice now and then restarts a sentence
# (heard: "ne remplissent pas le ..." said twice); style adds emphasis (a teaching tone, not flat); speed
# 1.12: the pace and short pauses of the YouTube educators the voices were compared with (measured:
# 5.5 to 6.9 syllables per second while speaking, pauses of 0.2 to 0.3 s; 1.0 gave 4.9 and 0.4 s).
# 2026-12-28: with eleven_v4 the user chose 1.0, the voice left as it comes (it makes its own pauses, 0.4 to 0.7 s).
ELEVENLABS_SETTINGS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.2, "use_speaker_boost": True, "speed": 1.0}


def elevenlabs_model(voice_id=None):
    return (os.environ.get("ELEVENLABS_MODEL_ID", "").strip() or ELEVENLABS_MODEL_BY_VOICE.get(voice_id or "") or ELEVENLABS_DEFAULT_MODEL)


def own_pauses(voice_id=None):
    """Does the voice leave real pauses between the sentences by itself (then app/render/breath.py adds none)?"""
    return elevenlabs_model(voice_id).startswith("eleven_v4")


ELEVENLABS_TIMEOUT_SEC = 60
ELEVENLABS_ATTEMPTS = 2   # a second try on a network error / 429 / 5xx (not on a refused key or quota)

# edge-tts (the fallback, and the voice when there is no key).
VOICE_PRIMARY = "fr-FR-VivienneMultilingualNeural"   # neural voice; or "fr-FR-RemyMultilingualNeural" (male)
VOICE_RATE = "+3%"                                   # a touch faster: an energetic teaching tone
VOICE_PITCH = "+0Hz"
TTS_TIMEOUT_SEC = 120
TTS_ATTEMPTS = 4          # edge-tts is a free online service: it sometimes answers with no audio
TTS_RETRY_WAIT_SEC = (2, 5, 10)   # pause before attempts 2, 3, 4

_said_no_key = False

# Normalization for the voice only (normalize_text_for_tts). A hyphen is a minus only in a calculation
# (a number on one side, "x - y" with spaces, or before a number): "c'est-à-dire", "a-t-il",
# "Covid-19" keep theirs. A slash is "sur" only between numbers / one-letter variables ("1/2", "U/I"),
# so "km/h" stays. A number keeps a French ordinal ("1er", "2e", "21ème") or an hour ("10h", "10h30")
# stuck to it.
NUM_LEFT, VAR_LEFT = r"(?<=[\d)])", r"(?<=\b[A-Za-z])"     # what ends just before the sign (a closing bracket too)
NUM_RIGHT, VAR_RIGHT = r"(?=[\d(])", r"(?=[A-Za-z]\b)"      # what starts just after it (an opening bracket too)
DIGIT_WORDS = "zéro un deux trois quatre cinq six sept huit neuf".split()
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿˣ", "0123456789-+nx")
# A letter alone is a quantity or a point ("I égal U sur R", "le point A"): said by its French name,
# so a multilingual voice never reads "I" as the English "aï". Lowercase: only x and n, never words.
LETTER_NAMES = {"A": "a", "B": "bé", "C": "cé", "D": "dé", "E": "eu", "F": "effe", "G": "gé", "H": "ache", "I": "i",
                "J": "ji", "K": "ka", "L": "elle", "M": "emme", "N": "enne", "O": "o", "P": "pé", "Q": "ku", "R": "erre",
                "S": "esse", "T": "té", "U": "u", "V": "vé", "W": "double vé", "X": "ixe", "Y": "i grec", "Z": "zède",
                "x": "ixe", "n": "enne"}
# Words the voice says wrong, written as they sound (the screen keeps the real spelling).
PRONUNCIATIONS = {"quantum": "kwantome", "quanta": "kwanta",
                  # an English word in a French sentence (the German run 7 of 2026-11-20: "become" read "beukôme")
                  "become": "bi-keum",
                  # "dix kiloohms" in one word came out garbled (electronics, 2026-11-06): two words
                  "kiloohms": "kilo ohms", "kiloohm": "kilo ohm", "kilo-ohms": "kilo ohms", "kilo-ohm": "kilo ohm",
                  "mégohms": "méga ohms", "mégohm": "méga ohm", "mégaohms": "méga ohms"}
# Words written in capitals that are words, not acronyms (the logic gates ET, OU, NON, NON-ET): said as words.
CAPITAL_WORDS = ("ET", "OU", "NON", "OUI")
# A spelled acronym: each letter as it sounds, joined by hyphens ("FPGA" -> "èf-pé-jé-a"), so the voice
# reads one word letter by letter (its letter names written out, "effe pé gé a", came out garbled).
ACRONYM_LETTERS = {"A": "a", "B": "bé", "C": "cé", "D": "dé", "E": "eu", "F": "èf", "G": "jé", "H": "ach", "I": "i",
                   "J": "ji", "K": "ka", "L": "èl", "M": "èm", "N": "èn", "O": "o", "P": "pé", "Q": "ku", "R": "èr",
                   "S": "ès", "T": "té", "U": "u", "V": "vé", "W": "doublevé", "X": "ix", "Y": "igrec", "Z": "zèd"}
# Acronyms said as words: left alone; any other 2 to 4 capitals ("IPC", "PIB", "ISS") are spelled.
SPOKEN_ACRONYMS = {"NASA", "ONU", "OTAN", "OPEP", "UNESCO", "UNICEF", "CAC", "SMIC", "LED", "OK"}
# Acronyms said as a word the voice cannot guess, written as they sound (the microprocessor video of 2026-12-07:
# "CMOS" came out "cé-èm-o-ès", it is said "cémosse"). Which acronym is a word cannot be worked out from its
# letters: this list grows, and agent010 lists in render_manifest.json "spelled_acronyms" every one it spelled.
ACRONYM_SOUNDS = {"CMOS": "cémosse", "NMOS": "ène-mosse", "PMOS": "pé-mosse", "MOSFET": "mosfète", "RAM": "rame",
                  "ROM": "romme", "DRAM": "dé-rame", "SRAM": "èsse-rame", "BIOS": "bayosse", "ASIC": "azik",
                  "JTAG": "jé-tag", "MEMS": "mèmse", "RISC": "risque", "CISC": "sisque", "NAND": "nande",
                  "LIDAR": "lidar", "RADAR": "radar", "LASER": "laser", "SCSI": "skeuzi", "SIM": "sime"}
# Every SI prefix on the electrical units (the microprocessor video of 2026-12-07: "400 MHz" was said, "1 GHz"
# and "4 GHz" were read as letters: only the units listed one by one were known). The units listed below win.
PREFIXES = {"p": "pico", "n": "nano", "µ": "micro", "μ": "micro", "m": "milli", "k": "kilo", "M": "méga", "G": "giga",
            "T": "téra"}
PREFIXED = {"Hz": ("hertz", PREFIXES), "V": ("volts", PREFIXES), "A": ("ampères", PREFIXES), "W": ("watts", PREFIXES),
            "Wh": ("wattheures", {k: v for k, v in PREFIXES.items() if k in "kMGT"}), "Ω": (" ohms", PREFIXES),
            "F": ("farads", PREFIXES), "H": ("henrys", {k: v for k, v in PREFIXES.items() if k in "pnµμm"}),
            "s": ("secondes", {k: v for k, v in PREFIXES.items() if k in "pnµμm"}), "J": ("joules", PREFIXES),
            "o": ("octets", {k: v for k, v in PREFIXES.items() if k in "kMGT"}),
            "bit": ("bits", {k: v for k, v in PREFIXES.items() if k in "kMGT"})}
UNITS = {prefix + unit: name + said for unit, (said, prefixes) in PREFIXED.items() for prefix, name in prefixes.items()}
UNITS |= {"V": "volts", "mV": "millivolts", "kV": "kilovolts", "A": "ampères", "mA": "milliampères", "W": "watts",
         "kW": "kilowatts", "Ω": "ohms", "N": "newtons", "J": "joules", "Hz": "hertz", "kg": "kilos",
         "kΩ": "kilo ohms", "MΩ": "méga ohms", "µA": "microampères", "μA": "microampères", "mW": "milliwatts",
         "kHz": "kilohertz", "MHz": "mégahertz", "µF": "microfarads", "μF": "microfarads", "nF": "nanofarads", "pF": "picofarads",
         "m": "mètres", "cm": "centimètres", "mm": "millimètres", "km": "kilomètres", "s": "secondes", "ms": "millisecondes",
         "min": "minutes", "h": "heures", "g": "grammes", "mg": "milligrammes", "m/s": "mètres par seconde",
         "km/h": "kilomètres à l'heure", "m/s²": "mètres par seconde au carré"}
UNITS |= {"Wh": "wattheures", "eV": "électronvolts", "keV": "kilo électronvolts", "MeV": "méga électronvolts", "GeV": "giga électronvolts", "Pa": "pascals", "hPa": "hectopascals", "kPa": "kilopascals",
          "MPa": "mégapascals", "mbar": "millibars", "bar": "bars", "nm": "nanomètres", "µm": "micromètres", "μm": "micromètres", "L": "litres", "l": "litres", "cL": "centilitres", "cl": "centilitres",
          "mL": "millilitres", "ml": "millilitres", "K": "kelvins", "dB": "décibels", "mol": "moles", "ha": "hectares", "kcal": "kilocalories", "rad": "radians", "€": "euros", "$": "dollars",
          "m²": "mètres carrés", "m³": "mètres cubes", "cm²": "centimètres carrés", "cm³": "centimètres cubes", "km²": "kilomètres carrés", "tr/min": "tours par minute"}
# « kilomètres S », twice in the first sentence of a real video (« la vitesse de la lumière », 2026-12-27): only three units with a bar were known. Any unit over any of these is said « par ».
PER = {"s": "seconde", "s²": "seconde au carré", "h": "heure", "min": "minute", "j": "jour", "jour": "jour", "mois": "mois", "an": "an", "m": "mètre", "cm": "centimètre", "km": "kilomètre", "m²": "mètre carré",
       "m³": "mètre cube", "cm²": "centimètre carré", "cm³": "centimètre cube", "kg": "kilo", "g": "gramme", "L": "litre", "l": "litre", "mol": "mole", "K": "kelvin", "kWh": "kilowattheure", "personne": "personne"}
UNITS = {**{f"{a}/{b}": f"{name} par {per}" for a, name in UNITS.items() if "/" not in a for b, per in PER.items()}, **UNITS}
# "y" alone is a word ("il y a", "y compris", "on y va") but in maths: beside a sign or a digit, or a
# maths word ("égal", "plus", "x et y", "les y"), it is the unknown, said "i grec". (Said "i grec"
# everywhere, "y compris" became "i grec compris".)
Y_WORD_BEFORE = re.compile(r"(?:\b(?:il|elle|ils|elles|on|ne|nous|vous)\s+|[jnsmtl]['’])$", re.IGNORECASE)
Y_MATHS_NEAR = re.compile(r"[=+\-−×*/<>≤≥≠≈(),;:\d]")
Y_MATHS_BEFORE = re.compile(r"(?:\b(?:égale?s?|égalent|plus|moins|fois|sur|les|des|axe)|\b[a-z]\s+(?:et|ou)|(?<![\w'’])[b-xz]|"
                            r"(?:inférieur|supérieur|égal)e?(?:\s+ou\s+égale?)?\s+à)\s+$", re.IGNORECASE)
Y_MATHS_AFTER = re.compile(r"^\s+(?:égale?s?|égalent|vaut|valent|plus|moins|fois|sur|et\s+[a-z]\b|ou\s+[a-z]\b|"
                           r"est\s+(?:égal|positif|négatif|nul)|inférieur|supérieur|indice)", re.IGNORECASE)


def letter_name(m):
    """A single letter said by its name ("z" -> "zède"); "y" only in maths (see above), else left as a word."""
    letter, text, at = m.group(1), m.string, m.start(1)
    if letter in "yY":
        before, after = text[:at], text[at + 1:]
        if Y_WORD_BEFORE.search(before.rstrip(" ") + (" " if before.endswith(" ") else "")):
            return letter
        near = before.rstrip()[-1:] + after.lstrip()[:1]
        maths = (Y_MATHS_NEAR.search(near) or Y_MATHS_BEFORE.search(before) or Y_MATHS_AFTER.match(after))
        if not maths or re.match(r"^\s+compris\b", after, re.IGNORECASE):
            return letter
    return LETTER_NAMES[letter.upper()]


def power(written):
    """An exponent, "⁻ⁿ" / "^(-n)" / "²" -> " puissance moins n " / " au carré"."""
    exponent = written.translate(SUPERSCRIPTS).strip("()").replace("-", " moins ").replace("+", " plus ")
    return {"2": " au carré", "3": " au cube"}.get(exponent.strip(), f" puissance {exponent} ")


TTS_RULES = [
    (re.compile(r"(\d)\s*°\s*C\b"), r"\1 degrés Celsius"),                    # 37 °C -> 37 degrés Celsius
    (re.compile(r"(\d)\s*°(?!\w)"), r"\1 degrés"),                              # 90° -> 90 degrés
    (re.compile(r"(?<![\w-])(" + "|".join(PRONUNCIATIONS) + r")(?![\w-])", re.IGNORECASE),
     lambda m: PRONUNCIATIONS[m.group(1).lower()]),                       # quantum -> kwantome
    (re.compile(r"(?<![\w'’])(" + "|".join(CAPITAL_WORDS) + r")(?![\w'’])"), lambda m: m.group(1).lower()),   # porte ET -> et
    (re.compile(r"\^\s*\{([^{}]{1,8})\}|\^\s*(\([^()]{1,8}\)|-?\w+)|([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿˣ]+)"),
     lambda m: power(m.group(1) or m.group(2) or m.group(3))),              # 10⁻ⁿ, x^2, 10^{-n}
    (re.compile(r"(?<![\w\\])([A-Za-z])_\{?([A-Za-z0-9]{1,3})\}?(?![\w])"), r"\1 indice \2"),   # t_n, t_{n}
    (re.compile(r"<=|≤"), " inférieur ou égal à "),
    (re.compile(r">=|≥"), " supérieur ou égal à "),
    (re.compile(r"≠|!="), " différent de "),
    (re.compile(r"(?<=[\w)….])\s*<\s*(?=[\w(−-])"), " inférieur à "),       # 0,999… < y < 1
    (re.compile(r"(?<=[\w)….])\s*>\s*(?=[\w(−-])"), " supérieur à "),
    (re.compile(r"≈"), " environ égal à "),
    (re.compile(r"→"), " tend vers "),
    (re.compile(r"(\d+),(\d+)\s*(?:…|\.{3})\s*(\d)(?!\d)"),                       # 0,999…9: a truncation, it ends
     lambda m: f"{m.group(1)} virgule {' '.join(DIGIT_WORDS[int(d)] for d in m.group(2))}, et ainsi de suite "
               f"jusqu'à un dernier {DIGIT_WORDS[int(m.group(3))]}"),
    (re.compile(r"\s*[−–]\s*(?=[\w(])"), " moins "),                                  # the maths minus sign
    (re.compile(r"(\d+),(\d+)\s*(?:…|\.{3})"),                                          # 0,999… : the 9s go on
     lambda m: f"{m.group(1)} virgule {' '.join(DIGIT_WORDS[int(d)] for d in m.group(2))} à l'infini"),
    (re.compile(r"\+\s*(?:…|\.{3})"), " et ainsi de suite"),                            # 9/10 + 9/100 + …
    (re.compile(r"\.{3}|…"), " "),                                          # ellipsis: no stutter
    (re.compile(r"(?<=\d),(?=\d)"), " virgule "),                          # 0,999 -> 0 virgule 999
    (re.compile(r"(?<=\d)\s*(" + "|".join(map(re.escape, sorted(UNITS, key=len, reverse=True))) + r")(?![\w'’])"),
     lambda m: " " + UNITS[m.group(1)]),                                    # 6 V -> 6 volts, 12 Ω -> 12 ohms
    (re.compile(r"(\d)(?!(?:er|re|e|ème|eme|nd|nde)\b|h\d|h\b)([A-Za-zÀ-ÿ])"), r"\1 \2"),   # 10x -> 10 x
    (re.compile(r"="), " égal "),
    (re.compile(r"\+"), " plus "),
    (re.compile(r"[×*]"), " fois "),
    (re.compile(rf"(?:{NUM_LEFT}|{VAR_LEFT})\s*/\s*(?:{NUM_RIGHT}|{VAR_RIGHT})"), " sur "),
    (re.compile(rf"{NUM_LEFT}\s*-\s*(?:{NUM_RIGHT}|{VAR_RIGHT})|{VAR_LEFT}\s*-\s*{NUM_RIGHT}"
                rf"|{VAR_LEFT}\s+-\s+{VAR_RIGHT}|(?<![\w-])-(?=\s*\d)"), " moins "),
    (re.compile(r"(?<![\w-])(" + "|".join(sorted(ACRONYM_SOUNDS, key=len, reverse=True)) + r")(?![\w'’-])"),
     lambda m: ACRONYM_SOUNDS[m.group(1)]),                                 # CMOS -> cémosse
    (re.compile(r"(?<![\w-])([A-Z]{2,4})(?![\w'’-])"),                    # l'IPC -> l'i-pé-cé (not NASA)
     lambda m: m.group(1) if m.group(1) in SPOKEN_ACRONYMS else "-".join(ACRONYM_LETTERS[c] for c in m.group(1))),
    (re.compile(r"(?<![\w'’-])([A-Za-z])\(\s*([A-Za-z])\s*\)"), r"\1 de \2"),          # f(x) -> f de x
    (re.compile(r"(?<![\w'’-])([A-Z])(\d{1,2})(?![\w'’-])"), lambda m: f"{LETTER_NAMES[m.group(1)]} {m.group(2)}"),   # L2 -> elle 2, R1 -> erre 1
    # Any single letter by its name ("a" sounds as its name already: "il a" left alone)
    (re.compile(r"(?<![\w'’-])([A-Zb-z])(?![\w'’-])"), letter_name),             # I -> i, y -> i grec, z -> zède
]


def normalize_text_for_tts(text: str) -> str:
    """What the voice reads for `text`: "10x = 0,999..." -> "10 ixe égal 0 virgule neuf neuf neuf à
    l'infini". A decimal ending in an ellipsis is said digit by digit, "à l'infini" (said "999", it
    is a finite number); "+ …" is "et ainsi de suite"; other ellipses become a space; exponents are
    "puissance" (2 and 3: "au carré", "au cube"), LaTeX braces too ("10^{-n}"); an index "t_n" is
    "t indice n"; < > ≤ ≥ ≠ ≈ → are "inférieur à", "supérieur à", "inférieur ou égal à"...; a truncated
    decimal "0,999…9" goes on "jusqu'à un dernier neuf" (not "à l'infini"); the maths minus "−" is "moins"; a digit and a letter
    stuck together are split; a decimal comma is "virgule"; a unit after a number is its name (6 V ->
    6 volts); = + × * / - are "égal", "plus", "fois", "sur", "moins" (/ and - only in a calculation,
    see TTS_RULES); a capital letter alone, and x or n, by its French name; 2 to 4 capitals spelled
    (IPC -> i-pé-cé, FPGA -> èf-pé-jé-a), but for the acronyms said as words (SPOKEN_ACRONYMS) and
    the logic gates' words in capitals (ET, OU, NON, NON-ET: said as words, CAPITAL_WORDS)."""
    text = str(text or "")
    for pattern, replacement in TTS_RULES:
        text = pattern.sub(replacement, text)
    text = voice_mend.with_say(text)           # the words the user chose how to say (Pronunciation, on the channel's page)
    return re.sub(r"\s+", " ", text).strip()


FEMININE = re.compile(r"(?:.*(?:ées?|tions?|sions?|tés?|ures?|ettes?|ances?|ences?|elles?|euses?)|secondes?|minutes?|heures?|fois|tonnes?|personnes?|lampes?|consoles?|voitures?|années?|étapes?|barres?|parts?|parties?|lignes?|"
                      r"cases?|bougies?|molécules?|pièces?|pages?|unités?|diodes?|bornes?|portes?|poires?|pommes?|maisons?|baguettes?|places?|balles?|billes?|boules?|masses?|forces?|ondes?|semaines?|moles?|kilocalories?|calories?|"
                      r"chances?|pistes?|spires?|tranches?|bosses?|faces?|images?|feuilles?|gouttes?|couleurs?|valeurs?|erreurs?|heure)$", re.I)
NOT_COUNTED = {"dans", "sans", "sous", "vers", "plus", "moins", "puis", "fois", "mais", "alors", "après", "très", "pas", "nous", "vous", "ils", "elles", "les", "des", "ces", "ses"}


def in_words(text):
    """(`text` with its numbers written in words, for each of its words how many of the words written in its place): what ElevenLabs is sent. It guesses digits, and said « 88 » for 98 %
    (« la vitesse de la lumière », 2026-12-27); the free voice already had them in words."""
    from num2words import num2words
    tokens, out, counts, n = text.split(), [], [], 0
    while n < len(tokens):
        first = re.fullmatch(r"(\D*)(\d+)(\D*)", tokens[n])
        if not first or re.search(r"\w", first[1].replace("'", "").replace("’", "").replace("d", "").replace("l", "").replace("qu", "")) or re.search(r"[^\W_]", first[3]):
            out.append(re.sub(r"^%", "pour cent", tokens[n]))      # a word, 10h30, 1er, Covid-19: as it is
            counts.append(len(out[-1].split()))
            n += 1
            continue
        digits, tail, last = first[2], first[3], n
        while not tail and len(digits) and last + 1 < len(tokens) and (more := re.fullmatch(r"(\d{3})(\D*)", tokens[last + 1])) and len(first[2]) <= 3 and not re.search(r"[^\W_]", more[2]) and first[2] != "0":
            digits, tail, last = digits + more[1], more[2], last + 1
        after = re.sub(r"^\W+|\W+$", "", tokens[last + 1]) if last + 1 < len(tokens) and not tail else ""
        decimals = bool(out) and out[-1] == "virgule"
        said = " ".join(["zéro"] * (len(digits) - len(digits.lstrip("0")) if decimals and digits.strip("0") else 0) + [num2words(int(digits), lang="fr")])
        if not decimals and after != "virgule" and re.search(r"(?:^|\bet )un$|-et-un$", said) and FEMININE.match(after):
            said += "e"                            # « vingt et une poussées »
        if len(digits) > 6 and int(digits) and int(digits) % 10 ** 6 == 0 and re.match(r"[^\W\d]", after) and after.endswith("s") and after.lower() not in NOT_COUNTED:
            if re.match(r"[aeiouyéèêàâîôûh]", after, re.I):
                tokens[last + 1] = "d'" + tokens[last + 1]      # « un million d'euros »
            else:
                said += " de"
        tail = tail.replace("%", " pour cent")
        out.append(f"{first[1]}{said}{tail}")
        counts += [len(out[-1].split())] + [0] * (last - n)      # 300 000: both parts begin with « trois cent mille »
        n = last + 1
    return " ".join(out), counts


def back_to_digits(timed, text, counts):
    """The times of the words said, given back to the words of `text` (the drawings, the subtitles and the cues are looked for in these)."""
    if len(timed) != sum(counts):
        return timed
    found, at = [], 0
    for word, count in zip(text.split(), counts):
        found.append((timed[min(at, len(timed) - 1)][0] if count else found[-1][0], word))
        at += count
    return found


def spelled_acronyms(text):
    """The acronyms the voice will spell letter by letter in `text`: to be checked by ear (ACRONYM_SOUNDS)."""
    text = str(text or "")
    return sorted({a for a in re.findall(r"(?<![\w-])([A-Z]{2,4})(?![\w'’-])", text)
                   if a not in SPOKEN_ACRONYMS and a not in ACRONYM_SOUNDS and a not in CAPITAL_WORDS})


def warn(message):
    print(f"WARNING tts: {message}", file=sys.stderr, flush=True)


def media_duration(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                            capture_output=True, text=True, timeout=60)
    try:
        return float(result.stdout.strip())
    except ValueError:
        raise RuntimeError(f"ffprobe could not read the duration of {os.path.basename(path)}: {result.stderr.strip()}")


def words_from_alignment(alignment):
    """ElevenLabs' character alignment -> [(start in s, word)], a word being a run of non-spaces."""
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    words, current, start = [], "", None
    for char, at in zip(chars, starts):
        if char.isspace():
            if current:
                words.append((start, current))
            current, start = "", None
        else:
            current, start = current + char, at if start is None else start
    if current:
        words.append((start, current))
    return words


class ElevenLabsError(RuntimeError):
    def __init__(self, message, retry):
        super().__init__(message)
        self.retry = retry


def elevenlabs_voice(text, mp3_path, key, voice_id=None, speed=None, language=None):
    """Write ElevenLabs' MP3 of `text` to mp3_path, in `voice_id` (else ELEVENLABS_VOICE_ID, else the
    default), at `speed` (else ELEVENLABS_SETTINGS'), in `language` when given (ISO 639-1, "de": the
    model is told the language instead of guessing it); returns its word timings [(seconds, word)]."""
    voice = voice_id or os.environ.get("ELEVENLABS_VOICE_ID", "").strip() or ELEVENLABS_DEFAULT_VOICE
    model = elevenlabs_model(voice)
    spoken_in = language or ("fr" if own_pauses(voice) else None)      # v4 is told the language; the older model ignores it and guesses
    written, counts = in_words(text) if language in (None, "fr") else (text, None)
    try:
        response = requests.post(ELEVENLABS_URL.format(voice=voice), params={"output_format": ELEVENLABS_FORMAT},
                                 headers={"xi-api-key": key, "Content-Type": "application/json"},
                                 json={"text": written, "model_id": model, "voice_settings": {**ELEVENLABS_SETTINGS, **({"speed": speed} if speed else {})},
                                       **({"language_code": spoken_in} if spoken_in else {})},
                                 timeout=ELEVENLABS_TIMEOUT_SEC)
    except requests.RequestException as exc:          # network error, timeout
        raise ElevenLabsError(f"{type(exc).__name__}: {exc}", retry=True) from exc
    if response.status_code != 200:
        detail = response.text[:200].replace("\n", " ")
        raise ElevenLabsError(f"HTTP {response.status_code}: {detail}",
                              retry=response.status_code == 429 or response.status_code >= 500)
    try:
        body = response.json()
        audio = base64.b64decode(body["audio_base64"])
    except (ValueError, KeyError, TypeError) as exc:
        raise ElevenLabsError(f"unexpected answer: {exc!r}", retry=True) from exc
    if not audio:
        raise ElevenLabsError("empty audio", retry=True)
    with open(mp3_path, "wb") as f:
        f.write(audio)
    timed = words_from_alignment(body.get("alignment") or {})
    return back_to_digits(timed, text, counts) if counts else timed


# A foreign language taught in French (the German channel): inside a French sentence the multilingual
# voice says German words the French way (the German run of 2026-11-16, heard back with Whisper:
# "bleibe" -> "blèbe", "weil" -> "while", "weil ich bin krank" -> "bélibincranque"). Said alone, with
# language_code "de", the same voice says them in German ("Bleibe", "Weil", "weil ich bin krank").
# A French context (previous_text / next_text) brings the French accent back ("bleb", "cranque"):
# each foreign part is sent alone, the French parts around it too, and the parts are joined.
FOREIGN_PAUSE_SEC = 0.18      # around a foreign part: heard apart, as a teacher sets an example off
JOIN_PAUSE_SEC = 0.08         # between two French parts cut by a foreign word left out (punctuation only)
EDGE_SILENCE_SEC = 0.04       # silence kept at each end of a part when its own silence is trimmed
SILENCE_LEVEL = 0.02          # of full scale: quieter is silence


def foreign_parts(text, language, words=()):
    """`text` (French with foreign examples) -> [(part, language or None)], in order, joined they give
    the words of `text`. Foreign: a « quote » with more words of the language (its function words and
    `words`, the video's own examples) than French ones; outside quotes, a run of such words ("weil",
    "dass", "bleibe"), but for the ones French has too (FRENCH_TOO). Parts with no letter are dropped,
    the « » around a part too (not said)."""
    quotes = [(start, end) for start, end, _ in foreign_quotes(text, language, words)]
    loose = []                      # foreign words outside them; neighbours with only spaces or commas between: one run
    for m in WORD.finditer(text):
        if any(q.start() <= m.start() < q.end() for q in re.finditer(r"«[^«»]*»", text)) \
                or not is_foreign_word(m.group(0), language, words):     # in a quote: a whole example, or a French meaning
            continue
        if loose and re.fullmatch(r"[\s,]*", text[loose[-1][1]:m.start()]):
            loose[-1] = (loose[-1][0], m.end())
        else:
            loose.append((m.start(), m.end()))
    marks = quotes + loose
    marks.sort()
    parts, at = [], 0
    for start, end in marks:
        parts += [(text[at:start], None), (text[start:end], language)]
        at = end
    parts.append((text[at:], None))
    cleaned = [(part.strip().strip("«»").strip().lstrip(",;").strip(), lang) for part, lang in parts]
    return [(part, lang) for part, lang in cleaned if re.search(r"[^\W_]", part)]


def said_parts(text, foreign=None):
    """What the voice says for `text`, as [(text, language)] with "fr" for the French: what generate_voice sends,
    for the pronunciation check (app/pronunciation.py)."""
    parts = foreign_parts(text, foreign["language"], foreign.get("words") or ()) if foreign else [(text, None)]
    return [(part if language else normalize_text_for_tts(part), language or "fr") for part, language in parts]


def pcm(mp3_path):
    """The samples of an MP3 (mono, 44.1 kHz, float32)."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", mp3_path, "-f", "f32le", "-ac", "1", "-ar", "44100", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def levelled(samples, level=0.1):
    """Two Pocket voices at the same loudness (measured 2026-12-16: Juergen 5 dB under Estelle), never clipped."""
    import numpy as np
    loud = samples[np.abs(samples) > SILENCE_LEVEL]
    if not len(loud):
        return samples
    return samples * min(level / float(np.sqrt(np.mean(loud ** 2))), 0.97 / float(np.abs(samples).max()))


def joined_voice(parts, mp3_path, key, voice_id, speed, edge=None, ready=None):
    """ElevenLabs' voice of each (part, language) alone (edge-tts' when `edge` is given: {"voice", "rate",
    "foreign_voice"}; already made when `ready` is given: [(path, word timings)]), its silence trimmed, joined with a pause around the foreign ones, in mp3_path;
    returns the word timings [(seconds, word)] of the whole."""
    import numpy as np
    rate, keep = 44100, int(EDGE_SILENCE_SEC * 44100)
    pieces, words, at = [], [], 0.0
    for i, (part, language) in enumerate(parts):
        if i:
            pause = FOREIGN_PAUSE_SEC if language or parts[i - 1][1] else JOIN_PAUSE_SEC
            pieces.append(np.zeros(int(pause * rate), dtype=np.float32))
            at += pause
        part_path = f"{mp3_path}.part{i}.mp3"
        said = part if language else normalize_text_for_tts(part)
        if ready is not None:
            part_path, timed = ready[i]
        elif edge is not None:
            timed = []
            edge_voice(said, part_path, timed, (edge.get("foreign_voice") if language else None) or edge.get("voice"),
                       (edge.get("foreign_rate") if language else None) or edge.get("rate"))
        else:
            timed = elevenlabs_voice(said, part_path, key, voice_id, speed, language)
        samples = pcm(part_path) if ready is None else levelled(pcm(part_path))
        os.remove(part_path)
        loud = np.flatnonzero(np.abs(samples) > SILENCE_LEVEL)
        first, last = (max(0, loud[0] - keep), min(len(samples), loud[-1] + keep)) if len(loud) else (0, len(samples))
        pieces.append(samples[first:last])
        words += [(round(float(at + max(0.0, start - first / rate)), 3), word) for start, word in timed]
        at += (last - first) / rate
        costs.record_tts("pocket" if ready is not None else "edge-tts" if edge is not None else "elevenlabs", len(part))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-",
                    "-b:a", "128k", mp3_path], input=np.concatenate(pieces).tobytes(), check=True)
    return words


async def speak(communicate, mp3_path, words):
    """Write the voice to mp3_path; with WordBoundary events on, add (start in s, word) to `words`."""
    with open(mp3_path, "wb") as audio:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append((chunk["offset"] / 1e7, chunk["text"]))   # offsets in 100 ns ticks


def edge_voice(text, mp3_path, words=None, voice=None, rate=None):
    """edge-tts is async-only: run its one coroutine to completion, with a timeout. The service now
    and then returns no audio (NoAudioReceived) or drops the connection, mostly after many requests
    in a row: try again, up to TTS_ATTEMPTS times with growing pauses, before failing."""
    import edge_tts
    for attempt in range(1, TTS_ATTEMPTS + 1):
        try:
            spoken = []
            communicate = edge_tts.Communicate(text, voice or VOICE_PRIMARY, rate=rate or VOICE_RATE, pitch=VOICE_PITCH,
                                               boundary="WordBoundary" if words is not None else "SentenceBoundary")
            asyncio.run(asyncio.wait_for(speak(communicate, mp3_path, spoken), TTS_TIMEOUT_SEC))
            if words is not None:
                words[:] = spoken
            return
        except Exception as exc:       # NoAudioReceived, timeout, network error...
            if attempt == TTS_ATTEMPTS:
                raise RuntimeError(f"edge-tts failed {TTS_ATTEMPTS} times: {exc!r}") from exc
            wait = TTS_RETRY_WAIT_SEC[attempt - 1]
            print(f"--- tts: edge-tts attempt {attempt} failed ({type(exc).__name__}), retrying in {wait}s",
                  file=sys.stderr, flush=True)
            time.sleep(wait)


VOICE_CACHE_DAYS = 30     # a cached voice-over unused this long is removed when another one is written


def voice_key(text, voice_id, speed, foreign, edge, pocket=None):
    """What makes two voice-overs the same: the text and everything the voice is made with."""
    voice = voice_id or os.environ.get("ELEVENLABS_VOICE_ID", "").strip() or ELEVENLABS_DEFAULT_VOICE
    model = elevenlabs_model(voice)
    made_with = {"text": text, "voice": voice, "speed": speed, "foreign": foreign, "edge": edge, "model": model,
                 "settings": ELEVENLABS_SETTINGS, "format": ELEVENLABS_FORMAT, **({"pocket": pocket} if pocket else {})}
    if not pocket and re.search(r"\d|/", str(text)):
        made_with["numbers"] = "in words"          # a voice-over made from digits is made again
    say = voice_mend.say_used(str(text))
    if say:
        made_with["say"] = say
    return hashlib.sha256(json.dumps(made_with, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def cached_voice(text, mp3_path, spoken=None, engine=None, voice_id=None, speed=None, foreign=None, edge=None,
                 cache_dir=None, pocket=None):
    """generate_voice, but a voice-over already made with the same text and voice is reused (copied from
    cache_dir, with its word timings): a scene re-rendered because only its picture changed costs no new
    ElevenLabs characters (user request 2026-12-07). Only the ElevenLabs and Pocket voice-overs are kept: an edge-tts
    stand-in (the channel's voice down) is made again next time, so the channel's voice comes back. No cache_dir: plain
    generate_voice (the tests)."""
    if not cache_dir:
        return generate_voice(text, mp3_path, spoken, engine, voice_id, speed, foreign, edge, pocket)
    own = "pocket" if pocket else "elevenlabs"
    key = voice_key(text, voice_id, speed, foreign, edge, pocket)
    audio, meta = os.path.join(cache_dir, key + ".mp3"), os.path.join(cache_dir, key + ".json")
    if os.path.exists(audio) and os.path.exists(meta):
        try:
            words = [tuple(w) for w in json.load(open(meta, encoding="utf-8"))["words"]]
            shutil.copyfile(audio, mp3_path)
            os.utime(audio)                                   # still in use: not pruned
            if spoken is not None:
                spoken[:] = words
            if engine is not None:
                engine.update(used=own, fallback=None, reused=True)
            return media_duration(mp3_path)
        except (OSError, ValueError, KeyError, TypeError):
            pass                                              # unreadable entry: made again below
    said = [] if spoken is None else spoken
    made = {} if engine is None else engine
    duration = generate_voice(text, mp3_path, said, made, voice_id, speed, foreign, edge, pocket)
    store_voice(text, mp3_path, said, made, voice_id, speed, foreign, edge, cache_dir, pocket)
    return duration


def store_voice(text, mp3_path, spoken, engine, voice_id=None, speed=None, foreign=None, edge=None, cache_dir=None, pocket=None):
    """Keep a voice-over in the cache under `text` (a corrected take replaces the first one: app/voice_mend.py)."""
    if not cache_dir or engine.get("used") != ("pocket" if pocket else "elevenlabs") or not (pocket or edge is None):
        return
    os.makedirs(cache_dir, exist_ok=True)
    prune_voices(cache_dir)
    path = os.path.join(cache_dir, voice_key(text, voice_id, speed, foreign, edge, pocket))
    shutil.copyfile(mp3_path, path + ".mp3")
    with open(path + ".json", "w", encoding="utf-8") as f:
        json.dump({"words": [list(w) for w in spoken], "chars": len(text)}, f, ensure_ascii=False)


def prune_voices(cache_dir, days=VOICE_CACHE_DAYS):
    """Remove the cached voice-overs not used for `days` days."""
    limit = time.time() - days * 86400
    for name in os.listdir(cache_dir):
        path = os.path.join(cache_dir, name)
        try:
            if os.path.getmtime(path) < limit:
                os.remove(path)
        except OSError:
            pass


def generate_voice(text, mp3_path, spoken=None, engine=None, voice_id=None, speed=None, foreign=None, edge=None, pocket=None):
    """French voice-over of `text` in mp3_path: ElevenLabs, else edge-tts (see the module's notes).
    Returns the measured duration in seconds. Given a list `spoken`, fills it with when each word is
    said: [(seconds, word)] (agent010 times the actions' cues on them). Given a dict `engine`, sets
    engine["used"] to "elevenlabs" or "edge-tts", and engine["fallback"] to why ElevenLabs failed
    when edge-tts stood in for it (None otherwise: ElevenLabs worked, or there is no key).
    `voice_id`: the channel's ElevenLabs voice (else ELEVENLABS_VOICE_ID, else the default); `speed` its pace
    (ElevenLabs only; else ELEVENLABS_SETTINGS'). `foreign`: {"language": "de", "words": [...]} on a
    channel teaching that language: its examples are said apart, in that language (foreign_parts).
    `edge`: {"voice", "rate", "foreign_voice", "foreign_rate"} on a channel that chose edge-tts (free): ElevenLabs is not called.
    `pocket`: {"fr": voice, "de": voice} on a channel that chose Pocket TTS; when it fails, the edge-tts voices of `edge`.
    Raises only if edge-tts fails too."""
    global _said_no_key
    if pocket:
        failed = None
        try:
            with tempfile.TemporaryDirectory() as folder:
                parts = said_parts(text, foreign)
                ready = pocket_voice.speak(parts, pocket, folder)
                words = joined_voice([(part, None if language == "fr" else language) for part, language in parts],
                                     mp3_path, None, None, None, ready=ready)
        except Exception as exc:                    # noqa: BLE001 - not installed, crash, timeout: the stand-in speaks
            failed = f"Pocket: {exc}"[:200]
            warn(f"Pocket TTS failed ({exc}); falling back to edge-tts for this voice-over")
        if failed is None:
            if spoken is not None:
                spoken[:] = words
            if engine is not None:
                engine.update(used="pocket", fallback=None)
            return media_duration(mp3_path)
        duration = generate_voice(text, mp3_path, spoken, engine, voice_id, speed, foreign, edge or {})
        if engine is not None:
            engine["fallback"] = failed
        return duration
    if edge is not None:
        parts = foreign_parts(text, foreign["language"], foreign.get("words") or ()) if foreign else []
        words = [] if spoken is not None else None
        if any(language for _, language in parts):
            words = joined_voice(parts, mp3_path, None, None, None, edge)
        else:
            edge_voice(normalize_text_for_tts(text), mp3_path, words if words is not None else [], edge.get("voice"), edge.get("rate"))
            costs.record_tts("edge-tts", len(text))
        if spoken is not None:
            spoken[:] = words or []
        if engine is not None:
            engine.update(used="edge-tts", fallback=None)
        return media_duration(mp3_path)
    parts = foreign_parts(text, foreign["language"], foreign.get("words") or ()) if foreign else []
    if not any(language for _, language in parts):
        parts = []                             # no foreign part: one call, as usual
    text = normalize_text_for_tts(text)        # for both engines; the caller's text is left as it is
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    used, fallback = "edge-tts", None
    if key:
        for attempt in range(1, ELEVENLABS_ATTEMPTS + 1):
            try:
                words = (joined_voice(parts, mp3_path, key, voice_id, speed) if parts
                         else elevenlabs_voice(text, mp3_path, key, voice_id, speed))
                used = "elevenlabs"
                break
            except ElevenLabsError as exc:
                if exc.retry and attempt < ELEVENLABS_ATTEMPTS:
                    time.sleep(2)
                    continue
                warn(f"ElevenLabs failed ({exc}); falling back to edge-tts for this voice-over")
                fallback = str(exc)[:200]
                break
    elif not _said_no_key:
        print("--- tts: ELEVENLABS_API_KEY not set: edge-tts voice", file=sys.stderr, flush=True)
        _said_no_key = True
    if used == "edge-tts":
        words = [] if spoken is not None else None
        edge_voice(text, mp3_path, words)
    if spoken is not None:
        spoken[:] = words or []
    if engine is not None:
        engine.update(used=used, fallback=fallback)
    if not (parts and used == "elevenlabs"):   # joined_voice recorded each part
        costs.record_tts(used, len(text))      # ElevenLabs bills the characters sent (app/costs.py)
    return media_duration(mp3_path)


def one_voice(voices, stand_in, again):
    """ElevenLabs failed on a scene: the whole video is said by the stand-in ("voice_stand_in" in settings.json, a Pocket
    voice, free: Estelle, chosen by the user 2026-12-22), so that its voice does not change on the way. `again(made)`
    says one voice-over with it. Returns the voices; the stand-in down too: those there were."""
    failed = next((v["engine"]["fallback"] for v in voices if v["engine"].get("fallback")), None)
    if not failed or not stand_in or any((v.get("how") or {}).get("pocket") for v in voices):
        return voices
    said = []
    for made in voices:
        new = again(made)
        said.append(new)
        if new["engine"].get("used") != "pocket":
            warn("the stand-in voice failed too: the voices already made are kept")
            return voices
    for new in said:
        new["engine"]["fallback"] = f"ElevenLabs: {failed}"[:200]
    return said


def voice_report(scenes, warnings):
    """For render_manifest.json: the video's voice engine from its scenes' "voice_engine" ("elevenlabs",
    "pocket", "edge-tts", "mixed" when they differ, None when no voice was made, e.g. a dry run). Adds a warning
    to `warnings` for the scenes where the channel's voice failed and edge-tts stood in ("voice_fallback")."""
    engines = {scene["voice_engine"] for scene in scenes if scene.get("voice_engine")}
    fell_back = [str(scene["scene_id"]) for scene in scenes if scene.get("voice_fallback")]
    if fell_back:
        own = "Pocket" if any(str(scene.get("voice_fallback")).startswith("Pocket") for scene in scenes) else "ElevenLabs"
        warnings.append(f"voice: {own} failed for scene(s) {', '.join(fell_back)}, {'the Pocket voice' if engines == {'pocket'} else 'edge-tts'} stood in"
                        + (" (mixed voices in the video)" if len(engines) > 1 else ""))
    return "mixed" if len(engines) > 1 else next(iter(engines), None)
