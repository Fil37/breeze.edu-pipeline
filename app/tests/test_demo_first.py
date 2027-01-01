"""
DEMO_FIRST and VOICE_CORRECTED (the user, 2026-12-22: « moins de labels, plus de démo ... je dois voir un exemple », « une
validation de ce que la voix dit »). Offline: no model, no voice service.
  1. the electronics pieces give the true values (AVR machine code, ASCII, currents, dividers, carries) and refuse bad ones
  2. every channel but the language one shows before it says, whatever its theme; "demo_first": false turns it off
  3. a script of definitions, of long scenes, or built from boxes of words is sent back; a real case passes
  4. a storyboard of a CHAIN, of several notes, or where nothing changes is sent back
  5. a word heard wrong is said again; the better take is kept, a worse one is not; the number of takes is bounded
  6. the user's choice for a word is used by the voice, remakes its cache, and is refused when it is not letters

  .venv/bin/python app/tests/test_demo_first.py
"""

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app import agent as helpers, pronunciation, tts_manager, voice_mend       # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004                # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief                    # noqa: E402
from app.pieces import electronics as e, show                                  # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_values():
    problems = []

    def same(name, got, want):
        if got != want:
            problems.append(f"{name}: {got}, expected {want}")
    same("machine code of 2 + 3", [w for _, w in e.code_steps({"a": 2, "b": 3})], [0xE082, 0xE093, 0x0F89])   # avr-objdump
    same("SUB, AND, OR r24, r25", [e.avr_op(o, 24, 25) for o in "-&|"], [0x1B89, 0x2389, 0x2B89])
    same("the drawers' last value", e.code_draw({"kind": "run", "a": 9, "b": 4, "op": "-"}, *e.SIZE)["result"], 5)
    same("the groups coloured: put, the number's two pieces, drawer 24", [f"{e.code_steps({'a': 200, 'b': 3})[0][1]:016b}"[i:i + 4] for i in (0, 4, 12, 8)], ["1110", "1100", "1000", "1000"])
    same("LED mA", [round(i, 1) for i in e.led_currents({"voltage": 5, "led": 2, "resistors": [47, 220, 1000]})], [63.8, 13.6, 3.0])
    same("lamps", e.lamps_values({"voltage": 12, "ohms": 24, "count": 2}), ((6, 0.25, 0.25), (12, 0.5, 1.0)))
    same("divider", [round(v, 2) for v in e.divider_outputs({"voltage": 5, "r1": 10000, "r2": [10000, 40000]})], [2.5, 4.0])
    same("clock race", e.race_counts({"chips": [{"mhz": 400, "per_tick": 4}, {"mhz": 1000, "per_tick": 1}]})[1], [(4, 16), (10, 10)])
    same("one instruction in three ticks", e.race_counts({"chips": [{"mhz": 400, "per_tick": 1}, {"mhz": 1000, "per_tick": 0.333}]})[1], [(4, 4), (10, 3)])
    texts = [i["s"] for layer in e.text_draw({"text": "A"}, *e.SIZE)["layers"] for i in layer["items"] if i["k"] == "text"]
    if "65" not in texts or "".join(texts).count("01000001") < 1:
        problems.append(f"the letter A is not 65, 01000001: {texts}")
    bad = {"TRANSISTOR_SWITCH": {"voltage": 3}, "HAIR_SCALE": {"wide": 3}, "CHIP_ZOOM": {"switches": 5}, "BIT_VALUES": {"number": 9, "bits": 3}, "POWER_CUT": {"text": "2 + 3 = 5"}, "TEXT_BITS": {"text": "été"}, "CODE_RUN": {"a": 200, "b": 100}, "GATE_SWITCHES": {"gate": "xor"}, "BINARY_ADD": {"a": 0, "b": 0},
           "CLOCK_RACE": {"chips": [{"mhz": 1, "per_tick": 1}, {"mhz": 1000, "per_tick": 1}]}, "LED_RESISTOR": {"voltage": 1.5},
           "LAMPS": {"count": 9}, "VOLTAGE_DIVIDER": {"r2": [1]}, "RC_CHARGE": {"c": 5}, "PWM_LIGHT": {"duty": [120, 5]}, "SMOOTHING": {"c": [1000, 100]}, "TRANSISTOR_TAP": {"input": 0.1, "gain": 500},
           "AMPLIFIER": {"gain": 1000, "input": 5}}
    if set(bad) != set(e.PIECES) or set(e.WHAT) != set(e.PIECES):
        problems.append("a piece without its bad case or its description")
    problems += [f"{k} accepts {state}" for k, state in bad.items() if not e.PIECES[k].problem(state)]
    return report("1. electronics pieces: true values, wrong ones refused", problems)


def case_channels():
    problems = [f"{c}: {show.drawn_channel(f'breeze_({c})')}" for c, want in (("electronics", True), ("math", True), ("physics", True),
                ("economics", True), ("allemand", False), ("unknown", False)) if show.drawn_channel(f"breeze_({c})") is not want]
    real = helpers.load_json
    helpers.load_json = lambda path: {**real(path), "demo_first": False} if path.endswith("settings.json") else real(path)
    try:
        if show.drawn_channel("breeze_(electronics)"):
            problems.append('"demo_first": false does not turn it off')
    finally:
        helpers.load_json = real
    for domain in show.DOMAIN_PIECES:
        if domain != "language" and "BUILT" not in show.show_rules(domain):
            problems.append(f"{domain}: no list")
    return report("2. every channel but the language one shows before it says", problems)


from app.pieces import choice            # noqa: E402


def scene(sid, piece, state, text="Regardez : la LED grille."):
    return {"scene_id": sid, "narration_text": text, "show": {"piece": piece, "state": state, "need": choice.need_of(piece)[0], "sees": "on voit la LED griller",
                                                                      "idea": "le courant", "result": "la LED grillée"}}


def case_script():
    circuit = {"parts": ["BATTERY", "SWITCH", "LAMP"], "change": "on ferme l'interrupteur, le courant passe à 0,5 A"}
    good = [scene(1, "LED_RESISTOR", {"voltage": 5, "led": 2, "resistors": [47, 220]}), scene(2, "BUILT", circuit),
            scene(3, "TIMING_DIAGRAM", {"steps": 16, "signals": [{"name": "CLK", "clock": 2}]})]
    problems = [f"a real case sent back: {p}" for p in show.show_problems(good, "electronics")]
    for name, bad, want in (
            ("definitions", scene(2, "BUILT", circuit, "Un bit, c'est une case. Un transistor, c'est un interrupteur. Un cycle, c'est un battement."), "definitions"),
            ("a long scene", scene(2, "BUILT", circuit, "mot " * 95), "95 words"),
            ("boxes of words", scene(2, "BUILT", {**circuit, "parts": ["CARD_SCENE", "CHAIN"]}), "only shows words"),
            ("nothing happens", scene(2, "BUILT", {**circuit, "change": "un circuit"}), "what is done"),
            ("an unknown part", scene(2, "BUILT", {**circuit, "parts": ["BATTERY", "TRUC"]}), "TRUC"),
            ("bad signals", scene(2, "TIMING_DIAGRAM", {}), "signals"),
            ("no proof", {**good[1], "show": {k: v for k, v in good[1]["show"].items() if k != "result"}}, "proves it"),
            ("a maths piece", scene(2, "ZETA_LINE", {"zeros": 3}), "not in the list")):
        found = show.show_problems([good[0], bad], "electronics")
        if not any(want in f for f in found):
            problems.append(f"{name}: not sent back ({found})")
    tic = [scene(i, "LED_RESISTOR" if i % 2 else "LAMPS", {"voltage": 5 + i}, "Regardez la lampe. Pourquoi ?") for i in range(1, 6)]
    if sum("a tic" in p for p in show.show_problems(tic, "electronics")) != 2:
        problems.append("« regardez » and a last question in every scene pass")
    again = [scene(1, "TEXT_BITS", {"text": "2+3"}), scene(2, "CODE_RUN", {"a": 2, "b": 3}), scene(3, "LAMPS", {"count": 2}),
             scene(4, "CODE_RUN", {"a": 2, "b": 3}),
             scene(5, "SUMMARY_FLOW", {"parts": [{"picture": "symbol", "symbol": "2", "label": "a"}, {"picture": "curve", "label": "horloge"}]})]
    found = " ".join(show.show_problems(again, "electronics"))
    if "plays again exactly what scene 2 showed" not in found or "the video never showed" not in found:
        problems.append(f"a replayed scene or a meaningless closing curve passes: {found}")
    if "GAUGE" in show.show_menu("electronics"):
        problems.append("a GAUGE, an icon whose needle never moves, is offered as a demonstration")
    return report("3. a script of definitions or boxes is sent back, a real case passes", problems)


def brief(entities, actions=()):
    return SceneVisualBrief.model_validate({
        "scene_id": "1", "text_overlay": {"title": "t"}, "connections": [], "entities": entities,
        "actions": [{"at": 0.5, "action": "spawn", "target": x["id"]} for x in entities] + list(actions)})


def case_storyboard():
    problems = []
    chain = {"id": "c", "type": "CHAIN", "position": "CENTER", "initial_state": {"steps": ["Code source", "Traduction", "Code machine"]}}
    if not agent004.slide_decks(["1"], {"1": brief([chain])}):
        problems.append("the processor video's boxes of words pass")
    parts = [{"id": "s", "type": "SWITCH", "position": "LEFT", "initial_state": {}}, {"id": "l", "type": "LAMP", "position": "RIGHT", "initial_state": {}}]
    built = {"1": ("BUILT", {"parts": ["SWITCH", "LAMP"], "change": "la lampe s'allume"})}
    if not any("nothing changes" in p for p in agent004.show_kept(["1"], {"1": brief(parts)}, built)):
        problems.append("a scene where nothing happens passes")
    on = {"at": 2.0, "action": "set_state", "target": "l", "state": {"on": True}}
    left = agent004.show_kept(["1"], {"1": brief(parts, [on])}, built)
    if left:
        problems.append(f"a lamp switched on is sent back: {left}")
    notes = [{"id": f"n{i}", "type": "ARROW_ANNOTATION", "position": p, "initial_state": {"text": "x"}} for i, p in enumerate(("TOP", "BOTTOM"))]
    if not agent004.label_load(["1"], {"1": brief(parts + notes)}):
        problems.append("two notes pass")
    lamp = [{**parts[1], "initial_state": {"label": "Le courant passe dans la lampe et elle s'allume"}}]
    voice = {"1": "Regardez : le courant passe dans la lampe, et elle brille."}
    if not any("voice's sentence" in p for p in agent004.screen_words(["1"], {"1": brief(lamp)}, voice)):
        problems.append("the voice's sentence written on screen passes")
    if agent004.screen_words(["1"], {"1": brief([{**parts[1], "initial_state": {"label": "0,5 A"}}])}, voice):
        problems.append("a value on screen is sent back")
    from app.agent.agent005_educationqa import DEMO_CHECK, PROMPT, picture_of_the_script
    script = {"scenes": [{"scene_id": 1, "show": {"piece": "SUMMARY_FLOW"}}, {"scene_id": 2, "show": {"piece": "BUILT"}}]}
    sent = [picture_of_the_script([{"scene_id": i, "kind": k}], script) for i, k in (("1", "factual"), ("2", "factual"), ("1", "layout"))]
    if sent != [True, False, False]:
        problems.append(f"a picture chosen by the script is sent to the storyboard, which cannot change it: {sent}")
    from app.render import quality
    if PROMPT.count("\n\nAnswer with JSON only") != 1 or "MUTED TEST" not in DEMO_CHECK:
        problems.append("the QA is not asked the muted test")
    if quality.scene_metrics({"actions": [{"at": 1}]}, {"scene_id": "1", "action_times": [1.0, 2.0], "changes": 0})["actions"] != 0:
        problems.append("a thing that only appears counts as something happening")
    late = {"entities": [{"id": "p", "type": "LAMPS"}], "actions": [{"at": 3.9, "action": "set_state", "target": "p", "state": {"step": 1}, "cue": "voici"},
                                                                    {"at": 6.0, "action": "set_state", "target": "p", "state": {"step": 2}, "cue": "puis"}]}
    agent004.pieces_open(late, "scene 1", [])
    if [a["at"] for a in late["actions"]] != [0.2, 6.0] or "cue" in late["actions"][0]:
        problems.append(f"an empty start: {late['actions']}")
    opened = brief([{"id": "p", "type": "LAMPS", "position": "CENTER", "initial_state": {}}])
    opened.actions[0].update(at=0.2)
    if any('"cue"' in p for p in agent004.coherence_problems(opened, "La lampe s'allume.", 8)):
        problems.append("a piece there from the start is asked for its word (a revision, 2026-12-22)")
    text = "Les trois signes deviennent des bits, puis une tension sur le fil, et la machine recoit des etats."
    cut = {"entities": [{"id": "p", "type": "TEXT_BITS", "initial_state": {"text": "2+3"}}],
           "actions": [{"at": t, "action": "set_state", "target": "p", "state": {"step": n}, "cue": "x"} for t, n in ((0, 1), (2.1, 2), (3.6, 3), (6.3, 4))]}
    agent004.pieces_complete(cut, text, 17, "scene 1", [])
    steps, times = [a["state"]["step"] for a in cut["actions"]], [a["at"] for a in cut["actions"]]
    if steps != [1, 2, 3, 4, 5, 6] or times != sorted(times) or times[-1] != 6.3 or not all(a["cue"] for a in cut["actions"]):
        problems.append(f"a piece left before its end: {steps} at {times}")
    one = {"entities": [{"id": "p", "type": "LAMPS", "initial_state": {}}], "actions": [{"at": 0.2, "action": "set_state", "target": "p", "state": {"step": 1}}]}
    agent004.pieces_complete(one, text, 10, "scene 1", [])
    if [a["state"]["step"] for a in one["actions"]] != [1, 2, 3, 4] or one["actions"][-1]["at"] > 9.5:
        problems.append(f"a piece with its first step alone: {one['actions']}")
    return report("4. a storyboard of words, or where nothing happens, is sent back", problems)


def case_mend():
    problems = []
    fault = {"word": "Dirichlet", "heard": "dirikré", "sounds": "x", "at": 1.0, "expected": ["d", "i", "ʁ", "i", "ʃ", "l", "ɛ"]}
    with tempfile.TemporaryDirectory() as folder:
        def voices(n=1):
            out = []
            for i in range(n):
                path = os.path.join(folder, f"{i}.mp3")
                open(path, "w", encoding="utf-8").write("first")
                out.append({"name": str(i), "audio": path, "text": "Voici Dirichlet.", "spoken": [(0, "Voici")], "engine": {"used": "elevenlabs"},
                            "how": {"voice_id": "v"}, "parts": [("Voici Dirichlet.", "fr")]})
            return out

        def run(n, after, engine="elevenlabs"):
            """after(audio content) -> the faults heard."""
            said, stored = [], []

            def make(text, path, spoken, made, **how):
                said.append(text)
                open(path, "w", encoding="utf-8").write(f"take{len(said)}")
                spoken[:] = [(1, "nouveau")]
                made["used"] = engine
            check = lambda jobs: {"status": "checked", "results": {   # noqa: E731
                j["name"]: {"to_listen": after(open(j["audio"], encoding="utf-8").read()), "isolated": [], "names": [], "words": 2} for j in jobs}}
            made = voices(n)
            return voice_mend.mend(made, check, make, lambda *a, **k: stored.append(a)), made, said, stored
        got, made, said, stored = run(1, lambda audio: [] if audio != "first" else [fault])
        back = voice_mend.written_back([(0.0, "Voici"), (0.4, "dirishlè.")], [(0.0, "Voici"), (0.5, "Dirichlet.")])
        if back != [(0.0, "Voici"), (0.4, "Dirichlet.")] or voice_mend.written_back([(0.0, "a")], []) != [(0.0, "a")]:
            problems.append(f"the drawings wait for a word written as it sounds: {back}")
        if said != ["Voici dirishlè."] or got["mended"][0]["word"] != "Dirichlet" or got["results"]["0"]["to_listen"]:
            problems.append(f"not said again as it sounds: {said} {got}")
        if open(made[0]["audio"], encoding="utf-8").read() != "take1" or made[0]["spoken"] != [(1, "Voici")] or stored[0][0] != "Voici Dirichlet.":
            problems.append("the better take is not the one kept, or not cached under the script's text")
        lines = {**fault, "expected": ["l", "i", "n", "i"]}      # « lignes » corrected into « lini » (Maxwell 1/4, 2026-12-28): never again
        ph = voice_mend.pronunciation.load_phonemes()
        if ph is not voice_mend.pronunciation.load_phonemes():
            problems.append("espeak-ng is started twice: it then reads memory it gave back (ESPEAK_ONCE)")
        true = {w: voice_mend.pronunciation.expected_words([(w, "fr")], ph)[0] for w in ("lignes", "signes", "alignent")}
        if any(t["sounds"][-1] != "ɲ" or not voice_mend.reads_as(voice_mend.respelled(t["alone"]), t["alone"], ph) for t in true.values()):
            problems.append(f"a plural in -gnes is expected wrong: {true}")
        if voice_mend.reads_as("lini", ["l", "i", "ɲ"], ph) or voice_mend.reads_as("magnétike", ["m", "a", "ɲ", "e", "t", "i", "k"], ph):
            problems.append("a spelling that is not read as the word is sent to the voice")
        made = voices(1)
        sent = []
        voice_mend.mend(made, lambda jobs: {"status": "checked", "results": {j["name"]: {"to_listen": [lines]} for j in jobs}},
                        lambda text, *a, **k: sent.append(text), lambda *a, **k: None, reads=lambda *a: False)
        if set(sent) != {"Voici Dirichlet."}:
            problems.append(f"the word is written another way without a proof: {sent}")
        got, made, said, stored = run(1, lambda audio: [fault] if audio == "first" else [fault, fault])
        if open(made[0]["audio"], encoding="utf-8").read() != "first" or stored or len(said) != voice_mend.TAKES_MAX or not got["results"]["0"]["to_listen"]:
            problems.append("a worse take replaced the first one")
        got, made, said, stored = run(20, lambda audio: [fault])
        if len(said) > voice_mend.VIDEO_TAKES_MAX:
            problems.append(f"{len(said)} takes billed for one video")
        got, made, said, stored = run(1, lambda audio: [] if audio != "first" else [fault], engine="edge-tts")
        if stored or open(made[0]["audio"], encoding="utf-8").read() != "first":
            problems.append("another voice speaks in the middle of the video")
        got, made, said, stored = run(1, lambda audio: [{**fault, "word": "firmware", "expected": None}])
        if said or not got["results"]["0"]["to_listen"]:
            problems.append("an English word is rewritten without asking the user")
        if pronunciation.spoken_alone("(en)fˈɜːmweə(fr)") is not None or pronunciation.spoken_alone("fʁwa") != ["f", "ʁ", "u", "a"]:
            problems.append("English and French words not told apart")
        if voice_mend.mend(voices(), lambda jobs: {"status": "not_checked", "reason": "x"})["status"] != "not_checked":
            problems.append("the ear missing is not told")
    return report("5. a word heard wrong is said again, the better take kept, the takes bounded", problems)


def case_user_words():
    problems, old = [], pronunciation.APPROVED
    with tempfile.TemporaryDirectory() as folder:
        pronunciation.APPROVED = os.path.join(folder, "words.json")
        try:
            before = tts_manager.voice_key("Le quartz vibre.", "v", None, None, None)
            other = tts_manager.voice_key("Une pile.", "v", None, None, None)
            if voice_mend.set_word("Quartz", say="couartse") or "couartse vibre" not in tts_manager.normalize_text_for_tts("Le quartz vibre."):
                problems.append("the user's spelling is not said")
            if tts_manager.voice_key("Le quartz vibre.", "v", None, None, None) == before:
                problems.append("the old voice-over is reused")
            if tts_manager.voice_key("Une pile.", "v", None, None, None) != other:
                problems.append("the voice-overs without the word are made (and billed) again")
            if voice_mend.set_word("Dirichlet", sounds="diʁiklɛ") or pronunciation.approved_names(pronunciation.APPROVED).get("dirichlet") != "diʁiklɛ":
                problems.append("a word approved by the user is not remembered")
            for word, say in (("quartz", "<b>x</b>"), ("quartz", ""), ("../x", "a"), ("quartz", "a" * 60)):
                if not voice_mend.set_word(word, say=say):
                    problems.append(f"accepted: {word!r} {say!r}")
        finally:
            pronunciation.APPROVED = old
    return report("6. the user's choice for a word is followed", problems)


def case_part_one():
    """Part 1 of the series (2026-12-22): the ammeter at 0,00 A under « 22,7 mA »; a badge and a photo halving the chip; the
    pivot de Gauss asked of an electronics video."""
    from app.models.visual_brief_schema import SceneVisualBrief
    problems = []
    parts = [{"id": "supply", "type": "BATTERY", "position": [-5, 1, 0]}, {"id": "command", "type": "BATTERY", "position": [-5, -2, 0]},
             {"id": "m", "type": "MOSFET", "position": [0, 0, 0], "initial_state": {"on": False}}]
    act = lambda at, target, state: {"at": at, "action": "set_state", "target": target, "state": state}      # noqa: E731
    data = {"entities": parts, "connections": [{"source_id": "command", "source_port": "positive", "target_id": "m", "target_port": "gate"}],
            "actions": [act(1, "command", {"active": False}), act(2, "m", {"on": False}), act(5, "command", {"active": True})]}
    fixes = []
    agent004.transistors_follow_command(data, "scene 2", fixes)
    states = [(a["at"], a["state"]["on"]) for a in data["actions"] if a["target"] == "m"]
    if states != [(1, False), (5, True)] or len(fixes) != 1:
        problems.append(f"the transistor does not follow its command: {states}")
    agent004.transistors_follow_command(data, "scene 2", fixes)
    if len(fixes) != 1:
        problems.append("a transistor already told is told again")
    brief = SceneVisualBrief.model_validate({"scene_id": "1", "text_overlay": {"title": "t"}, "connections": [], "entities": [
        {"id": "chip", "type": "CHIP_ZOOM", "position": "CENTER", "initial_state": {"switches": 24}},
        {"id": "badge", "type": "ARROW_ANNOTATION", "position": "TOP", "initial_state": {"text": "t", "kind": "status"}}],
        "actions": [act(1, "chip", {"step": 2}), {"at": 2, "action": "emphasize", "target": "badge", "effect": "pulse"}]})
    alone = agent004.alone_as_written({"1": brief}, {"1": ("CHIP_ZOOM", {"switches": 96})})["1"]
    if [e.id for e in alone.entities] != ["chip"] or alone.entities[0].initial_state.get("switches") != 96 or len(alone.actions) != 1:
        problems.append(f"the chip is not alone with the script's values: {alone.entities} {alone.actions}")
    if agent004.alone_as_written({"1": brief}, {})["1"] is not brief:
        problems.append("a scene whose picture the script did not choose is changed")
    words = "Une seule combinaison allume la lampe."
    asks = lambda domain: any("Gauss" in e for e in agent004.coherence_problems(brief, words, 8, domain))      # noqa: E731
    if asks("electronics") or not asks("math"):
        problems.append("the pivot de Gauss is asked of electronics, or no longer of maths")
    return report("part 1: a transistor follows its command, the script's piece alone, no Gauss outside maths", problems)



if __name__ == "__main__":
    results = [case_values(), case_channels(), case_script(), case_storyboard(), case_mend(), case_user_words(), case_part_one()]
    sys.exit(0 if all(results) else 1)
