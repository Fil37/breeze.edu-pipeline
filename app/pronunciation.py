"""
Does the voice say the words of the text? (user request 2026-12-16). check_jobs(jobs) -> the words to listen to.

A speech-to-text guesses the likely word, so it hides a wrong sound. Here a phoneme recogniser (wav2vec2-xlsr-53-espeak,
no language model) writes the sounds it hears, and they are aligned with the sounds expected (espeak-ng, corrected by
LEXICON). A word is reported only when the fault is heard twice: at normal speed, and slowed down.
  - It never blocks a render: the model missing, a crash or a timeout give {"status": "not_checked", "reason"}.
  - It runs in a process of its own (main), so its 1 GB of memory is free again before the browser starts.
  - A German word said alone is always "isolated" (to listen to): on a word that short the ear itself mixes up "e" and
    "i" (it heard "diin" for "den" on a native speaker's recording too).
  - A proper name has no reference: it is in "names" until someone who listened approves what was heard
    (app/schemas/pronunciations.json): python -m app.pronunciation --approve "Alpöge" "alpœʒ"
It does not judge the accent, the tone or the pace. Measured on 2026-12-16 and limits: README, "Pronunciation check".
The model (355 MB, not committed): app/assets/pronunciation/README.md.
"""

import functools
import threading
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, "app", "assets", "pronunciation", "ear.int8.onnx")
VOCAB = os.path.join(ROOT, "app", "assets", "pronunciation", "vocab.json")
APPROVED = os.path.join(ROOT, "app", "schemas", "pronunciations.json")
CACHE = os.path.join(ROOT, "app", "instance", "pronunciation_cache")
VERSION = 4                 # part of the cache key: change it with the rules below
TIMEOUT_SEC = 900
RATE, FRAMES_PER_SEC, PAD_SEC = 16000, 50.0, 0.3
SLOW = 0.85                 # the second listening
VOWEL = 0.9                 # a clear wrong vowel ("ou" for "i")
FAULT = 0.8                 # cost from which a word is reported (one clear wrong consonant costs 1)
SURE = 3.0                  # log-probability gap from which the ear is sure of what it heard instead

NASAL = "̃"
SAME = {"ɾ": "ʁ", "r": "ʁ", "ɹ": "ʁ", "ʀ": "ʁ", "ɑ": "a", "œ" + NASAL: "ɛ" + NASAL, "ɜ": "ɐ", "ɚ": "ɐ", "ɪ": "i", "ʊ": "u",
        "ʏ": "y", "ɥ": "y", "j": "i", "w": "u"}
NASALS = {v + NASAL for v in "ɛaɔɑoe"}
VOWELS = set("aeiouyøœəɛɔɐʌæɒɨ") | NASALS
NEAR = (set("øœəeɛ"), set("oɔ"), set("aɐʌæɒə"))          # vowels the ear does not tell apart surely
VOICED = {frozenset(pair) for pair in ("pb", "td", "kg", "fv", "sz", "ʃʒ", "çʃ", "xç")}
# Words espeak-ng says wrong: the reference, corrected for every channel.
LEXICON = {"fr": {"rythme": "ʁitm", "rythmes": "ʁitm", "logarithme": "logaʁitm", "logarithmes": "logaʁitm",
                  "logarithmique": "logaʁitmik", "huitième": "yitiɛm", "huit": "yit", "mille": "mil", "question": "kɛstiɔ̃",
                  "jésus-christ": "ʒezykʁi"},
           "de": {"der": "deɐ", "er": "eɐ", "wer": "veɐ", "heute": "hɔytə"}}
CAPITALS_NOT_NAMES = set("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())
SPELLING = [("ɛ̃", "in"), ("ɑ̃", "an"), ("ɔ̃", "on"), ("ã", "an"), ("ʃ", "ch"), ("ʒ", "j"), ("ɲ", "gn"), ("ŋ", "ng"), ("u", "ou"),
            ("y", "u"), ("ø", "eu"), ("œ", "eu"), ("ə", "e"), ("ɛ", "è"), ("e", "é"), ("ɔ", "o"), ("ɐ", "a"), ("ʁ", "r"),
            ("ç", "ch"), ("x", "ch")]


def sounds(ipa):
    """"nɔ̃bʁ" -> ["n", "ɔ̃", "b", "ʁ"]: one entry per sound, lengths and stress dropped, close variants merged."""
    ipa = unicodedata.normalize("NFD", ipa).replace("ç", "ç").replace("ɡ", "g")
    out = []
    for char in re.sub(r"\([a-z-]+\)|[ˈˌːˑʲʰ̩̯͡\-‿0-9.\s]", "", ipa):
        if char == NASAL and out:
            out[-1] += char
        elif not unicodedata.combining(char):
            out.append(char)
    return [SAME.get(sound, sound) for sound in out]


FRENCH_SOUNDS = set("aeiouyøœəɛɔ" + "pbtdkgfvszʃʒmnɲŋlʁ") | NASALS


def said_gn(token, ipa, everywhere=False):
    """espeak-ng says the plural « lignes » "linj", read here as « lini », while « ligne » is right ("liɲ"): a voice that said « lignes » well
    was "corrected" into « lini » (2026-12-28, Maxwell 1/4). At the end of a word: the one sound of « gn ». Inside (« magnétique »), "nj"
    and "ɲ" are both heard from good voices; `everywhere`: for the word written again."""
    if "gn" not in token.lower():
        return ipa
    return re.sub("nj" if everywhere else "nj(?![ˈˌaeiouyøœəɛɔɑ])", "ɲ", ipa)


def spoken_alone(ipa):
    """A French word's sounds, from which it may be written again for the voice; None for a word espeak-ng reads as English
    ("firmware", said right in French, came back as « famouée » on 2026-12-22): the user decides for those."""
    found = sounds(ipa)
    return found if found and "(" not in ipa and set(found) <= FRENCH_SOUNDS else None


def readable(heard):
    """Sounds as a French reader would spell them: "kiokaʁe" -> "kiokaré" (a hint, not a transcription)."""
    text = "".join(heard) if not isinstance(heard, str) else heard
    return "".join(next((to for sound, to in SPELLING if sound == s), s) for s in sounds(text))


def substitution(expected, heard):
    """What hearing one sound for another costs: 0 the same, about 1 a wrong consonant."""
    if expected == heard:
        return 0.0
    if expected in NASALS and heard in NASALS:
        return 0.4 if "ɔ" + NASAL in (expected, heard) else 0.1
    if expected in VOWELS and heard in VOWELS:
        return 0.1 if any(expected in near and heard in near for near in NEAR) else VOWEL
    if {expected, heard} == {"ʁ", "ɐ"}:                    # German final -er, said or swallowed
        return 0.1
    if frozenset((expected, heard)) in VOICED:
        return 0.45
    return 1.3 if (expected in VOWELS) != (heard in VOWELS) else 1.0


def missing(sound):
    """What a sound not heard costs (a final consonant or a schwa is often barely said)."""
    return 0.15 if sound == "ə" else 0.5 if sound in VOWELS else 0.45 if sound in "tdʁlhzn" else 0.8


def written_numbers(text, language):
    """Numbers in words, as the voice says them: "10 000" is one number, "1er" is "premier"."""
    from num2words import num2words
    text = re.sub(r"(?<=\d)[   ](?=\d{3}(?!\d))", "", text)
    if language == "fr":
        text = re.sub(r"\b1er\b", "premier", re.sub(r"\b1re\b", "première", text))
        text = re.sub(r"\b(\d+)(?:e|ème|eme)\b", lambda m: num2words(int(m[1]), lang="fr", to="ordinal"), text)
    # 3,3 and 3.3 are one number with its comma said, 5 % is said too (Pocket was sent « trois . trois » and « % », 2026-12-22)
    comma, percent = ("Komma", "Prozent") if language == "de" else ("virgule", "pour cent")
    text = re.sub(r"(?<![\d.,])(\d+)[.,](\d+)(?![.,]?\d)", rf"\1 {comma} \2", text)
    text = re.sub(r"(?<=\d)\s*%", f" {percent}", text)
    text = re.sub(r"\d+", lambda m: f" {num2words(int(m[0]), lang=language).replace('-', ' ')} ", text)
    return re.sub(r"\s+([.,])", r"\1", text)


def expected_words(parts, phonemes, approved=None):
    """[(text, language)] -> [{"word", "sounds", "language", "isolated", "name"}], in the order they are said."""
    words = []
    for text, language in parts:
        foreign, language = language != "fr", language or "fr"
        sentence_start, part = True, []
        for chunk in re.split(r"([.,;:!?«»…()]+)", written_numbers(text.replace("’", "'"), language)):
            tokens = [w for w in chunk.split() if re.search(r"\w", w)]
            if not tokens:
                sentence_start = sentence_start or any(mark in chunk for mark in ".!?")
                continue
            said = phonemes(" ".join(tokens), language)
            if len(said) != len(tokens):           # espeak-ng joined or split words: one by one
                said = ["".join(phonemes(token, language)) for token in tokens]
            for token, ipa in zip(tokens, said):
                key, bare = token.lower(), re.sub(r"^[a-zA-Z]'", "", token)
                name = language == "fr" and not sentence_start and bare[:1].isupper() and bare.lower() not in CAPITALS_NOT_NAMES
                known = (approved or {}).get(bare.lower())
                usual = LEXICON.get(language, {}).get(key) or (said_gn(token, ipa) if language == "fr" else ipa)
                part.append({"word": token, "language": language, "isolated": False, "name": name and not known,
                             "sounds": sounds(known or usual), "usual": sounds(usual) if known else None,
                             # said by itself, without the liaison of the next word ("écarts à": ekaʁz): what a new spelling is made from
                             # never from an approved hearing: « un » heard « a » and approved by mistake was then WRITTEN « a », and the
                             # voice said « cela vaut a » in two videos, one of them published (2026-12-24)
                             "alone": spoken_alone(LEXICON.get(language, {}).get(key) or said_gn(token, "".join(phonemes(token, language)), True))
                             if language == "fr" and not known else None})
                sentence_start = False
        if foreign and len(part) == 1:
            part[0]["isolated"] = True
        words += part
    return words


def heard_sounds(log_probs, names, blank):
    """The sounds the ear writes: [(sound, frame)]."""
    best, out, before = log_probs.argmax(-1), [], -1
    for frame, token in enumerate(best):
        if token != before and token != blank and not names[token].startswith("<"):
            out += [(sound, frame) for sound in sounds(names[token])]
        before = token
    return out


def compare(words, heard, sureness=None):
    """The heard sounds shared out between the words by the cheapest alignment: [{"cost", "heard", "frame"}] per word.
    `sureness`(expected sound, heard frame): the log-probability gap, so a hesitation of the ear costs less."""
    import numpy as np
    expected = [(sound, index) for index, word in enumerate(words) for sound in word["sounds"]]
    rows, columns = len(expected), len(heard)
    total, step = np.zeros((rows + 1, columns + 1)), np.zeros((rows + 1, columns + 1), int)
    for i in range(1, rows + 1):
        total[i, 0], step[i, 0] = total[i - 1, 0] + missing(expected[i - 1][0]), 1
    for j in range(1, columns + 1):
        total[0, j], step[0, j] = total[0, j - 1] + missing(heard[j - 1][0]), 2
    for i in range(1, rows + 1):
        for j in range(1, columns + 1):
            ways = (total[i - 1, j - 1] + substitution(expected[i - 1][0], heard[j - 1][0]),
                    total[i - 1, j] + missing(expected[i - 1][0]), total[i, j - 1] + missing(heard[j - 1][0]))
            step[i, j] = min(range(3), key=ways.__getitem__)
            total[i, j] = ways[step[i, j]]
    pairs, i, j = [], rows, columns
    while i or j:
        kind = step[i, j]
        pairs.append((i - 1 if kind != 2 else None, j - 1 if kind != 1 else None))
        i, j = i - (kind != 2), j - (kind != 1)
    result, last = [{"cost": 0.0, "heard": "", "frame": None} for _ in words], 0
    for i, j in reversed(pairs):
        last = expected[i][1] if i is not None else last
        if not result:
            break
        word = result[last]
        if j is not None:
            word["heard"] += heard[j][0]
            word["frame"] = heard[j][1] if word["frame"] is None else word["frame"]
        if i is None:
            word["cost"] += 0.6 * missing(heard[j][0])
        elif j is None:
            word["cost"] += missing(expected[i][0])
        else:
            cost = substitution(expected[i][0], heard[j][0])
            if cost >= 0.6 and sureness:
                cost *= min(1.0, max(0.0, sureness(expected[i][0], heard[j][1])) / SURE)
            word["cost"] += cost
    return result


def said_as_usual(word, listening):
    """An approved word said the way the dictionary says it is right too: the approval adds a way to say it, it forbids none."""
    heard = [(sound, 0) for sound in sounds(listening["heard"])]
    return bool(word.get("usual") and heard) and compare([{"sounds": word["usual"]}], heard)[0]["cost"] < FAULT


def verdict(words, normal, slow):
    """The two listenings -> {"to_listen", "isolated", "names"}: each {"word", "heard", "sounds", "at"} ("at": s in the voice)."""
    out = {"to_listen": [], "isolated": [], "names": []}
    for word, first, second in zip(words, normal, slow):
        found = {"word": word["word"], "heard": readable(first["heard"]), "sounds": first["heard"],
                 "at": round(max(0.0, (first["frame"] or 0) / FRAMES_PER_SEC - PAD_SEC), 1)}
        if word["isolated"]:
            out["isolated"].append(found)
        elif word["name"]:
            out["names"].append(found)
        elif min(first["cost"], second["cost"]) >= FAULT and not (said_as_usual(word, first) or said_as_usual(word, second)):
            out["to_listen"].append({**found, "expected": word.get("alone")})     # app/voice_mend.py says it again from them
    return out


def approved_names(path=APPROVED):
    try:
        with open(path, encoding="utf-8") as f:
            return {name.lower(): entry["sounds"] for name, entry in json.load(f)["names"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def approve(name, heard, path=APPROVED):
    """Someone listened and agrees with what was heard for `name`: the reference from now on."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {"names": {}}
    data["names"][name.lower()] = {"sounds": heard}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)


# --- the process of its own: the model and espeak-ng

def load_ear():
    """(listen(audio path, tempo) -> log-probabilities, token names, blank id)"""
    import numpy as np
    import onnxruntime
    with open(VOCAB, encoding="utf-8") as f:
        vocab = json.load(f)
    session = onnxruntime.InferenceSession(MODEL, providers=["CPUExecutionProvider"])

    def listen(path, tempo=1.0):
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-af", f"atempo={tempo}", "-ar", str(RATE), "-ac", "1",
                              "-f", "s16le", "-"], capture_output=True, check=True).stdout
        samples = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        pad = np.zeros(int(PAD_SEC * RATE), np.float32)
        samples = np.concatenate([pad, samples, pad])
        samples = ((samples - samples.mean()) / np.sqrt(samples.var() + 1e-7)).astype(np.float32)
        return session.run(None, {"audio": samples[None]})[0][0]
    return listen, {number: token for token, number in vocab.items()}, vocab["<pad>"]


@functools.lru_cache(maxsize=1)
def load_phonemes():
    """phonemes(text, language) -> the IPA of each word, by espeak-ng.
    ESPEAK_ONCE (2027-01-01): started once per process. A second start frees the tables that the voice in use still reads:
    the program stopped at once, or read wrong sounds, one time in two on macOS and one in twelve on Windows (Linux hid
    it, its freed memory comes back at the same place). espeak-ng is not made for two threads either: one at a time."""
    import ctypes
    import espeakng_loader
    espeak = ctypes.CDLL(espeakng_loader.get_library_path())
    if espeak.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0) < 0:
        raise RuntimeError("espeak-ng did not start")
    espeak.espeak_TextToPhonemes.restype = ctypes.c_char_p
    turn = threading.Lock()

    def phonemes(text, language):
        rest, out = ctypes.c_char_p(text.encode()), []
        with turn:
            espeak.espeak_SetVoiceByName(language.encode())
            while rest.value:
                out.append((espeak.espeak_TextToPhonemes(ctypes.byref(rest), 1, 2) or b"").decode())
        return " ".join(out).split()
    return phonemes


def check_audio(path, parts, listen, names, blank, phonemes, approved):
    import numpy as np
    words, tokens = expected_words(parts, phonemes, approved), {}
    for number, token in names.items():
        found = sounds(token)
        if len(found) == 1:
            tokens.setdefault(found[0], []).append(number)
    listenings = []
    for tempo in (1.0, SLOW):
        log_probs = np.asarray(listen(path, tempo))

        def sureness(sound, frame):
            if sound not in tokens:
                return SURE
            around = log_probs[max(0, frame - 2):frame + 3]
            return float(log_probs[frame].max() - around[:, tokens[sound]].max())
        listenings.append(compare(words, heard_sounds(log_probs, names, blank), sureness))
    return {**verdict(words, *listenings), "words": len(words)}


def cache_path(path, parts, approved):
    with open(path, "rb") as f:
        key = hashlib.sha256(f.read())
    key.update(json.dumps([VERSION, parts, approved], sort_keys=True, ensure_ascii=False).encode())
    return os.path.join(CACHE, key.hexdigest()[:32] + ".json")


def work(jobs_path, out_path):
    with open(jobs_path, encoding="utf-8") as f:
        jobs = json.load(f)
    approved, tools, results = approved_names(), None, {}
    for job in jobs:
        cached = cache_path(job["audio"], job["parts"], approved)
        if os.path.exists(cached):
            with open(cached, encoding="utf-8") as f:
                results[job["name"]] = json.load(f)
            continue
        tools = tools or (*load_ear(), load_phonemes())
        results[job["name"]] = check_audio(job["audio"], job["parts"], *tools, approved)
        os.makedirs(CACHE, exist_ok=True)
        with open(cached, "w", encoding="utf-8") as f:
            json.dump(results[job["name"]], f, ensure_ascii=False)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False)


def time_work(jobs_path, out_path):
    with open(jobs_path, encoding="utf-8") as f:
        jobs = json.load(f)
    listen, names, blank = load_ear()
    phonemes, results = load_phonemes(), []
    for job in jobs:
        words = [{"sounds": sounds("".join(phonemes(written_numbers(token.replace("’", "'"), job["language"]), job["language"])))}
                 for token in job["tokens"]]
        found = compare(words, heard_sounds(listen(job["audio"]), names, blank)) if words else []
        results.append([None if f["frame"] is None else max(0.0, f["frame"] / FRAMES_PER_SEC - PAD_SEC) for f in found])
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f)


def filled_times(tokens, starts, duration):
    """[(seconds, token)], never going back: a token not heard (None) is placed between its neighbours by its length."""
    known, last = [], 0.0
    for i, start in enumerate(starts):
        if start is not None and last <= start <= duration:
            known.append((i, start))
            last = start
    if not known or known[0][0]:
        known.insert(0, (0, 0.0))
    known.append((len(tokens), duration))
    out = []
    for (i, start), (j, end) in zip(known, known[1:]):
        total, before = sum(len(t) + 1 for t in tokens[i:j]), 0
        for token in tokens[i:j]:
            out.append((round(start + (end - start) * before / total, 3), token))
            before += len(token) + 1
    return out


# --- what agent010 calls

def word_times(jobs):
    """When each word is said, for a voice that does not tell (app/pocket_voice.py). jobs: [{"audio", "tokens": the words
    said, "language"}] -> [[(seconds, token)]]. The ear missing or failing: placed by their length, less exact."""
    from app.tts_manager import media_duration
    starts = [[None] * len(job["tokens"]) for job in jobs]
    try:
        with tempfile.TemporaryDirectory() as folder:
            asked, answered = os.path.join(folder, "jobs.json"), os.path.join(folder, "times.json")
            with open(asked, "w", encoding="utf-8") as f:
                json.dump(jobs, f, ensure_ascii=False)
            subprocess.run([sys.executable, "-m", "app.pronunciation", "--times", asked, answered], cwd=ROOT,
                           capture_output=True, text=True, timeout=TIMEOUT_SEC, check=True)
            with open(answered, encoding="utf-8") as f:
                starts = json.load(f)
    except Exception as exc:                         # noqa: BLE001 - the voice is good, only its timing is guessed
        print(f"WARNING tts: word times guessed from the words' length ({repr(exc)[:150]})", file=sys.stderr, flush=True)
    return [filled_times(job["tokens"], found, media_duration(job["audio"])) for job, found in zip(jobs, starts)]


def check_jobs(jobs):
    """jobs: [{"name", "audio" (mp3), "parts": [(text as said, "fr" or "de")]}] -> {"status": "checked", "results": {name:
    {"to_listen", "isolated", "names", "words"}}}, or {"status": "not_checked", "reason"}. Never raises."""
    try:
        if not os.path.exists(MODEL):
            return {"status": "not_checked", "reason": "the model is not installed (app/assets/pronunciation/README.md)"}
        with tempfile.TemporaryDirectory() as folder:
            asked, answered = os.path.join(folder, "jobs.json"), os.path.join(folder, "results.json")
            with open(asked, "w", encoding="utf-8") as f:
                json.dump(jobs, f, ensure_ascii=False)
            done = subprocess.run([sys.executable, "-m", "app.pronunciation", "--work", asked, answered], cwd=ROOT,
                                  capture_output=True, text=True, timeout=TIMEOUT_SEC)
            if done.returncode:
                return {"status": "not_checked", "reason": (done.stderr.strip().splitlines() or ["no message"])[-1][:200]}
            with open(answered, encoding="utf-8") as f:
                return {"status": "checked", "results": json.load(f)}
    except Exception as exc:                         # noqa: BLE001 - a check never costs the video
        return {"status": "not_checked", "reason": repr(exc)[:200]}


def report(checked, scenes):
    """For render_manifest.json, once each scene's start is known: every word with its scene and its time in the video.
    An isolated word or a name said several times is listed once, with all its times."""
    if checked.get("status") != "checked":
        return {"status": "not_checked", "reason": checked.get("reason")}
    out = {"status": "checked", "words": 0, "to_listen": [], "isolated": [], "names": [],
           "mended": checked.get("mended") or [], "takes": checked.get("takes", 0)}
    for scene in scenes:
        result = checked["results"].get(str(scene.get("scene_id")))
        if not result:
            continue
        out["words"] += result["words"]
        for kind in ("to_listen", "isolated", "names"):
            for found in result[kind]:
                at = round((scene.get("start_sec") or 0) + found["at"], 1)
                same = next((x for x in out[kind] if kind != "to_listen" and x["word"] == found["word"]), None)
                if same:
                    same["times"].append(at)
                else:
                    out[kind].append({"scene_id": scene.get("scene_id"), "word": found["word"], "heard": found["heard"],
                                      "sounds": found["sounds"], "times": [at]})
    return out


def main():
    parser = argparse.ArgumentParser(description="Pronunciation check of the voice-overs")
    parser.add_argument("--work", nargs=2, metavar=("JOBS", "RESULTS"), help="used by check_jobs")
    parser.add_argument("--times", nargs=2, metavar=("JOBS", "TIMES"), help="used by word_times")
    parser.add_argument("--approve", nargs=2, metavar=("NAME", "SOUNDS"), help='a name listened to and right: "Alpöge" "alpœʒ"')
    args = parser.parse_args()
    if args.work:
        work(*args.work)
    elif args.times:
        time_work(*args.times)
    elif args.approve:
        approve(*args.approve)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
