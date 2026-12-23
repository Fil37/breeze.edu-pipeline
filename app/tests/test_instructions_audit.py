"""The audit of the instructions given to the models (the user, 2026-12-23: « vérifie toutes les consignes qui donnent de mauvaises
indications »): what the program refused, moved or let through because of them."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app import series            # noqa: E402
from app.agent import agent003_scriptwriter as a3, agent004_visualbriefgenerator as a4, agent005_educationqa as a5            # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief            # noqa: E402
from app.pieces import DRAWN, story            # noqa: E402


def brief(entities, actions=(), connections=()):
    return {"scene_id": "1", "connections": list(connections), "text_overlay": {"title": "t"}, "entities": entities, "actions": list(actions)}


def main():
    problems = []

    def check(ok, what):
        if not ok:
            problems.append(what)

    # a piece whose first action is a later step: its lamps lit 6 s before the voice
    data = brief([{"id": "l", "type": "LAMPS", "initial_state": {}}], [{"at": 6.0, "action": "set_state", "target": "l", "state": {"step": 2}, "cue": "elles brillent"}])
    a4.pieces_open(data, "scene 1", [])
    check(sorted((a["at"], a["state"]["step"]) for a in data["actions"]) == [(0.2, 1), (6.0, 2)], f"pieces_open: {data['actions']}")
    # a schematic drawn as the prompt asks is closed, for the drawer and the reviewer
    ends = [{"id": i, "type": t, "initial_state": {"label": lab}, "position": p} for i, t, lab, p in (
        ("bat", "BATTERY", "12 V", "LEFT"), ("r1", "SUPPLY_RAIL", "+12 V", "TOP_LEFT"), ("r2", "SUPPLY_RAIL", "+12 V", "TOP"),
        ("m1", "CHASSIS_MASS", "0 V", "BOTTOM_LEFT"), ("m2", "CHASSIS_MASS", "0 V", "BOTTOM"), ("lamp", "LAMP", "Lampe", "CENTER"))]
    wire = lambda a, ap, b, bp: {"source_id": a, "source_port": ap, "target_id": b, "target_port": bp}      # noqa: E731
    wires = [wire("bat", "positive", "r1", "terminal"), wire("r2", "terminal", "lamp", "left_terminal"),
             wire("lamp", "right_terminal", "m2", "terminal"), wire("m1", "terminal", "bat", "negative")]
    data = brief(ends, (), wires)
    check(not a4.open_circuits(SceneVisualBrief.model_validate(data)) and a5.loop_is_closed(data, "bat"), "rails and masses of one net are not joined")
    check(not a5.loop_is_closed(brief(ends, (), wires[:-1]), "bat"), "an open circuit passes")
    data = brief([{"id": "bat", "type": "BATTERY"}, {"id": "q", "type": "BJT"}], (), [wire("bat", "positive", "q", "collector"), wire("q", "emitter", "bat", "negative")])
    check(a5.loop_is_closed(data, "bat"), "the reviewer stops the current at a transistor")
    # a real photo alone is no slide; an icon alone is one
    one = lambda state: {"1": SceneVisualBrief.model_validate(brief([{"id": "o", "type": "OBJECT", "position": "CENTER", "initial_state": state}]))}      # noqa: E731
    check(not a4.slide_decks(["1"], one({"icon": "cpu", "label": "Intel 4004", "illustration": {"source": "commons", "query": "Intel 4004"}})), "a real photo alone is refused as a slide")
    check(a4.slide_decks(["1"], one({"icon": "cpu", "label": "Processeur"})), "an icon alone passes")
    # the review: « patches: [] » is not corrected by another change; indexes counted on the actions given
    briefs = {"1": brief([{"id": "lamp", "type": "LAMP"}])}
    found = a5.issue_severities([{"scene_id": "1", "text": "lamp brille sans courant, titre", "kind": "factual", "patches": []}], {0: "scene 1: overlay set to 'x'"}, [], briefs)
    check(found[0]["severity"] == "blocking", f"an issue no patch corrects: {found[0]['severity']}")
    spawn = [{"at": float(k), "action": "set_state", "target": "lamp", "state": {"on": bool(k % 2)}} for k in range(4)]
    briefs = {"1": brief([{"id": "lamp", "type": "LAMP", "position": "CENTER"}], spawn)}
    a5.apply_patches(briefs, [{"op": "remove_action", "scene_id": "1", "index": 0}, {"op": "remove_action", "scene_id": "1", "index": 2}], [])
    check([a["at"] for a in briefs["1"]["actions"]] == [1.0, 3.0], f"the second removal took another action: {briefs['1']['actions']}")
    check(a5.film_note({"narration_text": "un deux trois quatre", "footage": {"clip": "c", "over_words": 2}}) == {"opening_film": "un deux"}, "the reviewer is not told of the opening film")
    # decimal values are not read as bits
    flow = lambda a, b, label="valeur": {"parts": [{"picture": "symbol", "symbol": a, "label": label}, {"picture": "symbol", "symbol": b, "label": "n"}]}      # noqa: E731
    check(story.summary_problem(flow("10", "100")) is None and story.summary_problem(flow("10", "3", "bits")), "« 10 » read as bits, or wrong bits accepted")
    # a title is never cut inside a word
    long = series.title("Comment un microprocesseur écrit-il un nombre avec de simples interrupteurs ?", {"series": {"part": 2, "of": 6}})
    check(len(long) <= series.TITLE_MAX and long.endswith("? (2/6)") and long.split(" ?")[0].split()[-1] in "Comment un microprocesseur écrit-il un nombre avec de simples interrupteurs".split(), f"title: {long}")
    # a series: an amount is no date; the next video may be announced in the usual words
    from app.pieces import show
    part = {"idea": "i", "example": "e", "question": "q", "next_question": "Comment lire un programme ?"}
    say = lambda text: " ".join(show.series_problems([{"scene_id": 1, "narration_text": text}, {"scene_id": 2, "narration_text": "Dans la vidéo suivante : comment lire un programme ?"}], part))      # noqa: E731
    check("a date is history" not in say("Une prime de 2000 euros et 1920 points.") and "a date is history" in say("Riemann l'écrit en 1859."), "an amount taken for a date, or a date let through")
    check("announces the next video" not in say("Voici."), "« la vidéo suivante » is not taken for the announcement")
    # agent007 on a part of a series: the module « series » is still there when the title is written (it crashed, 2026-12-23)
    import json
    import tempfile
    from app.agent import agent007_metadatagenerator as a7
    with tempfile.TemporaryDirectory() as folder:
        whole = {"subject": "Les processeurs", "part": 2, "of": 6, "question": "Comment écrire un nombre ?"}
        files = {"script.json": {"scenes": [{"scene_id": 1, "narration_text": "Une case."}], "series": whole}, "research.json": {"concept": "c", "sources": []},
                 "render_manifest.json": {"status": "healthy", "scenes": []}, "storyboard.json": {"scenes": []}}
        for name, data in files.items():
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                json.dump(data, f)
        open(os.path.join(folder, "video.mp4"), "wb").close()
        asked, ended = [], []
        stubs = {"channel_dir": lambda c: folder, "find_route": lambda r, c: {"name": "n", "persona": "p", "domain": "electronics"},
                 "llm_call": lambda p, model=None, difficult=False: asked.append(p) or json.dumps({"title": "Écrire un nombre ?", "description": "d", "tags": [], "chapter_titles": ["a"]}),
                 "finish": lambda *a, **k: ended.append((a[3], k))}
        old, old_p = {k: getattr(a7, k) for k in stubs}, (a7.provenance.check_inputs, a7.provenance.register_artifact)
        from app import library
        old_keep, library.keep = library.keep, lambda c: None
        try:
            for k, v in stubs.items():
                setattr(a7, k, v)
            a7.provenance.check_inputs = a7.provenance.register_artifact = lambda *a: "run"
            a7.run("c", {}, [])
        finally:
            for k, v in old.items():
                setattr(a7, k, v)
            (a7.provenance.check_inputs, a7.provenance.register_artifact), library.keep = old_p, old_keep
    check(asked and "part 2 of 6" in asked[0] and ended and "(2/6)" in str(ended), f"agent007 on a part of a series: {ended}")
    # the instructions themselves
    said = a4.PROMPT + a4.CARD_RULE + a4.DRAWN_NOTE + a5.PROMPT + a5.DEMO_CHECK + "".join(a5.DOMAIN_RULES.values()) + "".join(p.doc for p in DRAWN.values()) + a3.PROMPT + a3.FORMULA_RULES + a3.DRAWABLE + show.SHOW_RULES + show.OTHER[show.BUILT]
    for wrong in ("they match the motion", "bar chart or liquid", "Tension =\n    poussée", "Tous les zéros non triviaux sont", "« 0 1 » for bits", "11294", "formula or\n  badge",
                  "deux fois plus vite", "light beams, maps or tables", "le courant passe à 0,5 A", "as they are:"):
        check(wrong not in said, f"a wrong instruction is back: {wrong!r}")
    print(("FAIL  " if problems else "PASS  ") + "the instructions given to the models")
    for p in problems:
        print("      problem:", p)
    return not problems


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
