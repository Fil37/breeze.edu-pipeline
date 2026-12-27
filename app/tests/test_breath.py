"""The pauses between sentences (app/render/breath.py), a question that sounds like one, a word never cut between two pictures (the user, 2026-12-27)."""
import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app import series  # noqa: E402
from app.pieces import placed  # noqa: E402
from app.render import breath  # noqa: E402


def main():
    problems = []
    tone = lambda s: 0.3 * np.sin(2 * np.pi * 200 * np.arange(int(s * breath.RATE)) / breath.RATE)      # noqa: E731
    quiet = lambda s: np.zeros(int(s * breath.RATE))      # noqa: E731
    sound = np.concatenate([tone(0.5), quiet(0.2), tone(0.5), quiet(0.1), tone(0.5), tone(0.5)])
    spoken = [(0.0, "Un."), (0.7, "Deux"), (0.95, "?"), (1.3, "Trois."), (1.8, "Collé.")]
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "v.mp3")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(breath.RATE), "-ac", "1", "-i", "-", path], input=(sound * 32767).astype(np.int16).tobytes(), check=True)
        made = {"audio": path, "spoken": list(spoken)}
        added = breath.breathe(made)
        times = [t for t, _ in made["spoken"]]
        if not 1.0 < added < 1.4 or abs(times[1] - 1.1) > 0.08 or abs(times[-1] - 1.8 - added) > 0.01:
            problems.append(f"0.6 s after a sentence, 0.9 s after a question, nothing inside a sound: {added} {times}")
        if breath.breathe(made) > 0.15:
            problems.append("pauses added twice")
        if breath.breathe({"audio": os.path.join(folder, "none.mp3"), "spoken": list(spoken)}) != 0:
            problems.append("a missing recording stops the video")
    for given, wanted in (("Comment le processeur lit un programme ?", "Comment est-ce que le processeur lit un programme ?"), ("Pourquoi un ballon monte ?", "Pourquoi est-ce qu'un ballon monte ?"),
                          ("Comment le processeur lit-il ?",) * 2, ("Comment écrire un nombre ?",) * 2, ("Qui donne le rythme ?",) * 2):
        if series.spoken_question(given) != wanted:
            problems.append(f"question: {series.spoken_question(given)}")
    told = placed.join_told({"told": [{"step": 1, "say": "Voici les tiroirs vides. Quand l'"}, {"step": 2, "say": "ordre 1 s'exécute, il entre."}]})["told"]
    if [t["say"] for t in told] != ["Voici les tiroirs vides.", "Quand l'ordre 1 s'exécute, il entre."]:
        problems.append(f"a word cut between two pictures: {told}")
    for p in problems:
        print("problem:", p)
    print("FAIL" if problems else "PASS", "pauses, questions, words")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
