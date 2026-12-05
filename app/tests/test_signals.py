"""
Check the instruments and integrated circuits of 2026-12-05 (roadmap P2: oscilloscope, GBF, Bode, timing
diagrams, NE555, D flip-flop), whose signals app/signals.py works out exactly:
  1. the figures: a first-order low-pass at fc is at −3,01 dB and −45°; a scope reads the generator's period
     and the RC filter's gain (0,71) and phase (−45°) at fc; an RC charge's τ; a D flip-flop takes D on the
     clock's rising edge, a toggle divides by two; an astable 555's frequency 1,44 / ((R1 + 2 R2) C)
  2. the schema: good states taken, bad ones refused with a reason (a scope fed by a generator not in the scene)
  3. agent004 knows each one, an RC filter fed by a generator is a closed circuit
  4. the page: an RC filter (GBF, R, C, scope with its two traces and the phase cursors), a Bode plot (its
     cutoff), a timing diagram (cursor), a 555 and a flip-flop; drawn, no overlap. Stills in app/media/test_signals/
  5. spectrum, RLC, Bode from R L C, the ohmmeter: a square wave's harmonics 4/(πn) on odd n; a series RLC's
     pseudo-period, Q and overshoot; f0 and Q from the parts; an OHMMETER is the multimeter in Ω; the page draws
     the spectrum (its sum rebuilt) and the RLC trace (still app/media/test_signals/spectrum.png, rlc.png)
Prints PASS or FAIL per case. Cases 4 and 5 need Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_signals.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import signals                                                 # noqa: E402
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import solve_layout                              # noqa: E402
from app.models.visual_brief_schema import ComponentType, SceneVisualBrief   # noqa: E402

OUT = os.path.join(ROOT, "app", "media", "test_signals")
NEW = ("NE555", "D_FLIPFLOP", "FUNCTION_GENERATOR", "OSCILLOSCOPE", "BODE_PLOT", "TIMING_DIAGRAM", "SPECTRUM", "OHMMETER")


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def part(id_, type_, position=(0, 0), **state):
    return {"id": id_, "type": type_, "position": [position[0], position[1], 0], "initial_state": state}


def wire(a, b):
    (sa, pa), (sb, pb) = a.split("."), b.split(".")
    return {"source_id": sa, "source_port": pa, "target_id": sb, "target_port": pb}


def case_figures():
    problems = []
    b = signals.bode_data({"filter": "lowpass", "fc": 1000}, 900, 560)
    if abs(b["fc_gain"] + 3.01) > 0.02 or abs(b["fc_phase"] + 45) > 0.2:
        problems.append(f"low-pass at fc: {b['fc_gain']} dB, {b['fc_phase']}°")
    hp = signals.bode_data({"filter": "highpass", "fc": 50, "order": 2}, 900, 560)
    if abs(hp["fc_gain"] + 3.01) > 0.05 or abs(hp["fc_phase"] - 90) > 0.5:
        problems.append(f"2nd-order high-pass (Q 0,707) at fc: {hp['fc_gain']} dB, {hp['fc_phase']}°")
    scope = signals.scope_data({"ch1": {"source": "g"}, "ch2": {"source": "g", "filter": {"type": "lowpass", "fc": 1000}}},
                               {"g": {"wave": "sine", "frequency": 1000, "amplitude": 2}})
    m = scope["measures"]
    if "f = 1 kHz" not in m["period"]["text"]:
        problems.append(f"period: {m['period']['text']}")
    if "0,71" not in m["gain"]["text"] or not any(f"φ = -{d}°" in m["phase"]["text"] for d in (44, 45, 46)):
        problems.append(f"RC at fc: {m['gain']['text']}, {m['phase']['text']}")
    if "4 V" not in m["amplitude"]["text"]:
        problems.append(f"amplitude: {m['amplitude']['text']}")
    charge = signals.scope_data({"ch1": {"wave": "charge", "amplitude": 5, "tau": 0.001}}, {})
    if "τ = 1 ms" not in charge["measures"]["tau"]["text"]:
        problems.append(f"tau: {charge['measures']['tau']['text']}")
    rows = {r["name"]: "".join(map(str, r["levels"])) for r in signals.timing_levels(
        {"steps": 12, "signals": [{"name": "CLK", "clock": 2}, {"name": "D", "bits": "001111000011"},
                                  {"name": "Q", "dff": {"d": "D", "clk": "CLK"}}, {"name": "Q2", "toggle": "CLK"},
                                  {"name": "N", "gate": "not", "inputs": ["D"]}]})}
    expected = {"CLK": "010101010101", "Q": "000111100001", "Q2": "011001100110", "N": "110000111100"}
    for name, levels in expected.items():
        if rows[name] != levels:
            problems.append(f"timing {name}: {rows[name]}, expected {levels}")
    if signals.ne555_text({"r1": 1000, "r2": 10000, "c": 1e-7}) != ["f ≈ 686 Hz", "α = 52 %"]:     # 1,44 / (21 kΩ × 100 nF)
        problems.append(f"555: {signals.ne555_text({'r1': 1000, 'r2': 10000, 'c': 1e-7})}")
    return report("1. the figures: Bode at fc, the scope's period, gain, phase and τ, flip-flops, the 555", problems)


def rc_filter():
    entities = [part("gbf", "FUNCTION_GENERATOR", wave="sine", frequency=1000, amplitude=2, label="GBF"),
                part("r", "RESISTOR", label="R 1,6 kΩ"), part("c", "CAPACITOR", label="C 100 nF"),
                part("gnd", "CHASSIS_MASS", label="0 V"),
                part("scope", "OSCILLOSCOPE", ch1={"source": "gbf", "label": "Ve"},
                     ch2={"source": "gbf", "filter": {"type": "lowpass", "fc": 1000}, "label": "Vs"})]
    wires = [wire("gbf.out", "r.left"), wire("r.right", "c.left"), wire("c.right", "gnd.terminal"),
             wire("gbf.ground", "gnd.terminal"), wire("gbf.out", "scope.ch1"), wire("r.right", "scope.ch2"),
             wire("scope.ground", "gnd.terminal")]
    actions = [{"at": 2.5, "action": "set_state", "target": "scope", "state": {"measure": "phase"}, "cue": "déphasage"}]
    return {"scene_id": "1", "text_overlay": {"title": "Le filtre RC passe-bas"}, "entities": entities, "connections": wires,
            "actions": actions}


def case_schema():
    problems = []
    goods = [part("b", "BODE_PLOT", filter="bandpass", fc=1000, q=5), part("n", "NE555", mode="astable", r1=1000, r2=10000, c=1e-7),
             part("t", "TIMING_DIAGRAM", steps=8, signals=[{"name": "CLK", "clock": 2}, {"name": "Q", "toggle": "CLK"}])]
    for e in goods:
        try:
            SceneVisualBrief.model_validate({"scene_id": "1", "text_overlay": {"title": "x"}, "entities": [e], "connections": []})
        except ValueError as error:
            problems.append(f"{e['type']} refused: {str(error)[:160]}")
    SceneVisualBrief.model_validate(rc_filter())
    bads = [part("b", "BODE_PLOT", filter="notch", fc=1000), part("b", "BODE_PLOT", filter="lowpass", fc=-1),
            part("t", "TIMING_DIAGRAM", signals=[{"name": "Q", "dff": {"d": "D", "clk": "CLK"}}]),
            part("g", "FUNCTION_GENERATOR", wave="noise"), part("n", "NE555", mode="bistable")]
    for e in bads:
        try:
            SceneVisualBrief.model_validate({"scene_id": "1", "text_overlay": {"title": "x"}, "entities": [e], "connections": []})
            problems.append(f"{e['type']} {e['initial_state']} taken")
        except ValueError:
            pass
    alone = rc_filter()
    alone["entities"] = [e for e in alone["entities"] if e["id"] != "gbf"]
    alone["connections"] = [c for c in alone["connections"] if "gbf" not in (c["source_id"], c["target_id"])]
    try:
        SceneVisualBrief.model_validate(alone)
        problems.append("a scope fed by a generator not in the scene taken")
    except ValueError:
        pass
    return report("2. the schema: good states taken, bad ones refused", problems)


def case_agent004():
    problems = []
    text = agent004.components_text()
    for kind in NEW:
        if ComponentType(kind) not in agent004.STATES or f"  * {kind}:" not in text:
            problems.append(f"{kind} not offered to agent004")
    for word, kind in (("oscilloscope", "OSCILLOSCOPE"), ("gbf", "FUNCTION_GENERATOR"), ("bode", "BODE_PLOT"),
                       ("chronogramme", "TIMING_DIAGRAM"), ("555", "NE555"), ("bascule", "D_FLIPFLOP")):
        if agent004.OWN_TYPE_WORDS.get(word) != kind:
            problems.append(f"'{word}' not sent to {kind}")
    if agent004.open_circuits(SceneVisualBrief.model_validate(rc_filter())):
        problems.append(f"the RC filter called open: {agent004.open_circuits(SceneVisualBrief.model_validate(rc_filter()))}")
    return report("3. agent004: the six known, an RC filter fed by a GBF closed", problems)


def pages():
    bode = {"scene_id": "2", "text_overlay": {"title": "Diagramme de Bode"}, "connections": [],
            "entities": [part("bode", "BODE_PLOT", filter="lowpass", fc=1000)],
            "actions": [{"at": 1.0, "action": "set_state", "target": "bode", "state": {"asymptotes": True}, "cue": "x"},
                        {"at": 1.5, "action": "set_state", "target": "bode", "state": {"cutoff": True}, "cue": "x"},
                        {"at": 2.0, "action": "set_state", "target": "bode", "state": {"at": 10000}, "cue": "x"}]}
    timing = {"scene_id": "3", "text_overlay": {"title": "La bascule D"}, "connections": [],
              "entities": [part("td", "TIMING_DIAGRAM", steps=16, signals=[
                  {"name": "CLK", "clock": 2}, {"name": "D", "bits": "0011110000111100"},
                  {"name": "Q", "dff": {"d": "D", "clk": "CLK"}}, {"name": "Q/2", "toggle": "CLK"}])],
              "actions": [{"at": 3.0, "action": "set_state", "target": "td", "state": {"cursor": 6}, "cue": "x"}]}
    chips = {"scene_id": "4", "text_overlay": {"title": "Le NE555 et la bascule"},
             "entities": [part("v", "SUPPLY_RAIL", label="+9 V"), part("g", "CHASSIS_MASS", label="0 V"),
                          part("u1", "NE555", mode="astable", r1=1000, r2=10000, c=1e-7, label="NE555"),
                          part("ff", "D_FLIPFLOP", label="Bascule D")],
             "connections": [wire("v.terminal", "u1.vcc"), wire("u1.gnd", "g.terminal"), wire("u1.out", "ff.clk")],
             "actions": [{"at": 1.0, "action": "set_state", "target": "u1", "state": {"on": True}, "cue": "x"},
                         {"at": 1.0, "action": "set_state", "target": "ff", "state": {"q": 1}, "cue": "x"}]}
    return {"rc": (rc_filter(), True), "bode": (bode, True), "timing": (timing, True), "chips": (chips, True)}


def case_page():
    problems = []
    from test_reactive import open_pages
    datas = {}
    for name, (brief, layout) in pages().items():
        SceneVisualBrief.model_validate(brief)
        if layout:
            solve_layout(brief, [], "circuit")
        data = renderer.page_data(brief, 4, None)
        data["events"] = brief["actions"]
        datas[name] = data
    found = open_pages(datas, """() => { window.seek(3.5);
      const out = {conflicts: window.layoutConflicts, items: {}};
      for (const e of Object.values(E)) {
        const z = e.data.simpleParts, p = e.data.partParts;
        if (e.data.type === "OSCILLOSCOPE") out.items.scope = {traces: z.traces.length,
          drawn: z.traces.every(tr => Number(tr.path.getAttribute("stroke-dashoffset")) < 1),
          phase: Number(z.measures.phase.getAttribute("opacity"))};
        if (e.data.type === "BODE_PLOT") out.items.bode = {cut: Number(z.cut.getAttribute("opacity")), mark: z.markT.textContent};
        if (e.data.type === "TIMING_DIAGRAM") out.items.timing = {values: z.values.map(v => v.textContent).join("")};
        if (e.data.type === "NE555") out.items.ne555 = {lines: p.lines.map(l => l.textContent)};
        if (e.data.type === "D_FLIPFLOP") out.items.ff = {mode: p.mode.textContent};
      }
      return out; }""")
    scope = found["rc"]["items"].get("scope") or {}
    if scope.get("traces") != 2 or not scope.get("drawn") or scope.get("phase", 0) < 0.9:
        problems.append(f"scope: {scope}")
    bode = found["bode"]["items"].get("bode") or {}
    if bode.get("cut", 0) < 0.9 or "10 kHz" not in bode.get("mark", "") or "-20" not in bode.get("mark", "").replace("−", "-"):
        problems.append(f"bode: {bode}")
    if (found["timing"]["items"].get("timing") or {}).get("values") != "0011":
        problems.append(f"timing at step 6 (CLK D Q Q/2): {found['timing']['items'].get('timing')}")
    if not (found["chips"]["items"].get("ne555") or {}).get("lines", [""])[0].startswith("f ≈"):
        problems.append(f"555: {found['chips']['items'].get('ne555')}")
    if (found["chips"]["items"].get("ff") or {}).get("mode") != "Q = 1":
        problems.append(f"flip-flop: {found['chips']['items'].get('ff')}")
    for name, f in found.items():
        hard = [c for c in f["conflicts"] or [] if "detour" not in c]
        if hard:
            problems.append(f"{name}: conflicts {hard}")
    save_stills(datas)
    return report("4. the page: RC filter on the scope, Bode, timing diagram, 555 and flip-flop; stills in app/media/test_signals/", problems)


def case_more():
    import math
    problems = []
    sp = signals.spectrum_data({"wave": "square", "frequency": 1000, "amplitude": 1, "harmonics": 9}, {})
    amps = {l["n"]: l["amp"] for l in sp["lines"]}
    if sorted(amps) != [1, 3, 5, 7, 9] or any(abs(amps[n] - 4 / (math.pi * n)) > 1e-9 for n in amps):
        problems.append(f"square harmonics: {amps}")
    rlc = signals.scope_data({"ch1": {"wave": "rlc", "amplitude": 5, "r": 20, "l": 0.01, "c": 1e-6}}, {})["measures"]
    if "631 µs" not in rlc["period"]["text"] or "Q = 5" not in rlc["period"]["text"] or "73 %" not in rlc["amplitude"]["text"]:
        problems.append(f"RLC: {rlc['period']['text']} / {rlc['amplitude']['text']}")
    b = signals.bode_data({"filter": "bandpass", "r": 10, "l": 0.01, "c": 1e-6}, 900, 560)
    if b["fc_text"] != "f₀ = 1,59 kHz" or abs(b["fc_gain"]) > 0.01 or "Q = 10" not in b["parts_text"]:
        problems.append(f"Bode RLC: {b['fc_text']} {b['fc_gain']} {b['parts_text']}")
    ohm = {"scene_id": "1", "text_overlay": {"title": "x"}, "connections": [],
           "entities": [part("r", "RESISTOR", label="R 1 kΩ"), part("m", "OHMMETER")]}
    model = SceneVisualBrief.model_validate(ohm)
    meter = next(e for e in model.entities if e.id == "m")
    if meter.type != ComponentType.VOLTMETER_PROBES or "Ohmmètre" not in meter.initial_state.get("label", ""):
        problems.append(f"OHMMETER read as {meter.type} {meter.initial_state}")
    datas = {}
    spectrum = {"scene_id": "5", "text_overlay": {"title": "Le carré : une somme de sinus"}, "connections": [],
                "entities": [part("sp", "SPECTRUM", wave="square", frequency=1000, amplitude=1, harmonics=9)], "actions": []}
    rlc_page = {"scene_id": "6", "text_overlay": {"title": "Le circuit RLC"}, "connections": [],
                "entities": [part("scope", "OSCILLOSCOPE", ch1={"wave": "rlc", "amplitude": 5, "r": 20, "l": 0.01, "c": 1e-6, "label": "Uc"})],
                "actions": [{"at": 2.5, "action": "set_state", "target": "scope", "state": {"measure": "period"}, "cue": "x"}]}
    for name, brief in (("spectrum", spectrum), ("rlc", rlc_page)):
        SceneVisualBrief.model_validate(brief)
        solve_layout(brief, [], "circuit")
        data = renderer.page_data(brief, 6, None)
        data["events"] = brief["actions"]
        datas[name] = data
    from test_reactive import open_pages
    found = open_pages(datas, """() => { window.seek(5.5); const out = {conflicts: window.layoutConflicts};
      for (const e of Object.values(E)) { const z = e.data.simpleParts;
        if (e.data.type === "SPECTRUM") out.count = z.count.textContent;
        if (e.data.type === "OSCILLOSCOPE") out.period = Number(z.measures.period.getAttribute("opacity")); }
      return out; }""")
    if found["spectrum"].get("count") != "5 harmoniques":
        problems.append(f"spectrum at 5,5 s: {found['spectrum'].get('count')!r}")
    if found["rlc"].get("period", 0) < 0.9:
        problems.append("RLC: the pseudo-period cursors not shown")
    for name, f in found.items():
        if f["conflicts"]:
            problems.append(f"{name}: conflicts {f['conflicts']}")
    save_stills(datas)
    return report("5. spectrum (4/πn), RLC (T, Q, overshoot), Bode from R L C, OHMMETER; drawn", problems)


def save_stills(datas):
    import tempfile
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})
            for name, data in datas.items():
                path = os.path.join(folder, name + ".html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(renderer.build_page(data))
                renderer.open_scene(page, path)
                page.evaluate("window.seek(5.5)" if name in ("spectrum", "rlc") else "window.seek(3.5)")
                page.screenshot(path=os.path.join(OUT, name + ".png"))
        finally:
            browser.close()


if __name__ == "__main__":
    results = [case_figures(), case_schema(), case_agent004(), case_page(), case_more()]
    sys.exit(0 if all(results) else 1)
