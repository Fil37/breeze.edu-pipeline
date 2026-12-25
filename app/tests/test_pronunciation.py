"""
Check app/pronunciation.py, offline, without the model (a false ear and false reference sounds):
  1. sounds(): lengths, stress and close variants; "ç" kept; readable() for a French reader
  2. the right sounds -> nothing reported; "ki" for "pi" in both listenings -> "pi", with its time
  3. heard wrong once only (an accident of the ear) -> not reported
  4. the ear hesitating between the two sounds -> not reported
  5. a German word said alone -> "isolated" even when right; in a sentence it is not
  6. a name -> "names"; approved, it is compared like any word
  7. numbers: "10 000", "1er", "2e"
  8. the model missing, or the process failing -> "not_checked", no exception
  9. report(): times in the video, an isolated word listed once, the plan's scene, the words counted
 10. said_parts gives what the voice is sent, German apart
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_pronunciation.py
"""

import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app import pronunciation as p                       # noqa: E402
from app.tts_manager import said_parts                   # noqa: E402

SAID = {"pi": "pi", "au": "o", "carré": "kaʁe", "den": "deːn", "ich": "ɪç", "sehe": "zeːə", "mann": "man", "alpöge": "alpoʒ",
        "voici": "vwasi"}
failures = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


def phonemes(text, language):
    return [SAID.get(w.lower(), w.lower()) for w in text.split()]


def ear(text, start=15):
    """What the ear would write: one sound every 5 frames."""
    return [(s, start + 5 * i) for i, s in enumerate(p.sounds(text))]


def judge(parts, first, second=None, sureness=None, approved=None):
    words = p.expected_words(parts, phonemes, approved)
    return p.verdict(words, p.compare(words, ear(first), sureness), p.compare(words, ear(second or first), sureness))


check("1 sounds", p.sounds("deːn") == ["d", "e", "n"] and p.sounds("ɪç") == ["i", "ç"] and p.sounds("nɔ̃bʁ") == ["n", "ɔ̃", "b", "ʁ"]
      and p.readable("kiokaʁe") == "kiokaré")
pi = [("pi au carré", "fr")]
check("2 right -> nothing", judge(pi, "piokaʁe")["to_listen"] == [])
wrong = judge(pi, "kiokaʁe")["to_listen"]
check("2 wrong consonant -> reported", [(w["word"], w["heard"], w["at"]) for w in wrong] == [("pi", "ki", 0.0)])
check("2 clearly wrong vowel -> reported", [w["word"] for w in judge(pi, "puokaʁe")["to_listen"]] == ["pi"])
check("3 wrong once only -> nothing", judge(pi, "kiokaʁe", "piokaʁe")["to_listen"] == [])
check("4 the ear hesitates -> nothing", judge(pi, "kiokaʁe", sureness=lambda s, f: 0.4)["to_listen"] == [])
alone = judge([("voici", "fr"), ("den", "de")], "vwasiden")
check("5 a German word alone", [w["word"] for w in alone["isolated"]] == ["den"] and not alone["to_listen"])
check("5 in a sentence", judge([("Ich sehe den Mann", "de")], "içzeədenman") == {"to_listen": [], "isolated": [], "names": []})
name = [("voici Alpöge", "fr")]
check("6 a name", [w["word"] for w in judge(name, "vwasialpœʒ")["names"]] == ["Alpöge"])
known = {"alpöge": "alpœʒ"}
check("6 approved", judge(name, "vwasialpœʒ", approved=known) == {"to_listen": [], "isolated": [], "names": []}
      and len(judge(name, "vwasialkœm", approved=known)["to_listen"]) == 1)
# « un » approved as « a » by mistake (2026-12-23): said right it was called wrong, then written « a » for the voice (parts 1 and 2)
wrong_un = p.expected_words([("cela vaut un", "fr")], lambda text, language: [{"cela": "səla", "vaut": "vo", "un": "œ̃"}[w] for w in text.split()], {"un": "a"})
slot = lambda heard: [{"cost": 0.0, "heard": "", "frame": 0}] * 2 + [{"cost": 1.0, "heard": heard, "frame": 0}]      # noqa: E731
check("6 an approval forbids nothing", p.verdict(wrong_un, slot("ɛ̃"), slot("ɛ̃"))["to_listen"] == [] and wrong_un[2]["alone"] is None
      and len(p.verdict(wrong_un, slot("ka"), slot("ka"))["to_listen"]) == 1)
with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "names.json")
    p.approve("Alpöge", "alpœʒ", path)
    check("6 approve() is read back", p.approved_names(path) == known and p.approved_names(path + "x") == {})
check("7 decimals", p.written_numbers("entre 0 et 3,3 volts", "fr").split() == "entre zéro et trois virgule trois volts".split()
      and p.written_numbers("3.3 volts, 5 %.", "fr").split() == ["trois", "virgule", "trois", "volts,", "cinq", "pour", "cent."]
      and "Komma" in p.written_numbers("2,5 Liter", "de") and "virgule" not in p.written_numbers("le 12.11.2026", "fr"))
check("7 numbers", p.written_numbers("10 000 euros", "fr").split() == ["dix", "mille", "euros"]
      and p.written_numbers("le 1er", "fr").split() == ["le", "premier"] and "deuxième" in p.written_numbers("le 2e zéro", "fr"))
model, run = p.MODEL, subprocess.run
p.MODEL = "/nowhere"
check("8 no model", p.check_jobs([])["status"] == "not_checked")
p.MODEL = __file__
try:
    subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "boom")
    failed = p.check_jobs([])
    def late(*a, **k):
        raise subprocess.TimeoutExpired("x", 1)
    subprocess.run = late
    check("8 failure and timeout", failed == {"status": "not_checked", "reason": "boom"} and p.check_jobs([])["status"] == "not_checked")
finally:
    p.MODEL, subprocess.run = model, run
one = lambda word, at: {"word": word, "heard": "x", "sounds": "x", "at": at}
checked = {"status": "checked", "results": {"1": {"to_listen": [one("pi", 2.0)], "isolated": [one("den", 1.0)], "names": [], "words": 5},
                                            "plan": {"to_listen": [], "isolated": [one("den", 3.0)], "names": [], "words": 4}}}
made = p.report(checked, [{"scene_id": 1, "start_sec": 0.0}, {"scene_id": "plan", "start_sec": 10.0}, {"scene_id": 2, "start_sec": 20.0}])
check("9 report", made["words"] == 9 and made["to_listen"][0]["times"] == [2.0] and [x["times"] for x in made["isolated"]] == [[1.0, 13.0]]
      and p.report({"status": "not_checked", "reason": "r"}, []) == {"status": "not_checked", "reason": "r"})
check("10 said_parts", said_parts("On dit « Ich sehe den Mann. » ici", {"language": "de"}) == [("On dit", "fr"), ("Ich sehe den Mann.", "de"), ("ici", "fr")]
      and said_parts("x = 2") == [("ixe égal 2", "fr")])
print("\nall passed" if not failures else f"\n{len(failures)} failed")
sys.exit(1 if failures else 0)
