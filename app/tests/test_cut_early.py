"""
A drawing stopped at its step k shows nothing of the steps after: the race of the storm ran to its end, then again in the next scene; « Sans gâteau : 30 » stood under 50 grey dots; the point
of the wave was picked out before anyone spoke of it (trials of 2026-12-27). Each drawing of the engine, cut, is compared with the whole one just before its next step. No LLM, no network.
    python app/tests/test_cut_early.py
"""

import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(os.path.dirname(HERE)), HERE]

import test_drawn_pieces as pieces  # noqa: E402
from test_true_drawings import EXAMPLES  # noqa: E402

from app.pieces import placed  # noqa: E402

renderer = pieces.renderer


def scene(kind, state):
    return {"scene_id": "1", "narration_text": " ".join(f"mot{i}" for i in range(40)), "duration_sec": 14, "show": {"piece": kind, "state": state}}


def page_for(kind, state):
    given = scene(kind, state)
    steps = placed.steps_of(given)
    made = placed.brief(given, {"title": "Titre"}, [8 * i for i in range(len(steps))], steps).model_dump(mode="json")
    pieces.solve_layout(made, [], "focus")
    data = renderer.page_data(made, 60, None, layout="focus", style=renderer.channel_style("breeze_(math)"))
    data["events"] = made["actions"]
    return renderer.build_page(data), [a["at"] for a in made["actions"]]


def main():
    from PIL import Image, ImageChops
    from playwright.sync_api import sync_playwright
    problems = []
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as folder:
        page = playwright.chromium.launch().new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})

        def picture(html, at):
            path = os.path.join(folder, "x.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            renderer.open_scene(page, path)
            page.evaluate(f"window.seek({at})")
            return Image.open(io.BytesIO(page.screenshot())).convert("RGB").resize((960, 540))
        examples = {**EXAMPLES, "POPULATION": {**EXAMPLES["POPULATION"], "groups": [*EXAMPLES["POPULATION"]["groups"], {"id": "b", "label": "Guéris", "count": 20, "color": "#16A34A"}]}}
        for kind, state in examples.items():
            whole, times = page_for(kind, state)
            for k in range(1, len(times)):
                at = times[k] - 0.05
                gap = ImageChops.difference(picture(page_for(kind, {**state, "upto": k})[0], at), picture(whole, at)).convert("L").point(lambda v: 255 if v > 40 else 0)
                share = gap.histogram()[255] / (960 * 540)
                if share > 0.002:
                    problems.append(f"{kind} stopped at step {k}: {share:.1%} of the screen is not what it shows there")
    print(("PASS" if not problems else "FAIL") + "  a drawing stopped early shows nothing of what comes next")
    for problem in problems:
        print(f"      problem: {problem}")
    return not problems


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
