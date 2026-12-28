"""
A word heard wrong is said again, and the user has the last word (VOICE_CORRECTED, 2026-12-22, the user: « une validation de
ce que la voix dit pour éviter les mauvaises prononciations »). Before, app/pronunciation.py only listed the faults after the
render, on a folded list of the channel's page: nothing was corrected, and a publication was approved without a word of them.

  mend(voices)     each voice-over is listened to; one with a faulty word is made again, the word written as it sounds (else a
                   plain second take); the take with fewer faults is kept, and cached in the place of the first one. At
                   most TAKES_MAX new takes a scene and VIDEO_TAKES_MAX a video (ElevenLabs bills each one).
  respelled(...)   sounds -> a spelling a French voice reads that way ("kwɑ̃tɔm" -> "kouantome")
  set_word(...)    the user's own choice, kept in app/schemas/pronunciations.json and used by every later voice-over:
                   "say": {word: how to write it for the voice}; a word heard right is approved ("names", as before)
Never raises: a voice-over that cannot be mended stays as it was, and is reported.
"""

import json
import os
import re
import sys

from app import pronunciation

TAKES_MAX = 2
VIDEO_TAKES_MAX = 6
READ_ALIKE = 0.5         # one clear wrong sound costs 0.9 or more
SPELLED = {"ɛ̃": "in", "ɑ̃": "an", "ɔ̃": "on", "ã": "an", "ʃ": "ch", "ʒ": "j", "ɲ": "gn", "ŋ": "ngue", "u": "ou", "y": "u", "ø": "eu",
           "œ": "eu", "ə": "e", "ɛ": "è", "e": "é", "ɔ": "o", "ʁ": "r", "ɐ": "a", "k": "k", "s": "ss"}
VOWEL_SOUNDS = pronunciation.VOWELS


def respelled(sounds):
    """["k","w","ɑ̃","t","ɔ","m"] -> "kouantome": letters a French voice cannot read another way."""
    out = ""
    for i, sound in enumerate(sounds):
        before, after = sounds[i - 1] if i else None, sounds[i + 1] if i + 1 < len(sounds) else None
        text = SPELLED.get(sound, sound)
        if sound == "s" and before not in VOWEL_SOUNDS:
            text = "s"
        elif sound == "ʃ" and after and after not in VOWEL_SOUNDS:
            text = "sh"                                        # "chl" is read "kl"
        elif sound == "g" and after in set("eɛiyøœ") | {"ɛ̃"}:
            text = "gu"
        elif sound in "nm" and before in VOWEL_SOUNDS and after not in VOWEL_SOUNDS:
            text = sound * 2 + ("e" if after else "")          # "an" would be read as one nasal vowel
        elif sound == "i" and before in VOWEL_SOUNDS:
            text = "ï"
        out += text
    if sounds and sounds[-1] not in VOWEL_SOUNDS and not out.endswith("e"):
        out += "e"                                               # the last consonant is said
    return out


def reads_as(spelling, sounds, phonemes=None):
    """Is `spelling` read with these sounds (« pole » for « pôle » is near enough)? A spelling that is not is never sent to the voice (2026-12-28: « lini »)."""
    try:
        phonemes = phonemes or pronunciation.load_phonemes()
        ipa = pronunciation.said_gn(spelling, "".join(phonemes(spelling, "fr")), True)
        if "(" in ipa:                                           # read as an English word (« magnétike »)
            return False
        read = [(s, 0) for s in pronunciation.sounds(ipa) if s != "ə"]
        return bool(read) and pronunciation.compare([{"sounds": [s for s in sounds if s != "ə"]}], read)[0]["cost"] < READ_ALIKE
    except Exception:                                            # noqa: BLE001 - not proven: the word stays as it is
        return False


def load(path=None):
    try:
        with open(path or pronunciation.APPROVED, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def say_words(path=None):
    """{word in lower case: how the user wants it written for the voice}."""
    say = load(path).get("say")
    return {k: v for k, v in say.items() if isinstance(v, str) and v} if isinstance(say, dict) else {}


def word_pattern(word):
    return re.compile(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", re.IGNORECASE)


def with_say(text, say=None):
    """`text` with the user's words written as they are said."""
    for word, spelling in (say_words() if say is None else say).items():
        text = word_pattern(word).sub(lambda _: spelling, text)
    return text


def say_used(text, path=None):
    """The user's words present in `text`: part of the voice cache's key, so a new choice remakes the voice-over."""
    return {w: s for w, s in say_words(path).items() if word_pattern(w).search(text)}


WORD = re.compile(r"[^\W\d_][\w'’ -]{0,38}")


def set_word(word, say=None, sounds=None, path=None):
    """The user's choice for a word: `say` (how to write it for the voice), or `sounds` (what was heard is right).
    Returns why it is refused, or None."""
    path = path or pronunciation.APPROVED
    word = " ".join(str(word or "").split())
    if not WORD.fullmatch(word):
        return "not a word"
    data = load(path)
    if say is not None:
        say = " ".join(str(say).split())
        if not WORD.fullmatch(say):
            return "write it with letters, as it sounds"
        data.setdefault("say", {})[word.lower()] = say
        data.get("names", {}).pop(word.lower(), None)
    else:
        if not isinstance(sounds, str) or not 0 < len(sounds) <= 80:
            return "nothing was heard for this word"
        bare = re.sub(r"^[a-z]['’]", "", word.lower())
        data.setdefault("names", {})[bare] = {"sounds": sounds}
    data.setdefault("names", {})
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(temp, path)
    return None


def written_back(spoken, first):
    """The times of a take whose words were written as they sound, with the words of the first one: the drawings and the subtitles wait for
    « un » or « additionne », never for « in » or « adissionne » (part 2, 2026-12-24: four steps lost, 0.6 s late)."""
    if len(spoken) != len(first):
        return spoken
    return [(at, word) for (at, _), (_, word) in zip(spoken, first)]


def faults(result):
    return result.get("to_listen") or []


def mend(voices, check=None, make=None, store=None, reads=reads_as):
    """voices: [{"name", "audio", "text", "spoken" (list), "engine" (dict), "how" (generate_voice's arguments), "parts"}].
    Listens to them and says the faulty ones again; a better take replaces "audio" and "spoken" in place.
    Returns check_jobs' answer with "mended": [{"scene_id", "word", "heard"}] and "takes"."""
    from app import tts_manager
    check = check or pronunciation.check_jobs
    make = make or tts_manager.generate_voice
    store = store or tts_manager.store_voice
    checked = check([{k: v[k] for k in ("name", "audio", "parts")} for v in voices])
    if checked.get("status") != "checked":
        return checked
    results, mended, takes = checked["results"], [], 0
    for round_number in range(TAKES_MAX):
        tries = []
        for voice in voices:
            wrong = [f for f in faults(results.get(voice["name"], {})) if f.get("expected")]
            if not wrong or takes >= VIDEO_TAKES_MAX:
                continue
            text = voice["text"]
            if round_number == 0:                              # first the word as it sounds, then a plain second take
                for word in wrong:
                    spelling = respelled(word["expected"])
                    if reads(spelling, word["expected"]):
                        text = word_pattern(word["word"]).sub(lambda _: spelling, text)
            path, spoken, engine = f"{voice['audio']}.take{round_number}.mp3", [], {}
            takes += 1
            try:
                make(text, path, spoken, engine, **voice["how"])
            except Exception as exc:                             # noqa: BLE001 - the first take stays
                print(f"WARNING voice: scene {voice['name']} not said again ({repr(exc)[:150]})", file=sys.stderr, flush=True)
                continue
            if engine.get("used") == voice["engine"].get("used"):      # never another voice in the middle of a video
                tries.append((voice, path, spoken))
        if not tries:
            continue
        again = check([{"name": v["name"], "audio": path, "parts": v["parts"]} for v, path, _ in tries])
        if again.get("status") != "checked":
            break
        for voice, path, spoken in tries:
            old, new = results[voice["name"]], again["results"].get(voice["name"])
            if new is None or len(faults(new)) >= len(faults(old)):
                continue
            left = {f["word"] for f in faults(new)}
            mended += [{"scene_id": voice["name"], "word": f["word"], "heard": f["heard"]} for f in faults(old) if f["word"] not in left]
            results[voice["name"]] = new
            os.replace(path, voice["audio"])
            spoken = written_back(spoken, voice["spoken"])
            voice["spoken"][:] = spoken
            store(voice["text"], voice["audio"], spoken, voice["engine"], **voice["how"])
    return {**checked, "mended": mended, "takes": takes}
