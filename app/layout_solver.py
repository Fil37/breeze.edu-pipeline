"""
Spatial arbiter: makes every scene's layout feasible before it is rendered. Deterministic, no LLM.
A module, not an agent (the orchestrator never calls it), used by three agents:
  - agent005_educationqa: solve_layout() on each brief, after its circuit fixes;
  - agent004_visualbriefgenerator and agent010_html_renderer: annotation_targets() and
    target_first_timing() (an annotation never appears before what it points at).

Works in screen pixels (1920 x 1080, y down) on bounding boxes [left, top, right, bottom] estimated
from the HTML renderer's sizes (agent010's CSS: drawing + label under it, text widths from the
font size). These are estimates: agent010 measures the real boxes, applies the same rules and
reports in render_manifest.json what still overlaps.

solve_layout(brief, corrections) -> conflicts left (empty list = certified), in this order:
  1. Zones: instruments and status badges (a long ARROW_ANNOTATION, or "kind": "status": it states
     the circuit's status, e.g. "Tension présente, courant nul") go to the right-hand column, away
     from the wires; when the column is used, the diagram is squeezed (shape kept) into the left
     part of the frame. Other annotations are pill badges with a 50 px arrow onto their component.
  2. Orphan arrows: an ARROW_ANNOTATION's tip and a VECTOR_ARROW's origin must touch a component
     (or, for a force, a point other forces start from). Otherwise the arrow is snapped to the
     nearest component; one under 20 px, or with nothing at all to point at, is removed together
     with its actions. A vector alone in a scene with nothing else is its own subject: kept.
     Target first: an annotation never appears before the entity it points at (target_first_timing,
     shared with agent004).
  3. Text bands: formula cards stacked in one column become one horizontal band under the title
     (top at 180 px, 24 px apart, wrapping onto a second row if needed).
  4. Title zone: nothing above y = 150 px (200 px with a subtitle): moved down.
  5. Collisions (AABB, 20 px gap): pushed apart along the axis where they overlap least. The band
     stays put; a graph only makes way for another graph; an arrow moves with what it points at.
  6. Verification: every pair, the title zone and the frame edges are checked again.
Positions are written back in scene coordinates [x, y, 0], only for what moved. Idempotent: a
second run on its own output changes nothing.
"""

import math
import re

from app.models.visual_brief_schema import (COMPONENT_PORTS, INSTRUMENT_TYPES, SVG_TYPES, ComponentType, is_status_annotation,
                                        scene_point)

SCREEN_W, SCREEN_H = 1920, 1080
PX_PER_UNIT = SCREEN_W / 14.222            # 135 px per scene unit, as in both renderers
HEADER, HEADER_WITH_SUBTITLE = 150, 200    # title zone: nothing may start above this y
EDGE = 20                                  # kept free along the frame's edges
GAP = 20                                   # between two boxes
SLACK = 2                                  # added to each push: positions are written to 0.01 unit (1.35 px)
WIRE_ROOM = 45                             # around a wired component: room for its wires to leave and turn
COLUMN_LEFT = round(SCREEN_W * 0.75)       # instrument column (agent010's MAIN_RIGHT)
MAIN_X, FULL_X = (123, 1311), (96, 1824)   # diagram centres, with / without the column
COLUMN_SCENE_X, COLUMN_TOP, COLUMN_STEP = 5.2, 1.2, 2.2   # instruments, in scene units
BAND_TOP_BELOW_HEADER = 30                 # band top = 180 px without a subtitle
BAND_GAP_X, BAND_GAP_Y = 24, 16
SNAP_PX = 40                               # an arrow end this close to a component touches it
MIN_ARROW_PX = 20
LABEL_GAP = 18                             # arrow label: off the arrow's line, on the perpendicular
ARROW_HALF_WIDTH = 16                      # a vector's arrowhead half width (the line itself is 10 px)
VECTOR_UNITS = 1.8                         # a vector's default length, in scene units
ANNOTATION_ARROW_PX, ANNOTATION_HALF_WIDTH = 50, 6   # an annotation's arrow (2 px line, 12 px head)
TIP_GAP = 6                                # between an annotation's tip and its component's drawing
PILL_SLIDE_KEEP = 20                       # a badge slid sideways still has its arrow this far inside its edge
PILL_FONT, PILL_PAD_X, PILL_H = 19, 17, 40   # an annotation's pill badge: 19 px text, 16 px padding + 1 px border (height measured)
CHAR_EM = 0.65                             # average glyph width in DejaVu Sans, in ems (labels)

# Drawing sizes in px (agent010's CSS), the label not included.
SHAPES = {"BATTERY": (190, 96), "LAMP": (110, 110), "SWITCH": (200, 90), "AMMETER": (158, 158),
          "WIRE_BUS": (160, 14), "EARTH_GROUND": (60, 65), "CHASSIS_MASS": (60, 65),
          "SUPPLY_RAIL": (70, 50), "RESISTOR": (140, 44), "POTENTIOMETER": (140, 80), "THERMISTOR": (140, 64), "OPAMP": (170, 160),
          "MOSFET": (120, 140), "BJT": (120, 140), "DIODE": (120, 50), "LED": (120, 70), "HEATER": (150, 96), "POWER_SUPPLY": (300, 230)}
# the two-lead symbols of app/render/schematic_symbols.py (symbols.json): their drawn size
SYMBOL_PARTS = ("CAPACITOR", "INDUCTOR", "ZENER_DIODE", "PHOTODIODE", "LDR", "FUSE", "CRYSTAL", "MOTOR", "BUZZER", "SPEAKER")


def _symbol_shapes():
    try:
        from app.render.schematic_symbols import symbols
        return {k: (round(v["w"]), max(30, round(v["h"]))) for k, v in symbols().items() if k in SYMBOL_PARTS}
    except (OSError, ValueError):
        return {}
SHAPES.update(_symbol_shapes())
# the integrated circuits and the bench instruments of 2026-12-05 (agent010 draws them at these sizes)
SHAPES.update({"NE555": (180, 220), "D_FLIPFLOP": (160, 180), "FUNCTION_GENERATOR": (320, 200), "OSCILLOSCOPE": (520, 380)})
BENCH = ("POWER_SUPPLY", "FUNCTION_GENERATOR", "OSCILLOSCOPE")      # their jacks under them: leads come out underneath
ICON_SIZE = (154, 154)                     # icon cards (and the bicycle parts, drawn as icons)
ICON_TYPES = {t.value for t in SVG_TYPES} | {"SPROCKET", "PEDAL_CRANK", "CHAIN_LINK", "OBJECT"}
CARD_SIZE = (150, 80)
LANES_W, LANE_H = 1260, 104                # LANES: labels + road + counts, and one lane's height
SEESAW_SIZE = (1100, 470)                  # SEESAW: the beam swinging, the loads on it, the mean under the pivot
RACE_W, RACE_ROW, RACE_EXTRA = 1400, 120, 114   # SPEED_RACE: label + track + time; a runner's row; the head and the ratio
POPULATION_SIZE = (700, 520)               # POPULATION: the head, the grid of dots, its legend under it
BREADBOARD_SIZE = (1080, 560)              # BREADBOARD: app/breadboard.py WIDTH, HEIGHT
MCU_SIZE = (760, 480)                      # MICROCONTROLLER: the chip, its memory and its unit, the count under it
TABLE_ROW, TABLE_CHAR, TABLE_COL = 64, 15, (130, 560)     # TABLE: a row's height, a character's width, a column's widths
TABLE_LINE, TABLE_LINES, TABLE_PAD = 32, 3, 28              # TABLE: a cell's extra line, its lines at most, its side padding
CHAIN_BOX, CHAIN_GAP, CHAIN_ROW = (250, 120), 80, 3         # CHAIN: a box, the arrow between two, boxes in a row


def table_widths(state):
    columns, rows = state.get("columns") or [], state.get("rows") or []
    word = lambda c: 19 * max([len(w) for w in str(c).split()] or [0]) + TABLE_PAD + 8      # noqa: E731      # the head is bold: « Manque » was cut in « Manqu / e » (2026-12-27)
    return [min(max(TABLE_COL[0], word(c), TABLE_CHAR * max([len(str(c))] + [len(str(r[j])) for r in rows if j < len(r)]) + 40), TABLE_COL[1])
            for j, c in enumerate(columns)]


def table_heights(state):
    """TABLE: each row's height (the header, the rows, the total): a cell too long for its column goes on two or
    three lines and its row grows (the German run of 2026-11-16: "Conjonctions de subordination" and "weil,
    dass, wenn, obwohl, damit, ob" were cut, a column held 340 px at most and a cell one line)."""
    widths = table_widths(state)
    def lines(cells):
        return max([1] + [min(TABLE_LINES, -(-TABLE_CHAR * len(str(c)) // max(1, w - TABLE_PAD)))
                          for c, w in zip(cells, widths)])
    rows = [state.get("columns") or []] + list(state.get("rows") or []) + [[]]
    return [TABLE_ROW + (lines(r) - 1) * TABLE_LINE for r in rows]


def table_size(state):
    return sum(table_widths(state)), sum(table_heights(state))     # the header, the rows, a total


def chain_size(state):
    n = len(state.get("steps") or [])
    per_row = n if n <= 4 else CHAIN_ROW
    rows = -(-n // per_row) if n else 1
    loop = 70 if state.get("loop") else 0              # the way back: under the boxes and up their left side
    return per_row * CHAIN_BOX[0] + (per_row - 1) * CHAIN_GAP + loop, rows * CHAIN_BOX[1] + (rows - 1) * 70 + loop


PHYS_SIZES = {"FREE_BODY": (1000, 600), "KINEMATICS": (1300, 560), "COLLISION": (1300, 470), "OSCILLATOR": (1300, 560),
              "ORBIT": (1000, 740)}
SIMPLE_SIZES = {"TIMELINE": (1300, 360), "FRACTION_BAR": (1100, 300), "PIE_CHART": (1000, 560), "UNIT_CONVERTER": (1200, 360),
                "SET_DIAGRAM": (960, 560), "GAME_MATRIX": (1000, 520), "BAR_CHART": (1100, 560), "POWER_SUPPLY": (300, 230),
                "SENTENCE": (1600, 320), "REAL_PART": (600, 420), "CARD_SCENE": (1600, 560),
                "LANDSCAPE": (1500, 660), "FUNCTION_GENERATOR": (320, 200), "OSCILLOSCOPE": (520, 380),
                "BODE_PLOT": (900, 560), "SPECTRUM": (1200, 640), "PART_3D": (640, 520)}
from app.pieces import DRAWN as _DRAWN                                       # noqa: E402
SIMPLE_SIZES.update({kind: piece.size for kind, piece in _DRAWN.items()})   # the drawn pieces (app/pieces)
TIMING_ROW = 70                             # TIMING_DIAGRAM: a signal's row
TREE_LEVEL, TREE_LEAF = 330, 74             # TREE: a level's width, a leaf's height
EQUATION_LINE = 112                         # EQUATION_STEPS: a line and the arrow under it


def tree_leaves(branches):
    return sum(tree_leaves(b["branches"]) if b.get("branches") else 1 for b in branches or [])


EQUATION_ROW = 72                          # EQUATION_STEPS: one row of a system (\\begin{cases} a \\\\ b ...)


def equation_heights(steps):
    """EQUATION_STEPS: each step's height, a system of n equations n rows tall, and its arrow under it."""
    return [EQUATION_ROW * (1 + str(s).count("\\\\")) + EQUATION_LINE - EQUATION_ROW for s in steps]


EQUATION_STEPS_W = 700                     # EQUATION_STEPS: the steps' column beside a detail
EQUATION_DETAIL_W = 640                    # EQUATION_STEPS of a system: a reduction worked out on the left of the steps


def equation_details(steps):
    """Each arrow's reduction worked out term by term (app.linear_system), None where it is not one."""
    from app.linear_system import linear_equations, operation_detail
    systems = [linear_equations(s) for s in steps]
    return [operation_detail(a, b) if a and b and len(a) > 1 else None for a, b in zip(systems, systems[1:])]


EQUATION_MAX = 720                         # EQUATION_STEPS: past this height the steps go on a new page


def equation_pages(steps):
    """EQUATION_STEPS on pages ([{"step", "page", "top", "carry"}], the tallest page): a step that would
    pass EQUATION_MAX opens a new page, the previous step carried at its top (where it comes from)."""
    heights, slots, page, y = equation_heights(steps), [], 0, 0
    for i, h in enumerate(heights):
        if y and y + h > EQUATION_MAX:
            page += 1
            slots.append({"step": i - 1, "page": page, "top": 0, "carry": True})
            y = heights[i - 1]
        slots.append({"step": i, "page": page, "top": y, "carry": False})
        y += h
    tallest = max(s["top"] + heights[s["step"]] for s in slots)
    return slots, tallest


def tree_depth(branches):
    return 1 + max((tree_depth(b["branches"]) for b in branches or [] if b.get("branches")), default=0)


OSC_COMPACT_W = 740                        # OSCILLATOR never shown with its energies nor its graph: the drawing alone


def simple_size(kind, state):
    if kind == "TREE":
        return 200 + TREE_LEVEL * tree_depth(state.get("branches")) + 220, max(300, TREE_LEAF * tree_leaves(state.get("branches")) + 40)
    if kind == "EQUATION_STEPS":
        steps = state.get("steps") or [""]
        detailed = any(equation_details(steps))      # then the steps' column narrower: a system is ~400 px wide
        return (EQUATION_STEPS_W + EQUATION_DETAIL_W if detailed else 1000), equation_pages(steps)[1]
    if kind == "TIMING_DIAGRAM":
        return 1000, 50 + TIMING_ROW * len(state.get("signals") or [0])
    if kind == "BODE_PLOT" and state.get("phase") is False:
        return 900, 330
    if kind == "PART_3D" and state.get("large"):      # alone in its scene: seen large (choice.py, 2026-12-23)
        return 1060, 740
    if kind == "OSCILLATOR":         # a pendulum: room under it for its worked-out lines; compact: no energies nor graph
        width, height = PHYS_SIZES[kind]
        return (OSC_COMPACT_W if state.get("compact") else width), (height + 120 if state.get("kind") == "pendulum" else height)
    return PHYS_SIZES.get(kind) or SIMPLE_SIZES[kind]


WAVE_SIZE = (1300, 420)                    # WAVE: the medium across, its marked point, the energy over it
TUNNEL_SIZE = (1300, 440)                  # TUNNEL: a tube across, the wall a line in its middle
TIDES_SIZE = (1300, 600)                   # TIDES: the Earth in its ocean on the left, the Moon on the right
LOGIC_COL, LOGIC_ROW, LOGIC_EXTRA = 320, 190, (260, 90)   # LOGIC_CIRCUIT: a column per depth, a row per item, labels
FPGA_CELL, FPGA_EXTRA = 160, (300, 150)    # FPGA_GRID: a block and its routing channel; the bitstream, the list left out


def logic_depths(state):
    """Each input, gate and output's column: inputs 0, a gate one past its deepest feed, outputs last."""
    depth = {i.get("id"): 0 for i in state.get("inputs") or [] if isinstance(i, dict)}
    for gate in state.get("gates") or []:
        if isinstance(gate, dict):
            depth[gate.get("id")] = 1 + max((depth.get(f, 0) for f in gate.get("in") or []), default=0)
    last = max(depth.values(), default=0) + 1
    for out in state.get("outputs") or []:
        if isinstance(out, dict):
            depth[out.get("id")] = last
    return depth


PROGRAM_W, PROGRAM_LINE, PROGRAM_TOP = 520, 50, 110   # a LOGIC_CIRCUIT's program listing, on its right


def logic_size(state):
    depth = logic_depths(state)
    columns = max(depth.values(), default=1) + 1
    per_column = max([list(depth.values()).count(d) for d in set(depth.values())] or [1])
    width, height = LOGIC_COL * (columns - 1) + LOGIC_EXTRA[0], LOGIC_ROW * per_column + LOGIC_EXTRA[1]
    if state.get("program"):           # one line per gate and per output
        lines = len(state.get("gates") or []) + len(state.get("outputs") or [])
        width, height = width + PROGRAM_W, max(height, PROGRAM_TOP + lines * PROGRAM_LINE + 40)
    return width, height


RAIL_TYPES = {"CHASSIS_MASS": -1.25, "EARTH_GROUND": -1.25, "SUPPLY_RAIL": 1.25}
SCHEMATIC_PARTS = {"RESISTOR", "POTENTIOMETER", "THERMISTOR", "OPAMP", "MOSFET", "BJT", "DIODE", "LED", "HEATER", *SYMBOL_PARTS,
                   "NE555", "D_FLIPFLOP"}
SCHEMATIC_MIN = 4                                      # as agent004's: from this many parts a scene is a schematic   # beside a part: under it (0 V), over it (+V)


def split_rails(brief):
    """A ground or supply symbol wired to several parts becomes one symbol per part, put beside that
    part (under it for 0 V, over it for the supply) and coming in with it: on a schematic each part has
    its own, never a bundle of wires running back to one symbol. In place; returns the brief."""
    from app.models.visual_brief_schema import scene_point
    entities = brief.get("entities") or []
    by_id = {e.get("id"): e for e in entities}
    spawns = {a.get("target"): a for a in brief.get("actions") or [] if isinstance(a, dict) and a.get("action") == "spawn"}
    for rail in [e for e in entities if e.get("type") in RAIL_TYPES]:
        wires = [c for c in brief.get("connections") or [] if rail["id"] in (c.get("source_id"), c.get("target_id"))]
        for k, wire in enumerate(wires[1:], start=2):
            end = "source_id" if wire.get("source_id") == rail["id"] else "target_id"
            near = "target_id" if end == "source_id" else "source_id"
            other = by_id.get(wire.get(near))
            if other is None or other.get("type") in RAIL_TYPES:
                continue
            x, y = scene_point(other.get("position"))
            copy = {**rail, "id": f"{rail['id']}_{k}", "position": [round(x, 2), round(y + RAIL_TYPES[rail["type"]], 2), 0],
                    "initial_state": dict(rail.get("initial_state") or {})}
            entities.append(copy)
            by_id[copy["id"]] = copy
            wire[end] = copy["id"]
            if wire.get(near) in spawns:                     # it comes in with its part
                brief.setdefault("actions", []).append({**spawns[wire[near]], "target": copy["id"]})
    return brief


# Automatic schematic layout (place_schematic): the LLM's positions are not kept for the parts of a
# schematic. Each part's stage of the signal, from the sensors to the load, is a column (fixed x, so a
# part keeps its place from one build step to the next); a resistor or a diode takes the stage between
# the parts it joins. In a column the parts follow what they are wired to (the AOP's − input above its
# + input). A ground / supply symbol goes at the end of the lead it feeds.
STAGE = {"THERMISTOR": 0, "POTENTIOMETER": 0, "BATTERY": 0, "SWITCH": 1, "OPAMP": 2, "AMMETER": 3, "MOSFET": 4, "BJT": 4,
         "HEATER": 5, "LED": 5, "LAMP": 5, "LDR": 0, "PHOTODIODE": 0, "MOTOR": 5, "BUZZER": 5, "SPEAKER": 5,
         "FUNCTION_GENERATOR": 0, "NE555": 2, "D_FLIPFLOP": 2, "OSCILLOSCOPE": 6}
FLOATING = ("RESISTOR", "DIODE", "CAPACITOR", "INDUCTOR", "ZENER_DIODE", "FUSE", "CRYSTAL")                       # stage between what they join
UNIT = SCREEN_W / 14.222                               # px per scene unit
SCHEMATIC_X = (-6.0, 5.6)                              # the columns' span, scene units (to 2.6 beside the instrument column)
SCHEMATIC_X_COLUMN = 2.6
SCHEMATIC_Y = (-1.7, 1.2)                              # the rows' span: room for a supply over, a ground under
PORT_AT = {                                            # (x, y) fractions of the drawing, as agent010's PORTS
    "RESISTOR": {"left": (0, .5), "right": (1, .5)}, "THERMISTOR": {"left": (0, .44), "right": (1, .44)},
    "POTENTIOMETER": {"left": (0, .25), "right": (1, .25), "wiper": (.5, 1)},
    "OPAMP": {"in_minus": (0, .3), "in_plus": (0, .7), "out": (1, .5), "vcc": (.47, 0), "gnd": (.47, 1)},
    "MOSFET": {"gate": (0, .64), "drain": (.75, 0), "source": (.75, 1)},
    "BJT": {"base": (0, .5), "collector": (.75, 0), "emitter": (.75, 1)}, "DIODE": {"anode": (0, .5), "cathode": (1, .5)},
    "LED": {"anode": (0, .57), "cathode": (1, .57)}, "HEATER": {"left": (0, .68), "right": (1, .68)},
    **{k: {"left": (0, .5), "right": (1, .5)} for k in ("CAPACITOR", "INDUCTOR", "LDR", "FUSE", "CRYSTAL", "MOTOR", "BUZZER", "SPEAKER")},
    **{k: {"anode": (0, .5), "cathode": (1, .5)} for k in ("ZENER_DIODE", "PHOTODIODE")},
    "BATTERY": {"negative": (.25, 0), "positive": (.75, 0)}, "LAMP": {"left_terminal": (0, .5), "right_terminal": (1, .5)},
    "SWITCH": {"in": (0, .8), "out": (1, .8)}, "AMMETER": {"in": (0, .5), "out": (1, .5)},
    "POWER_SUPPLY": {"negative": (.25, 180 / 230), "positive": (.75, 180 / 230)},
    "NE555": {"disch": (0, .3), "thres": (0, .5), "trig": (0, .7), "out": (1, .5), "vcc": (.35, 0), "reset": (.65, 0),
              "gnd": (.35, 1), "ctrl": (.65, 1)},
    "D_FLIPFLOP": {"d": (0, .3), "clk": (0, .7), "q": (1, .3), "q_bar": (1, .7)},
    "FUNCTION_GENERATOR": {"ground": (.62, 160 / 200), "out": (.84, 160 / 200)},
    "OSCILLOSCOPE": {"ch1": (.58, 345 / 380), "ch2": (.74, 345 / 380), "ground": (.9, 345 / 380)}}


def drawn_port(entity, port):
    """The port's place on the drawing: a PNP transistor is drawn upside down (its emitter on top)."""
    if entity and entity.get("type") == "BJT" and (entity.get("initial_state") or {}).get("polarity") == "pnp":
        return {"collector": "emitter", "emitter": "collector"}.get(port, port)
    return port


def port_offset(kind, port):
    """(dx, dy) in scene units from a part's centre to its lead (y up), and the lead's side."""
    w, h = SHAPES.get(kind, (140, 60))
    fx, fy = PORT_AT.get(kind, {}).get(port, (.5, .5))
    side = ("down" if kind in BENCH else "left" if fx == 0 else "right" if fx == 1 else "up" if fy == 0
            else "down" if fy == 1 else "right")       # a lab supply's leads come out underneath
    return (fx - .5) * w / UNIT, (.5 - fy) * h / UNIT, side


def place_schematic(brief):
    """Lay a schematic's parts out (see above), in place; nothing for a scene with fewer than
    SCHEMATIC_MIN schematic parts. Returns the brief."""
    from app.models.visual_brief_schema import scene_point
    entities = brief.get("entities") or []
    kinds = {e["id"]: e["type"] for e in entities}
    if sum(t in SCHEMATIC_PARTS for t in kinds.values()) < SCHEMATIC_MIN:
        return brief
    parts = [e for e in entities if e["type"] in SCHEMATIC_PARTS or e["type"] in STAGE]
    ids = {e["id"] for e in parts}
    wires = [(c["source_id"], c.get("source_port"), c["target_id"], c.get("target_port"))
             for c in brief.get("connections") or [] if c.get("source_id") in ids and c.get("target_id") in ids]
    neighbours = {i: [] for i in ids}
    for a, pa, b, pb in wires:
        neighbours[a].append((b, pa, pb))
        neighbours[b].append((a, pb, pa))
    stage = {i: STAGE.get(kinds[i]) for i in ids}
    for _ in range(4):                                  # a resistor between its neighbours' stages
        for i in ids:
            if kinds[i] in FLOATING or stage[i] is None:
                known = [stage[n] for n, _, _ in neighbours[i] if stage[n] is not None]
                stage[i] = sum(known) / len(known) if known else 1
    column = {i: max(0, min(5, round(stage[i]))) for i in ids}
    low, high = SCHEMATIC_X[0], SCHEMATIC_X_COLUMN if uses_column(brief) else SCHEMATIC_X[1]
    x_of = lambda c: low + c * (high - low) / 5
    y = {i: 0.0 for i in ids}
    for _ in range(3):                                  # each part towards the leads it is wired to, then spread
        wanted = {}
        for i in ids:
            pulls = [y[n] + port_offset(kinds[n], pn)[1] - port_offset(kinds[i], pi)[1] for n, pi, pn in neighbours[i]]
            wanted[i] = sum(pulls) / len(pulls) if pulls else 0.0
        for c in set(column.values()):
            members = sorted((i for i in ids if column[i] == c), key=lambda i: (wanted[i], [e["id"] for e in parts].index(i)))
            members.reverse()                           # the highest first
            n = len(members)
            for k, i in enumerate(members):
                y[i] = SCHEMATIC_Y[1] - (SCHEMATIC_Y[1] - SCHEMATIC_Y[0]) * (k / (n - 1) if n > 1 else 0.5)
    for e in parts:
        e["position"] = [round(x_of(column[e["id"]]), 2), round(y[e["id"]], 2), 0]
    place_rails(brief, parts)
    return brief


def place_rails(brief, parts):
    """Each ground / supply symbol at the end of the lead it feeds (on `parts`, placed already)."""
    from app.models.visual_brief_schema import scene_point
    entities = brief.get("entities") or []
    ids, kinds = {e["id"] for e in parts}, {e["id"]: e["type"] for e in entities}
    by_ids = {e["id"]: e for e in entities}
    for rail in (e for e in entities if e["type"] in RAIL_TYPES):
        wire = next((c for c in brief.get("connections") or [] if rail["id"] in (c.get("source_id"), c.get("target_id"))), None)
        if wire is None:
            continue
        other, port = (wire["target_id"], wire.get("target_port")) if wire["source_id"] == rail["id"] else (wire["source_id"], wire.get("source_port"))
        if other not in ids:
            continue
        ox, oy = scene_point(next(e["position"] for e in parts if e["id"] == other))
        dx, dy, side = port_offset(kinds[other], drawn_port(by_ids[other], port))
        way = (by_ids[other].get("initial_state") or {}).get("vertical")
        if way in (1, -1) and side in ("left", "right"):     # an upright part: its leads at its top and bottom
            top = (side == "left") == (way == 1)
            dx, dy, side = 0.0, (1 if top else -1) * SHAPES.get(kinds[other], (140, 60))[0] / 2 / UNIT, "up" if top else "down"
        up = RAIL_TYPES[rail["type"]] > 0
        if rail["type"] == "SUPPLY_RAIL":       # a supply symbol under its lead is drawn upside down (lead on top)
            rail.setdefault("initial_state", {})["below"] = side == "down"
        if side in ("up", "down"):
            # under a supply's leads, past its label (between its leads): else pushed aside, its wire looped
            reach = 1.25 if kinds[other] in BENCH + ("BATTERY",) and side == "down" else 0.75   # past its leads' long stubs
            rx, ry = ox + dx, oy + dy + (reach if side == "up" else -reach)
        else:
            # an AOP's input to 0 V: right under its pin's stub, inside the wires coming to its - input
            near = 0.0 if kinds[other] == "OPAMP" else 0.6
            rx, ry = ox + dx + (near if side == "right" else -near), oy + dy + (0.75 if up else -0.75)
        rail["position"] = [round(rx, 2), round(ry, 2), 0]


def with_program(brief):
    """A LOGIC_CIRCUIT set to "sequential" (a program read step by step) shows its program: the same
    gates as instructions, one line each (initial_state "program": true, set here, in place)."""
    sequential = {a.get("target") for a in brief.get("actions") or [] if isinstance(a, dict) and a.get("action") == "set_state"
                  and isinstance(a.get("state"), dict) and a["state"].get("mode") == "sequential"}
    for entity in brief.get("entities") or []:
        if entity.get("type") == "LOGIC_CIRCUIT" and entity.get("id") in sequential:
            entity["initial_state"] = {**(entity.get("initial_state") or {}), "program": True}
    return brief
GRAPH_W, GRAPH_H = round(SCREEN_W * 0.7), round(SCREEN_H * 0.6) + 49   # + the legend under it (measured)
FORMULA_EM = 2.2 * 24 * 1.21               # KaTeX glyph size in px: 2.2rem of 24 px, times KaTeX's 1.21
FORMULA_PADDING, FORMULA_H = 76, 129       # card padding + border; a card's height (measured, with or without \frac)
ARROW_TYPES = ("VECTOR_ARROW", "ARROW_ANNOTATION")
MIN_SHOWN_SEC = 1.0                        # an annotation stays at least this long
DIRECTIONS = {"UP": (0, 1), "DOWN": (0, -1), "LEFT": (-1, 0), "RIGHT": (1, 0)}


# ---------------------------------------------------------------- sizes

def text_size(text, font_px, max_width=None):
    """(width, height) of a text, wrapped at max_width."""
    width = len(str(text)) * CHAR_EM * font_px
    lines = max(1, math.ceil(width / max_width)) if max_width else 1
    return (min(width, max_width) if max_width else width), lines * font_px * 1.2


def label_size(text):
    """A component's label: 30 px, at most 360 px wide, 10 px side padding, 12 px above it."""
    width, height = text_size(text, 30, 360)
    return width + 20, height + 4 + 12


def formula_size(latex):
    """A KaTeX card, width in ems: a fraction is as wide as its wider part, = and x take their
    spacing, superscripts are small, other symbols about 0.6 em. Calibrated against agent010."""
    tex = latex or ""
    ems = 0.0
    for numerator, denominator in re.findall(r"\\d?frac\{([^{}]*)\}\{([^{}]*)\}", tex):
        ems += 0.55 * max(len(numerator), len(denominator), 1)
    tex = re.sub(r"\\d?frac\{[^{}]*\}\{[^{}]*\}", "", tex)
    for exponent in re.findall(r"\^\{?([^{}\s]+)\}?", tex):
        ems += 0.45 * len(exponent)
    tex = re.sub(r"\^\{?[^{}\s]+\}?", "", tex)
    operators = len(re.findall(r"\\(?:times|cdot|pm|leq|geq|neq|approx)|[=+\-<>]", tex))
    tex = re.sub(r"\\(?:times|cdot|pm|leq|geq|neq|approx)|[=+\-<>]", "", tex)
    symbols = len(re.sub(r"[{}_\s]", "", re.sub(r"\\[a-zA-Z]+", "x", tex)))
    ems += 1.3 * operators + 0.6 * symbols
    return ems * FORMULA_EM + FORMULA_PADDING, FORMULA_H


def slide(centre, size, low, high, anchor):
    """A badge's centre moved into [low, high] (its whole size inside), but never so far that the
    arrow's end `anchor` gets nearer than PILL_SLIDE_KEEP to its edge."""
    if size <= high - low:
        centre = min(max(centre, low + size / 2), high - size / 2)
    reach = max(size / 2 - PILL_SLIDE_KEEP, 0)
    return min(max(centre, anchor - reach), anchor + reach)


def own_axes(entity, ids):
    return entity["type"] == "CURVE_PLOT" and (entity.get("initial_state") or {}).get("axes") not in ids


def shape_size(entity, graph_count):
    kind, state = entity["type"], entity.get("initial_state") or {}
    if kind in SHAPES:
        return SHAPES[kind]
    if kind in ICON_TYPES:
        return ICON_SIZE
    if kind == "SEESAW":
        return SEESAW_SIZE
    if kind == "POPULATION":
        return POPULATION_SIZE
    if kind == "TIDES":
        return TIDES_SIZE
    if kind == "TUNNEL":
        return TUNNEL_SIZE
    if kind == "TABLE":
        return table_size(state)
    if kind in PHYS_SIZES:
        return PHYS_SIZES[kind]
    if kind in SIMPLE_SIZES or kind in ("TREE", "EQUATION_STEPS"):
        return simple_size(kind, state)
    if kind == "CHAIN":
        return chain_size(state)
    if kind == "WAVE":                         # a standing wave: the two waves it is the sum of over it
        return (WAVE_SIZE[0], 620) if state.get("kind") == "standing" else WAVE_SIZE
    if kind == "MICROCONTROLLER":
        return MCU_SIZE
    if kind == "BREADBOARD":
        return BREADBOARD_SIZE
    if kind == "LOGIC_CIRCUIT":                # columns by depth (inputs, gates, outputs), a row per item
        return logic_size(state)
    if kind == "FPGA_GRID":
        cols, rows = state.get("cols"), state.get("rows")
        return (FPGA_CELL * (cols if isinstance(cols, int) else 4) + FPGA_EXTRA[0],
                FPGA_CELL * (rows if isinstance(rows, int) else 3) + FPGA_EXTRA[1])
    if kind == "SPEED_RACE":
        runners = state.get("runners")
        return RACE_W, RACE_EXTRA + RACE_ROW * (len(runners) if isinstance(runners, list) else 2)
    if kind == "LANES":
        lanes = state.get("lanes")
        return LANES_W, LANE_H * (len(lanes) if isinstance(lanes, list) else 2)
    if kind in ("AXES_GRAPH", "CURVE_PLOT"):
        return GRAPH_W / max(1, graph_count), GRAPH_H
    if kind == "TEX_FORMULA":
        return formula_size(state.get("latex"))
    return CARD_SIZE


# ---------------------------------------------------------------- geometry

def to_px(position):
    x, y = scene_point(position)
    return SCREEN_W / 2 + x * PX_PER_UNIT, SCREEN_H / 2 - y * PX_PER_UNIT


def to_scene(x, y):
    return [round((x - SCREEN_W / 2) / PX_PER_UNIT, 2), round((SCREEN_H / 2 - y) / PX_PER_UNIT, 2), 0]


def grid(x, y):
    """(x, y) on the grid positions are written on (0.01 unit): the solver checks exactly what it
    writes, so a second run finds nothing left to move."""
    return to_px(to_scene(x, y))


def overlap(a, b, gap=0):
    """How far boxes a and b (with `gap` between them) overlap on x and on y; both > 0 = collision."""
    return min(a[2], b[2]) - max(a[0], b[0]) + gap, min(a[3], b[3]) - max(a[1], b[1]) + gap


def collide(a, b, gap=0):
    ox, oy = overlap(a, b, gap)
    return ox > 0 and oy > 0


def union(*boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def distance_to_box(point, box):
    dx = max(box[0] - point[0], 0, point[0] - box[2])
    dy = max(box[1] - point[1], 0, point[1] - box[3])
    return math.hypot(dx, dy)


def screen_direction(value):
    """"DOWN" / [dx, dy] (scene axes, y up) -> unit vector on screen (y down)."""
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        dx, dy = float(value[0]), float(value[1])
    else:
        dx, dy = DIRECTIONS.get(str(value).upper(), (0, -1))
    norm = math.hypot(dx, dy) or 1.0
    return dx / norm, -dy / norm


def label_normal(direction):
    """The side an arrow's label goes: perpendicular, to the right of a vertical arrow, below a
    horizontal one (the same rule as agent010)."""
    nx, ny = -direction[1], direction[0]
    if nx < -1e-6 or (abs(nx) <= 1e-6 and ny < 0):
        nx, ny = -nx, -ny
    return nx, ny


# ---------------------------------------------------------------- items

class Item:
    """One entity on screen: a box centred on (x, y), or an arrow from `start` to `end`."""

    def __init__(self, entity, graph_count, connections=()):
        self.entity, self.id, self.type = entity, entity["id"], entity["type"]
        state = entity.get("initial_state") or {}
        self.x, self.y = to_px(entity["position"])
        self.home = (self.x, self.y)
        self.anchor = None            # what an arrow points at (it moves with it)
        self.band = False             # in the formula band: does not move any more
        self.limits = (0, 0, SCREEN_W, SCREEN_H)   # where a badge may go (set by solve_layout)
        self.arrow = self.type in ARROW_TYPES
        if self.arrow:
            annotation = self.type == "ARROW_ANNOTATION"
            self.direction = screen_direction(state.get("direction", "DOWN"))
            self.length = (ANNOTATION_ARROW_PX if annotation
                           else float(state.get("length", VECTOR_UNITS) or 0) * PX_PER_UNIT)
            self.text = state.get("text") if annotation else state.get("label")
            self.tip_is_position = annotation       # an annotation's position is its tip
        else:
            self.w, self.h = shape_size(entity, graph_count)
            label = state.get("label")
            shows_label = label and self.type not in ("CURVE_PLOT", "WIRE_BUS")
            self.lw, self.lh = label_size(label) if shows_label else (0, 0)
            wired = any(entity["id"] in (c["source_id"], c["target_id"]) for c in connections)
            self.room = WIRE_ROOM if wired and COMPONENT_PORTS.get(ComponentType(self.type)) else 0

    # arrows
    def ends(self):
        dx, dy = self.direction
        if self.tip_is_position:
            return (self.x - dx * self.length, self.y - dy * self.length), (self.x, self.y)
        return (self.x, self.y), (self.x + dx * self.length, self.y + dy * self.length)

    def label_box(self):
        if not self.text:
            return None
        (sx, sy), (ex, ey) = self.ends()
        if self.tip_is_position:                    # an annotation's pill badge, beyond its arrow's tail
            width, height = text_size(self.text, PILL_FONT)[0] + 2 * PILL_PAD_X, PILL_H
            dx, dy = self.direction
            half = abs(dx) * width / 2 + abs(dy) * height / 2
            cx, cy = sx - dx * half, sy - dy * half
            # A wide badge slides along the arrow's end to stay in the frame (the arrow still meets it).
            left, top, right, bottom = self.limits
            if abs(dy) > 0.5:
                cx = slide(cx, width, left + EDGE, right - EDGE, sx)
            else:
                cy = slide(cy, height, top, bottom - EDGE, sy)
            return [cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2]
        width, height = text_size(self.text, 34)
        nx, ny = label_normal(self.direction)
        offset = LABEL_GAP + 5 + abs(nx) * width / 2 + abs(ny) * height / 2
        cx, cy = (sx + ex) / 2 + nx * offset, (sy + ey) / 2 + ny * offset
        return [cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2]

    # every item
    def box(self):
        if self.arrow:
            (sx, sy), (ex, ey) = self.ends()
            half = ANNOTATION_HALF_WIDTH if self.tip_is_position else ARROW_HALF_WIDTH
            line = [min(sx, ex) - half, min(sy, ey) - half, max(sx, ex) + half, max(sy, ey) + half]
            label = self.label_box()
            return union(line, label) if label else line
        width, height = max(self.w, self.lw) + 2 * self.room, self.h + self.lh + 2 * self.room
        return [self.x - width / 2, self.y - height / 2, self.x + width / 2, self.y + height / 2]

    def shape_box(self):
        """The drawing alone (what an arrow touches), the label left out."""
        top = self.y - (self.h + self.lh) / 2
        return [self.x - self.w / 2, top, self.x + self.w / 2, top + self.h]

    def drawn_box(self):
        """What is drawn (drawing + label), without the wiring room: for the title zone and the frame."""
        box = self.box()
        return [box[0] + self.room, box[1] + self.room, box[2] - self.room, box[3] - self.room] if not self.arrow else box

    def moved(self):
        return math.hypot(self.x - self.home[0], self.y - self.home[1]) > 0.5


# ---------------------------------------------------------------- the solver

def uses_column(brief):
    """The instrument column is needed for an instrument, a status badge, or a counter (set_value) on
    anything but an ammeter (an ammeter shows its value in its own dial)."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    return (any(ComponentType(t) in INSTRUMENT_TYPES for t in types.values())
            or any(is_status_annotation(e) for e in brief["entities"])
            or any(a.get("action") == "set_value" and types.get(a.get("target")) not in (None, "AMMETER")
                   for a in brief["actions"]))


# A chain of resistors between a source's terminals (a voltage divider), drawn as on paper: the battery
# upright on the left (+ at the top), the chain in one column, each resistor upright, the one fed by +
# at the top, so "la résistance du bas" is the bottom one; a part across one of them (a load) upright
# beside it. The run of 2026-11-06 stacked two horizontal resistors: the wire between them looped back.
# The formulas of a circuit laid out by the program (the AOP run of 2026-11-07: a wide gain formula left
# where the LLM put it covered the feedback resistor): over the circuit, then low on the right.
FORMULA_SPOTS = ((0.0, 2.15), (3.4, -2.7))
DIVIDER_PARTS = ("RESISTOR", "THERMISTOR")
DIVIDER_X = (-5.0, -2.0, 2.3)               # the source, the chain, then each next column to the right
DIVIDER_MID, DIVIDER_STEP = -0.25, 2.1       # the chain's middle height and the step between its parts


def place_divider(brief):
    """Lay a divider out (see above), in place. Returns True when the scene is one (else nothing moves):
    its schematic parts are the chain and parts across its links, and nothing else."""
    entities = brief.get("entities") or []
    by_id = {e["id"]: e for e in entities}
    source = next((e for e in entities if e["type"] in ("BATTERY", "POWER_SUPPLY")), None)
    if source is None:
        return False
    parent = {}

    def net(pin):
        parent.setdefault(pin, pin)
        while parent[pin] != pin:
            pin = parent[pin]
        return pin
    for c in brief.get("connections") or []:
        if c.get("source_id") in by_id and c.get("target_id") in by_id:
            parent[net(f"{c['source_id']}.{c.get('source_port')}")] = net(f"{c['target_id']}.{c.get('target_port')}")
    leads = {e["id"]: (net(f"{e['id']}.left"), net(f"{e['id']}.right")) for e in entities if e["type"] in DIVIDER_PARTS}
    plus, minus = net(f"{source['id']}.positive"), net(f"{source['id']}.negative")

    def walk(node, used):                     # the chain from + down to -, part by part
        if node == minus:
            return []
        for i, (a, b) in leads.items():
            if i not in used and node in (a, b) and (b if node == a else a) != node:
                rest = walk(b if node == a else a, used | {i})
                if rest is not None:
                    return [(i, node == a)] + rest
        return None
    chain = walk(plus, frozenset()) if plus != minus else None
    if not chain or len(chain) < 2 or len(chain) > 4:
        return False
    nodes = [plus]
    for i, top_is_left in chain:
        a, b = leads[i]
        nodes.append(b if top_is_left else a)
    across = {i: (a, b) for i, (a, b) in leads.items() if i not in dict(chain)}
    if any(not (a in nodes and b in nodes) for a, b in across.values()):
        return False                          # a part elsewhere: not a plain divider
    others = [e for e in entities if e["type"] in SCHEMATIC_PARTS and e["id"] not in leads]
    if others:
        return False
    n = len(chain)
    y_of = lambda k: DIVIDER_MID + DIVIDER_STEP * ((n - 1) / 2 - k)
    for k, (i, top_is_left) in enumerate(chain):
        by_id[i]["position"] = [DIVIDER_X[1], round(y_of(k), 2), 0]
        by_id[i].setdefault("initial_state", {})["vertical"] = 1 if top_is_left else -1
    columns = {}
    for i, (a, b) in across.items():          # beside the chain part spanning the same two nodes
        k = min(nodes.index(a), nodes.index(b))
        columns[k] = columns.get(k, 0) + 1
        top_is_left = nodes.index(a) < nodes.index(b)
        by_id[i]["position"] = [round(DIVIDER_X[1] + DIVIDER_X[2] * columns[k], 2), round(y_of(k), 2), 0]
        by_id[i].setdefault("initial_state", {})["vertical"] = 1 if top_is_left else -1
    # a part across the chain wired to the source: wired to the chain lead at the same node instead (the
    # same point), so its wire joins the chain beside it, not a second wire all the way to the battery
    lead_at = {}
    for k, (i, top_is_left) in enumerate(chain):
        lead_at.setdefault(nodes[k], (i, "left" if top_is_left else "right"))
        lead_at[nodes[k + 1]] = (i, "right" if top_is_left else "left")
    for c in brief.get("connections") or []:
        for end, other in (("source", "target"), ("target", "source")):
            if c.get(f"{end}_id") == source["id"] and c.get(f"{other}_id") in across:
                node = net(f"{source['id']}.{c.get(f'{end}_port')}")
                if node in lead_at:
                    c[f"{end}_id"], c[f"{end}_port"] = lead_at[node]
    source["position"] = [DIVIDER_X[0], DIVIDER_MID, 0]
    if source["type"] == "BATTERY":
        source.setdefault("initial_state", {})["upright"] = True
    formulas = [e for e in entities if e["type"] == "TEX_FORMULA"]   # never over the circuit (FORMULA_SPOTS)
    for k, f in enumerate(formulas):
        f["position"] = [*FORMULA_SPOTS[min(k, len(FORMULA_SPOTS) - 1)], 0]
    return {i for i, _ in chain} | set(across) | {source["id"]}            # its formulas may still move or shrink


# One AOP circuit drawn as in a course (the AOP run of 2026-11-07: a small AOP low on the page, two big
# supplies, its inputs' wires crossing its supply's): the AOP in the middle, its - input on top, the
# feedback resistor over it from the - input to the output, the input resistors on the left at the -
# input's height (stacked down for a summer), a source on the + input below-left, a resistor from the
# - input to 0 V upright under it, the load upright on the right; the supply that only feeds the AOP
# becomes a "+12 V" symbol on its pin, as on paper.
OPAMP_AT = (0.0, -0.4)
# A lab supply's leads come out underneath and run ~1.35 units down before they may turn: it sits that
# much over the input it feeds, so its wire turns straight into it (lower, it came up under the + input
# and touched the - input's loop).
SOURCE_LIFT = 1.4


def place_opamp(brief):
    """Lay one AOP circuit out (see above), in place. The ids laid out (empty: not one AOP circuit)."""
    entities = brief.get("entities") or []
    amps = [e for e in entities if e["type"] == "OPAMP"]
    # a basic AOP circuit only (resistors, sources, a load); a bench with a MOSFET, a sensor, a heater is
    # laid out by place_schematic (its stages in columns)
    if len(amps) != 1 or any(e["type"] in ("MOSFET", "BJT", "THERMISTOR", "POTENTIOMETER", "HEATER", "DIODE", "BREADBOARD")
                             for e in entities):
        return set()
    amp, wires = amps[0], brief.get("connections") or []
    by_id = {e["id"]: e for e in entities}
    used = {a.get("target") for a in brief.get("actions") or []} | {
        p.split(".")[0] for a in brief.get("actions") or [] for p in (a.get("target_pin_a"), a.get("target_pin_b")) if isinstance(p, str)} | {
        i for a in brief.get("actions") or [] for i in (a.get("path") or [])}
    # the supply that only feeds the AOP's pins (and 0 V) becomes a rail symbol on that pin
    for psu in [e for e in entities if e["type"] in ("POWER_SUPPLY", "BATTERY") and e["id"] not in used]:
        own = [c for c in wires if psu["id"] in (c.get("source_id"), c.get("target_id"))]
        ends = [(c["target_id"], c.get("target_port"), c.get("source_port")) if c["source_id"] == psu["id"]
                else (c["source_id"], c.get("source_port"), c.get("target_port")) for c in own]
        pins = [(o, op, mine) for o, op, mine in ends if o == amp["id"] and op in ("vcc", "gnd")]
        if len(pins) != 1 or any(o != amp["id"] and by_id.get(o, {}).get("type") not in RAIL_TYPES for o, _, _ in ends):
            continue
        _, pin, mine = pins[0]
        state = psu.get("initial_state") or {}
        volts = state.get("voltage", 12)
        sign = "+" if mine == "positive" else "−"            # its + on a pin: a positive supply; its − (on gnd): a negative one
        psu.update(type="SUPPLY_RAIL", initial_state={"label": f"{sign}{volts:g} V" if isinstance(volts, (int, float)) else "+V"})
        for c in own:
            if c in wires:
                wires.remove(c)
        wires.append({"source_id": psu["id"], "source_port": "terminal", "target_id": amp["id"], "target_port": pin})
    for bus in [e for e in entities if e["type"] == "WIRE_BUS" and e["id"] not in used]:   # a junction between two leads: one wire
        own = [c for c in wires if bus["id"] in (c.get("source_id"), c.get("target_id"))]
        if len(own) != 2:
            continue
        ends = [(c["target_id"], c.get("target_port")) if c["source_id"] == bus["id"] else (c["source_id"], c.get("source_port")) for c in own]
        for c in own:
            wires.remove(c)
        wires.append({"source_id": ends[0][0], "source_port": ends[0][1], "target_id": ends[1][0], "target_port": ends[1][1]})
        entities.remove(bus)
        brief["actions"] = [a for a in brief.get("actions") or [] if a.get("target") != bus["id"]]
    # its supply pins drawn as in a course: not wired (the run of 2026-11-08: the "+12 V" symbol under the
    # feedback resistor, the schematic too tall for the screen); the supply written under the AOP instead
    supplies = []
    for c in [c for c in wires if amp["id"] in (c.get("source_id"), c.get("target_id"))]:
        mine, (other, _) = ((c.get("source_port"), (c["target_id"], c.get("target_port"))) if c["source_id"] == amp["id"]
                            else (c.get("target_port"), (c["source_id"], c.get("source_port"))))
        rail = by_id.get(other)
        if mine in ("vcc", "gnd") and rail and rail["type"] in RAIL_TYPES and other not in used and \
                not any(other in (d.get("source_id"), d.get("target_id")) for d in wires if d is not c):
            wires.remove(c)
            supplies.append(str((rail.get("initial_state") or {}).get("label") or "0 V") if rail["type"] == "SUPPLY_RAIL" else "0 V")
    volts = sorted({v.replace("−", "-").replace(" ", "") for v in supplies} - {"0V"})   # 0 V goes without saying
    if volts:
        amp.setdefault("initial_state", {})["label"] = (
            f"±{volts[0].lstrip('+-').rstrip('V')} V" if len(volts) == 2 and volts[0].lstrip("+-") == volts[1].lstrip("+-")
            and any(v.startswith("-") for v in volts)
            else "alimentation " + " / ".join(v.replace("-", "−").rstrip("V") + " V" for v in volts))
    for g in [e for e in entities if e["type"] in RAIL_TYPES]:     # a ground or rail left wired to nothing goes
        if not any(g["id"] in (c.get("source_id"), c.get("target_id")) for c in wires):
            entities.remove(g)
            brief["actions"] = [a for a in brief.get("actions") or [] if a.get("target") != g["id"]]
    parent = {}

    def net(pin):
        parent.setdefault(pin, pin)
        while parent[pin] != pin:
            pin = parent[pin]
        return pin
    for c in wires:
        parent[net(f"{c['source_id']}.{c.get('source_port')}")] = net(f"{c['target_id']}.{c.get('target_port')}")
    for e in entities:
        if e["type"] in ("WIRE_BUS", "AMMETER"):
            parent[net(f"{e['id']}.in")] = net(f"{e['id']}.out")
    ground = {net(f"{e['id']}.terminal") for e in entities if e["type"] in ("CHASSIS_MASS", "EARTH_GROUND")}
    minus, plus, out = (net(f"{amp['id']}.{p}") for p in ("in_minus", "in_plus", "out"))
    two_leads = {e["id"]: (net(f"{e['id']}.left"), net(f"{e['id']}.right")) for e in entities
                 if e["type"] in ("RESISTOR", "THERMISTOR", "HEATER")}
    two_leads.update({e["id"]: (net(f"{e['id']}.left_terminal"), net(f"{e['id']}.right_terminal")) for e in entities if e["type"] == "LAMP"})
    two_leads.update({e["id"]: (net(f"{e['id']}.anode"), net(f"{e['id']}.cathode")) for e in entities if e["type"] in ("LED", "DIODE")})
    x0, y0 = OPAMP_AT
    feeding = [i for i, (a, b) in two_leads.items() if minus in (a, b) and not {a, b} & ({out} | ground)]
    # the signal on the + input (non-inverting, follower, comparator): + drawn on top, the feedback under
    # the AOP, the resistor to 0 V hanging from the - input; else (inverting, summer) - on top, feedback over
    plus_top = not feeding
    amp.setdefault("initial_state", {})["plus_top"] = plus_top
    ym, yp = (y0 - 0.24, y0 + 0.24) if plus_top else (y0 + 0.24, y0 - 0.24)   # the - and + inputs' heights
    placed = {amp["id"]: [x0, y0]}
    inputs = []
    for i, (a, b) in two_leads.items():
        if out in (a, b) and (b if a == out else a) in ground and minus == out:
            placed[i] = [x0 + 2.6, y0 - 1.2]                   # a follower's load (its - input is its output): on the right
            if by_id[i]["type"] in ("RESISTOR", "THERMISTOR", "HEATER"):
                by_id[i].setdefault("initial_state", {})["vertical"] = 1 if a == out else -1
        elif {a, b} == {minus, out}:
            placed[i] = [x0, y0 - 1.5 if plus_top else y0 + 1.5]          # the feedback, away from the + input's wire
        elif minus in (a, b) and (b if a == minus else a) in ground:
            placed[i] = [x0 - 1.5, y0 - 1.2] if not plus_top else [x0 - 2.0, y0 - 1.5]   # - input to 0 V, upright
            by_id[i].setdefault("initial_state", {})["vertical"] = 1 if a == minus else -1
        elif minus in (a, b):
            inputs.append((i, b if a == minus else a))
        elif out in (a, b) and (b if a == out else a) in ground:
            placed[i] = [x0 + 2.6, y0 - 1.2]                   # the load on the right, a resistor upright
            if by_id[i]["type"] in ("RESISTOR", "THERMISTOR", "HEATER"):
                by_id[i].setdefault("initial_state", {})["vertical"] = 1 if a == out else -1
    for k, (i, far) in enumerate(inputs):                    # input resistors on the left, then what feeds them
        y = ym - 3.4 * k                                     # room for a lab supply, its label and its 0 V per input
        placed[i] = [x0 - 2.4, y]
        for e in entities:
            if e["id"] in placed:
                continue
            if e["type"] == "AMMETER" and net(f"{e['id']}.out") == far:
                placed[e["id"]] = [x0 - 3.8, y]
            elif e["type"] in ("POWER_SUPPLY", "BATTERY") and net(f"{e['id']}.positive") == far:
                placed[e["id"]] = [x0 - 5.4, y + SOURCE_LIFT]   # its leads' ends at the input's height
    # a source on the + input on the left, its leads just over that input (one bend down to it)
    for e in entities:
        if e["id"] not in placed and e["type"] in ("POWER_SUPPLY", "BATTERY") and net(f"{e['id']}.positive") == plus:
            placed[e["id"]] = [x0 - 3.6, yp + SOURCE_LIFT]
    for k, f in enumerate(e for e in entities if e["type"] == "TEX_FORMULA"):   # never over the circuit
        placed[f["id"]] = list(FORMULA_SPOTS[min(k, len(FORMULA_SPOTS) - 1)])
    for i, xy in placed.items():
        by_id[i]["position"] = [round(xy[0], 2), round(xy[1], 2), 0]
    place_rails(brief, [by_id[i] for i in placed if by_id[i]["type"] != "TEX_FORMULA"])
    # the feedback wires drawn last: the input wires take the straight way first, the loop goes round them
    # (drawn first, the follower's loop went over the AOP and its + input's wire had to cross it)
    loop = {i for i, (a, b) in two_leads.items() if out in (a, b) and minus in (a, b)}
    back = lambda c: ({c["source_id"], c["target_id"]} & loop) or (c["source_id"] == c["target_id"] == amp["id"]
                                                                  and {c.get("source_port"), c.get("target_port")} == {"out", "in_minus"})
    wires.sort(key=lambda c: bool(back(c)))
    rails = {e["id"] for e in entities if e["type"] in RAIL_TYPES and any(
        e["id"] in (c.get("source_id"), c.get("target_id")) and ({c.get("source_id"), c.get("target_id")} & set(placed)) for c in wires)}
    return {i for i in placed if by_id[i]["type"] != "TEX_FORMULA"} | rails   # a formula may still move or shrink


# One transistor circuit drawn as in a course (the transistor runs of 2026-12-05: the generic columns put the LED
# right of the transistor and the return wires crossed): the transistor in the middle, the collector's load
# (LED, lamp, resistor...) upright above the collector, up to the supply; the base resistor on the left at the
# base's height, then the command; 0 V under the emitter. A battery that only feeds the circuit becomes its
# "+9 V" and 0 V symbols, as on paper (a flow along it goes from the + symbol to the 0 V one).
BJT_AT = (1.0, -1.6)
BJT_GAP = 0.3                       # between two parts of a chain (scene units)
BJT_FORMULA_SPOTS = ((-3.6, 1.7), (4.4, -0.6))
TWO_LEADS = {"RESISTOR": ("left", "right"), "THERMISTOR": ("left", "right"), "HEATER": ("left", "right"),
             "LAMP": ("left_terminal", "right_terminal"), "LED": ("anode", "cathode"), "DIODE": ("anode", "cathode"),
             "SWITCH": ("in", "out"), "AMMETER": ("in", "out"), "POTENTIOMETER": ("left", "right"),
             **{k: ("left", "right") for k in ("CAPACITOR", "INDUCTOR", "LDR", "FUSE", "CRYSTAL", "MOTOR", "BUZZER", "SPEAKER")},
             "ZENER_DIODE": ("anode", "cathode"), "PHOTODIODE": ("anode", "cathode")}
UPRIGHT = {"RESISTOR", "THERMISTOR", "HEATER", "LED", "DIODE", "POTENTIOMETER", *SYMBOL_PARTS}    # drawn turned a quarter (agent010)
VOLTS_IN = re.compile(r"(\d+(?:[.,]\d+)?)\s*V\b")


def battery_to_rails(brief, source):
    """`source` (a battery or a lab supply) replaced by one supply symbol per wire on its + and one 0 V symbol per
    wire on its −, in place; its spawns go to them, a flow's path starting / ending on it starts on the + symbol
    and ends on the 0 V one. False (nothing changed) when an action does more with it."""
    entities, wires = brief.get("entities") or [], brief.get("connections") or []
    actions = brief.get("actions") or []
    if any(a.get("target") == source["id"] and a.get("action") not in ("spawn", "fade_in") for a in actions) or any(
            source["id"] in (a.get("target_pin_a") or "", a.get("target_pin_b") or "") for a in actions):
        return False
    paths = [a for a in actions if source["id"] in (a.get("path") or [])]
    if any(a["path"].count(source["id"]) > 2 or source["id"] in a["path"][1:-1] for a in paths):
        return False
    state = source.get("initial_state") or {}
    volts = state.get("voltage")
    if not isinstance(volts, (int, float)):
        m = VOLTS_IN.search(str(state.get("label") or ""))
        volts = float(m.group(1).replace(",", ".")) if m else None
    plus_label = f"+{volts:g} V" if isinstance(volts, (int, float)) else "+V"
    spawn = next((a for a in actions if a.get("target") == source["id"] and a.get("action") == "spawn"), None)
    made = {"positive": [], "negative": []}
    for k, c in enumerate([c for c in wires if source["id"] in (c.get("source_id"), c.get("target_id"))], start=1):
        end = "source" if c["source_id"] == source["id"] else "target"
        pole = c.get(f"{end}_port")
        if pole not in made:
            return False
        rail = {"id": f"{source['id']}_{'p' if pole == 'positive' else 'g'}{k}", "position": [0, 0, 0],
                "type": "SUPPLY_RAIL" if pole == "positive" else "CHASSIS_MASS",
                "initial_state": {"label": plus_label if pole == "positive" else "0 V"}}
        entities.append(rail)
        c[f"{end}_id"], c[f"{end}_port"] = rail["id"], "terminal"
        made[pole].append((rail["id"], c[f"{'target' if end == 'source' else 'source'}_id"]))
        if spawn:
            actions.append({**spawn, "target": rail["id"]})
    for a in paths:
        path = a["path"]
        if path[0] == source["id"] and len(path) > 1:
            path[0] = next((r for r, other in made["positive"] if other == path[1]), made["positive"][0][0] if made["positive"] else path[0])
        if path[-1] == source["id"] and len(path) > 1:
            path[-1] = next((r for r, other in made["negative"] if other == path[-2]), made["negative"][0][0] if made["negative"] else path[-1])
    entities.remove(source)
    brief["actions"] = [a for a in actions if a.get("target") != source["id"]]
    return True


def place_bjt(brief):
    """Lay one transistor circuit out (see above), in place. The ids laid out (empty: not one BJT circuit)."""
    entities = brief.get("entities") or []
    bjts = [e for e in entities if e["type"] == "BJT"]
    if len(bjts) != 1 or any(e["type"] in ("OPAMP", "MOSFET", "BREADBOARD") for e in entities):
        return set()
    t = bjts[0]
    for source in [e for e in entities if e["type"] in ("BATTERY", "POWER_SUPPLY")]:
        battery_to_rails(brief, source)
    entities, wires = brief.get("entities") or [], brief.get("connections") or []
    by_id = {e["id"]: e for e in entities}
    parent = {}

    def net(pin):
        parent.setdefault(pin, pin)
        while parent[pin] != pin:
            pin = parent[pin]
        return pin
    for c in wires:
        parent[net(f"{c['source_id']}.{c.get('source_port')}")] = net(f"{c['target_id']}.{c.get('target_port')}")
    for e in entities:
        if e["type"] == "WIRE_BUS":
            parent[net(f"{e['id']}.in")] = net(f"{e['id']}.out")
    leads = {e["id"]: TWO_LEADS[e["type"]] for e in entities if e["type"] in TWO_LEADS}
    placed, used = {t["id"]: list(BJT_AT)}, {t["id"]}

    def chain(start):
        """[(id, near port, far port)] of the parts in series from the net `start`, until a branch or a source."""
        out, here = [], start
        for _ in range(4):
            nxt = [(i, a, b) if net(f"{i}.{a}") == here else (i, b, a) for i, (a, b) in leads.items()
                   if i not in used and here in (net(f"{i}.{a}"), net(f"{i}.{b}"))]
            if len(nxt) != 1:
                break
            used.add(nxt[0][0])
            out.append(nxt[0])
            here = net(f"{nxt[0][0]}.{nxt[0][2]}")
        return out, here
    tx, ty = BJT_AT
    pnp = (t.get("initial_state") or {}).get("polarity") == "pnp"
    up_port, down_port = ("emitter", "collector") if pnp else ("collector", "emitter")   # a PNP's emitter on top
    x = tx + port_offset("BJT", "collector")[0]

    def stack(start, end_y, sign):
        """The chain from the net `start`, upright, one part after the other going up (sign 1) or down (-1)."""
        for i, near, far in chain(start)[0]:
            kind = by_id[i]["type"]
            w, h = SHAPES.get(kind, (140, 60))
            if kind in UPRIGHT:
                # 1: its first lead on top; the far lead goes away from the transistor
                way = 1 if (far == leads[i][0]) == (sign > 0) else -1
                by_id[i].setdefault("initial_state", {})["vertical"] = way
                size = w / UNIT
                # turned a quarter, its leads' height in the drawing becomes a sideways offset (an LED's at 57 %)
                shift = (PORT_AT.get(kind, {}).get(near, (0, .5))[1] - .5) * h / UNIT
                placed[i] = [x + shift if way == 1 else x - shift, end_y + sign * (BJT_GAP + size / 2)]
            else:
                size = h / UNIT
                placed[i] = [x - port_offset(kind, near)[0], end_y + sign * (BJT_GAP + size / 2)]
            end_y = placed[i][1] + sign * size / 2
    stack(net(f"{t['id']}.{up_port}"), ty + port_offset("BJT", "collector")[1], 1)       # the load, up to the supply
    stack(net(f"{t['id']}.{down_port}"), ty + port_offset("BJT", "emitter")[1], -1)      # down to 0 V
    # the command, on the left at the base's height
    left, y = tx + port_offset("BJT", "base")[0], ty
    base_parts, end = chain(net(f"{t['id']}.base"))
    for i, near, far in base_parts:
        kind = by_id[i]["type"]
        w, _ = SHAPES.get(kind, (140, 60))
        dy = port_offset(kind, near)[1]
        placed[i] = [left - BJT_GAP - 0.2 - w / UNIT / 2, y - dy]
        left = placed[i][0] - w / UNIT / 2
    for e in entities:                     # a lab supply left as it is (its voltage is acted on): at the chain's end
        if e["id"] not in placed and e["type"] in ("POWER_SUPPLY", "BATTERY") and end == net(f"{e['id']}.positive"):
            placed[e["id"]] = [left - 0.4 - SHAPES[e["type"]][0] / UNIT / 2, y + SOURCE_LIFT]
    for k, f in enumerate(e for e in entities if e["type"] == "TEX_FORMULA"):
        placed[f["id"]] = list(BJT_FORMULA_SPOTS[min(k, len(BJT_FORMULA_SPOTS) - 1)])
    for i, xy in placed.items():
        by_id[i]["position"] = [round(xy[0], 2), round(xy[1], 2), 0]
    parts = [by_id[i] for i in placed if by_id[i]["type"] != "TEX_FORMULA"]
    place_rails(brief, parts)
    rails = {e["id"] for e in entities if e["type"] in RAIL_TYPES and any(
        e["id"] in (c.get("source_id"), c.get("target_id")) and ({c.get("source_id"), c.get("target_id")} & set(placed))
        for c in wires)}
    return {e["id"] for e in parts} | rails


# A measuring bench (2026-12-05): a FUNCTION_GENERATOR and/or an OSCILLOSCOPE with a few parts between (an RC,
# RL or RLC filter). The generator on the left, high; the parts in series from its output along one row, left to
# right, the last one going down to 0 V (the filter's output node is then before it: an RC low-pass's C, a
# high-pass's R); the scope on the right, its jacks under it.
BENCH_GBF, BENCH_SCOPE, BENCH_ROW, BENCH_START = (-5.0, 1.3), (4.5, 0.9), -1.3, -3.7


def place_bench(brief):
    """Lay a bench out (see above), in place. The ids laid out (empty: not a bench)."""
    entities = brief.get("entities") or []
    gens = [e for e in entities if e["type"] == "FUNCTION_GENERATOR"]
    scopes = [e for e in entities if e["type"] == "OSCILLOSCOPE"]
    if len(gens) > 1 or len(scopes) > 1 or not (gens or scopes) or any(
            e["type"] in ("OPAMP", "MOSFET", "BJT", "BREADBOARD", "NE555", "D_FLIPFLOP") for e in entities):
        return set()
    wires = brief.get("connections") or []
    by_id = {e["id"]: e for e in entities}
    parent = {}

    def net(pin):
        parent.setdefault(pin, pin)
        while parent[pin] != pin:
            pin = parent[pin]
        return pin
    for c in wires:
        parent[net(f"{c['source_id']}.{c.get('source_port')}")] = net(f"{c['target_id']}.{c.get('target_port')}")
    leads = {e["id"]: TWO_LEADS[e["type"]] for e in entities if e["type"] in TWO_LEADS}
    grounds = {net(f"{e['id']}.terminal") for e in entities if e["type"] in ("CHASSIS_MASS", "EARTH_GROUND")}
    placed, used = {}, set()
    if gens:
        placed[gens[0]["id"]] = list(BENCH_GBF)
        grounds.add(net(f"{gens[0]['id']}.ground"))
    if scopes:
        placed[scopes[0]["id"]] = list(BENCH_SCOPE)
        grounds.add(net(f"{scopes[0]['id']}.ground"))
    # the series parts from the generator's output (else from what the scope's ch1 reads)
    here = net(f"{gens[0]['id']}.out") if gens else net(f"{scopes[0]['id']}.ch1")
    series = []
    for _ in range(5):
        nxt = [(i, a, b) if net(f"{i}.{a}") == here else (i, b, a) for i, (a, b) in leads.items()
               if i not in used and here in (net(f"{i}.{a}"), net(f"{i}.{b}"))]
        if len(nxt) != 1:
            break
        used.add(nxt[0][0])
        series.append(nxt[0])
        here = net(f"{nxt[0][0]}.{nxt[0][2]}")
        if here in grounds:
            break
    x = BENCH_START
    for k, (i, near, far) in enumerate(series):
        kind = by_id[i]["type"]
        w, h = SHAPES.get(kind, (140, 60))
        shunt = k == len(series) - 1 and net(f"{i}.{far}") in grounds and len(series) > 1
        if shunt and kind in UPRIGHT:                # down to 0 V from the row
            way = 1 if near == leads[i][0] else -1   # its near lead on top
            by_id[i].setdefault("initial_state", {})["vertical"] = way
            shift = (PORT_AT.get(kind, {}).get(near, (0, .5))[1] - .5) * h / UNIT
            placed[i] = [x + 0.5 + (shift if way == 1 else -shift), BENCH_ROW - 0.35 - w / UNIT / 2]
        else:
            dy = port_offset(kind, near)[1]
            placed[i] = [x + 0.45 + w / UNIT / 2, BENCH_ROW - dy]
            x = placed[i][0] + w / UNIT / 2
    for i, xy in placed.items():
        by_id[i]["position"] = [round(xy[0], 2), round(xy[1], 2), 0]
    parts = [by_id[i] for i in placed]
    place_rails(brief, parts)
    rails = {e["id"] for e in entities if e["type"] in RAIL_TYPES and any(
        e["id"] in (c.get("source_id"), c.get("target_id")) and ({c.get("source_id"), c.get("target_id")} & set(placed))
        for c in wires)}
    return set(placed) | rails


# A resistor has no direction: wired left lead to what is on its right (the AOP run of 2026-11-08: Rf's
# left lead on the output, its right lead on the - input), its two wires cross over it. Once the parts
# are placed, such a part has its leads swapped (in the wires and the measures).
TURNABLE = ("RESISTOR", "THERMISTOR", "HEATER", "LAMP", "INDUCTOR", "LDR", "FUSE", "CRYSTAL")   # no direction
LEADS = {"LAMP": ("left_terminal", "right_terminal")}


def orient_parts(brief):
    """Swap the leads of a horizontal resistor whose left lead goes to the right (see above), in place.
    Returns the ids turned."""
    from app.models.visual_brief_schema import scene_point
    entities = brief.get("entities") or []
    at = {e["id"]: scene_point(e.get("position"))[0] for e in entities}
    kinds = {e["id"]: e["type"] for e in entities}
    wires, turned = brief.get("connections") or [], []
    for e in entities:
        if e["type"] not in TURNABLE or (e.get("initial_state") or {}).get("vertical"):
            continue
        left, right = LEADS.get(e["type"], ("left", "right"))
        def partners(port):                    # where the leads it is wired to are (their part's x and the pin's offset)
            xs = []
            for c in wires:
                for mine, other in (("source", "target"), ("target", "source")):
                    if c[f"{mine}_id"] == e["id"] and c.get(f"{mine}_port") == port and c[f"{other}_id"] in at:
                        xs.append(at[c[f"{other}_id"]] + port_offset(kinds.get(c[f"{other}_id"], ""), c.get(f"{other}_port"))[0])
            return sum(xs) / len(xs) if xs else None
        lx, rx = partners(left), partners(right)
        if lx is None or rx is None or lx <= rx:
            continue
        swap = {left: right, right: left}
        for c in wires:
            for end in ("source", "target"):
                if c[f"{end}_id"] == e["id"] and c.get(f"{end}_port") in swap:
                    c[f"{end}_port"] = swap[c[f"{end}_port"]]
        for a in brief.get("actions") or []:
            for key in ("target_pin_a", "target_pin_b"):
                pin = a.get(key)
                if isinstance(pin, str) and pin.rsplit(".", 1)[0] == e["id"] and pin.rsplit(".", 1)[-1] in swap:
                    a[key] = f"{e['id']}.{swap[pin.rsplit('.', 1)[-1]]}"
        turned.append(e["id"])
    return turned


def solve_layout(brief, corrections, template="circuit"):
    """Make the brief's layout feasible (see the module's docstring). Edits `brief` in place, adds a
    line to `corrections` for each change, and returns the conflicts it could not resolve.
    `template`: the scene's layout template (agent010's page). Only "circuit" has the instrument
    column (elsewhere status badges and counters make a row under the titles): nothing is squeezed
    to its left. On a "comparison", a thing never leaves its panel (A: x < 0, B: x > 0): a move that
    would take it across is undone."""
    where = f"scene {brief['scene_id']}"
    with_program(brief)
    split_rails(brief)
    # a panel page keeps each circuit in its panel: the layouts "as on paper" (place_bjt, place_schematic...) are
    # drawn for the whole screen (the electronics runs of 2026-12-05: a BJT and a MOSFET circuit, one per panel,
    # each laid across both; a BJT circuit in panel B squeezed under both)
    panel = template in ("comparison", "myth_reveal")
    designed = None if panel else (place_opamp(brief) or place_bjt(brief) or place_bench(brief) or place_divider(brief))   # laid out as on paper: they stay as they are
    if not designed and not panel:
        place_schematic(brief)
    for part in orient_parts(brief):
        corrections.append(f"{where}: layout: {part} turned round (its left lead went to the right)")
    overlay = brief.get("text_overlay") or {}
    header = HEADER_WITH_SUBTITLE if overlay.get("subtitle") else HEADER
    column = uses_column(brief) and template == "circuit"
    before = {e["id"]: e["position"] for e in brief["entities"]}
    right = COLUMN_LEFT - 24 if column else SCREEN_W
    ids = {e["id"] for e in brief["entities"]}
    graph_count = sum(e["type"] == "AXES_GRAPH" or own_axes(e, ids) for e in brief["entities"])

    items, curves, instruments = {}, [], []
    for entity in brief["entities"]:
        if ComponentType(entity["type"]) in INSTRUMENT_TYPES or is_status_annotation(entity):
            instruments.append(entity)            # in the column: never near a wire
        elif entity["type"] == "CURVE_PLOT" and not own_axes(entity, ids):
            curves.append(entity)                 # drawn on its axes: it goes where they go
        else:
            items[entity["id"]] = Item(entity, graph_count, brief["connections"])
            items[entity["id"]].designed = entity["id"] in (designed or ())
    graph_home = {i: (it.x, it.y) for i, it in items.items() if it.type == "AXES_GRAPH"}
    for item in items.values():
        item.limits = (0, header, right, SCREEN_H)

    place_instruments(instruments, column, where, corrections)
    if column:
        squeeze(items, right, where, corrections)
    sanitize_arrows(brief, items, where, corrections)
    target_first_timing(brief, {a.id: a.anchor for a in items.values() if a.arrow and a.tip_is_position and a.anchor},
                        where, corrections)
    band_formulas(items, header, right, where, corrections)
    clear_title_zone(items, header, right, where, corrections)
    choose_sides(items, header, right, where, corrections)
    for _ in range(3):                    # components moved: badges may need another side, and so on
        resolve_collisions(items, header, right, where, corrections)
        if not choose_sides(items, header, right, where, corrections):
            break

    for item in items.values():
        if item.moved():
            position = to_scene(item.x, item.y)
            side = lambda p: scene_point(p)[0] < 0
            if template in ("comparison", "myth_reveal") and side(position) != side(before[item.id]):
                corrections.append(f"{where}: layout: {item.id} kept in its panel (the move would cross to the other one)")
                continue
            item.entity["position"] = position
    for curve in curves:                          # a curve keeps its axes' position
        axes = items.get((curve.get("initial_state") or {}).get("axes"))
        if axes is not None and axes.id in graph_home and axes.moved():
            curve["position"] = axes.entity["position"]
    return verify(items, header, right, where)


def place_instruments(instruments, column, where, corrections):
    if not column:
        return
    for i, entity in enumerate(instruments):
        target = [COLUMN_SCENE_X, round(COLUMN_TOP - i * COLUMN_STEP, 2), 0]
        if list(scene_point(entity["position"])) + [0] != target:
            entity["position"] = target
            what = "status badge" if is_status_annotation(entity) else "instrument"
            corrections.append(f"{where}: layout: {entity['id']} ({what}) moved to the instrument column")


def squeeze(items, right, where, corrections):
    """A component reaching into the column: the whole diagram is scaled into the main area, shape
    kept (arrows follow their targets: only components count)."""
    if all(it.drawn_box()[2] <= right for it in items.values() if not it.arrow):
        return
    scale = (MAIN_X[1] - MAIN_X[0]) / (FULL_X[1] - FULL_X[0])
    for it in items.values():
        it.x, it.y = grid(MAIN_X[0] + (min(max(it.x, FULL_X[0]), FULL_X[1]) - FULL_X[0]) * scale, it.y)
    corrections.append(f"{where}: layout: diagram squeezed into the left part (instrument column on the right)")


def remove_entity(brief, entity_id):
    """Take an entity out of the brief, with every action and wire that uses it."""
    brief["entities"] = [e for e in brief["entities"] if e["id"] != entity_id]
    brief["actions"] = [a for a in brief["actions"]
                        if a.get("target") != entity_id and entity_id not in (a.get("path") or [])]
    brief["connections"] = [c for c in brief["connections"] if entity_id not in (c["source_id"], c["target_id"])]


def sanitize_arrows(brief, items, where, corrections):
    """Every arrow must point at something real (see the module's docstring)."""
    solids = [it for it in items.values() if not it.arrow]
    arrows = sorted((it for it in items.values() if it.arrow), key=lambda it: it.type != "ARROW_ANNOTATION")
    for arrow in arrows:
        if arrow.length < MIN_ARROW_PX:
            remove_entity(brief, arrow.id)
            del items[arrow.id]
            corrections.append(f"{where}: layout: removed {arrow.id} (an arrow under {MIN_ARROW_PX} px)")
            continue
        (sx, sy), (ex, ey) = arrow.ends()
        point = (ex, ey) if arrow.tip_is_position else (sx, sy)   # the end that must touch something
        named = items.get((arrow.entity.get("initial_state") or {}).get("target"))
        if arrow.tip_is_position and named is not None and not named.arrow:   # it says what it points at
            if distance_to_box(point, named.drawn_box()) > SNAP_PX:
                land_tip(arrow, named)
                corrections.append(f"{where}: layout: {arrow.id} snapped to its target {named.id}")
            arrow.anchor = named.id
            continue
        reach = (lambda s: s.drawn_box()) if arrow.tip_is_position else (lambda s: s.shape_box())   # a badge may point at a label
        touching = [s for s in solids if distance_to_box(point, reach(s)) <= SNAP_PX]
        if touching:
            arrow.anchor = min(touching, key=lambda s: distance_to_box(point, reach(s))).id
            continue
        if not arrow.tip_is_position:              # a force may start where other forces start
            shared = [o for o in arrows if o is not arrow and not o.tip_is_position and o.id in items
                      and math.hypot(o.x - arrow.x, o.y - arrow.y) <= SNAP_PX]
            if shared:
                arrow.anchor = shared[0].anchor
                continue
        if not solids:
            if arrow.tip_is_position or len(items) > 1:
                remove_entity(brief, arrow.id)
                del items[arrow.id]
                corrections.append(f"{where}: layout: removed {arrow.id} (it points at nothing)")
            continue                               # a lone vector is the scene's subject: kept
        target = min(solids, key=lambda s: distance_to_box(point, s.shape_box()))
        if arrow.tip_is_position:
            land_tip(arrow, target)
        else:                                      # a force starts at the object's centre
            box = target.shape_box()
            arrow.x, arrow.y = grid((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        arrow.anchor = target.id
        corrections.append(f"{where}: layout: {arrow.id} pointed at empty space; snapped to {target.id}")


def annotation_targets(brief):
    """{annotation id: id of the entity it points at}, before any layout: its initial_state "target"
    when that names an entity, else the component whose drawing its tip touches (SNAP_PX). Status
    badges point at nothing."""
    ids = {e["id"] for e in brief["entities"]}
    solids = [Item(e, 1, brief["connections"]) for e in brief["entities"]
              if e["type"] not in ARROW_TYPES + ("CURVE_PLOT",) and ComponentType(e["type"]) not in INSTRUMENT_TYPES]
    targets = {}
    for entity in brief["entities"]:
        if entity["type"] != "ARROW_ANNOTATION" or is_status_annotation(entity):
            continue
        named = (entity.get("initial_state") or {}).get("target")
        if named in ids and named != entity["id"]:
            targets[entity["id"]] = named
            continue
        tip = to_px(entity["position"])
        near = sorted((distance_to_box(tip, s.shape_box()), s.id) for s in solids)
        if near and near[0][0] <= SNAP_PX:
            targets[entity["id"]] = near[0][1]
    return targets


def spawn_time(brief, entity_id):
    """When an entity appears: its first spawn, else 0 (there from the start)."""
    times = [a["at"] for a in brief["actions"] if a.get("action") == "spawn" and a.get("target") == entity_id
             and isinstance(a.get("at"), (int, float))]
    return min(times) if times else 0.0


def target_first_timing(brief, targets, where, corrections):
    """Target first: an annotation never appears before what it points at. Its spawn moves to its
    target's (both appear together; one is added if it had none); a fade_out that would now come
    less than MIN_SHOWN_SEC after it is dropped (it stays to the end of the scene)."""
    changed = False
    for arrow_id, target_id in targets.items():
        target_at = spawn_time(brief, target_id)
        if spawn_time(brief, arrow_id) >= target_at:
            continue
        spawns = [a for a in brief["actions"] if a.get("action") == "spawn" and a.get("target") == arrow_id]
        for action in spawns:
            action["at"] = max(action["at"], target_at)
        if not spawns:
            brief["actions"].append({"at": target_at, "action": "spawn", "target": arrow_id})
        brief["actions"] = [a for a in brief["actions"] if not (a.get("action") == "fade_out" and a.get("target") == arrow_id
                                                                and a.get("at", 0) < target_at + MIN_SHOWN_SEC)]
        corrections.append(f"{where}: timing: {arrow_id} now appears with {target_id} at {target_at} s "
                           f"(it pointed at it before it was there)")
        changed = True
    if changed:
        brief["actions"].sort(key=lambda a: a.get("at", 0))    # stable: same-time actions keep their order


def land_tip(arrow, target):
    """Put an annotation's tip TIP_GAP px off the side of `target`'s drawing that the arrow comes from
    (from below, off its label: it hangs under the drawing; as agent010)."""
    box, (dx, dy) = (target.drawn_box() if arrow.direction[1] < -0.5 else target.shape_box()), arrow.direction
    reach = abs(dx) * (box[2] - box[0]) / 2 + abs(dy) * (box[3] - box[1]) / 2 + TIP_GAP
    arrow.x, arrow.y = grid((box[0] + box[2]) / 2 - dx * reach, (box[1] + box[3]) / 2 - dy * reach)


def flipped(value):
    """The opposite direction, written the way the brief wrote it."""
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return [-float(value[0]), -float(value[1])]
    return {"UP": "DOWN", "DOWN": "UP", "LEFT": "RIGHT", "RIGHT": "LEFT"}.get(str(value).upper(), "UP")


def band_formulas(items, header, right, where, corrections):
    """Formula cards stacked in one column -> a balanced horizontal band under the title."""
    formulas = [it for it in items.values() if it.type == "TEX_FORMULA"]
    stacked = any(min(a.box()[2], b.box()[2]) > max(a.box()[0], b.box()[0])
                  for i, a in enumerate(formulas) for b in formulas[i + 1:])
    if len(formulas) < 2 or not stacked:
        return
    rows, row, width = [], [], 0
    available = right - 2 * EDGE
    for it in sorted(formulas, key=lambda it: it.x):
        w = it.box()[2] - it.box()[0]
        if row and width + BAND_GAP_X + w > available:
            rows.append(row)
            row, width = [], 0
        width += (BAND_GAP_X if row else 0) + w
        row.append(it)
    rows.append(row)
    top = header + BAND_TOP_BELOW_HEADER
    for row in rows:
        widths = [it.box()[2] - it.box()[0] for it in row]
        height = max(it.box()[3] - it.box()[1] for it in row)
        x = (right - (sum(widths) + BAND_GAP_X * (len(row) - 1))) / 2
        for it, w in zip(row, widths):
            shift(items, it, x + w / 2, top + height / 2)
            it.band = True
            x += w + BAND_GAP_X
        top += height + BAND_GAP_Y
    corrections.append(f"{where}: layout: {len(formulas)} stacked formulas put side by side in a band under the title")


def attached(items, item):
    """The arrows that point at `item` (they move with it)."""
    return [a for a in items.values() if a.arrow and a.anchor == item.id]


def shift(items, item, x, y):
    """Put a component at (x, y); the arrows pointing at it follow."""
    x, y = grid(x, y)
    dx, dy = x - item.x, y - item.y
    item.x, item.y = x, y
    for arrow in attached(items, item):
        arrow.x, arrow.y = grid(arrow.x + dx, arrow.y + dy)


def move(items, item, x, y, header, right):
    """shift(), kept inside the frame and below the title zone (1 px inside: the grid may round 0.7 px)."""
    box = item.drawn_box()
    half_w, half_h = (box[2] - box[0]) / 2 + 1, (box[3] - box[1]) / 2 + 1
    shift(items, item, min(max(x, EDGE + half_w), right - EDGE - half_w),
          min(max(y, header + half_h), SCREEN_H - EDGE - half_h))


def clear_title_zone(items, header, right, where, corrections):
    """Nothing above the title line. An annotation coming down into its target from the title zone
    comes from the other side instead; then a component goes down with its arrows until the
    highest of them clears it (cards of the band stay in it)."""
    for arrow in [a for a in items.values() if a.arrow and a.anchor and a.tip_is_position]:
        if arrow.box()[1] < header:
            state = arrow.entity.setdefault("initial_state", {})
            state["direction"] = flipped(state.get("direction", "DOWN"))
            arrow.direction = screen_direction(state["direction"])
            land_tip(arrow, items[arrow.anchor])
            corrections.append(f"{where}: layout: {arrow.id} turned round (it reached into the title zone)")
    for item in [it for it in items.values() if not (it.arrow and it.anchor) and not it.band]:
        top = min([item.drawn_box()[1]] + [a.box()[1] for a in attached(items, item)])
        if top < header:
            move(items, item, item.x, item.y + header - top + SLACK, header, right)
            corrections.append(f"{where}: layout: {item.id} moved down out of the title zone")


def fixed(item):
    """Band cards, arrows with an anchor and a schematic laid out as on paper never move by themselves."""
    return item.band or (item.arrow and item.anchor is not None) or getattr(item, "designed", False)


def related(a, b):
    """An arrow touches what it points at, and forces from the same object may cross: not collisions.
    Two annotation badges on one target are (they would cover each other)."""
    return (a.anchor == b.id or b.anchor == a.id
            or (a.anchor is not None and a.anchor == b.anchor and not (a.tip_is_position or b.tip_is_position)))


SIDES = ("DOWN", "UP", "LEFT", "RIGHT")
OPPOSITE = {"DOWN": "UP", "UP": "DOWN", "LEFT": "RIGHT", "RIGHT": "LEFT"}


def side_name(value):
    """The one of SIDES nearest to a direction ("DOWN" or [dx, dy])."""
    dx, dy = screen_direction(value)
    return max(SIDES, key=lambda name: dx * screen_direction(name)[0] + dy * screen_direction(name)[1])


def choose_sides(items, header, right, where, corrections):
    """Each annotation badge on the side of its target where it is clear: inside the frame, below
    the title, out of the column, off the other components and badges. The brief's side first, then
    the opposite one, then the two others (agent010 makes the same choice on the real boxes)."""
    notes = [a for a in items.values() if a.arrow and a.tip_is_position and a.anchor in items]
    solids = [it for it in items.values() if not it.arrow]
    placed, changed = [], False
    for note in notes:
        target = items[note.anchor]
        state = note.entity.setdefault("initial_state", {})
        current = side_name(state.get("direction", "DOWN"))
        options = [current, OPPOSITE[current]] + [n for n in SIDES if n not in (current, OPPOSITE[current])]

        def cost(name):
            note.direction = screen_direction(name)
            land_tip(note, target)
            box = note.box()
            outside = box[1] < header or box[0] < EDGE or box[2] > right - EDGE or box[3] > SCREEN_H - EDGE
            return (10000 * outside + 1000 * sum(collide(box, o.drawn_box(), GAP / 2) for o in solids if o is not target)
                    + 1000 * sum(collide(box, p, GAP / 2) for p in placed))

        costs = {name: cost(name) for name in options}
        best = min(options, key=lambda name: (costs[name], options.index(name)))
        note.direction = screen_direction(best)
        land_tip(note, target)
        placed.append(note.box())
        if best != current:
            state["direction"] = best
            corrections.append(f"{where}: layout: {note.id} goes on the {best.lower()} side of {target.id} (clear there)")
            changed = True
    return changed


def mover(items, item):
    """What moves when `item` must: an annotation's target (the annotation follows it), else itself."""
    return items[item.anchor] if item.arrow and item.tip_is_position and item.anchor in items else item


def resolve_collisions(items, header, right, where, corrections):
    """Push overlapping boxes apart along the axis of least overlap (away from the band: down). An
    annotation in the way moves with its target, so it never pins a component against the frame."""
    reported = set()
    for _ in range(40):
        changed = False
        values = list(items.values())
        for i, a in enumerate(values):
            for b in values[i + 1:]:
                ma, mb = mover(items, a), mover(items, b)
                if ma is mb or related(a, b) or (fixed(ma) and fixed(mb)):
                    continue
                A, B = a.box(), b.box()
                ox, oy = overlap(A, B, GAP)
                if ox <= 0 or oy <= 0:
                    continue
                band = a.band or b.band
                axis = 1 if band else (0 if ox <= oy else 1)
                need = (oy if axis else ox) + SLACK
                sign = 1 if ((B[1] + B[3] - A[1] - A[3]) if axis else (B[0] + B[2] - A[0] - A[2])) >= 0 else -1
                if band:                            # the other one goes below the band
                    sign = 1 if a.band else -1
                # Share of the move: a fixed one does not move; a graph only for another graph.
                if fixed(ma) or (ma.type == "AXES_GRAPH" and mb.type != "AXES_GRAPH"):
                    share_a = 0.0
                elif fixed(mb) or (mb.type == "AXES_GRAPH" and ma.type != "AXES_GRAPH"):
                    share_a = 1.0
                else:
                    share_a = 0.5
                def push(item, amount):             # how far it really went (the frame may stop it)
                    before = (item.x, item.y)[axis]
                    move(items, item, item.x + (0 if axis else amount), item.y + (amount if axis else 0), header, right)
                    return abs((item.x, item.y)[axis] - before)
                plan = ((ma, share_a, -sign), (mb, 1 - share_a, sign))
                left = need
                for item, share, direction in plan:
                    if share and not fixed(item):
                        left -= push(item, direction * need * share)
                for item, share, direction in plan:  # what the frame stopped, the other one does (even a graph)
                    if left > 0.5 and not fixed(item):
                        left -= push(item, direction * left)
                for item, other in ((ma, b), (mb, a)):
                    if item.id not in reported and not fixed(item) and item.moved():
                        reported.add(item.id)
                        corrections.append(f"{where}: layout: {item.id} moved apart from {other.id} (boxes overlapped)")
                changed = True
        if not changed:
            break


def verify(items, header, right, where):
    """What still overlaps, sits in the title zone or leaves the frame (empty list = certified)."""
    conflicts = []
    values = list(items.values())
    for item in values:
        box = item.drawn_box()
        if box[1] < header - 0.5:
            conflicts.append(f"{where}: {item.id} enters the title zone (top at {box[1]:.0f} px < {header} px)")
        if box[0] < -0.5 or box[2] > SCREEN_W + 0.5 or box[3] > SCREEN_H + 0.5:
            conflicts.append(f"{where}: {item.id} leaves the frame")
        if not item.arrow and box[2] > right + 0.5:
            conflicts.append(f"{where}: {item.id} reaches into the instrument column")
    for i, a in enumerate(values):
        for b in values[i + 1:]:
            designed = getattr(a, "designed", False) and getattr(b, "designed", False)   # laid out together: they touch
            if not related(a, b) and not designed and collide(a.box(), b.box()):
                conflicts.append(f"{where}: {a.id} overlaps {b.id}")
    return conflicts
