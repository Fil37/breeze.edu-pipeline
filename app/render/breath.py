"""
The pauses between the sentences of a voice-over (the user, 2026-12-27: « il lit le texte comme une grosse phrase »). Measured on 34 recordings: 0.25 s between two
sentences, 0.10 s at the least, whatever the punctuation sent: short sentences were heard as one. The pause is lengthened in the recording itself, so it costs nothing and
the voices already paid for get it too; the words said after it are timed later by as much, and the pictures follow.

  breathe(made)     made: a voice of agent010 ({"audio", "spoken": [(seconds, word)], ...}); returns the seconds added
"""
import re
import subprocess
import sys

import numpy as np

PAUSES = (("?", 0.9), (".", 0.6), ("!", 0.6), ("…", 0.6), (":", 0.4), (";", 0.4))      # seconds of silence wanted after a word that ends so
QUIET = 0.012          # of full scale, over 10 ms: silence
RATE = 44100


def wanted(word, after):
    """The silence wanted after this word; a sign written apart (« programme ? ») is a word of its own, or the start of the next one."""
    end = str(word).rstrip("»\"') ")[-1:]
    if after is not None and re.fullmatch(r"[?!:;.…»]+", str(after).strip()):
        return 0
    return dict(PAUSES).get(end, 0)


def gaps(sound, spoken):
    """[(sample where silence is added, how many samples, index of the first word after it)]"""
    step, out = RATE // 100, []
    for i in range(len(spoken) - 1):
        want = wanted(spoken[i][1], spoken[i + 1][1])
        a, b = int(spoken[i][0] * RATE), int((spoken[i + 1][0] + 0.06) * RATE)
        if not want or b - a < 4 * step:
            continue
        level = np.array([np.sqrt((sound[k:k + step] ** 2).mean()) for k in range(a, min(b, len(sound)) - step, step)])
        if not len(level):
            continue
        best, start = (0, None), None
        for k, quiet in enumerate([*(level < QUIET), False]):      # the longest silence between the two words
            if quiet and start is None:
                start = k
            elif not quiet and start is not None:
                best, start = max(best, (k - start, start)), None
        if best[1] is None:                          # no silence at all: never cut inside a sound
            continue
        missing = int(want * RATE) - best[0] * step
        if missing > 0:
            out.append((a + (best[1] + best[0] // 2) * step, missing, i + 1))
    return out


def breathe(made):
    """Never raises: a voice whose pauses cannot be lengthened stays as it is."""
    try:
        spoken = [(float(t), w) for t, w in made["spoken"]]
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", made["audio"], "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], capture_output=True, check=True).stdout
        sound = np.frombuffer(raw, np.int16) / 32768
        added = gaps(sound, spoken)
        if not added:
            return 0.0
        parts, at = [], 0
        for where, samples, _ in added:
            parts += [sound[at:where], np.zeros(samples)]
            at = where
        whole = (np.concatenate([*parts, sound[at:]]) * 32767).astype(np.int16)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-b:a", "192k", made["audio"]], input=whole.tobytes(), check=True)
        made["spoken"][:] = [(t + sum(n for _, n, first in added if i >= first) / RATE, w) for i, (t, w) in enumerate(spoken)]
        return sum(n for _, n, _ in added) / RATE
    except Exception as exc:  # noqa: BLE001
        print(f"--- render: pauses not lengthened ({type(exc).__name__}: {exc})", file=sys.stderr, flush=True)
        return 0.0
