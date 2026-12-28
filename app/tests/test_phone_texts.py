"""
Check the texts that stay still on the phone's video (title, « Prochaine vidéo », subtitles): inside the screen, clear of one another and of the drawing.
« Prochaine vidéo » was enlarged with the drawing: cut on both sides, across the magnet, and nothing said so (rehearsal of Maxwell, 2026-12-28).
Every ready drawing made for the phone is tried with the longest question a part may have.
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent010_html_renderer as page_of        # noqa: E402
from app.pieces import DRAWN                                   # noqa: E402
from test_drawn_pieces import EXAMPLES                         # noqa: E402

QUESTION = "Pourquoi une boussole bouge-t-elle si le champ électrique change entre deux plaques ?"
MEASURE = """() => { window.seek(11.5); const out = {};
  for (const id of ["title", "coming", "subs"]) { const n = document.getElementById(id); if (!n || !n.textContent.trim()) continue; const r = n.getBoundingClientRect(); out[id] = [r.left, r.top, r.right, r.bottom, n.scrollWidth - n.clientWidth]; }
  let low = 0; for (const n of document.querySelectorAll("#world .simple > svg text")) { const r = n.getBoundingClientRect(); if (r.width) low = Math.max(low, r.bottom); }
  return {...out, low}; }"""


def main():
    from playwright.sync_api import sync_playwright
    problems, tried, style = [], 0, page_of.channel_style("breeze_(physics)")
    with sync_playwright() as p, tempfile.TemporaryDirectory() as temp:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=page_of.PORTRAIT)
        for name in [n for n in EXAMPLES if n in DRAWN and DRAWN[n].tall and n != "SUMMARY_FLOW"]:      # SUMMARY_FLOW writes it itself
            brief = {"text_overlay": {"title": "Le champ magnétique dans une boîte", "subtitle": None},
                     "entities": [{"id": "drawing", "type": name, "layer": "CIRCUIT", "position": [0, 0, 0], "initial_state": EXAMPLES[name]}], "connections": [],
                     "actions": [{"at": 0.0, "action": "set_state", "target": "drawing", "state": {"step": 1}, "cue": "a"}, {"at": 9.0, "action": "set_state", "target": "drawing", "state": {"next": QUESTION}, "cue": "b"}]}
            data = page_of.page_data(brief, 12.0, 12.0, [(i * 0.5, "mot") for i in range(20)], "focus", None, style, 1)
            path = os.path.join(temp, "scene.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(page_of.build_page(page_of.portrait_data(data)))
            page_of.open_scene(page, path)
            found, tried = page.evaluate(MEASURE), tried + 1
            if "coming" not in found:
                problems.append(f"{name}: « Prochaine vidéo » is not there")
                continue
            for what in ("title", "coming", "subs"):
                box = found.get(what)
                if box and (box[0] < 0 or box[2] > page_of.PORTRAIT["width"] or box[4] > 1):
                    problems.append(f"{name}: {what} leaves the phone's screen {box}")
            if found["coming"][1] < found["low"] - 2:
                problems.append(f"{name}: « Prochaine vidéo » ({found['coming'][1]:.0f}) over the drawing's texts ({found['low']:.0f})")
            if found.get("subs") and found["subs"][1] < found["coming"][3] - 2:
                problems.append(f"{name}: the subtitles over « Prochaine vidéo »")
        browser.close()
    print(f'{"FAIL" if problems or not tried else "PASS"}  the still texts of the phone, on {tried} drawings' + "".join(f"\n      problem: {p}" for p in problems[:30]))
    return not problems and tried


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
