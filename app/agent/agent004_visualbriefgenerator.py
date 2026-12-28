"""
INPUT:  app/instance/{channel_id}/script.json (from agent003) + settings.render_backend_by_channel
        Each script scene: scene_id, narration_text, duration_sec, key_visual_moment
        (also accepted under the names narration, duration_seconds, visual_intent).
OUTPUT: app/instance/{channel_id}/storyboard.json = {scenes:[{scene_id, renderer, visual_brief,
        aspect_ratio, transition_in, transition_out}]}
        visual_brief = one SceneVisualBrief (app/models/visual_brief_schema.py): components with
        positions, wires between named ports, timed actions, text overlay.
NOTES:  The LLM decomposes each narration into concrete components, how they are wired and what
        happens to them. Its answer is parsed as list[SceneVisualBrief] (Pydantic), sanitized, then
        checked by validate_storyboard_topology(): known ids, real ports, known actions (a
        "measure" touches two real pins), times inside the scene, at most MAX_ENTITIES entities
        and MAX_FORMULAS formulas per scene. The prompt asks for dense
        scenes: instruments instead of floating numbers, 5 to 8 actions per 8 s of narration. On failure the errors are sent back and the LLM tries again
        (MAX_ATTEMPTS in total). Never renders anything. Never changes the narration.
        After a QA reject, the orchestrator passes the QA's feedback in LBREEZE_QA_FEEDBACK (JSON:
        rejection_notes, blocking_issues, revision): it becomes a "Corrections demandées par le QA"
        section of the prompt. This agent never reads qa.json.
        Coherence with the narration (coherence_problems, sent back to the LLM for a retry, but
        advisory: after MAX_ATTEMPTS the best answer is kept with what is left):
          - word sync: every action has a "cue", words of the narration it happens on; tension /
            volts need a "measure", courant / débit a "start_flow", opening words an open switch;
          - one theme per scene: never an analogy (water tank, pipe) with a circuit, an analogy
            stays on screen to the end, a circuit is closed unless the narration says it is open;
          - labels match their target: an annotation at a formula of U names U / tension, never I.
        Repairs before saving (listed in "sync_fixes"): each "at" recomputed from where its cue
        falls in the narration (agent010 then times it on the spoken word itself), a flow stops
        when its switch opens, ammeters are highlighted when the current starts, target first:
        an ARROW_ANNOTATION never spawns before the entity it points at, and travellers: two bodies
        moving along one curve close to each other (a station and its astronaut, which the LLM
        tends to space out however it is told) become a body and its passenger.
HEALTH: not_healthy if the answer only validated after a retry, a battery's circuit is not
        closed (positive does not lead back to negative), or coherence / layout problems are left
        after MAX_ATTEMPTS (listed in "coherence_left" and "layout_templates": advisory, never
        blocking: agent005's QA judges the result);
        critical if script.json is missing, the renderer is unknown, llm_call fails,
        or no answer passes the schema and topology checks after MAX_ATTEMPTS.
"""

import copy
import hashlib
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # standalone runs

import numpy as np
from pydantic import TypeAdapter, ValidationError

from app.agent import ask_json, channel_dir, find_route, finish, llm_call, load_json, parse_llm_json, run_standalone, save_json
from app import channel_profiles, costs, provenance, story_contract
from app.linear_system import linear_equations
from app.language_examples import QUESTION_WORDS, SUBORDINATORS, foreign_quotes, order_problem, tokens
from app.qa_feedback import QA_FEEDBACK_ENV, feedback_section, targeted_scenes   # noqa: F401  (the variable's name, for tests)
from app.curve_math import curve_at, domain
from app.layout_solver import annotation_targets, target_first_timing
from app.render import fluent3d
from app.render import footage as film
from app.render.footage import clean_query, query_problem
from app.render.layout_check import measured_conflicts
from app.render.quality import STILL_SEC, longest_still, moving_times, still_message, words_between
from app.models.visual_brief_schema import (COMPONENT_PORTS, LANE_ICONS, LOGIC_GATES, POPULATION_DOTS, POPULATION_GROUPS, RACE_DISTANCE_UNITS, RACE_SPEED_UNITS, SAFE_MATH_FUNCTIONS, SVG_TYPES, ComponentType, SceneVisualBrief,
                                        DEFAULT_OBJECT_ICON, OBJECT_ICON_NAMES, OBJECT_ICONS, emphasis_problem, find_cue, measure_problem, measured_axis, move_problem, narration_words, scene_point)

AGENT = "agent004"
# What this agent can do (the studio kit's skills, registered by agent000 at start: "proposed" until the
# user approves their activation on the standup).
SKILLS = [
    {"skill_id": "visual_storyboard", "version": "1.4", "objective": "Turn each scene into a visual brief the renderer can draw",
     "summary": "Checked for coherence with the narration and measured on the page before the render; a retry, or a QA revision aimed at some scenes, redraws only the scenes with a problem; an opposition or a corrected statement found in the words opens comparison or myth_reveal, two formulas in a row go to circuit or focus; a box naming a kind of content (« Code source lisible ») instead of a real one sent back; number theory drawn from the program's values (PRIME_GRID, PRIME_COUNT, PRIME_BLOCKS, ZETA_ZEROS, ZETA_SUM); on a drawn channel (theme chalk) the mathematics on screen, a slide (cards and icons only) sent back.; on a drawn channel the script's chosen picture is drawn with its values, and a story puts its dates on a timeline in 2 scenes at most"},
    {"skill_id": "german_sentences", "version": "1.0", "objective": "Show German word order happening on SENTENCE pieces",
     "summary": "Wrong orders marked, the said sentence shown whole, verdicts timed on the move."},
    {"skill_id": "generated_hook_film", "version": "1.0",
     "objective": "Give the hook a film made for its narration (Muse AI on snapgen.ai) when no real clip shows the subject",
     "summary": "Pixabay's clip first, only if closely tied to the narration; else a 10 s clip generated from a prompt the "
                "LLM writes for it, at most 2 credits, cost in the run's ledger, 'generated by AI' in the description. "
                "Used only once the user makes it active on the Supervision page."},
]
GENERATED_FILM_SKILL = "generated_hook_film"
KNOWN_RENDERERS = ("html", "skip")       # "html": agent010 draws it (default); "manim" is read as "html" (retired)
MAX_ATTEMPTS = 3          # 1 call + 2 retries; each attempt is one LLM call
MAX_ERROR_CHARS = 2000    # errors sent back to the LLM on a retry
MAX_ENTITIES = 8          # per scene, instruments included: more does not fit in one readable frame
MAX_SCHEMATIC = 16        # ... but a schematic (small standard symbols, SCHEMATIC_MIN of them or more) holds more
SCHEMATIC_MIN = 4
MAX_FORMULAS = 2          # TEX_FORMULA per scene: equations only, never notes
MAX_OVER_FOOTAGE = 3      # things drawn over the hook's film (app/render/footage.py)
FOOTAGE_DOMAINS = ("electronics", "physics_math", "economics")   # routes.json domains whose hook always has a film
LAYOUT_TEMPLATES = ("circuit", "comparison", "analogy_fullscreen", "myth_reveal", "focus")   # agent010's pages (scene "layout_template")
BRIEFS = TypeAdapter(list[SceneVisualBrief])

# Every component type the render engine draws, with the only port names each one has.
PORTS = dict(COMPONENT_PORTS)
NO_STATE = "none (only highlighted / dimmed)"
# What set_state accepts for each component (the engine's state keys), and what initial_state holds.
STATES = {
    ComponentType.BATTERY: '{"active": true|false}',
    ComponentType.LAMP: '{"on": true|false}',
    ComponentType.SWITCH: '{"closed": true|false}',
    ComponentType.AMMETER: '{"reading": <amps, number>}',
    ComponentType.WIRE_BUS: NO_STATE,
    ComponentType.EARTH_GROUND: NO_STATE + ' (protective earth symbol)',
    ComponentType.CHASSIS_MASS: NO_STATE + ' (chassis / ground reference, 0 V)',
    ComponentType.ARROW_ANNOTATION: NO_STATE + '; initial_state {"text": "...", "direction": "DOWN" or [dx, dy], '
                                               '"target": "<id it points at>", "tone": "wrong"}',
    ComponentType.PEDAL_CRANK: '{"spinning": true|false}',
    ComponentType.SPROCKET: '{"spinning": true|false}',
    ComponentType.CHAIN_LINK: NO_STATE,
    **{t: '{"active": true|false} (green outline); rides in a BODY or OBJECT (a scale in an elevator): '
          '"anchor": {"body": "<its id>"}, its only anchor' for t in SVG_TYPES},
    ComponentType.WATER_TANK: '{"active": true|false, "level": <0 to 1, the water height>}; '
                              'initial_state {"level": 0.6}',
    ComponentType.AXES_GRAPH: NO_STATE + '; initial_state {"x_range": [-5, 5, 1], "y_range": [-3, 3, 1], '
                                         '"x_label": "temps", "y_label": "vitesse"}',
    ComponentType.CURVE_PLOT: NO_STATE + '; initial_state {"func": "np.sin(x)", "axes": "<id of an AXES_GRAPH '
                                         'of the scene>", "label": "..."}, or parametric {"x_func": "np.cos(t)", '
                                         '"y_func": "np.sin(t)", "t_min": 0, "t_max": 6.2832, "axes": ..., "label": ...}',
    ComponentType.VECTOR_ARROW: NO_STATE + '; initial_state {"direction": "DOWN" or [dx, dy], "length": 1.8, '
                                           '"symbol": "P", "label": "Poids"}; with a number: "value": 588, "unit": "N" '
                                           '(drawn to scale with the other vectors of that unit; set_value on it later '
                                           'shrinks or grows it before the eyes); on a curve: {"anchor": {"curve": "<CURVE_PLOT id>", '
                                           '"t": 0}, "direction": "TANGENT" or "CENTER" or "OUTWARD", ...}',
    ComponentType.TEX_FORMULA: NO_STATE + '; initial_state {"latex": "E=mc^2", "tone": "result"}',
    ComponentType.OBJECT: '{"active": true|false} (green outline), {"floating": true} (rises slowly and drifts: '
                          'weight lost); initial_state {"icon": "<one of the OBJECT icons>", '
                          '"label": "Ascenseur"}; in a graph: "anchor": {"axes": "<AXES_GRAPH id>", "x": 0, "y": 0}; '
                          'moves in a straight line with "move"; rides in another one: "anchor": {"body": "<its id>"}',
    ComponentType.BODY: NO_STATE + '; moves with "move_along" (on a curve) or "move" (straight); initial_state '
                                   '{"label": "Satellite", "anchor": {"curve": "<CURVE_PLOT id>", "t": 0}, "size": 0.25, '
                                   '"color": "#F59E0B"}; rides in another body or object: "anchor": {"body": "<its id>"}',
    ComponentType.SEESAW: '{"left": true} / {"right": true} drops that load on its end (a side never set is there '
                          'from the start), {"balanced": true} slides the pivot until it balances: it shows the '
                          'weighted mean; initial_state {"left": {"label": "Classe A", "weight": 30, "value": 15}, '
                          '"right": {"label": "Classe B", "weight": 5, "value": 10}, "unit": "/20"}',
    ComponentType.SPEED_RACE: '{"go": true} sets the runners off (else at its pop); initial_state {"distance": 1, '
                              f'"distance_unit": one of {list(RACE_DISTANCE_UNITS)}, "runners": [{{"label": "Électron", '
                              f'"speed": 0.1, "unit": "mm/s", "icon": "atom"}}, {{"label": "Signal", "speed": 200000, '
                              f'"unit": "km/s", "icon": "zap"}}]}}; 2 or 3 runners, "unit" one of {list(RACE_SPEED_UNITS)}, '
                              '"icon" an OBJECT icon; the real speeds: the race is drawn to scale',
    ComponentType.POPULATION: '{"show": "<group id>"} colours that group in (a group never shown is coloured from '
                              'the start), {"focus": ["<group id>", ...]} dims all the other dots, {"focus": []} brings '
                              'them back; initial_state {"total": 1000, "per": 10, "unit": "personnes", "groups": '
                              '[{"id": "sick", "label": "Malades", "count": 10, "color": "#DC2626"}, {"id": "false_alarm", '
                              '"label": "Faux positifs", "count": 10, "color": "#F59E0B"}], "rest": "Bien portants"}; '
                              f'"total" dots ({POPULATION_DOTS[0]} to {POPULATION_DOTS[1]}), each standing for "per" '
                              f'people; {POPULATION_GROUPS[0]} to {POPULATION_GROUPS[1]} groups of whole dots, filled in order',
    ComponentType.LOGIC_CIRCUIT: '{"<input id>": 1} sets an input to 1 (0 sets it back), {"mode": "sequential"} '
                                 'makes the gates work one after the other (a program\'s steps), {"mode": "parallel"} all '
                                 'at once (a circuit); initial_state {"inputs": [{"id": "a", "label": "Interrupteur 1"}, '
                                 '{"id": "b", "label": "Interrupteur 2"}], "gates": [{"id": "g1", "type": "AND", "in": '
                                 '["a", "b"]}], "outputs": [{"id": "lamp", "label": "Lampe", "from": "g1"}], "values": '
                                 f'{{"a": 0, "b": 0}}}}; gate types {list(LOGIC_GATES)} (NOT one input, the others two), '
                                 'each gate fed by inputs or earlier gates; laid out, wired and computed by the renderer',
    ComponentType.FPGA_GRID: '{"configure": true} loads the bitstream: "design" placed in the blocks one by one, the '
                             'routing between them lit (more functions than blocks: the extra ones left out, in red); '
                             '{"run": true} every block works at once; {"reconfigure": true} clears the blocks and '
                             'places "design2"; {"zoom": "ET"} zooms on the block holding that function and shows '
                             'its inside (the gate, or a small table for any other function), {"zoom": false} zooms '
                             'back out; {"wire": true} shows the interconnect: switches between the blocks close one '
                             'after the other and the signal runs along the routes; initial_state {"cols": 4, "rows": 3, "design": ["ET", "OU", "Compteur"], '
                             '"design2": ["Filtre", "ET"]} (cols 2 to 6, rows 2 to 4, functions in a few words)',
    ComponentType.MICROCONTROLLER: '{"run": true} the pointer goes down the program and each instruction is done by '
                                   'the one unit, one after the other; {"run": false} stops it; initial_state {"label": '
                                   '"Microcontrôleur", "instructions": ["lire Bouton 1", "lire Bouton 2", "calculer ET", '
                                   '"allumer Lampe"]} (1 to 8 short texts; never given run, it runs from its pop)',
    ComponentType.TABLE: '{"fill": n} the first n rows in (never given: one after the other); {"row": i} / {"column": j} '
                         'picks one out (from 0); {"total": true} adds the row "Total", its sums worked out by the program; '
                         'initial_state {"columns": ["Année", "PIB (Md€)"], "rows": [["2022", "2 640"], ["2023", "2 800"]]} '
                         '(1 to 6 columns, 1 to 8 rows, short cells)',
    ComponentType.SENTENCE: '{"order": [0, 1, 2, 3, 4, 5, 7, 8, 6]} the words slide to that order, by index (a word '
                            'left out fades away, one added fades in: show only the main clause first, then add the '
                            'comma and "weil" and send the verb to the end); {"focus": i} picks word i out; {"step": n} '
                            'the first n words of the first order in; {"translation": true} shows the French meaning; '
                            'initial_state {"words": [{"text": "Ich", "role": "subject"}, {"text": "lerne", "role": "verb"}, '
                            '{"text": "Deutsch", "role": "object"}], "order": [0, 1, 2], "translation": "J\'apprends '
                            'l\'allemand"} (2 to 14 words, written in correct German; role: subject, verb, conjunction, '
                            'object, other, punct; "order": the words shown first, default all; "label": a short French '
                            'caption over it, "verdict": "wrong" (a red cross) or "right" (a green tick))',
    ComponentType.CARD_SCENE: '{"step": n} the first n cards in (on the words that name each); {"link": k} link k drawn; '
                              '{"focus": i} card i picked out; initial_state {"cards": [{"icon": "orbit", "title": "La '
                              'Lune", "text": "tombe sans cesse", "tone": "blue"}], "links": [{"from": 0, "to": 1, "label": '
                              '"attire"}], "highlight": "tombe"} (1 to 4 cards; icon: a Lucide icon name from the list '
                              'below; title 28 characters, text 90, in French; tone blue, red, green, amber, violet or '
                              'neutral; 0 to 3 links; highlight: a word written on a card, underlined)',
    ComponentType.LANDSCAPE: '{"step": n} the first n flows drawn and moving (on the words that name each); {"focus": '
                             '"cloud"} a place picked out; {"erupt": true} the volcano erupts; initial_state {"view": '
                             '"water", "flows": [{"from": "sea", "to": "cloud", "kind": "vapour", "label": "Évaporation"}], '
                             '"labels": ["sun"]} (view "water": places sun, sky, cloud, sea, land, plants, mountain, snow, '
                             'river, ground, groundwater; view "volcano": places sky, plume, crater, lava, cone, conduit, '
                             'chamber, crust, surface; 0 to 5 flows, kind vapour, rain, water, ice, magma, gas or heat, '
                             'label 24 characters in French; "labels": places to name, the program writes their names)',
    ComponentType.CHAIN: '{"step": n} the first n boxes and their arrows (never given: one after the other); {"focus": i} '
                         'picks one out; initial_state {"steps": ["Taux en hausse", "Crédit plus cher", "Moins '
                         'd\'investissement"], "loop": false} (2 to 6 short steps; "loop": true, a cycle back to the first)',
    ComponentType.TIMELINE: '{"step": n} the first n events in, {"focus": i} one picked out; initial_state {"events": '
                            '[{"date": "1929", "label": "Krach"}, ...]} (2 to 8, in order; to scale when the dates are years)',
    ComponentType.FRACTION_BAR: '{"step": n} the first n parts coloured, {"sum": true} their sum worked out (fraction and %); '
                                'initial_state {"total": 4, "parts": [{"n": 1, "label": "Mangée"}, {"n": 2}]}',
    ComponentType.PIE_CHART: '{"step": n}, {"focus": i} a slice pulled out; initial_state {"slices": [{"label": "Logement", '
                             '"value": 30}, ...], "unit": "€"} (2 to 7; the percentages are worked out)',
    ComponentType.UNIT_CONVERTER: '{"go": true} the value goes along the units\' ladder, the factor and the result shown (worked '
                                  'out); initial_state {"value": 2.5, "from": "km", "to": "m"} (length, mass, volume, area, time, '
                                  'speed km/h m/s, energy kWh J, power W)',
    ComponentType.TREE: '{"level": n} the first n levels in, {"path": ["Pile", "Face"]} a path picked out, its probability '
                        '(the product) worked out; initial_state {"root": "Lancer", "branches": [{"label": "Pile", "p": 0.5, '
                        '"branches": [...]}, ...]} (2 or 3 a node, 3 levels at most, "p" adding up to 1)',
    ComponentType.SET_DIAGRAM: '{"show": "a" | "b" | "both" | "either" | "only_a" | "only_b" | "neither"} that region shaded '
                               'and counted; initial_state {"a": {"label": "Sport", "count": 30}, "b": {"label": "Musique", '
                               '"count": 20}, "both": 10, "total": 60} (with "total", the probability too)',
    ComponentType.GAME_MATRIX: '{"best": 0 | 1} that player\'s best answers underlined, {"nash": true} the Nash equilibrium '
                               '(worked out); initial_state {"players": ["Firme A", "Firme B"], "strategies": [["Prix bas", '
                               '"Prix haut"], ["Prix bas", "Prix haut"]], "payoffs": [[[3, 3], [5, 1]], [[1, 5], [4, 4]]]}',
    ComponentType.BAR_CHART: '{"step": n} the first n bars grow, {"focus": i} one picked out; initial_state {"bars": '
                             '[{"label": "2022", "value": 5.2}, ...], "unit": "%", "line": 2} (2 to 10; "line" a reference)',
    ComponentType.EQUATION_STEPS: '{"step": n} the first n lines in; initial_state {"steps": ["2x + 3 = 11", "2x = 8", "x = 4"], '
                                  '"notes": ["-3", "÷ 2"]} (LaTeX lines, a note on each arrow: what is done to both sides); a '
                                  'linear system (pivot de Gauss): each line the whole system, "\\begin{cases} x+y+z=6 \\\\ '
                                  '2x+y-z=1 \\\\ x-y+2z=5 \\end{cases}", the note the row operation "L₂ ← L₂ − 2L₁", the last '
                                  'line the solution "z = 3, y = 2, x = 1" (every line is checked to keep the solution; each reduction is worked '
                                  'out term by term beside the steps by the program: no TEX_FORMULA repeating the operations; '
                                  'an augmented TABLE goes with its whole system, never its first equation alone)',
    ComponentType.REAL_PART: '{"show": true} the reading of the colour bands of a resistor appears, {"on": true} an LED '
                             'lights up; initial_state {"part": "resistor", "value": 4700, "label": "Résistance"}, "part" one '
                             'of resistor, led, capacitor, electrolytic, transistor, diode, battery-9v, battery-aa, '
                             'potentiometer, switch, pushbutton, motor, ldr, arduino-uno, breadboard; and the Seeed boards '
                             'and Grove modules (a module plugs into its board with one 4-wire Grove cable): seeeduino, '
                             'xiao-esp32, grove-button, grove-buzzer, grove-light-sensor, grove-temperature-sensor, '
                             'grove-potentiometer, grove-4digit-display, grove-oled, grove-ir-emitter',
    ComponentType.NE555: '{"on": true} it oscillates (astable: its output blinks), {"high": true} / {"high": false} its output '
                         '(a monostable\'s pulse); ports gnd, trig, out, reset, ctrl, thres, disch, vcc (pins 1 to 8); '
                         'initial_state {"mode": "astable", "r1": 1000, "r2": 10000, "c": 1e-7}: its frequency and duty '
                         'cycle are worked out and written on it (monostable: "r1", "c": its pulse T = 1,1 R1 C)',
    ComponentType.D_FLIPFLOP: '{"q": 1} / {"q": 0} its output after a clock edge, {"clock": true} a rising edge (its clock '
                              'triangle flashes); ports d, clk, q, q_bar',
    ComponentType.FUNCTION_GENERATOR: '{"on": false} its output off (on by default); ports out, ground (wire out to the circuit '
                                      'and to an OSCILLOSCOPE ch1, ground to 0 V and to the scope\'s ground); initial_state '
                                      '{"wave": "sine" | "square" | "triangle" | "sawtooth" | "dc", "frequency": 1000 (Hz), '
                                      '"amplitude": 2 (peak volts), "offset": 0}',
    ComponentType.OSCILLOSCOPE: '{"measure": "period" | "amplitude" | "tau" | "phase" | "gain" | "energy" | "regime"} the cursors of that measure '
                                'and its value, worked out (period: Δt and f; amplitude: ΔV peak to peak; tau: an RC step\'s '
                                'time constant at 63 %; phase: the lag of ch2 behind ch1 in µs and degrees; gain: Vs / Ve); '
                                '{"on": true} the beam draws the traces (on from its pop by default); ports ch1, ch2, '
                                'ground; initial_state {"ch1": {"source": "<FUNCTION_GENERATOR id>", "label": "Ve"}, '
                                '"ch2": {"source": "<id>", "filter": {"type": "lowpass" | "highpass", "fc": 1000}, '
                                '"label": "Vs"}} (ch2 = the output of a first-order RC filter, its exact steady state) or a '
                                'channel of its own {"wave": "sine", "frequency": 50, "amplitude": 10} or an RC step '
                                '{"wave": "charge" | "discharge", "amplitude": 5, "tau": 0.001} (give "c" too and "energy" shows ½ C U²) or a series '
                                'RLC switched on {"wave": "rlc", "amplitude": 5, "r": 20, "l": 0.01, "c": 1e-6} (period: '
                                'its pseudo-period and Q; amplitude: its overshoot; regime: critical or aperiodic); "time_div" (s per '
                                'division) and each channel\'s "volt_div" are chosen for you when left out',
    ComponentType.BODE_PLOT: '{"asymptotes": true} the straight-line asymptotes and their slope, {"cutoff": true} fc and its '
                             'gain (−3 dB) and phase, {"at": <frequency in Hz>} a point read on the curves; initial_state '
                             '{"filter": "lowpass" | "highpass" | "bandpass", "fc": 1000, "order": 1 | 2, "q": 0.707, '
                             '"phase": true} (the gain in dB and the phase against a log frequency axis, worked out exactly), or the '
                             'parts instead of fc: {"filter": "lowpass", "r": 1600, "c": 1e-7} an RC, {"filter": '
                             '"bandpass", "r": 10, "l": 0.01, "c": 1e-6} a series RLC (f0 and Q worked out)',
    ComponentType.TIMING_DIAGRAM: '{"until": n} the first n steps drawn (else drawn from left to right on its own), '
                                  '{"cursor": n} step n picked out, each signal\'s level read there; initial_state '
                                  '{"steps": 16, "signals": [{"name": "CLK", "clock": 2}, {"name": "D", "bits": '
                                  '"0011110000111100"}, {"name": "Q", "dff": {"d": "D", "clk": "CLK"}}, {"name": "Q2", '
                                  '"toggle": "CLK"}, {"name": "S", "gate": "and" | "or" | "xor" | "nand" | "nor" | "not", '
                                  '"inputs": ["A", "B"]}]} (1 to 6 signals, each from earlier ones; the flip-flops take D '
                                  'on the rising edge, worked out exactly)',
    ComponentType.PART_3D: '{"turn": true} it turns round on itself, {"view": k} seen from another side (30° a step); '
                           'initial_state {"part": one of resistor, led, diode, capacitor-ceramic, capacitor-electrolytic, '
                           'transistor-to92, transistor-to220, ic-dip8 (an NE555, an AOP), ic-dip14, pushbutton, crystal, '
                           'buzzer, potentiometer, inductor, pin-header; or an object: magnifying-glass, gears, bar-magnet, '
                           'coil (with its iron core), pendulum, plate-capacitor, piston-cutaway, mosfet-cutaway (source, '
                           'gate, drain, cut open), coins (three piles, growing), torus; "label": "Le NE555"} (in 3D, as it is '
                           'in the hand: to show what a thing looks like before its symbol or its graph; a thing that moves or '
                           'is measured keeps its own piece: OSCILLATOR, FIELD_LINES, OPTICS...)',
    ComponentType.SPECTRUM: '{"step": n} the first n harmonics in (their bars, and the signal rebuilt from them over the '
                            'real one; else one after the other on their own); initial_state {"wave": "square" | '
                            '"triangle" | "sawtooth" | "sine", "frequency": 1000, "amplitude": 1, "harmonics": 9} or '
                            '{"source": "<FUNCTION_GENERATOR id>"}, with an optional "filter": {"type": "lowpass", "fc": '
                            '1000} (the harmonics after the filter); the amplitudes are the exact Fourier series',
    ComponentType.OHMMETER: NO_STATE + '; the multimeter in Ω / continuity: reads a resistance with the "measure" action '
                            '("unit": "Ω", the value worked out between the two pins), beeps under 30 Ω; the circuit '
                            'is off (it brings its own small source)',
    ComponentType.POWER_SUPPLY: '{"output": true} its output on, {"voltage": v} turned to v, {"cc": true} limiting the '
                                'current (the CC light); ports negative, positive; initial_state {"voltage": 12, '
                                '"current_limit": 2, "label": "Alimentation"}',
    ComponentType.FREE_BODY: '{"step": n} the first n forces, {"axes": true}, {"project": true} components, {"sum": true} the '
                             'resultant and a = ΣF/m (worked out), {"move": true}; initial_state {"body": "block", "mass": 2, '
                             '"incline": 30, "forces": [{"name": "Poids", "symbol": "P", "x": 0, "y": -19.6}, ...]} (N, y up)',
    ComponentType.KINEMATICS: '{"go": true}, {"strobe": true}, {"vectors": true} v and a, {"components": true} instead of it: its advance (always the same) and its fall (growing), two arrows, '
                              '{"graphs": true} x(t) v(t); initial_state {"kind": "projectile" | "uniform" | "accelerated" | "free_fall", "v0": [10, 5], "a": 2, '
                              '"time": 3 (seconds, "uniform" and "accelerated" only, 4 without it), optional "height": 1.5 (m above the ground it falls to; with it "v0": [5, 0] is thrown STRAIGHT AHEAD), "beside": true (the same ball '
                              'let go at the same time next to it: both land together)}; the ball moves, its fall and its speed are worked out: never add one yourself',
    ComponentType.COLLISION: '{"go": true}, {"balance": true} momentum and energy before / after (worked out); initial_state '
                             '{"m1": 2, "v1": 5, "m2": 3, "v2": -2, "type": "elastic" | "inelastic"}',
    ComponentType.OSCILLATOR: '{"go": true}, {"energy": true}, {"graph": true} x(t), {"period": true} (worked out: a pendulum\'s exact '
                              'period at its angle, with its angle in radians, its sine and how far they part), {"details": true} '
                              'those lines alone, {"count": 10} ten oscillations timed (n × T); initial_state '
                              '{"kind": "spring", "k": 100, "m": 1, "damping": 0.1, "x0": 0.1} or {"kind": "pendulum", "L": 1, "theta0": 20}',
    ComponentType.ORBIT: '{"go": true}, {"force": true} the pull, {"speed": true} faster near the centre, {"areas": true} '
                         'equal areas in equal times, {"ratio": true} the distances r_P, r_A and how much faster at P '
                         '(worked out; P and A always named on it); initial_state {"e": 0.5, "central": "Terre", "body": "Satellite"}',
    ComponentType.WAVE: '{"go": true} sends the wave (never given: from its pop), {"mark": true} picks out one point '
                        'that only goes up and down (back and forth for a spring), {"energy": true} an arrow "Énergie" '
                        'travelling with it; initial_state {"mode": "rope" | "water" | "crowd" | "spring", "kind": '
                        '"pulse" | "continuous" | "standing", "loops": 1 to 6} (standing: a rope tied at both ends, '
                        'nodes still and named, antinodes swinging, "loops" its antinodes (the harmonic: 1, 2, 3...), '
                        '{"parts": true} the two waves going opposite ways, each on its own rope over it, = their sum; '
                        'no "energy" arrow on a standing wave: its energy does not travel; crowd: an ola, spectators standing up in turn; spring: a longitudinal '
                        'wave, as sound, its compressions named)',
    ComponentType.TUNNEL: '{"bounce": true} the dot runs into the wall and bounces back (what we expect); '
                          '{"tunnel": true} it comes out on the other side, the wall left whole (the quantum effect); '
                          'initial_state {"particle": "Particule", "barrier": "Mur"} (short texts; the view zooms in '
                          'on the tube first; never given a state, it tunnels through)',
    ComponentType.BREADBOARD: '{"step": n} the first n parts plugged in, with their jumpers (one more on the words '
                              'that add it); {"on": ["led1", "heater1"]} the LED lit, the heater glowing; initial_state '
                              '{"parts": [{"id": "r1", "kind": "RESISTOR", "label": "R1 10 kΩ"}, {"id": "u1", "kind": '
                              '"OPAMP", "label": "LM358"}], "nets": [["+12 V", "r1.left", "u1.vcc"], ["r1.right", '
                              '"u1.in_minus"], ["0 V", "u1.gnd"]]} (kinds and leads: RESISTOR, THERMISTOR, DIODE, HEATER '
                              'left/right or anode/cathode, LED anode/cathode, POTENTIOMETER left/wiper/right, MOSFET '
                              'gate/drain/source, BJT base/collector/emitter, OPAMP out/in_minus/in_plus/gnd/vcc; a net led by "+12 V" or "0 V" goes '
                              'to that rail; laid out by the renderer, no positions)',
    ComponentType.SUPPLY_RAIL: NO_STATE + '; the supply symbol, its voltage as its label ("+12 V"), port terminal',
    ComponentType.RESISTOR: NO_STATE + '; its value in its label ("R1 10 kΩ")',
    ComponentType.POTENTIOMETER: NO_STATE + '; ports left, right and wiper (the middle point: a setpoint); label "P1 10 kΩ"',
    ComponentType.THERMISTOR: '{"hot": true} it warms (its resistance falls: a CTN); label "CTN 10 kΩ"',
    ComponentType.OPAMP: '{"high": true} its output at the high level, {"high": false} low; ports in_plus, in_minus, out, '
                         'vcc (to the + supply), gnd (to 0 V, or to a - supply for a negative output); label "AOP (LM358)". '
                         'ONE AOP circuit per scene; every resistor with its value ("R1 10 kΩ", "Rf 20 kΩ"); the input '
                         'signal a POWER_SUPPLY labelled "Ve" with "output": true; every voltage measured is worked out '
                         'by the program (an ideal AOP: V+ = V- with feedback, else a comparator, its output within its '
                         'supplies) and a wrong one is sent back; the layout is the program\'s (feedback over the AOP, '
                         'inputs on the left, the supply as a "+12 V" symbol on its pin)',
    ComponentType.MOSFET: '{"on": true} it conducts (gate high), {"on": false} it blocks; ports gate, drain, source (to 0 V)',
    ComponentType.BJT: 'initial_state {"polarity": "pnp"} a PNP (default NPN: its emitter to 0 V; a PNP\'s emitter to the + '
                       'supply); {"mode": "blocked"} no base current, no collector current; {"mode": "active"} a small base '
                       'current controls a collector current β times larger (Ic = β × Ib); {"mode": "saturated"} fully on, '
                       'like a closed switch ({"on": true} is the same as saturated, {"on": false} as blocked); the mode is '
                       'written beside it. Ports base (through a base resistor, from the command), collector (to the load, '
                       'then the + supply), emitter (to 0 V). Label "T1 (NPN, β = 100)". The transistor of a lesson on '
                       '"le transistor" or "le transistor bipolaire" is a BJT, never a MOSFET nor a SWITCH',
    ComponentType.DIODE: NO_STATE + '; ports anode, cathode',
    ComponentType.CAPACITOR: '{"charged": true} charged (its + and − plates marked), {"charged": false} discharged; ports '
                             'left, right; initial_state {"polarized": true} an electrolytic capacitor (its + on the left '
                             'lead); label "C 100 µF"',
    ComponentType.INDUCTOR: '{"on": true} a current flows in it; ports left, right; label "L 10 mH"',
    ComponentType.ZENER_DIODE: '{"on": true} it conducts (reverse, at its Zener voltage); ports anode, cathode; label "Zener 5,1 V"',
    ComponentType.PHOTODIODE: '{"lit": true} light falls on it; ports anode, cathode',
    ComponentType.LDR: '{"lit": true} light falls on it (its resistance falls); ports left, right; label "LDR"',
    ComponentType.FUSE: '{"blown": true} it has blown (the circuit is open); ports left, right; label "Fusible 1 A"',
    ComponentType.CRYSTAL: '{"on": true} it oscillates; ports left, right; label "Quartz 16 MHz"',
    ComponentType.MOTOR: '{"on": true} it turns; ports left, right; label "Moteur 6 V"',
    ComponentType.BUZZER: '{"on": true} it sounds; ports left, right; label "Buzzer"',
    ComponentType.SPEAKER: '{"on": true} it plays; ports left, right; label "Haut-parleur 8 Ω"',
    ComponentType.LED: '{"on": true} lit; ports anode, cathode (with a resistor in series)',
    ComponentType.HEATER: '{"on": true} it heats (heat rising from it); ports left, right; label "Résistance chauffante 12 V"',
    ComponentType.TIDES: '{"points": true} marks the near point, the centre and the far point; {"forces": true} the '
                         'Moon\'s pull on each, to scale; {"relative": true} what is left once the centre\'s pull is '
                         'taken away (the water moves away from the centre on both sides); {"stretch": true} the '
                         'ocean stretches into two bulges (high tide), low tide between; {"spin": true} the Earth '
                         'turns with a port: two high tides a day; {"sun": "aligned"} / {"sun": "square"} vives-eaux '
                         '/ mortes-eaux; initial_state {} (all drawn and labelled; never given a state, it plays '
                         'points, forces, relative, stretch, spin in turn)',
    ComponentType.LANES: '{"active": true|false} (false stops the lanes, true sets them off again); initial_state '
                         '{"lanes": [{"label": "File rapide", "rate": 1.5}, {"label": "File lente", "rate": 0.5}], '
                         f'"icon": one of {list(LANE_ICONS)}, "label": "Péage"}}; 2 to 4 lanes, "rate" = how many '
                         'go through per second (0.2 to 3)',
    ComponentType.VOLTMETER_PROBES: NO_STATE + '; reads a voltage with the "measure" action (on a BREADBOARD, a '
                                               'probe on a part\'s lead: "<board id>.<part id>.<lead>"); '
                                               'initial_state {"label": "Voltmètre"}',
}
from app.pieces import DRAWN                                            # noqa: E402
PIECE_TYPES = frozenset(DRAWN)
DRAWN_COMPONENTS = frozenset(ComponentType(kind) for kind in DRAWN)
STATES.update({ComponentType(kind): piece.doc for kind, piece in DRAWN.items()})   # the drawn pieces (app/pieces)
ACTIONS = ("spawn", "set_state", "start_flow", "stop_flow", "fade_out", "set_value", "measure", "move_along", "move", "zoom_in", "zoom_out", "connect",
           "emphasize")
SEMANTIC_POSITIONS = ("TOP_LEFT", "TOP", "TOP_RIGHT", "LEFT", "CENTER", "RIGHT",
                      "BOTTOM_LEFT", "BOTTOM", "BOTTOM_RIGHT")
# For a thing no piece shows: CARD_SCENE, cards the program draws. Chosen over the LLM drawing its own SVG by the
# A/B trial of 2026-11-21 on the same scripts (orbit, water cycle, volcano): more readable, cheaper, better QA.
# The user, 2026-11-21: in the water cycle and the volcano drawn with 3D objects and cards, the objects "did not speak":
# nothing showed where things are and what goes from one to the other. A place and its flows: LANDSCAPE.
CARD_RULE = """  * the Earth's water or a volcano (the water cycle, evaporation, rain, runoff, infiltration, a groundwater; the
    magma chamber, the conduit, an eruption, lava, ash): ONE LANDSCAPE, the place drawn by the program in
    cross-section, and each thing that goes from one place to another as a flow ("from": "sea", "to": "cloud",
    "kind": "vapour", "label": "Évaporation"), {"step": n} on the words that name each, {"erupt": true} on the
    eruption. Never OBJECT icons (drops, clouds, rocks) or cards put side by side for it: they show things, never
    where they are nor what goes where.
  * a thing NO other piece shows (an object, a place, a living thing, a process with no piece of its own:
    the stomach, a beehive): ONE CARD_SCENE, 1 to 4 cards, never another piece bent into
    it. Each card: an icon (a name of the OBJECT icons above, drawn in relief; else a Lucide icon name), a short
    French title and text; links for a process ("donc", "attire"); {"step": n} on the words that name each card.
    Only when no other piece fits: a circuit, a graph, a formula, a table... stay theirs."""


# INSTANCE_NOT_LABEL (the microprocessor video of 2026-12-07, the user's review: scene 1 showed a card "Phrase en
# français: Vous tapez une phrase lisible", scene 2 the steps "Code source lisible -> Traduction -> Code machine
# binaire": the kind of thing written out, where a real sentence, real code and real bits were wanted).
CONTENT_NOUNS = re.compile(r"\b(?:phrases?|textes?|mots?|codes?|programmes?|instructions?|données|valeurs?|nombres?|"
                           r"chiffres?|messages?|signal|signaux|trames?|fichiers?|commandes?|requêtes?|caractères?|"
                           r"lettres?|octets?|bits?)\b", re.IGNORECASE)
# what makes a text a real example: a digit, quotes, code punctuation, or a word in capitals (ADD, MOV, ASCII)
CONCRETE = re.compile(r"\d|[«»\"“”`=(){}\[\];<>_#*+/]|\b[A-Z]{2,}\b")


def label_texts(brief):
    """(where, name, whole text) of what a brief writes in its boxes: each card (its title names it, its text may
    hold the example), each chain step, each object's label."""
    out = []
    for e in brief.entities:
        state = e.initial_state if isinstance(e.initial_state, dict) else {}
        if e.type == ComponentType.CARD_SCENE:
            out += [(f"the card « {c.get('title')} »", str(c.get("title") or ""), f"{c.get('title') or ''} {c.get('text') or ''}")
                    for c in state.get("cards") or [] if isinstance(c, dict)]
        elif e.type == ComponentType.CHAIN:
            out += [(f"the step « {step} » of {e.id}", step, step) for step in state.get("steps") or []
                    if isinstance(step, str)]
        elif e.type.value in ("OBJECT", "ICON") and isinstance(state.get("label"), str) and state["label"].strip():
            out.append((f"the label « {state['label']} » of {e.id}", state["label"], state["label"]))
    return out


def meta_labels(order, briefs):
    """A box that names a kind of content instead of showing one (INSTANCE_NOT_LABEL): a content noun and no
    concrete token (CONCRETE). Blocking for agent005 too (visual_gate): it is read in the storyboard, not estimated."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        for where, name, text in (label_texts(brief) if brief is not None else []):
            noun = CONTENT_NOUNS.search(name)
            if noun and not CONCRETE.search(text):
                errors.append(f"scene {scene_id}: {where} names a kind of {noun.group(0).lower()} instead of showing "
                              f"one: put on screen the real {noun.group(0).lower()} the narration means (a real sentence "
                              f"« Bonjour ! », real code « if bouton == 1: », the real bits « 01000010 », real numbers "
                              f"« 2, 3, 5, 7 »), its kind at most as a short title")
    return errors


# The "drawn" channels (theme chalk, user request 2026-12-07 after a maths video drawn from real data: « remplacer
# les cartes textuelles par des démonstrations mathématiques »): what a slide is made of. A scene of these only, with
# at least one card or icon, presents the subject instead of showing it (the Riemann run of 2026-12-07, scene 5:
# three cards « Hardy, 1914 », « Infinité de zéros », « Pas encore tous » and a formula).
DECK_TYPES = frozenset(ComponentType(t) for t in (
    "CARD_SCENE", "OBJECT", "ARROW_ANNOTATION", "TEX_FORMULA", "COINS", "BANK", "CART", "TRENDING_UP",
    "TRENDING_DOWN", "SCALE", "WATER_TANK", "PIPE_VALVE", "CHAIN"))
DECK_MARKS = frozenset(ComponentType(t) for t in ("CARD_SCENE", "OBJECT", "CHAIN"))     # a CHAIN: boxes of words (the processor video, 2026-12-22)
LABELS_MAX = 1
DRAWN_NOTE = """

DEMONSTRATION FIRST (this channel: the viewer must see one real example happen, never read what the voice says).
THESE RULES COME BEFORE EVERY RULE ABOVE. In a scene that has a worked-out piece or a "show", forget what is said above of rich
scenes with several things, instruments, a badge, a set_value for each number, an action every second, a graph in each video, cards
for a thing no piece shows, and the film behind the hook (it is chosen elsewhere: no "footage").
- Every scene shows the thing itself with true values: a worked-out piece, a circuit that is switched on, a graph with its
  curve, something that moves. The program works out every value of a piece: never write one yourself.
{pieces}
- A date, a person, an event: a TIMELINE (the date on it) and ONE drawing of what was found, never cards about it.
- A worked-out piece FILLS ITS SCENE: alone, with at most one short formula above it (no TIMELINE, no second piece,
  no annotation beside it); the piece already writes its values: never a formula repeating them. It is played step by
  step: {{"step": 1}} at 0, then one set_state {{"step": n}} for EACH next step, its "cue" the words that NAME what that step makes
  appear or light, where they are said for the first time: never a word of a later sentence (the picture would be late), nor a word
  before (it would give it away). All its layers seen before the scene ends, and no other action to fill the time.
- Never the same picture in more than 2 scenes (a piece with the same kind of drawing, whatever its numbers), never the
  same one twice in a row unchanged.
- A scene that comes with "show" (the script chose its picture): draw EXACTLY that, its piece with that initial_state
  (a TIMELINE: those events; a TEX_FORMULA: that relation), played as "sees" says; you may add one short formula
  above a piece, nothing else. Never another piece, never other values. "BUILT" is not a type: build the scene from its
  "parts" (real entities, wired if it is a circuit) and make its "change" HAPPEN with actions after the spawns, up to its "result", still
  on screen when the scene ends (with the voice off, the picture alone must show the "idea").
- CHAIN, CARD_SCENE and OBJECT icons only write words: never as the whole scene; at most {labels} ARROW_ANNOTATION in a scene.
- Minimal text: labels are numbers, symbols, units or a few words; never a sentence on screen (the voice says it), no
  "subtitle" (null)."""
DRAWN_PIECES = {
    "math": """- Prime numbers with PRIME_SIEVE, PRIME_STAIRS (how many there are), PRIME_BLOCKS (their thinning); the zeta function
  with ZETA_LINE, a series reaching its value with CONVERGENCE; any function with AXES_GRAPH and CURVE_PLOT.""",
    "electronics": """- A text or code as real bits with TEXT_BITS and CODE_RUN, transistors deciding with GATE_SWITCHES, a clock with
  CLOCK_RACE, an LED and its resistor with LED_RESISTOR, series and parallel with LAMPS, a sensor with VOLTAGE_DIVIDER, a
  capacitor with RC_CHARGE, dimming with PWM_LIGHT, an amplifier with AMPLIFIER,
  what a disk, a memory and a processor keep with POWER_CUT, a number made of bits with BIT_VALUES, the inside of a chip with CHIP_ZOOM, how small a transistor is with HAIR_SCALE; any other circuit is wired and switched on.""",
}


def drawn_note(domain):
    return DRAWN_NOTE.format(pieces=DRAWN_PIECES.get(domain, "- One experiment or one case with its amounts, moving on screen."),
                             labels=LABELS_MAX)


def slide_decks(order, briefs):
    """A scene of cards, icons, formulas and notes only (DECK_TYPES), with a card or an icon: a slide. Only for the
    drawn channels (DRAWN_NOTE); blocking for agent005 there too (visual_gate)."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        kinds = {e.type for e in brief.entities} if brief is not None else set()
        photo = brief is not None and any((e.initial_state or {}).get("illustration") for e in brief.entities)      # a real thing, shown alone
        if kinds and kinds <= DECK_TYPES and kinds & DECK_MARKS and not (photo and len(brief.entities) == 1):
            errors.append(f"scene {scene_id} is a slide (only {', '.join(sorted(k.value for k in kinds))}): show the "
                          f"thing itself: a worked-out piece of this subject, a circuit that works "
                          f"or a graph with its curve; for a date or a person, a TIMELINE and one drawing "
                          f"of what was found; cards only beside them, for what no piece shows")
    return errors


def label_load(order, briefs):
    """A demonstration channel's scene with more notes than LABELS_MAX: the screen says it instead of showing it."""
    errors = []
    for scene_id in order:
        notes = [e.id for e in briefs[scene_id].entities if e.type == ComponentType.ARROW_ANNOTATION] if briefs.get(scene_id) else []
        if len(notes) > LABELS_MAX:
            errors.append(f"scene {scene_id}: {len(notes)} notes ({', '.join(notes)}): keep {LABELS_MAX} at most, the voice says the rest")
    return errors


# what a piece already writes beside it: a formula saying it again is an echo (the chalk trial: Re(s) = 1/2 above
# ZETA_LINE, which writes « la droite critique : Re(s) = 1/2 »)
PIECE_SAYS = {"ZETA_LINE": re.compile(r"(?:\\Re|Re)\s*\(?s\)?\s*=\s*(?:\\frac\{1\}\{2\}|1/2|\\tfrac\{1\}\{2\}|0[.,]5)"),
              "CONVERGENCE": re.compile(r"\\pi\s*\^\s*\{?2\}?\s*/\s*6|\\frac\{\\pi\s*\^\s*\{?2\}?\}\{6\}|\\sum"),
              "PRIME_STAIRS": re.compile(r"\\frac\{x\}\{\\ln\s*x\}|x\s*/\s*\\ln\s*x|\\pi\s*\(x\)")}


def piece_problems(order, briefs):
    """A drawn channel's pieces (the chalk trial of 2026-12-07): a piece sharing its scene with more than one short
    formula (shrunk until unreadable), a formula repeating what the piece writes, and the same piece too often."""
    from app.pieces import DRAWN
    errors, used = [], {}
    previous = None
    for scene_id in order:
        brief = briefs.get(scene_id)
        if brief is None:
            continue
        pieces = [e for e in brief.entities if e.type.value in DRAWN]
        if not pieces:
            previous = None
            continue
        others = [e for e in brief.entities if e not in pieces]
        formulas = [e for e in others if e.type == ComponentType.TEX_FORMULA]
        if len(pieces) > 1 or len(others) > 1 or (others and not formulas):
            errors.append(f"scene {scene_id}: {pieces[0].id} shares the scene with "
                          f"{', '.join(e.id for e in pieces[1:] + others)}: a worked-out piece fills its scene, alone "
                          f"with at most one short formula above it (it is shrunk until its values cannot be read)")
        for piece in pieces:
            says = PIECE_SAYS.get(piece.type.value)
            for f in formulas:
                if says and says.search(str(f.initial_state.get("latex") or "")):
                    errors.append(f"scene {scene_id}: {f.id} repeats what {piece.id} already writes beside it: "
                                  f"remove it, or show something the piece does not")
            if not goes_on((piece.type.value, piece.initial_state)):
                used.setdefault(picture(piece.type.value, piece.initial_state), []).append(scene_id)
        mark = [(p.type.value, json.dumps(p.initial_state, sort_keys=True)) for p in pieces]
        if mark == previous:
            errors.append(f"scene {scene_id}: the same {pieces[0].type.value} as the scene before, unchanged: show "
                          f"what this sentence adds (another piece, other values, a step further)")
        previous = mark
    timelines = [s for s in order if briefs.get(s) is not None
                 and any(e.type == ComponentType.TIMELINE for e in briefs[s].entities)]
    if len(timelines) > TIMELINE_SCENES_MAX:
        errors.append(f"scenes {', '.join(timelines)}: a TIMELINE in {len(timelines)} scenes (at most "
                      f"{TIMELINE_SCENES_MAX}): the dates are said; show what was found instead")
    for (kind, mode), scenes in used.items():
        if len(scenes) > PIECE_SCENES_MAX:       # the script's own rule (show_problems), in a series too: 3 scenes of the same cases bored (2026-12-23)
            errors.append(f"scenes {', '.join(scenes)}: {kind}{'' if mode == '{}' else ' ' + mode} in {len(scenes)} scenes "
                          f"(at most {PIECE_SCENES_MAX}, whatever its numbers): the "
                          f"video says one thing over and over; pick each scene's piece from its sentence")
    return errors


from app.pieces import choice, timing   # noqa: E402
from app.pieces.placed import place   # noqa: E402
from app.pieces.show import BUILT, PIECE_SCENES_MAX, drawn_channel, goes_on, picture, shown   # noqa: E402  (the theme draws: chalk)
TIMELINE_SCENES_MAX = 2     # dates are said; 6 timelines in 12 scenes (trial 3) is a history lesson


SCREEN_WORDS_MAX = 24       # the labels and notes of a scene, together
ECHO_WORDS = 5              # as many of the voice's words in a row on the screen: read and heard at once


def screen_words(order, briefs, narrations):
    """A demonstration channel's scene that writes too much, or writes what the voice says (the redundancy principle)."""
    plain = lambda text: re.findall(r"\w+", str(text or "").casefold())
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        if brief is None:
            continue
        texts = [whole for _, _, whole in label_texts(brief)]
        texts += [str(e.initial_state.get(k)) for e in brief.entities for k in ("text", "label")
                  if isinstance(e.initial_state.get(k), str) and e.type.value not in ("OBJECT", "ICON") and e.type.value not in PIECE_TYPES]
        count = sum(len(plain(t)) for t in texts)
        if count > SCREEN_WORDS_MAX:
            errors.append(f"scene {scene_id}: {count} words on screen ({SCREEN_WORDS_MAX} at most): keep names, values and units")
        said = " " + " ".join(plain(narrations.get(scene_id))) + " "
        for text in texts:
            words = plain(text)
            if any(" " + " ".join(words[i:i + ECHO_WORDS]) + " " in said for i in range(len(words) - ECHO_WORDS + 1)):
                errors.append(f"scene {scene_id}: « {text[:60]} » writes the voice's sentence: show it happening, or leave it to the voice")
    return errors


def show_kept(order, briefs, shows):
    """A scene whose script chose its picture (app/pieces/show.py) drawn with another one, or other values."""
    errors = []
    for scene_id in order:
        chosen, brief = shows.get(scene_id), briefs.get(scene_id)
        if not chosen or brief is None:
            continue
        name, state = chosen
        if name == BUILT:
            types = {e.type.value for e in brief.entities}
            absent = sorted(set(state.get("parts") or []) - types)
            if absent:
                errors.append(f"scene {scene_id}: the script builds it with {', '.join(absent)}: put them in")
            if not any(a.get("action") not in ("spawn", "despawn") for a in brief.actions):
                errors.append(f"scene {scene_id}: nothing changes once it is drawn: make this happen on screen: {state.get('change')}")
            continue
        found = [e for e in brief.entities if e.type.value == name]
        if not found:
            errors.append(f"scene {scene_id}: the script shows {name} {json.dumps(state, ensure_ascii=False)} here: draw "
                          f"it, with these values")
        elif name not in ("TIMELINE", "TEX_FORMULA") and not any(        # their words may be reworded, not a piece's values
                all(e.initial_state.get(k) == v for k, v in state.items()) for e in found):
            errors.append(f"scene {scene_id}: {found[0].id} must have the script's values "
                          f"{json.dumps(state, ensure_ascii=False)}")
    return errors


# a beginner's picture says it all: « V_commande = 0 V ⇒ I_lampe = 0 » came above the lamp that goes off (part 1, 2026-12-23)
NO_FORMULA = {"TRANSISTOR_SWITCH", "CHIP_ZOOM", "HAIR_SCALE", "GATE_SWITCHES", "POWER_CUT",
              "BIT_VALUES", "BINARY_ADD"}      # they write their own sum: « 2 + 1 = 3 » beside it pushed the cases aside (part 2, 2026-12-23)


def alone_as_written(briefs, shows, where=None):
    """A worked-out piece the script chose stands alone, with the script's values: the storyboard put a badge repeating the title,
    then a photo, beside the chip, and both drawings were halved (part 1 of the series, 2026-12-22); three attempts were spent
    asking for it. Only one short formula may stay above it."""
    from app.pieces import DRAWN
    alone, out = set(DRAWN) | {"PART_3D", "REAL_PART", "LANDSCAPE", "EQUATION_STEPS"}, {}      # the first line of the calculation was written twice, one above the other (trial « moins », 2026-12-26)
    for scene_id, brief in briefs.items():
        name, state = shows.get(scene_id) or (None, None)
        pieces = [e for e in brief.entities if e.type.value == name] if name in alone or (state or {}).get("illustration") else []
        if len(pieces) > 1 and name not in DRAWN:
            pieces = pieces[:1]
        if len(pieces) != 1:
            out[scene_id] = brief
            continue
        formulas = [e.id for e in brief.entities if e.type == ComponentType.TEX_FORMULA][:0 if name in NO_FORMULA or name not in DRAWN else 1]
        kept = {pieces[0].id, *formulas}
        data = brief.model_dump(mode="json")
        gone = {e["id"] for e in data["entities"]} - kept
        if name == "PART_3D":
            state = {**state, "large": True}
        data["entities"] = [e if e["id"] != pieces[0].id else {**e, "initial_state": {**(e.get("initial_state") or {}), **state}}
                            for e in data["entities"] if e["id"] in kept]
        data["connections"] = [c for c in data["connections"] if not {c.get("source_id"), c.get("target_id")} & gone]
        data["actions"] = [a for a in data["actions"] if a.get("target") not in gone and not set(a.get("path") or []) & gone]
        if name == "PART_3D" and not any((a.get("state") or {}).get("turn") for a in data["actions"]):
            data["actions"].append({"at": 0.6, "action": "set_state", "target": pieces[0].id, "state": {"turn": True}})     # its shape is why it is there
        try:
            out[scene_id] = type(brief).model_validate(data)
        except ValueError:                     # the script's own values refused: told as before
            out[scene_id] = brief
            continue
        if gone:
            print(f"--- agent004: scene {scene_id}: {name} alone: {', '.join(sorted(gone))} left out", file=sys.stderr, flush=True)
    return out


def steps_on_words(brief, narration, duration, cut=False):
    """The drawn piece's steps on the words that say them (app/pieces/timing.py)."""
    data = brief.model_dump(mode="json", exclude_none=True)
    moved = timing.on_the_words(data, narration, duration, cut)
    if not moved:
        return brief
    try:
        out = type(brief).model_validate(data)
    except ValueError as exc:                  # never worse than the model's own words
        print(f"--- {AGENT}: scene {brief.scene_id}: steps left on the model's words: {str(exc)[:200]}", file=sys.stderr, flush=True)
        return brief
    print(f"--- {AGENT}: scene {brief.scene_id}: {'; '.join(moved)}", file=sys.stderr, flush=True)
    return out


def card_problems(order, briefs):
    """A card whose icon is neither an OBJECT icon (3D) nor a Lucide icon: sent back with close names (never a "?"
    on screen)."""
    from app.render.icons import FALLBACK, find_icon, near
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        for e in brief.entities if brief else []:
            if e.type != ComponentType.CARD_SCENE:
                continue
            for card in e.initial_state.get("cards") or []:
                icon = card.get("icon") if isinstance(card, dict) else None
                if isinstance(card, dict) and not fluent3d.png_path(icon) and find_icon(icon) == FALLBACK:
                    close = near(icon) or ["circle", "box", "sparkles"]
                    errors.append(f'scene {scene_id}: {e.id}: no icon "{icon}": pick an OBJECT icon or a Lucide name, '
                                  f'e.g. {", ".join(close)}')
    return errors


SCATTERED_OBJECTS = 3      # this many OBJECTs in a scene, none linked, moved or pointed at: decoration


def scattered_objects(order, briefs):
    """OBJECT icons side by side with nothing linking them (the water cycle of 2026-11-21, scenes 3 to 5: a cloud, a
    droplet, an ice crystal, a condensation nucleus scattered in the frame; the user: "ça ne parlait pas")."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        if not brief:
            continue
        linked = {c.source_id for c in brief.connections} | {c.target_id for c in brief.connections}
        linked |= {a.get("target") for a in brief.actions if a.get("action") in ("move", "move_along")}
        linked |= {(e.initial_state or {}).get("target") for e in brief.entities if e.type == ComponentType.ARROW_ANNOTATION}
        loose = [e.id for e in brief.entities if e.type == ComponentType.OBJECT and e.id not in linked]
        if len(loose) >= SCATTERED_OBJECTS:
            errors.append(f"scene {scene_id}: {', '.join(loose)} are OBJECT icons side by side that nothing links: they "
                          f"show things, never what goes where. Show the process: ONE LANDSCAPE (a place and its flows) "
                          f"for the water or a volcano, a CHAIN for steps, or keep at most 2 objects that the narration uses")
    return errors


CARD_ALONE_WITH = {ComponentType.BAR_CHART, ComponentType.PIE_CHART, ComponentType.TABLE, ComponentType.AXES_GRAPH,
                   ComponentType.CURVE_PLOT, ComponentType.CHAIN, ComponentType.LANDSCAPE, ComponentType.TIMELINE}


def cards_beside_charts(order, briefs):
    """A CARD_SCENE sharing its scene with a chart (the volcano of 2026-11-21, scene 6: the cards shrank beside a bar
    chart, their text unreadable, the two overlapping)."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        types = {e.type for e in brief.entities} if brief else set()
        if ComponentType.CARD_SCENE in types and types & CARD_ALONE_WITH:
            other = ", ".join(sorted(t.value for t in types & CARD_ALONE_WITH))
            errors.append(f"scene {scene_id}: a CARD_SCENE needs the whole width; with {other} its cards shrink "
                          f"unreadable: put the cards or the {other} in a scene of its own, or the numbers in the cards' text")
    return errors


# units no dial reads (the water cycle of 2026-11-21: "Hauteur de pluie 1 mm" on a dial, after the GAUGE rule)
NOT_ON_A_DIAL = re.compile(r"^(?:[mck]?m|[mck]?m[²³23]|[mc]?L|l|%|[kM]?J|kWh|hPa·?%)$")


def gauges_off_dial(order, briefs):
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        if not brief:
            continue
        units = {}
        for e in brief.entities:
            if e.type == ComponentType.GAUGE and (e.initial_state or {}).get("unit"):
                units[e.id] = str(e.initial_state["unit"]).strip()
        for a in brief.actions:
            if a.get("action") == "set_value" and a.get("unit"):
                units[a.get("target")] = str(a["unit"]).strip()
        for e in brief.entities:
            if e.type == ComponentType.GAUGE and NOT_ON_A_DIAL.match(units.get(e.id, "")):
                errors.append(f"scene {scene_id}: the GAUGE {e.id} ({(e.initial_state or {}).get('label')!r}) shows "
                              f"{units[e.id]}, a value no dial reads: write it in a TEX_FORMULA or a label instead")
    return errors


from app.render.fritzing import band_colours_named    # noqa: E402


def reading_repeated(order, briefs):
    """A text repeating the bands of a REAL_PART resistor, which the program already reads under it (the resistor run
    of 2026-11-21: "Rouge, violet, orange, doré : 27 kΩ ±5 %" written again over the reading)."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        if not brief or not any(e.type == ComponentType.REAL_PART and (e.initial_state or {}).get("part") == "resistor"
                                for e in brief.entities):
            continue
        for e in brief.entities:                     # its own label too (the run's case)
            state = e.initial_state or {}
            if band_colours_named(f"{state.get('text') or ''} {state.get('label') or ''} {state.get('latex') or ''}"):
                errors.append(f"scene {scene_id}: {e.id} repeats the colours of the resistor's bands, which the "
                              f"REAL_PART already reads under it: remove it, or say what the reading means instead")
    return errors


COMPONENTS_FOR_PROMPT = "\n".join(f"  * {t.value}: ports {list(PORTS[t]) or 'none'}, set_state {STATES[t]}"
                                  for t in PORTS)

# llm_call sends a single user message, so the "system" instructions open the prompt.
PROMPT = """ROLE: You are the visual director of an educational animation studio. You do not draw and
you do not write code: you describe each scene as real components, the wires between them, and
timed actions. A deterministic renderer draws exactly what you describe, nothing more.

TASK: For each scene below, build a rich, multi-layered scene that SHOWS what the narrator says,
moment by moment: the main diagram (components and wires), the instruments that measure it, and
the key numbers. Decompose the narration into the components it talks about, how they are wired,
and a continuous sequence of actions in the order the narrator explains it. Example: spawn the
battery, spawn the lamp, close the switch, start the flow, turn the lamp on, read the current on
the ammeter, measure the lamp's voltage with the voltmeter probes.

ALLOWED COMPONENTS (the ONLY types and the ONLY port names that exist):
{components}

STRICT RULES:
- NEVER use abstract types like 'box', 'node', or generic rectangles. Every entity's type must be
  one of the components above, written exactly as above.
- NEVER invent arbitrary port names. source_port and target_port must be ports of that
  component's type, exactly as listed above.
- Every connection and every action must refer to entities declared in the same scene.
- KEEP EACH FRAME READABLE: at most {max_entities} entities per scene (instruments included), {max_schematic}
  for a schematic (4 or more of RESISTOR, POTENTIOMETER, THERMISTOR, OPAMP, MOSFET, DIODE, LED, HEATER). One
  circuit per scene, unless the narration compares circuits: then at most two, each one closed. At
  most {max_formulas} TEX_FORMULA per scene, only for real equations, never for notes or sentences.
  Rather than piling everything up, fade out what the narrator has finished with, then spawn
  the next thing.
- Every WIRE_BUS has both of its ports wired; never leave a component unconnected in a circuit.
- NO METAPHORS INSIDE A CIRCUIT: a pure electrical explanation uses only electrical components.
  Never WATER_TANK or PIPE_VALVE in a circuit (not for the earth, not for a reference): use
  EARTH_GROUND, CHASSIS_MASS and dashed connections. Water analogies only when the narration
  itself makes the water comparison.
- CLOSED CIRCUITS: connections must form a loop that starts at BATTERY:positive, goes through each
  component (in by one port, out by its other port) and comes back to BATTERY:negative. Example:
  battery_1:positive -> lamp_1:left_terminal, lamp_1:right_terminal -> battery_1:negative.
  With a switch: battery_1:positive -> switch_1:in, switch_1:out -> lamp_1:left_terminal,
  lamp_1:right_terminal -> battery_1:negative.
  Only leave a circuit open if the narration is explicitly about an open (broken) circuit.
- position: one of {positions}, or scene coordinates [x, y, 0] with x between -6 and 6 and
  y between -3 and 2 (y above 2 is reserved for the text overlay). Each entity gets its own position.
- initial_state may hold "label": a short French name shown under the component (e.g. "Pile").
- WHICH COMPONENTS TO USE:
  * Electrical circuits: BATTERY, LAMP, SWITCH, AMMETER, WIRE_BUS, and VOLTMETER_PROBES to measure
    a voltage (never wired: its probes touch two pins, see "measure").
  * Ground references: CHASSIS_MASS for the circuit's ground / 0 V reference ("GND", "masse"),
    EARTH_GROUND for the protective earth ("terre"). Each has one port, "terminal", wired to the
    node it references: a battery terminal, or a WIRE_BUS placed between two components when the
    reference is a point in the middle of the circuit. A link that exists only optionally (e.g.
    earth to chassis) is a connection with "dashed": true.
  * Concrete objects, everyday analogies and economics: the icon types WATER_TANK, PIPE_VALVE (water
    analogies), COINS, BANK, CART, SCALE, TRENDING_UP, TRENDING_DOWN, GAUGE (money, prices, markets).
    They have a port on each side ("left", "right", "top", "bottom") to show a flow between them.
  * Any other concrete thing (an elevator, a rocket, a person, a house, the Sun, a tree...): an OBJECT,
    with "icon" one of {object_icons}, and its "label". It is drawn like the icon types, ports
    included. Never borrow another type's icon for it: CART is a shopping cart, never an elevator
    (that is OBJECT "elevator"); BANK is a bank, never a building in general (OBJECT "building").
    An icon means what it shows: "zap" is electricity, never a cannon (that is "cannon"); people
    ("users") are never animals ("paw-print" for animals in general, "dog", "bird", "fish"), a
    battery is a BATTERY, never a "zap". When no icon in the list is the thing, use a BODY (a plain
    disc) with its label rather than an icon that shows something else.
  * Queues side by side (lanes at a toll, checkouts in a shop, counters: the analogy of parallel
    branches, of a flow that splits between ways): ONE LANES, never cars or people moved one by one.
    It draws the lanes delimited, each with its label, its vehicles rolling through the gate at its
    "rate" (the faster lane: the higher rate) and the count gone through: every lane keeps going.
  * Maths and physics concepts: AXES_GRAPH with CURVE_PLOT for functions and quantities over time,
    VECTOR_ARROW for forces and velocities (weight / gravity always points DOWN), TEX_FORMULA for
    equations. These have no ports and are never wired.
  * "direction" (VECTOR_ARROW, ARROW_ANNOTATION): "UP", "DOWN", "LEFT" or "RIGHT" for the simple
    cases, or a vector [dx, dy] (two real numbers, not both 0; y points up) when the narration gives a
    tilt or an angle. For an axis tilted 23.5° from the vertical (the Earth's), use [0.4, 0.9].
  * Bicycle mechanics: PEDAL_CRANK, SPROCKET, CHAIN_LINK.
- CURVE_PLOT "func" is a Python expression of x using ONLY x, numbers, pi, e, + - * / ** and
  np.{maths}, e.g. "np.sin(x)", "0.5 * x**2 - 1", "np.exp(-x)". It must match the narration's function
  (linear: straight line, quadratic: parabola, exponential: ever steeper). Put the curve on an
  AXES_GRAPH of the same scene ("axes": its id; give the curve the same position).
- PARAMETRIC CURVES: for a circle, an orbit, an ellipse, a spiral or any closed curve, y = f(x) cannot
  work: give the CURVE_PLOT "x_func" and "y_func" instead of "func", expressions of t (same rules, t
  instead of x), and optionally "t_min" / "t_max" (default 0 and 2*pi: one full turn). A circle of
  radius 2: "x_func": "2*np.cos(t)", "y_func": "2*np.sin(t)"; an elliptic orbit: "3*np.cos(t)",
  "2*np.sin(t)". The renderer keeps equal scales on x and y, so a circle stays round. Never fake a
  closed curve with a sine or a parabola.
- VECTORS ON A CURVE: a force or a velocity of a body moving along a curve (a satellite on its orbit,
  a ball on its trajectory) starts ON the curve: give the VECTOR_ARROW "anchor": {{"curve": "<id of the
  CURVE_PLOT>", "t": <t>}} for a parametric curve (t between its t_min and t_max) or {{"curve": ..., "x":
  <x>}} for y = f(x), instead of guessing a position (still give one: it is ignored). Its "direction"
  can then be "TANGENT" (along the curve: a velocity), "CENTER" (towards the centre of the curve: the
  gravity of the planet at the centre of an orbit) or "OUTWARD", worked out by the renderer, or a
  cardinal as usual ("DOWN" for a weight). A satellite on an orbit "3*np.cos(t)", "3*np.sin(t)" at
  t = 0.785 (45°): velocity {{"anchor": {{"curve": "orbit", "t": 0.785}}, "direction": "TANGENT"}}, gravity
  {{"anchor": {{"curve": "orbit", "t": 0.785}}, "direction": "CENTER"}}.
- MOVING BODIES (only what the mechanics pieces below, KINEMATICS, ORBIT..., do not draw by themselves): a body that moves along a curve (a satellite on its orbit, a planet round the Sun, a
  ball on its trajectory) is a BODY anchored on that curve ("anchor": {{"curve": ..., "t": <where it
  starts>}}, "label": "Satellite"). The action {{"action": "move_along", "target": <its id>, "to": <the t
  (or x) it goes to>, "duration": <seconds>}} makes it travel along the curve at an even pace, from
  where it is ("to" may go past t_max: t from 0 to 6.2832 is one lap of an orbit, to 12.5664 two).
  Show what the narration says is moving: when it speaks of falling round the Earth, make the
  satellite go round. A move must END before the scene does (at + duration <= the scene's
  duration_sec): cue it on the words that say it moves, with a duration short enough to end in time. Things that travel together (the ISS and
  its astronaut, an elevator and what is in it) are never two bodies at one point (they would hide each
  other): move ONE, and give the others "anchor": {{"body": "<its id>"}}: they ride in it, drawn beside
  it, and go with it. Or make them one body ("Station et astronaute"). A VECTOR_ARROW with "anchor": {{"body": <its id>}} rides on the body and follows
  it as it moves, TANGENT / CENTER worked out at every instant: the velocity and the gravity of a
  satellite, {{"anchor": {{"body": "satellite_1"}}, "direction": "TANGENT"}} and the same with "CENTER".
- MOVING THINGS WITHOUT A GRAPH: a fall, a lift going down, a car driving, a ball dropped are shown
  as the thing itself moving, not as a curve on axes (axes are for a quantity over time, an orbit, a
  trajectory the narration draws). Use an OBJECT (the "elevator" icon...) or a BODY, no anchor, and the
  action {{"action": "move", "target": <its id>, "to": [x, y] (the scene point it goes to), "duration":
  <s>, "easing": "fall"}}: "fall" speeds up as a falling thing does, "smooth" eases in and out (the
  default), "linear" keeps one speed. What rides in it ("anchor": {{"body": <its id>}}) and the vectors
  starting on it go with it: an elevator in free fall is the elevator OBJECT from [0, 1.5] "move" "to"
  [0, -1] with "fall", the astronaut riding in it, and a weight VECTOR_ARROW {{"anchor": {{"body":
  "elevator_1"}}, "direction": "DOWN"}}. Leave room for what goes with it: its vectors hang below
  it, so a fall ends around y = -1, not at the bottom of the screen (the renderer shortens a move
  that would take them off screen).
- MEANING IN COLOUR: give a TEX_FORMULA or an ARROW_ANNOTATION a "tone" when it means something:
  "result" (green: the conclusion, the formula proved), "warning" (amber: a trap, "attention"),
  "wrong" (red: the misconception, a false claim, a contradiction), "key" (the key idea). Leave it
  out for a plain step. Then the action {{"action": "emphasize", "target": <id>, "effect": "shake"}}
  makes a contradiction or a false idea shake, on the words that say it is false, and "effect":
  "pulse" makes a result pulse when it is reached (use them once or twice a video, not on every step):
  {{"at": 9.0, "action": "emphasize", "target": "formula_2", "effect": "shake", "cue": "contradiction"}}
- VECTOR NAMES: give every VECTOR_ARROW a short "symbol" drawn by its arrow, as on a physics diagram
  (1 to 3 characters: "P" poids, "R" réaction, "g" or "F_g" gravité, "v" vitesse, "T" tension, "F"
  force), and its full French "label" ("Poids", "Réaction du sol"): the label goes in the scene's
  legend ("P : Poids"), not beside the arrow, so the picture keeps its room. One symbol per quantity
  in a scene (two arrows for the same force, on two bodies: the same symbol and label).
- FORCES ACT ON SOMETHING: a VECTOR_ARROW for a force or a velocity of a drawn OBJECT or BODY starts
  on it: "anchor": {{"body": "<its id>"}} (a cardinal or [dx, dy] direction; TANGENT / CENTER on a
  body on a curve). Never a free arrow placed near it, or near a formula: it would point from
  nothing. The Earth's pull on the ISS: {{"anchor": {{"body": "iss_1"}}, "direction": [-1, -0.9]}}. A
  contact force starts where the contact is: the ground's reaction on a person starts on the ground
  ({{"anchor": {{"body": "ground_1"}}, "direction": "UP"}}, the person standing on it, just above),
  a rope's pull on the rope; the weight starts on the person.
- NUMBER LINE: to place numbers on a line (0,999... and 1, a fraction, a decimal), use an AXES_GRAPH
  with only "x_range" (no y_label, no curve on it) and each number a BODY anchored on it at y = 0
  ({{"anchor": {{"axes": "<id>", "x": 0.999, "y": 0}}, "label": "0,999..."}}): it is drawn as one
  graduated line with dots, not as two axes.
  Numbers closer than a twentieth of the line's range pile up: zoom the line on them ("x_range":
  [0.99, 1] for 0,999 and 0,9999), or show only those far enough apart (0,9 ; 0,99 ; 1 on [0.8, 1]).
- IN A GRAPH, EVERYTHING USES THE GRAPH'S UNITS: a trajectory drawn with a graph (a cannonball, a
  ball thrown) is a CURVE_PLOT on the same axes (a parabola from the cannon's point, or a short arc),
  with a BODY anchored on it and moved by "move_along"; never a "move" (its [x, y] are scene units,
  unrelated to the graph: the body would fall beside the graph). A trajectory starts at its launch
  point and goes one way: give its CURVE_PLOT its own "x_range" (a throw to the right from x = 0:
  "x_range": [0, 4]), never a parabola drawn on both sides. When the planet's size matters (Newton's
  cannonball falling back to the ground), draw its surface as a parametric circle on the same axes
  ("x_func": "1.5*np.cos(t)", "y_func": "1.5*np.sin(t)", label "Surface de la Terre"): an icon has
  no size, a trajectory would cross it. Things anchored on the graph are
  drawn as 60 px icons: keep them apart (a mountain and the cannon on it: the cannon on the
  mountain's top, a little to the side, not on the same point).
- EVERY CURVE IS SEEN: a CURVE_PLOT spans at least a fifth of its graph. Throws compared with a
  planet (Newton's cannonball): a planet of radius 2 to 3 on axes about twice as wide, and each throw
  long enough to tell apart (the slow one lands clearly near the tower, the fast one far round the
  planet, the orbital one goes all the way round), not three arcs piled at the top of the tower.
- NUMBERS AND CHANGES ARE DRAWN, NOT ONLY NAMED: when the narration gives values or a change (a price
  that rises, an inflation rate in %, a target of 2 %, a speed, a share), draw them: an AXES_GRAPH with
  a CURVE_PLOT of the quantity over time (years on x, the price or the rate on y), a BAR_CHART, a GAUGE only for
  what a dial reads (a speed, a pressure, a voltage: never a %), a TEX_FORMULA. Icons (CART, TRENDING_UP, COINS...) illustrate, they explain nothing alone: a
  scene of icons and labels only is a list, not an explanation. Each video has at least one graph
  of its main quantity when there is one (economics: always).
- A BODY IS A DISC FOR SOMETHING THAT MOVES OR SITS ON A GRAPH: a ball, a satellite, a point on a
  curve or a number line. Never a disc standing for an idea, a price or a quantity ("Prix du pain"):
  show a thing by its icon (OBJECT with an icon, CART, COINS...), a value by a GAUGE or a graph, an
  idea by an ARROW_ANNOTATION. A planet, a moon, the Sun: an OBJECT with the icon "earth", "moon" or "sun".
- THE PICTURE DEMONSTRATES, IT DOES NOT DECORATE: every key idea is an action the viewer sees happen,
  in proportion to the numbers said:
  * a force or a quantity with a number is a VECTOR_ARROW with "value" (and "unit"): vectors are drawn
    to scale; when the value changes (Terre -> Lune: 588 N -> 96 N) it is set_value on THE SAME vector,
    which shrinks before the eyes; never two separate arrows with made-up lengths. A thing losing
    its weight: set_state {{"floating": true}} on it.
  * weights, a weighted mean, a lever, a comparison of two amounts: ONE SEESAW (the loads drop on its
    ends, it tips; set_state {{"balanced": true}} shows where it balances: the weighted mean).
  * two or three speeds compared ("the electrons drift slowly, the signal is almost instant", a
    snail and a car): ONE SPEED_RACE with their real speeds and units, on a track of a real length:
    they set off together on one track, to one scale, so the viewer sees the gap (the slow one does
    not move while the fast one arrives), then each one's real time and how many times faster;
    never two icons with "lent" / "rapide" badges.
  * logic (portes logiques ET / OU / NON, binaire, a condition on two switches, a processor's
    instructions against a circuit): ONE LOGIC_CIRCUIT, its inputs set on the words that change them
    (set_state {{"a": 1}}), {{"mode": "sequential"}} for a program read step by step, "parallel" for a
    circuit; never WIRE_BUS junctions, BATTERY / SWITCH / LAMP chains or icons standing for gates.
  * the inside of an FPGA (blocs logiques, routage, configuration, bitstream, reconfigurable,
    ressources limitées): ONE FPGA_GRID, configure / run / reconfigure on the words that say them; to
    explain it, zoom on a block ({{"zoom": "ET"}} on "à l'intérieur d'un bloc"), zoom back out
    ({{"zoom": false}}), then {{"wire": true}} on "interconnexions" / "routage" / "relier les blocs".
  * an electronic circuit built step by step (a bench, a project: "on branche", "on relie", "on
    ajoute"): the real symbols, wired by their ports: BATTERY for the supply ("Alimentation 12 V"),
    CHASSIS_MASS for 0 V, RESISTOR, POTENTIOMETER (a setpoint), THERMISTOR (a temperature sensor),
    OPAMP (a comparator), MOSFET (the power switch), DIODE, LED, HEATER. Each scene takes the circuit as
    the previous one left it and adds ONE stage, each part spawned on the words that add it. As on a
    real schematic, a part fed by the supply gets its own SUPPLY_RAIL ("+12 V") beside it and a part
    going to 0 V its own CHASSIS_MASS under it, never long wires back to the BATTERY: its "positive" is wired to a
    SUPPLY_RAIL and its "negative" to a CHASSIS_MASS (rails of one voltage, and all the masses, are one same net); the parts left to right in the order the signal goes (sensor, setpoint,
    comparator, power, heater). Its
    wires draw themselves once both ends are there, or on their own words with {{"action": "connect",
    "source_id": "...", "target_id": "...", "cue": "on relie"}} (the connection must be in the scene).
    Show it working: set_state on the LED, the HEATER, the MOSFET, the BJT's "mode", the OPAMP's "high" on the words.
    Draw exactly the connections the narration says. An AOP comparator with hysteresis: the sensor's
    divider into the − input, the setpoint (the potentiometer's wiper) into the + input THROUGH a
    resistor, and the hysteresis resistor from the output back to the + input (never that resistor
    alone between the output and +, which locks the AOP); its vcc to +12 V and gnd to 0 V.
    The parts' positions on a schematic are computed (left to right along the signal, ground and supply
    symbols at the end of their leads): give any. Never icons for these parts. Then, to build it for real: ONE BREADBOARD with the SAME parts and nets
    as the schematic, in the order they are plugged, {{"step": n}} on the words that plug the n-th.
  * a microcontroller or a processor (it reads a program, executes instructions one after the other),
    above all against an FPGA: ONE MICROCONTROLLER with the instructions of the example, {{"run": true}}
    on "il exécute"; beside an FPGA_GRID (comparison) the difference is seen: one unit, one
    instruction at a time, against blocks all working at once. Never a cpu icon for it.
  * figures to read side by side (a budget, national accounts, a balance sheet, statistics, a proportion
    table): ONE TABLE, its rows in on the words that give them; a total is {{"total": true}}, never a
    sum written in a cell. Not a set of GAUGE or icon cards for a table of numbers.
{card_rule}
  * a sentence in a foreign language (German) whose word order is explained (the verb in second place,
    sent to the end after weil / dass / wenn, a prefix at the end, the subject after the verb): ONE
    SENTENCE with every word of the example and its role, {{"order": [...]}} on the words that move them
    (the verb slides to the end in front of the viewer, the conjunction and comma come in), {{"focus": i}}
    on the word named, {{"translation": true}} when its meaning is said. SHOW THE RULE HAPPENING: in every
    scene that says where a word goes, the sentence changes in front of the viewer: its first "order" is
    the sentence before (the main clause alone, the wrong order, the clause after it), then {{"order":
    [...]}} on the words that say the change; a "focus" alone changes nothing. Two sentences compared (the
    wrong order and the right one, weil and denn): two SENTENCE one above the other in the same scene,
    each with its "label" ("Ce qu'on croit", "Correct") and its "verdict" ("wrong" / "right"), never in a
    comparison's panels (a sentence shrinks there, unreadable). A wrong order is shown marked: "verdict":
    "wrong" and a label saying so ("Erreur fréquente"), then {{"verdict": "right"}} on the move that corrects
    it. The sentence on screen is the one the narration says, every word of it (« Ich bleibe heute zu
    Hause, weil ich krank bin » said: all nine words, not the clause alone); each scene shows its own
    example, a label names only what is shown; no ARROW_ANNOTATION on a SENTENCE (its label says it), no
    OBJECT icon in a scene with a SENTENCE (the sentences are the picture); at most TWO SENTENCE in a scene. A
    word that CHANGES (an article "dem" -> "den", an ending, a false friend "bekommen" -> "werden"): both
    words in "words", the wrong one in the first order, the right one in its place in the next order (the
    one left out fades away, the other fades in), with the verdict turning to "right". Every SENTENCE has its
    "translation" (natural French; for a wrong one, the meaning meant): it shows under the line by itself.
    Never a CHAIN, a TABLE or a TEX_FORMULA
    for a sentence, never a German sentence as a label or an annotation, never an annotation repeating
    the SENTENCE's "label" (it is written over the line already). Capitals are set from the place:
    write each word as it is inside a sentence ("weil", "ich"), nouns with their capital.
  * one thing leading to another (une chaîne de causes, "donc", "ce qui entraîne", the stages of a
    process, a cycle): ONE CHAIN, each step on the words that name it; "loop" for a cycle.
  * the simple pieces, each where its words are: dated events (une chronologie, "en 1929... puis en
    1945") ONE TIMELINE; a fraction of a whole ("un quart", "3/4") ONE FRACTION_BAR; shares of a
    whole (un budget, des parts, "30 % pour...") ONE PIE_CHART; a change of unit ("2,5 km, soit")
    ONE UNIT_CONVERTER; successive choices or probabilities ("puis", "pile ou face deux fois",
    arbre) ONE TREE; two groups that overlap ("ceux qui... et ceux qui...", "les deux") ONE
    SET_DIAGRAM; a game between two players (dilemme, stratégie, "chacun a intérêt") ONE
    GAME_MATRIX; values compared or over time ("l'inflation en 2022, 2023...") ONE BAR_CHART; an
    equation solved step by step ONE EQUATION_STEPS (not one TEX_FORMULA per line); a lab supply
    ("je règle l'alimentation") a POWER_SUPPLY wired like a battery; a part shown as the object in the hand
    ("voici une résistance", "ses anneaux de couleur", "la patte la plus longue de la LED", "reconnaître un
    condensateur chimique") ONE REAL_PART, its real drawing, in a scene of its own, never inside a circuit (a circuit
    is drawn with its symbols): a resistor's "value" in ohms, its bands and their reading are drawn by the
    program, {{"show": true}} on the words that read them, never a label repeating the colours. Every figure they show (shares,
    sums, results, probabilities, equilibria) is worked out by the program: give the data, never the
    results. A RESULT IS NEVER SHOWN WITHOUT ITS FORMULA: a TEX_FORMULA, a label or an annotation giving a
    computed value writes the formula and the values that give it ("V_s = -\\frac{{R_2}}{{R_1}} V_e = -2 \\times
    2 = -4\\,V", "T = 2\\pi\\sqrt{{L/g}} = 2{{,}}01\\,s"), never the number alone ("-4 V"); a datum (L = 1 m)
    is not a result. A resistance measured ("à l'ohmmètre", "continuité") is a "measure" with "unit": "Ω"
    (circuit off): the multimeter shows Ω and beeps under 30 Ω. Its "value" is what the circuit drawn
    gives between the two probes (worked out from the labels: two 1 kΩ across the same pins read
    500 Ω); the ohmmeter brings its own small source: never a POWER_SUPPLY or BATTERY drawn as "the
    ohmmeter's source". Values with their prefix: "1 kΩ", "4,7 kΩ", "10 mA", never "1 000 Ω".
  * mechanics, drawn by the program from the data (exact motions, never figures given): forces on a
    body ("le poids", "la réaction", "sur un plan incliné") ONE FREE_BODY; a motion (lancer, chute,
    trajectoire, vitesse, accélération) ONE KINEMATICS; a collision (choc, quantité de mouvement) ONE
    COLLISION; a spring or a pendulum (oscillation, période) ONE OSCILLATOR; an orbit (satellite,
    planète, Kepler) ONE ORBIT. Not BODY discs and arrows placed by hand for these.
  * a mechanical wave (une onde, une vague, une corde qu'on secoue, une ola, le son, un ressort, "la
    perturbation avance, le milieu reste"): ONE WAVE in the mode the narration takes (rope, water with
    its buoy, crowd for an ola, spring for sound), {{"mark": true}} on the words that say a point only
    goes up and down, {{"energy": true}} on "l'énergie avance". Never discs or icons scattered or set
    in a row and moved one by one, never a graph's dots, for a wave.
  * the tunnel effect (a particle, or a whole circuit, "traverse un mur", "franchit une barrière"
    it should not cross, effet tunnel): ONE TUNNEL, {{"bounce": true}} on what we would expect, then
    {{"tunnel": true}} on the words that say it gets through; never an atom icon beside a door icon.
  * tides (the Moon's pull, the two bulges of water, two high tides a day, vives-eaux and
    mortes-eaux): ONE TIDES, each step set on the words that say it ("point proche" -> points, "plus
    forte" -> forces, "s'éloigne du centre" -> relative, "deux bourrelets" -> stretch, "la Terre
    tourne" -> spin); never droplet or wave icons placed around an Earth.
  * shares of a population (a rare disease and a test's false alarms, "sur 10 000 personnes", a
    vote, a risk in %): ONE POPULATION, a grid of dots to scale (1000 dots of 10 people each for
    10 000 people), each group coloured as the narrator names it (set_state {{"show": ...}}), then
    {{"focus": [...]}} on the groups the question is about ("parmi les positifs"); never GAUGE
    icons standing for groups of people. A conditional probability read both ways ("chien sachant
    animal" against "animal sachant chien", "malade sachant positif"): ONE POPULATION of the whole
    (100 animaux, the dogs one group), then {{"focus"}} on the condition, one way then the other.
  * electrons in a circuit move: start_flow with "carriers": "electrons" (they go from - to +, against
    the conventional current, which is a plain start_flow); never BODY discs standing still on a wire.
  * a curve draws itself, a formula writes itself: spawn them on the words that say them.
- A LIGHT OR A RAY NAMED BY ITS COLOUR IS DRAWN IN IT: "Bleu diffusé" is blue (#3B82F6), "Rouge direct"
  red (#EF4444), green #10B981, orange #F97316, yellow #EAB308, violet #8B5CF6; never a blue ray in red.
- A GRAPH SHOWS REAL NUMBERS: its axes run over the quantity's real range, named with their unit
  ("années" 2015 to 2025, "PIB (milliards d'€)"), and its curve goes through the values the narration
  gives; never a line from 0 to 10 over "temps" and "PIB".
- A GAUGE SHOWS A VALUE: every GAUGE gets its number with set_value, cued on the words that say it; a
  dial with no number means nothing (for an idea with no number: an OBJECT icon or an ARROW_ANNOTATION).
  A count of people is not a gauge: groups of a population are a POPULATION.
  A GAUGE is a dial: only for a value read on a dial (a pressure, a speed, a temperature, a voltage on a
  meter); never for a heat, a share, a humidity, a volume or any number that is not measured that way:
  write that number in a TEX_FORMULA, a TABLE or a label.
- THE SAME VALUES ALL ALONG: a battery, a price, an object keeps the values the narration gives it
  from one scene to the next (a "Pile 6 V" stays "Pile 6 V"); change them only where the narration does.
- THINGS IN A GRAPH: an OBJECT, a BODY or a VECTOR_ARROW that belongs to a graph (the Earth at the
  centre of an orbit, the Sun at a focus, a car at a point of a road drawn as a curve) is placed on
  that point of the graph, in the graph's units: "anchor": {{"axes": "<AXES_GRAPH id>", "x": 0, "y": 0}}
  (its "position" is then ignored). Never guess a scene position for it: it would land beside the
  graph, and an orbit would go round nothing. The Earth at the centre of an orbit "2.5*np.cos(t)",
  "2.5*np.sin(t)" on axes "axes_1": OBJECT "earth" with "anchor": {{"axes": "axes_1", "x": 0, "y": 0}}
  (then a gravity "CENTER" points at it). Centre the orbit on the planet, not the other way round.
- An AXES_GRAPH fills most of the screen (70 % of its width): place it CENTER, and add other
  entities only where the narration needs them.
- LAYOUT: the renderer shows VOLTMETER_PROBES and the counters in an instrument column on the right
  of the screen. When a scene has them, keep the main diagram in the left two thirds (x between -6
  and 2.5).
- SIGNALS AND FILTERS (worked out exactly by the program, never drawn by hand): a signal over time (alternating
  voltage, an RC filter's input and output, a capacitor charging) is shown on an OSCILLOSCOPE, fed by a
  FUNCTION_GENERATOR wired to the circuit (its out to the input, its ground to 0 V) and to the scope's ch1; a
  filter's behaviour against frequency is a BODE_PLOT; clocks, flip-flops, counters and logic over time are a
  TIMING_DIAGRAM; a signal's harmonics (Fourier, a square wave rebuilt from sines) a SPECTRUM; a 555 timer is
  an NE555, a D flip-flop a D_FLIPFLOP; a series RLC's step on the scope is a channel {{"wave": "rlc", "r", "l",
  "c"}} (its pseudo-period, Q and overshoot worked out), its Bode plot a BODE_PLOT with "r", "l", "c".
- WORKED-OUT PIECES FOR EACH SUBJECT (the program works out every figure from the numbers you give, which come
  from the research; never write a result yourself, never draw these with cards or icons):
  * Economics: supply and demand, an equilibrium, a tax or a price ceiling: MARKET; a progressive tax (marginal
    vs average rate): TAX_BRACKETS; a firm's costs and break-even: BREAK_EVEN; savings and interest over years:
    COMPOUND; a currency converted, a rate moving: EXCHANGE.
  * Physics: electric or magnetic field lines (charges, a magnet, currents): FIELD_LINES; a lens, its rays and its
    image, or refraction and total reflection: OPTICS; a gas, its pressure, temperature, volume: GAS; an engine's
    cycle: PV_CYCLE; how a fridge makes cold: HEAT_PUMP; ears that hurt under water: EARDRUM; why nothing goes faster than light: LIGHT_LIMIT; what an electric or a magnetic field does to a charge, a current to compasses: TWO_FIELDS; the inverse of a matrix: MATRIX_INVERSE; Maxwell's equations: MAXWELL_RULES, FIELD_SOURCES, FIELD_BOX, MAGNET_COIL, CAPACITOR_FIELD, LIGHT_WAVE; a rainbow: RAINDROP; the colours of a screen: PIXEL_MIX; alternating current made one-way by diodes: RECTIFIER; two slits and fringes: INTERFERENCE; a siren passing by: DOPPLER; an atom's
    levels and spectral lines: ATOM_SPECTRUM.
  * Maths: a triangle or polygon (sides, angles, area, Pythagoras): POLYGON; complex numbers: COMPLEX_PLANE; a
    matrix as a transformation or a product: MATRIX; a differential system / a flow: VECTOR_FIELD; a function of
    two variables: SURFACE_3D; the prime numbers up to n: PRIME_SIEVE; the zeros of zeta on the critical line: ZETA_LINE;
    how many primes up to x, x / ln x: PRIME_STAIRS; how many primes in each block of numbers, fewer and fewer: PRIME_BLOCKS.
  * Every subject: values going step by step towards one (a sum, a product, a saving towards its goal, a charge towards
    its voltage): CONVERGENCE; values thousands of times apart, or a count set against infinity: MAGNITUDE_BARS; the closing picture of a story, what led to what: SUMMARY_FLOW.
  * German: articles by case and gender: DECLENSION; a verb's forms: CONJUGATION; new nouns with their gender and
    plural: VOCAB_CARD (der blue, die red, das green, the same colours in every scene).
  Each shows its parts one after the other: set_state {{"step": n}} on the words that name each part. Each one
  is wide and writes its own results beside it: give it a scene of its own, with at most one short formula,
  put above or below it (not beside it); never two of them in one scene.
- SHOW MEASUREMENTS WITH INSTRUMENTS, NEVER AS FLOATING TEXT:
  * Electronics: a current is read on an AMMETER in series (in the loop); a voltage is read with
    VOLTMETER_PROBES and a "measure" action: the red probe touches target_pin_a, the black probe
    touches target_pin_b (two ports of the circuit, written "<entity id>.<port>", e.g.
    "lamp_1.left_terminal"), and the meter shows "value" in volts. Lamps light up only while
    current flows through them.
    PROBE POLARITY: target_pin_a is the red probe (V+, the point measured), target_pin_b the black
    probe (COM, the reference, usually the ground). "value" = potential of pin a minus potential
    of pin b: positive when the red probe is on the higher potential (+6.0 for the + terminal
    against the - terminal of a 6 V battery), negative when it is on the lower one (-6.0 with the
    red probe on the - terminal and COM on the + terminal).
    Readings must be physically right: two points joined by a wire, a WIRE_BUS or a closed switch
    are at the same potential (0 V between them); across the battery's two terminals the meter
    reads the battery's voltage; in a loop with a single lamp, the lamp gets that whole voltage.
    Every reading in a scene must agree with the others (one battery voltage, one ground).
    When a switch opens, stop the flow at the same moment; ammeters then fall back to 0 by
    themselves (do not set their reading).
  * Physics: every force is its own VECTOR_ARROW with a label ("Poids", "Réaction du sol"...);
    motions over time (trajectories, positions, speeds) are CURVE_PLOTs on an AXES_GRAPH.
  * Economics: quantities live on objects: WATER_TANK for a stock that fills or empties, COINS and
    BANK for money, SCALE for a balance (state active when it tips), TRENDING_UP / TRENDING_DOWN for
    rises and falls; every amount is a set_value counter on its object, "tone": "positive" for a
    gain or rise (green), "negative" for a loss or fall (red).
  * Use only the components listed above: no other type exists, and
    no OBJECT icon outside the list. If the narration needs one, show the idea with the closest listed
    components.
- A RELATION SAID IS WRITTEN: when the narration states a relation ("vaut deux fois ... divisée par n",
  "est proportionnelle à", "égale"), that scene has the TEX_FORMULA of it, spawned on those words.
- TEX_FORMULA "latex" is plain LaTeX, e.g. "U = R \\times I", "E = mc^2", "\\frac{{d}}{{t}}".
- actions: objects with "at" (seconds from the start of the scene, between 0 and the scene's
  duration_sec) and "action", one of {actions}:
  {{"at": 0.5, "action": "spawn", "target": "battery_1", "cue": "une pile"}}
  {{"at": 3.0, "action": "set_state", "target": "switch_1", "state": {{"closed": true}}, "cue": "on ferme"}}
  {{"at": 3.5, "action": "start_flow", "path": ["battery_1", "switch_1", "lamp_1", "battery_1"], "current": 0.5,
    "cue": "le courant"}}
  {{"at": 4.0, "action": "set_state", "target": "lamp_1", "state": {{"on": true}}, "cue": "la lampe brille"}}
  {{"at": 8.0, "action": "set_state", "target": "switch_1", "state": {{"closed": false}}, "cue": "circuit ouvert"}}
  {{"at": 8.0, "action": "stop_flow", "path": ["battery_1", "switch_1", "lamp_1", "battery_1"], "cue": "circuit ouvert"}}
  {{"at": 9.0, "action": "fade_out", "target": "lamp_1", "cue": "ensuite"}}
  {{"at": 5.0, "action": "set_value", "target": "bank_1", "value": 300, "unit": "Md€", "tone": "negative",
    "cue": "300 milliards"}}
  {{"at": 6.0, "action": "measure", "target": "voltmeter_1", "target_pin_a": "lamp_1.left_terminal",
    "target_pin_b": "lamp_1.right_terminal", "value": 4.5, "unit": "V", "cue": "la tension"}}
  {{"at": 7.0, "action": "move_along", "target": "satellite_1", "to": 6.2832, "duration": 4, "cue": "il tombe sans cesse"}}
  {{"at": 3.0, "action": "move", "target": "elevator_1", "to": [0, -2.5], "duration": 2.5, "easing": "fall", "cue": "le câble casse"}}
  {{"at": 11.0, "action": "zoom_in", "target": "chip_1", "cue": "<the scene's last words>"}}
  {{"at": 0.0, "action": "zoom_out", "target": "chip_1", "cue": "<the scene's first word>"}}
  set_value shows an animated counter for the target, rolling up to "value" (optional "unit",
  "decimals", "tone": "positive" or "negative"). Use it for every key number the narrator says.
  measure moves the voltmeter's probes onto the two pins and rolls its display up to "value".
  Spawn components before using them; close a switch BEFORE the current flows through it; spread
  the actions over the whole scene.
- ZOOM, TO GO INSIDE A THING: when the narration goes into a thing to show what it is made of ("à
  l'intérieur de la puce", "regardons de plus près", "au cœur de la cellule", "dans le fil"), end that
  scene with zoom_in on the thing, cued on its LAST words (the camera dives into it, then the scene
  fades), and draw its inside in the NEXT scene (it arrives from the zoom: the blocks of the chip,
  the atoms of the wire). Back to the whole later: that scene draws the thing again and starts with
  zoom_out on it, cued on its first word. Never a zoom_in with more than a few seconds of narration after it.
- TARGET FIRST: an ARROW_ANNOTATION points at one entity (a component, a formula, a gauge...): name
  it in its initial_state "target" and put its tip next to it. It MUST NOT spawn before that
  target: if the formula spawns at 9.5 s, the arrow spawns at 9.5 s or later (together is fine).
  An arrow at a target that is there from the start may spawn whenever the narration needs it.
  start_flow may give "current": the amps shown by the ammeters on the path (default 1.5 A); give it
  when the narration states a value.
- WORD-SYNCHRONIZED ACTIONS: every action has a "cue": the exact words of the narration_text (1 to
  4 consecutive words, copied as written) on which it happens: the action starts on the FIRST of them. Take the words that NAME
  what appears or changes, where they are said (words said twice: add the ones after them), never those of the next sentence.
  The action is timed on those words:
  its "at" is recomputed from them, and the renderer starts it when the voice says them. Follow the
  narration word by word, in its order:
  * the narrator says "tension", "volts", "différence de potentiel": a "measure" on the voltmeter,
    cued on those words;
  * the narrator says "courant", "débit", "ampères": "start_flow" through the circuit (its ammeters
    are highlighted automatically), cued on those words;
  * the narrator says "circuit ouvert" / "on ouvre": set_state {{"closed": false}} on the switch AND
    "stop_flow" on the same cue (a flow never runs through an open switch);
  * every key number the narrator says: its own action (set_value, measure, or a flow's current)
    cued on that number.
- DENSITY: a scene is a continuous sequence of micro-actions, never a still picture: about one
  action every 1 to 1.5 s of narration, each on its own cue. Components that are simply there from
  the start need no spawn action: they appear automatically when the scene opens.
- ONE THEME PER SCENE: a scene shows one thing, from its first word to its last.
  * A list of ideas (misconceptions, definitions, a comparison): 2 or 3 icon cards side by side in
    the centre, each an icon type with a short French label that states the idea (PIPE_VALVE
    "Courant = débit", SCALE for a comparison, an OBJECT...; never a GAUGE without a number), each spawned on its cue. No
    circuit, and never an incomplete one.
  * An analogy (water, château d'eau): only its objects (WATER_TANK, PIPE_VALVE), on screen for the
    whole scene (never faded out), and alive: set_state {{"level": ...}} on the tanks when the
    narration speaks of height or level, start_flow along tank -> pipe -> tank when it speaks of
    débit. Never a circuit component in the same scene: the circuit comes in the next scene.
  * A circuit is always closed (see CLOSED CIRCUITS), unless the narration says it is open.
- LABELS MATCH THEIR TARGET: an ARROW_ANNOTATION names the quantity of what it points at, never
  another one. At a formula of U (e.g. "U = V_A - V_B"): "Tension U (différence de potentiel)"; at
  a formula of I (e.g. "I = \\Delta Q / \\Delta t"): "Courant I (débit de charge)"; at an ammeter:
  the current I. Set its "target" to that entity's id. Keep it short (at most 40 characters); a
  whole sentence about the circuit's state ("Circuit ouvert : le courant ne circule pas") is a
  status badge: "kind": "status", shown beside the diagram without an arrow.
- LAYOUT TEMPLATE: next to "scene_id" in each scene, "layout_template" names the page the renderer
  draws the scene on (it sits outside the visual brief schema below):
  * "circuit": the general page, despite its name: whatever the scene draws (a circuit, a graph,
    formulas, a timeline, icons) on the left, the instrument column on the right (left empty without
    an instrument). The default for any scene, and the only one for a scene with VOLTMETER_PROBES.
    Two formulas or two things that follow each other (a statement then its proof, one date then the
    next) are NOT a comparison: they go together on "circuit", or one at a time on "focus".
  * "comparison": two panels side by side: side A on the left (x < 0), side B on the right (x > 0),
    e.g. "ce qu'on croit" | "ce qui est vrai", or two branches to compare. Only when the scene's
    narration opposes two notions, and only with something drawn on EACH side (an empty panel
    compares nothing). Optional "panel_titles": ["<A>", "<B>"], short, in French. Each thing goes in
    the panel of what it is about: with "Masse (kg)" | "Poids (N)", m = 60 kg on the left (x < 0), the
    weights in newtons on the right (x > 0); never both formulas in one panel. A thing moved with
    "move" stays in its panel.
  * "analogy_fullscreen": one large visual across the screen, annotations over it. Only when the
    scene's narration makes an explicit analogy (château d'eau, péage...).
  * "myth_reveal": a comparison whose side A (x < 0) is the idea people wrongly have (shown in red,
    crossed, titled "Idée reçue") and side B (x > 0) what is true (green, ticked, "En réalité"), lit
    when its first thing appears: spawn A first, B on the words that correct it. Only when the
    narration corrects a common belief; same rules as "comparison" (something on each side).
    In a panel ("comparison", "myth_reveal") only small things: a formula, an icon, a badge, a FRACTION_BAR, a
    GAUGE; never a worked-out piece (MARKET, TAX_BRACKETS, OPTICS, COMPLEX_PLANE...), a SENTENCE nor a wide
    drawing: halved, its figures cannot be read. Show such a piece in the scene before or after.
  * "focus": ONE visual alone, large, in a spotlight: a detail looked at closely, a formula that
    matters, the result. No wires, no circuit part, at most 3 entities. Any scene may use it.
  Vary them as far as the script allows: at most {max_circuit} scenes "circuit"; at least one
  "analogy_fullscreen" when a scene makes an analogy, at least one "comparison" when a scene opposes
  two notions; never the same template in two consecutive scenes. What this script allows, per scene:
{layout_eligibility}
- FILM BEHIND THE HOOK: the first scene (the hook) has a real film clip behind it, full-frame and
  darkened: "footage": {{"query": "<1 to 4 French words of what to film>"}} next to its "scene_id" (outside
  the visual brief): the real sight the question starts from, instead of icons: the sky to ask why it
  is blue, a motorway toll, a market, rain on a window, power lines, a city at night, a phone charging.
  Only a topic of pure mathematics with nothing to film goes without one. The query
  names what to film: landscapes, sky, water, streets, machines, objects, people at work or in a crowd
  (a face in close-up is never taken).
  Over the film draw at most {max_over_footage} things: the question as an ARROW_ANNOTATION status badge,
  a formula or one key icon; never icons standing for the setting the film already shows.
- SHOW ONE, NEVER ITS NAME: when the narration speaks of a content (a sentence, a text, a word, code, a program,
  an instruction, a value, a number, a signal, data, a message, a frame, a file, a command), the screen shows a
  real one, the one the narration means: the sentence itself « Bonjour ! », real code « if bouton == 1: », the
  real bits « 01000010 », real numbers « 2, 3, 5, 7 ». Never the kind of thing as a card title, a box or a step
  ("Phrase en français", "Code source lisible", "Code machine binaire": they repeat the voice and show nothing).
  A box of a CHAIN, a card of a CARD_SCENE holds that real example, its kind at most as a short title above it.
- text_overlay: a short title (under 8 words) and an optional one-line subtitle; set
  clear_previous to true unless the scene explicitly continues the previous scene's title.
- A title or a subtitle uses only words the viewer already knows at that moment: never a technical
  word ("bourrelet", "scripturale") the narration has not explained yet (the hook's title above all:
  "Pourquoi deux marées hautes par jour ?", not "Pourquoi deux bourrelets ?"). Scene 1 with
  "question": its title is that question, word for word (the video answers it).
- A scene with "announced" was announced on screen in the video's plan by these words: the viewer
  expects THAT. Its title says the same idea (in other words if you like), and what it names is drawn:
  "Le ressort bandé transfère son énergie" draws the spring (an OBJECT) giving its energy; if it cannot
  be drawn, show the idea it stands for, never a different topic under that announcement.

LANGUAGE: The target audience is French. title, subtitle and label MUST be in PERFECT FRENCH.
Keys, ids, component types, layers, ports, states and action names stay exactly as written above.

JSON SCHEMA of one SceneVisualBrief (each scene must validate against it):
{schema}

SCENES:
{scenes}

Answer with JSON only: {{"scenes": [ ...one SceneVisualBrief per scene, scene_id as a string, plus its
"layout_template" (and "panel_titles" for a comparison, "footage" on the hook when it has one)... ]}}"""

RETRY_NOTE = """

YOUR PREVIOUS ANSWER WAS REJECTED by the validator with these errors:
{errors}
Answer again with the complete corrected JSON, fixing every error above."""


def scene_field(scene, *names):
    """First present value among several field names (agent003's names first)."""
    return next((scene[name] for name in names if scene.get(name) is not None), None)


def validate_storyboard_topology(briefs, durations) -> list:
    """Every problem in the briefs, as readable messages (empty list = valid):
    allowed component types, known entity ids in connections and actions, real port names,
    known action names, action times inside the scene, and no two entities at the same position."""
    errors = []
    for brief in briefs:
        where = f"scene {brief.scene_id}"
        types = {entity.id: entity.type for entity in brief.entities}
        for entity_id, entity_type in types.items():
            if entity_type not in PORTS:
                errors.append(f"{where}: {entity_id} is a {entity_type.value}, which is not allowed "
                              f"(allowed: {[t.value for t in PORTS]})")
        for c in brief.connections:
            for end_id, port in ((c.source_id, c.source_port), (c.target_id, c.target_port)):
                if end_id not in types:
                    errors.append(f"{where}: connection uses unknown entity {end_id!r}")
                elif types[end_id] in PORTS and port not in PORTS[types[end_id]]:
                    errors.append(f"{where}: {end_id} is a {types[end_id].value}, it has no port {port!r} "
                                  f"(allowed: {list(PORTS[types[end_id]])})")
        duration = durations.get(brief.scene_id)
        for i, action in enumerate(brief.actions):
            kind = action.get("action")
            if kind not in ACTIONS:
                errors.append(f"{where}: action #{i} {kind!r} is not one of {list(ACTIONS)}")
                continue
            at = action.get("at")
            if not isinstance(at, (int, float)) or at < 0 or (duration and at > duration):
                errors.append(f"{where}: {kind} at {at!r} must be a number between 0 and {duration}")
            if kind == "emphasize":
                problem = emphasis_problem(action, types)
                if problem:
                    errors.append(f"{where}: {problem}")
                continue
            if kind == "measure":
                problem = measure_problem(action, types)
                if problem:
                    errors.append(f"{where}: {problem}")
                continue
            if kind == "connect":
                ends = (action.get("source_id"), action.get("target_id"))
                if not any({c.source_id, c.target_id} == set(ends) for c in brief.connections):
                    errors.append(f"{where}: connect {ends} names no connection of this scene: add the connection, "
                                  f"the connect action only times its wire")
                continue
            if kind in ("move_along", "move"):
                problem = move_problem(action, {e.id: (e.type, e.initial_state) for e in brief.entities})
                if problem:
                    errors.append(f"{where}: {problem}")
                continue
            referenced = action.get("path") if kind in ("start_flow", "stop_flow") else [action.get("target")]
            if kind == "stop_flow" and referenced is None:
                continue                      # stop_flow without a path stops every flow
            if not isinstance(referenced, list) or (kind == "start_flow" and len(referenced) < 2):
                errors.append(f"{where}: {kind} needs {'a path of 2+ ids' if 'flow' in kind else 'a target'}")
                continue
            errors += [f"{where}: {kind} refers to unknown entity {r!r}" for r in referenced if r not in types]
            if kind == "set_state" and not isinstance(action.get("state"), (dict, str)):
                errors.append(f"{where}: set_state on {action.get('target')} needs a state")
            if kind == "set_value" and not isinstance(action.get("value"), (int, float)):
                errors.append(f"{where}: set_value needs a numeric value, got {action.get('value')!r}")
            current = action.get("current")
            if kind == "start_flow" and current is not None and not (isinstance(current, (int, float)) and current >= 0):
                errors.append(f"{where}: start_flow current must be a number of amps >= 0, got {current!r}")
            if kind == "start_flow" and action.get("carriers", "conventional") not in ("conventional", "electrons"):
                errors.append(f"{where}: start_flow carriers must be \"conventional\" or \"electrons\", got {action.get('carriers')!r}")
        schematic = sum(e.type in SCHEMATIC_TYPES for e in brief.entities) >= SCHEMATIC_MIN
        most = MAX_SCHEMATIC if schematic else MAX_ENTITIES
        counted = [e for e in brief.entities if not (schematic and e.type.value in RAIL_KINDS)]   # a schematic's 0 V / +12 V: tiny
        if len(counted) > most:
            errors.append(f"{where}: {len(counted)} entities, at most {most}: drop or reuse some")
        formulas = sum(entity.type == ComponentType.TEX_FORMULA for entity in brief.entities)
        if formulas > MAX_FORMULAS:
            errors.append(f"{where}: {formulas} TEX_FORMULA, at most {MAX_FORMULAS} (equations only, no notes)")
        seen = {}
        for entity in brief.entities:
            if entity.type == ComponentType.CURVE_PLOT or "anchor" in entity.initial_state \
                    or (schematic and entity.type.value in CIRCUIT_KEPT | RAIL_KINDS):
                continue        # (a schematic's parts are laid out by the program: their positions are not used)        # a curve sits on its axes; an anchored vector or body on its curve (its position is ignored)
            key = entity.position if isinstance(entity.position, str) else tuple(round(v, 1) for v in entity.position)
            if key in seen:
                errors.append(f"{where}: {entity.id} and {seen[key]} share the position {key}")
            seen[key] = entity.id
    return errors


# The current's ways through a three-port part (the transistor runs of 2026-12-05: a battery, an LED and a
# transistor in a loop were called "not closed": only two-port parts let the current through).
THROUGH_PATHS = {ComponentType.MOSFET: (("drain", "source"),),
                 ComponentType.BJT: (("collector", "emitter"), ("base", "emitter"))}


def one_net(entities):
    """The symbols that are one same point of the circuit, by pairs: all the CHASSIS_MASS, the SUPPLY_RAILs of one voltage.
    `entities`: {id: (type, label)}. A schematic drawn as the prompt asks was refused as open (audit of 2026-12-23)."""
    groups = {}
    for i, (kind, label) in entities.items():
        if kind in ("CHASSIS_MASS", "SUPPLY_RAIL"):
            groups.setdefault((kind, "" if kind == "CHASSIS_MASS" else label.replace(" ", "")), []).append(i)
    return [pair for ids in groups.values() for pair in zip(ids, ids[1:])]


def open_circuits(brief) -> list:
    """Batteries whose positive port does not lead back to their negative port. Current enters a
    component by one port and leaves by its other port, but never passes through a battery.
    A battery alone in its scene (no wire, no other part of a circuit) is shown, not wired: never
    open (the hook's "Si on ouvrait une pile" draws the battery, not a zap icon standing for it)."""
    types = {entity.id: entity.type for entity in brief.entities}
    if not brief.connections and [t for t in types.values() if t.value in CIRCUIT_PARTS] == [ComponentType.BATTERY]:
        return []
    links = {}
    for c in brief.connections:
        a, b = (c.source_id, c.source_port), (c.target_id, c.target_port)
        links.setdefault(a, set()).add(b)
        links.setdefault(b, set()).add(a)
    for entity_id, entity_type in types.items():
        ports = PORTS.get(entity_type, ())
        if entity_type != ComponentType.BATTERY and len(ports) == 2:
            links.setdefault((entity_id, ports[0]), set()).add((entity_id, ports[1]))
            links.setdefault((entity_id, ports[1]), set()).add((entity_id, ports[0]))
        for a, b in THROUGH_PATHS.get(entity_type, ()):     # a transistor: the current goes through it too
            links.setdefault((entity_id, a), set()).add((entity_id, b))
            links.setdefault((entity_id, b), set()).add((entity_id, a))
    for a, b in one_net({e.id: (e.type.value, str((e.initial_state or {}).get("label") or "")) for e in brief.entities}):
        links.setdefault((a, "terminal"), set()).add((b, "terminal"))
        links.setdefault((b, "terminal"), set()).add((a, "terminal"))
    open_ones = []
    for battery in [i for i, t in types.items() if t == ComponentType.BATTERY]:
        start, goal = (battery, "positive"), (battery, "negative")
        seen, todo = {start}, [start]
        while todo:
            for neighbour in links.get(todo.pop(), ()):
                if neighbour not in seen:
                    seen.add(neighbour)
                    todo.append(neighbour)
        if goal not in seen:
            open_ones.append(f"scene {brief.scene_id}: {battery}")
    return open_ones


# ---- coherence between the narration and the picture: word cues, one theme, labels that match

SAME_CUE_STEP = 0.4       # s between two actions on the same cue (in the brief's order)
MOTIONS = ("move_along", "move")   # ... but moves after a move start together
# Word stems (narration_words are lowercase): what the narrator talks about.
VOLTAGE = ("tension", "volt", "potentiel")
VOLTAGE_CUE = VOLTAGE + ("borne",)
CURRENT = ("courant", "débit", "ampère", "intensité")
FLOW_CUE = CURRENT + ("circul", "parcour", "travers", "ferm", "passe")
OPENING = ("ouvert", "ouvre", "ouvrant", "coup", "interromp", "cass", "rompu")
ANALOGY_TYPES = {ComponentType.WATER_TANK, ComponentType.PIPE_VALVE}
SCHEMATIC_TYPES = {ComponentType.SUPPLY_RAIL, ComponentType.RESISTOR, ComponentType.POTENTIOMETER, ComponentType.THERMISTOR, ComponentType.OPAMP,
                   ComponentType.MOSFET, ComponentType.BJT, ComponentType.DIODE, ComponentType.LED, ComponentType.HEATER,
                   ComponentType.CAPACITOR, ComponentType.INDUCTOR, ComponentType.ZENER_DIODE, ComponentType.PHOTODIODE,
                   ComponentType.LDR, ComponentType.FUSE, ComponentType.CRYSTAL, ComponentType.MOTOR, ComponentType.BUZZER,
                   ComponentType.SPEAKER, ComponentType.NE555, ComponentType.D_FLIPFLOP}
CIRCUIT_TYPES = {ComponentType.BATTERY, ComponentType.LAMP, ComponentType.SWITCH, ComponentType.AMMETER,
                 ComponentType.WIRE_BUS, ComponentType.VOLTMETER_PROBES, ComponentType.EARTH_GROUND,
                 ComponentType.CHASSIS_MASS} | SCHEMATIC_TYPES
# What each letter may stand for (the first name is the one suggested): E is an energy or a field.
QUANTITIES = {"U": ("tension",), "I": ("courant", "intensité"), "R": ("résistance",), "P": ("puissance", "pression"),
              "E": ("énergie", "champ"), "Q": ("charge", "chaleur")}
INSTRUMENT_SYMBOLS = {"AMMETER": "I", "VOLTMETER_PROBES": "U"}


def said(words, stems):
    return any(word.startswith(stems) for _, word in words)


def cue_says(action, stems):
    return said(narration_words(action.get("cue")), stems)


PROBABILITY = re.compile(r"(?<![\\A-Za-z])P\s*(?:\\left|\\big[gl]?)?\s*\(")   # "P(A | B)", "P\left(...": maybe a probability


def formula_symbol(latex):
    """The quantity a formula defines: the capital letter on the left of "=" ("U = V_A - V_B" -> U).
    None for a probability ("P(\\text{chien} \\mid \\text{animal})"): its P is no power nor pressure."""
    left = str(latex or "").split("=")[0]
    opened = PROBABILITY.search(left)
    if opened and re.search(r"\\mid|\||\\cap|\\cup|\\text|\\bar|\\overline|[A-Z]", left[opened.end():]):
        return None                      # events inside (A, "malade", A | B), not a variable (P(t), a power over time)
    match = re.search(r"(?<![\\A-Za-z])([A-Z])(?![A-Za-z])", left)
    return match.group(1) if match else None


def names_quantity(text, symbol):
    """Does the text name this quantity: its letter on its own, or its French name?"""
    return bool(re.search(rf"(?<!\w){symbol}(?!\w)", text)) or any(name in text.lower() for name in QUANTITIES.get(symbol, ()))


ANCHOR_GAP = 0.2         # share of the graph's wider range: closer than that, two anchored icons or discs overlap


def anchored_points(brief, graphs):
    """[(id, graph id, (x, y))] for the BODYs and OBJECTs anchored on a point of a graph, or on a curve
    (its point there, on the curve's axes): in graph units, so they can be compared."""
    by_id = {e.id: e for e in brief.entities}
    points = []
    for e in brief.entities:
        anchor = e.initial_state.get("anchor")
        if e.type not in (ComponentType.OBJECT, ComponentType.BODY) or not isinstance(anchor, dict):
            continue
        if "axes" in anchor:
            points.append((e.id, anchor["axes"], (anchor["x"], anchor["y"])))
        elif "curve" in anchor and anchor["curve"] in by_id:
            curve = by_id[anchor["curve"]].initial_state
            try:
                xs, ys = curve_at(curve, [float(anchor.get("t", anchor.get("x")))])
            except Exception:
                continue
            if math.isfinite(xs[0]) and math.isfinite(ys[0]):
                graph = curve.get("axes") if curve.get("axes") in graphs else anchor["curve"]
                points.append((e.id, graph, (float(xs[0]), float(ys[0]))))
    return points


def curve_meetings(brief, graphs, duration):
    """[(a, b, curve, when)]: two BODYs moving along one curve that come closer than ANCHOR_GAP while
    they move (the Moon, a satellite and an astronaut set off one after the other at the same speed:
    the first catches up), unless they move exactly together (merged as travellers instead)."""
    by_id = {e.id: e for e in brief.entities}
    riders = {}
    for e in brief.entities:
        anchor = e.initial_state.get("anchor") or {}
        if e.type == ComponentType.BODY and isinstance(anchor, dict) and anchor.get("curve") in by_id \
                and isinstance(anchor.get("t", anchor.get("x")), (int, float)):
            riders.setdefault(anchor["curve"], []).append(e.id)
    end = float(duration or 0) or max([float(a.get("at", 0)) + float(a.get("duration", 4)) for a in brief.actions
                                       if a.get("action") == "move_along"] + [10.0])
    times = np.linspace(0, end, max(2, int(end * 10)))
    found = []
    for curve_id, ids in riders.items():
        curve = by_id[curve_id].initial_state
        moves = {i: sorted((a for a in brief.actions if a.get("action") == "move_along" and a.get("target") == i
                            and isinstance(a.get("to"), (int, float)) and isinstance(a.get("at"), (int, float))),
                           key=lambda a: a["at"]) for i in ids}
        if sum(bool(m) for m in moves.values()) < 2:
            continue
        paths = {}
        for i in ids:
            anchor = by_id[i].initial_state["anchor"]
            value, where = float(anchor.get("t", anchor.get("x"))), np.empty_like(times)
            where.fill(value)
            for a in moves[i]:
                at, length = float(a["at"]), max(float(a.get("duration", 4)), 1e-6)
                going = (times >= at) & (times < at + length)
                where[going] = value + (float(a["to"]) - value) * (times[going] - at) / length
                where[times >= at + length] = float(a["to"])
                value = float(a["to"])
            try:
                xs, ys = curve_at(curve, where)
            except Exception:
                break
            paths[i] = np.stack([xs, ys], axis=1)
        near = ANCHOR_GAP * graph_span(graphs.get(curve.get("axes")) if curve.get("axes") in graphs else None)
        for k, a in enumerate(ids):
            for b in ids[k + 1:]:
                if a not in paths or b not in paths or not (moves[a] or moves[b]):
                    continue
                if moves[a] and rigid_moves(brief, a) == rigid_moves(brief, b):
                    continue
                gaps = np.hypot(*(paths[a] - paths[b]).T)
                close = np.where(gaps < near)[0]
                if len(close) and gaps[0] >= near:      # apart at first, then they meet
                    found.append((a, b, curve_id, round(float(times[close[0]]), 1)))
    return found


CURVE_MIN_SHARE = 0.15      # a curve smaller than this share of its graph's span is lost in it


def tiny_curves(brief, graphs):
    """The CURVE_PLOTs drawn so small on their graph that nobody can see them (a throw of 0.7 on axes
    16 wide): what part of the graph each one spans, inside its ranges."""
    errors = []
    for curve in brief.entities:
        state = curve.initial_state
        axes = graphs.get(state.get("axes"))
        if curve.type != ComponentType.CURVE_PLOT or axes is None or axes.type != ComponentType.AXES_GRAPH:
            continue
        ranges = [axes.initial_state.get(k) for k in ("x_range", "y_range")]
        if not all(isinstance(r, (list, tuple)) and len(r) >= 2 for r in ranges):
            continue
        try:
            low, high = domain(state, ranges[0][:2])
            xs, ys = curve_at(state, np.linspace(low, high, 200), ranges[0][:2])
        except Exception:       # an expression the checks already report
            continue
        inside = np.isfinite(xs) & np.isfinite(ys) & (ys >= ranges[1][0]) & (ys <= ranges[1][1]) \
            & (xs >= ranges[0][0]) & (xs <= ranges[0][1])
        if not inside.any():
            continue
        size = max(np.ptp(xs[inside]), np.ptp(ys[inside]))
        span = graph_span(axes)
        if size < CURVE_MIN_SHARE * span:
            errors.append(f"scene {brief.scene_id}: the curve {curve.id} ({state.get('label')!r}) spans {size:.2g} on "
                          f"{axes.id}, {span:g} wide: too small to be seen; make it span at least "
                          f"{CURVE_MIN_SHARE * span:.2g} (longer x_range, bigger curve) or narrow the axes")
    return errors


def idle_discs(brief, graphs):
    """BODYs that neither move nor sit on a graph, in a scene without one: a disc standing for an idea
    or a price ("Prix du pain") means nothing to the viewer."""
    if graphs:
        return []
    moving = {a.get("target") for a in brief.actions if a.get("action") in MOTIONS}
    idle = [e for e in brief.entities if e.type == ComponentType.BODY and e.id not in moving
            and not isinstance(e.initial_state.get("anchor"), dict)]
    return [f"scene {brief.scene_id}: the BODY {e.id} ({e.initial_state.get('label')!r}) is a plain disc that neither "
            f"moves nor sits on a graph: show the thing by its icon (OBJECT with an icon; \"earth\", \"moon\", "
            f"\"sun\" for a planet), a value by a GAUGE, an idea by an ARROW_ANNOTATION" for e in idle]


SHOWS_VALUES = {ComponentType.WAVE, ComponentType.BREADBOARD, ComponentType.MICROCONTROLLER, ComponentType.TUNNEL, ComponentType.LOGIC_CIRCUIT, ComponentType.FPGA_GRID, ComponentType.SEESAW, ComponentType.LANES, ComponentType.SPEED_RACE, ComponentType.POPULATION, ComponentType.TIDES, ComponentType.AXES_GRAPH, ComponentType.CURVE_PLOT, ComponentType.TEX_FORMULA, ComponentType.GAUGE,
                ComponentType.AMMETER, ComponentType.VOLTMETER_PROBES, ComponentType.VECTOR_ARROW, ComponentType.WATER_TANK}
# the worked-out pieces show their figures too (the economics run of 2026-12-05: two TAX_BRACKETS scenes were told
# they were "only icons and labels"); a card, a sentence, a drawing of a part or a landscape does not
from app.models.visual_brief_schema import PHYS_PIECES as _PHYS, SIMPLE_PIECES as _SIMPLE   # noqa: E402
SHOWS_VALUES |= {ComponentType(k) for k in (*_SIMPLE, *_PHYS)
                 if k not in ("CARD_SCENE", "SENTENCE", "REAL_PART", "PART_3D", "LANDSCAPE")}
SHOWS_VALUES.add(ComponentType.TABLE)     # a table of figures (the economics rerun of 2026-12-05: called "only icons")


QUEUE_ICONS = set(LANE_ICONS)
QUEUE_MOVERS = 3          # this many vehicles or people moved one by one: a queue, drawn by hand


def placeholder_graphs(brief):
    """AXES_GRAPHs drawn 0 to 10 on both axes with names that carry no unit ("temps", "PIB"): a line
    over made-up numbers, explaining nothing. A maths variable ("x", "t", "y") is a name of its own."""
    errors = []
    for axes in (e for e in brief.entities if e.type == ComponentType.AXES_GRAPH):
        state = axes.initial_state
        ranges = [state.get(k) or [0, 10] for k in ("x_range", "y_range")]
        default = all(isinstance(r, list) and len(r) >= 2 and r[:2] == [0, 10] for r in ranges)
        names = [str(state.get(k) or "") for k in ("x_label", "y_label")]
        if default and not any(n.strip() and measured_axis(n) for n in names):
            errors.append(f"scene {brief.scene_id}: the graph {axes.id} ({names[0]!r}, {names[1]!r}) runs 0 to 10 on both "
                          f"axes with no unit: a line over made-up numbers; give the real ranges and units of the "
                          f"quantity (\"années\" 2015 to 2025, \"PIB (milliards d'€)\"), with the narration's values on the curve")
    return errors


ELECTRON_LABEL = re.compile(r"(?:^|\W)(?:e\s*[-−⁻]|électrons?)(?:\W|$)", re.IGNORECASE)


def electrons_as_discs(brief):
    """BODY discs standing for electrons in a scene with a circuit: still dots on a wire; electrons are
    a flow (start_flow "carriers": "electrons")."""
    if not brief.connections:
        return []
    found = [e.id for e in brief.entities if e.type == ComponentType.BODY and ELECTRON_LABEL.search(str(e.initial_state.get("label") or ""))]
    return [f"scene {brief.scene_id}: {found} are discs standing for electrons: drop them and show the electrons moving, "
            f"start_flow along the circuit with \"carriers\": \"electrons\" (from - to +)"] if found else []


# A part's value in ohms, read from its label ("R1 = 1 000 Ω", "R2 4,7 kΩ", "1 MΩ").
OHM_LABEL = re.compile(r"(?<![\w.,])(\d{1,3}(?:[\s  ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)\s*([kKM]?)\s*Ω")
OHM_PREFIX = {"": 1, "k": 1e3, "K": 1e3, "M": 1e6}
RESISTIVE = (ComponentType.RESISTOR, ComponentType.THERMISTOR, ComponentType.HEATER, ComponentType.POTENTIOMETER)
SHORTS = (ComponentType.AMMETER, ComponentType.WIRE_BUS)
SOURCES = (ComponentType.BATTERY, ComponentType.POWER_SUPPLY)
OHM_TOLERANCE = 0.02             # a reading 2 % off the circuit drawn is wrong


def label_ohms(label):
    """The value in ohms in a label, or None."""
    found = OHM_LABEL.search(str(label or ""))
    if not found:
        return None
    number = re.sub(r"[\s  ]", "", found.group(1)).replace(",", ".")
    try:
        return float(number) * OHM_PREFIX[found.group(2)]
    except ValueError:
        return None


def state_at(brief, entity, at):
    """An entity's state at `at`: its initial_state with the set_states up to then."""
    state = dict(entity.initial_state)
    for action in brief.actions:
        if action.get("target") == entity.id and action.get("action") == "set_state" and isinstance(action.get("state"), dict) \
                and isinstance(action.get("at"), (int, float)) and action["at"] <= at:
            state.update(action["state"])
    return state


def ohm_present(brief, at):
    """The entities on screen at `at` ({id: entity}): not yet spawned, or faded out, are gone."""
    there = {}
    for entity in brief.entities:
        times = {a.get("action"): a.get("at") for a in brief.actions if a.get("target") == entity.id}
        gone = isinstance(times.get("fade_out"), (int, float)) and times["fade_out"] <= at
        late = isinstance(times.get("spawn"), (int, float)) and times["spawn"] > at
        if not (gone or late):
            there[entity.id] = entity
    return there


def ohms_between(brief, pin_a, pin_b, at):
    """The resistance an ohmmeter reads between two pins ("<id>.<port>") of the circuit drawn, at `at`:
    resistors by their labels, closed switches and ammeters as wires, the rest open; parts faded out or
    not yet there are gone. None when it cannot be worked out (a resistor with no value), inf with no path."""
    there = ohm_present(brief, at)
    parent = {}

    def root(pin):
        parent.setdefault(pin, pin)
        while parent[pin] != pin:
            pin = parent[pin]
        return pin

    def join(a, b):
        parent[root(a)] = root(b)
    for c in brief.connections:
        if c.source_id in there and c.target_id in there:
            join(f"{c.source_id}.{c.source_port}", f"{c.target_id}.{c.target_port}")
    resistors = []
    for entity in there.values():
        ports = COMPONENT_PORTS.get(entity.type, ())
        if entity.type in SHORTS or (entity.type == ComponentType.SWITCH and state_at(brief, entity, at).get("closed")):
            join(f"{entity.id}.{ports[0]}", f"{entity.id}.{ports[1]}")
        elif entity.type in RESISTIVE:
            value = label_ohms(entity.initial_state.get("label"))
            if value is None:
                return None
            resistors.append((f"{entity.id}.left", f"{entity.id}.right", value))
    a, b = root(pin_a), root(pin_b)
    if a == b:
        return 0.0
    nodes = sorted({a, b} | {root(x) for r in resistors for x in r[:2]})
    index = {n: i for i, n in enumerate(nodes)}
    laplacian = np.zeros((len(nodes), len(nodes)))
    links = {n: set() for n in nodes}
    for x, y, value in resistors:
        i, j = index[root(x)], index[root(y)]
        if i == j:
            continue
        g = 1 / max(value, 1e-9)
        laplacian[i, i] += g; laplacian[j, j] += g; laplacian[i, j] -= g; laplacian[j, i] -= g
        links[nodes[i]].add(nodes[j]); links[nodes[j]].add(nodes[i])
    seen, todo = {a}, [a]
    while todo:
        for n in links[todo.pop()] - seen:
            seen.add(n); todo.append(n)
    if b not in seen:
        return math.inf
    probe = np.zeros(len(nodes)); probe[index[a]], probe[index[b]] = 1, -1
    return float(probe @ np.linalg.pinv(laplacian) @ probe)


def ohm_text(value):
    """A resistance as written on a schematic: 470 Ω, 1 kΩ, 4,7 kΩ, 2,2 MΩ."""
    value = float(f"{value:.3g}")
    for factor, prefix in ((1e6, "M"), (1e3, "k"), (1, "")):
        if value >= factor or factor == 1:
            return f"{value / factor:.3g}".replace(".", ",") + f" {prefix}Ω"


def ohmmeter_problems(brief):
    """A measure in ohms that the circuit drawn does not give (the 2026-11-05 ohmmeter video read 500 Ω
    on a lone 1 kΩ resistor), or taken on a powered circuit: an ohmmeter brings its own small source
    through its probes; a supply drawn as "the ohmmeter's source", or left on, lies about the measure."""
    where, errors = f"scene {brief.scene_id}", []
    for entity in brief.entities:
        if entity.type in SOURCES and re.search(r"ohmm|multim", str(entity.initial_state.get("label") or ""), re.IGNORECASE):
            errors.append(f"{where}: {entity.id} is drawn as the ohmmeter's source: the ohmmeter makes its own small "
                          f"current through its probes; drop {entity.id} and its wires, the measure alone shows it")
    for action in brief.actions:
        if action.get("action") != "measure" or action.get("unit") != "Ω" or not isinstance(action.get("at"), (int, float)):
            continue
        at, pins = action["at"], (action.get("target_pin_a"), action.get("target_pin_b"))
        if not all(isinstance(p, str) and p.count(".") == 1 for p in pins):
            continue                       # a breadboard lead: not worked out here
        powered = [e.id for e in brief.entities if e.type in SOURCES and not re.search(r"ohmm|multim", str(e.initial_state.get("label") or ""), re.IGNORECASE)
                   and (e.type == ComponentType.BATTERY or state_at(brief, e, at).get("output"))
                   and any(c.source_id == e.id or c.target_id == e.id for c in brief.connections)]
        if powered:
            errors.append(f"{where}: the ohm measure at {at:g} s is taken with {powered} on: an ohmmeter measures a "
                          f"circuit switched off; set_state {{\"output\": false}} (or open its switch) before it")
            continue
        missing = sorted({p.split(".")[0] for p in pins if p.split(".")[0] not in ohm_present(brief, at)})
        if missing:
            errors.append(f"{where}: the ohm measure at {at:g} s touches {missing} before it appears (or after it "
                          f"faded out): spawn it first, measure on the word that names the reading")
            continue
        found = ohms_between(brief, *pins, at)
        value = action.get("value")
        if found is None or not isinstance(value, (int, float)) or isinstance(value, bool):
            continue
        if math.isinf(found):
            errors.append(f"{where}: the ohm measure at {at:g} s between {pins[0]} and {pins[1]}: no path joins them in "
                          f"the circuit drawn (the meter would read OL); wire them, or measure across a part")
        elif abs(found - value) > OHM_TOLERANCE * max(found, 1):
            errors.append(f"{where}: the ohm measure at {at:g} s says {ohm_text(value)}, but the circuit drawn gives "
                          f"{ohm_text(found)} between {pins[0]} and {pins[1]}: measure {ohm_text(found)} (\"value\": "
                          f"{found:.4g}), or draw what makes {ohm_text(value)} (a resistor wired across the same two pins "
                          f"lowers the reading, one in series raises it)")
    return errors


# Circuits with an AOP: the voltages worked out from the circuit drawn (the AOP run of 2026-11-07 showed
# every reading at 0 V, two circuits tangled in one scene, resistors with no value). An ideal AOP: with
# a feedback path from its output to its - input, V+ = V- and the output what makes it so; without, a
# comparator; its output always between its supply pins.
VOLT_LABEL = re.compile(r"([+\-−]?\d+(?:[.,]\d+)?)\s*V\b")
GROUNDS = (ComponentType.CHASSIS_MASS, ComponentType.EARTH_GROUND)


def source_volts(entity, state):
    """A source's voltage now: a supply's "voltage" when on, a battery's or a rail's from its label; None off."""
    if entity.type == ComponentType.POWER_SUPPLY:
        return float(state.get("voltage", 12)) if state.get("output") is True else None
    found = VOLT_LABEL.search(str(state.get("label") or state.get("voltage") or ""))
    if entity.type == ComponentType.BATTERY and isinstance(state.get("voltage"), (int, float)):
        return float(state["voltage"])
    return float(found.group(1).replace(",", ".").replace("−", "-")) if found else None


def circuit_volts(brief, at):
    """{"<id>.<port>": volts} for every lead of the circuit drawn at `at` (grounds 0 V), or None when it
    cannot be worked out (a resistor with no value). Ideal AOPs (see above), LEDs and lamps as open."""
    there = ohm_present(brief, at)
    parent = {}

    def root(pin):
        parent.setdefault(pin, pin)
        while parent[pin] != pin:
            pin = parent[pin]
        return pin

    def join(a, b):
        parent[root(a)] = root(b)
    for c in brief.connections:
        if c.source_id in there and c.target_id in there:
            join(f"{c.source_id}.{c.source_port}", f"{c.target_id}.{c.target_port}")
    resistors, sources, amps, grounds = [], [], [], []
    for e in there.values():
        ports = COMPONENT_PORTS.get(e.type, ())
        for p in ports:
            root(f"{e.id}.{p}")
        state = state_at(brief, e, at)
        if e.type in SHORTS or (e.type == ComponentType.SWITCH and state.get("closed")):
            join(f"{e.id}.{ports[0]}", f"{e.id}.{ports[1]}")
        elif e.type in RESISTIVE:
            value = label_ohms(e.initial_state.get("label"))
            if value is None:
                return None
            resistors.append((f"{e.id}.left", f"{e.id}.right", value))
        elif e.type in SOURCES:
            volts = source_volts(e, state)
            if volts is not None:
                sources.append((f"{e.id}.positive", f"{e.id}.negative", volts))
        elif e.type == ComponentType.SUPPLY_RAIL:
            volts = source_volts(e, state)
            if volts is not None:
                sources.append((f"{e.id}.terminal", None, volts))
        elif e.type in GROUNDS:
            grounds.append(f"{e.id}.terminal")
        elif e.type == ComponentType.OPAMP:
            amps.append(e.id)
    nodes = sorted({root(p) for p in parent})
    ground = root(grounds[0]) if grounds else None
    for g in grounds:
        join(g, grounds[0])
    nodes = sorted({root(p) for p in parent})
    ground = root(grounds[0]) if grounds else None
    index = {n: i for i, n in enumerate(nodes)}
    # feedback: the output reaches the - input through resistors and wires, not through the AOP itself
    links = {n: set() for n in nodes}
    for a, b, _ in resistors:
        links[root(a)].add(root(b)); links[root(b)].add(root(a))

    def reaches(start, goal):
        seen, todo = {start}, [start]
        while todo:
            n = todo.pop()
            if n == goal:
                return True
            for m in links[n] - seen:
                if m != ground:
                    seen.add(m); todo.append(m)
        return False
    feedback = {a: reaches(root(f"{a}.out"), root(f"{a}.in_minus")) for a in amps}
    fixed = {}                                  # an AOP's output held at a supply pin (comparator, saturated)

    def solve():
        n = len(nodes)
        rows_extra = [s for s in sources] + [("amp", a) for a in amps]
        size = n + len(rows_extra)
        m, rhs = np.zeros((size, size)), np.zeros(size)
        for a, b, value in resistors:
            i, j, g = index[root(a)], index[root(b)], 1 / max(value, 1e-9)
            m[i, i] += g; m[j, j] += g; m[i, j] -= g; m[j, i] -= g
        for i in range(n):
            m[i, i] += 1e-12                    # a floating node at 0 V rather than no answer
        if ground is not None:
            g = index[ground]
            m[g, :] = 0; m[g, g] = 1; rhs[g] = 0
        for k, extra in enumerate(rows_extra):
            col = n + k
            if extra[0] == "amp":
                a = extra[1]
                o = index[root(f"{a}.out")]
                if o != (index[ground] if ground is not None else -1):
                    m[o, col] += 1
                if a in fixed:
                    m[col, o] = 1; rhs[col] = fixed[a]
                else:
                    m[col, index[root(f"{a}.in_plus")]] = 1; m[col, index[root(f"{a}.in_minus")]] -= 1
                continue
            plus, minus, volts = extra
            p = index[root(plus)]
            q = index[root(minus)] if minus else (index[ground] if ground is not None else None)
            for node, sign in ((p, 1), (q, -1)):
                if node is not None and node != (index[ground] if ground is not None else -1):
                    m[node, col] += sign
            m[col, p] = 1
            if q is not None:
                m[col, q] = -1
            rhs[col] = volts
        x = np.linalg.lstsq(m, rhs, rcond=None)[0]
        return {nd: x[index[nd]] for nd in nodes}
    for a in amps:
        if not feedback[a]:
            fixed[a] = 0.0
    volts = solve()
    for _ in range(3):                          # comparators and saturation: the output at a supply pin
        changed = False
        for a in amps:
            top, low = volts[root(f"{a}.vcc")], volts[root(f"{a}.gnd")]
            if top <= low:
                continue                        # not powered: left ideal
            out = volts[root(f"{a}.out")]
            if not feedback[a]:
                want = top if volts[root(f"{a}.in_plus")] > volts[root(f"{a}.in_minus")] else low
            else:
                want = min(max(out, low), top) if (a in fixed or out > top or out < low) else None
            if want is not None and fixed.get(a) != want:
                fixed[a], changed = want, True
        if not changed:
            break
        volts = solve()
    return {pin: float(volts[root(pin)]) for pin in parent}


def aop_problems(brief):
    """An AOP circuit that cannot be read or does not say what it shows: two AOP circuits in one scene
    (a tangle), a resistor of an AOP circuit with no value (no gain can be worked out), a reading in
    volts the circuit drawn does not give."""
    where, errors = f"scene {brief.scene_id}", []
    amps = [e for e in brief.entities if e.type == ComponentType.OPAMP]
    if not amps:
        return []
    if len(amps) > 1:
        errors.append(f"{where}: {len(amps)} AOP circuits {[a.id for a in amps]} in one scene: they tangle into one "
                      f"unreadable drawing; keep ONE circuit here (the one the narration builds), the other in its "
                      f"own scene or as its gain formula")
    volts = circuit_volts(brief, 1e9)        # its supply pins with everything on (an AOP with none cannot output anything)
    if volts is not None:
        for a in amps:
            top, low = volts.get(f"{a.id}.vcc", 0), volts.get(f"{a.id}.gnd", 0)
            if top <= 0:
                errors.append(f"{where}: the AOP {a.id} has no positive supply on its vcc pin: wire it to a POWER_SUPPLY "
                              f"\"+12 V\" (its + on vcc, its - to 0 V); for a negative output (an inverter, a summer) its "
                              f"gnd pin goes to a \"-12 V\" supply (its - on gnd, its + to 0 V), else to 0 V")
    bare = [e.id for e in brief.entities if e.type in RESISTIVE and label_ohms(e.initial_state.get("label")) is None]
    if bare:
        errors.append(f"{where}: the resistors {bare} of an AOP circuit have no value: write it in each label "
                      f"(\"R1 10 kΩ\"), the program works the gain and the output voltage out from them")
        return errors
    for action in brief.actions:
        if action.get("action") != "measure" or action.get("unit", "V") != "V" or not isinstance(action.get("at"), (int, float)):
            continue
        pins, value = (action.get("target_pin_a"), action.get("target_pin_b")), action.get("value")
        if not all(isinstance(p, str) and p.count(".") == 1 for p in pins) or not isinstance(value, (int, float)):
            continue
        volts = circuit_volts(brief, action["at"])
        if volts is None or any(p not in volts for p in pins):
            continue
        found = volts[pins[0]] - volts[pins[1]]
        if abs(found - value) > max(0.05, 0.02 * abs(found)):
            errors.append(f"{where}: the measure at {action['at']:g} s says {value:g} V, but the circuit drawn gives "
                          f"{found:.3g} V between {pins[0]} and {pins[1]} (an ideal AOP, its supplies as drawn and on): "
                          f"measure {found:.3g} V, or change the circuit so that it gives {value:g} V")
    return errors


# EQUATION_STEPS solving a linear system (the pivot de Gauss): every line keeps the first system's
# solution, else a row operation is wrong (lines read by app.linear_system, exactly).


def gauss_problems(brief):
    """An EQUATION_STEPS solving a system (two equations or more on its first line) whose later lines do
    not keep its solution: a wrong row operation, shown and said as right."""
    errors = []
    for entity in brief.entities:
        if entity.type != ComponentType.EQUATION_STEPS:
            continue
        steps = entity.initial_state.get("steps") or []
        first = linear_equations(steps[0]) if steps else None
        if not first or len(first) < 2:
            continue
        unknowns = sorted({k for eq in first for k in eq if k})
        if len(unknowns) != len(first):
            continue
        matrix = np.array([[float(eq.get(u, 0)) for u in unknowns] for eq in first])
        if abs(np.linalg.det(matrix)) < 1e-9:
            continue
        solution = np.linalg.solve(matrix, [-float(eq.get("", 0)) for eq in first])
        values = dict(zip(unknowns, solution))
        shown = ", ".join(f"{u} = {float(f'{v:.6g}'):g}" for u, v in values.items())
        for i, step in enumerate(steps[1:], start=2):
            for eq in linear_equations(step) or []:
                if any(k and k not in values for k in eq):
                    continue
                if abs(sum(float(c) * values.get(k, 1) for k, c in eq.items())) > 1e-6:
                    errors.append(f"scene {brief.scene_id}: {entity.id} line {i} ({step!r}) does not keep the solution of "
                                  f"the first system ({shown}): a row operation is wrong; work each line out again")
                    break
    return errors


ROW_OPERATION = re.compile(r"L_?\{?\d\}?\s*(?:\\leftarrow|←|\\gets)")
AUGMENTED_COLUMN = re.compile(r"second\s+membre|^\s*=?\s*b\s*$|^\s*=\s*$", re.IGNORECASE)


GAUSS_WORDS = re.compile(r"\b(?:pivot|combinaison|élimin\w*|L\s?[123]\b|(?:première|deuxième|troisième|1re|2e|3e)\s+ligne)",
                         re.IGNORECASE)


def gauss_by_hand(brief, narration):
    """A narration doing the pivot de Gauss (pivot, eliminate, rows) with no row operation shown: the
    maths run of 2026-11-07 solved by substitution ("c = 3a, d = 4a") under the title "Le pivot de Gauss"."""
    if not GAUSS_WORDS.search(str(narration or "")):
        return []
    from app.linear_system import operation_detail
    steps = [e for e in brief.entities if e.type == ComponentType.EQUATION_STEPS]
    systems = [[linear_equations(s) for s in e.initial_state.get("steps") or []] for e in steps]
    systems = [[s for s in line if s and len(s) > 1] for line in systems]
    if any(operation_detail(a, b) for line in systems for a, b in zip(line, line[1:])):
        return []
    if not any(systems):
        if not re.search(r"élimin|ligne|\bL\s?[123]\b|combinaison", str(narration), re.IGNORECASE):
            return []                     # "le pivot de Gauss" named in a summing up: nothing to show
        return [f"scene {brief.scene_id}: the narration does the pivot de Gauss but no system is shown: an EQUATION_STEPS, "
                f"each line the whole system (\\begin{{cases}} ... \\end{{cases}}) after one row operation, the "
                f"operation on its arrow (\"L₂ ← L₂ − 2L₁\")"]
    return [f"scene {brief.scene_id}: the narration does the pivot de Gauss but the EQUATION_STEPS shows no row operation "
            f"(a line replaced by itself plus a multiple of another): write each line as the whole system after ONE "
            f"operation, the unknowns eliminated one by one under the pivot, not a substitution"]


def system_display_problems(brief):
    """A linear system shown in part (the maths run of 2026-11-06 filled the augmented table and wrote
    only its first equation beside it), or its row operations shown twice (in boxes and on the arrows)."""
    where, errors = f"scene {brief.scene_id}", []
    formulas = [e for e in brief.entities if e.type == ComponentType.TEX_FORMULA]
    for table in (e for e in brief.entities if e.type == ComponentType.TABLE):
        columns, rows = table.initial_state.get("columns") or [], table.initial_state.get("rows") or []
        if len(rows) < 2 or not any(AUGMENTED_COLUMN.search(str(c)) for c in columns):
            continue
        counts = [len(linear_equations(f.initial_state.get("latex") or "") or []) for f in formulas]
        if not any(n >= len(rows) for n in counts) and any(n == 1 for n in counts):
            errors.append(f"{where}: the augmented table {table.id} has {len(rows)} rows but beside it only one equation "
                          f"is written: show the whole system, ONE TEX_FORMULA \"\\\\begin{{cases}} ... \\\\\\\\ ... \\\\end{{cases}}\" "
                          f"with its {len(rows)} equations, each row of the table one of them")
    if any(e.type == ComponentType.EQUATION_STEPS and e.initial_state.get("notes") for e in brief.entities):
        twice = [f.id for f in formulas if ROW_OPERATION.search(str(f.initial_state.get("latex") or ""))]
        if twice:
            errors.append(f"{where}: {twice} repeat row operations the EQUATION_STEPS already shows on its arrows (and "
                          f"works out beside them): drop them")
    return errors


SLOW_WORDS = re.compile(r"\b(?:lents?|lentes?|lentement|escargot|dérive)\b", re.IGNORECASE)
FAST_WORDS = re.compile(r"\b(?:rapides?|vite|instantané(?:e|ment)?|immédiat(?:e|ement)?|vitesse de la lumière)\b", re.IGNORECASE)


def speeds_by_badges(brief, narration):
    """A narration opposing a slow thing and a fast one, drawn without anything showing the speeds
    (no SPEED_RACE, no graph, no moving body): "lent" and "rapide" badges on two icons say it, never
    show how big the gap is."""
    if not (SLOW_WORDS.search(str(narration or "")) and FAST_WORDS.search(str(narration or ""))):
        return []
    shown = {ComponentType.SPEED_RACE, ComponentType.AXES_GRAPH, ComponentType.CURVE_PLOT, ComponentType.LANES}
    if any(e.type in shown for e in brief.entities) or brief.connections:   # a circuit: its flows show the pace
        return []
    return [f"scene {brief.scene_id}: the narration compares a slow and a fast thing, but nothing shows how far "
            f"apart their speeds are: draw ONE SPEED_RACE with their real speeds (units) on one track, set off "
            f"on the words that compare them"]


def gauges_without_value(brief):
    """GAUGEs that never get a number (no set_value on them): a dial standing for nothing."""
    valued = {a.get("target") for a in brief.actions if a.get("action") == "set_value"}
    return [f"scene {brief.scene_id}: the GAUGE {e.id} ({e.initial_state.get('label')!r}) never shows a value: give it "
            f"its number with set_value, cued on the words that say it, or show the idea by an OBJECT icon or an "
            f"ARROW_ANNOTATION" for e in brief.entities if e.type == ComponentType.GAUGE and e.id not in valued]


PEOPLE_UNIT = re.compile(r"^(?:pers\.?|personnes?|gens|habitants?|patients?|malades?|individus?|votants?|électeurs?)$", re.IGNORECASE)
PEOPLE_GAUGES = 2         # this many GAUGEs counting people: groups of a population, drawn as dials


# What an icon shows, for the kinds a label cannot be drawn as another of (a person is never drawn
# as an animal, a fire never as water): icon -> kind, and the French words naming each kind (stems).
ICON_KINDS = {
    "person": ("user", "users", "person-standing", "baby", "hard-hat"),
    "animal": ("dog", "cat", "rabbit", "bird", "fish", "squirrel", "turtle", "snail", "bug", "paw-print"),
    "vehicle": ("car", "bus", "truck", "train-front", "plane", "ship", "bike", "rocket", "tractor"),
    "building": ("house", "building", "building-2", "factory", "school", "hospital", "store", "warehouse"),
    "fire": ("flame",),
    "water": ("droplet", "waves", "cloud-rain"),
    "plant": ("tree-pine", "leaf", "apple", "wheat", "carrot"),
    "sky": ("sun", "moon", "earth", "globe", "orbit", "satellite"),
}
KIND_OF_ICON = {icon: kind for kind, icons in ICON_KINDS.items() for icon in icons}
KIND_WORDS = {
    "person": ("personne", "gens", "habitant", "patient", "malade", "élève", "étudiant", "client", "consommateur",
               "travailleu", "salarié", "chômeu", "homme", "femme", "enfant", "bébé", "citoyen", "électeur", "votant",
               "foule", "individu", "adulte", "médecin", "vendeu", "acheteu", "employé", "population"),
    "animal": ("animal", "animaux", "chien", "chat", "oiseau", "poisson", "bête", "vache", "cheval", "mouton",
               "insecte", "lapin", "souris", "escargot", "tortue", "écureuil", "fourmi", "abeille"),
    "vehicle": ("voiture", "véhicule", "camion", "bus", "train", "avion", "bateau", "navire", "vélo", "fusée", "auto", "tracteur"),
    "building": ("maison", "immeuble", "bâtiment", "usine", "école", "hôpital", "magasin", "entrepôt", "logement"),
    "fire": ("feu", "feux", "incendie", "flamme", "combustion", "brûl"),
    "water": ("eau", "pluie", "rivière", "fleuve", "mer", "océan", "goutte", "liquide"),
    "plant": ("arbre", "forêt", "plante", "feuille", "fruit", "pomme", "blé", "céréale", "légume"),
    "sky": ("soleil", "lune", "terre", "planète", "étoile", "orbite", "satellite"),
}
# A thing with a component of its own, drawn as an OBJECT icon: the zap labelled "Pile".
OWN_TYPE_WORDS = {"pile": "BATTERY", "batterie": "BATTERY", "lampe": "LAMP", "ampoule": "LAMP",
                  "interrupteur": "SWITCH", "ampèremètre": "AMMETER", "voltmètre": "VOLTMETER_PROBES",
                  "microcontrôleur": "MICROCONTROLLER", "processeur": "MICROCONTROLLER", "potentiomètre": "POTENTIOMETER",
                  "thermistance": "THERMISTOR", "ctn": "THERMISTOR", "aop": "OPAMP", "mosfet": "MOSFET", "transistor": "BJT",
                  "bipolaire": "BJT", "npn": "BJT", "pnp": "BJT", "condensateur": "CAPACITOR", "bobine": "INDUCTOR",
                  "zener": "ZENER_DIODE", "photodiode": "PHOTODIODE", "photorésistance": "LDR", "ldr": "LDR",
                  "fusible": "FUSE", "quartz": "CRYSTAL", "buzzer": "BUZZER", "oscilloscope": "OSCILLOSCOPE",
                  "gbf": "FUNCTION_GENERATOR", "générateur": "FUNCTION_GENERATOR", "bode": "BODE_PLOT",
                  "chronogramme": "TIMING_DIAGRAM", "spectre": "SPECTRUM", "harmonique": "SPECTRUM", "fourier": "SPECTRUM",
                  "ohmmètre": "VOLTMETER_PROBES", "555": "NE555", "ne555": "NE555", "bascule": "D_FLIPFLOP",
                  "diode": "DIODE", "led": "LED", "aimant": "FIELD_LINES", "lentille": "OPTICS", "loupe": "OPTICS",
                  "matrice": "MATRIX", "polygone": "POLYGON"}


def label_kinds(label):
    """The kinds of thing a label names, from its words' beginnings ("Animaux" -> {"animal"})."""
    words = re.findall(r"[^\W\d_]+", str(label or "").lower())
    return {kind for kind, stems in KIND_WORDS.items() if any(w.startswith(stems) for w in words)}


def drawn_labels(brief):
    """(where, label, icon) of every icon drawn with a label of the LLM's: OBJECTs, a race's runners,
    LANES."""
    found = []
    for e in brief.entities:
        state = e.initial_state
        if e.type == ComponentType.OBJECT:
            found.append((e.id, state.get("label"), state.get("icon", DEFAULT_OBJECT_ICON)))
        elif e.type == ComponentType.SPEED_RACE:
            found += [(f"{e.id} ({r.get('label')})", r.get("label"), r.get("icon", DEFAULT_OBJECT_ICON))
                      for r in state.get("runners") or [] if isinstance(r, dict)]
        elif e.type == ComponentType.LANES:
            found.append((e.id, state.get("label"), state.get("icon", "car")))
        elif e.type in SVG_TYPES and e.type != ComponentType.GAUGE:   # coins, a bank: a thing, never someone
            found.append((e.id, state.get("label"), e.type.value))   # (a dial may give a share of people)
    return found


def icons_against_labels(brief):
    """An icon in total contradiction with what its label names: people for "Animaux", a car for
    "Maison", a flame for "Pluie" (the label names one kind, the icon shows another, and the label
    does not name the icon's kind too); or a thing that has its own component drawn as an icon
    ("Pile" as a zap)."""
    errors = []
    for where, label, icon in drawn_labels(brief):
        named, shown = label_kinds(label), KIND_OF_ICON.get(icon)
        # coins or a bank named after someone ("Consommateurs"), not owned by them ("Compte acheteur"):
        # French puts the head noun first
        head = label_kinds(next(iter(re.findall(r"[^\W\d_]{3,}", str(label or ""))), ""))
        if icon in {t.value for t in SVG_TYPES} and head and head <= {"person", "animal"}:
            errors.append(f"scene {brief.scene_id}: {where} is a {icon} labelled {label!r}, which names "
                          f"{' / '.join(sorted(named))}: draw them as an OBJECT with a fitting icon "
                          f"({sorted(i for kind in named for i in ICON_KINDS[kind])})")
        if named and shown and shown not in named:
            fits = sorted({i for kind in named for i in ICON_KINDS[kind]})
            errors.append(f"scene {brief.scene_id}: {where} shows {icon!r} ({shown}) for {label!r}, which names "
                          f"{' / '.join(sorted(named))}: an icon shows what it stands for; take one of {fits}, "
                          f"or a BODY (a plain disc) with its label")
        words = re.findall(r"[^\W\d_]+", str(label or "").lower())
        own = next((OWN_TYPE_WORDS[w] for w in words if w in OWN_TYPE_WORDS), None)
        if own and brief.entities and any(e.id == where for e in brief.entities if e.type == ComponentType.OBJECT):
            errors.append(f"scene {brief.scene_id}: {where} draws {label!r} as the icon {icon!r}: it has a component of "
                          f"its own, draw it as a {own}")
    return errors


TIDE_WORDS = re.compile(r"\b(?:marées?|bourrelets?|vives?-eaux|mortes?-eaux)\b", re.IGNORECASE)
WATER_ICONS = ("droplet", "waves")


def tides_by_icons(brief, narration):
    """A narration about tides drawn with droplets or waves around an Earth: icons beside a planet show
    no bulge of water; TIDES draws the ocean stretching, the pull at three points, the Earth turning."""
    if not TIDE_WORDS.search(str(narration or "")) or any(e.type in (ComponentType.TIDES, ComponentType.TIDE_PULL) for e in brief.entities):
        return []
    water = [e.id for e in brief.entities if e.type == ComponentType.OBJECT and e.initial_state.get("icon") in WATER_ICONS]
    earth = any(e.type == ComponentType.OBJECT and e.initial_state.get("icon") in ("earth", "globe") for e in brief.entities)
    if not (water and earth):
        return []
    return [f"scene {brief.scene_id}: the narration speaks of tides, drawn as {water} icons beside an Earth: they show "
            f"no water rising; draw ONE TIDES (the Earth in its ocean, the Moon) with set_state points / forces / "
            f"relative / stretch / spin on the words that say them, and drop these icons"]


WAVE_WORDS = re.compile(r"\bondes?\b|\bvagues?\b|\bola\b|\bcorde\b|\bressort\b|perturbation|\bhoule\b", re.IGNORECASE)


STANDING_WORDS = re.compile(r"stationnaire|\bnœuds?\b|\bventres?\b|fixée? aux deux|harmonique", re.IGNORECASE)
TWO_WAVES = re.compile(r"deux ondes|s.additionn|superpos|se croisent|sens opposés?|ondes? opposées?", re.IGNORECASE)


def standing_waves(brief, narration):
    """A narration about a standing wave (nodes, antinodes, tied at both ends, harmonics) needs a WAVE
    "standing" (a travelling wave moves the whole rope); one about the two waves it is the sum of needs
    them shown ({"parts": true})."""
    text = str(narration or "")
    waves = [e for e in brief.entities if e.type == ComponentType.WAVE]
    if not STANDING_WORDS.search(text) or not waves:
        return []
    standing = [e for e in waves if e.initial_state.get("kind") == "standing"]
    if not standing:
        return [f"scene {brief.scene_id}: the narration speaks of a standing wave (nodes, antinodes, a rope tied at both "
                f"ends), but {[e.id for e in waves]} travel along: the whole rope moves; give it \"kind\": \"standing\" "
                f"(and \"loops\" for the harmonic)"]
    shown = any(isinstance(a.get("state"), dict) and a["state"].get("parts") for a in brief.actions
                if a.get("target") in {e.id for e in standing})
    if TWO_WAVES.search(text) and not shown:
        return [f"scene {brief.scene_id}: the narration speaks of the two waves going opposite ways that add up: show "
                f"them, set_state {{\"parts\": true}} on {standing[0].id} cued on those words"]
    return []


def waves_by_hand(brief, narration):
    """A narration about a wave drawn with discs or icons (BODY, OBJECT: "Morceau 1"... "Spectateur 5"):
    three of them or more show no wave; WAVE draws the medium, the wave travelling, a point staying."""
    if not WAVE_WORDS.search(str(narration or "")) or any(e.type == ComponentType.WAVE for e in brief.entities):
        return []
    pieces = [e.id for e in brief.entities if e.type in (ComponentType.BODY, ComponentType.OBJECT)]
    if len(pieces) < 3:
        return []
    return [f"scene {brief.scene_id}: the narration speaks of a wave, drawn as {pieces}: discs or icons show no wave "
            f"travelling; draw ONE WAVE (mode rope, water, crowd for an ola, spring for sound) with set_state go, "
            f"mark, energy on the words that say them, and drop these"]


TUNNEL_WORDS = re.compile(r"effet tunnel|travers\w*\s+(?:un|le|les|des)\s+murs?|franchi\w*\s+(?:une|la)\s+barrière",
                          re.IGNORECASE)


def tunnel_by_icons(brief, narration):
    """A narration about the tunnel effect drawn with icons (an atom, a door): two icons side by side show
    nothing crossing; TUNNEL zooms in on a dot in a tube and takes it through the wall."""
    if not TUNNEL_WORDS.search(str(narration or "")) or any(e.type == ComponentType.TUNNEL for e in brief.entities):
        return []
    icons = [e.id for e in brief.entities if e.type == ComponentType.OBJECT]
    if not icons:
        return []
    return [f"scene {brief.scene_id}: the narration speaks of crossing a wall (the tunnel effect), drawn as the icons "
            f"{icons}: nothing crosses anything; draw ONE TUNNEL (a dot in a tube, the wall a line across it) with "
            f"set_state bounce then tunnel on the words that say them, and drop these icons"]


GATE_WORDS = re.compile(r"\b(?:porte|gate)s?\s+(?:logiques?\s+)?(?:et|ou|non|and|or|not|xor|nand|nor)\b"
                        r"|\b(?:bloc|routage|bitstream|lut)s?\b", re.IGNORECASE)


def gates_by_hand(brief):
    """Logic gates or FPGA blocks drawn as other components labelled so (a WIRE_BUS "Porte ET", an
    OBJECT "Bloc logique A"): they have one input, no truth, no routing. LOGIC_CIRCUIT and FPGA_GRID
    draw them."""
    if any(e.type in (ComponentType.LOGIC_CIRCUIT, ComponentType.FPGA_GRID) for e in brief.entities):
        return []
    faked = [e.id for e in brief.entities if e.type in (ComponentType.WIRE_BUS, ComponentType.OBJECT, ComponentType.GAUGE)
             and GATE_WORDS.search(str(e.initial_state.get("label") or ""))]
    if not faked:
        return []
    return [f"scene {brief.scene_id}: {faked} stand for logic gates or FPGA blocks: drawn so they have one input and "
            f"compute nothing; draw ONE LOGIC_CIRCUIT (inputs, gates with their two inputs, outputs; set_state the "
            f"inputs on the words) or ONE FPGA_GRID (configure, run, reconfigure), and drop them"]


def people_by_gauges(brief):
    """GAUGEs counting people ("10 pers.", "9 900 personnes"): a fixed dial per group, its number in the
    column; the shares are never seen. A POPULATION draws them."""
    if any(e.type == ComponentType.POPULATION for e in brief.entities):
        return []
    types = {e.id: e.type for e in brief.entities}
    counted = sorted({a.get("target") for a in brief.actions if a.get("action") == "set_value"
                      and types.get(a.get("target")) == ComponentType.GAUGE and PEOPLE_UNIT.match(str(a.get("unit") or "").strip())})
    if len(counted) < PEOPLE_GAUGES:
        return []
    return [f"scene {brief.scene_id}: {counted} are GAUGEs counting people: dials say nothing of the shares; draw "
            f"ONE POPULATION (a grid of dots, each for \"per\" people, its groups coloured with set_state "
            f"{{\"show\": ...}} on the words that name them) and drop these GAUGEs"]


def queues_by_hand(brief):
    """Vehicles or people (OBJECTs) moved one by one to show queues: they pile up and leave the frame;
    LANES draws the lanes, the flow and the counts."""
    moved = {a.get("target") for a in brief.actions if a.get("action") == "move"}
    queue = [e.id for e in brief.entities if e.type == ComponentType.OBJECT and e.id in moved
             and e.initial_state.get("icon") in QUEUE_ICONS]
    if len(queue) < QUEUE_MOVERS:
        return []
    return [f"scene {brief.scene_id}: {queue} are moved one by one to show queues: they pile up and leave the "
            f"frame; draw ONE LANES instead (its lanes delimited, each with its label and its \"rate\"), and drop these OBJECTs"]


COLUMN_GAP = 1.2          # scene units: a battery this close (in x) to the parts it feeds is in their column


def battery_in_column(brief):
    """A battery feeding several parts that stand in its own column (one above it, one below): its wires
    run over them and their labels."""
    position = {e.id: scene_point(e.position) for e in brief.entities if e.type.value in CIRCUIT_PARTS}
    errors = []
    for battery in (e for e in brief.entities if e.type == ComponentType.BATTERY):
        fed = {c.target_id if c.source_id == battery.id else c.source_id for c in brief.connections
               if battery.id in (c.source_id, c.target_id)}
        near = sorted(i for i in fed if i in position and abs(position[i][0] - position[battery.id][0]) < COLUMN_GAP)
        if len(fed) >= 2 and near:
            errors.append(f"scene {brief.scene_id}: the battery {battery.id} stands in the same column as {near}, which it "
                          f"feeds: its wires would run over them and their labels; put the battery on the left, at least "
                          f"2.5 units left of its branches, the branches one above the other on its right")
    return errors


# A date is not a quantity to plot (the Riemann video of 2026-12-07: "En 1914, Hardy…", "le 20 novembre 2026"
# sent ten story scenes back for a graph, every time kept despite).
MONTHS = r"(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)"
DATES = re.compile(rf"\b(?:1er|\d{{1,2}})\s+{MONTHS}(?:\s+\d{{3,4}})?\b|\b{MONTHS}\s+\d{{3,4}}\b|"
                   r"\b(?:en|depuis|dès|vers|après|avant|jusqu.en|de|à|entre|et)\s+(?:l.an\s+)?(?:1[0-9]|20)\d{2}\b"
                   r"(?!\s*(?:%|€|\$|[kMGTmµnp]?(?:V|A|W|Wh|Hz|Ω|o|F|J|N|m|s|g)\b|volts?|ampères?|watts?|euros?|dollars?|"
                   r"mètres?|kilomètres?|kilos?|grammes?|litres?|personnes|habitants|degrés|fois|zéros|mots|pages))|"
                   r"\b\d{3,4}\s*(?:av\.|apr\.)\s*J\.?-?C\b|\b(?:1[0-9]|20)\d{2}\b(?=\s*[,.;:)])|"
                   r"\b[XVI]+e\s+siècle\b|\b\d{1,2}e\s+siècle\b|\bannées\s+\d{2,4}\b", re.IGNORECASE)


def icons_only(brief, narration):
    """A scene whose narration gives numbers but which draws only icons and labels: they are named,
    not shown. Dates are not such numbers (DATES)."""
    if not re.search(r"\d|%|pour ?cent", DATES.sub(" ", str(narration or ""))) or not brief.entities:
        return []
    if any(e.type in SHOWS_VALUES or e.type.value in CIRCUIT_PARTS for e in brief.entities):
        return []
    return [f"scene {brief.scene_id}: the narration gives numbers, but the scene is only icons and labels: show "
            f"them (an AXES_GRAPH with a CURVE_PLOT of the quantity over time, a GAUGE with the value, a TEX_FORMULA)"]


def graph_span(graph):
    """The wider of an AXES_GRAPH's two ranges (graph units); 10 when unknown."""
    state = (graph.initial_state if graph else {}) or {}
    spans = [r[1] - r[0] for r in (state.get("x_range"), state.get("y_range"))
             if isinstance(r, (list, tuple)) and len(r) >= 2 and all(isinstance(v, (int, float)) for v in r[:2])]
    return max(spans) if spans else 10.0


def coherence_problems(brief, narration, duration=None, domain=None) -> list:
    """What does not follow the narration (word cues, voltage / current / opening words), mixes two
    themes, labels one thing with another's name, or moves a body past the scene's end (`duration`).
    Messages for the LLM's retry."""
    where, errors = f"scene {brief.scene_id}", []
    if len(brief.entities) > 1 and all(e.type == ComponentType.ARROW_ANNOTATION for e in brief.entities):
        errors.append(f"{where}: only badges, nothing drawn: draw what the narration is about (an OBJECT, a TABLE, a graph, a "
                      f"TIMELINE...), and keep one badge at most beside it")
    for action in brief.actions:
        kind = action.get("action")
        if kind in MOTIONS and duration and isinstance(action.get("at"), (int, float)):
            default = 4 if kind == "move_along" else 2
            ends = action["at"] + float(action.get("duration", default) if isinstance(action.get("duration", default), (int, float)) else default)
            if ends > duration + 0.5:
                errors.append(f"{where}: {kind} of {action.get('target')} ends at {ends:g} s, after the scene's end "
                              f"({duration:g} s): cue it earlier or make it shorter, so the whole trip is seen")
    straight = sorted({a.get("target") for a in brief.actions if a.get("action") == "move"})
    closed = any(e.type == ComponentType.CURVE_PLOT and "x_func" in e.initial_state for e in brief.entities)
    if straight and not closed and any(word == "autour" for _, word in narration_words(narration)):
        errors.append(f"{where}: the narration says \"autour\" but {straight} only fall in a straight line: show "
                      f"the fall around the planet as an orbit (a CURVE_PLOT x_func / y_func on an AXES_GRAPH) with "
                      f"BODYs moved by move_along")
    things = [e.id for e in brief.entities if e.type in (ComponentType.OBJECT, ComponentType.BODY)]
    if things:
        for entity in brief.entities:
            if entity.type == ComponentType.VECTOR_ARROW and not entity.initial_state.get("anchor"):
                errors.append(f"{where}: the vector {entity.id} ({entity.initial_state.get('label')!r}) starts on nothing, "
                              f"in a scene with {things}: anchor it on what it acts on, \"anchor\": {{\"body\": \"<id>\"}} "
                              f"(or on a curve or a point of a graph)")
    graphs = {e.id: e for e in brief.entities if e.type in (ComponentType.AXES_GRAPH, ComponentType.CURVE_PLOT)}
    if graphs:
        errors += [f"{where}: move of {a.get('target')} in a scene with a graph: \"to\" is in scene units, not the "
                   f"graph's; draw the path as a CURVE_PLOT on the axes and move a BODY anchored on it with move_along"
                   for a in {a.get("target"): a for a in brief.actions if a.get("action") == "move"}.values()]
    points = anchored_points(brief, graphs)
    moving = {a.get("target") for a in brief.actions if a.get("action") in MOTIONS}
    kinds = {e.id: e.type for e in brief.entities}
    for i, (a, graph, pa) in enumerate(points):    # things anchored on one graph: 60 px icons, discs, they must not stack
        for b, other, pb in points[i + 1:]:
            gap = math.dist(pa, pb)
            near = ANCHOR_GAP * graph_span(graphs.get(graph))
            if graph != other or gap >= near or (a in moving) != (b in moving):
                continue                           # apart, or one leaves the other (a cannonball its cannon)
            if a not in moving and kinds.get(a) == kinds.get(b) == ComponentType.BODY:   # two still points: drawn as dots
                continue                           # at their true values (agent010), their overlap measured on the
                                                   # page; never moved off their values
                                                   # (the zeros of ζ, 2026-12-07: "put them 12 apart")
            ride = (f"; they travel together: do not space them out (two separate things), make {b} ride in {a}: "
                    f"\"anchor\": {{\"body\": \"{a}\"}}, drop {b}'s own moves (its vectors keep their direction, "
                    f"CENTER and TANGENT included)") if a in moving else ""
            errors.append(f"{where}: {a} and {b} are anchored {gap:.2g} apart on {graph}: their drawings would "
                          f"overlap; put them at least {near:.2g} apart (graph units){ride}"
                          + ("" if ride else "; on a number line, narrow its x_range around these numbers "
                                             "or keep only those far enough apart"))
    errors += tiny_curves(brief, graphs)
    errors += idle_discs(brief, graphs)
    errors += queues_by_hand(brief)
    errors += people_by_gauges(brief)
    errors += icons_against_labels(brief)
    errors += tides_by_icons(brief, narration)
    errors += tunnel_by_icons(brief, narration)
    errors += waves_by_hand(brief, narration)
    errors += standing_waves(brief, narration)
    errors += gates_by_hand(brief)
    errors += gauges_without_value(brief)
    errors += speeds_by_badges(brief, narration)
    errors += placeholder_graphs(brief)
    errors += electrons_as_discs(brief)
    errors += ohmmeter_problems(brief)
    errors += aop_problems(brief)
    errors += gauss_problems(brief)
    errors += system_display_problems(brief)
    # a language scene (SENTENCE) is not maths: "B1", "B2" are no numbers, "éliminez la phrase fausse" no pivot
    # (the German run 7 of 2026-11-20 spent its retries on those)
    language = any(e.type == ComponentType.SENTENCE for e in brief.entities)
    errors += [] if language else gauss_by_hand(brief, narration) if domain not in ("electronics", "economics") else []
    errors += battery_in_column(brief)
    errors += [] if language else icons_only(brief, narration)
    errors += [f"{where}: {a} and {b} meet on {curve} around {when:g} s (one catches the other up): set them off "
               f"together, at the same speed (same \"at\", \"duration\" and distance), or keep them apart all along"
               for a, b, curve, when in curve_meetings(brief, graphs, duration)]
    at_point = {}
    for entity in brief.entities:          # two bodies at one point hide each other, their labels too
        anchor = entity.initial_state.get("anchor")
        if entity.type in (ComponentType.BODY, ComponentType.OBJECT) and isinstance(anchor, dict) and "body" not in anchor:
            key = json.dumps(anchor, sort_keys=True)
            if key in at_point:
                errors.append(f"{where}: {entity.id} and {at_point[key]} sit at the same point ({anchor}): they hide each "
                              f"other; give {entity.id} \"anchor\": {{\"body\": \"{at_point[key]}\"}} (it rides in it, "
                              f"drawn beside it, and goes with it) and drop its moves, or make them one body")
            at_point.setdefault(key, entity.id)
    words = narration_words(narration)
    types = {entity.id: entity.type for entity in brief.entities}
    present = set(types.values())
    actions = brief.actions
    for i, action in enumerate(actions):
        label = f"action #{i} ({action.get('action')} {action.get('target') or action.get('path') or ''})"
        if not str(action.get("cue") or "").strip():
            if action.get("at", 1) <= OPENS_AT and types.get(action.get("target")) in DRAWN_COMPONENTS:
                continue                   # there from the start (pieces_open): it waits for no word
            errors.append(f"{where}: {label} needs a \"cue\": the words of the narration it happens on")
        elif find_cue(words, action["cue"]) is None:
            errors.append(f"{where}: {label} has the cue {action['cue']!r}, which is not in the narration "
                          f"(copy 1 to 4 consecutive words exactly as written)")
    # What the narrator says, the picture does.
    if ComponentType.VOLTMETER_PROBES in present and said(words, VOLTAGE) and not any(
            a.get("action") == "measure" and cue_says(a, VOLTAGE_CUE) for a in actions):
        errors.append(f"{where}: the narration speaks of tension / volts: add a \"measure\" on the voltmeter, "
                      f"cued on those words")
    if {ComponentType.BATTERY, ComponentType.AMMETER} <= present and said(words, CURRENT) and not any(
            a.get("action") == "start_flow" and cue_says(a, FLOW_CUE) for a in actions):
        errors.append(f"{where}: the narration speaks of courant / débit: add a \"start_flow\" through the "
                      f"ammeter, cued on those words")
    opening = next((i for i, (_, word) in enumerate(words) if word.startswith(OPENING)), None)
    flow_before = any(a.get("action") == "start_flow" and (find_cue(words, a.get("cue")) or 0) < opening
                      for a in actions) if opening is not None else False
    if ComponentType.SWITCH in present and flow_before and not any(
            a.get("action") == "set_state" and types.get(a.get("target")) == ComponentType.SWITCH
            and isinstance(a.get("state"), dict) and a["state"].get("closed") is False and cue_says(a, OPENING)
            for a in actions):
        errors.append(f"{where}: the narration opens the circuit: add set_state {{\"closed\": false}} on the switch, "
                      f"cued on the opening words (the flow then stops)")
    # One theme per scene.
    if present & ANALOGY_TYPES and present & CIRCUIT_TYPES:
        errors.append(f"{where}: one theme per scene: an analogy ({sorted(t.value for t in present & ANALOGY_TYPES)}) "
                      f"and a circuit ({sorted(t.value for t in present & CIRCUIT_TYPES)}) in the same scene; keep "
                      f"the analogy for the whole scene and show the circuit in another one")
    for action in actions:
        if action.get("action") == "fade_out" and types.get(action.get("target")) in ANALOGY_TYPES:
            errors.append(f"{where}: {action['target']} fades out: an analogy stays on screen for the whole scene")
    if not said(words, OPENING):
        errors += [f"{problem}: the circuit is not closed and the narration never says it is open "
                   f"(close it, or show the ideas as icon cards without a circuit)" for problem in open_circuits(brief)]
    # Labels name their own target.
    data = brief.model_dump(mode="json")
    entities = {e["id"]: e for e in data["entities"]}
    symbols = {formula_symbol((e.get("initial_state") or {}).get("latex")) for e in data["entities"]
               if e["type"] == "TEX_FORMULA"} - {None}
    for arrow_id, target_id in annotation_targets(data).items():
        target = entities[target_id]
        own = (formula_symbol((target.get("initial_state") or {}).get("latex")) if target["type"] == "TEX_FORMULA"
               else INSTRUMENT_SYMBOLS.get(target["type"]))
        text = str((entities[arrow_id].get("initial_state") or {}).get("text") or "")
        if not own:
            continue
        if own in QUANTITIES and not names_quantity(text, own):     # only the quantities it knows by name
            errors.append(f"{where}: {arrow_id} ({text!r}) points at {target_id}, the formula of "
                          f"{' / '.join(QUANTITIES[own])} {own}: its text must name it "
                          f"(e.g. \"{QUANTITIES[own][0].capitalize()} {own}\")")
        errors += [f"{where}: {arrow_id} ({text!r}) points at {target_id} ({own}) but names {other}: never "
                   f"another quantity than its target's" for other in sorted(symbols - {own})
                   if re.search(rf"(?<!\w){other}(?!\w)", text)]
    return errors


def time_to_cues(brief, narration, duration):
    """Each action's "at" from its cue: where the cue's words fall in the narration, as a share of
    the scene (the renderer then moves it onto the spoken word). Actions on one cue follow each other
    SAME_CUE_STEP apart, in the brief's order; moves on one cue start together."""
    words, length = narration_words(narration), max(len(str(narration or "")), 1)
    position, last = 0, None
    for action in sorted(brief["actions"], key=lambda a: a.get("at", 0)):
        index = find_cue(words, action.get("cue"), position)
        if index is None:
            index = find_cue(words, action.get("cue"))
        if index is None:
            continue
        at = duration * words[index][0] / length
        if last and index == last[0]:
            at = last[1] if last[2] in MOTIONS and action.get("action") in MOTIONS else last[1] + SAME_CUE_STEP
        action["at"] = round(min(at, duration), 2)
        position, last = index, (index, action["at"], action.get("action"))
    brief["actions"].sort(key=lambda a: a.get("at", 0))


NET_SYMBOLS = ("SUPPLY_RAIL", "CHASSIS_MASS", "EARTH_GROUND")


def flow_nets(brief, where, fixes):
    """A current path that jumps between two symbols of one net (two "+12 V" SUPPLY_RAILs, two CHASSIS_MASS) has
    no wire between those parts: agent010 drew the dots in a straight line through the air (the electronics run
    of 2026-12-05). Each such hop is taken off: the path goes on from the symbol of the same net that is wired to
    the next part, as a new flow (and its stop_flow with it). A hop wired directly, or by two wires meeting at one
    lead (as agent010 follows them), stays."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    labels = {e["id"]: str((e.get("initial_state") or {}).get("label") or "") for e in brief["entities"]}
    wires = [(c["source_id"], c.get("source_port"), c["target_id"], c.get("target_port")) for c in brief.get("connections") or []]
    ends = [(a, ap, b, bp) for a, ap, b, bp in wires] + [(b, bp, a, ap) for a, ap, b, bp in wires]

    def wired(a, b):
        if any(x == a and y == b for x, _, y, _ in ends):
            return True
        return any(x == a and (m, mp) == (z, zp) and w == b for x, _, m, mp in ends for z, zp, w, _ in ends
                   if (x, m) != (w, z))

    def same_net(a, b):
        kind = types.get(a)
        return kind in NET_SYMBOLS and types.get(b) == kind and (kind != "SUPPLY_RAIL" or labels[a] == labels[b])

    actions, added = brief["actions"], []
    for flow in [a for a in actions if a.get("action") == "start_flow" and isinstance(a.get("path"), list)]:
        path, pieces, piece = flow["path"], [], [flow["path"][0]] if flow["path"] else []
        for prev, cur in zip(path, path[1:]):
            if prev not in types or cur not in types or wired(prev, cur):
                piece.append(cur)
                continue
            twin = next((i for i in types if i != prev and same_net(prev, i) and wired(i, cur)), None)
            if twin is None:
                piece.append(cur)          # not a net jump: left as it is
                continue
            pieces.append(piece)
            piece = [twin, cur]
        pieces.append(piece)
        pieces = [q for q in pieces if len(q) >= 2]
        if len(pieces) < 2 and pieces and pieces[0] == path:
            continue
        stops = [a for a in actions if a.get("action") == "stop_flow" and a.get("path") == path]
        flow["path"] = pieces[0] if pieces else path
        for q in pieces[1:]:
            added.append({**flow, "path": q})
        for stop in stops:
            stop["path"] = flow["path"]
            added += [{**stop, "path": q} for q in pieces[1:]]
        fixes.append(f"{where}: flow {path} follows its wires: {pieces} (the net's symbols are not wired to each other)")
    actions.extend(added)
    actions.sort(key=lambda a: a.get("at", 0))


def transistor_conducts(kind, state):
    """True / False: what a set_state says of a transistor's collector (drain) current; None: says nothing."""
    if not isinstance(state, dict):
        return None
    if kind == "BJT":
        if state.get("mode") in ("saturated", "active"):
            return True
        if state.get("mode") == "blocked":
            return False
    if "on" in state and isinstance(state["on"], bool):
        return state["on"]
    return None


LOAD_GAP = 1.5        # s: a lamp set this close to its transistor's switching is the LLM's own timing, kept


def lamps_follow_transistors(brief, where, fixes):
    """A lamp in a transistor's collector (a MOSFET's drain) lights when the transistor conducts and goes out
    when it blocks (the electronics run of 2026-12-05: "saturé", and the lamp stayed off; in another, lit
    before the base current). Only where the LLM set no state of that lamp near that moment; a lamp turned on
    while its transistor still blocks waits for it."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    actions = brief["actions"]
    loads = {}
    for c in brief.get("connections") or []:
        for a, ap, b in ((c["source_id"], c.get("source_port"), c["target_id"]), (c["target_id"], c.get("target_port"), c["source_id"])):
            if (types.get(a), ap) in (("BJT", "collector"), ("MOSFET", "drain")) and types.get(b) == "LAMP":
                loads.setdefault(a, []).append(b)
    for transistor, lamps in loads.items():
        switching = sorted(((a["at"], on, a.get("cue")) for a in actions if a.get("action") == "set_state" and a.get("target") == transistor
                            for on in [transistor_conducts(types[transistor], a.get("state"))] if on is not None), key=lambda x: x[0])
        if not switching:
            continue
        for lamp in lamps:
            def lamp_sets():
                return [a for a in actions if a.get("action") == "set_state" and a.get("target") == lamp
                        and isinstance(a.get("state"), dict) and isinstance(a["state"].get("on"), bool)]
            for at, on, cue in switching:
                if any(abs(a["at"] - at) <= LOAD_GAP for a in lamp_sets()):
                    continue
                before = [a for a in lamp_sets() if a["at"] < at]
                lit = before[-1]["state"]["on"] if before else next((e.get("initial_state") or {}).get("on", False)
                                                                    for e in brief["entities"] if e["id"] == lamp)
                if lit != on:
                    actions.append({"at": at, "action": "set_state", "target": lamp, "state": {"on": on}, "cue": cue})
                    fixes.append(f"{where}: {lamp} {'lights' if on else 'goes out'} with {transistor} at {at} s")
            for a in lamp_sets():            # lit while its transistor still blocks: waits for it to conduct
                state = [on for t, on, _ in switching if t <= a["at"]]
                later = [t for t, on, _ in switching if on and t > a["at"]]
                if a["state"]["on"] and state and state[-1] is False and later:
                    fixes.append(f"{where}: {lamp} lit at {a['at']} s while {transistor} blocks: moved to {later[0]} s")
                    a["at"] = later[0]
    actions.sort(key=lambda a: a.get("at", 0))


def flow_rules(brief, where, fixes):
    """A switch that opens stops every flow through it at once; a flow highlights its ammeters."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    actions = brief["actions"]
    flows = [a for a in actions if a.get("action") == "start_flow" and isinstance(a.get("path"), list)]
    for opening in [a for a in actions if a.get("action") == "set_state" and types.get(a.get("target")) == "SWITCH"
                    and isinstance(a.get("state"), dict) and a["state"].get("closed") is False]:
        for flow in [f for f in flows if opening["target"] in f["path"] and f["at"] <= opening["at"]]:
            stopped = any(a.get("action") == "stop_flow" and flow["at"] < a["at"] <= opening["at"] + 0.05
                          and a.get("path") in (None, flow["path"]) for a in actions)
            if not stopped:
                actions.append({"at": opening["at"], "action": "stop_flow", "path": flow["path"], "cue": opening.get("cue")})
                fixes.append(f"{where}: sync: the flow stops when {opening['target']} opens at {opening['at']} s")
    for flow in flows:
        for ammeter in [i for i in dict.fromkeys(flow["path"]) if types.get(i) == "AMMETER"]:
            if not any(a.get("action") == "set_state" and a.get("target") == ammeter and abs(a["at"] - flow["at"]) < 0.05
                       for a in actions):
                actions.append({"at": flow["at"], "action": "set_state", "target": ammeter,
                                "state": {"highlighted": True}, "cue": flow.get("cue")})
                fixes.append(f"{where}: sync: {ammeter} highlighted when the current starts at {flow['at']} s")
    actions.sort(key=lambda a: a.get("at", 0))


RIGID_GAP = 0.5          # bodies moving exactly together (rigid_moves): merged up to this share of the range


def rigid_moves(brief, body_id):
    """The moves of a body along its curve, as (when, cue, duration, how far): two bodies with the same
    list travel as one block, whatever the gap the LLM left between them."""
    anchor = next((e.initial_state.get("anchor") for e in brief.entities if e.id == body_id), None) or {}
    where = anchor.get("t", anchor.get("x"))
    moves = []
    for action in sorted((a for a in brief.actions if a.get("action") == "move_along" and a.get("target") == body_id),
                         key=lambda a: a.get("at", 0)):
        if not isinstance(where, (int, float)) or not isinstance(action.get("to"), (int, float)):
            return None
        moves.append((round(float(action.get("at", 0)), 2), action.get("cue"), action.get("duration", 4),
                      round(float(action["to"]) - float(where), 3)))
        where = action["to"]
    return moves


def merge_travellers(brief, data, where, fixes):
    """Two BODYs anchored on one curve, both moving along it, closer than ANCHOR_GAP, or than
    RIGID_GAP when they move exactly together (rigid_moves: the station and its astronaut, spaced out
    by the LLM even when told to make one ride in the other, just past the ANCHOR_GAP check): the
    second rides in the first, "anchor": {"body": <first>}, and its own moves are dropped; its
    vectors stay, TANGENT / CENTER included (agent010 draws them from it, turning with its host), and
    what rode in it (a scale) rides in the first one too. Only when the scene still validates."""
    graphs = {e.id: e for e in brief.entities if e.type in (ComponentType.AXES_GRAPH, ComponentType.CURVE_PLOT)}
    moving = {a.get("target") for a in brief.actions if a.get("action") == "move_along"}
    on_curve = {e.id for e in brief.entities if e.type == ComponentType.BODY and "curve" in (e.initial_state.get("anchor") or {})}
    points, merged = [p for p in anchored_points(brief, graphs) if p[0] in on_curve & moving], set()
    for i, (a, graph, pa) in enumerate(points):
        for b, other, pb in points[i + 1:]:
            same = rigid_moves(brief, a)
            gap = RIGID_GAP if same and same == rigid_moves(brief, b) else ANCHOR_GAP
            if a in merged or b in merged or graph != other or math.dist(pa, pb) >= gap * graph_span(graphs.get(graph)):
                continue
            candidate = copy.deepcopy(data)
            for entity in candidate["entities"]:
                anchor = entity["initial_state"].get("anchor")
                if entity["id"] == b:
                    entity["initial_state"]["anchor"] = {"body": a}
                elif entity["type"] != "VECTOR_ARROW" and isinstance(anchor, dict) and anchor.get("body") == b:
                    entity["initial_state"]["anchor"] = {"body": a}     # what rode in it: in the host now
            candidate["actions"] = [x for x in candidate["actions"] if not (x.get("target") == b and x.get("action") in MOTIONS)]
            try:
                SceneVisualBrief.model_validate(candidate)
            except ValidationError:
                continue
            data.clear()
            data.update(candidate)
            merged.add(b)
            fixes.append(f"{where}: travellers: {b} rides in {a} (they move together on {graph}, "
                         f"{math.dist(pa, pb):.2g} apart), its own moves dropped")


# FILL_STILL (the runs of 2026-12-07: "nothing new on screen for more than 8 s" kept despite 27 times in 3 runs, the
# LLM never fixing it in 3 attempts, and the render gate then spending its revisions on it). What the LLM leaves, the
# program fills as a teacher points at the board: in each stretch still longer than STILL_FILL_SEC, the thing the
# voice names then pulses on its name; if it names none, the last thing to have come on screen pulses.
STILL_FILL_SEC = 6.5      # below quality.STILL_SEC (8): the render moves each action onto the spoken word


def fill_still(data, narration, duration, where, fixes):
    """Adds an "emphasize" pulse in each stretch of the brief (`data`, timed) with nothing new for more than
    STILL_FILL_SEC: on the thing named in it (its label's words), else on the last thing shown before it; with
    nothing on screen yet, the first thing to come is brought forward into the stretch."""
    words, length = narration_words(narration), max(len(str(narration or "")), 1)
    duration = float(duration or 0)
    if not words or duration <= STILL_FILL_SEC or not data.get("entities"):
        return
    from app.pieces import DRAWN
    if any(e.get("type") in DRAWN for e in data["entities"]):      # a ready drawing moves by itself; a pulse was a zoom in and out (2026-12-28)
        return
    spawns = {}
    for a in data["actions"]:
        if a.get("action") == "spawn" and isinstance(a.get("at"), (int, float)):
            spawns.setdefault(a.get("target"), float(a["at"]))
    outs = {a.get("target"): float(a["at"]) for a in data["actions"]
            if a.get("action") == "fade_out" and isinstance(a.get("at"), (int, float))}
    shown = lambda e, t: spawns.get(e["id"], 0.0) <= t and outs.get(e["id"], duration + 1) > t   # noqa: E731
    named = {e["id"]: {w for _, w in narration_words(" ".join(str((e.get("initial_state") or {}).get(k) or "")
                                                               for k in ("label", "text", "title"))) if len(w) >= 4}
             for e in data["entities"]}
    for _ in range(12):
        start, end = longest_still([float(a["at"]) for a in data["actions"] if isinstance(a.get("at"), (int, float))],
                                   duration)
        if end - start <= STILL_FILL_SEC:
            return
        aim = start + min((end - start) / 2, STILL_FILL_SEC - 1)
        timed = [(i, duration * offset / length) for i, (offset, _) in enumerate(words)]
        window = [(i, t) for i, t in timed if start + 1.5 <= t <= min(end - 1, start + STILL_FILL_SEC)]
        if not window:
            return
        pick = None
        for i, t in sorted(window, key=lambda it: abs(it[1] - aim)):
            hit = [e for e in data["entities"] if words[i][1] in named[e["id"]] and shown(e, t)]
            if hit:
                pick = (i, t, hit[0])
                break
        if pick is None:
            i, t = min(window, key=lambda it: abs(it[1] - aim))
            visible = sorted((e for e in data["entities"] if shown(e, t) and e.get("type") != "ARROW_ANNOTATION"),
                             key=lambda e: spawns.get(e["id"], 0.0))
            if not visible:                    # nothing on screen yet (the title alone): the first thing comes sooner
                first = min((a for a in data["actions"] if a.get("action") == "spawn"
                             and isinstance(a.get("at"), (int, float)) and a["at"] >= end - 0.01),
                            key=lambda a: a["at"], default=None)
                if first is None:
                    return
                cue = " ".join(w for _, w in words[i:i + 3])
                fixes.append(f"{where}: {first.get('target')} comes on « {cue} » ({first['at']:.1f} s with nothing "
                             f"but the title before, was on « {first.get('cue')} »)")
                first["at"], first["cue"] = round(t, 2), cue
                spawns[first.get("target")] = round(t, 2)
                data["actions"].sort(key=lambda a: a.get("at", 0))
                continue
            pick = (i, t, visible[-1])
        i, t, entity = pick
        cue = " ".join(w for _, w in words[i:i + 3])
        data["actions"].append({"at": round(t, 2), "action": "emphasize", "target": entity["id"], "effect": "pulse",
                                "cue": cue})
        data["actions"].sort(key=lambda a: a.get("at", 0))
        fixes.append(f"{where}: {entity['id']} pulses on « {cue} » ({end - start:.1f} s with nothing new)")


OPENS_AT = 0.2     # s: a scene's piece is there from its first instant


def pieces_open(data, where, fixes):
    """A worked-out piece whose first step waited for its word: 3.9 s of empty screen in the trial of 2026-12-22."""
    pieces = {e["id"] for e in data["entities"] if e["type"] in PIECE_TYPES}
    seen = set()
    for action in sorted((a for a in data["actions"] if a.get("target") in pieces), key=lambda a: a["at"]):
        target = action["target"]
        first = action["action"] == "set_state" and target not in seen
        step = (action.get("state") or {}).get("step") if isinstance(action.get("state"), dict) else None
        if first and isinstance(step, int) and step > 1 and action["at"] > OPENS_AT:      # its words come later: only step 1 opens the scene
            data["actions"].append({"at": OPENS_AT, "action": "set_state", "target": target, "state": {"step": 1}})
            seen.add(target)
            fixes.append(f"{where}: {target} opens on its step 1")
            continue
        if (first or action["action"] == "spawn") and action["at"] > OPENS_AT:
            action["at"] = OPENS_AT
            action.pop("cue", None)
            fixes.append(f"{where}: {target} is there from the start")
        if action["action"] == "set_state":
            seen.add(target)


STEP_GAP = 0.6     # s: at least, between two steps of a piece


def pieces_complete(data, narration, duration, where, fixes):
    """A worked-out piece goes to its last step: the storyboard counted 4 steps where « 2+3 » has 6, so the 3 never got its bits
    and the voltages the voice announced never came (the trial of 2026-12-22, passed 9/10 by the quality check). The last
    step takes the last word it had; the missing ones are spread before it."""
    from app.pieces import DRAWN
    words, length = narration_words(narration), max(len(str(narration or "")), 1)
    duration = float(duration or 0)
    for entity in data["entities"]:
        if entity["type"] not in PIECE_TYPES:
            continue
        piece = DRAWN[entity["type"]]
        try:
            total = len(piece.draw(entity.get("initial_state") or {}, *piece.size)["layers"])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):      # refused elsewhere, with its reason
            continue
        steps = sorted((a for a in data["actions"] if a.get("target") == entity["id"] and a.get("action") == "set_state"
                        and isinstance((a.get("state") or {}).get("step"), int)), key=lambda a: a["at"])
        if not steps or max(a["state"]["step"] for a in steps) >= total:
            continue
        final, reached = steps[-1], max(a["state"]["step"] for a in steps)
        before = [a for a in steps[:-1]]
        if before:
            low, start = max(a["state"]["step"] for a in before), before[-1]["at"]
        else:                                       # one step only: it opens the scene, the others follow
            low, start, final = reached, final["at"], None
        missing = list(range(low + 1, total))
        end = final["at"] if final else duration * 0.7
        end = max(end, start + STEP_GAP * (len(missing) + 1))
        if duration:
            end = max(min(end, duration - 0.5), start + 0.1)
        for n, step in enumerate(missing + ([] if final else [total])):
            at = start + (end - start) * (n + 1) / (len(missing) + 1)
            near = min(range(len(words)), key=lambda i: abs(duration * words[i][0] / length - at), default=None) if duration else None
            data["actions"].append({"at": round(at, 2), "action": "set_state", "target": entity["id"], "state": {"step": step},
                                    **({"cue": " ".join(w for _, w in words[near:near + 3])} if near is not None else {})})
        if final:
            moved = end - final["at"]
            final["state"] = {**final["state"], "step": total}
            if moved > 0.05:
                final["at"] = round(end, 2)
                near = min(range(len(words)), key=lambda i: abs(duration * words[i][0] / length - end), default=None) if duration else None
                if near is not None:
                    final["cue"] = " ".join(w for _, w in words[near:near + 3])
        data["actions"].sort(key=lambda a: a.get("at", 0))
        fixes.append(f"{where}: {entity['id']} stopped at step {reached} of {total}: played to its end")


def transistors_follow_command(data, where, fixes):
    """A transistor whose command is switched on conducts: the storyboard raised the gate's supply and never said the MOSFET was
    on, so the ammeter stayed at 0,00 A while the voice read 22,7 mA (part 1 of the series, 2026-12-22)."""
    types = {e["id"]: e["type"] for e in data["entities"]}
    for c in data["connections"]:
        for (a, ap), (b, bp) in (((c["source_id"], c["source_port"]), (c["target_id"], c["target_port"])),
                                 ((c["target_id"], c["target_port"]), (c["source_id"], c["source_port"]))):
            if types.get(a) != "BATTERY" or ap != "positive" or (types.get(b), bp) != ("MOSFET", "gate"):
                continue
            commands = [x for x in data["actions"] if x.get("target") == a and isinstance((x.get("state") or {}).get("active"), bool)]
            told = [x for x in data["actions"] if x.get("target") == b and (x.get("state") or {}).get("on") is True]
            if not any(x["state"]["active"] for x in commands) or told:
                continue
            data["actions"] = [x for x in data["actions"] if not (x.get("target") == b and "on" in (x.get("state") or {}))]
            for x in commands:
                data["actions"].append({**{k: v for k, v in x.items() if k in ("at", "cue")}, "action": "set_state", "target": b,
                                        "state": {"on": x["state"]["active"]}})
            data["actions"].sort(key=lambda x: x.get("at", 0))
            fixes.append(f"{where}: {b} conducts when its command {a} is switched on")


def finished_brief(brief, narration, duration, fixes):
    """The brief as JSON, travellers merged, timed on the narration's words, with the flow rules and
    target first applied."""
    data = brief.model_dump(mode="json")
    where = f"scene {data['scene_id']}"
    merge_travellers(brief, data, where, fixes)
    time_to_cues(data, narration, duration)
    transistors_follow_command(data, where, fixes)
    flow_nets(data, where, fixes)
    flow_rules(data, where, fixes)
    lamps_follow_transistors(data, where, fixes)
    target_first_timing(data, annotation_targets(data), where, fixes)
    sentence_verdicts(data, where, fixes)
    sentence_arrows(data, where, fixes)
    sentence_centered(data, where, fixes)
    pieces_complete(data, narration, duration, where, fixes)
    fill_still(data, narration, duration, where, fixes)
    pieces_open(data, where, fixes)
    return data


# ---- layout templates: which page agent010 draws each scene on, and the variety rules

# Eligibility comes from the script, deterministically: a template is never imposed on a scene whose
# narration does not call for it.
#   analogy_fullscreen  the scene's narration makes an explicit analogy (ANALOGY_WORDS)
#   comparison          the scene's narration opposes two notions (OPPOSITION_WORDS)
#   circuit             always (the default)
# A scene with an instrument (VOLTMETER_PROBES) stays "circuit": only that page has the instrument column.
# Variety, as far as eligibility allows: at most ceil(N / 2) "circuit" scenes; at least one
# "analogy_fullscreen" if a scene may have it, one "comparison" likewise; never the same template
# twice in a row. A rule that eligibility makes impossible (two consecutive scenes that can only be
# "circuit") is not asked for.
# Explicit analogies only: "imaginons", "comme un", "de même" also open thought experiments and
# plain comparisons ("Imaginons un circuit série"), which are no analogy to draw full screen.
ANALOGY_WORDS = re.compile(r"analogi|château d.eau|péage|c.est comme|comme si\b|à la manière d|tel(?:le)? (?:un|une)\b|"
                           r"\btuyau|robinet|rivière|cascade|\bpompe\b", re.IGNORECASE)
OPPOSITION_WORDS = re.compile(r"contrairement|au contraire|à l.inverse|alors que|tandis que|ce qu.on croit|en réalité|"
                              r"\bversus\b|\bvs\b|d.un côté|de l.autre|par opposition|plutôt que|deux branches|"
                              r"compar(?:ons|er|aison)|confondre|distinct|"
                              # two kinds named, then the second set against the first (the Riemann run of
                              # 2026-12-07, scene 10: "deux familles de zéros. Les zéros triviaux … Les zéros
                              # non triviaux, eux, …" was refused a comparison)
                              r"\bdeux (?:familles|sortes|types|catégories|genres|cas|camps|façons)\b|"
                              r"d.une part|d.autre part|,\s*(?:eux|elles|lui),", re.IGNORECASE)
CIRCUIT_PARTS = {"BATTERY", "LAMP", "SWITCH", "AMMETER", "WIRE_BUS", "EARTH_GROUND", "CHASSIS_MASS", "SUPPLY_RAIL", "POWER_SUPPLY",
                 "RESISTOR", "POTENTIOMETER", "THERMISTOR", "OPAMP", "MOSFET", "BJT", "DIODE", "LED", "HEATER",
                 "CAPACITOR", "INDUCTOR", "ZENER_DIODE", "PHOTODIODE", "LDR", "FUSE", "CRYSTAL", "MOTOR", "BUZZER", "SPEAKER",
                 "NE555", "D_FLIPFLOP", "FUNCTION_GENERATOR", "OSCILLOSCOPE"}


def circuit_cap(scene_count):
    return math.ceil(scene_count / 2)


def layout_eligibility(narrations):
    """{scene_id: [the templates its narration allows]} ("circuit" always first, "focus" always last: it needs
    nothing of the narration, only a brief that fits it, focus_problem)."""
    return {scene_id: ["circuit"] + (["comparison"] if OPPOSITION_WORDS.search(text or "") else [])
                      + (["analogy_fullscreen"] if ANALOGY_WORDS.search(text or "") else [])
                      + (["myth_reveal"] if MYTH_WORDS.search(text or "") else []) + ["focus"]
            for scene_id, text in narrations.items()}


# A narration that corrects a common belief (2026-12-05): the "myth_reveal" page
MYTH_WORDS = re.compile(r"idée reçue|idées reçues|on croit|on pense souvent|beaucoup pensent|beaucoup croient|\bmythe|"
                        r"légende urbaine|contrairement à ce qu|en réalité|c.est faux|erreur courante|on entend souvent|"
                        # a statement corrected (the Riemann run of 2026-12-07, scene 12: "l'hypothèse ne dit pas
                        # que tous les zéros sont sur la droite…")
                        r"ne dit pas que|ne veut pas dire que|ne signifie pas que|ce n.est pas (?:vrai|le cas)",
                        re.IGNORECASE)
FOCUS_MAX = 3            # entities on a "focus" page


def focus_problem(brief):
    """Why this scene cannot be "focus" (one visual alone, large), or None."""
    if brief is None:
        return None
    if brief.connections or any(entity.type.value in CIRCUIT_PARTS for entity in brief.entities):
        return "a circuit (wires, circuit parts) needs the \"circuit\" page"
    if any(entity.type == ComponentType.VOLTMETER_PROBES for entity in brief.entities):
        return "an instrument is drawn only in the \"circuit\" page's column"
    if len(brief.entities) > FOCUS_MAX:
        return f"{len(brief.entities)} entities, a focus shows at most {FOCUS_MAX}"
    return None


PANEL_TEMPLATES = ("comparison", "myth_reveal")


TRANSITIONS = ("cut", "fade", "push_left", "push_right", "push_up", "wipe", "curtain", "diagonal")   # agent010's entrances (enterBy)


def choose_transitions(order, templates, briefs):
    """{scene_id: "transition_in"}, by what the scene does (roadmap P1.8; every scene was "fade" until 2026-12-05):
    the first fades in; a scene the camera brings in (a zoom from the scene before, its own zoom_out) is a cut;
    a drawing that goes on from the scene before too, nothing moves; a comparison or a myth uncovered left to right (wipe);
    the others take the entrances in turn. Never a zoom: one scene in two came in that way, « agaçant » (the user, 2026-12-25)."""
    chosen, before, turn = {}, None, 0
    kinds = ("push_left", "curtain", "push_up", "diagonal", "fade", "wipe")
    for n, scene_id in enumerate(order):
        brief = briefs.get(scene_id)
        acts = lambda b: [a.get("action") for a in (b.actions if b is not None else []) if isinstance(a, dict)]
        actions, zoomed = acts(brief), n and "zoom_in" in acts(briefs.get(order[n - 1]))
        template = templates.get(scene_id)
        if n == 0:
            kind = "fade"
        elif zoomed or "zoom_out" in actions or (brief is not None and any(goes_on((e.type.value, e.initial_state)) for e in brief.entities)):
            kind = "cut"
        elif template in PANEL_TEMPLATES:
            kind = "wipe" if before != "wipe" else "push_left"
        else:
            turn += kinds[turn % len(kinds)] == before
            kind = kinds[turn % len(kinds)]
            turn += 1
        chosen[scene_id] = before = kind
    return chosen


def fitting(eligible, briefs):
    """The templates each scene allows once its brief is known: "focus" only where the brief fits it."""
    return {i: [t for t in options if t != "focus" or (i in briefs and focus_problem(briefs[i]) is None)]
            for i, options in eligible.items()}


# Drawings as wide as the screen: in a comparison's half panel they shrink to half (the waves of 2026-11-05).
WIDE_DRAWINGS = {ComponentType.WAVE, ComponentType.TIDES, ComponentType.TUNNEL, ComponentType.BREADBOARD, ComponentType.SEESAW,
                 ComponentType.LANES, ComponentType.SPEED_RACE, ComponentType.LOGIC_CIRCUIT, ComponentType.FPGA_GRID,
                 ComponentType.MICROCONTROLLER}


def needs_circuit(briefs):
    """Scenes that must stay "circuit": they have an instrument, drawn only in its column, or a drawing as
    wide as the screen (WIDE_DRAWINGS), halved in a comparison's panel."""
    # a SENTENCE too (the German run of 2026-11-16: two sentences in a comparison's panels came out too small to
    # read); not in WIDE_DRAWINGS, whose repeat check would refuse the one example sentence reused across scenes
    # a worked-out piece (app/pieces) too: in a panel it is drawn at about 0.6, its figures at 14 px (the maths and
    # economics runs of 2026-12-05: a COMPLEX_PLANE, a TAX_BRACKETS in a myth_reveal's panel)
    from app.pieces import DRAWN
    return {scene_id for scene_id, brief in briefs.items()
            if any(entity.type in (ComponentType.VOLTMETER_PROBES, ComponentType.SENTENCE) or entity.type in WIDE_DRAWINGS
                   or entity.type.value in DRAWN for entity in brief.entities)}


def layout_options(scene_id, eligible, locked):
    """A locked scene (needs_circuit) keeps "focus" where the script allows it: a focus is one panel as wide as
    the screen, so a sentence or a wide drawing is not halved there (the German run of 2026-12-05 was all
    "circuit": every scene had a SENTENCE); an instrument is refused by focus_problem."""
    if scene_id in locked:
        return ["circuit"] + (["focus"] if "focus" in eligible[scene_id] else [])
    return eligible[scene_id]


def layout_problems(order, templates, eligible, locked) -> list:
    """What breaks the layout rules (see above), as messages for the LLM's retry. Only what the
    script makes possible is asked for."""
    errors, options = [], {i: layout_options(i, eligible, locked) for i in order}
    for scene_id in order:
        template = templates.get(scene_id)
        if template not in LAYOUT_TEMPLATES:
            errors.append(f"scene {scene_id}: \"layout_template\" must be one of {list(LAYOUT_TEMPLATES)}, got {template!r}")
        elif template not in options[scene_id]:
            why = ("it has a VOLTMETER_PROBES (only \"circuit\" has the instrument column) or a drawing as wide as the "
                   "screen (a WAVE, a BREADBOARD, a SENTENCE, a worked-out piece such as MARKET or COMPLEX_PLANE...: halved "
                   "in a panel, unreadable)" if scene_id in locked
                   else "its narration makes no explicit analogy" if template == "analogy_fullscreen"
                   else "its narration corrects no common belief" if template == "myth_reveal"
                   else "its narration opposes no two notions")
            do = (" Two things that do not oppose each other (two formulas, a date then the next) go together on "
                  "\"circuit\", or the main one alone on \"focus\"." if template in PANEL_TEMPLATES else "")
            errors.append(f"scene {scene_id}: {template!r} is not allowed: {why}; allowed: {options[scene_id]}.{do}")
    flexible = sum(len(options[i]) > 1 for i in order)
    cap = max(circuit_cap(len(order)), len(order) - flexible)       # never below what eligibility allows
    circuits = sum(templates.get(i) == "circuit" for i in order)
    if circuits > cap:
        errors.append(f"{circuits} scenes are \"circuit\", at most {cap}: give an allowed other template to some")
    for template, label in (("analogy_fullscreen", "makes an analogy"), ("comparison", "opposes two notions")):
        possible = [i for i in order if template in options[i]]
        done = PANEL_TEMPLATES if template == "comparison" else (template,)
        if possible and not any(templates.get(i) in done for i in order):
            errors.append(f"no scene is {template!r}, though scene(s) {possible} {label}: use it on one of them")
    for a, b in zip(order, order[1:]):
        if templates.get(a) == templates.get(b) and (len(options[a]) > 1 or len(options[b]) > 1):
            errors.append(f"scenes {a} and {b} are both {templates.get(a)!r}: never the same template twice in a row")
    return errors


def comparison_sides(brief):
    """Which panels of a comparison have something of their own: "A" (x < 0), "B" (x > 0). Badges
    and anchored things (riding, on a curve or a graph) follow what they belong to, so they do not count."""
    sides = set()
    for entity in brief.entities:
        if entity.type == ComponentType.ARROW_ANNOTATION or entity.initial_state.get("anchor") or entity.type == ComponentType.CURVE_PLOT:
            continue
        x = scene_point(entity.position)[0]
        sides |= {"A"} if x < 0 else {"B"} if x > 0 else set()
    return sides


def crossing_wires(brief):
    """The connections of a comparison going from one panel to the other: a circuit cut in two."""
    side = {e.id: ("A" if scene_point(e.position)[0] < 0 else "B") for e in brief.entities
            if not e.initial_state.get("anchor")}
    return [f"{c.source_id}-{c.target_id}" for c in brief.connections
            if c.source_id in side and c.target_id in side and side[c.source_id] != side[c.target_id]]


def comparison_problem(brief):
    """Why this scene cannot be a "comparison" as drawn, or None: a panel with nothing of its own (it
    compares nothing), or a circuit wired across the two panels (cut in two by the frame)."""
    missing = {"A", "B"} - comparison_sides(brief)
    if missing:
        return (f"nothing in panel {' or '.join(sorted(missing))} (A: x < 0, B: x > 0): draw each side's thing "
                f"in its panel, or use another template")
    crossing = crossing_wires(brief)
    if crossing:
        return (f"wires {crossing[:3]} go from one panel to the other: a circuit belongs in one panel (or use "
                f"\"circuit\"); each panel shows one side of the comparison")
    # a big drawing on the middle line belongs to no panel (the physics run of 2026-11-07: a sin θ graph
    # at x = 0 went into panel B, over its pendulum); two big drawings in one panel cover each other
    from app.models.visual_brief_schema import PHYS_PIECES, SIMPLE_PIECES
    big = {"AXES_GRAPH", "WAVE", "TABLE", "CHAIN", *PHYS_PIECES, *SIMPLE_PIECES}
    drawings = [(e.id, scene_point(e.position)[0]) for e in brief.entities if e.type.value in big]
    middle = [i for i, x in drawings if abs(x) < 0.6]
    if middle:
        return (f"{middle} on the middle line (x = 0) belong to no panel: put each in panel A (x < 0) or B (x > 0), "
                f"or in another scene")
    for side, inside in (("A", [i for i, x in drawings if x < 0]), ("B", [i for i, x in drawings if x > 0])):
        if len(inside) > 1:
            return (f"{inside} are both in panel {side}: a panel holds ONE drawing (they cover each other); keep "
                    f"one, show the other in another scene")
    return None


def empty_panels(briefs, templates) -> list:
    """A "comparison" that compares nothing (an empty panel) or cuts a circuit in two."""
    errors = []
    for scene_id, template in templates.items():
        brief = briefs.get(scene_id)
        problem = comparison_problem(brief) if template in PANEL_TEMPLATES and brief is not None else None
        if problem:
            errors.append(f"scene {scene_id}: {template!r} with {problem}")
        problem = focus_problem(brief) if template == "focus" else None
        if problem:
            errors.append(f"scene {scene_id}: \"focus\" with {problem}")
    return errors


def change_cost(brief, template):
    """How much a scene loses by leaving "circuit" (lower = less critical): its wires and circuit
    parts; a comparison also needs something on each side."""
    if template == "circuit":
        return 0
    cost = 2 * len(brief.connections) + sum(entity.type.value in CIRCUIT_PARTS for entity in brief.entities)
    if template in PANEL_TEMPLATES:
        cost += 0 if comparison_problem(brief) is None else 5
    return cost


def force_layouts(order, proposed, eligible, locked, briefs):
    """The final templates: the LLM's where they follow the rules; then only two things are forced:
    a template the scene does not allow goes back to "circuit", and a missing analogy / comparison
    goes on the eligible scene that loses least (change_cost). The circuit cap and the repeats are
    asked of the LLM but never forced: filling them would put an analogy or a comparison on a
    scene that has none; what is left is reported (layout_problems). Returns (templates, [why each change])."""
    options = {i: layout_options(i, eligible, locked) for i in order}
    templates, forced = {}, []

    def put(scene_id, template, why):
        forced.append(f"scene {scene_id}: {templates.get(scene_id) or proposed.get(scene_id)!r} -> {template!r} ({why})")
        templates[scene_id] = template

    for scene_id in order:
        templates[scene_id] = proposed.get(scene_id)
        if templates[scene_id] not in options[scene_id]:
            put(scene_id, "circuit", "not allowed for this scene" if templates[scene_id] in LAYOUT_TEMPLATES else "missing or unknown")
    for scene_id in order:              # an empty panel or a circuit cut in two: better no comparison
        problem = comparison_problem(briefs[scene_id]) if templates[scene_id] in PANEL_TEMPLATES and scene_id in briefs else None
        if problem:
            put(scene_id, "circuit", f"the comparison would show {re.split(r' [(]|:', problem)[0]}")
        problem = focus_problem(briefs.get(scene_id)) if templates[scene_id] == "focus" else None
        if problem:
            put(scene_id, "circuit", f"no focus: {problem}")
    for template in ("analogy_fullscreen", "comparison"):
        possible = [i for i in order if template in options[i]
                    and (template != "comparison" or (i in briefs and comparison_problem(briefs[i]) is None))]
        done = PANEL_TEMPLATES if template == "comparison" else (template,)
        if possible and not set(done) & set(templates.values()):
            scene_id = min(possible, key=lambda i: (templates[i] != "circuit", change_cost(briefs[i], template)))
            better = "myth_reveal" if template == "comparison" and "myth_reveal" in options[scene_id] else template
            put(scene_id, better, f"the script calls for at least one {template!r}")
    # "focus" asks nothing of the narration: a scene that repeats the one before goes to it when its brief fits
    # (the maths, physics, economics and German runs of 2026-12-05 had every scene on "circuit")
    for a, b in zip(order, order[1:]):
        if templates[a] != templates[b] or templates[a] == "focus":   # two focus: the rule below (it logged
            continue                                                    # "'focus' -> 'focus'", Riemann 2026-12-07)
        for scene_id in (b, a):
            before = order[order.index(scene_id) - 1] if order.index(scene_id) else None
            if ("focus" in options[scene_id] and focus_problem(briefs.get(scene_id)) is None and scene_id in briefs
                    and (before is None or templates[before] != "focus")):
                put(scene_id, "focus", "the same template as the scene next to it")
                break
    # two "focus" in a row (proposed by the LLM, the economics run of 2026-12-05): the second one back to "circuit",
    # always allowed, unless the scene after it is a circuit too (then the first one)
    for i in range(1, len(order)):
        a, b = order[i - 1], order[i]
        if templates[a] == templates[b] == "focus":
            after = templates.get(order[i + 1]) if i + 1 < len(order) else None
            before = templates.get(order[i - 2]) if i >= 2 else None
            if after != "circuit":
                put(b, "circuit", "two focus in a row")
            elif before != "circuit":
                put(a, "circuit", "two focus in a row")
            else:                       # circuits on both sides: two circuits in a row (asked, never forced) beat
                put(b, "circuit", "two focus in a row")   # two focus (both were kept until 2026-12-07)
    return templates, forced


def footage_problems(order, briefs, layouts, expected=False):
    """A film asked for on another scene than the hook, a query that is not a few words, too much
    drawn over the film, or (`expected`: a channel of FOOTAGE_DOMAINS) a hook without one."""
    errors = []
    if expected and order and (layouts.get(order[0]) or {}).get("footage") is None:
        errors.append(f"scene {order[0]}: the hook has no film: give it \"footage\": {{\"query\": \"<1 to 4 French words "
                      f"of the real sight the question starts from>\"}}, and keep at most {MAX_OVER_FOOTAGE} things drawn over it")
    for scene_id in order:
        wanted = (layouts.get(scene_id) or {}).get("footage")
        if wanted is None or (scene_id == order[0] and isinstance(wanted, dict) and wanted.get("clip")):
            continue                                   # a film already made (the hook kept by a revision): nothing to ask again
        if scene_id != order[0]:
            errors.append(f"scene {scene_id}: \"footage\" is for the first scene (the hook) only: drop it here")
        elif query_problem(wanted):
            errors.append(f"scene {scene_id}: {query_problem(wanted)}")
        elif len(briefs[scene_id].entities) > MAX_OVER_FOOTAGE:
            errors.append(f"scene {scene_id}: {len(briefs[scene_id].entities)} things drawn over the film: keep at most "
                          f"{MAX_OVER_FOOTAGE} (the question as a status badge, a formula, one key icon); the film shows the setting")
    return errors


FOOTAGE_CHOICE = """You pick the real film shown behind the opening of a French educational video, behind its
question. What the narration says over it:
{narration}

Pixabay's clips for the search {query!r}, each by its tags (what the clip shows) and length:
{candidates}

Answer with JSON only: {{"choice": <the number of the clip that shows the narration's very subject>}},
or {{"choice": null}} when none does. The clip must be closely tied to what the narration talks about, not to
its general field: when none is, answer null and a film is made for the narration instead. A clip that shows
something else, the subject's look-alike or only its domain is misleading and must not be picked: an oil lamp
for an electric lamp, another planet or moon for the Moon, a keyboard for a job centre,
an electrician at an electrical panel, power cables, pylons or a power station for electronics (chips, circuit
boards, a transistor). The tags must name the subject itself: "usine" and "circuits" do not make a chip factory. People may be in it, far off or from behind, never a face in the foreground
(a portrait, a close-up). Better no film than a wrong one."""


def clip_chooser(narration):
    """footage.find_clip's chooser: the LLM reads the candidates' tags against the hook's narration.
    Its answer is a number checked against the list; anything else picks nothing."""
    def choose(query, candidates):
        listed = "\n".join(f"{n}. tags: {c['tags']}; {c['duration']} s" for n, c in enumerate(candidates, start=1))
        try:
            answer = ask_json(llm_call, (FOOTAGE_CHOICE.format(narration=narration[:1200], query=query, candidates=listed)))
        except Exception as exc:      # no answer, no JSON: no film rather than an unchecked one
            print(f"--- {AGENT}: film not chosen ({type(exc).__name__})", file=sys.stderr, flush=True)
            return None
        pick = answer.get("choice") if isinstance(answer, dict) else None
        return pick - 1 if type(pick) is int and 1 <= pick <= len(candidates) else None
    return choose


FILM_PROMPT = """Write the prompt of a 10-second video generated by AI, shown full-frame and darkened behind the
opening question of a French educational video (landscape 16:9). What the narration says over it:
{narration}

What it should show, in a few words: {query!r}

Answer with JSON only: {{"prompt": "<one English paragraph, at most 400 characters>"}}
The video shows the narration's very subject, as it really looks and behaves (a science video: no
look-alike, nothing physically wrong), in one continuous calm shot (a slow push-in or pan). No text, letters,
numbers or logos in the picture, no face in the foreground, no brand."""


def skill_active(skill_id, db_path=None):
    """Whether the user has made this skill active on the Supervision page (app/instance/breeze.db, read only)."""
    import sqlite3
    from app.agent import DB_PATH
    try:
        with sqlite3.connect(f"file:{db_path or DB_PATH}?mode=ro", uri=True) as conn:
            return conn.execute("SELECT 1 FROM skills WHERE skill_id=? AND status='active'", (skill_id,)).fetchone() is not None
    except sqlite3.Error:
        return False


def film_generator(narration):
    """footage.generated_clip for the hook, or None when the skill is not active or there is no key.
    The prompt comes from the LLM (checked: a string), the credits go to the run's ledger."""
    key = os.environ.get("SNAPGEN_API_KEY", "").strip()
    if not key or not skill_active(GENERATED_FILM_SKILL):
        return None

    def generate(query):
        try:
            answer = ask_json(llm_call, (FILM_PROMPT.format(narration=narration[:1200], query=query)))
        except Exception as exc:
            raise film.FootageError(f"no prompt for the generated film ({type(exc).__name__})") from exc
        prompt = answer.get("prompt") if isinstance(answer, dict) else None
        if not isinstance(prompt, str) or not prompt.strip():
            raise film.FootageError("no prompt for the generated film")
        try:
            return film.generated_clip(query, prompt, key,
                                       spent=lambda credits: costs.record_media("snapgen", film.SNAPGEN_MODEL, credits))
        except film.FootageError:
            raise
        except Exception as exc:          # network, unexpected answer
            raise film.FootageError(f"snapgen: {type(exc).__name__}") from exc
    return generate


def opening_film(scene, make=None):
    """The film the script opens on (app/pieces/show.py, "film"), made in one generation whatever its number of shots:
    {"footage": {"clip", "over_words"}, "report"}, {} without one or when it cannot be made (the drawing is there anyway)."""
    from app.pieces.show import film_fitted, film_problem
    scene = film_fitted(scene)
    wanted = scene.get("film")
    if not wanted:
        return {}
    why = film_problem(scene, True)
    if why:
        print(f"--- {AGENT}: the script's film is not made: {why}", file=sys.stderr, flush=True)
        return {}
    if not skill_active(GENERATED_FILM_SKILL):
        return {}
    try:
        name = film.film_of(wanted["shots"], os.environ.get("SNAPGEN_API_KEY", "").strip(), make=make,
                            spent=lambda credits: costs.record_media("snapgen", film.SNAPGEN_MODEL, credits))
    except Exception as exc:                          # noqa: BLE001 - a film never costs the video
        print(f"--- {AGENT}: no opening film: {type(exc).__name__}: {str(exc)[:200]}", file=sys.stderr, flush=True)
        return {}
    print(f"--- {AGENT}: opening film {name}: {len(wanted['shots'])} shot(s) in one generation", file=sys.stderr, flush=True)
    return {"footage": {"clip": name, "over_words": len(str(wanted["over"]).split())}, "report": {"clip": name, "shots": len(wanted["shots"])}}


def checked_footage(order, layouts, narrations, find=None, generate=None):
    """The hook's film, found now and chosen for its narration (cached in app/assets/footage/index.json,
    where agent010 finds it). No real clip closely tied to the subject: one generated for the narration
    (film_generator, when the user has made skill generated_hook_film active); none at all: the hook is drawn
    without one. Returns what happened, for the report ({} without a film asked for)."""
    hook = order[0] if order else None
    wanted = (layouts.get(hook) or {}).get("footage")
    if hook is None or wanted is None or query_problem(wanted):
        return {}
    query = clean_query(wanted["query"])
    narration = narrations.get(hook, "")
    try:
        clip = (find or film.find_clip)(query, clip_chooser(narration))
        return {"query": query, "clip": film.credit(clip)}
    except film.FootageError as exc:
        not_found = str(exc)[:200]
    make = generate if generate is not None else film_generator(narration)
    if make is not None:
        try:
            clip = make(query)
            print(f"--- {AGENT}: no real clip for the hook ({not_found}): a film was generated", file=sys.stderr, flush=True)
            return {"query": query, "clip": film.credit(clip), "no_real_clip": not_found}
        except film.FootageError as exc:
            not_found = f"{not_found}; generated film: {str(exc)[:160]}"
    layouts[hook] = {k: v for k, v in layouts[hook].items() if k != "footage"}
    print(f"--- {AGENT}: the hook has no film: {not_found}", file=sys.stderr, flush=True)
    return {"query": query, "dropped": not_found[:400]}


CHANGES = ("set_state", "start_flow", "set_value", "measure", "move_along", "move")   # actions that show something happen
DRAWN_IN = (ComponentType.TEX_FORMULA, ComponentType.AXES_GRAPH)   # written or traced before the eyes: not still
STILL_MIN_SEC = 8


# "Au cœur du sujet", "à l'intérieur de cette bande": an idea or a region, nothing the camera goes into (the Riemann
# video of 2026-12-07: a zoom asked three times on "revenir au cœur du sujet").
FIGURATIVE_INSIDE = re.compile(r"\s*(?:l['’]|la |le |les |du |des |de |d['’]|cette |ce |cet |ces |son |sa |ses |leur |notre )?"
                               r"(?:sujet|problème|question|débat|affaire|histoire|récit|théorie|raisonnement|démonstration|"
                               r"preuve|idée|conjecture|hypothèse|enjeu|mystère|recherche|mathématiques|calcul|méthode|"
                               r"bande|intervalle|zone|région|ensemble|plan|domaine|disque|cercle|triangle|carré|courbe|"
                               r"programme|chapitre|vidéo|cours|leçon|matière|économie|marché|crise|système politique)s?\b",
                               re.IGNORECASE)
INSIDE_WORDS = re.compile(r"à l['’]intérieur (?:d['’]|du |de la |des )|au cœur (?:d['’]|du |de la |des )|de plus près|"
                          r"regardons (?:dedans|à l['’]intérieur)|entrons dans|plongeons dans|zoom", re.IGNORECASE)
ZOOM_SEC = 1.6            # agent010's zoom_in
ZOOM_LAST_SEC = 4         # narration allowed after a zoom_in ends (the scene then fades)


SAME_DRAWING_MAX = 3      # scenes one drawing may fill, set alike, before it is a slideshow of one picture


def repeated_drawings(order, briefs):
    """The same wide drawing set the same way (a WAVE "standing", 2 loops) in more than SAME_DRAWING_MAX
    scenes: the video shows one picture throughout (the standing waves of 2026-11-05); each scene should
    show its own point (another harmonic, the two waves, a node marked...)."""
    seen = {}
    for scene_id in order:
        brief = briefs.get(scene_id)
        for e in brief.entities if brief else []:
            if e.type in WIDE_DRAWINGS:
                key = (e.type.value, json.dumps(e.initial_state, sort_keys=True, ensure_ascii=False))
                seen.setdefault(key, []).append(scene_id)
    return [f"scenes {ids}: the same {kind} set alike ({state[:120]}) in {len(ids)} scenes: the viewer sees one picture "
            f"all along; give each scene its own (another \"loops\" for a harmonic, another mode or kind, other values), "
            f"or another drawing" for (kind, state), ids in seen.items() if len(ids) > SAME_DRAWING_MAX]


RELATION_WORDS = re.compile(r"\bvaut\b|\bégale?s?\b|divisée? par|multipliée? par|proportionnel|\bau carré\b|"
                            r"\bfois (?:la|le|les|l'|sa|son)\b|\bsur (?:deux|la|le) (?:fois|longueur|durée)", re.IGNORECASE)


def formulas_said(order, briefs, narrations, domain):
    """Physics and maths: a scene whose narration states a relation shows its formula; a video with
    none at all is sent back (the standing waves of 2026-11-05: no formula on screen)."""
    from app.pieces import DRAWN
    if domain not in ("math", "physics_math"):
        return []
    errors, any_formula = [], False
    for scene_id in order:
        brief = briefs.get(scene_id)
        has = brief is not None and any(e.type == ComponentType.TEX_FORMULA or e.type.value in DRAWN for e in brief.entities)   # a piece writes its own
        any_formula = any_formula or has
        words = RELATION_WORDS.search(str(narrations.get(scene_id) or ""))
        if brief is not None and words and not has:
            errors.append(f"scene {scene_id}: the narration states a relation (\"{words.group(0)}\"): write it as a "
                          f"TEX_FORMULA in this scene, spawned on those words")
    if not any_formula and not errors and order:
        errors.append("no TEX_FORMULA in the whole video: a physics or maths video writes the key relation of its topic "
                      "where the narration states it")
    return errors


# German taught in French: the words that say a word goes somewhere (the German run of 2026-11-16: five
# scenes said "le verbe part à la fin", one sentence moved; the others only picked a word out).
MOVE_WORDS = re.compile(r"\b(?:à la fin|en fin(?:ale)?|part|partir|passe|se range|se place|déplace\w*|recule\w*|"
                        r"avance\w*|devant|en tête|deuxième position|seconde position)\b", re.IGNORECASE)


def sentences_moved(order, briefs, narrations, domain):
    """A language channel: a scene whose narration says where a word goes, with a SENTENCE, shows it move
    (set_state "order" to another order), not a focus alone."""
    if domain != "language":
        return []
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        sentences = [e for e in brief.entities if e.type == ComponentType.SENTENCE] if brief else []
        words = MOVE_WORDS.search(str(narrations.get(scene_id) or ""))
        if not sentences or not words:
            continue
        def moves(e):
            first = e.initial_state.get("order") or list(range(len(e.initial_state.get("words") or [])))
            return any(a.get("action") == "set_state" and a.get("target") == e.id and isinstance(a.get("state"), dict)
                       and isinstance(a["state"].get("order"), list) and a["state"]["order"] != first for a in brief.actions)
        if not any(moves(e) for e in sentences):
            errors.append(f"scene {scene_id}: the narration says a word moves (\"{words.group(0)}\") but no SENTENCE "
                          f"moves: give it the sentence BEFORE as its first \"order\" (the main clause alone, the "
                          f"wrong order...), then {{\"order\": [...]}} on those words so the word slides to its place")
    return errors


def sentence_orders(brief, entity):
    """[(at, order, verdict)] of a SENTENCE: its first order at 0, then a line at each time its order or
    its verdict changes (the changes said at one time taken together). Works on a brief or its JSON."""
    actions = brief["actions"] if isinstance(brief, dict) else brief.actions
    state = entity["initial_state"] if isinstance(entity, dict) else entity.initial_state
    target = entity["id"] if isinstance(entity, dict) else entity.id
    order = state.get("order") or list(range(len(state.get("words") or [])))
    out = [(0.0, order, state.get("verdict"))]
    changes = {}
    for a in actions:
        if isinstance(a, dict) and a.get("action") == "set_state" and a.get("target") == target and isinstance(a.get("state"), dict):
            changes.setdefault(float(a.get("at") or 0), {}).update(
                {k: v for k, v in a["state"].items() if k in ("order", "verdict") and (k != "order" or isinstance(v, list))})
    for at in sorted(changes):
        order, verdict = changes[at].get("order", out[-1][1]), changes[at].get("verdict", out[-1][2])
        if (order, verdict) != out[-1][1:]:
            out.append((at, order, verdict))
    return out


def sentence_verdicts(data, where, fixes):
    """A wrong German order is never shown as if right (the German run of 2026-11-16: "ich heute bleibe zu
    Hause" under "Phrase principale", "weil ich bin krank" under "Forme correcte à reconstituer", no ✗):
    the program judges each order (app/language_examples.order_problem). A wrong first order gets
    "verdict": "wrong"; the move that makes it right turns it to "right" ("Correct" when its label was
    about the error)."""
    for entity in data.get("entities") or []:
        if entity.get("type") != "SENTENCE":
            continue
        words, state = entity["initial_state"].get("words") or [], entity["initial_state"]
        orders = sentence_orders(data, entity)
        if order_problem(words, orders[0][1]) and orders[0][2] != "wrong":
            state["verdict"] = "wrong"
            fixes.append(f"{where}: {entity['id']} starts wrong ({order_problem(words, orders[0][1])}): marked ✗")
            orders = sentence_orders(data, entity)
        for (at, order, verdict), (_, before, was) in zip(orders[1:], orders):
            if was == "wrong" and verdict == "wrong" and not order_problem(words, order):
                change = {"verdict": "right"}
                if not any(a.get("target") == entity["id"] and a.get("at") == at and "label" in (a.get("state") or {})
                           for a in data.get("actions") or []):
                    change["label"] = "Correct"
                cue = next((a.get("cue") for a in data.get("actions") or [] if a.get("target") == entity["id"]
                            and a.get("at") == at and a.get("cue") and "order" in (a.get("state") or {})), None)
                # with the move's cue: agent010 times the actions on the words said, the ✓ moves with the words
                data["actions"].append({"at": at, "action": "set_state", "target": entity["id"], "state": change,
                                        **({"cue": cue} if cue else {})})
                fixes.append(f"{where}: {entity['id']} made right at {at}s: marked ✓")
        data["actions"].sort(key=lambda a: float(a.get("at") or 0))


def sentence_arrows(data, where, fixes):
    """No arrow annotation on a SENTENCE (the German run of 2026-11-16, run 4: "Verbe en case 2",
    "Subordonnée : bin final" over the label and the translation): its label says it already, over the
    line. No icon beside a SENTENCE either (run 5 of 2026-11-20: a park and a walker squeezed a sentence
    into a corner, under "Point bleu : immobile"): the sentences are the picture. The arrow or icon and
    its actions are taken out (with the arrows pointing at an icon); a status badge stays."""
    sentences = {e["id"] for e in data.get("entities") or [] if e.get("type") == "SENTENCE"}
    if not sentences:
        return
    # beside sentences only what reads with them: a formula ("im = in + dem"), a table; not an icon, a gauge
    # (run 6 of 2026-11-20: a "Niveau 1 niveau" gauge between the B1 and B2 sentences)
    icons = {e["id"] for e in data["entities"] if e.get("type") not in ("SENTENCE", "TEX_FORMULA", "TABLE", "ARROW_ANNOTATION")}
    arrows = {a for a, target in annotation_targets(data).items() if target in sentences | icons} | icons
    if arrows:
        data["entities"] = [e for e in data["entities"] if e["id"] not in arrows]
        data["actions"] = [a for a in data["actions"] if a.get("target") not in arrows]
        data["connections"] = [c for c in data.get("connections") or [] if not any(str(v).split(".")[0] in arrows for v in c.values())]
        fixes.append(f"{where}: arrow(s) or icon(s) beside a sentence taken out ({', '.join(sorted(arrows))}): the sentences are the picture")


def sentence_centered(data, where, fixes):
    """A SENTENCE is centred across the frame (run 7 of 2026-11-20: placed at x = 1.03, the B2 sentence ran
    past the right edge, « werden » cut): it is nearly as wide as the frame (1600 of 1920 px), so any
    sideways place pushes its end out. Only its height is kept."""
    for e in data.get("entities") or []:
        if e.get("type") == "SENTENCE" and isinstance(e.get("position"), list) and e["position"] and e["position"][0] != 0:
            fixes.append(f"{where}: {e['id']} centred (x {e['position'][0]} -> 0)")
            e["position"] = [0.0] + list(e["position"][1:])


MAX_SENTENCES = 2       # sentences stacked in one scene: a third does not fit (320 px each, 1080 px less title and subtitles)


def sentence_problems(order, briefs, narrations, domain, pair=None):
    """A language channel, what the viewer is shown against what they hear (the German run of
    2026-11-16):
      - a wrong order with no "verdict": "wrong" ("ich heute bleibe zu Hause" under "Phrase principale");
      - a label naming a conjunction no sentence of the scene has ("Même règle avec dass et wenn" over
        a sentence with weil only);
      - a German sentence said in full but shown in part (« Ich bleibe heute zu Hause, weil ich krank
        bin » said, "weil ich bin krank" written);
      - the same move in two scenes ("weil ich bin krank" -> "weil ich krank bin" in scenes 1, 3, 4, 5)."""
    if domain != "language":
        return []
    errors, moves = [], {}
    for scene_id in order:
        brief = briefs.get(scene_id)
        sentences = [e for e in brief.entities if e.type == ComponentType.SENTENCE] if brief else []
        if not sentences:
            continue
        if len(sentences) > MAX_SENTENCES:    # run 7 of 2026-11-20: three stacked sentences ran into each other
            errors.append(f"scene {scene_id}: {len(sentences)} SENTENCE pieces: at most {MAX_SENTENCES} in a scene (one above "
                          f"the other); keep the two the narration contrasts, or move one to another scene")
        shown = set()
        for e in sentences:
            words = e.initial_state.get("words") or []
            text = lambda o: " ".join(str(words[i].get("text")) for i in o if isinstance(i, int) and 0 <= i < len(words))
            shown |= {str(w.get("text") or "").lower() for w in words}
            timeline = sentence_orders(brief, e)
            for at, o, verdict in timeline:
                wrong = order_problem(words, o)
                if wrong and verdict != "wrong":
                    errors.append(f"scene {scene_id}: {e.id} shows « {text(o)} » ({wrong}) with no "
                                  f"\"verdict\": \"wrong\": a wrong sentence is marked wrong, with a label saying so "
                                  f"(\"Erreur fréquente\"), then {{\"verdict\": \"right\", \"label\": ...}} on the move that corrects it")
            for (_, before, _), (_, after, _) in zip(timeline, timeline[1:]):
                if before != after:
                    moves.setdefault((tokens(text(before)), tokens(text(after))), []).append(scene_id)
            labels = [e.initial_state.get("label")] + [a["state"].get("label") for a in brief.actions if isinstance(a, dict)
                                                       and a.get("target") == e.id and isinstance(a.get("state"), dict)]
            for label in filter(None, labels):
                # conjunctions only: "Wo ? → datif" names a question, not a clause opener (run 5 of 2026-11-20)
                missing = [w for w in tokens(label) if w in SUBORDINATORS - QUESTION_WORDS and w not in shown]
                if missing:
                    errors.append(f"scene {scene_id}: the label \"{label}\" names {', '.join(missing)} but no sentence of the "
                                  f"scene has it: add a SENTENCE with {missing[0]} (the example the narration gives), or "
                                  f"name only what is shown")
        for e in sentences:            # the French meaning under every sentence (shown on its own, agent010)
            if len(e.initial_state.get("words") or []) >= 3 and not str(e.initial_state.get("translation") or "").strip():
                errors.append(f"scene {scene_id}: {e.id} has no \"translation\": every German sentence carries its "
                              f"French meaning, in natural French (the meaning meant, for a wrong one)")
        for _, _, quote in foreign_quotes(narrations.get(scene_id), "de", shown):
            said = tokens(quote)
            # the words of each sentence read as the narration's (run 6 of 2026-11-20: "gehen," kept its comma)
            held = [list(tokens(" ".join(str(x.get("text") or "") for x in e.initial_state.get("words") or []))) for e in sentences]
            if len(said) >= 3 and not any(all(said.count(w) <= have.count(w) for w in said) for have in held):
                errors.append(f"scene {scene_id}: the narration says « {quote} » but no SENTENCE has all its words: "
                              f"show the whole sentence as it is said (every word, the main clause too), then move it")
    first = briefs.get(order[0]) if order else None
    if pair and first is not None:          # an episode of the programme: its pair, word for word, in the hook
        def said(e, order):         # the sentence as read in that order
            words = e.initial_state.get("words") or []
            return tokens(" ".join(str(words[i].get("text") or "") for i in order if isinstance(i, int) and 0 <= i < len(words)))
        held = [said(e, o) for e in first.entities if e.type == ComponentType.SENTENCE for _, o, _ in sentence_orders(first, e)]
        for name, sentence in (("wrong", pair[0]), ("right", pair[1])):
            if tokens(sentence) not in held:
                errors.append(f"scene {order[0]}: the episode's {name} sentence « {sentence} » is not shown word for word: "
                              f"a SENTENCE with exactly its words, in that order (at its start or after its move)")
    for (before, after), ids in moves.items():
        if len(set(ids)) > 1:
            errors.append(f"scenes {sorted(set(ids))}: the same move « {' '.join(before)} » -> « {' '.join(after)} » in {len(set(ids))} "
                          f"scenes: the viewer sees one example all along; give each scene its own (the sentence its "
                          f"narration says: with dass, with wenn, the clause in front...)")
    return errors


def zoom_problems(order, briefs, narrations, durations):
    """Going inside a thing is shown by the camera: a scene whose narration goes inside one ("à
    l'intérieur de la puce") follows a scene ending on zoom_in (or zooms itself, cued on those words);
    a zoom_in ends its scene; a zoom_out opens one. Components that zoom by themselves (TUNNEL, an
    FPGA_GRID's "zoom") count."""
    errors, zoomed_before = [], False
    for scene_id in order:
        brief = briefs.get(scene_id)
        if brief is None:
            continue
        zooms = [a for a in brief.actions if isinstance(a, dict) and a.get("action") in ("zoom_in", "zoom_out")]
        own = any(e.type in (ComponentType.TUNNEL, ComponentType.CHIP_ZOOM) for e in brief.entities) or any(
            isinstance(a, dict) and isinstance(a.get("state"), dict) and "zoom" in a["state"] for a in brief.actions)
        zoom_in = [a for a in zooms if a["action"] == "zoom_in"]
        text = str(narrations.get(scene_id) or "")
        words = next((m for m in INSIDE_WORDS.finditer(text) if not FIGURATIVE_INSIDE.match(text, m.end())), None)
        if words and not (zoomed_before or zoom_in or own):
            errors.append(f"scene {scene_id}: the narration goes inside something (\"{words.group(0).strip()}\"): the camera "
                          f"shows it: end the scene before with zoom_in on that thing (cued on its last words) and draw "
                          f"its inside here, or zoom_in here on those words and draw the inside in the next scene")
        duration = float(durations.get(scene_id) or 0)
        for a in zoom_in:
            if isinstance(a.get("at"), (int, float)) and duration and a["at"] + ZOOM_SEC < duration - ZOOM_LAST_SEC:
                errors.append(f"scene {scene_id}: zoom_in on {a.get('target')} at {a['at']} s leaves "
                              f"{duration - a['at'] - ZOOM_SEC:.0f} s of an empty screen: it ends the scene, cue it on its "
                              f"last words and show the inside in the next scene")
        for a in zooms:
            if a["action"] == "zoom_out" and isinstance(a.get("at"), (int, float)) and a["at"] > 1.5:
                errors.append(f"scene {scene_id}: zoom_out opens a scene (at 0): the view starts on "
                              f"{a.get('target')} and pulls back to the whole")
        zoomed_before = bool(zoom_in)
    return errors


def still_scenes(order, briefs, layouts, durations):
    """Scenes where nothing happens but things appearing and being highlighted: icons named one after
    the other, the idea never shown at work. A hook over a film, or a scene writing a formula or
    tracing a graph, is not still."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        if brief is None or not brief.entities or float(durations.get(scene_id) or 0) < STILL_MIN_SEC:
            continue
        if (scene_id == order[0] and (layouts.get(scene_id) or {}).get("footage")) \
                or any(e.type in DRAWN_IN for e in brief.entities) or any(a.get("action") in CHANGES for a in brief.actions):
            continue
        errors.append(f"scene {scene_id}: nothing happens on screen but things appearing and being highlighted: show the "
                      f"narration's idea at work (move what it moves in or out, set_state / set_value what changes, "
                      f"start_flow what flows), cued on the words that say it")
    return errors


def still_gaps(order, briefs, layouts, durations, narrations):
    """Scenes with more than quality.STILL_SEC with nothing new on screen, measured as the render gate measures them
    (quality.longest_still) on the times the cues will get (time_to_cues): before the voice exists, from where the
    words fall in the narration. The message says where: the moments and the words said meanwhile, since the LLM
    places its actions on words, never on seconds (the Riemann run of 2026-12-07: the QA's "nothing new for 10.9 s"
    came back 3 times without saying where, and was never corrected; this agent did not check the gap at all). A
    hook over a film moves on its own."""
    errors = []
    for scene_id in order:
        brief, duration = briefs.get(scene_id), float(durations.get(scene_id) or 0)
        if brief is None or duration <= STILL_SEC:
            continue
        if scene_id == order[0] and (layouts.get(scene_id) or {}).get("footage"):
            continue
        data, narration = brief.model_dump(mode="json"), str(narrations.get(scene_id) or "")
        time_to_cues(data, narration, duration)
        start, end = longest_still(moving_times(data, [float(a["at"]) for a in data.get("actions") or []
                                                       if isinstance(a.get("at"), (int, float))], duration), duration)
        if end - start > STILL_SEC:
            length = max(len(narration), 1)
            spoken = [(duration * m.start() / length, m.group()) for m in re.finditer(r"\S+", narration)]
            errors.append(still_message(scene_id, start, end, words_between(spoken, start, end)))
    return errors


FREQUENCY = re.compile(r"(\d+(?:[.,]\d+)?)\s*([kmg])?(hz)?", re.IGNORECASE)
PREFIX = {"": 1, "k": 1e3, "m": 1e6, "g": 1e9}


def clock_frequencies(signals):
    """{name: Hz} of the clock signals of a TIMING_DIAGRAM whose name gives a frequency ("CLK 400 MHz", "CLK1G").
    A bare number ("CLK400") beside a prefixed one ("CLK1G") is read in MHz, the unit of a processor's clock."""
    found = {}
    for signal in signals:
        if not isinstance(signal, dict) or "clock" not in signal:
            continue
        match = FREQUENCY.search(str(signal.get("name") or ""))
        if match:
            found[str(signal["name"])] = (float(match.group(1).replace(",", ".")), (match.group(2) or "").lower(),
                                          bool(match.group(3)))
    prefixed = any(prefix for _, prefix, _ in found.values())
    return {name: value * PREFIX[prefix or ("m" if prefixed and not hz else "")]
            for name, (value, prefix, hz) in found.items()}


def clock_periods(order, briefs):
    """A faster clock drawn with a longer period (a TIMING_DIAGRAM's "clock" is the period in steps). The
    microprocessor run of 2026-12-07: CLK400 with a period of 2 steps and CLK1G with 4, the 400 MHz clock drawn
    faster than the 1 GHz one; the QA caught it three times, and nothing here told the LLM how to put it right."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        for entity in (brief.model_dump(mode="json")["entities"] if brief else []):
            if entity.get("type") != "TIMING_DIAGRAM":
                continue
            signals = (entity.get("initial_state") or {}).get("signals") or []
            periods = {str(s["name"]): s["clock"] for s in signals if isinstance(s, dict) and "clock" in s}
            hertz = sorted(clock_frequencies(signals).items(), key=lambda kv: kv[1])
            for (slow, f_slow), (fast, f_fast) in zip(hertz, hertz[1:]):
                if f_fast > f_slow and periods[fast] >= periods[slow]:
                    errors.append(f"scene {scene_id}: {entity['id']}: {fast} is the faster clock but its period is "
                                  f"{periods[fast]} steps, against {periods[slow]} for {slow} (\"clock\" is the "
                                  f"period in steps: the faster the clock, the fewer steps): give {fast} the shorter "
                                  f"period, in the ratio of their frequencies as far as the steps allow")
    return errors


def scene_footage(scene_id, order, layout):
    """The storyboard scene's "footage" field: the hook's, when its query is valid."""
    wanted = (layout or {}).get("footage")
    if scene_id != order[0] or query_problem(wanted):
        return {}
    return {"footage": {"query": clean_query(wanted["query"])}}


def panel_titles(layout, template):
    """The comparison's two panel titles, when the LLM gave them (short text, kept as is)."""
    titles = (layout or {}).get("panel_titles")
    if template not in PANEL_TEMPLATES or not isinstance(titles, list) or len(titles) != 2:
        return {}
    return {"panel_titles": [str(t)[:40] for t in titles]}


def log_layouts(report, problems_after_retries):
    """What was allowed, proposed by the LLM, and finally kept, and why anything was forced (stderr)."""
    say = lambda line: print(f"--- {AGENT}: {line}", file=sys.stderr, flush=True)
    say("layout templates allowed by the script: " + "; ".join(f"{i}: {'/'.join(t)}" for i, t in report["allowed"].items()))
    say("layout templates proposed by the LLM:   " + ", ".join(f"{i}: {t}" for i, t in report["proposed"].items()))
    say("layout templates kept:                  " + ", ".join(f"{i}: {t}" for i, t in report["final"].items()))
    if problems_after_retries:
        say(f"still wrong after {MAX_ATTEMPTS} attempts, forced: " + "; ".join(problems_after_retries))
    for line in report["forced"]:
        say(f"forced: {line}")
    for line in report["problems_left"]:
        say(f"layout variety not reached (not forced): {line}")


def sanitize(raw_scenes):
    """Small fixes before validation: scene_id as a string, and clear_previous=true on every text
    overlay that does not say otherwise (the schema default, written out explicitly)."""
    for scene in raw_scenes:
        if isinstance(scene, dict):
            if "scene_id" in scene:
                scene["scene_id"] = str(scene["scene_id"])
            if isinstance(scene.get("text_overlay"), dict):
                scene["text_overlay"].setdefault("clear_previous", True)
    return raw_scenes


SHARED_OFFSETS = ((0, -1.6), (0, 1.6), (-2.3, 0), (2.3, 0), (0, -3.2), (-2.3, -1.6), (2.3, -1.6), (-2.3, 1.6), (2.3, 1.6))
PLACE_X, PLACE_Y = (-6.6, 6.6), (-3.4, 2.8)


# Units with their prefix, as on a schematic: "1 000 Ω" -> "1 kΩ", "0,01 A" -> "10 mA" (the ohmmeter
# video of 2026-11-05 wrote "R1 = 1 000 Ω" everywhere).
BIG_OHMS = re.compile(r"(?<![\w.,])(\d{1,3}(?:[   ]\d{3})+|\d{4,})(?:[.,](\d+))?\s*Ω")
TEX_OHMS = re.compile(r"(?<![\w.,])(\d{1,3}(?:\\,\d{3})+|\d{4,})\s*(?:\\,|\\ |~)?\s*\\Omega")
SMALL_AMPS = re.compile(r"(?<![\w.,])0[.,](\d+)\s*A(?![\w])")


def prefixed(value, unit):
    """A value in its unit with the prefix a technician writes: 1000 Ω -> "1 kΩ", 0.01 A -> "10 mA"."""
    for factor, prefix in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ")):
        if value >= factor:
            return f"{float(f'{value / factor:.3g}'):g}".replace(".", ",") + f" {prefix}{unit}"
    return f"{value:g} {unit}"


def si_prefixes(raw_scenes):
    """Every text of the scenes with its units prefixed (see BIG_OHMS); numbers given as values untouched.
    Returns how many were rewritten, for the log."""
    count = 0

    def ohms(m):
        return prefixed(float(re.sub(r"\D", "", m.group(1)) + "." + (m.group(2) or "0")), "Ω")

    def tex_ohms(m):
        text = prefixed(float(re.sub(r"\D", "", m.group(1))), "Ω")
        number, unit = text.split(" ")
        return number + r"\,\text{" + unit[:-1] + r"}\Omega" if unit[:-1] else number + r"\,\Omega"

    def amps(m):
        return prefixed(float("0." + m.group(1)), "A")

    def walk(node):
        nonlocal count
        if isinstance(node, dict):        # a cue is the narration's words: left as said
            return {k: v if k == "cue" else walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, str):
            text = SMALL_AMPS.sub(amps, BIG_OHMS.sub(ohms, TEX_OHMS.sub(tex_ohms, node)))
            count += text != node
            return text
        return node
    for i, scene in enumerate(raw_scenes):
        if isinstance(scene, dict):
            raw_scenes[i] = walk(scene)
    return count


def power_opamps(raw_scenes):
    """Every AOP powered as its circuit needs, by the program (the AOP course of 2026-11-09: the LLM wired
    no supply to 5 AOPs out of 6, and an inverter on 0 / +12 V announced -2,5 V, three retries in vain):
    a "+12 V" symbol on a vcc pin wired to nothing; its gnd pin on a "-12 V" symbol when the output may go
    negative (its + input to 0 V: an inverter, a summer; or a negative measure of it). In place; returns
    what was added, for the log."""
    added = []
    for scene in raw_scenes:
        if not isinstance(scene, dict):
            continue
        brief = scene.get("visual_brief") if isinstance(scene.get("visual_brief"), dict) else scene
        entities, wires = brief.get("entities") or [], brief.setdefault("connections", [])
        kinds = {e.get("id"): e.get("type") for e in entities if isinstance(e, dict)}
        for amp in [e for e in entities if isinstance(e, dict) and e.get("type") == "OPAMP"]:
            a = amp.get("id")
            def ends(port):
                return [(c["target_id"], c.get("target_port")) if c.get("source_id") == a and c.get("source_port") == port
                        else (c["source_id"], c.get("source_port")) for c in wires if isinstance(c, dict)
                        and ((c.get("source_id") == a and c.get("source_port") == port) or (c.get("target_id") == a and c.get("target_port") == port))]
            grounds = ("CHASSIS_MASS", "EARTH_GROUND")
            plus_grounded = any(kinds.get(i) in grounds for i, _ in ends("in_plus"))
            negative = any(a_.get("action") == "measure" and str(a_.get("target_pin_a", "")).startswith(f"{a}.out")
                           and isinstance(a_.get("value"), (int, float)) and a_["value"] < 0 for a_ in brief.get("actions") or [])
            if not ends("vcc"):
                rail = f"{a}_vcc"
                entities.append({"id": rail, "type": "SUPPLY_RAIL", "position": amp.get("position", [0, 0, 0]),
                                 "initial_state": {"label": "+12 V"}})
                wires.append({"source_id": rail, "source_port": "terminal", "target_id": a, "target_port": "vcc"})
                added.append(f"scene {scene.get('scene_id')}: +12 V on {a}")
            gnd = ends("gnd")
            if (plus_grounded or negative) and all(kinds.get(i) in grounds for i, _ in gnd):
                wires[:] = [c for c in wires if not (isinstance(c, dict) and ((c.get("source_id") == a and c.get("source_port") == "gnd")
                                                                             or (c.get("target_id") == a and c.get("target_port") == "gnd")))]
                rail = f"{a}_vee"
                entities.append({"id": rail, "type": "SUPPLY_RAIL", "position": amp.get("position", [0, 0, 0]),
                                 "initial_state": {"label": "−12 V"}})
                wires.append({"source_id": rail, "source_port": "terminal", "target_id": a, "target_port": "gnd"})
                added.append(f"scene {scene.get('scene_id')}: -12 V on {a}")
    return added


def spread_shared_places(raw_scenes):
    """Two entities given the same named place ("RIGHT"): the second is put beside it, in numbers (below,
    above, left, right...), not sent back; a schematic of a dozen parts has more than the 9 places. The
    page's measures then check nothing overlaps. Returns what was moved, for the log."""
    moved = []
    for scene in raw_scenes:
        if not isinstance(scene, dict):
            continue
        taken = set()
        entities = [e for e in scene.get("entities") or [] if isinstance(e, dict)]
        for e in entities:
            if e.get("type") != "CURVE_PLOT" and not (isinstance(e.get("initial_state"), dict) and "anchor" in e["initial_state"]) \
                    and isinstance(e.get("position"), list):
                taken.add(tuple(round(float(v), 1) for v in e["position"][:2] if isinstance(v, (int, float))))
        named = set()
        for e in entities:
            place = e.get("position")
            if e.get("type") == "CURVE_PLOT" or not isinstance(place, str) or place not in SEMANTIC_POSITIONS:
                continue
            if place not in named:
                named.add(place)
                taken.add(tuple(round(v, 1) for v in scene_point(place)))
                continue
            x0, y0 = scene_point(place)
            for dx, dy in SHARED_OFFSETS:
                x = min(max(x0 + dx, PLACE_X[0]), PLACE_X[1])
                y = min(max(y0 + dy, PLACE_Y[0]), PLACE_Y[1])
                if (round(x, 1), round(y, 1)) not in taken:
                    e["position"] = [round(x, 2), round(y, 2), 0]
                    taken.add((round(x, 1), round(y, 1)))
                    moved.append(f"scene {scene.get('scene_id')}: {e.get('id')} beside {place}")
                    break
    return moved


CIRCUIT_KEPT = {"RESISTOR", "POTENTIOMETER", "THERMISTOR", "OPAMP", "MOSFET", "BJT", "DIODE", "CAPACITOR", "INDUCTOR",
                "ZENER_DIODE", "PHOTODIODE", "LDR", "FUSE", "CRYSTAL", "MOTOR", "BUZZER", "SPEAKER", "LED", "HEATER", "BATTERY", "LAMP",
                "NE555", "D_FLIPFLOP", "FUNCTION_GENERATOR", "OSCILLOSCOPE",
                "SWITCH", "AMMETER"}
RAIL_KINDS = {"SUPPLY_RAIL", "CHASSIS_MASS", "EARTH_GROUND"}
CARRY_SHARE = 0.6         # a scene going on with the last circuit has this share of its parts at least (not a preview then a step)


def carry_circuit(raw_scenes):
    """A circuit built step by step keeps what is built: a schematic scene sharing most of the last one's
    parts (CARRY_SHARE, and two at least) goes on with the same circuit, and every part, ground / supply symbol and wire of that
    one it left out is put back, already there (the bench of 2026-11-05 lost its hysteresis and gate
    resistors from one step to the next). Returns what was put back, for the log."""
    restored, last = [], None
    for scene in raw_scenes:
        if not isinstance(scene, dict):
            continue
        entities = [e for e in scene.get("entities") or [] if isinstance(e, dict)]
        parts = {e.get("id"): e for e in entities if e.get("type") in CIRCUIT_KEPT}
        shared = set(parts) & set(last["parts"]) if last is not None else set()
        if last is not None and len(shared) >= max(2, CARRY_SHARE * len(last["parts"])):    # the same circuit going on
            ids = {e.get("id") for e in entities}
            # a part renamed ("r_gate" then "resistor_gate_1"): the same type and label is the same part
            same = lambda e: (e.get("type"), re.sub(r"\s+", " ", str((e.get("initial_state") or {}).get("label") or "")).strip().lower())
            here = {same(e) for e in parts.values()}
            missing = [i for i in last["parts"] if i not in ids and (same(last["entities"][i]) not in here or not same(last["entities"][i])[1])]
            needed = set(missing)
            for c in last["connections"]:                 # the rails of what comes back, if not already there
                for a, b in ((c.get("source_id"), c.get("target_id")), (c.get("target_id"), c.get("source_id"))):
                    if a in needed and last["entities"].get(b, {}).get("type") in RAIL_KINDS and b not in ids:
                        needed.add(b)
            for i in needed:
                copy = json.loads(json.dumps(last["entities"][i]))
                scene.setdefault("entities", []).append(copy)
                ids.add(i)
            have = {(c.get("source_id"), c.get("source_port"), c.get("target_id"), c.get("target_port"))
                    for c in scene.get("connections") or [] if isinstance(c, dict)}
            for c in last["connections"]:
                key = (c.get("source_id"), c.get("source_port"), c.get("target_id"), c.get("target_port"))
                if key not in have and c.get("source_id") in ids and c.get("target_id") in ids \
                        and (c.get("source_id") in needed or c.get("target_id") in needed):
                    scene.setdefault("connections", []).append(json.loads(json.dumps(c)))
            if missing:
                restored.append(f"scene {scene.get('scene_id')}: {missing}")
            parts = {e.get("id"): e for e in scene.get("entities") or [] if isinstance(e, dict) and e.get("type") in CIRCUIT_KEPT}
        if len(parts) >= SCHEMATIC_MIN:
            last = {"parts": list(parts), "entities": {e.get("id"): e for e in scene.get("entities") or [] if isinstance(e, dict)},
                    "connections": [c for c in scene.get("connections") or [] if isinstance(c, dict)]}
    return restored


def parse_storyboard(text, durations, narrations):
    """LLM answer -> ({scene_id: SceneVisualBrief}, {scene_id: {"layout_template", "panel_titles"}}).
    The layout fields belong to the storyboard scene, not to the brief (whose schema forbids extra
    fields): they are taken out first. Raises ValueError with every problem found in the briefs."""
    answer = parse_llm_json(text)
    raw_scenes = answer.get("scenes") if isinstance(answer, dict) else answer
    if not isinstance(raw_scenes, list):
        raise ValueError('the answer must be {"scenes": [...]}')
    layouts = {str(scene.get("scene_id")): {"layout_template": scene.pop("layout_template", None),
                                            "panel_titles": scene.pop("panel_titles", None),
                                            "footage": scene.pop("footage", None)}
               for scene in raw_scenes if isinstance(scene, dict)}
    for scene in raw_scenes:               # the script's own keys copied into the brief (its length, its text): three answers were refused for them
        for key in ("duration_sec", "narration_text", "show", "film") if isinstance(scene, dict) else ():
            scene.pop(key, None)
    kept = carry_circuit(raw_scenes)
    if kept:
        print(f"--- {AGENT}: put back what the circuit had: " + "; ".join(kept), file=sys.stderr, flush=True)
    powered = power_opamps(raw_scenes)
    if powered:
        print(f"--- {AGENT}: AOPs powered: " + "; ".join(powered), file=sys.stderr, flush=True)
    if si_prefixes(raw_scenes):
        print(f"--- {AGENT}: units written with their prefix (1 kΩ, 10 mA)", file=sys.stderr, flush=True)
    moved = spread_shared_places(raw_scenes)
    if moved:
        print(f"--- {AGENT}: put beside a taken place: " + "; ".join(moved), file=sys.stderr, flush=True)
    try:
        briefs = BRIEFS.validate_python(sanitize(raw_scenes))
    except ValidationError as exc:
        raise ValueError(str(exc)) from exc
    errors = validate_storyboard_topology(briefs, durations)
    missing = sorted(set(durations) - {brief.scene_id for brief in briefs})
    if missing:
        errors.append(f"missing a brief for scene_id {missing}")
    if errors:
        raise ValueError("\n".join(errors))
    return {brief.scene_id: brief for brief in briefs}, layouts


def announce(scenes_for_prompt, plan):
    """Give each scene the words the plan (shown after the hook) announced it by: "announced", what
    the viewer expects of it (the prompt asks for its title to say it and what it names drawn)."""
    announced = {str(p.get("scene_id")): p.get("text") for p in (plan or {}).get("parts") or [] if isinstance(p, dict)}
    for scene in scenes_for_prompt:
        if announced.get(scene["scene_id"]):
            scene["announced"] = announced[scene["scene_id"]]


def ask_the_question(storyboard, question):
    """The video's question (agent003, everyday words: "La monnaie, ce n'est que des pièces et des
    billets ?") becomes the hook's title, so the viewer knows from the first second what the video
    answers; the title the LLM wrote is kept as the subtitle when there is none."""
    if not question or not storyboard.get("scenes"):
        return
    brief = storyboard["scenes"][0]["visual_brief"]
    overlay = brief["text_overlay"] = brief.get("text_overlay") or {"clear_previous": True}      # None when the scene was given no title
    if overlay.get("title") and overlay["title"] != question and not overlay.get("subtitle"):
        overlay["subtitle"] = overlay["title"]
    overlay["title"] = question


def qa_feedback_section():
    """The prompt section with the QA's corrections, from LBREEZE_QA_FEEDBACK (app/qa_feedback.py; the
    only channel: this agent never reads qa.json). Returns (section, summary for the logs); ("", None)
    when the variable is missing, not valid JSON, or empty."""
    return feedback_section(AGENT, "storyboard")


# What the user does not want to see (settings.json "banned_visuals": {"all": [...], "<channel>": [...]}, component
# types such as "WATER_TANK" or Lucide icon names such as "cylinder"): never offered to the LLM, sent back if used.
# The water cycle of 2026-11-21 drew a puddle as a WATER_TANK (a tank with its water level), and the user disliked it.
def banned_visuals(settings, channel_id):
    table = (settings or {}).get("banned_visuals") or {}
    return frozenset(str(v).strip() for v in list(table.get("all") or []) + list(table.get(channel_id) or []) if str(v).strip())


def banned_problems(order, briefs, banned):
    """A banned component type, or an OBJECT with a banned icon, in a scene: sent back with what to do instead."""
    errors = []
    for scene_id in order:
        brief = briefs.get(scene_id)
        for e in brief.entities if brief else []:
            icon = str((e.initial_state or {}).get("icon") or "")
            if e.type.value in banned or (e.type == ComponentType.OBJECT and icon in banned):
                what = e.type.value if e.type.value in banned else f'the icon "{icon}"'
                errors.append(f"scene {scene_id}: {e.id} uses {what}, which the user does not want on this channel: show "
                              f"the thing another way (another icon, a formula, a label, a graph)")
    return errors


def components_text(banned=frozenset()):
    return "\n".join(line for line in COMPONENTS_FOR_PROMPT.split("\n")
                     if not any(line.startswith(f"  * {name}:") for name in banned))


def never_shown(banned):
    """The rules above name some of them as examples (WATER_TANK for an analogy): offered there, then sent back (audit of 2026-12-28)."""
    return f"\n\nNEVER USE, even where a rule above names it as an example (not for this channel): {', '.join(sorted(banned))}. Show the thing another way." if banned else ""


# Story mode (script "format": "story", 2026-12-05): act 1 tells the history, scene by scene, on ONE TIMELINE
# that fills up (the same events in every scene of act 1, set_state step n), the people and objects of each
# step around it; act 2 explains with the usual pieces.
STORY_NOTE = """

STORY MODE: this video first tells the history leading to the subject, then explains it. The chronology:
{events}
- In every scene of act 1 (the scenes that tell a step of this chronology), draw a TIMELINE with EXACTLY these
  events (same dates, same labels, same order) and set_state {{"step": n}} so that the steps told so far are in,
  and {{"focus": i}} on the step this scene tells. Next to it, ONE visual of what that step found (a formula,
  a curve, an object, a real photo when one is ready), never a second timeline.
- In act 2 (the explanation), no timeline: the usual pieces, as for any other video; the last scene may show
  the full TIMELINE again to tie the story to the explanation."""

# A drawn channel (theme chalk): the rule above put a TIMELINE in all 6 scenes of act 1 of the chalk trial 3 of
# 2026-12-07 (a timeline and a formula, the pieces dropped: a piece fills its scene alone there). The dates are said;
# what each step found is the picture, chosen by the script ("show").
DRAWN_STORY_NOTE = """

STORY MODE: this video first tells the history leading to the subject, then explains it. The chronology:
{events}
- The dates and names are SAID: the picture of a step is what that step found, the scene's "show" (the count of the
  primes, the zeros on their line, the series...), never a timeline beside it.
- A TIMELINE with these events (same dates, same labels, same order) only where the script's "show" asks for it:
  2 scenes at most in the whole video."""


# The story told by phases (app/story_contract.py): its dates are over every scene, drawn by agent010 from the script
# (story_contract.story_strip), so the whole picture is left to what each event found (the user's simulation, the model
# since 2026-12-15).
STORY_PHASES_NOTE = """

STORY MODE: this video tells where the subject comes from, explains it, then says what came of it. The program itself draws
the story's dates along the top of every scene, at the right moment: NEVER draw a TIMELINE. The event of each scene:
{steps}
- Each of these scenes shows WHAT THAT EVENT FOUND, worked out on the example the narration gives (a grid, a bar going to its
  value, a table, a curve, a formula with its numbers): one large drawing in the middle, there from the first words of the
  scene and filled in as the voice goes on. Never a CARD_SCENE alone, never an empty screen while a date is said.
- Never show an event, its date or its result in a scene before the one that tells it.
- The last scene draws the whole story in one picture: SUMMARY_FLOW, its sentence being what the video says in the end.
{photos}"""

# Photo, 3D or drawing (the user's question, 2026-12-15): the photo proves THIS one existed, the 3D shows how such a thing is
# made, the drawing shows what it does.
PICTURE_RULE = """
PHOTO, 3D OR DRAWING, for a concrete thing:
- it moves, changes or is measured in this scene -> its animated piece (a circuit, a ray diagram, a curve), never a still picture;
- else its shape matters: seen from several sides, its legs, its inside -> PART_3D, when its list has it;
- else it is ONE precise person, device or place the narration names (Hilbert, the Intel 4004) -> its real photo, when it is ready;
- else -> an OBJECT with an icon. Never the same thing in two of these ways in one scene."""

PHOTOS_NOTE = """- REAL PHOTOS ready, checked by a person: {photos}. In the scene that tells what one of them is or did, an
  OBJECT {{"icon": "user" (a person) or "cpu" (a device), "label": "<the name>", "illustration": {{"source": "commons", "query": "<the name as written here>"}}}}
  alone in a scene of its own while the voice says who or what it is (the example comes in the NEXT scene, never beside it). Only
  when the script chose it, or when no "show" is given.
  Nothing else has a photo: never a portrait, nor a "user" icon in place of one, for another name."""
NO_PHOTOS_NOTE = '- No photo of the people of this story is ready: no portrait, nor a "user" icon in place of one.'


def story_people(script):
    """The people of the story's chronology, by full name: a family name alone finds namesakes on Commons (2026-12-10)."""
    names = []
    for event in script.get("timeline") or []:
        for name in re.split(r"\s*(?:,|;|/|&|\bet\b|\band\b)\s*", str((event or {}).get("who") or "")):
            name = " ".join(name.split())
            if 2 <= len(name.split()) <= 5 and name[0].isupper() and name not in names:
                names.append(name)
    return names


def story_photos(script):
    """(the people with a photo a person approved, those still waiting for one: listed by `commons.py pending`)."""
    from app.render import commons
    ready, waiting = [], []
    for name in story_people(script):
        try:
            (ready if commons.photos_for(name) else waiting).append(name)
        except Exception as exc:              # noqa: BLE001 - offline, Commons down: the story goes on without it
            print(f"--- {AGENT}: photo of {name} not available: {str(exc)[:120]}", file=sys.stderr, flush=True)
    if waiting:
        print(f"--- {AGENT}: no approved photo yet for {', '.join(waiting)}: python app/render/commons.py search \"<name>\", "
              "then approve", file=sys.stderr, flush=True)
    return ready, waiting


def named_photos(script):
    """The approved photos (people, devices) whose every word is said in the script: "TO-92 transistor", "Intel 4004"."""
    from app.render import commons
    said = " ".join(str(scene.get("narration_text") or "") for scene in (script or {}).get("scenes") or [])
    words = set(re.findall(r"[\w-]+", said.casefold()))
    return [name for name, titles in commons.load_index()["approved"].items() if titles and set(name.casefold().split()) <= words]


def story_problems(order, briefs, photos):
    """What a story by phases must not draw: a TIMELINE (the program's dates are already there), a photo nobody approved."""
    known, problems = {p.casefold() for p in photos}, []
    for scene_id in order:
        for entity in briefs[scene_id].entities:
            picture = entity.initial_state.get("illustration") or {}
            if entity.type == ComponentType.TIMELINE:
                problems.append(f'scene {scene_id}: "{entity.id}" is a TIMELINE: the program already draws the story\'s dates over '
                                "every scene; draw what the event found instead, large")
            elif picture.get("source") == "commons" and " ".join(str(picture.get("query")).split()).casefold() not in known:
                problems.append(f'scene {scene_id}: "{entity.id}" asks for a photo of {picture.get("query")!r}, which is not among '
                                f'the photos ready ({", ".join(photos) or "none"}): take it out')
    return problems


COMPUTED_NOTE = """

WORKED EXAMPLES, already calculated by a program: {computed}
In the scene that tells one ("scene_ids", else the one whose narration gives its result), draw THAT example with EXACTLY these
values ("data": its steps, its table or its points; "show": the line to write), never figures of your own.
The piece made for each: sieve -> PRIME_SIEVE (the same n, when it is a multiple of 10 up to 100); basel_sum -> CONVERGENCE
"series": "basel", "table": true; prime_count -> PRIME_STAIRS (the same x, when it is 1000 at most: it draws the curves behind
the three numbers, never a BAR_CHART of them); euler_product -> CONVERGENCE "series": "euler"; zeta_zeros -> ZETA_LINE (with "more", up to 6 zeros in all, when the narration says
that it goes on for all the zeros); compound_interest, purchasing_power,
percentage_chain -> CONVERGENCE with your "steps" taken from "data" when there is a value aimed at, else BAR_CHART. That piece is
the largest thing of its scene, set_state {{"step": n}} on the words that say each value, with no table nor formula beside it
repeating the same figures."""


def computed_section(script):
    """The storyboard rules for the script's worked examples; "" without any."""
    computed = [{"scene_ids": c.get("scene_ids") or [], "example": c["compute_id"], "inputs": c["inputs"],
                 "show": c["result"]["show"], "data": c["result"]["data"]} for c in script.get("computed") or []]
    return COMPUTED_NOTE.format(computed=json.dumps(computed, ensure_ascii=False)) if computed else ""


def script_is_story(script):
    return isinstance(script, dict) and script.get("format") == "story"


def story_section(script, photos=(), drawn=False):
    """The storyboard rules of a story: the chronology's events (date and short label) to draw or, for a story told by
    phases, the event each scene tells and the people whose photo is ready; on a drawn channel the timeline is not
    the picture of every step (DRAWN_STORY_NOTE)."""
    def short(text, size=36):
        text = " ".join(str(text or "").split())
        return text if len(text) <= size else text[:size].rsplit(" ", 1)[0]
    def events_of(timeline):
        events = [{"date": short(e.get("when"), 20), "label": short(e.get("label") or e.get("event"))}
                  for e in (timeline or []) if isinstance(e, dict)]
        return events[:story_contract.TIMELINE_PIECE_MAX]
    if story_contract.is_contract(script):
        strips = story_contract.story_strip(script)
        steps = "\n".join(f'  scene {scene_id}: ' + "; ".join(f'{strip["events"][i]["date"]}, {strip["events"][i]["label"]}' for i in strip["new"])
                          for scene_id, strip in strips.items() if strip["new"])
        return STORY_PHASES_NOTE.format(steps=steps, photos=PHOTOS_NOTE.format(photos=", ".join(photos)) if photos else NO_PHOTOS_NOTE)
    events = events_of(script.get("timeline"))
    return (DRAWN_STORY_NOTE if drawn else STORY_NOTE).format(events=json.dumps(events, ensure_ascii=False))


def narration_mark(narration, duration):
    """What a storyboard scene was drawn for: its words and its length (time_to_cues times its actions on both)."""
    return hashlib.sha1(json.dumps([str(narration or ""), duration], ensure_ascii=False).encode(), usedforsecurity=False).hexdigest()[:16]


def kept_scenes(previous, scenes_for_prompt):
    """A revision redoes only what the QA named (user request 2026-12-07: the Riemann run went from 12 blocking issues
    to 2, then 21, each revision drawing all ten scenes again). Kept: the previous storyboard's scenes the QA did not
    name, drawn for the same words and length (agent003 may have rewritten others) and still valid.
    Returns {scene_id: previous storyboard scene}; {} to redo everything."""
    targets = targeted_scenes()
    scenes = {str(s.get("scene_id")): s for s in (previous or {}).get("scenes") or [] if isinstance(s, dict)}
    if targets is None or not scenes:
        return {}
    kept = {}
    for scene in scenes_for_prompt:
        old = scenes.get(scene["scene_id"])
        if scene["scene_id"] in targets or not old \
                or old.get("narration_mark") != narration_mark(scene["narration_text"], scene["duration_sec"]):
            continue
        try:
            SceneVisualBrief.model_validate(old["visual_brief"])
        except (ValidationError, KeyError, TypeError):
            continue
        kept[scene["scene_id"]] = old
    if len(kept) == len(scenes_for_prompt) < len(scenes):      # the refused scene was left out, nothing else changed: the last one alone is asked again
        kept.popitem()
    return kept if len(kept) < len(scenes_for_prompt) else {}


def scenes_named(problems, order):
    """The scenes a list of problems names ("scene 4: …", "scenes 3 and 4 …"), or None when one problem names none
    of them: the next attempt then redraws every scene."""
    named = set()
    for problem in problems:
        found = {i for i in re.findall(r"\bscenes?\s+((?:[\w]+(?:\s*(?:,|and|et)\s*)?)+)", problem)
                 for i in re.split(r"\s*(?:,|and|et)\s*", i) if i in order}
        if not found:
            return None
        named |= found
    return named


def redrawable(problems, order, kept):
    """The problems an answer can solve: not those of scenes a revision keeps as they are. On 2026-12-23 each revision was asked three times, the
    last by the dearest model, for a scene nobody redrew (1.00 $ of a run's 1.54 $)."""
    return [p for p in problems if (named := scenes_named([p], order)) is None or named - set(kept)]


def ask_for_storyboard(scenes_for_prompt, qa_section="", measure=None, footage_expected=False, channel_domain=None, pair=None,
                       banned=frozenset(), kept=None, drawn=False):
    # the real parts (Fritzing, CC BY-SA) only on the electronics channel: hidden elsewhere, sent back if used
    hidden = banned | ({"REAL_PART"} if channel_domain != "electronics" else frozenset())
    """Call the LLM until its answer is right. Two kinds of problems, both sent back for a retry
    (MAX_ATTEMPTS calls in all):
      - blocking: the JSON, the schema, the topology (unknown ids, ports, actions, times...): an
        answer with any is never used;
      - advisory: coherence with the narration (coherence_problems), the layout templates
        (layout_problems) and, given `measure` (run: app/render/layout_check.py), what the
        renderer's page would still find overlapping or out of the frame: an answer with some is
        kept if no better one comes.
    Returns ({scene_id: brief}, {scene_id: layout fields}, attempts, coherence problems left, layout
    problems left), from the usable answer with the fewest advisory problems. Raises RuntimeError
    if llm_call fails (no point retrying a quota or network error) or if no answer is usable.
    `kept` ({scene_id: (brief, layout fields)}, a targeted revision, see kept_scenes): those scenes are not asked
    for; the answer's scenes are checked together with them, as one video."""
    kept = kept or {}
    durations = {s["scene_id"]: s["duration_sec"] for s in scenes_for_prompt}
    narrations = {s["scene_id"]: s["narration_text"] for s in scenes_for_prompt}
    order = [s["scene_id"] for s in scenes_for_prompt]
    shows = {s["scene_id"]: shown(s) for s in scenes_for_prompt if shown(s)}     # the script's pictures (drawn channels)
    eligible = layout_eligibility(narrations)
    if drawn:                      # a drawn channel (chalk): the mathematics on screen, never slides
        qa_section = drawn_note(channel_domain) + qa_section
    if banned:
        qa_section = (f"\n\nNOT WANTED on this channel (the user dislikes them, never use them): {', '.join(sorted(banned))}."
                      + qa_section)

    def asking(frozen):
        """The prompt for the scenes not in `frozen` ({scene_id: (brief, layout fields)}): those of the QA's targeted
        revision, then those an earlier attempt drew without any problem."""
        asked = [s for s in scenes_for_prompt if s["scene_id"] not in frozen]
        note = ""
        if frozen:
            note = (f"\n\nTARGETED REVISION: only scene(s) {', '.join(s['scene_id'] for s in asked)} are redone; "
                    f"scene(s) {', '.join(sorted(frozen, key=order.index))} are kept as they are (their templates: "
                    + ", ".join(f"{i}: {frozen[i][1].get('layout_template')}" for i in sorted(frozen, key=order.index))
                    + "). Answer with the redone scenes only, in the same JSON format.")
        prompt = PROMPT.format(object_icons="; ".join(f"{theme}: {', '.join(n for n in names if n not in banned)}" for theme, names in OBJECT_ICONS.items()), maths=", np.".join(SAFE_MATH_FUNCTIONS), components=components_text(hidden), card_rule=CARD_RULE, positions=", ".join(SEMANTIC_POSITIONS),
                               max_entities=MAX_ENTITIES, max_schematic=MAX_SCHEMATIC, max_formulas=MAX_FORMULAS, max_over_footage=MAX_OVER_FOOTAGE, max_circuit=circuit_cap(len(order)),
                               layout_eligibility="\n".join(f"  scene {i}: {', '.join(eligible[i])}" for i in order),
                               actions=", ".join(ACTIONS), schema=json.dumps(SceneVisualBrief.model_json_schema()),
                               scenes=json.dumps(asked, ensure_ascii=False))
        return {s["scene_id"]: s["duration_sec"] for s in asked}, \
            prompt.replace("\n\nAnswer with JSON only", never_shown(hidden) + qa_section + note + "\n\nAnswer with JSON only", 1)

    frozen = dict(kept)
    asked_durations, prompt = asking(frozen)
    errors, best = "", None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        text = llm_call(prompt + (RETRY_NOTE.format(errors=errors) if errors else ""))
        try:
            briefs, layouts = parse_storyboard(text, asked_durations, narrations)
        except ValueError as exc:  # bad JSON, schema errors, topology errors
            errors = str(exc)[:MAX_ERROR_CHARS]
            continue
        briefs = alone_as_written(briefs, shows) if drawn else briefs
        briefs = {i: steps_on_words(b, narrations.get(i, ""), asked_durations.get(i)) for i, b in briefs.items()} if drawn else briefs
        if frozen:                 # the redone scenes, then the kept ones: checked as one video
            briefs = {i: (frozen[i][0] if i in frozen else briefs[i]) for i in order}
            layouts = {i: (frozen[i][1] if i in frozen else layouts.get(i) or {}) for i in order}
        coherence = [e for brief in briefs.values()
                     for e in coherence_problems(brief, narrations.get(brief.scene_id, ""), durations.get(brief.scene_id), channel_domain)]
        proposed = {i: (layouts.get(i) or {}).get("layout_template") for i in order}
        layout = layout_problems(order, proposed, fitting(eligible, briefs), needs_circuit(briefs)) + empty_panels(briefs, proposed)
        coherence += footage_problems(order, briefs, layouts, footage_expected) + still_scenes(order, briefs, layouts, durations)
        coherence += still_gaps(order, briefs, layouts, durations, narrations) + clock_periods(order, briefs)
        coherence += zoom_problems(order, briefs, narrations, durations) + repeated_drawings(order, briefs)
        coherence += formulas_said(order, briefs, narrations, channel_domain)
        coherence += sentences_moved(order, briefs, narrations, channel_domain)
        coherence += sentence_problems(order, briefs, narrations, channel_domain, pair)
        coherence += banned_problems(order, briefs, hidden)
        coherence += card_problems(order, briefs) + meta_labels(order, briefs)
        coherence += (slide_decks(order, briefs) + piece_problems(order, briefs)
                      + show_kept(order, briefs, shows) + label_load(order, briefs)
                      + screen_words(order, briefs, narrations)) if drawn else []
        coherence += scattered_objects(order, briefs) + cards_beside_charts(order, briefs)
        coherence += gauges_off_dial(order, briefs) + reading_repeated(order, briefs)
        if measure:                     # laid out as the renderer will, with the templates it will get
            templates = force_layouts(order, proposed, fitting(eligible, briefs), needs_circuit(briefs), briefs)[0]
            titles = {i: panel_titles(layouts.get(i), templates[i]).get("panel_titles") for i in order}
            coherence += measure(order, briefs, templates, titles, durations)
        coherence = redrawable(coherence, order, kept)
        layout = [] if drawn else redrawable(layout, order, kept)      # a drawn channel's templates: force_layouts() sets them, no answer can do better
        if best is None or len(coherence) + len(layout) < len(best[3]) + len(best[4]):
            best = (briefs, layouts, attempt, coherence, layout)
        if not coherence and not layout:
            return best
        errors = "\n".join(coherence + layout)[:MAX_ERROR_CHARS]
        # the next attempt redraws only the scenes the problems name, from the best answer so far (user request
        # 2026-12-07: three full attempts of 14 scenes for problems on 2 of them); a problem naming no scene: all
        named = scenes_named(best[3] + best[4], order)
        if named is not None:
            if not named - set(kept):      # only scenes the QA's revision keeps: nothing an attempt can redraw
                return best
            frozen = {i: (best[0][i], best[1].get(i) or {}) for i in order if i not in named or i in kept}
            asked_durations, prompt = asking(frozen)
            errors = "\n".join(best[3] + best[4])[:MAX_ERROR_CHARS]
    if best:
        return best[:2] + (MAX_ATTEMPTS,) + best[3:]     # attempts: every call was made
    raise RuntimeError(f"no valid storyboard after {MAX_ATTEMPTS} attempts; last errors: {errors[:500]}")


def run(channel_id: str, settings: dict, routes: list) -> dict:
    folder = channel_dir(channel_id)
    output_path = os.path.join(folder, "storyboard.json")
    run_id = provenance.check_inputs(channel_id, AGENT, ["script.json"])
    qa_section, qa_feedback = qa_feedback_section()
    told = load_json(os.path.join(folder, "script.json"))
    phases = story_contract.is_contract(told)
    photos, photos_waiting = story_photos(told) if phases else ([], [])
    photos += [name for name in named_photos(told) if name not in {p.casefold() for p in photos}]
    if script_is_story(told):
        qa_section = story_section(told, photos, drawn_channel(channel_id)) + qa_section
    if photos and not phases:
        qa_section = "\n" + PHOTOS_NOTE.format(photos=", ".join(photos)) + qa_section
    qa_section = "\n" + PICTURE_RULE + qa_section
    style = channel_profiles.section((find_route(routes, channel_id) or {}).get("domain"), "visual")
    qa_section = ("\n" + style.rstrip("\n") if style else "") + computed_section(load_json(os.path.join(folder, "script.json")) or {}) + qa_section
    if qa_feedback:
        print(f"--- {AGENT}: QA feedback (revision {qa_feedback['revision']}): {qa_feedback['blocking_issues']} "
              f"blocking issue(s){', with rejection notes' if qa_feedback['rejection_notes'] else ''}: added to the prompt",
              file=sys.stderr, flush=True)
    script = load_json(os.path.join(folder, "script.json"))
    if not script.get("scenes"):
        return finish(channel_id, AGENT, "storyboard", "critical", output_path, error="missing script.json")

    renderer = settings.get("render_backend_by_channel", {}).get(channel_id) or "html"
    if renderer == "manim":                   # the Manim renderer is retired: agent010 draws every storyboard
        renderer = "html"
    if renderer not in KNOWN_RENDERERS:
        return finish(channel_id, AGENT, "storyboard", "critical", output_path, error=f"unknown renderer {renderer!r}")

    scenes_for_prompt = [{"scene_id": str(s["scene_id"]),
                          "duration_sec": scene_field(s, "duration_sec", "duration_seconds"),
                          "narration_text": scene_field(s, "narration_text", "narration"),
                          "key_visual_moment": scene_field(s, "key_visual_moment", "visual_intent"),
                          **({"told": s["told"]} if s.get("told") else {}),
                          **({"show": choice.component(s["show"])} if isinstance(s.get("show"), dict) else {})}
                         for s in script["scenes"]]
    announce(scenes_for_prompt, script.get("plan"))
    if script.get("question") and scenes_for_prompt:     # the hook's title, written as is (ask_the_question)
        scenes_for_prompt[0]["question"] = script["question"]
    def measure(order, briefs, templates, titles, durations):
        return (story_problems(order, briefs, photos) if phases else []) + measure_page(order, briefs, templates, titles, durations)

    def measure_page(order, briefs, templates, titles, durations):
        try:
            from app.agent.agent010_html_renderer import channel_style    # the channel's theme: its sizes and fonts
            return measured_conflicts(order, briefs, templates, titles, durations, channel_style(channel_id),
                                      settings.get("burn_subtitles", True))
        except Exception as exc:        # no Chromium here: agent010 will say so; the storyboard is still checked
            print(f"--- {AGENT}: layout not measured ({type(exc).__name__}: {str(exc)[:120]})", file=sys.stderr, flush=True)
            return []

    previous = load_json(output_path) if qa_feedback else None
    kept = kept_scenes(previous, scenes_for_prompt)
    if kept:
        print(f"--- {AGENT}: targeted revision: scene(s) {', '.join(s['scene_id'] for s in scenes_for_prompt if s['scene_id'] not in kept)} "
              f"redone, {', '.join(s['scene_id'] for s in scenes_for_prompt if s['scene_id'] in kept)} kept",
              file=sys.stderr, flush=True)
    kept_briefs = {i: (SceneVisualBrief.model_validate(old["visual_brief"]),
                       {"layout_template": old.get("layout_template"), "panel_titles": old.get("panel_titles"),
                        "footage": old.get("footage")}) for i, old in kept.items()}
    placed = {}
    if drawn_channel(channel_id) and script.get("series"):       # the ready drawings: put on the voice by the program (app/pieces/placed.py)
        notes = "".join(f"Seen on the last pictures, scene {i.get('scene_id')}: {i.get('text')}\n" for i in ((json.loads(os.environ.get(QA_FEEDBACK_ENV) or "null") or {}).get("blocking_issues") or []))
        try:
            placed = place([s for s in scenes_for_prompt if s["scene_id"] not in kept], lambda prompt: ask_json(llm_call, prompt), notes)
            by_writer = {s["scene_id"] for s in scenes_for_prompt if s.get("told") and (s.get("show") or {}).get("piece") not in ("SUMMARY_FLOW", "BIT_VALUES")}      # its passages say when
            placed = {i: b if i in by_writer else steps_on_words(b, next(s["narration_text"] for s in scenes_for_prompt if s["scene_id"] == i),
                                        next(s["duration_sec"] for s in scenes_for_prompt if s["scene_id"] == i),
                                        any(s.get("told") for s in scenes_for_prompt if s["scene_id"] == i)) for i, b in placed.items()}
        except (RuntimeError, ValueError) as exc:
            return finish(channel_id, AGENT, "storyboard", "critical", output_path, error=str(exc))
        print(f"--- {AGENT}: ready drawings put on the voice: scene(s) {', '.join(placed) or 'none'}", file=sys.stderr, flush=True)
        kept_briefs.update({i: (b, {"layout_template": "focus"}) for i, b in placed.items()})
    try:
        if placed and len(kept_briefs) == len(scenes_for_prompt):            # nothing left to draw
            briefs = {s["scene_id"]: kept_briefs[s["scene_id"]][0] for s in scenes_for_prompt}
            layouts, attempts, layout_left = {i: fields for i, (_, fields) in kept_briefs.items()}, 1, []
            coherence_left = [] if renderer == "skip" else measure(list(briefs), briefs, dict.fromkeys(briefs, "focus"), {}, {s["scene_id"]: s["duration_sec"] for s in scenes_for_prompt})
        else:
            briefs, layouts, attempts, coherence_left, layout_left = ask_for_storyboard(
                scenes_for_prompt, qa_section, None if renderer == "skip" else measure,
                (find_route(routes, channel_id) or {}).get("domain") in FOOTAGE_DOMAINS and not drawn_channel(channel_id),   # its hook is a piece
                (find_route(routes, channel_id) or {}).get("domain"),
                (script["episode"]["wrong_example"], script["episode"]["right_example"]) if script.get("episode") else None,
                banned_visuals(settings, channel_id), kept_briefs, drawn_channel(channel_id))
    except RuntimeError as exc:
        return finish(channel_id, AGENT, "storyboard", "critical", output_path, error=str(exc))
    order = [s["scene_id"] for s in scenes_for_prompt]
    eligible = layout_eligibility({s["scene_id"]: s["narration_text"] for s in scenes_for_prompt})
    proposed = {i: (layouts.get(i) or {}).get("layout_template") for i in order}
    eligible = fitting(eligible, briefs)
    templates, forced = force_layouts(order, proposed, eligible, needs_circuit(briefs), briefs)
    templates.update({i: old.get("layout_template") for i, old in kept.items()})     # a kept scene stays as it was
    templates.update(dict.fromkeys(placed, "focus"))
    layout_report = {"allowed": {i: eligible[i] for i in order}, "proposed": proposed, "final": templates,
                     "forced": forced, "problems_left": layout_problems(order, templates, eligible, needs_circuit(briefs))}
    log_layouts(layout_report, layout_left)
    footage_report = {"kept": True} if order and order[0] in kept else {} if renderer == "skip" or drawn_channel(channel_id) else checked_footage(
        order, layouts, {s["scene_id"]: s["narration_text"] or "" for s in scenes_for_prompt})
    for problem in coherence_left:
        print(f"--- {AGENT}: kept despite (narration coherence, after {MAX_ATTEMPTS} attempts): {problem}",
              file=sys.stderr, flush=True)

    opening = opening_film(script["scenes"][0]) if drawn_channel(channel_id) and renderer != "skip" and order[0] not in kept else {}
    if opening:
        footage_report = opening.pop("report")
    transitions = choose_transitions(order, templates, briefs)
    # One storyboard scene per script scene, in script order.
    storyboard, sync_fixes = {"scenes": []}, []
    for scene in script["scenes"]:
        if str(scene["scene_id"]) in kept:          # targeted revision: as it was drawn (and corrected by the QA)
            storyboard["scenes"].append(kept[str(scene["scene_id"])])
            continue
        storyboard["scenes"].append({
            "scene_id": scene["scene_id"],
            "renderer": renderer,
            "visual_brief": finished_brief(briefs[str(scene["scene_id"])], scene_field(scene, "narration_text", "narration"),
                                           scene_field(scene, "duration_sec", "duration_seconds"), sync_fixes),
            "layout_template": templates[str(scene["scene_id"])],
            **panel_titles(layouts.get(str(scene["scene_id"])), templates[str(scene["scene_id"])]),
            **((opening if str(scene["scene_id"]) == order[0] else {}) if drawn_channel(channel_id) else scene_footage(str(scene["scene_id"]), order, layouts.get(str(scene["scene_id"])))),
            **({"placed": True} if str(scene["scene_id"]) in placed else {}),      # the reviewer may change its title, nothing else (agent005)
            "aspect_ratio": "16:9",  # YouTube landscape; the only platform enabled at launch
            "transition_in": transitions[str(scene["scene_id"])],
            "transition_out": "cut",
            "narration_mark": narration_mark(scene_field(scene, "narration_text", "narration"),
                                             scene_field(scene, "duration_sec", "duration_seconds")),
        })
    if drawn_channel(channel_id):      # the subtitle said the voice's sentence again (« Un cycle = un battement ; ... »)
        for scene in storyboard["scenes"]:
            (scene["visual_brief"].get("text_overlay") or {})["subtitle"] = None
        from app.pieces import placed as on_the_voice
        on_the_voice.titled(storyboard, script.get("scenes") or [], lambda prompt: ask_json(llm_call, prompt))
    ask_the_question(storyboard, script.get("question"))
    if script.get("episode") and storyboard["scenes"]:     # the hook says the level (the programme, A1 to B2)
        brief = storyboard["scenes"][0]["visual_brief"]
        brief["text_overlay"] = {**(brief.get("text_overlay") or {}), "subtitle": f"Niveau {script['episode']['level']} · Goethe / telc"}
    save_json(output_path, storyboard)
    provenance.register_artifact(run_id, channel_id, "storyboard.json", AGENT)

    not_closed = [problem for brief in briefs.values() for problem in open_circuits(brief)]
    status = "healthy" if attempts == 1 and not not_closed and not coherence_left else "not_healthy"
    return finish(channel_id, AGENT, "storyboard", status, output_path,
                  data={"renderer": renderer, "scenes": len(storyboard["scenes"]), "attempts": attempts,
                        "actions": sum(len(b.actions) for b in briefs.values()), "open_circuits": not_closed,
                        "sync_fixes": sync_fixes, "layout_templates": layout_report, "qa_feedback": qa_feedback,
                        "coherence_left": coherence_left, "footage": footage_report, "photos_waiting": photos_waiting})


if __name__ == "__main__":
    run_standalone(run)
