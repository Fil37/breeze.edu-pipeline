"""
Check the Pocket TTS voice (app/pocket_voice.py, app/tts_manager.py), offline, Pocket itself stubbed:
  1. the French goes to one voice, the German to the other, joined with word times in order; the cost is recorded free
  2. the two voices come out at the same loudness
  3. the voice-over is reused the next time
  4. Pocket failing: the channel's edge-tts voices speak, the video says so, and that voice-over is not kept
  5. word times: a word not heard is placed between its neighbours, never going back
  6. the description names Kyutai only when Pocket spoke
  7. the German channel uses it

  .venv/bin/python app/tests/test_pocket_voice.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import numpy as np                                                     # noqa: E402

from app import costs, pocket_voice, pronunciation, tts_manager         # noqa: E402
from app.agent import agent007_metadatagenerator as agent007               # noqa: E402

VOICES = {"fr": "estelle", "de": "juergen"}
FOREIGN = {"language": "de", "words": []}
TEXT = "On dit « Ich sehe den Mann. » et pas autre chose."
results = []


def check(label, good, detail=""):
    results.append(good)
    print(f'{"PASS" if good else "FAIL"}  {label}' + ("" if good else f"\n      {detail}"))


def tone(path, level):
    raw = (level * np.sin(np.arange(24000) * 0.05)).astype(np.float32).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "24000", "-ac", "1", "-i", "-", path], input=raw, check=True)


asked = []


def fake_speak(parts, voices, folder):
    asked.append((parts, voices))
    made = []
    for i, (text, language) in enumerate(parts):
        path = os.path.join(folder, f"part{i}.wav")
        tone(path, 0.4 if language == "fr" else 0.1)
        made.append((path, pronunciation.filled_times(text.split(), [None] * len(text.split()), 1.0)))
    return made


def broken(*_):
    raise pocket_voice.PocketError("not installed")


def edge(text, mp3_path, words=None, voice=None, rate=None):
    tone(mp3_path, 0.3)
    words[:] = [(0.1, text.split()[0])]


saved = pocket_voice.speak, tts_manager.edge_voice
try:
    with tempfile.TemporaryDirectory() as folder:
        cache, out = os.path.join(folder, "cache"), os.path.join(folder, "a.mp3")
        pocket_voice.speak, tts_manager.edge_voice = fake_speak, edge

        def say(spoken, engine):
            return tts_manager.cached_voice(TEXT, out, spoken, engine, "v", 0.9, FOREIGN, {"voice": "x"}, cache, VOICES)
        costs.PENDING.clear()
        spoken, engine = [], {}
        duration = say(spoken, engine)
        times = [at for at, _ in spoken]
        check("1. each language its voice, word times in order, free",
              [language for _, language in asked[0][0]] == ["fr", "de", "fr"] and asked[0][1] == VOICES
              and times == sorted(times) and times[-1] < duration and engine == {"used": "pocket", "fallback": None}
              and {r["engine"] for r in costs.PENDING} == {"pocket"}, (asked, spoken, duration, engine, costs.PENDING))
        samples, third = tts_manager.pcm(out), 44100
        levels = [float(np.sqrt(np.mean(samples[int(at * third):int((at + 0.5) * third)] ** 2))) for at in (0.2, 1.4, 2.6)]
        check("2. same loudness", max(levels) / min(levels) < 1.1, levels)
        again, engine = [], {}
        say(again, engine)
        check("3. reused", len(asked) == 1 and engine.get("used") == "pocket" and engine.get("reused") and again == spoken, (engine, again))

        pocket_voice.speak = broken
        TEXT += " Voilà."
        stderr, sys.stderr = sys.stderr, open(os.devnull, "w", encoding="utf-8")
        try:
            engine = {}
            kept = len(os.listdir(cache))
            say([], engine)
        finally:
            sys.stderr.close()
            sys.stderr = stderr
        warnings = []
        tts_manager.voice_report([{"scene_id": 1, "voice_engine": engine["used"], "voice_fallback": engine["fallback"]}], warnings)
        check("4. failing: edge-tts speaks, said, not kept", engine["used"] == "edge-tts" and "not installed" in engine["fallback"]
              and warnings and warnings[0].startswith("voice: Pocket failed for scene(s) 1") and len(os.listdir(cache)) == kept,
              (engine, warnings))
finally:
    pocket_voice.speak, tts_manager.edge_voice = saved
    costs.PENDING.clear()

def made(name, used="elevenlabs", fallback=None, pocket=None):
    return {"name": name, "engine": {"used": used, "fallback": fallback}, "how": {"pocket": pocket}}


asked_again = []


def by_pocket(voice):
    asked_again.append(voice["name"])
    return made(voice["name"], "pocket", pocket=VOICES)


down = [made("1"), made("2", "edge-tts", "HTTP 401 quota"), made("3")]
whole, warnings = tts_manager.one_voice(down, {"fr": "estelle"}, by_pocket), []
engine = tts_manager.voice_report([{"scene_id": v["name"], "voice_engine": v["engine"]["used"], "voice_fallback": v["engine"]["fallback"]} for v in whole], warnings)
check("6. ElevenLabs down on one scene: the whole video by the stand-in, said",
      asked_again == ["1", "2", "3"] and engine == "pocket" and len(warnings) == 1 and "the Pocket voice stood in" in warnings[0], (asked_again, warnings))
stderr, sys.stderr = sys.stderr, open(os.devnull, "w", encoding="utf-8")
kept = tts_manager.one_voice(down, {"fr": "estelle"}, lambda v: made(v["name"], "edge-tts", "Pocket: x"))
sys.stderr.close()
sys.stderr = stderr
fine = [made("1"), made("2")]
check("7. nothing failed, no stand-in, or it fails too: the voices there were",
      kept is down and tts_manager.one_voice(fine, {"fr": "estelle"}, by_pocket) is fine and tts_manager.one_voice(down, None, by_pocket) is down
      and len(asked_again) == 3, (kept, asked_again))

filled = pronunciation.filled_times(["un", "deux", "trois", "quatre"], [0.5, None, 0.2, 1.5], 2.0)
check("5. missing word times", [w for _, w in filled] == ["un", "deux", "trois", "quatre"] and filled[0][0] == 0.5 and filled[3][0] == 1.5
      and 0.5 < filled[1][0] < filled[2][0] < 1.5, filled)

spoke = [agent007.all_credits([{"scene_id": 1, "voice_engine": used}], {"scenes": []}) for used in ("pocket", "elevenlabs")]
check("6. Kyutai named only when Pocket spoke", pocket_voice.CREDIT in spoke[0] and pocket_voice.CREDIT not in spoke[1], spoke)

with open(os.path.join(ROOT, "app", "schemas", "settings.json"), encoding="utf-8") as f:
    channels = json.load(f)["voice_by_channel"]
check("7. the German channel only", [c for c, v in channels.items() if v.get("pocket")] == ["breeze_(allemand)"]
      and channels["breeze_(allemand)"]["pocket"] == VOICES, channels)

sys.exit(0 if all(results) else 1)
