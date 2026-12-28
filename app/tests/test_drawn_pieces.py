"""
Check the drawn pieces (app/pieces/, 2026-12-05: the economics, physics, maths and German objects of the roadmap):
  1. each example passes the schema, a wrong one is refused, agent004 offers every piece
  2. the figures worked out are right (equilibrium, tax, break-even, lens image, Snell, P = nRT/V, fringes, Doppler,
     Balmer lines, polygon area, complex product, determinant, declension, conjugation...)
  3. every piece drawn on a page: all its layers in by the end, nothing overlapping; a still of each in
     app/media/test_drawn/ (`--only KIND` for one)
Prints PASS or FAIL per case. Case 3 needs Playwright + Chromium (as agent010).

  .venv/bin/python app/tests/test_drawn_pieces.py
"""

import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.agent import agent004_visualbriefgenerator as agent004         # noqa: E402
from app.agent import agent010_html_renderer as renderer                # noqa: E402
from app.layout_solver import solve_layout                              # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief             # noqa: E402
from app.pieces import DRAWN, german                                    # noqa: E402

OUT = os.path.join(ROOT, "app", "media", "test_drawn")

EXAMPLES = {
    "CANNON": {"speeds": [4, 6]}, "PUSH": {"kind": "masses", "force": 20, "masses": [5, 20], "time": 2}, "ENERGY_TRACK": {"height": 10, "second": 6, "lost": 20},
    "DEPTH_PRESSURE": {"depths": [0, 10, 20]}, "FLOAT": {"objects": [{"label": "Bois", "density": 600}, {"label": "Acier", "density": 7850}]},
    "MAGNIFIER": {"kind": "closer", "distances": [50, 25, 5]},
    "HEAT_FLOW": {"hot": 80, "cold": 20, "hot_name": "Café", "cold_name": "Lait"},
    "AMOUNT_SPLIT": {"total": 2500, "whole": "Salaire brut", "parts": [{"label": "Cotisations", "value": 550}, {"label": "Impôt", "value": 60}], "left": "Net versé"},
    "BASKET": {"money": 100, "price": 20, "item": "paniers", "rate": 5, "years": [0, 5, 10]}, "LOAN": {"amount": 10000, "rate": 5, "years": 5},
    "PERCENT_STEPS": {"start": 100, "changes": [20, -20]}, "MEAN_MEDIAN": {"values": [1500, 1700, 1800, 2000, 2500], "newcomer": 100000}, "LOAN_MONEY": {"amount": 10000, "name": "Léa"},
    "TRANSISTOR_TAP": {"input": 0.01, "gain": 100}, "WEIGHTLESS": {"mass": 60}, "ANGLE_SUM": {"angles": [60, 50]}, "RATE_CHAIN": {"rates": [1, 2], "margin": 3, "amount": 1000}, "SQUARES_SUM": {"legs": [3, 4], "unit": "cm"}, "DOUBLING": {"factor": 2, "times": 8, "far": 64, "thing": "grains", "each": "case"},
    "MAXWELL_RULES": {"lit": [1, 2]}, "MATRIX_INVERSE": {"kind": "undo"}, "FIELD_BOX": {"kind": "electric"}, "FIELD_SOURCES": {"kind": "charge"}, "MAGNET_COIL": {"kind": "move"}, "CAPACITOR_FIELD": {"kind": "charge"}, "LIGHT_WAVE": {"kind": "chain"},
    "PAIRS": {"few": 4, "people": 23}, "MONEY_PRINT": {"goods": 5, "money": 100, "times": 2}, "SKY_LIGHT": {"kind": "day"}, "MEMORY_LOOP": {"upto": 4}, "SOUND_STEPS": {"bits": 4}, "HIGH_LOW": {"low": 200, "high": 800}, "HEAT_PUMP": {"upto": 6}, "EARDRUM": {"depth": 2}, "LIGHT_LIMIT": {"kind": "pushes"}, "TWO_FIELDS": {"kind": "rest"}, "RAINDROP": {"upto": 6}, "PIXEL_MIX": {"upto": 5}, "RECTIFIER": {"voltage": 12}, "THREE_DOORS": {"upto": 4}, "EVAPORATION": {"from": 33, "to": 30}, "TIDE_PULL": {"upto": 4}, "HIGH_ORBIT": {"height": 400},
    "CHANCE": {"good": 1, "total": 6, "event": "un six"}, "SMOOTHING": {"voltage": 12, "load": 100, "c": [100, 1000]},
    "TRANSISTOR_SWITCH": {}, "HAIR_SCALE": {}, "POWER_CUT": {"text": "2+3"}, "CHIP_ZOOM": {"switches": 96}, "BIT_VALUES": {"number": 13, "bits": 4}, "TEXT_BITS": {"text": "Salut"}, "CODE_RUN": {"a": 200, "b": 55}, "GATE_SWITCHES": {"gate": "or"}, "BINARY_ADD": {"a": 200, "b": 55},
    "CLOCK_RACE": {"chips": [{"mhz": 400, "per_tick": 4}, {"mhz": 1000, "per_tick": 1}]},
    "LED_RESISTOR": {"voltage": 5, "led": 2, "resistors": [47, 220, 1000]}, "LAMPS": {"voltage": 12, "ohms": 24, "count": 3},
    "VOLTAGE_DIVIDER": {"voltage": 5, "r1": 10000, "r2": [1000, 10000, 40000]}, "RC_CHARGE": {"r": 10000, "c": 0.0001, "voltage": 5},
    "PWM_LIGHT": {"voltage": 5, "duty": [20, 50, 90]}, "AMPLIFIER": {"gain": 10, "input": 1.5, "supply": 12},
    "MARKET": {"demand": [20, 0.5], "supply": [2, 0.4], "unit": "€", "quantity_unit": "t", "product": "Le café",
               "tax": 3, "surplus": True},
    "TAX_BRACKETS": {"brackets": [[0, 0], [11294, 11], [28797, 30], [82341, 41], [177106, 45]], "income": 40000, "unit": "€"},
    "BREAK_EVEN": {"fixed": 2000, "variable": 5, "price": 15, "unit": "€", "quantity_unit": "pizzas", "at": 300},
    "COMPOUND": {"start": 1000, "rate": 5, "years": 30, "unit": "€"},
    "EXCHANGE": {"amount": 100, "from": "EUR", "to": "USD", "rate": 1.08, "new_rate": 1.15},
    "FIELD_LINES": {"charges": [{"q": 1, "x": -2, "y": 0}, {"q": -1, "x": 2, "y": 0}], "probe": [0, 1.2]},
    "OPTICS": {"kind": "converging", "focal": 10, "object": 25, "height": 3},
    "GAS": {"n": 1, "temperature": 300, "volume": 24, "change": {"temperature": 600}},
    "PV_CYCLE": {"points": [[10, 300], [30, 300], [30, 100], [10, 100]], "transforms": ["isobar", "isochore", "isobar", "isochore"]},
    "INTERFERENCE": {"wavelength": 600, "slits": 0.2, "distance": 2},
    "DOPPLER": {"frequency": 440, "speed": 30, "sound": 340, "source": "L'ambulance"},
    "ATOM_SPECTRUM": {"transitions": [[3, 2], [4, 2], [5, 2], [2, 1]], "mode": "emission"},
    "POLYGON": {"vertices": [[0, 0], [4, 0], [0, 3]], "names": ["A", "B", "C"], "unit": "cm"},
    "COMPLEX_PLANE": {"z": [3, 2], "operation": "multiply", "w": [0, 1]},
    "MATRIX": {"mode": "transform", "matrix": [[2, 1], [0, 1]], "vector": [1, 2]},
    "VECTOR_FIELD": {"field": "spiral", "start": [2.5, 0]},
    "SURFACE_3D": {"surface": "saddle"},
    "PRIME_SIEVE": {"n": 100},
    "ZETA_LINE": {"zeros": 6},
    "CONVERGENCE": {"series": "basel", "at": [1, 2, 10, 100, 1000]},
    "PRIME_STAIRS": {"x": 1000},
    "MAGNITUDE_BARS": {"bars": [{"label": "cette vidéo", "value": 6}, {"label": "années 1980", "value": 1.5e9}], "what": "zéros vérifiés",
                       "endless": "tous les zéros", "sentence": "Vérifier n'est pas prouver"},
    "SUMMARY_FLOW": {"parts": [{"picture": "primes", "label": "nombres premiers"}, {"picture": "symbol", "symbol": "ζ", "label": "zéros de zêta"},
                               {"picture": "critical_line", "label": "droite critique"}],
                     "sentence": "Tous les zéros non triviaux sont sur la droite critique"},
    "PRIME_BLOCKS": {"block": 1000, "count": 8},
    "DECLENSION": {"article": "definite", "nouns": {"m": "Hund", "f": "Katze", "n": "Haus", "pl": "Kinder"}, "highlight": [["akkusativ", "m"]]},
    "CONJUGATION": {"verb": "fahren"},
    "VOCAB_CARD": {"cards": [{"word": "Hund", "gender": "m", "plural": "Hunde", "translation": "le chien", "icon": "dog", "example": "Der Hund schläft."},
                             {"word": "Katze", "gender": "f", "plural": "Katzen", "translation": "le chat", "icon": "cat"},
                             {"word": "Haus", "gender": "n", "plural": "Häuser", "translation": "la maison", "icon": "house"}]},
}
MORE = {"CODE_DRAWERS": ("CODE_RUN", {"kind": "run", "a": 200, "b": 55}), "CODE_BITS": ("CODE_RUN", {"kind": "bits", "a": 2, "b": 3}), "CODE_BOARD": ("CODE_RUN", {"kind": "board", "a": 200, "b": 55}),
        "PUSH_INERTIA": ("PUSH", {"kind": "inertia", "speed": 3, "surfaces": [["Tapis", 0.4], ["Parquet", 0.2]]}),
        "PUSH_REACTION": ("PUSH", {"kind": "reaction", "masses": [40, 80], "force": 80, "time": 0.5}),
        "TAX_FIRST": ("TAX_BRACKETS", {"brackets": [[0, 0], [11600, 11], [29579, 30]], "income": 30000, "filled": 1}),
        "TAX_NEXT": ("TAX_BRACKETS", {"brackets": [[0, 0], [11600, 11], [29579, 30]], "income": 30000, "already": 1}),
        "TAX_RATES": ("TAX_BRACKETS", {"brackets": [[0, 0], [11600, 11], [29579, 30]], "income": 30000, "unit": "€", "rates": True}),
        "SPLIT_ADD": ("AMOUNT_SPLIT", {"mode": "add", "whole": "Prix du pain", "parts": [{"label": "Le blé", "value": 0.2}, {"label": "La farine", "value": 0.3}, {"label": "Le boulanger", "value": 0.7}]}),
        "SKY_EVENING": ("SKY_LIGHT", {"kind": "evening"}), "SKY_BOTH": ("SKY_LIGHT", {"kind": "both"}), "APPLES": ("MONEY_PRINT", {"goods": 5, "item": "pommes", "money": 100, "times": 2}), "ONE_YEAR": ("BASKET", {"money": 100, "price": 20, "rate": 5, "years": [0, 1, 10]}), "HULL_CARGO": ("FLOAT", {"kind": "cargo", "mass": 10, "cargo": 5}), "HULL_KG": ("FLOAT", {"kind": "hull", "mass": 7.8, "unit": "kg"}), "MONEY_PRINT_LARGE": ("MONEY_PRINT", {"goods": 10, "money": 1000, "times": 4}),
        "BASKET_RAISE": ("BASKET", {"money": 100, "price": 20, "rate": 2, "raise": 3, "years": [0, 10]}), "LOAN_LONG": ("LOAN", {"amount": 200000, "rate": 3.5, "years": 25}),
        "OPTICS_DIVERGING": ("OPTICS", {"kind": "diverging", "focal": 10, "object": 20, "height": 3}),
        "FLOAT_HULL": ("FLOAT", {"kind": "hull", "mass": 10}), "FLOAT_CARGO": ("FLOAT", {"kind": "cargo", "mass": 10, "cargo": 4}),
        "MAGNIFIER_GLASS": ("MAGNIFIER", {"kind": "glass", "focal": 5}),
        "MAGNIFIER_REAL": ("MAGNIFIER", {"kind": "real", "focal": 5, "size": 4}),
        "OPTICS_LOUPE": ("OPTICS", {"kind": "converging", "focal": 10, "object": 6, "height": 2}),
        "OPTICS_SNELL": ("OPTICS", {"kind": "refraction", "n1": 1.0, "n2": 1.33, "angle": 40, "media": ["Air", "Eau"]}),
        "OPTICS_TOTAL": ("OPTICS", {"kind": "refraction", "n1": 1.5, "n2": 1.0, "angle": 50, "media": ["Verre", "Air"]}),
        "FIELD_MAGNET": ("FIELD_LINES", {"magnet": True}),
        "BOX_MAGNETIC": ("FIELD_BOX", {"kind": "magnetic"}),
        "INVERSE_FLAT": ("MATRIX_INVERSE", {"kind": "flat"}), "INVERSE_FLAT_AXIS": ("MATRIX_INVERSE", {"kind": "flat", "matrix": [[1, 0], [0, 0]]}), "INVERSE_STRETCH": ("MATRIX_INVERSE", {"kind": "undo", "matrix": [[2, 0], [0, 1]]}), "INVERSE_TWICE": ("MATRIX_INVERSE", {"kind": "twice"}), "INVERSE_COMPUTE": ("MATRIX_INVERSE", {"kind": "compute", "matrix": [[-3, 2], [1, -4]]}), "INVERSE_CHECK": ("MATRIX_INVERSE", {"kind": "check"}), "INVERSE_ROWS": ("MATRIX_INVERSE", {"kind": "rows"}), "INVERSE_ROWS_4": ("MATRIX_INVERSE", {"kind": "rows", "matrix": [[1, 0, 0, 1], [1, 1, 0, 1], [0, 1, 1, 0], [0, 0, 1, 1]]}),
        "SOURCES_MAGNET": ("FIELD_SOURCES", {"kind": "magnet"}), "COIL_SPEED": ("MAGNET_COIL", {"kind": "speed"}), "CAPACITOR_ADD": ("CAPACITOR_FIELD", {"kind": "add"}), "LIGHT_SPEED": ("LIGHT_WAVE", {"kind": "wave"}),
        "TWO_FIELDS_THROWN": ("TWO_FIELDS", {"kind": "thrown"}), "TWO_FIELDS_RECAP": ("TWO_FIELDS", {"kind": "recap"}), "TWO_FIELDS_WIRE": ("TWO_FIELDS", {"kind": "wire"}),
        "FIELD_WIRES": ("FIELD_LINES", {"wires": [{"I": 1, "x": -1.5, "y": 0}, {"I": -1, "x": 1.5, "y": 0}]}),
        "PV_CARNOT_LIKE": ("PV_CYCLE", {"points": [[10, 400], [20, 200], [40, 100], [10, 100]],
                                        "transforms": ["isotherm", "isotherm", "isobar", "isochore"]}),
        "POLYGON_HEXAGON": ("POLYGON", {"regular": 6, "side": 2, "unit": "cm"}),
        "POLYGON_CONCAVE": ("POLYGON", {"vertices": [[0, 0], [4, 0], [4, 3], [2, 1], [0, 3]]}),
        "COMPLEX_ROOTS": ("COMPLEX_PLANE", {"z": [1, 0], "operation": "roots", "n": 5}),
        "COMPLEX_ADD": ("COMPLEX_PLANE", {"z": [2, 1], "operation": "add", "w": [-1, 2]}),
        "MATRIX_PRODUCT": ("MATRIX", {"mode": "product", "matrix": [[1, 2], [3, 4]], "other": [[5, 6], [7, 8]]}),
        "MATRIX_FLIP": ("MATRIX", {"mode": "transform", "matrix": [[0, 1], [1, 0]]}),
        "FIELD_SADDLE": ("VECTOR_FIELD", {"field": "saddle", "start": [0.12, 2.9]}),
        "SIEVE_SHORT": ("PRIME_SIEVE", {"n": 30}),
        "ZETA_LINE_FIRST": ("ZETA_LINE", {"zeros": 3, "line_first": True}),
        "ZETA_MORE": ("ZETA_LINE", {"zeros": 3, "more": 3, "line_first": True}),
        "CONVERGENCE_TABLE": ("CONVERGENCE", {"series": "basel", "at": [1, 2, 3, 10, 100, 1000], "table": True}),
        "STAIRS_HUNDRED": ("PRIME_STAIRS", {"x": 100}),
        "MAGNITUDE_FOUR": ("MAGNITUDE_BARS", {"bars": [{"label": "a", "value": 20}, {"label": "b", "value": 4e5}, {"label": "c", "value": 1.5e9}, {"label": "d", "value": 1e13}]}),
        "CONVERGENCE_EULER": ("CONVERGENCE", {"series": "euler", "at": [2, 7, 13, 100000]}),
        "CONVERGENCE_SAVING": ("CONVERGENCE", {"steps": [{"label": "An 1", "value": 1200}, {"label": "An 2", "value": 2460}, {"label": "An 3", "value": 3783}],
                                               "target": {"label": "Objectif", "value": 5000}, "unit": "€"}),
        "SUMMARY_FOUR": ("SUMMARY_FLOW", {"parts": [{"picture": "symbol", "symbol": "1,5×10⁹", "label": "zéros vérifiés"}, {"picture": "curve", "label": "la croissance"},
                                                    {"picture": "bars", "label": "les prix"}, {"picture": "symbol", "symbol": "€", "label": "le salaire"}]}),
        "SUMMARY_NEXT": ("SUMMARY_FLOW", {"parts": [{"picture": "symbol", "symbol": "0101", "label": "cases 4 et 1 allumées"}, {"picture": "symbol", "symbol": "5", "label": "la somme"}],
                                          "sentence": "Des millions d'interrupteurs miniatures font tous les calculs de la machine", "next": "Comment écrire un nombre avec des interrupteurs ?"}),
        "ANGLE_PARALLEL": ("ANGLE_SUM", {"angles": [60, 50], "kind": "parallel"}),
        "SURFACE_WAVE": ("SURFACE_3D", {"surface": "wave"}),
        "PRIME_BLOCKS_TEN": ("PRIME_BLOCKS", {"block": 100, "count": 10}),
        "DECLENSION_KEIN": ("DECLENSION", {"article": "kein", "adjective": "groß"}),
        "CONJUGATION_ARBEITEN": ("CONJUGATION", {"verb": "arbeiten"}),
        "CONJUGATION_PERFEKT": ("CONJUGATION", {"verb": "gehen", "tense": "perfekt", "auxiliary": "sein", "participle": "gegangen"})}
WRONG = {"FIELD_BOX": {"kind": "gravity"}, "MATRIX_INVERSE": {"kind": "compute", "matrix": [[2, 4], [1, 2]]}, "MAXWELL_RULES": {"lit": [5]}, "FIELD_SOURCES": {"kind": "wire"}, "MAGNET_COIL": {"kind": "move", "upto": 5}, "CAPACITOR_FIELD": {"kind": "x"}, "LIGHT_WAVE": {"upto": 0}, "CANNON": {"speeds": [9]}, "PUSH": {"kind": "masses", "force": 5, "masses": [1, 500]}, "ENERGY_TRACK": {"height": 10, "second": 9, "lost": 30},
         "DEPTH_PRESSURE": {"depths": [10, 0]}, "FLOAT": {"objects": []}, "HEAT_FLOW": {"hot": 20, "cold": 80}, "MAGNIFIER": {"kind": "closer", "distances": [5, 50]}, "AMOUNT_SPLIT": {"total": 100, "whole": "x", "parts": [{"label": "a", "value": 100}]},
         "BASKET": {"money": 1000, "price": 1, "rate": 5}, "LOAN": {"amount": 1000, "rate": 0, "years": 2}, "PERCENT_STEPS": {"start": 100, "changes": [0]},
         "MEAN_MEDIAN": {"values": [1, 2], "newcomer": 5}, "LOAN_MONEY": {"amount": 0},
         "ANGLE_SUM": {"angles": [90, 60]}, "WEIGHTLESS": {"upto": 5}, "MEMORY_LOOP": {"upto": 5}, "SOUND_STEPS": {"bits": 9}, "HIGH_LOW": {"low": 200, "high": 250}, "HEAT_PUMP": {"from": 4, "to": 20}, "EARDRUM": {"depth": 50}, "LIGHT_LIMIT": {"kind": "cost", "upto": 5}, "TWO_FIELDS": {"kind": "gravity"}, "RAINDROP": {"upto": 7}, "PIXEL_MIX": {"mix": [300, 0, 0]}, "RECTIFIER": {"voltage": 900}, "THREE_DOORS": {"upto": 0}, "EVAPORATION": {"from": 20, "to": 30}, "TIDE_PULL": {"upto": 5}, "TRANSISTOR_TAP": {"input": 0.1, "gain": 500}, "RATE_CHAIN": {"rates": [], "margin": 3, "amount": 1000}, "SQUARES_SUM": {"legs": [2, 3]}, "DOUBLING": {"factor": 1}, "CHANCE": {"good": 6, "total": 6}, "PAIRS": {"people": 80}, "MONEY_PRINT": {"goods": 3, "money": 100}, "SKY_LIGHT": {"kind": "night"}, "HIGH_ORBIT": {"height": 35786}, "SMOOTHING": {"c": [1000, 100]},
         "TRANSISTOR_SWITCH": {"voltage": 3}, "HAIR_SCALE": {"wide": 3}, "CHIP_ZOOM": {"switches": 7}, "BIT_VALUES": {"number": 16, "bits": 4}, "POWER_CUT": {"text": "a b"}, "TEXT_BITS": {"text": "été"}, "CODE_RUN": {"a": 300}, "LED_RESISTOR": {"voltage": 1}, "LAMPS": {"count": 9}, "RC_CHARGE": {"c": 5},
         "MARKET": {"demand": [2, 0.5], "supply": [20, 0.4]}, "TAX_BRACKETS": {"brackets": [[100, 5]], "income": 5},
         "BREAK_EVEN": {"fixed": 10, "variable": 9, "price": 5}, "COMPOUND": {"start": 0, "rate": 5, "years": 3},
         "EXCHANGE": {"amount": 1, "rate": 1}, "FIELD_LINES": {"charges": [{"q": 0, "x": 0, "y": 0}]},
         "OPTICS": {"kind": "converging", "focal": 1, "object": 50}, "GAS": {"n": 1, "temperature": -5, "volume": 2},
         "PV_CYCLE": {"points": [[10, 300], [30, 200], [30, 100]], "transforms": ["isobar", "isochore", "isobar"]},
         "INTERFERENCE": {"wavelength": 600, "slits": 0, "distance": 2}, "DOPPLER": {"frequency": 440, "speed": 330},
         "ATOM_SPECTRUM": {"transitions": [[3, 3]]}, "POLYGON": {"vertices": [[0, 0], [1, 1], [2, 2]]},
         "COMPLEX_PLANE": {"z": [0, 0]}, "MATRIX": {"mode": "product", "matrix": [[1, 2]], "other": [[1, 2]]},
         "VECTOR_FIELD": {"field": "chaos"}, "PRIME_SIEVE": {"n": 35}, "ZETA_LINE": {"zeros": 0},
         "CONVERGENCE": {"series": "basel", "at": [10, 2]}, "PRIME_STAIRS": {"x": 5000}, "MAGNITUDE_BARS": {"bars": [{"label": "a", "value": 0}]},
         "SUMMARY_FLOW": {"parts": [{"picture": "cat", "label": "x"}] * 2},
         "SURFACE_3D": {"surface": "torus"}, "PRIME_BLOCKS": {"block": 1000000, "count": 8}, "DECLENSION": {"article": "the"},
         "CONJUGATION": {"verb": "Spielen"}, "VOCAB_CARD": {"cards": [{"word": "Hund", "gender": "x"}]}}


def figures():
    """[(label, got, expected)]: the values each piece works out, against a hand calculation."""
    D = {kind: DRAWN[kind].draw(state, *DRAWN[kind].size) for kind, state in EXAMPLES.items()}
    checks = [("market price before the tax", DRAWN["MARKET"].draw({**EXAMPLES["MARKET"], "tax": 0}, 1500, 720)["price"], 10.0),
              ("market quantity before the tax", DRAWN["MARKET"].draw({**EXAMPLES["MARKET"], "tax": 0}, 1500, 720)["quantity"], 20.0),
              ("income tax on 40 000 €", D["TAX_BRACKETS"]["tax"], (28797 - 11294) * 0.11 + (40000 - 28797) * 0.30),
              ("marginal rate", D["TAX_BRACKETS"]["marginal"], 30),
              ("break-even quantity", D["BREAK_EVEN"]["break_even"], 200),
              ("1000 € at 5 % for 30 years", D["COMPOUND"]["final"], round(1000 * 1.05 ** 30, 2)),
              ("100 EUR in USD", D["EXCHANGE"]["converted"], 108),
              ("lens image f' 10 cm, object 25 cm", D["OPTICS"]["image"], 1 / (1 / 10 - 1 / 25)),
              ("a 10 cm loupe: G = 2.5", DRAWN["OPTICS"].draw(MORE["OPTICS_LOUPE"][1], 1500, 680)["power"], 2.5),
              ("magnification", D["OPTICS"]["magnification"], -(1 / (1 / 10 - 1 / 25)) / 25),
              ("diverging lens image", DRAWN["OPTICS"].draw(MORE["OPTICS_DIVERGING"][1], 1500, 680)["image"], 1 / (-1 / 10 - 1 / 20)),
              ("Snell air → water at 40°", DRAWN["OPTICS"].draw(MORE["OPTICS_SNELL"][1], 1500, 680)["refracted"],
               math.degrees(math.asin(math.sin(math.radians(40)) / 1.33))),
              ("total reflection glass → air at 50°", DRAWN["OPTICS"].draw(MORE["OPTICS_TOTAL"][1], 1500, 680)["refracted"], None),
              ("P = nRT/V, 1 mol, 300 K, 24 L (kPa)", D["GAS"]["pressure"], 8.314 * 300 / 0.024 / 1000),
              ("P doubles with T", D["GAS"]["pressure_after"], 2 * 8.314 * 300 / 0.024 / 1000),
              ("rectangle cycle work (J)", D["PV_CYCLE"]["work"], 20 * 200),
              ("fringe spacing (mm)", D["INTERFERENCE"]["fringe"], 600e-9 * 2 / 0.2e-3 * 1e3),
              ("Doppler in front (Hz)", D["DOPPLER"]["front"], 440 * 340 / 310),
              ("Doppler behind (Hz)", D["DOPPLER"]["behind"], 440 * 340 / 370),
              ("H-alpha (nm)", D["ATOM_SPECTRUM"]["lines"][0], 656.47), ("H-beta (nm)", D["ATOM_SPECTRUM"]["lines"][1], 486.27),
              ("Lyman alpha (nm)", D["ATOM_SPECTRUM"]["lines"][3], 121.57),
              ("primes up to 1000, x / ln x, li(x)", D["PRIME_STAIRS"]["result"], {"count": 168, "x_over_log": 144.8, "li": 177.6}),
              ("primes up to 100", D["PRIME_SIEVE"]["result"], {"by": [2, 3, 5, 7], "count": 25}),
              ("the first zeros of zeta (Odlyzko's tables)", [round(t, 2) for t in D["ZETA_LINE"]["result"]], [14.13, 21.02, 25.01, 30.42, 32.94, 37.59]),
              ("1 + 1/4 + ... after 1000 terms", round(D["CONVERGENCE"]["result"]["steps"][-1], 4), 1.6439),
              ("Euler's product over 2, 3, 5, 7", round(DRAWN["CONVERGENCE"].draw(MORE["CONVERGENCE_EULER"][1], 1460, 480)["result"]["steps"][1], 4), 1.5951),
              ("3-4-5 triangle area", D["POLYGON"]["area"], 6), ("its perimeter", D["POLYGON"]["perimeter"], 12),
              ("its right angle", D["POLYGON"]["angles"][0], 90),
              ("concave pentagon: angle sum", sum(DRAWN["POLYGON"].draw(MORE["POLYGON_CONCAVE"][1], 1500, 660)["angles"]), 540),
              ("concave pentagon: its reflex angle", DRAWN["POLYGON"].draw(MORE["POLYGON_CONCAVE"][1], 1500, 660)["angles"][3], 270),
              ("hexagon area (side 2)", DRAWN["POLYGON"].draw(MORE["POLYGON_HEXAGON"][1], 1500, 660)["area"], 6 * math.sqrt(3)),
              ("(3 + 2i) × i", D["COMPLEX_PLANE"]["result"], [[-2, 3]]),
              ("5th roots of 1: the second", DRAWN["COMPLEX_PLANE"].draw(MORE["COMPLEX_ROOTS"][1], 1500, 660)["result"][1],
               [round(math.cos(2 * math.pi / 5), 6), round(math.sin(2 * math.pi / 5), 6)]),
              ("det [[2, 1], [0, 1]]", D["MATRIX"]["det"], 2), ("M × (1, 2)", D["MATRIX"]["image"], [4, 2]),
              ("[[1, 2], [3, 4]] × [[5, 6], [7, 8]]", DRAWN["MATRIX"].draw(MORE["MATRIX_PRODUCT"][1], 1500, 660)["product"], [[19, 22], [43, 50]]),
              ("spiral field", D["VECTOR_FIELD"]["kind"], "foyer stable (spirale vers O)"),
              ("saddle field", DRAWN["VECTOR_FIELD"].draw(MORE["FIELD_SADDLE"][1], 1400, 660)["kind"], "col (point selle)"),
              ("saddle surface", D["SURFACE_3D"]["critical"], "point selle"),
              ("der, akkusativ", [D["DECLENSION"]["table"]["akkusativ"]], [["den", "die", "das", "die"]]),
              ("der, dativ", [D["DECLENSION"]["table"]["dativ"]], [["dem", "der", "dem", "den"]]),
              ("kein + groß, nominativ", DRAWN["DECLENSION"].draw(MORE["DECLENSION_KEIN"][1], 1400, 600)["table"]["nominativ"],
               ["kein großer", "keine große", "kein großes", "keine großen"]),
              ("unser, dativ plural", german.article("unser", "dativ", 3), "unseren"),
              ("euer, nominativ f", german.article("euer", "nominativ", 1), "eure"),
              ("fahren", D["CONJUGATION"]["forms"], ["fahre", "fährst", "fährt", "fahren", "fahrt", "fahren"]),
              ("arbeiten", DRAWN["CONJUGATION"].draw(MORE["CONJUGATION_ARBEITEN"][1], 1200, 640)["forms"],
               ["arbeite", "arbeitest", "arbeitet", "arbeiten", "arbeitet", "arbeiten"]),
              ("tanzen", [f for f, e in [("".join(x), 0) for x in german.present("tanzen")[0]]], ["tanze", "tanzt", "tanzt", "tanzen", "tanzt", "tanzen"]),
              ("sammeln", ["".join(x) for x in german.present("sammeln")[0]], ["sammle", "sammelst", "sammelt", "sammeln", "sammelt", "sammeln"]),
              ("lesen", ["".join(x) for x in german.present("lesen")[0]], ["lese", "liest", "liest", "lesen", "lest", "lesen"]),
              ("nehmen", ["".join(x) for x in german.present("nehmen")[0]], ["nehme", "nimmst", "nimmt", "nehmen", "nehmt", "nehmen"]),
              ("öffnen", ["".join(x) for x in german.present("öffnen")[0]], ["öffne", "öffnest", "öffnet", "öffnen", "öffnet", "öffnen"]),
              ("lernen", ["".join(x) for x in german.present("lernen")[0]], ["lerne", "lernst", "lernt", "lernen", "lernt", "lernen"]),
              # by hand: √(398600 / 7371); 20 N on 5 kg and 20 kg for 2 s; √(2 × 9.8 × 10 × 0.8..); the annuity formula; 100 / (20 × 1.05¹⁰)
              ("round the Earth (km/s)", D["CANNON"]["turn"], 7.354), ("4 and 6 km/s land, then the turn", D["CANNON"]["falls"], [True, True, False]),
              ("20 N on 5 and 20 kg", D["PUSH"]["distances"], [8, 2]), ("10 m under water (bar)", D["DEPTH_PRESSURE"]["pressures"][1], 1.993),
              ("wood 600 floats 60 % under, steel sinks", D["FLOAT"]["under"], [0.6, 1.0]), ("a 5 cm magnifying glass: 5 times", DRAWN["MAGNIFIER"].draw(MORE["MAGNIFIER_GLASS"][1], 1500, 660)["power"], 5),
              ("50, 25 then 5 cm: 1, 2, 10 times", D["MAGNIFIER"]["ratios"], [1, 2, 10]), ("80 and 20 °C, same mass", D["HEAT_FLOW"]["final"], 50),
              ("10 m down without friction", DRAWN["ENERGY_TRACK"].draw({"height": 10}, 1500, 660)["fastest"], 14.0),
              ("23 people, pairs", D["PAIRS"]["pairs"], 253), ("23 people, same day", D["PAIRS"]["share"], 0.5073), ("printed money, price", D["MONEY_PRINT"]["after"], 40), ("400 km, one turn (min)", D["HIGH_ORBIT"]["low_minutes"], 92),
              ("gross to net", D["AMOUNT_SPLIT"]["result"], 1890), ("baskets after 10 years", D["BASKET"]["counts"][2], 3.0696),
              ("10 000 € at 5 % for 5 years, a month", D["LOAN"]["monthly"], 188.71), ("what it costs", D["LOAN"]["cost"], 1322.74),
              ("the third angle", D["ANGLE_SUM"]["third"], 70), ("3 and 4: 5", D["SQUARES_SUM"]["long"], 5), ("64th square: 2^63", D["DOUBLING"]["last"], 9223372036854775808),
              ("+20 % then −20 %", D["PERCENT_STEPS"]["whole"], -4), ("median, mean, how many below", D["MEAN_MEDIAN"]["after"], [1900, 18250, 5]),
              ("sein", ["".join(x) for x in german.present("sein")[0]], ["bin", "bist", "ist", "sind", "seid", "sind"]),
              ("gehen, Perfekt", DRAWN["CONJUGATION"].draw(MORE["CONJUGATION_PERFEKT"][1], 1200, 640)["forms"][0], "bin gegangen")]
    return checks + [check for kind in EXAMPLES for check in EXTRA_FIGURES.get(kind, lambda d: [])(D[kind])]


EXTRA_FIGURES = {
    # counted from the published tables: the blocks of a thousand (168, 135, 127, 120, 119, 114, 117, 107)
    "PRIME_BLOCKS": lambda d: [("primes per thousand", d["counts"], [168, 135, 127, 120, 119, 114, 117, 107])],
}


def brief(kind, state):
    return {"scene_id": "1", "text_overlay": {"title": kind.replace("_", " ").title()}, "connections": [],
            "entities": [{"id": "piece", "type": kind, "position": [0, 0, 0], "initial_state": state}],
            "actions": [{"at": 0.3, "action": "spawn", "target": "piece", "cue": "voici"}]}


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_schema():
    problems = []
    for kind, state in EXAMPLES.items():
        try:
            SceneVisualBrief.model_validate(brief(kind, state))
        except ValueError as exc:
            problems.append(f"{kind}: {str(exc)[:300]}")
        if kind in WRONG:
            try:
                SceneVisualBrief.model_validate(brief(kind, WRONG[kind]))
                problems.append(f"{kind}: a wrong initial_state taken")
            except ValueError:
                pass
    text = agent004.components_text()
    problems += [f"agent004 does not offer {kind}" for kind in DRAWN if f"  * {kind}:" not in text]
    problems += [f"no example of {kind}" for kind in DRAWN if kind not in EXAMPLES]
    return report(f"1. {len(EXAMPLES)} pieces: schema, wrong figures refused, agent004", problems)


def case_figures():
    problems = []
    for label, got, expected in figures():
        if isinstance(expected, (int, float)) and not isinstance(expected, bool):
            if not (isinstance(got, (int, float)) and math.isclose(got, expected, rel_tol=2e-3, abs_tol=1e-6)):
                problems.append(f"{label}: {got!r}, expected {expected!r}")
        elif got != expected:
            problems.append(f"{label}: {got!r}, expected {expected!r}")
    return report("2. the figures worked out", problems)


def case_pages(only=None):
    problems = []
    import tempfile
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    every = {**{k: (k, v) for k, v in EXAMPLES.items()}, **MORE}
    kinds = [k for k in every if not only or k in only or every[k][0] in only]
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})
            for kind in kinds:
                b = brief(*every[kind])
                solve_layout(b, [], "focus")
                data = renderer.page_data(b, 30, None, layout="focus")
                data["events"] = b["actions"]
                path = os.path.join(folder, kind + ".html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(renderer.build_page(data))
                renderer.open_scene(page, path)
                found = page.evaluate("""() => { window.seek(29); const p = E.piece.data.simpleParts;
                  return {layers: p.layers.length, shown: p.layers.filter(L => L.hide || +L.g.getAttribute("opacity") > 0.2).length,
                          conflicts: window.layoutConflicts || [], filled: window.filled || [0, 0],
                          cut: [...document.querySelectorAll(".simple text")].filter(n => { const r = n.getBoundingClientRect();
                            return n.textContent.trim() && (r.left < 10 || r.right > D.width - 10 || r.bottom > D.height - 90); }).map(n => n.textContent)}; }""")
                full = max(found["filled"][0] / 0.93, found["filled"][1] / 0.71) > 0.95       # it touches two edges of its room
                if found["shown"] != found["layers"] or found["conflicts"] or found["cut"] or not full:
                    problems.append(f"{kind}: {found}")
                page.screenshot(path=os.path.join(OUT, f"{kind.lower()}.png"))
        finally:
            browser.close()
    return report(f"3. {len(kinds)} pieces drawn; stills in app/media/test_drawn/", problems)


# Only shrunk to the phone's width until now (texts of 10 to 20 px on 1080): to compose in height one by one. A new piece is not added here.
NOT_FOR_PHONE = set("""CANNON PUSH ENERGY_TRACK DEPTH_PRESSURE HEAT_FLOW 
FIELD_LINES OPTICS GAS PV_CYCLE INTERFERENCE DOPPLER ATOM_SPECTRUM POLYGON COMPLEX_PLANE MATRIX VECTOR_FIELD SURFACE_3D
PRIME_BLOCKS DECLENSION CONJUGATION VOCAB_CARD""".split())


def case_phone():
    """The vertical video: a drawing composed for it has texts that can be read there (the tax video of 2026-12-24: amounts of 16 px)."""
    from app.pieces import DRAWN
    problems = [f"{name}: no composition for the phone (Piece.tall)" for name, piece in DRAWN.items() if not piece.tall and name not in NOT_FOR_PHONE]
    problems += [f"{name}: composed for the phone, take it out of NOT_FOR_PHONE" for name in NOT_FOR_PHONE if name not in DRAWN or DRAWN[name].tall]
    for name, state in list(EXAMPLES.items()) + list(MORE.values()):
        piece = DRAWN[name]
        if piece.tall:
            wide, tall = (len(piece.draw(state, *size)["layers"]) for size in (piece.size, piece.tall))
            if wide != tall:
                problems.append(f"{name}: {wide} steps wide, {tall} on the phone: the voice would not say what is shown")
            sizes = [i["size"] * 1000 / piece.tall[0] for layer in piece.draw(state, *piece.tall)["layers"] for i in layer["items"] if i["k"] == "text"]
            if sizes and min(sizes) < 26:
                problems.append(f"{name}: a text of {min(sizes):.0f} px on the phone (26 at least)")
    return report("4. the phone: every text of a composed drawing can be read", problems)


def case_general():
    """The general drawings fill the screen, whole, and none opens on an empty page (trials « test », « banque » and « moins », 2026-12-26)."""
    from playwright.sync_api import sync_playwright
    steps = [r"(3 + (-3)) \\cdot (-2)", r"0 \\cdot (-2)", "0"]
    tree = {"root": "1000 personnes", "branches": [{"label": "10 malades", "p": 0.01, "branches": [{"label": "Test +", "p": 1}, {"label": "Test -", "p": 0}]},
                                                     {"label": "990 sains", "p": 0.99, "branches": [{"label": "Test +", "p": 0.01}, {"label": "Test -", "p": 0.99}]}]}
    problems = []
    with sync_playwright() as p, tempfile.TemporaryDirectory() as folder:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": renderer.WIDTH, "height": renderer.HEIGHT})
            for kind, state in (("EQUATION_STEPS", {"steps": steps, "notes": ["3 + (-3) = 0", "0"]}), ("TREE", tree)):
                scene = brief(kind, state)
                scene["actions"] = [{"at": 4 + n, "action": "set_state", "target": "piece", "state": {"step" if kind == "EQUATION_STEPS" else "level": n + 1}, "cue": "voici"} for n in range(3)]
                solve_layout(scene, [], "focus")
                data = renderer.page_data(scene, 12, None, layout="focus", style=renderer.channel_style("breeze_(maths)"))
                data["events"] = scene["actions"]
                path = os.path.join(folder, f"{kind}.html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(renderer.build_page(data))
                renderer.open_scene(page, path)
                page.evaluate("window.seek(2)")
                first = page.evaluate("""() => { const n = document.querySelector(".simple .eq"); return n ? Number(n.style.opacity) : 1; }""")
                page.evaluate("window.seek(11)")
                found = page.evaluate("""() => { const b = inkBox(); return {w: (b.r - b.l) / D.width, h: (b.b - b.t) / D.height, bottom: b.b / D.height, left: b.l / D.width, right: b.r / D.width}; }""")
                if first < 0.9 or max(found["w"] / 0.93, found["h"] / 0.71) < 0.9 or found["bottom"] > 0.93 or found["left"] < 0 or found["right"] > 1:
                    problems.append(f"{kind}: first line {first}, {found}")
                crossed = page.evaluate("""() => { const t = [...document.querySelectorAll(".simple text")].find(n => n.textContent.includes("personnes")); if (!t) return false;
                    const right = t.getBoundingClientRect().right; return [...t.closest("svg").querySelectorAll("line")].some(l => l.getBoundingClientRect().left < right - 1); }""")
                if crossed:
                    problems.append(f"{kind}: a branch crosses the words it starts from")
        finally:
            browser.close()
    return report("5. the general drawings: large, whole, never an empty first picture", problems)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    results = [case_schema(), case_figures(), case_pages(only), case_phone(), case_general()]
    sys.exit(0 if all(results) else 1)
