"""
The opening film of a demonstration: one generation, up to three shots, seen clear, then the drawing (2026-12-22). No network.
Run it: .venv/bin/python app/tests/test_opening_film.py
"""

import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.agent import agent004_visualbriefgenerator as agent004      # noqa: E402
from app.agent import agent010_html_renderer as agent010             # noqa: E402
from app.pieces import show                                          # noqa: E402
from app.render import footage as film                               # noqa: E402

SHOTS = ["an open computer tower, slow push-in", "the cooling fan slowing to a stop", "the bare metal chip in its socket"]
SCENE = {"scene_id": 1, "narration_text": "On ouvre un ordinateur. Sous le ventilateur, il y a un petit carré de métal. Dedans, des interrupteurs.",
         "film": {"shots": SHOTS, "over": "On ouvre un ordinateur. Sous le ventilateur, il y a un petit carré de métal."}}


def main():
    problems = []
    prompt = film.shots_prompt(SHOTS)
    if "exactly three shots" not in prompt or not all(s in prompt for s in SHOTS) or len(prompt) > film.PROMPT_MAX_CHARS or "no logos" not in film.shots_prompt(["x " * 400] * 3):
        problems.append(f"the prompt: {prompt}")
    if show.film_problem(SCENE, True) or not show.film_problem(SCENE, False) or not show.film_problem({**SCENE, "film": {"shots": SHOTS * 2, "over": "a"}}, True):
        problems.append("a right film is refused, or a wrong one passes")
    if not show.film_problem({**SCENE, "narration_text": SCENE["film"]["over"]}, True):
        problems.append("a film over the whole scene leaves nothing to the drawing")
    long = {**SCENE, "narration_text": SCENE["narration_text"] + " " + "Et voilà. " * 12 + "Fin.", "film": {**SCENE["film"], "over": SCENE["narration_text"] + " " + "Et voilà. " * 9}}
    if not show.film_problem(long, True) or show.film_problem(show.film_fitted(long), True) or not show.film_fitted(long)["film"]["over"].startswith(SCENE["narration_text"]):
        problems.append(f"a passage too long loses its film: {show.film_fitted(long)['film']}")
    if show.film_fitted(SCENE)["film"]["over"] != SCENE["film"]["over"]:
        problems.append("a right passage is changed")
    edited = {"narration_text": "Nous ouvrons enfin cet ordinateur. Dessous, un carré. On calcule, il reste immobile. Et là ?",      # the copy-edit's words
              "film": {"shots": SHOTS[:3], "over": "On ouvre. Un carré. On calcule."}}
    two = {**edited, "film": {**edited["film"], "over": "On ouvre. Un carré."}}
    if len(re.findall(r"[.]", show.film_fitted(edited)["film"]["over"])) != 3 or len(show.film_fitted(two)["film"]["shots"]) != 2:
        problems.append("the shots do not follow the sentences said over them")
    if "English" not in str(show.film_problem({**SCENE, "film": {**SCENE["film"], "shots": ["Un ordinateur ouvert sur un bureau"]}}, True)):
        problems.append("a shot written in French passes")
    kept = film.FOOTAGE_DIR, film.INDEX_PATH, agent004.skill_active
    with tempfile.TemporaryDirectory() as folder:
        film.FOOTAGE_DIR, film.INDEX_PATH = folder, os.path.join(folder, "index.json")
        made = []

        def make(query, prompt, key, spent=None):
            made.append(prompt)
            open(os.path.join(folder, "c.mp4"), "w", encoding="utf-8").close()
            index = film.load_index()
            index["clips"]["snapgen:u"], index["queries"][query] = {"source": "snapgen", "uuid": "u", "file": "c.mp4"}, "snapgen:u"
            film.save_index(index)
            return index["clips"]["snapgen:u"]
        try:
            os.environ.setdefault("SNAPGEN_API_KEY", "test")
            agent004.skill_active = lambda skill: False
            if agent004.opening_film(SCENE, make) or made:
                problems.append("a film is made without the user's agreement (the skill)")
            agent004.skill_active = lambda skill: True
            first, second = agent004.opening_film(SCENE, make), agent004.opening_film(SCENE, make)
            if len(made) != 1 or first["footage"] != {"clip": "snapgen:u", "over_words": 15} or second["footage"] != first["footage"]:
                problems.append(f"three shots take {len(made)} generation(s): {first}")
            if not film.clip_by_name("snapgen:u")["file"].endswith("c.mp4"):
                problems.append("the clip is not found again")

            def broken(*args, **kwargs):
                raise film.FootageError("down")
            if agent004.opening_film({**SCENE, "film": {**SCENE["film"], "shots": SHOTS[1:]}}, broken) != {}:
                problems.append("a failed generation costs the video")
        finally:
            film.FOOTAGE_DIR, film.INDEX_PATH, agent004.skill_active = kept
    spoken = [(k * 0.4, "mot") for k in range(40)]
    if agent010.film_length({"clip": "c", "over_words": 15}, spoken, 16) != 6.0 or agent010.film_length({"query": "ciel"}, spoken, 16) is not None \
            or agent010.film_length({"clip": "c", "over_words": 32}, spoken, 16) > film.FILM_SECONDS:
        problems.append("the film does not stop with its sentences, or outlasts its clip")
    events = [{"at": 0.2}, {"at": 3}, {"at": 9}]
    agent010.after_film(events, 5.6)
    if not 5.6 < events[0]["at"] < events[1]["at"] < events[2]["at"] == 9:
        problems.append(f"the drawing plays under the film: {events}")
    # A film a little shorter than its sentences: played once, its last picture held (looped, the first shot came back at 7 s, 2026-12-23).
    from app.render import video
    with tempfile.TemporaryDirectory() as folder:
        clip, frames = os.path.join(folder, "two.mp4"), os.path.join(folder, "frames")
        video.ffmpeg(["-f", "lavfi", "-i", "color=black:s=64x36:d=0.5:r=10", "-f", "lavfi", "-i", "color=white:s=64x36:d=0.5:r=10",
                      "-filter_complex", "[0][1]concat=n=2:v=1", clip], "test clip")
        count = film.cut_frames(clip, 1.5, frames, 10, 64, 36, video.ffmpeg, whole=1.0)
        from PIL import Image
        last = Image.open(os.path.join(frames, f"{count:05d}.jpg")).convert("L").getpixel((30, 18))
        if count != 15 or last < 200:
            problems.append(f"the opening film starts again: {count} pictures, the last one's light is {last}")
    if agent010.film_mark({"clip": "c"}) == agent010.film_mark({"clip": "d"}) or "|" not in agent010.film_mark({"clip": "c"}) \
            or agent010.film_mark(None) != "null":
        problems.append("the frames kept do not depend on the film and on the code that cuts it")
    print(("FAIL  " if problems else "PASS  ") + "the opening film: one generation, seen clear, then the drawing")
    for p in problems:
        print("      problem:", p)
    return not problems


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
