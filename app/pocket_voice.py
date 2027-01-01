"""
Pocket TTS (Kyutai): a free voice that runs on this machine, for a channel with "pocket" in its voice_by_channel
(the German channel, user's choice of 2026-12-16: Estelle says the French, Juergen the German).

speak(parts, voices, folder) -> [(wav path, [(seconds, word)])], one per part. Raises PocketError: the caller
(app/tts_manager.py) then uses its stand-in voice.
  - Pocket needs PyTorch: it has an environment of its own (PYTHON below), and runs in a process of its own (this
    same file, --work), whose memory is free again before the browser starts.
  - It does not say when each word is spoken: app/pronunciation.py word_times() finds it by listening.
  - It reads digits badly: numbers are sent in words.
Install (once, 1.3 GB, then the models; tokenizers 1.0 breaks pocket-tts 4.0.1), from the project's folder:
    python3 -m venv app/instance/pocket_venv
    app/instance/pocket_venv/bin/pip install --extra-index-url https://download.pytorch.org/whl/cpu "torch==2.16.0+cpu" pocket-tts==4.0.1 tokenizers==0.23.3
    app/instance/pocket_venv/bin/python app/pocket_voice.py --download
"""

import json
import os
import subprocess
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYTHON = os.path.join(ROOT, "app", "instance", "pocket_venv", *(("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")))
MODELS = {"fr": "french", "de": "german"}
TIMEOUT_SEC = 600
CREDIT = "Voix : Pocket TTS, Kyutai (CC BY 4.0), https://huggingface.co/kyutai/pocket-tts"


class PocketError(RuntimeError):
    pass


def speak(parts, voices, folder):
    """parts: [(text as said, "fr" or "de")]; voices: {"fr": "estelle", "de": "juergen"}."""
    from app import pronunciation
    if not os.path.exists(PYTHON):
        raise PocketError("not installed (see app/pocket_voice.py)")
    jobs = []
    for i, (text, language) in enumerate(parts):
        if language not in MODELS or not voices.get(language):
            raise PocketError(f"no voice for the language {language!r}")
        said = " ".join(pronunciation.written_numbers(text, language).split())
        jobs.append({"text": said, "model": MODELS[language], "voice": voices[language],
                     "out": os.path.join(folder, f"part{i}.wav")})
    asked = os.path.join(folder, "jobs.json")
    with open(asked, "w", encoding="utf-8") as f:
        json.dump(jobs, f, ensure_ascii=False)
    try:
        done = subprocess.run([PYTHON, os.path.abspath(__file__), "--work", asked], capture_output=True, text=True,
                              timeout=TIMEOUT_SEC, env={**os.environ, "HF_HUB_OFFLINE": "1"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PocketError(repr(exc)[:200]) from exc
    if done.returncode:
        raise PocketError((done.stderr.strip().splitlines() or ["no message"])[-1][:200])
    times = pronunciation.word_times([{"audio": job["out"], "tokens": text.split(), "language": language}
                                      for job, (text, language) in zip(jobs, parts)])
    return [(job["out"], words) for job, words in zip(jobs, times)]


# --- the process of its own, in Pocket's environment

def work(asked):
    import numpy as np
    from pocket_tts import TTSModel
    with open(asked, encoding="utf-8") as f:
        jobs = json.load(f)
    models, states = {}, {}
    for job in jobs:
        name, voice = job["model"], job["voice"]
        model = models[name] = models.get(name) or TTSModel.load_model(language=name)
        if (name, voice) not in states:
            states[name, voice] = model.get_state_for_audio_prompt(voice)
        samples = np.asarray(model.generate_audio(states[name, voice], job["text"]).numpy()).reshape(-1)
        if not len(samples) or np.abs(samples).max() < 0.02:
            raise RuntimeError(f"silent audio for {job['text'][:60]!r}")
        with wave.open(job["out"], "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(model.sample_rate)
            out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def download():
    from pocket_tts import TTSModel
    for name, voice in (("french", "estelle"), ("german", "juergen")):
        TTSModel.load_model(language=name).get_state_for_audio_prompt(voice)
        print(name, voice, "ready")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--work"]:
        work(sys.argv[2])
    elif sys.argv[1:] == ["--download"]:
        download()
    else:
        print(__doc__)
