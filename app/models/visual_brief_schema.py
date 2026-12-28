"""
Visual brief schema: what agent004 asks the LLM for, and what the renderer (agent010) draws.

One SceneVisualBrief per narrated scene:
  text_overlay  -> title / subtitle on screen, and whether they replace the previous ones
  entities      -> the components on stage, each on a layer, at a scene point or a semantic place
  connections   -> wires between named ports ("positive" -> "in"), never raw offsets
  actions       -> the timed steps of the scene (free-form dicts for now)

Closed vocabulary (enums) so the renderer can map every component to hardcoded drawing code:
the LLM describes WHAT is on stage and how it is wired, never HOW to draw it.
"""

import ast
import math
import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ComponentType(str, Enum):
    BATTERY = "BATTERY"
    LAMP = "LAMP"
    SWITCH = "SWITCH"
    AMMETER = "AMMETER"
    PEDAL_CRANK = "PEDAL_CRANK"
    SPROCKET = "SPROCKET"
    CHAIN_LINK = "CHAIN_LINK"
    WIRE_BUS = "WIRE_BUS"
    ARROW_ANNOTATION = "ARROW_ANNOTATION"
    EARTH_GROUND = "EARTH_GROUND"            # protective earth: a lead and 3 bars, widest on top
    CHASSIS_MASS = "CHASSIS_MASS"            # chassis / circuit ground (0 V reference): a triangle
    # SVG-based: concrete objects, drawn from a Lucide icon (app/render/asset_resolver.py)
    WATER_TANK = "WATER_TANK"
    PIPE_VALVE = "PIPE_VALVE"
    COINS = "COINS"
    SCALE = "SCALE"
    BANK = "BANK"
    CART = "CART"
    TRENDING_UP = "TRENDING_UP"
    TRENDING_DOWN = "TRENDING_DOWN"
    GAUGE = "GAUGE"
    # Abstract maths / physics concepts, drawn geometrically
    AXES_GRAPH = "AXES_GRAPH"
    CURVE_PLOT = "CURVE_PLOT"
    VECTOR_ARROW = "VECTOR_ARROW"
    TEX_FORMULA = "TEX_FORMULA"
    BODY = "BODY"                            # a body (satellite, planet, ball): a disc, moving along a curve or in a straight line
    OBJECT = "OBJECT"                        # any concrete thing with no type of its own, drawn from OBJECT_ICONS
    SEESAW = "SEESAW"                        # a beam on a pivot with a load at each end: weights, the weighted mean
    LANES = "LANES"                          # queues side by side (a toll, checkouts): delimited lanes, things rolling through a gate
    SPEED_RACE = "SPEED_RACE"                # speeds compared on one track, to one scale: who arrives, how long the others would take
    POPULATION = "POPULATION"                # a population as a grid of dots, its groups coloured: shares of people seen at a glance
    TIDES = "TIDES"                          # the Earth, its ocean and the Moon: the pull at three points, the ocean stretched, the Earth turning
    LOGIC_CIRCUIT = "LOGIC_CIRCUIT"          # inputs, logic gates (ET, OU, NON...) and outputs wired together, 0 and 1 on the wires
    FPGA_GRID = "FPGA_GRID"                  # an FPGA's logic blocks and routing: configured by a bitstream, reconfigured, out of room
    MICROCONTROLLER = "MICROCONTROLLER"      # a microcontroller's inside: its program in memory, one unit doing one instruction at a time
    TABLE = "TABLE"                          # a table of values: rows coming in, a row or column picked out, a computed total
    CHAIN = "CHAIN"                          # a chain of steps or causes, boxes and arrows: one leads to the next (or loops back)
    TIMELINE = "TIMELINE"                    # dated events on a line, in order (to scale when the dates are years)
    FRACTION_BAR = "FRACTION_BAR"            # a bar cut into equal parts, some coloured: a fraction, a sum of fractions, a percentage
    PIE_CHART = "PIE_CHART"                  # shares of a whole as slices, the percentages worked out
    UNIT_CONVERTER = "UNIT_CONVERTER"        # a value from one unit to another along the units' ladder, the factor worked out
    TREE = "TREE"                            # a tree of choices or probabilities: branches, a path picked out, its probability worked out
    SET_DIAGRAM = "SET_DIAGRAM"              # two sets as circles (Venn): what is in A, in B, in both, in either, counted
    GAME_MATRIX = "GAME_MATRIX"              # a two-player game: payoffs, best answers, the Nash equilibrium worked out
    BAR_CHART = "BAR_CHART"                  # values as bars to one scale, growing in turn, a reference line
    EQUATION_STEPS = "EQUATION_STEPS"        # an equation solved line after line, what is done to both sides on each arrow
    SENTENCE = "SENTENCE"                    # a sentence as word tiles coloured by role: words slide to a new place (German word order)
    CARD_SCENE = "CARD_SCENE"                # a thing no piece shows, as 1-4 cards (icon, title, text), drawn by the program
    REAL_PART = "REAL_PART"                  # an electronic part as it looks in the hand (Fritzing): a resistor and its colour bands...
    LANDSCAPE = "LANDSCAPE"                  # a landscape or a volcano in cross-section, drawn by the program, and what flows where
    POWER_SUPPLY = "POWER_SUPPLY"            # a bench power supply: its voltage, its current limit, its output on, constant voltage / current
    FREE_BODY = "FREE_BODY"                  # a body and the forces on it, to scale: axes, projections, the resultant, the motion
    KINEMATICS = "KINEMATICS"                # a moving body: its path, strobe images, velocity and acceleration, x(t) and v(t)
    COLLISION = "COLLISION"                  # two bodies colliding on a line: momentum kept, energy kept or lost
    OSCILLATOR = "OSCILLATOR"                # a mass on a spring or a pendulum: the motion, the energies, x(t), the period
    ORBIT = "ORBIT"                          # a body on its Kepler orbit: faster near the centre, the pull, equal areas
    WAVE = "WAVE"                            # a mechanical wave: a rope, the sea, a crowd (ola), a spring (sound); the medium stays
    TUNNEL = "TUNNEL"                        # a zoom into a tube, a dot and a wall as a line across it: it bounces back, or tunnels through
    # Schematic parts (standard symbols), for circuits built step by step: wired by their ports
    BREADBOARD = "BREADBOARD"                # the same circuit built on a breadboard: real parts plugged in, jumpers, rails
    SUPPLY_RAIL = "SUPPLY_RAIL"              # a supply symbol ("+12 V"), put beside each part fed by it (as CHASSIS_MASS for 0 V)
    RESISTOR = "RESISTOR"                    # a resistor (its value in its label: "R1 10 kΩ")
    POTENTIOMETER = "POTENTIOMETER"          # a potentiometer: its two ends and its wiper (a setpoint, a divider)
    THERMISTOR = "THERMISTOR"                # a thermistor (CTN): its resistance falls as it warms
    OPAMP = "OPAMP"                          # an operational amplifier (AOP): + and − inputs, output, supply
    MOSFET = "MOSFET"                        # an N-channel MOSFET: gate, drain, source (a switch driven by a voltage)
    BJT = "BJT"                              # an NPN bipolar transistor: base, collector, emitter (a small base current
                                             # controls a large collector current: blocked, active, saturated)
    DIODE = "DIODE"                          # a diode: anode, cathode
    # two-lead symbols drawn from app/assets/schematic/symbols.json (schemdraw MIT, Electrical Symbol Library CC0)
    CAPACITOR = "CAPACITOR"                  # a capacitor (initial_state "polarized": true: electrolytic, + on its left lead)
    INDUCTOR = "INDUCTOR"                    # an inductor (bobine)
    ZENER_DIODE = "ZENER_DIODE"              # a Zener diode: anode, cathode
    PHOTODIODE = "PHOTODIODE"                # a photodiode: anode, cathode
    LDR = "LDR"                              # a photoresistor: its resistance falls in the light
    FUSE = "FUSE"                            # a fuse
    CRYSTAL = "CRYSTAL"                      # a quartz crystal
    MOTOR = "MOTOR"                          # a DC motor
    BUZZER = "BUZZER"                        # a piezo buzzer
    SPEAKER = "SPEAKER"                      # a loudspeaker
    LED = "LED"                              # a light-emitting diode: anode, cathode; lit when on
    HEATER = "HEATER"                        # a heating resistor: heat rising from it when on
    # integrated circuits (2026-12-05)
    NE555 = "NE555"                          # the 555 timer: astable (a square wave) or monostable (one pulse)
    D_FLIPFLOP = "D_FLIPFLOP"                # a D flip-flop: Q takes D on the clock's rising edge
    # instruments and signals worked out exactly by app/signals.py (2026-12-05)
    FUNCTION_GENERATOR = "FUNCTION_GENERATOR"  # a waveform generator (GBF): wave, frequency, amplitude, offset
    OSCILLOSCOPE = "OSCILLOSCOPE"            # a two-channel oscilloscope: the traces, Δt / ΔV cursors
    BODE_PLOT = "BODE_PLOT"                  # a filter's gain (dB) and phase against frequency (log axis)
    TIMING_DIAGRAM = "TIMING_DIAGRAM"        # logic signals step by step: clocks, bits, flip-flops, gates
    SPECTRUM = "SPECTRUM"                    # a periodic signal's harmonics (Fourier), the signal rebuilt from them
    PART_3D = "PART_3D"                      # a real part in 3D (KiCad models pre-rendered: app/render/kicad3d.py)
    # the drawn pieces (app/pieces/, 2026-12-05): worked out in Python, drawn as layers of shapes
    MARKET = "MARKET"                        # supply and demand: the equilibrium, a shift, a tax, a ceiling or floor
    TAX_BRACKETS = "TAX_BRACKETS"            # a progressive tax bracket by bracket: marginal and average rates
    BREAK_EVEN = "BREAK_EVEN"                # costs, revenue, the break-even quantity, loss and profit
    COMPOUND = "COMPOUND"                    # compound interest year by year: paid in, interest, doubling time
    EXCHANGE = "EXCHANGE"                    # an amount converted from one currency to another, the rate moving
    FIELD_LINES = "FIELD_LINES"              # the field of charges, a magnet or currents: its lines worked out
    OPTICS = "OPTICS"                        # a thin lens and its three rays, the image worked out; or refraction (Snell)
    GAS = "GAS"                              # an ideal gas in a cylinder: P = nRT/V, its molecules moving
    PV_CYCLE = "PV_CYCLE"                    # a thermodynamic cycle in the (V, P) diagram: the work as its area
    INTERFERENCE = "INTERFERENCE"            # two slits: the waves overlapping, the fringes, i = λD/a
    DOPPLER = "DOPPLER"                      # a moving source: waves crowded in front, the frequencies heard
    # what the programmes ask to show (app/pieces/motion.py, daily.py, 2026-12-24)
    CANNON = "CANNON"
    WEIGHTLESS = "WEIGHTLESS"
    PUSH = "PUSH"
    ENERGY_TRACK = "ENERGY_TRACK"
    DEPTH_PRESSURE = "DEPTH_PRESSURE"
    FLOAT = "FLOAT"
    HEAT_FLOW = "HEAT_FLOW"
    MAGNIFIER = "MAGNIFIER"
    AMOUNT_SPLIT = "AMOUNT_SPLIT"
    BASKET = "BASKET"
    LOAN = "LOAN"
    PERCENT_STEPS = "PERCENT_STEPS"
    MEAN_MEDIAN = "MEAN_MEDIAN"
    LOAN_MONEY = "LOAN_MONEY"
    ANGLE_SUM = "ANGLE_SUM"
    RATE_CHAIN = "RATE_CHAIN"
    SQUARES_SUM = "SQUARES_SUM"
    DOUBLING = "DOUBLING"
    CHANCE = "CHANCE"
    PAIRS = "PAIRS"                          # app/pieces/ideas.py, 2026-12-25
    MONEY_PRINT = "MONEY_PRINT"
    MEMORY_LOOP = "MEMORY_LOOP"
    SOUND_STEPS = "SOUND_STEPS"
    THREE_DOORS = "THREE_DOORS"
    EVAPORATION = "EVAPORATION"
    TIDE_PULL = "TIDE_PULL"
    HIGH_LOW = "HIGH_LOW"
    HEAT_PUMP = "HEAT_PUMP"
    EARDRUM = "EARDRUM"
    LIGHT_LIMIT = "LIGHT_LIMIT"
    TWO_FIELDS = "TWO_FIELDS"
    RAINDROP = "RAINDROP"
    PIXEL_MIX = "PIXEL_MIX"
    RECTIFIER = "RECTIFIER"
    MAXWELL_RULES = "MAXWELL_RULES"
    FIELD_SOURCES = "FIELD_SOURCES"          # app/pieces/maxwell.py, 2026-12-27
    MAGNET_COIL = "MAGNET_COIL"
    FIELD_BOX = "FIELD_BOX"
    MATRIX_INVERSE = "MATRIX_INVERSE"        # app/pieces/inverse.py, 2026-12-28
    CAPACITOR_FIELD = "CAPACITOR_FIELD"
    LIGHT_WAVE = "LIGHT_WAVE"
    SKY_LIGHT = "SKY_LIGHT"
    HIGH_ORBIT = "HIGH_ORBIT"
    ATOM_SPECTRUM = "ATOM_SPECTRUM"          # the hydrogen atom: its levels, the spectral lines of its jumps
    POLYGON = "POLYGON"                      # a polygon: sides, angles, area, perimeter (Pythagoras on a right triangle)
    COMPLEX_PLANE = "COMPLEX_PLANE"          # complex numbers in the plane: modulus, argument, product as a rotation, roots
    PRIME_SIEVE = "PRIME_SIEVE"              # the numbers to n crossed out prime by prime, the primes left counted
    ZETA_LINE = "ZETA_LINE"                  # |zeta(1/2 + it)| touching zero, each zero landing on the critical line
    CONVERGENCE = "CONVERGENCE"              # a bar going step by step towards a value (a series, a goal)
    PRIME_STAIRS = "PRIME_STAIRS"            # the primes counted up to x, a staircase, against x / ln x and li(x)
    MAGNITUDE_BARS = "MAGNITUDE_BARS"        # values thousands of times apart on a scale of powers of ten, one without end
    SUMMARY_FLOW = "SUMMARY_FLOW"            # a story in one picture: small drawings joined by arrows, its sentence
    HAIR_SCALE = "HAIR_SCALE"                # how small a transistor is, beside a hair
    POWER_CUT = "POWER_CUT"                  # a file on a disk, in memory, in the processor; then the power is cut
    TRANSISTOR_SWITCH = "TRANSISTOR_SWITCH"  # one transistor, blocking at 0 V, letting through at 5 V
    CHIP_ZOOM = "CHIP_ZOOM"                  # a chip, the switches inside it, one of them open then closed
    BIT_VALUES = "BIT_VALUES"                # a number made with cases worth 1, 2, 4, 8
    TEXT_BITS = "TEXT_BITS"                  # a word turned into its numbers, its bits, the voltages on a wire
    CODE_RUN = "CODE_RUN"                    # a line of code, its real AVR machine code, the registers as it runs
    GATE_SWITCHES = "GATE_SWITCHES"          # two transistors as switches: the four cases of AND or OR
    BINARY_ADD = "BINARY_ADD"                # an addition in base 2 with its carries
    CLOCK_RACE = "CLOCK_RACE"                # two processors over the same time: ticks, instructions done
    LED_RESISTOR = "LED_RESISTOR"            # the same LED with two or three resistors: its current, its light
    LAMPS = "LAMPS"                          # the same lamps in series and in parallel
    VOLTAGE_DIVIDER = "VOLTAGE_DIVIDER"      # a voltage split between two resistors
    SMOOTHING = "SMOOTHING"                  # a capacitor holding a rectified voltage up
    RC_CHARGE = "RC_CHARGE"                  # a capacitor filling through a resistor
    PWM_LIGHT = "PWM_LIGHT"                  # a signal on part of the time, its mean, the lamp
    TRANSISTOR_TAP = "TRANSISTOR_TAP"        # a tiny signal opens the way of a battery's current
    AMPLIFIER = "AMPLIFIER"                  # a sine times the gain, cut at the supply
    MATRIX = "MATRIX"                        # a 2 × 2 matrix bending the plane (determinant = area factor), or a product
    VECTOR_FIELD = "VECTOR_FIELD"            # a linear vector field, a trajectory in it, the kind of its origin
    SURFACE_3D = "SURFACE_3D"                # a surface z = f(x, y) in perspective, its level curves, its critical point
    PRIME_BLOCKS = "PRIME_BLOCKS"            # the primes in each block of numbers: fewer and fewer
    DECLENSION = "DECLENSION"                # German articles by case and gender (from the grammar's tables)
    CONJUGATION = "CONJUGATION"              # a German verb conjugated: stem and endings, vowel change, Perfekt
    VOCAB_CARD = "VOCAB_CARD"                # German nouns as cards: the article coloured by gender, the plural
    # Instruments: drawn as a device beside the diagram, never wired; they act through actions
    VOLTMETER_PROBES = "VOLTMETER_PROBES"    # digital multimeter + red/black probes ("measure")
    OHMMETER = "OHMMETER"                    # the same multimeter in Ω / continuity (its own small source, the circuit
                                             # off): read as a VOLTMETER_PROBES labelled "Ohmmètre" (see ohmmeter_alias)


INSTRUMENT_TYPES = (ComponentType.VOLTMETER_PROBES, ComponentType.OHMMETER)
OHM_NAME = re.compile(r"ohmm|continuit", re.IGNORECASE)


def ohmmeter_alias(brief):
    """An OHMMETER becomes the multimeter in Ω (a VOLTMETER_PROBES whose label says "Ohmmètre": the renderer shows
    Ω / continuité and beeps under 30 Ω; agent004 works the reading out between the two pins). In place."""
    for entity in brief.get("entities") or [] if isinstance(brief, dict) else []:
        if isinstance(entity, dict) and entity.get("type") == "OHMMETER":
            entity["type"] = "VOLTMETER_PROBES"
            state = entity.setdefault("initial_state", {})
            if isinstance(state, dict):
                label = str(state.get("label") or "").strip()
                state["label"] = label if OHM_NAME.search(label) else (f"{label} (ohmmètre)" if label else "Ohmmètre")[:40]
    return brief
SVG_TYPES = (ComponentType.WATER_TANK, ComponentType.PIPE_VALVE, ComponentType.COINS, ComponentType.SCALE,
             ComponentType.BANK, ComponentType.CART, ComponentType.TRENDING_UP, ComponentType.TRENDING_DOWN,
             ComponentType.GAUGE)


# Logical port names of each component type, in the direction current (or motion) goes through
# it: in first, out second. A battery's current leaves by "positive" and comes back by "negative".
COMPONENT_PORTS = {
    ComponentType.BATTERY: ("negative", "positive"),
    ComponentType.LAMP: ("left_terminal", "right_terminal"),
    ComponentType.SWITCH: ("in", "out"),
    ComponentType.AMMETER: ("in", "out"),
    ComponentType.PEDAL_CRANK: ("center", "rim"),
    ComponentType.SPROCKET: ("center", "rim"),
    ComponentType.CHAIN_LINK: ("in", "out"),
    ComponentType.WIRE_BUS: ("in", "out"),
    ComponentType.ARROW_ANNOTATION: (),   # an annotation points at things; it is never wired
    ComponentType.EARTH_GROUND: ("terminal",),   # one port: wired to the node it references
    ComponentType.CHASSIS_MASS: ("terminal",),
    **{t: ("left", "right", "top", "bottom") for t in SVG_TYPES},    # one port on each side
    ComponentType.OBJECT: ("left", "right", "top", "bottom"),
    ComponentType.AXES_GRAPH: (),
    ComponentType.CURVE_PLOT: (),
    ComponentType.VECTOR_ARROW: (),
    ComponentType.TEX_FORMULA: (),
    ComponentType.BODY: (),
    ComponentType.LANES: (),
    ComponentType.SEESAW: (),
    ComponentType.SPEED_RACE: (),
    ComponentType.POPULATION: (),
    ComponentType.TIDES: (),
    ComponentType.LOGIC_CIRCUIT: (),
    ComponentType.FPGA_GRID: (),
    ComponentType.TUNNEL: (),
    ComponentType.WAVE: (),
    ComponentType.TABLE: (),
    ComponentType.SENTENCE: (),
    ComponentType.CARD_SCENE: (),
    ComponentType.REAL_PART: (),
    ComponentType.LANDSCAPE: (),
    ComponentType.FREE_BODY: (),
    ComponentType.KINEMATICS: (),
    ComponentType.COLLISION: (),
    ComponentType.OSCILLATOR: (),
    ComponentType.ORBIT: (),
    ComponentType.TIMELINE: (),
    ComponentType.FRACTION_BAR: (),
    ComponentType.PIE_CHART: (),
    ComponentType.UNIT_CONVERTER: (),
    ComponentType.TREE: (),
    ComponentType.SET_DIAGRAM: (),
    ComponentType.GAME_MATRIX: (),
    ComponentType.BAR_CHART: (),
    ComponentType.EQUATION_STEPS: (),
    ComponentType.POWER_SUPPLY: ("negative", "positive"),
    ComponentType.CHAIN: (),
    ComponentType.MICROCONTROLLER: (),
    ComponentType.SUPPLY_RAIL: ("terminal",),
    ComponentType.BREADBOARD: (),
    ComponentType.RESISTOR: ("left", "right"),
    ComponentType.POTENTIOMETER: ("left", "right", "wiper"),
    ComponentType.THERMISTOR: ("left", "right"),
    ComponentType.OPAMP: ("in_plus", "in_minus", "out", "vcc", "gnd"),
    ComponentType.MOSFET: ("gate", "drain", "source"),
    ComponentType.BJT: ("base", "collector", "emitter"),
    ComponentType.DIODE: ("anode", "cathode"),
    ComponentType.NE555: ("gnd", "trig", "out", "reset", "ctrl", "thres", "disch", "vcc"),   # pins 1 to 8
    ComponentType.D_FLIPFLOP: ("d", "clk", "q", "q_bar"),
    ComponentType.FUNCTION_GENERATOR: ("out", "ground"),
    ComponentType.OSCILLOSCOPE: ("ch1", "ch2", "ground"),
    ComponentType.BODE_PLOT: (),
    ComponentType.TIMING_DIAGRAM: (),
    ComponentType.SPECTRUM: (),
    ComponentType.PART_3D: (),
    ComponentType.OHMMETER: (),
    ComponentType.CAPACITOR: ("left", "right"),
    ComponentType.INDUCTOR: ("left", "right"),
    ComponentType.ZENER_DIODE: ("anode", "cathode"),
    ComponentType.PHOTODIODE: ("anode", "cathode"),
    ComponentType.LDR: ("left", "right"),
    ComponentType.FUSE: ("left", "right"),
    ComponentType.CRYSTAL: ("left", "right"),
    ComponentType.MOTOR: ("left", "right"),
    ComponentType.BUZZER: ("left", "right"),
    ComponentType.SPEAKER: ("left", "right"),
    ComponentType.LED: ("anode", "cathode"),
    ComponentType.HEATER: ("left", "right"),
    ComponentType.VOLTMETER_PROBES: (),   # its probes touch other components' ports ("measure")
}
from app.pieces import DRAWN as _DRAWN                                 # noqa: E402  (app/pieces imports no schema)
COMPONENT_PORTS.update({ComponentType(kind): () for kind in _DRAWN})   # the drawn pieces: no ports

# OBJECT: a concrete thing that has no component type of its own (an elevator, a rocket, a person,
# the Sun...), drawn like the icon types, from one of these icons ("icon"; default "box"), with its
# label. A closed list: the schema can check it, and only these names are ever fetched (Lucide,
# pinned version, cached in app/assets/icons; "elevator", "cannon" and "spring" are drawn by hand there,
# Lucide has none of them).
OBJECT_ICONS = {
    "things": ("box", "package", "weight", "dumbbell", "anvil", "hammer", "wrench", "key", "lock", "magnet",
               "lightbulb", "smartphone", "laptop", "cpu", "clock", "hourglass", "thermometer", "ruler",
               "flask-conical", "test-tube", "microscope", "telescope", "atom", "cannon", "spring", "compass",
               "timer", "calculator", "dice-5", "anchor"),
    "energy": ("plug", "fuel", "fan", "radiation"),
    "buildings": ("house", "building", "building-2", "factory", "school", "hospital", "store", "warehouse",
                  "elevator", "door-closed", "radio-tower"),
    "transport": ("car", "bus", "truck", "train-front", "plane", "rocket", "satellite", "ship", "bike", "tractor"),
    "people": ("user", "users", "person-standing", "baby", "hard-hat"),
    "nature and sky": ("sun", "moon", "earth", "globe", "cloud", "cloud-rain", "droplet", "flame", "zap", "wind",
                       "waves", "snowflake", "mountain", "tree-pine", "leaf", "apple"),
    "living": ("heart", "brain", "eye", "hand", "paw-print", "dog", "cat", "rabbit",
               "bird", "fish", "squirrel", "turtle", "snail", "bug"),
    "health": ("pill", "syringe", "stethoscope", "heart-pulse"),
    "food and farming": ("wheat", "carrot", "egg", "milk", "croissant", "coffee"),
    # drawn only in relief (Fluent Emoji 3D, app/render/fluent3d.py), no Lucide icon behind them
    "earth sciences and matter": ("volcano", "comet", "ringed-planet", "full-moon", "milky-way", "tornado", "rainbow",
                                  "cloud-lightning", "sun-cloud", "fog", "ice", "rock", "wood", "brick", "bubbles",
                                  "battery", "gear"),
    "life sciences": ("dna", "microbe", "petri-dish", "lungs", "bone", "tooth", "seedling"),
    # more objects drawn only in relief (Fluent Emoji 3D, 2026-11-21): everyday vocabulary, animals, places...
    "food and drink": ("bread", "baguette-bread", "pretzel", "bagel", "cheese-wedge", "butter", "green-apple", "banana",
        "grapes", "strawberry", "cherries", "lemon", "tangerine", "pear", "peach", "pineapple",
        "watermelon", "melon", "kiwi-fruit", "coconut", "tomato", "potato", "onion", "garlic", "cucumber",
        "broccoli", "ear-of-corn", "hot-pepper", "bell-pepper", "eggplant", "avocado", "leafy-green",
        "green-salad", "peanuts", "chestnut", "pizza", "hamburger", "french-fries", "hot-dog", "sandwich",
        "spaghetti", "steaming-bowl", "pot-of-food", "cooked-rice", "meat-on-bone", "poultry-leg",
        "cut-of-meat", "bacon", "cooking", "pancakes", "waffle", "shortcake", "birthday-cake", "cupcake",
        "pie", "cookie", "doughnut", "chocolate-bar", "candy", "lollipop", "honey-pot", "ice-cream",
        "soft-ice-cream", "teacup-without-handle", "teapot", "beer-mug", "wine-glass", "cup-with-straw",
        "beverage-box", "tumbler-glass", "salt", "canned-food", "fork-and-knife", "spoon", "kitchen-knife",
        "bowl-with-spoon", "shallow-pan-of-food"),
    "animals": ("cow", "pig", "horse", "ewe", "ram", "goat", "chicken", "rooster", "duck", "goose", "owl", "eagle",
        "penguin", "dove", "parrot", "swan", "flamingo", "frog", "snake", "lizard", "crocodile", "whale",
        "dolphin", "shark", "octopus", "crab", "shrimp", "squid", "jellyfish", "tropical-fish", "honeybee",
        "butterfly", "ant", "spider", "spider-web", "mosquito", "fly", "worm", "elephant", "lion", "tiger",
        "bear", "polar-bear", "panda", "koala", "monkey", "gorilla", "giraffe", "zebra", "camel",
        "kangaroo", "hedgehog", "fox", "wolf", "deer", "mouse", "rat", "hamster", "bat", "hippopotamus",
        "rhinoceros", "sauropod", "t-rex", "mammoth", "bison", "beaver", "otter", "sloth", "raccoon",
        "badger", "moose", "seal", "feather", "spiral-shell", "coral", "nest-with-eggs"),
    "more transport and streets": ("motorcycle", "motor-scooter", "kick-scooter", "taxi", "police-car", "ambulance", "fire-engine",
        "racing-car", "pickup-truck", "articulated-lorry", "tram", "metro", "locomotive", "railway-car",
        "helicopter", "small-airplane", "sailboat", "canoe", "speedboat", "ferry", "parachute",
        "vertical-traffic-light", "stop-sign", "construction", "motorway", "railway-track", "bus-stop",
        "station"),
    "home and everyday things": ("chair", "bed", "couch-and-lamp", "window", "mirror", "toilet", "shower", "bathtub", "soap",
        "toothbrush", "sponge", "broom", "bucket", "roll-of-paper", "scissors", "pencil", "pen", "crayon",
        "paintbrush", "paperclip", "pushpin", "triangular-ruler", "notebook", "books", "closed-book",
        "newspaper", "envelope", "calendar", "spiral-calendar", "clipboard", "memo", "file-folder",
        "backpack", "glasses", "sunglasses", "umbrella", "watch", "ring", "gem-stone", "necktie",
        "t-shirt", "jeans", "dress", "coat", "scarf", "gloves", "socks", "running-shoe", "billed-cap",
        "top-hat", "crown", "handbag", "luggage", "bell", "candle", "flashlight", "television", "radio",
        "telephone", "desktop-computer", "keyboard", "computer-mouse", "printer", "camera", "video-camera",
        "headphone", "microphone", "loudspeaker", "floppy-disk", "optical-disk", "joystick", "video-game",
        "hourglass-done", "teddy-bear", "balloon", "wrapped-gift", "kite", "puzzle-piece", "chess-pawn",
        "soccer-ball", "basketball", "tennis", "musical-keyboard", "guitar", "violin", "trumpet", "drum",
        "saxophone", "musical-note", "toolbox", "screwdriver", "nut-and-bolt", "axe", "carpentry-saw",
        "ladder", "hook", "chains", "link", "magnifying-glass-tilted-left", "shield", "fire-extinguisher",
        "hammer-and-wrench", "clamp", "pick", "oil-drum", "old-key", "unlocked", "scroll", "ledger",
        "placard", "wastebasket", "megaphone", "speech-balloon", "thought-balloon", "dollar-banknote",
        "pound-banknote", "yen-banknote", "money-with-wings", "shopping-cart", "admission-tickets",
        "sports-medal", "1st-place-medal", "bullseye", "e-mail"),
    "places": ("house-with-garden", "houses", "hut", "derelict-house", "castle", "church", "stadium", "hotel",
        "post-office", "building-construction", "tent", "camping", "fountain", "bridge-at-night",
        "cityscape", "national-park", "desert", "desert-island", "beach-with-umbrella",
        "snow-capped-mountain", "sunrise", "sunset", "night-with-stars", "ferris-wheel", "roller-coaster",
        "playground-slide"),
    "sky, weather and plants": ("sun-behind-small-cloud", "sun-behind-rain-cloud", "cloud-with-snow",
        "cloud-with-lightning-and-rain", "umbrella-with-rain-drops", "snowman", "cyclone", "star",
        "glowing-star", "shooting-star", "new-moon", "first-quarter-moon", "last-quarter-moon",
        "waxing-crescent-moon", "waning-crescent-moon", "waxing-gibbous-moon", "waning-gibbous-moon",
        "globe-showing-americas", "globe-showing-asia-australia", "sunflower", "rose", "tulip", "blossom",
        "cherry-blossom", "hibiscus", "herb", "four-leaf-clover", "maple-leaf", "fallen-leaf", "cactus",
        "palm-tree", "deciduous-tree", "potted-plant", "mushroom", "sweat-droplets"),
    "body, health and lab": ("drop-of-blood", "adhesive-bandage", "x-ray", "anatomical-heart", "robot", "mechanical-arm",
        "crutch", "medical-symbol", "biohazard", "low-battery", "timer-clock", "satellite-antenna",
        "hammer-and-pick"),
    "right and wrong": ("check-mark-button", "cross-mark", "warning", "prohibited", "red-question-mark",
        "red-exclamation-mark"),
    "money and trade": ("banknote", "wallet", "piggy-bank", "receipt", "credit-card", "tag", "ticket",
                        "shopping-basket", "handshake"),
    "society": ("vote", "gavel"),
    "other": ("orbit", "trophy", "flag", "book-open", "graduation-cap", "briefcase", "shopping-bag"),
}
OBJECT_ICON_NAMES = tuple(name for names in OBJECT_ICONS.values() for name in names)
DEFAULT_OBJECT_ICON = "box"

# An OBJECT may show a picture instead of its icon (2026-12-10): initial_state "illustration".
#   {"source": "commons", "query": "Intel 4004"}: a real photo from Wikimedia Commons, for a named object, a person,
#     a device, an invention, a historical place (app/render/commons.py: a person approves it the first time;
#     "title": "File:..." picks one of several approved views)
#   {"source": "generate", "prompt": "<in English>", "style": "macro"}: a generated picture, for a generic thing
#     only (a magnifying glass, an eye, a landscape; app/render/image_gen.py; "seed" optional)
# With no picture (none approved, offline, a backend down), the icon is drawn as before.
ILLUSTRATION_STYLES = ("photo_realiste", "macro", "illustration_plate", "portrait_archive", "nature_documentaire")
# The test of 2026-12-10: a prompt in French gave a picture off the subject (Stable Horde and Z-Image alike).
FRENCH_WORDS = re.compile(r"\b(?:le|la|les|une|des|du|avec|sur|dans|pour|sous|devant|derrière|cette|ces|qui|que|"
                          r"dont|est|sont|vu|vue|posé|posée|très|ancien|ancienne)\b|[éèêàùç]", re.I)


def illustration_problem(illustration):
    """What is wrong with an OBJECT's "illustration", or None."""
    if not isinstance(illustration, dict):
        return f'"illustration" is {{"source": "commons", "query": ...}} or {{"source": "generate", "prompt": ..., "style": ...}}; got {illustration!r}'[:300]
    source = illustration.get("source")
    if source == "commons":
        if set(illustration) - {"source", "query", "title"}:
            return f'a commons illustration takes "query" (and "title"), got {sorted(illustration)}'
        query = illustration.get("query")
        if not isinstance(query, str) or not 2 <= len(query.strip()) <= 80:
            return f'a commons illustration needs "query", the thing\'s precise name ("Intel 4004", "David Hilbert"); got {query!r}'
        return None
    if source == "generate":
        if set(illustration) - {"source", "prompt", "style", "seed"}:
            return f'a generated illustration takes "prompt", "style" (and "seed"), got {sorted(illustration)}'
        prompt = illustration.get("prompt")
        if not isinstance(prompt, str) or len(prompt.split()) < 5 or len(prompt) > 300:
            return f'a generated illustration needs "prompt", 5 words or more in English; got {prompt!r}'
        if FRENCH_WORDS.search(prompt):
            return f'a generated illustration\'s "prompt" must be in English (a French prompt gives a picture off the subject); got {prompt!r}'
        if illustration.get("style") not in ILLUSTRATION_STYLES:
            return f'"style" is one of {list(ILLUSTRATION_STYLES)}, got {illustration.get("style")!r}'
        if "seed" in illustration and not (isinstance(illustration["seed"], int) and 0 <= illustration["seed"] < 2 ** 31):
            return f'"seed" is a whole number, got {illustration["seed"]!r}'
        return None
    return f'"illustration" "source" is "commons" (a named thing: a real photo) or "generate" (a generic thing); got {source!r}'


# LANES: queues side by side, the analogy of parallel branches (lanes at a toll, checkouts in a shop):
# each lane delimited, its label on its left, its vehicles or people (one "icon", of LANE_ICONS) rolling
# to the gate on the right at its "rate" (how many go through per second), and the count gone through.
#   initial_state {"lanes": [{"label": "File rapide", "rate": 1.5}, {"label": "File lente", "rate": 0.5}],
#                  "icon": "car", "label": "Péage"}
# The lanes run from the moment they are on screen; set_state {"active": false} stops them, {"active":
# true} sets them off again.
LANE_ICONS = ("car", "bus", "truck", "bike", "user", "users", "person-standing", "shopping-bag")
LANE_COUNT = (2, 4)
LANE_RATE = (0.2, 3.0)
LANE_LABEL_MAX = 24


def lanes_problem(state):
    """Why a LANES initial_state is wrong (see above), or None."""
    lanes = state.get("lanes")
    if not isinstance(lanes, list) or not LANE_COUNT[0] <= len(lanes) <= LANE_COUNT[1]:
        return (f'LANES needs "lanes": a list of {LANE_COUNT[0]} to {LANE_COUNT[1]} lanes '
                f'[{{"label": "File rapide", "rate": 1.5}}, ...], got {lanes!r}'[:300])
    for lane in lanes:
        if not isinstance(lane, dict) or set(lane) - {"label", "rate"}:
            return f'each lane is {{"label": "...", "rate": <number>}}, got {lane!r}'[:300]
        label, rate = lane.get("label"), lane.get("rate")
        if not isinstance(label, str) or not label.strip() or len(label) > LANE_LABEL_MAX:
            return f"a lane's label is a short text (at most {LANE_LABEL_MAX} characters), got {label!r}"
        if not is_number(rate) or not LANE_RATE[0] <= rate <= LANE_RATE[1]:
            return (f"a lane's rate is how many go through per second, from {LANE_RATE[0]:g} to {LANE_RATE[1]:g}; "
                    f"got {rate!r}")
    if state.get("icon", "car") not in LANE_ICONS:
        return f"LANES icon must be one of {list(LANE_ICONS)}, got {state.get('icon')!r}"
    return None


# SEESAW: a beam on a pivot, a load at each end, tipping towards the heavier one (a damped swing).
#   initial_state {"left": {"label": "Classe A", "weight": 30, "value": 15},
#                  "right": {"label": "Classe B", "weight": 5, "value": 10}, "unit": "/20"}
# "weight": how heavy the load is (> 0); "value" (optional, both or neither): the number at that end of
# the beam, which is then a scale from one value to the other. set_state {"left": true} / {"right":
# true} drops that load on its end (a side never set is there from the start); {"balanced": true}
# slides the pivot under the beam until it balances: it then stands at the weighted mean of the two
# values, shown under it.
SEESAW_LABEL_MAX = 30


# SPEED_RACE: two or three speeds on ONE track, to ONE scale (the analogy of "how much faster"):
#   initial_state {"distance": 1, "distance_unit": "m",
#                  "runners": [{"label": "Électron", "speed": 0.1, "unit": "mm/s", "icon": "atom"},
#                              {"label": "Signal", "speed": 200000, "unit": "km/s", "icon": "zap"}]}
# The fastest crosses the track in a few seconds on screen, the others at their share of its speed
# (an electron drifting at 0.1 mm/s does not move a pixel); each lane then gives the real time its
# runner takes ("5 ns", "2 h 47 min"), and the fastest how many times faster it goes than the slowest.
# Off at its pop, or at set_state {"go": true}.
RACE_SPEED_UNITS = {"mm/h": 1e-3 / 3600, "mm/s": 1e-3, "cm/s": 1e-2, "m/s": 1.0, "km/h": 1 / 3.6, "km/s": 1e3}
RACE_DISTANCE_UNITS = {"mm": 1e-3, "cm": 1e-2, "m": 1.0, "km": 1e3}
RACE_RUNNERS = (2, 3)
RACE_LABEL_MAX = 24


# POPULATION: a population drawn as a grid of dots (an icon array), each dot standing for "per" people
# (or things): its groups' shares seen at a glance (a rare disease and a test's false alarms, a vote).
#   initial_state {"total": 1000, "per": 10, "unit": "personnes",
#                  "groups": [{"id": "sick", "label": "Malades", "count": 10, "color": "#DC2626"},
#                             {"id": "false_alarm", "label": "Faux positifs", "count": 10, "color": "#F59E0B"}],
#                  "rest": "Bien portants"}
# "total" dots (POPULATION_DOTS), the groups' dots first, in order, the others grey ("rest" names
# them). set_state {"show": "<group id>"} colours that group in (a group never shown is coloured from
# the start); {"focus": ["<group id>", ...]} dims every other dot (among the positives only: who is
# ill?), {"focus": []} brings them back. The legend gives each group's count of people (count x per).
# TIDES: the Earth in its ocean, the Moon on its right; everything drawn and labelled by the renderer
# (initial_state: nothing needed). set_state, each on the words that say it:
#   {"points": true}    three points on the Earth-Moon line: "Point proche", "Centre", "Point opposé"
#   {"forces": true}    the Moon's pull on each, to scale: strongest at the near point, weakest opposite
#   {"relative": true}  what is left once the centre's pull is taken away: the near water pulled
#                       towards the Moon, the far water left behind: both move away from the centre
#   {"stretch": true}   the ocean stretches into two bulges ("bourrelets", high tide) on the Earth-Moon
#                       line, low tide between them
#   {"spin": true}      the Earth turns with a port on it: it passes under both bulges, two high tides a day
#   {"sun": "aligned"}  the Sun in line (bigger bulges: vives-eaux), {"sun": "square"} at a right
#                       angle (smaller: mortes-eaux)
# Never given any of them, it plays them in that order from its pop (the Sun left out).
# BREADBOARD: a circuit as it is built on a breadboard, laid out by the renderer (never coordinates
# from the brief): initial_state {"parts": [{"id": "r1", "kind": "RESISTOR", "label": "R1 10 kΩ"}, ...],
# "nets": [["+12 V", "r1.left", "op.vcc"], ["r1.right", "ctn.left", "op.in_minus"], ["0 V", "ctn.right"]]}.
# kinds and their leads in BB_KINDS (OPAMP: an 8-pin DIP, LM358 pinout); a net joins leads ("id.lead"),
# a net led by a supply name ("+12 V", "+5 V", "0 V", "GND") is on the board's red or blue rail. The
# parts go in, in their order: set_state {"step": n} shows the first n parts and their jumpers (never
# given: one part a second from its pop).
BB_KINDS = {"RESISTOR": ("left", "right"), "THERMISTOR": ("left", "right"), "DIODE": ("anode", "cathode"),
            "LED": ("anode", "cathode"), "HEATER": ("left", "right"), "POTENTIOMETER": ("left", "wiper", "right"),
            "MOSFET": ("gate", "drain", "source"), "BJT": ("base", "collector", "emitter"), "OPAMP": ("out", "in_minus", "in_plus", "gnd", "vcc")}
BB_RAIL = re.compile(r"\+\s?\d{1,2}(?:[.,]\d)?\s?V|0\s?V|GND")
BB_PARTS = (0, 12)            # 0: the board alone, its rails fed (the supply stage)
BB_LABEL_MAX = 24             # a label longer than this is shortened on the board (app/breadboard.py)
BB_ID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,15}")


def breadboard_problem(state):
    """Why a BREADBOARD initial_state is wrong (see above), or None."""
    parts, nets = state.get("parts"), state.get("nets")
    if not isinstance(parts, list) or not BB_PARTS[0] <= len(parts) <= BB_PARTS[1]:
        return f'BREADBOARD needs "parts": {BB_PARTS[0]} to {BB_PARTS[1]} parts {{"id", "kind", "label"}}, got {parts!r}'[:300]
    ids = []
    for p in parts:
        if not isinstance(p, dict) or not BB_ID.fullmatch(str(p.get("id", ""))) or p.get("kind") not in BB_KINDS:
            return f'BREADBOARD part {p!r}: "id" (letters, digits), "kind" one of {sorted(BB_KINDS)}'[:300]
        if p.get("label") is not None and not isinstance(p["label"], str):      # a long one is shortened when drawn
            return f'BREADBOARD part {p["id"]}: "label" is a text'
        ids.append(p["id"])
    if len(set(ids)) != len(ids):
        return f"BREADBOARD parts with the same id: {ids}"
    kinds = {p["id"]: p["kind"] for p in parts}
    if not parts and nets in (None, []):
        return None
    if not isinstance(nets, list) or not nets:
        return 'BREADBOARD needs "nets": lists of leads joined ("r1.right"), a supply name first for a rail ("+12 V")'
    seen = set()
    for net in nets:
        if not isinstance(net, list) or not 1 <= len(net) <= 12 or not all(isinstance(x, str) for x in net):
            return f"BREADBOARD net {net!r}: a list of 1 to 12 texts"[:300]
        leads = net[1:] if BB_RAIL.fullmatch(net[0]) else net
        for lead in leads:
            part_id, _, name = lead.partition(".")
            if part_id not in kinds or name not in BB_KINDS[kinds[part_id]]:
                return (f"BREADBOARD net {net!r}: {lead!r} is no lead (a part's id, a dot, one of its leads: "
                        f"{part_id} has {list(BB_KINDS.get(kinds.get(part_id), ()))})")[:300]
            if lead in seen:
                return f"BREADBOARD: {lead} is in two nets: one net per lead (join the two nets)"
            seen.add(lead)
        if len(leads) < 2 and not BB_RAIL.fullmatch(net[0]):
            return f"BREADBOARD net {net!r} joins nothing: two leads at least, or a supply and a lead"[:300]
    return None


# MICROCONTROLLER: a chip, inside it the program memory (its instructions, numbered) and ONE unit
# doing them: initial_state {"label": "Microcontrôleur", "instructions": ["lire Bouton 1", "lire
# Bouton 2", "calculer ET", "allumer Lampe"]} (1 to 8 short texts). set_state {"run": true}: a pointer
# goes down the program, each instruction travels to the unit and is done there, one after the other
# (then again from the top); {"run": false} stops it. Never given "run", it runs from its pop.
MCU_INSTRUCTIONS = (1, 8)
MCU_TEXT_MAX = 26


def mcu_problem(state):
    """Why a MICROCONTROLLER initial_state is wrong (see above), or None."""
    items = state.get("instructions")
    low, high = MCU_INSTRUCTIONS
    if items is not None and (not isinstance(items, list) or not low <= len(items) <= high
                              or any(not isinstance(i, str) or not i.strip() or len(i) > MCU_TEXT_MAX for i in items)):
        return (f'MICROCONTROLLER "instructions": {low} to {high} short texts (at most {MCU_TEXT_MAX} characters: '
                f'"lire Bouton 1", "calculer ET"), got {items!r}'[:300])
    return None


# TABLE: a table of short texts. initial_state {"columns": ["Année", "PIB (Md€)"], "rows": [["2022",
# "2 640"], ["2023", "2 800"]], "total": false} (1 to 6 columns, 1 to 8 rows, cells of at most 18
# characters). set_state {"fill": n}: the first n rows are in (never given: one row after the other from
# its pop); {"row": i} / {"column": j}: that row / column picked out (from 0; -1: none); {"total": true}:
# a last row "Total", each column of numbers summed by the program, never by the brief.
TABLE_LIMITS = {"columns": (1, 6), "rows": (1, 8)}
TABLE_CELL_MAX = 18


def table_problem(state):
    """Why a TABLE initial_state is wrong (see above), or None."""
    columns, rows = state.get("columns"), state.get("rows")
    low, high = TABLE_LIMITS["columns"]
    if not (isinstance(columns, list) and low <= len(columns) <= high and all(isinstance(c, str) and c.strip() for c in columns)):
        return f'TABLE "columns": {low} to {high} column names, got {columns!r}'[:300]
    low, high = TABLE_LIMITS["rows"]
    if not (isinstance(rows, list) and low <= len(rows) <= high
            and all(isinstance(r, list) and len(r) == len(columns) and all(isinstance(c, (str, int, float)) and not isinstance(c, bool) for c in r)
                    for r in rows)):
        return f'TABLE "rows": {low} to {high} rows of {len(columns)} cells (one per column), got {rows!r}'[:300]
    return None


# The simple pieces of the catalogue (app/docs/pieces/ORDRE.md); every number on screen is worked out by
# the renderer, never given by the brief.
#   TIMELINE {"events": [{"date": "1929", "label": "Krach boursier"}, ...]} 2 to 8 events, in order (to
#     scale when every date is a year); set_state {"step": n} the first n in, {"focus": i} one picked out.
#   FRACTION_BAR {"total": 4, "parts": [{"n": 1, "label": "Pizza mangée"}, {"n": 2}]} total 2 to 12, the
#     parts' n adding up to total at most; {"step": n} the first n parts coloured, {"sum": true} their sum
#     as a fraction and a percentage.
#   PIE_CHART {"slices": [{"label": "Logement", "value": 30}, ...], "unit": "€"} 2 to 7 slices of values
#     > 0, each one's share worked out; {"step": n}, {"focus": i} that slice pulled out.
#   UNIT_CONVERTER {"value": 2.5, "from": "km", "to": "m"} (units of one kind in UNIT_FACTORS); {"go":
#     true} the value moves along the units' ladder, the factor and the result shown.
#   TREE {"root": "Lancer", "branches": [{"label": "Pile", "p": 0.5, "branches": [...]}, ...]} 2 or 3
#     branches a node, 3 levels at most, "p" optional (a probability tree when given, adding up to 1);
#     {"level": n} the first n levels in, {"path": ["Pile", "Face"]} a path picked out, its probability
#     (the product) worked out.
#   SET_DIAGRAM {"a": {"label": "Sport", "count": 30}, "b": {"label": "Musique", "count": 20}, "both":
#     10, "total": 60} two sets; {"show": "a" | "b" | "both" | "either" | "only_a" | "neither"} that
#     region shaded and counted (a probability too when "total" is given).
#   GAME_MATRIX {"players": ["Firme A", "Firme B"], "strategies": [["Prix bas", "Prix haut"], ["Prix
#     bas", "Prix haut"]], "payoffs": [[[3, 3], [5, 1]], [[1, 5], [4, 4]]]} (2 x 2; payoffs[i][j] = [A's,
#     B's] when A plays i, B plays j); {"best": 0 | 1} that player's best answers underlined, {"nash":
#     true} the Nash equilibria found.
#   BAR_CHART {"bars": [{"label": "2022", "value": 5.2}, ...], "unit": "%", "line": 2} 2 to 10 bars to
#     one scale (negatives below the axis), "line" a reference; {"step": n}, {"focus": i}.
#   EQUATION_STEPS {"steps": ["2x + 3 = 11", "2x = 8", "x = 4"], "notes": ["-3", "÷ 2"]} 2 to 6 LaTeX
#     lines, a note (what is done to both sides) on each arrow between two; {"step": n}.
#   POWER_SUPPLY {"voltage": 12, "current_limit": 2, "label": "Alimentation"} wired by its ports negative,
#     positive; {"output": true} its output on, {"voltage": v} turned to v, {"cc": true} current limiting
#     (the CC light: the circuit asks more than the limit).
UNIT_FACTORS = {     # unit -> (kind, its value in the kind's base unit)
    "km": ("longueur", 1000), "hm": ("longueur", 100), "dam": ("longueur", 10), "m": ("longueur", 1), "dm": ("longueur", 0.1),
    "cm": ("longueur", 0.01), "mm": ("longueur", 0.001), "µm": ("longueur", 1e-6), "nm": ("longueur", 1e-9),
    "t": ("masse", 1000), "kg": ("masse", 1), "hg": ("masse", 0.1), "dag": ("masse", 0.01), "g": ("masse", 0.001),
    "dg": ("masse", 1e-4), "cg": ("masse", 1e-5), "mg": ("masse", 1e-6),
    "kL": ("volume", 1000), "hL": ("volume", 100), "daL": ("volume", 10), "L": ("volume", 1), "dL": ("volume", 0.1),
    "cL": ("volume", 0.01), "mL": ("volume", 0.001), "m³": ("volume", 1000), "dm³": ("volume", 1), "cm³": ("volume", 0.001),
    "km²": ("aire", 1e6), "ha": ("aire", 1e4), "a": ("aire", 100), "m²": ("aire", 1), "dm²": ("aire", 0.01), "cm²": ("aire", 1e-4),
    "mm²": ("aire", 1e-6), "h": ("durée", 3600), "min": ("durée", 60), "s": ("durée", 1), "ms": ("durée", 0.001),
    "km/h": ("vitesse", 1 / 3.6), "m/s": ("vitesse", 1), "kWh": ("énergie", 3.6e6), "Wh": ("énergie", 3600), "kJ": ("énergie", 1000),
    "J": ("énergie", 1), "kW": ("puissance", 1000), "W": ("puissance", 1), "mW": ("puissance", 0.001),
}


def _short_texts(items, low, high, what):
    if not (isinstance(items, list) and low <= len(items) <= high):
        return f"{what}: {low} to {high} of them, got {items!r}"[:300]
    return None


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# REAL_PART: one electronic part as it looks in real life (Fritzing drawings, CC BY-SA, electronics channel only).
# initial_state {"part": "resistor", "value": 4700, "label": "Résistance de 4,7 kΩ"} ("part" one of
# app/render/fritzing.REAL_PARTS; a resistor's "value" in ohms, two significant digits: its colour bands and the
# line that reads them are worked out by the program). set_state {"show": true}: the bands' reading appears;
# {"on": true}: an LED lights up.
# SENTENCE: a sentence as word tiles, each coloured by its role, for word order (German: the conjugated
# verb second in a main clause, sent to the end after weil / dass / wenn). initial_state {"words": [{"text":
# "Ich", "role": "subject"}, {"text": "lerne", "role": "verb"}, ...], "order": [0, 1, 2], "translation":
# "J'apprends l'allemand"} (2 to 14 words; role one of SENTENCE_ROLES; "order": the words shown at first,
# by index, default all in order). set_state {"order": [...]} the words slide to that order (a word left
# out fades away, a new one fades in); {"focus": i} picks word i out; {"step": n} the first n words of the
# first order in; {"translation": true} shows the French meaning under it.
SENTENCE_ROLES = ("subject", "verb", "conjunction", "object", "other", "punct")


def sentence_order_problem(order, count):
    """Why a SENTENCE "order" is wrong, or None: distinct word indexes from 0 to count - 1."""
    if not (isinstance(order, list) and order and all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < count
                                                       for i in order) and len(set(order)) == len(order)):
        return f'SENTENCE "order": distinct word indexes from 0 to {count - 1}, at least one, got {order!r}'[:300]
    return None


# The two fallbacks compared on the branch essai/objets-libres (2026-11-21), for a thing no piece shows (the QA's
# "unsupported", the closed orbit of the physics run): only one is offered to the LLM at a time (LBREEZE_FALLBACK).
# CARD_SCENE: initial_state {"cards": [{"icon": "orbit", "title": "La Lune", "text": "tombe sans cesse", "tone":
# "blue"}], "links": [{"from": 0, "to": 1, "label": "attire"}], "highlight": "tombe"} (1 to 4 cards; icon a Lucide
# name, an OBJECT icon name (drawn in relief) or a plain English word, the program picks the icon; title 28 characters, text 90; tone one of CARD_TONES;
# 0 to 3 links between cards; highlight a word of a card, underlined). set_state {"step": n} the first n cards in
# (default: one after the other); {"link": k} link k drawn; {"focus": i} card i picked out.
CARD_TONES = ("blue", "red", "green", "amber", "violet", "neutral")


def card_scene_problem(state):
    cards = state.get("cards")
    problem = _short_texts(cards, 1, 4, 'CARD_SCENE "cards"')
    if problem:
        return problem
    for c in cards:
        if not (isinstance(c, dict) and isinstance(c.get("icon"), str) and 0 < len(c["icon"]) <= 40
                and isinstance(c.get("title"), str) and 0 < len(c["title"].strip()) <= 28
                and (c.get("text") is None or isinstance(c["text"], str) and len(c["text"]) <= 90)
                and c.get("tone", "neutral") in CARD_TONES):
            return (f'CARD_SCENE card {str(c)[:120]}: {{"icon": "orbit" (a Lucide name or an English word), "title": '
                    f'28 characters, "text": 90 characters, "tone": one of {list(CARD_TONES)}}}')
    links = state.get("links") or []
    if not (isinstance(links, list) and len(links) <= 3 and all(
            isinstance(k, dict) and isinstance(k.get("from"), int) and isinstance(k.get("to"), int)
            and 0 <= k["from"] < len(cards) and 0 <= k["to"] < len(cards) and k["from"] != k["to"]
            and (k.get("label") is None or isinstance(k["label"], str) and len(k["label"]) <= 20) for k in links)):
        return f'CARD_SCENE "links": 0 to 3 of {{"from": i, "to": j, "label": 20 characters}} between cards 0..{len(cards) - 1}'
    highlight = state.get("highlight")
    if highlight is not None:
        texts = " ".join(f"{c['title']} {c.get('text') or ''}" for c in cards).lower()
        if not (isinstance(highlight, str) and highlight.strip() and highlight.lower() in texts):
            return f'CARD_SCENE "highlight": a word written on a card, got {highlight!r}'
    return None


# LANDSCAPE: a place drawn by the program (the user, 2026-11-21: the 3D drops of the water cycle "did not speak", nor
# the volcano's cards: they showed things, never how one goes to the other). initial_state {"view": "water", "flows":
# [{"from": "sea", "to": "cloud", "kind": "vapour", "label": "Évaporation"}], "labels": ["sea"], "focus": "cloud",
# "erupt": false} ("view" one of LANDSCAPE_PLACES; "from" / "to" places of that view; 0 to 5 flows, "kind" one of
# LANDSCAPE_FLOWS, label 24 characters; "labels": places named on the drawing, the program writes their French
# names; "erupt": a volcano erupting). set_state {"step": n} the first n flows drawn and moving; {"focus": place}
# that place picked out; {"erupt": true} the volcano erupts (magma up the conduit, ash plume, lava down the side).
LANDSCAPE_PLACES = {
    "water": {"sun": "Soleil", "sky": "Atmosphère", "cloud": "Nuage", "sea": "Océan", "land": "Continent",
              "plants": "Végétation", "mountain": "Montagne", "snow": "Neige", "river": "Rivière", "ground": "Sol",
              "groundwater": "Nappe phréatique"},
    "volcano": {"sky": "Atmosphère", "plume": "Panache de cendres", "crater": "Cratère", "lava": "Coulée de lave",
                "cone": "Cône volcanique", "conduit": "Cheminée", "chamber": "Chambre magmatique", "crust": "Croûte",
                "surface": "Surface"},
}
LANDSCAPE_FLOWS = ("vapour", "rain", "water", "ice", "magma", "gas", "heat")


def landscape_problem(state):
    view = state.get("view")
    if view not in LANDSCAPE_PLACES:
        return f'LANDSCAPE "view" one of {list(LANDSCAPE_PLACES)}, got {view!r}'
    places = LANDSCAPE_PLACES[view]
    flows = state.get("flows") or []
    if not (isinstance(flows, list) and len(flows) <= 5):
        return 'LANDSCAPE "flows": 0 to 5 of {"from": place, "to": place, "kind": ..., "label": ...}'
    for f in flows:
        if not (isinstance(f, dict) and f.get("from") in places and f.get("to") in places and f["from"] != f["to"]
                and f.get("kind", "water") in LANDSCAPE_FLOWS
                and (f.get("label") is None or isinstance(f["label"], str) and len(f["label"]) <= 24)):
            return (f'LANDSCAPE flow {str(f)[:120]}: "from" and "to" two places of the {view} view ({", ".join(places)}), '
                    f'"kind" one of {list(LANDSCAPE_FLOWS)}, "label" 24 characters')[:400]
    labels = state.get("labels") or []
    if not (isinstance(labels, list) and len(labels) <= 8 and all(l in places for l in labels)):
        return f'LANDSCAPE "labels": up to 8 places of the {view} view ({", ".join(places)}), got {labels!r}'[:400]
    if state.get("focus") is not None and state["focus"] not in places:
        return f'LANDSCAPE "focus": a place of the {view} view ({", ".join(places)}), got {state["focus"]!r}'[:400]
    if state.get("erupt") is not None and not (isinstance(state["erupt"], bool) and (view == "volcano" or not state["erupt"])):
        return 'LANDSCAPE "erupt": true or false, only for the volcano view'
    return None


def simple_piece_problem(kind, state):
    """Why a simple catalogue piece's initial_state is wrong (see above), or None."""
    if kind in _DRAWN:                       # app/pieces: each piece checks its own figures
        return _DRAWN[kind].problem(state)
    if kind == "LANDSCAPE":
        return landscape_problem(state)
    if kind == "CARD_SCENE":
        return card_scene_problem(state)
    if kind == "SENTENCE":
        words = state.get("words")
        problem = _short_texts(words, 2, 14, 'SENTENCE "words"')
        if problem:
            return problem
        for w in words:
            if not (isinstance(w, dict) and isinstance(w.get("text"), str) and w["text"].strip() and len(w["text"]) <= 24
                    and w.get("role", "other") in SENTENCE_ROLES):
                return f'SENTENCE word {w!r}: {{"text": "lerne", "role": one of {list(SENTENCE_ROLES)}}}'[:300]
        if "order" in state:
            problem = sentence_order_problem(state["order"], len(words))
            if problem:
                return problem
        if state.get("translation") is not None and not (isinstance(state["translation"], str) and len(state["translation"]) <= 120):
            return 'SENTENCE "translation": the French meaning, 120 characters at most'
        if state.get("label") is not None and not (isinstance(state["label"], str) and len(state["label"]) <= 40):
            return 'SENTENCE "label": a short French caption, 40 characters at most'
        if state.get("verdict") not in (None, "wrong", "right"):
            return f'SENTENCE "verdict": "wrong" or "right", got {state.get("verdict")!r}'
        return None
    if kind == "TIMELINE":
        events = state.get("events")
        return _short_texts(events, 2, 8, 'TIMELINE "events"') or next(
            (f'TIMELINE event {e!r}: {{"date": "1929", "label": "..."}}'[:300] for e in events
             if not (isinstance(e, dict) and isinstance(e.get("date"), (str, int)) and isinstance(e.get("label"), str))), None)
    if kind == "FRACTION_BAR":
        total, parts = state.get("total"), state.get("parts")
        if not (isinstance(total, int) and not isinstance(total, bool) and 2 <= total <= 12):
            return f'FRACTION_BAR "total": a whole number from 2 to 12, got {total!r}'
        if not (isinstance(parts, list) and 1 <= len(parts) <= 4 and all(isinstance(p, dict) and isinstance(p.get("n"), int) and p["n"] > 0 for p in parts)
                and sum(p["n"] for p in parts) <= total):
            return f'FRACTION_BAR "parts": 1 to 4 parts {{"n": 1, "label": "..."}}, their n adding up to {total} at most, got {parts!r}'[:300]
        return None
    if kind == "PIE_CHART":
        slices = state.get("slices")
        return _short_texts(slices, 2, 7, 'PIE_CHART "slices"') or next(
            (f'PIE_CHART slice {s!r}: {{"label": "...", "value": a number > 0}}'[:300] for s in slices
             if not (isinstance(s, dict) and isinstance(s.get("label"), str) and _number(s.get("value")) and s["value"] > 0)), None)
    if kind == "UNIT_CONVERTER":
        a, b = UNIT_FACTORS.get(state.get("from")), UNIT_FACTORS.get(state.get("to"))
        if not _number(state.get("value")):
            return f'UNIT_CONVERTER "value" is a number, got {state.get("value")!r}'
        if a is None or b is None or a[0] != b[0]:
            return (f'UNIT_CONVERTER "from" and "to" are units of one kind among {sorted(UNIT_FACTORS)}, '
                    f'got {state.get("from")!r} -> {state.get("to")!r}')[:400]
        return None
    if kind == "TREE":
        def check(branches, depth):
            if not (isinstance(branches, list) and 2 <= len(branches) <= 3):
                return f'TREE: 2 or 3 branches a node, got {branches!r}'[:300]
            if depth > 3:
                return "TREE: 3 levels at most"
            ps = [b.get("p") for b in branches if isinstance(b, dict)]
            if any(p is not None for p in ps) and not (all(_number(p) and 0 <= p <= 1 for p in ps) and abs(sum(ps) - 1) < 1e-6):
                return f'TREE: the "p" of one node\'s branches are between 0 and 1 and add up to 1, got {ps!r}'
            for b in branches:
                if not (isinstance(b, dict) and isinstance(b.get("label"), str) and b["label"].strip()):
                    return f'TREE branch {b!r}: {{"label": "...", "p": 0.5, "branches": [...]}}'[:300]
                if b.get("branches") is not None:
                    problem = check(b["branches"], depth + 1)
                    if problem:
                        return problem
            return None
        return check(state.get("branches"), 1)
    if kind == "SET_DIAGRAM":
        a, b, both = state.get("a"), state.get("b"), state.get("both", 0)
        for name, s in (("a", a), ("b", b)):
            if not (isinstance(s, dict) and isinstance(s.get("label"), str) and isinstance(s.get("count"), int) and s["count"] >= 0):
                return f'SET_DIAGRAM "{name}": {{"label": "...", "count": a whole number}}, got {s!r}'[:300]
        if not (isinstance(both, int) and 0 <= both <= min(a["count"], b["count"])):
            return f'SET_DIAGRAM "both" is a whole number, at most each set\'s count, got {both!r}'
        total = state.get("total")
        if total is not None and not (isinstance(total, int) and total >= a["count"] + b["count"] - both):
            return f'SET_DIAGRAM "total" is at least the union ({a["count"] + b["count"] - both}), got {total!r}'
        return None
    if kind == "GAME_MATRIX":
        players, strategies, payoffs = state.get("players"), state.get("strategies"), state.get("payoffs")
        if not (isinstance(players, list) and len(players) == 2 and all(isinstance(p, str) for p in players)):
            return f'GAME_MATRIX "players": two names, got {players!r}'
        if not (isinstance(strategies, list) and len(strategies) == 2 and all(isinstance(s, list) and len(s) == 2 and all(isinstance(x, str) for x in s) for s in strategies)):
            return f'GAME_MATRIX "strategies": two strategies for each player, got {strategies!r}'[:300]
        if not (isinstance(payoffs, list) and len(payoffs) == 2 and all(isinstance(r, list) and len(r) == 2 and all(
                isinstance(c, list) and len(c) == 2 and all(_number(v) for v in c) for c in r) for r in payoffs)):
            return f'GAME_MATRIX "payoffs": 2 x 2 cells of [A\'s payoff, B\'s payoff], got {payoffs!r}'[:300]
        return None
    if kind == "BAR_CHART":
        bars = state.get("bars")
        return _short_texts(bars, 2, 10, 'BAR_CHART "bars"') or next(
            (f'BAR_CHART bar {b!r}: {{"label": "...", "value": a number}}'[:300] for b in bars
             if not (isinstance(b, dict) and isinstance(b.get("label"), (str, int)) and _number(b.get("value")))), None) or (
            None if state.get("line") is None or _number(state["line"]) else f'BAR_CHART "line" is a number, got {state["line"]!r}')
    if kind == "EQUATION_STEPS":
        steps, notes = state.get("steps"), state.get("notes", [])
        return _short_texts(steps, 2, 6, 'EQUATION_STEPS "steps"') or (
            None if all(isinstance(s, str) and s.strip() and len(s) <= 160 for s in steps) and isinstance(notes, list)
            and len(notes) <= len(steps) - 1 and all(isinstance(n, str) for n in notes)
            else f'EQUATION_STEPS: "steps" short LaTeX lines, "notes" one text per arrow between two, got {steps!r}, {notes!r}'[:300])
    if kind == "REAL_PART":
        from app.render.fritzing import REAL_PARTS, nearest_two_digits, resistor_bands
        part = state.get("part")
        if part not in REAL_PARTS:
            return f'REAL_PART "part" one of {list(REAL_PARTS)}, got {part!r}'[:300]
        if part == "resistor":
            value = state.get("value")
            if resistor_bands(value) is None:
                return (f'REAL_PART resistor "value": its resistance in ohms with two significant digits, the colour code '
                        f'shows only those (220, 4700, 10000), got {value!r}: use {nearest_two_digits(value)!r}')[:300]
        if state.get("label") is not None and not (isinstance(state["label"], str) and len(state["label"]) <= 40):
            return 'REAL_PART "label": a short French caption, 40 characters at most'
        return None
    if kind == "PART_3D":
        from app.render.kicad3d import names
        if state.get("part") not in names():
            return f'PART_3D "part" one of {list(names())}, got {state.get("part")!r}'[:300]
        if state.get("label") is not None and not (isinstance(state["label"], str) and len(state["label"]) <= 40):
            return 'PART_3D "label": a short French caption, 40 characters at most'
        return None
    if kind in SIGNAL_CHECKS:                # app/signals.py: the instruments and the signals worked out exactly
        from app import signals
        return getattr(signals, SIGNAL_CHECKS[kind])(state)
    if kind == "POWER_SUPPLY":
        v, limit = state.get("voltage", 12), state.get("current_limit", 1)
        if not (_number(v) and 0 <= v <= 60 and _number(limit) and 0 < limit <= 20):
            return f'POWER_SUPPLY "voltage" 0 to 60 V, "current_limit" up to 20 A, got {v!r}, {limit!r}'
        return None
    return None


# Physics pieces (app/docs/pieces/ORDRE.md), worked out by the renderer from the data (exact solutions,
# conservation laws), never from figures in the brief:
#   FREE_BODY {"body": "block" | "ball", "mass": 2, "incline": 30, "forces": [{"name": "Poids", "symbol": "P",
#     "x": 0, "y": -19.6}, ...]} 1 to 5 forces in N (x right, y up); {"step": n} the first n forces, {"axes":
#     true} the axes (along the slope on an incline), {"project": true} each force's components, {"sum":
#     true} the resultant and a = ΣF / m (or the balance), {"move": true} the body moving as it says.
#   KINEMATICS {"kind": "projectile" | "uniform" | "accelerated" | "free_fall", "v0": [10, 5], "a": 2, "g":
#     9.8}; {"go": true}, {"strobe": true} images at equal times, {"vectors": true} v (green) and a (red),
#     {"graphs": true} x(t) and v(t) traced.
#   COLLISION {"m1": 2, "v1": 5, "m2": 3, "v2": -2, "type": "elastic" | "inelastic"} (kg, m/s); {"go": true},
#     {"balance": true} momentum and kinetic energy before and after.
#   OSCILLATOR {"kind": "spring", "k": 100, "m": 1, "damping": 0.1, "x0": 0.1} or {"kind": "pendulum", "L": 1,
#     "theta0": 20, "g": 9.8}; {"go": true}, {"energy": true} kinetic and potential energies, {"graph":
#     true} x(t) traced, {"period": true} the period, worked out.
#   ORBIT {"e": 0.5, "central": "Terre", "body": "Satellite"} (eccentricity 0 to 0.8); {"go": true},
#     {"force": true} the pull towards the centre, {"speed": true} the velocity (faster near the centre),
#     {"areas": true} two equal areas swept in equal times (Kepler's second law).
PHYS_PIECES = ("FREE_BODY", "KINEMATICS", "COLLISION", "OSCILLATOR", "ORBIT")


def phys_piece_problem(kind, state):
    """Why a physics piece's initial_state is wrong (see above), or None."""
    num = _number
    if kind == "FREE_BODY":
        forces = state.get("forces")
        if not (isinstance(forces, list) and 1 <= len(forces) <= 5 and all(isinstance(f, dict) and isinstance(f.get("name"), str)
                and num(f.get("x", 0)) and num(f.get("y", 0)) and (f.get("x", 0) or f.get("y", 0)) for f in forces)):
            return f'FREE_BODY "forces": 1 to 5 {{"name": "Poids", "symbol": "P", "x": 0, "y": -19.6}} (N, not both 0), got {forces!r}'[:300]
        if not (num(state.get("mass", 1)) and state.get("mass", 1) > 0 and num(state.get("incline", 0)) and 0 <= state.get("incline", 0) < 80):
            return 'FREE_BODY "mass" > 0 kg, "incline" 0 to 80 degrees'
        return None
    if kind == "KINEMATICS":
        if state.get("kind", "projectile") not in ("projectile", "uniform", "accelerated", "free_fall"):
            return f'KINEMATICS "kind" is projectile, uniform, accelerated or free_fall, got {state.get("kind")!r}'
        v0 = state.get("v0", [10, 5])
        if not (isinstance(v0, list) and len(v0) == 2 and all(num(v) for v in v0) and 0 <= abs(v0[0]) + abs(v0[1]) <= (3e8 if state.get("kind") == "uniform" else 3000)):      # sound goes 340 m/s: refused over 200, it was drawn at 3,4 (trial « orage », 2026-12-27)
            return f'KINEMATICS "v0": [vx, vy] in m/s (3000 at most, light speed for "uniform"), got {v0!r}'
        time = state.get("time", 4)
        if not (num(time) and 0 < time <= 1e6) or ("time" in state and state.get("kind") not in ("uniform", "accelerated")):
            return f'KINEMATICS "time": how many seconds it moves, "uniform" or "accelerated" only, got {time!r}'
        if state.get("kind") in ("uniform", "accelerated") and v0[1]:
            return 'KINEMATICS "uniform" and "accelerated" go along a straight line: "v0": [speed, 0]'
        height = state.get("height", 0)
        if not (num(height) and 0 <= height <= 10000):
            return f'KINEMATICS "height": the metres above the ground at the start, 0 to 10000, got {height!r}'
        if state.get("kind", "projectile") == "projectile" and v0[1] <= 0 and not height:
            return 'KINEMATICS: a projectile is thrown upwards (vy > 0), or from a "height" (m) above the ground ([5, 0]: straight ahead)'
        if state.get("beside") and not (state.get("kind", "projectile") == "projectile" and height and v0[1] == 0):
            return 'KINEMATICS "beside": a ball let go at the same time, only next to one thrown straight ahead: "v0": [5, 0] and a "height"'
        return None
    if kind == "COLLISION":
        if not all(num(state.get(k)) for k in ("m1", "v1", "m2", "v2")) or state["m1"] <= 0 or state["m2"] <= 0:
            return 'COLLISION needs "m1", "m2" (kg, > 0), "v1", "v2" (m/s)'
        if state["v1"] - state["v2"] <= 0:
            return "COLLISION: the bodies must close in (v1 > v2: 1 on the left, 2 on the right)"
        if state.get("type", "elastic") not in ("elastic", "inelastic"):
            return 'COLLISION "type" is elastic or inelastic'
        return None
    if kind == "OSCILLATOR":
        if state.get("kind", "spring") == "pendulum":
            if not (num(state.get("L", 1)) and state.get("L", 1) > 0 and num(state.get("theta0", 20)) and 0 < state.get("theta0", 20) <= 80):
                return 'OSCILLATOR pendulum: "L" > 0 m, "theta0" 0 to 80 degrees'
            return None
        if not (num(state.get("k", 100)) and state.get("k", 100) > 0 and num(state.get("m", 1)) and state.get("m", 1) > 0
                and num(state.get("damping", 0)) and 0 <= state.get("damping", 0) < 1):
            return 'OSCILLATOR spring: "k" > 0 N/m, "m" > 0 kg, "damping" 0 to 1'
        return None
    if kind == "ORBIT":
        e = state.get("e", 0.5)
        return None if num(e) and 0 <= e <= 0.8 else f'ORBIT "e" (eccentricity) 0 to 0.8, got {e!r}'
    return None


SIGNAL_CHECKS = {"FUNCTION_GENERATOR": "generator_problem", "OSCILLOSCOPE": "scope_problem", "BODE_PLOT": "bode_problem",
                 "TIMING_DIAGRAM": "timing_problem", "SPECTRUM": "spectrum_problem"}
SIMPLE_PIECES = ("TIMELINE", "FRACTION_BAR", "PIE_CHART", "UNIT_CONVERTER", "TREE", "SET_DIAGRAM", "GAME_MATRIX", "BAR_CHART",
                 "EQUATION_STEPS", "POWER_SUPPLY", "SENTENCE", "REAL_PART", "CARD_SCENE", "LANDSCAPE",
                 "FUNCTION_GENERATOR", "OSCILLOSCOPE", "BODE_PLOT", "TIMING_DIAGRAM", "SPECTRUM",
                 "PART_3D") + tuple(_DRAWN)


# CHAIN: steps or causes in boxes, each with an arrow to the next. initial_state {"steps": ["Taux en
# hausse", "Crédit plus cher", "Moins d'investissement"], "loop": false} (2 to 6 steps; "loop": an arrow
# from the last back to the first, a cycle). set_state {"step": n}: the first n boxes and their arrows
# (never given: one after the other from its pop); {"focus": i}: that box picked out.
CHAIN_STEPS = (2, 6)


def chain_problem(state):
    """Why a CHAIN initial_state is wrong (see above), or None."""
    steps = state.get("steps")
    low, high = CHAIN_STEPS
    if not (isinstance(steps, list) and low <= len(steps) <= high and all(isinstance(s, str) and s.strip() for s in steps)):
        return f'CHAIN "steps": {low} to {high} short texts, got {steps!r}'[:300]
    if not isinstance(state.get("loop", False), bool):
        return f'CHAIN "loop" is true or false, got {state.get("loop")!r}'
    return None


# WAVE: a mechanical wave drawn by the renderer: a real undulating line travelling across. initial_state
# {"mode": "rope" | "water" | "crowd" | "spring", "kind": "pulse" | "continuous", "label": "Corde"}:
# rope: a rope and its points; water: the sea's surface, a buoy on it; crowd: a row of spectators
# standing up and sitting down in turn (an ola); spring: coils squeezed and spread (a longitudinal
# wave, as sound in the air: compressions named). set_state {"go": true} sends the wave (never given:
# from the pop); {"mark": true} picks out one point (the buoy, one spectator) that only goes up and
# down, or back and forth, never along; {"energy": true}: an arrow "Énergie" travelling with the crest;
# {"go": false} stops it. "kind": "standing": a standing wave on a rope tied at both ends (rope mode):
# nodes that never move, named, antinodes swinging most; {"parts": true} draws the two waves going
# opposite ways, each on its own rope over it, whose sum it is; "loops": 1 to 6 antinodes (the harmonic).
WAVE_MODES = ("rope", "water", "crowd", "spring")
WAVE_KINDS = ("pulse", "continuous", "standing")


def wave_problem(state):
    """Why a WAVE initial_state is wrong (see above), or None."""
    if state.get("mode", "rope") not in WAVE_MODES:
        return f'WAVE "mode" is one of {list(WAVE_MODES)}, got {state.get("mode")!r}'
    if state.get("kind", "pulse") not in WAVE_KINDS:
        return f'WAVE "kind" is one of {list(WAVE_KINDS)}, got {state.get("kind")!r}'
    label = state.get("label")
    if label is not None and not isinstance(label, str):
        return f'WAVE "label" is a text, got {label!r}'
    loops = state.get("loops", 3)
    if not isinstance(loops, int) or isinstance(loops, bool) or not 1 <= loops <= 6:
        return f'WAVE "loops" (a standing wave\'s antinodes, its harmonic) is a whole number from 1 to 6, got {loops!r}'
    return None


# TUNNEL: the quantum tunnel effect, drawn by the renderer: the view zooms in on a tube, a blue dot
# in it, the wall a vertical line across the tube. initial_state (all optional): {"particle":
# "Particule", "barrier": "Mur", "zoom": true}. set_state, on the words that say it:
#   {"bounce": true}    what we expect: the dot runs into the wall and bounces back
#   {"tunnel": true}    the quantum effect: the dot reaches the wall and comes out on the other side,
#                       the wall left whole
# Never given any, it zooms in and tunnels through.
TUNNEL_LABEL_MAX = 24


def tunnel_problem(state):
    """Why a TUNNEL initial_state is wrong (see above), or None."""
    for key in ("particle", "barrier"):
        value = state.get(key)
        if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > TUNNEL_LABEL_MAX):
            return f'TUNNEL "{key}" is a short text (at most {TUNNEL_LABEL_MAX} characters), got {value!r}'
    if "zoom" in state and not isinstance(state["zoom"], bool):
        return f'TUNNEL "zoom" is true or false, got {state["zoom"]!r}'
    return None


# LOGIC_CIRCUIT: a small logic diagram, laid out and wired by the renderer from what feeds what:
#   initial_state {"inputs": [{"id": "a", "label": "Interrupteur 1"}, {"id": "b", "label": "Interrupteur 2"}],
#                  "gates": [{"id": "g1", "type": "AND", "in": ["a", "b"]}, {"id": "g2", "type": "NOT", "in": ["g1"]}],
#                  "outputs": [{"id": "lamp", "label": "Lampe", "from": "g2"}],
#                  "values": {"a": 0, "b": 0}}
# Each gate takes two inputs (one for NOT), from inputs or earlier gates; an output shows one input or
# gate. A wire at 1 glows, at 0 is grey; each gate's value is shown; an output lamp lights at 1.
# set_state {"a": 1} sets an input (its id as the key, 0 or 1); {"mode": "sequential"}: from then on
# the gates work one after the other (a program's steps, LOGIC_STEP s each), {"mode": "parallel"}
# (the default) all at once (a circuit).
LOGIC_GATES = {"AND": 2, "OR": 2, "XOR": 2, "NAND": 2, "NOR": 2, "NOT": 1}
LOGIC_LIMITS = {"inputs": (1, 4), "gates": (1, 6), "outputs": (1, 3)}
LOGIC_LABEL_MAX = 24
LOGIC_ID = re.compile(r"[a-z][a-z0-9_]{0,15}")
LOGIC_RESERVED = {"mode", "on", "active", "highlighted", "dimmed", "closed"}


def logic_problem(state):
    """Why a LOGIC_CIRCUIT initial_state is wrong (see above), or None."""
    parts = {}
    for key, (low, high) in LOGIC_LIMITS.items():
        items = state.get(key)
        if not isinstance(items, list) or not low <= len(items) <= high:
            return (f'LOGIC_CIRCUIT needs "{key}": {low} to {high} items (see the example: inputs {{"id", "label"}}, '
                    f'gates {{"id", "type", "in"}}, outputs {{"id", "label", "from"}}); got {items!r}'[:300])
        parts[key] = items
    known = []
    for key, fields in (("inputs", {"id", "label"}), ("gates", {"id", "type", "in", "label"}), ("outputs", {"id", "label", "from"})):
        for item in parts[key]:
            if not isinstance(item, dict) or set(item) - fields:
                return f'a {key[:-1]} is {sorted(fields)}, got {item!r}'[:300]
            if not isinstance(item.get("id"), str) or not LOGIC_ID.fullmatch(item["id"]) or item["id"] in known \
                    or item["id"] in LOGIC_RESERVED:
                return f'each id is short, lower case, its own (not {sorted(LOGIC_RESERVED)}): got {item.get("id")!r}'
            if "label" in item and (not isinstance(item["label"], str) or len(item["label"]) > LOGIC_LABEL_MAX):
                return f"a label is a short text (at most {LOGIC_LABEL_MAX} characters), got {item.get('label')!r}"
            if key == "gates":
                if item.get("type") not in LOGIC_GATES:
                    return f'a gate\'s "type" is one of {list(LOGIC_GATES)}, got {item.get("type")!r}'
                feeds = item.get("in")
                if not isinstance(feeds, list) or len(feeds) != LOGIC_GATES[item["type"]] or any(f not in known for f in feeds):
                    return (f'gate {item["id"]}: "in" lists {LOGIC_GATES[item["type"]]} ids of inputs or earlier gates '
                            f'(NOT takes one, the others two); got {feeds!r}')
            if key == "outputs" and item.get("from") not in known:
                return f'output {item["id"]}: "from" is an input or gate id, got {item.get("from")!r}'
            known.append(item["id"])
    values = state.get("values", {})
    if not isinstance(values, dict) or any(k not in [i["id"] for i in parts["inputs"]] or v not in (0, 1, True, False)
                                           for k, v in values.items()):
        return f'"values" gives inputs their first value, 0 or 1: {{"a": 0}}; got {values!r}'[:300]
    return None


# FPGA_GRID: an FPGA's inside, a grid of logic blocks with routing channels between them:
#   initial_state {"cols": 4, "rows": 3, "design": ["ET", "OU", "NON", "Compteur"], "design2": ["Filtre", "ET"]}
# set_state {"configure": true}: the bitstream comes in and places "design" in the blocks, one after
# the other, the routing between them lit (more functions than blocks: the extra ones stay outside,
# in red, "ressources insuffisantes"); {"run": true}: every configured block works at once (signals
# along all the lit routes); {"reconfigure": true}: the blocks are cleared and "design2" is placed;
# {"zoom": "ET"} (a function's name, or a block's number): the view zooms on that block, its inside
# drawn (the gate, or a small table for another function), {"zoom": false} back out; {"wire": true}:
# the interconnect, switches between the blocks closing one route after the other, signals running.
FPGA_SIZE = {"cols": (2, 6), "rows": (2, 4)}
FPGA_DESIGN_MAX = 30
FPGA_LABEL_MAX = 18      # shown on two lines past 9 characters when it has a space


def fpga_problem(state):
    """Why an FPGA_GRID initial_state is wrong (see above), or None."""
    for key, (low, high) in FPGA_SIZE.items():
        value = state.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
            return f'FPGA_GRID needs "{key}": a whole number from {low} to {high}, got {value!r}'
    for key in ("design", "design2"):
        design = state.get(key)
        if design is None and key == "design2":
            continue
        if not isinstance(design, list) or not 1 <= len(design) <= FPGA_DESIGN_MAX \
                or any(not isinstance(d, str) or not d.strip() or len(d) > FPGA_LABEL_MAX for d in design):
            return (f'"{key}" lists the functions placed in the blocks, 1 to {FPGA_DESIGN_MAX} short texts (at most '
                    f'{FPGA_LABEL_MAX} characters: "ET", "Compteur"); got {design!r}'[:300])
    return None


POPULATION_DOTS = (10, 1000)
POPULATION_GROUPS = (1, 4)
POPULATION_LABEL_MAX = 28
HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
GROUP_ID = re.compile(r"[A-Za-z0-9_-]{1,24}")


def population_problem(state):
    """Why a POPULATION initial_state is wrong (see above), or None."""
    total, per = state.get("total"), state.get("per", 1)
    if not isinstance(total, int) or isinstance(total, bool) or not POPULATION_DOTS[0] <= total <= POPULATION_DOTS[1]:
        return (f'POPULATION needs "total": the number of dots, a whole number from {POPULATION_DOTS[0]} to '
                f'{POPULATION_DOTS[1]} (10 000 people: 1000 dots with "per": 10); got {total!r}')
    if not is_number(per) or per < 1 or per != int(per):
        return f'"per" is how many people one dot stands for, a whole number from 1; got {per!r}'
    if not isinstance(state.get("unit", "personnes"), str) or len(state.get("unit", "personnes")) > 16:
        return f'"unit" is what is counted, a short word ("personnes", "votants"); got {state.get("unit")!r}'
    groups = state.get("groups")
    if not isinstance(groups, list) or not POPULATION_GROUPS[0] <= len(groups) <= POPULATION_GROUPS[1]:
        return (f'POPULATION needs "groups": {POPULATION_GROUPS[0]} to {POPULATION_GROUPS[1]} of {{"id": "sick", '
                f'"label": "Malades", "count": <dots>, "color": "#RRGGBB"}}; got {groups!r}'[:300])
    ids = []
    for group in groups:
        if not isinstance(group, dict) or set(group) - {"id", "label", "count", "color"}:
            return f'a group is {{"id", "label", "count", "color"}}, got {group!r}'[:300]
        if not isinstance(group.get("id"), str) or not GROUP_ID.fullmatch(group["id"]) or group["id"] in ids:
            return f'a group\'s "id" is a short name of its own (letters, digits, _ and -), got {group.get("id")!r}'
        ids.append(group["id"])
        if not isinstance(group.get("label"), str) or not group["label"].strip() or len(group["label"]) > POPULATION_LABEL_MAX:
            return f"a group's label is a short text (at most {POPULATION_LABEL_MAX} characters), got {group.get('label')!r}"
        if not isinstance(group.get("count"), int) or isinstance(group["count"], bool) or group["count"] < 1:
            return (f'a group\'s "count" is its number of dots, a whole number from 1 (a group under one dot: '
                    f'make "per" smaller); got {group.get("count")!r}')
        if "color" in group and not (isinstance(group["color"], str) and HEX_COLOR.fullmatch(group["color"])):
            return f'a group\'s "color" is "#RRGGBB", got {group.get("color")!r}'
    if sum(g["count"] for g in groups) > total:
        return f'the groups have {sum(g["count"] for g in groups)} dots in all, more than "total" ({total})'
    rest = state.get("rest", "")
    if not isinstance(rest, str) or len(rest) > POPULATION_LABEL_MAX:
        return f'"rest" names the grey dots, a short text (at most {POPULATION_LABEL_MAX} characters); got {rest!r}'
    return None


def race_problem(state):
    """Why a SPEED_RACE initial_state is wrong (see above), or None."""
    if not is_number(state.get("distance")) or state["distance"] <= 0 or state.get("distance_unit") not in RACE_DISTANCE_UNITS:
        return (f'SPEED_RACE needs the track\'s length: "distance": <number > 0>, "distance_unit": one of '
                f'{list(RACE_DISTANCE_UNITS)}; got {state.get("distance")!r} {state.get("distance_unit")!r}')
    runners = state.get("runners")
    if not isinstance(runners, list) or not RACE_RUNNERS[0] <= len(runners) <= RACE_RUNNERS[1]:
        return (f'SPEED_RACE needs "runners": {RACE_RUNNERS[0]} to {RACE_RUNNERS[1]} of {{"label": "...", "speed": '
                f'<number > 0>, "unit": one of {list(RACE_SPEED_UNITS)}, "icon": <an OBJECT icon>}}; got {runners!r}'[:300])
    for runner in runners:
        if not isinstance(runner, dict) or set(runner) - {"label", "speed", "unit", "icon"}:
            return f'a runner is {{"label", "speed", "unit", "icon"}}, got {runner!r}'[:300]
        if not isinstance(runner.get("label"), str) or not runner["label"].strip() or len(runner["label"]) > RACE_LABEL_MAX:
            return f"a runner's label is a short text (at most {RACE_LABEL_MAX} characters), got {runner.get('label')!r}"
        if not is_number(runner.get("speed")) or runner["speed"] <= 0 or runner.get("unit") not in RACE_SPEED_UNITS:
            return (f'a runner\'s "speed" is a number > 0 (a thing at rest does not race: another runner, that really moves, or another drawing; never a tiny speed in its place) in "unit", one of {list(RACE_SPEED_UNITS)} (0.1 mm/s, '
                    f'200000 km/s); got {runner.get("speed")!r} {runner.get("unit")!r}')
        if runner.get("icon", DEFAULT_OBJECT_ICON) not in OBJECT_ICON_NAMES:
            return f"a runner's icon is an OBJECT icon, got {runner.get('icon')!r}"
    return None


def seesaw_problem(state):
    """Why a SEESAW initial_state is wrong (see above), or None."""
    sides = [state.get(side) for side in ("left", "right")]
    for side, load in zip(("left", "right"), sides):
        if not isinstance(load, dict) or set(load) - {"label", "weight", "value"}:
            return f'SEESAW needs "{side}": {{"label": "...", "weight": <number > 0>, "value": <number, optional>}}, got {load!r}'[:300]
        if not is_number(load.get("weight")) or load["weight"] <= 0:
            return f'the {side} load\'s "weight" must be a number > 0, got {load.get("weight")!r}'
        if not isinstance(load.get("label", ""), str) or len(load.get("label", "")) > SEESAW_LABEL_MAX:
            return f"the {side} load's label is a short text (at most {SEESAW_LABEL_MAX} characters)"
        if "value" in load and not is_number(load["value"]):
            return f'the {side} load\'s "value" must be a number, got {load["value"]!r}'
    if ("value" in sides[0]) != ("value" in sides[1]):
        return 'give a "value" to both loads or to neither'
    if not isinstance(state.get("unit", ""), str) or len(state.get("unit", "")) > 8:
        return '"unit" is a short text (at most 8 characters), e.g. "/20", "€"'
    return None


# Semantic positions -> scene coordinates (x right, y up; the frame is 14.2 x 8 units).
SEMANTIC_COLUMNS = {"LEFT": -4.6, "CENTER": 0.0, "RIGHT": 4.6}
SEMANTIC_ROWS = {"TOP": 1.45, "MIDDLE": -0.45, "BOTTOM": -2.3}


def scene_point(position):
    """"TOP_LEFT" or [x, y, z] -> (x, y) in scene units."""
    if isinstance(position, str):
        row, column = "MIDDLE", "CENTER"
        for part in position.upper().split("_"):
            row = part if part in SEMANTIC_ROWS else row
            column = part if part in SEMANTIC_COLUMNS else column
        return SEMANTIC_COLUMNS[column], SEMANTIC_ROWS[row]
    return float(position[0]), float(position[1])


def split_pin(pin):
    """"lamp_1.left_terminal" -> ("lamp_1", "left_terminal"); None if it is not "<id>.<port>"."""
    if not isinstance(pin, str):
        return None
    entity_id, dot, port = pin.rpartition(".")
    return (entity_id, port) if dot and entity_id and port else None


# "direction" of an ARROW_ANNOTATION (where its arrow points) or a VECTOR_ARROW, in scene axes (x right,
# y up). Either a cardinal name, case-insensitive (the original format, drawn exactly as before):
#     "UP" | "DOWN" | "LEFT" | "RIGHT"
# or a vector [x, y] of two real numbers, of any length but not [0, 0] (the renderers normalise it and
# draw at the angle atan2(y, x)): [0.4, 0.9] is an axis tilted ~23.5° from the vertical (the Earth's),
# [1, 1] points up-right at 45°.
# A VECTOR_ARROW anchored on a curve ("anchor", see check_anchor) may also take, worked out from the
# curve by the renderers (app/curve_math.py): "TANGENT" (along it, the way t or x grows: a velocity),
# "CENTER" (towards the middle of its drawing, an orbit's centre: gravity) or "OUTWARD".
CARDINAL_DIRECTIONS = {"UP": (0.0, 1.0), "DOWN": (0.0, -1.0), "LEFT": (-1.0, 0.0), "RIGHT": (1.0, 0.0)}
ANCHORED_DIRECTIONS = ("TANGENT", "CENTER", "OUTWARD")
DIRECTED_TYPES = ("ARROW_ANNOTATION", "VECTOR_ARROW")


def direction_problem(value, anchored=False):
    """Why `value` is not a valid "direction" (see above), or None. `anchored`: the vector has an
    "anchor" on a curve, so TANGENT / CENTER / OUTWARD are allowed too."""
    if isinstance(value, str):
        if value.upper() in CARDINAL_DIRECTIONS:
            return None
        if value.upper() in ANCHORED_DIRECTIONS:
            return None if anchored else (f"direction {value!r} needs an \"anchor\" on a curve "
                                          f"(e.g. {{\"curve\": \"orbit\", \"t\": 0}})")
    elif isinstance(value, (list, tuple)):
        numbers = [v for v in value if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)]
        if len(value) == 2 and len(numbers) == 2:
            return None if any(numbers) else "direction [0, 0] has no angle"
    return (f'direction must be "UP", "DOWN", "LEFT", "RIGHT" or a vector [x, y] of two numbers '
            f"(e.g. [0.4, 0.9] for an axis tilted 23.5° from the vertical), got {value!r}")


# An axis name that carries a measure: a unit or a number in it ("PIB (milliards d'€)", "temps (s)",
# "années"), or a maths variable of its own ("x", "t"). Without one ("orbite", "hauteur"), the axes
# are a sketch: numbers along them would be made up.
UNIT_MARK = re.compile(r"[(%€$°/]|\d|\b(?:années?|ans|mois|jours?|heures?|secondes?|mètres?|km|kg|euros?|dollars?|habitants?|milliards?|millions?)\b")


def measured_axis(name):
    """Does an axis named so carry numbers? (see UNIT_MARK; an unnamed axis does, as before)"""
    name = str(name or "").strip()
    return not name or len(name) <= 2 or bool(UNIT_MARK.search(name.lower()))


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


# A VECTOR_ARROW's "symbol": the short name drawn by the arrow ("P"), its "label" ("Poids") going in
# the scene's legend: letters (Greek included), digits, "_" and "'", 1 to 3 of them.
VECTOR_SYMBOL = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ\u0370-\u03FF0-9_']{1,3}")
ANCHORED_TYPES = ("VECTOR_ARROW", "BODY", "OBJECT")
# The icon types (a SCALE, a BANK...) take one anchor only: {"body": id}, riding in a BODY or OBJECT
# (a scale in a falling elevator). Any other type has no anchor: one given is an error, never ignored.
RIDING_TYPES = tuple(t.value for t in SVG_TYPES)


def check_anchor(anchor, rides=False, curve=True):
    """Raise ValueError unless an "anchor" is
      {"curve": "<CURVE_PLOT id>", "t": <number>} (a parametric curve) or {"curve": ..., "x": <number>}
        (y = f(x)): on that point of the curve (VECTOR_ARROW, BODY; `curve`)
      {"axes": "<AXES_GRAPH or CURVE_PLOT id>", "x": <number>, "y": <number>}: on that point of the
        graph, in its own units (VECTOR_ARROW, BODY, OBJECT): the Earth at the centre of an orbit
      {"body": "<BODY or OBJECT id>"}: on that body or object, following it when it moves: a vector
        starts on it, a BODY or an OBJECT rides in it, drawn beside it (an astronaut in the ISS, a
        ball in a falling elevator) (`rides`)
    That the curve, axes or body exists, and is of the right kind, is checked with the whole scene
    (SceneVisualBrief)."""
    if rides and isinstance(anchor, dict) and set(anchor) == {"body"} and isinstance(anchor["body"], str):
        return
    if (isinstance(anchor, dict) and set(anchor) == {"axes", "x", "y"} and isinstance(anchor["axes"], str)
            and is_number(anchor["x"]) and is_number(anchor["y"])):
        return
    if not curve:
        raise ValueError(f'anchor must be {{"axes": "<AXES_GRAPH id>", "x": <number>, "y": <number>}}, or '
                         f'{{"body": "<BODY or OBJECT id>"}} to ride in it; got {anchor!r}')
    if (not isinstance(anchor, dict) or not isinstance(anchor.get("curve"), str) or set(anchor) - {"curve", "t", "x"}
            or len(set(anchor) & {"t", "x"}) != 1 or not is_number(anchor.get("t", anchor.get("x")))):
        raise ValueError('anchor must be {"curve": "<CURVE_PLOT id>", "t": <number>} for a parametric curve, '
                         'or {"curve": ..., "x": <number>} for y = f(x), or {"axes": "<AXES_GRAPH id>", "x": <number>, '
                         '"y": <number>} for a point of a graph'
                         + (', or {"body": "<BODY or OBJECT id>"} to ride on it' if rides else "") + f"; got {anchor!r}")


MAX_MOVE_SECONDS = 60.0
EASINGS = ("smooth", "fall", "linear")   # a free move's pace: eases in and out / speeds up (gravity) / even


def move_problem(action, entities):
    """Why a "move_along" or "move" action is wrong, or None. `entities` maps the scene's entity ids to
    (type, initial_state).
      {"action": "move_along", "target": "<BODY id anchored on a curve>", "to": <the t (or x) it goes
        to, along its curve>, "duration": <seconds, default 4>}: the body moves at an even pace from
        where it is (its anchor, or where its last move_along left it); "to" may go past the curve's
        t_max (another lap of an orbit).
      {"action": "move", "target": "<OBJECT or BODY id, not anchored>", "to": [x, y] (scene units,
        where its position goes), "duration": <seconds, default 2>, "easing": "smooth" | "fall" |
        "linear"}: a straight move, no graph needed (an elevator falling, a car driving); "fall"
        speeds up as a falling thing does. What rides in it goes with it."""
    kind, state = entities.get(action.get("target"), (None, {}))
    anchor = (state or {}).get("anchor") or {}
    if action.get("action") == "move":
        if kind not in (ComponentType.OBJECT, ComponentType.BODY):
            return f"move needs an OBJECT or BODY target, got {action.get('target')!r}"
        if anchor:
            return (f"move: {action['target']} is anchored ({anchor}): a body on a curve uses move_along, one that "
                    f"rides in another goes with it; drop the anchor to move it freely")
        to = action.get("to")
        if not (isinstance(to, (list, tuple)) and len(to) in (2, 3) and all(is_number(v) for v in to)):
            return f"move needs \"to\": [x, y], the scene point it goes to, got {to!r}"
        if action.get("easing", "smooth") not in EASINGS:
            return f"move easing must be one of {list(EASINGS)}, got {action.get('easing')!r}"
        default = 2
    else:
        if kind != ComponentType.BODY or "curve" not in anchor:
            return f"move_along needs a BODY target anchored on a curve, got {action.get('target')!r}"
        if not is_number(action.get("to")) or abs(action["to"]) > MAX_T_SPAN:
            return f"move_along needs \"to\": the t (or x) the body goes to on its curve, got {action.get('to')!r}"
        default = 4
    duration = action.get("duration", default)
    if not is_number(duration) or not 0 < duration <= MAX_MOVE_SECONDS:
        return f"{action.get('action')} duration must be seconds between 0 and {MAX_MOVE_SECONDS:g}, got {duration!r}"
    return None


def unit_direction(value, default="DOWN"):
    """A valid direction -> unit vector (dx, dy), scene axes. A cardinal gives its exact axis; a vector
    [x, y] gives (cos a, sin a) with a = atan2(y, x). Anything invalid gives `default`'s."""
    if direction_problem(value) is not None:
        value = default
    if isinstance(value, str):
        return CARDINAL_DIRECTIONS[value.upper()]
    angle = math.atan2(float(value[1]), float(value[0]))
    return math.cos(angle), math.sin(angle)


STATUS_MIN_CHARS = 20      # an annotation this long states a status ("Tension présente, courant nul")
TARGETED_MAX_CHARS = 40    # ... unless it names its target: then a pointer up to this length


def is_status_annotation(entity):
    """An ARROW_ANNOTATION that states the circuit's status rather than naming a part: a badge in the
    instrument column, with no arrow. Set by "kind": "status" (or "pointer") in its initial_state,
    else by its length: from STATUS_MIN_CHARS, or TARGETED_MAX_CHARS when it names a "target"
    ("Tension U (différence de potentiel)" points at its formula; a whole sentence goes to the column)."""
    if entity.get("type") != ComponentType.ARROW_ANNOTATION.value:
        return False
    state = entity.get("initial_state") or {}
    if state.get("kind") in ("status", "pointer"):
        return state["kind"] == "status"
    length = len(str(state.get("text") or ""))
    return length > TARGETED_MAX_CHARS if state.get("target") else length >= STATUS_MIN_CHARS


# Word cues: an action's "cue" is the words of the narration it happens on. Both are compared as
# lowercase words (apostrophes and punctuation split them), so "d’électrons" matches "d'électrons".
def narration_words(text):
    """[(character offset, lowercase word)] of a text."""
    return [(m.start(), m.group().lower()) for m in re.finditer(r"\w+", str(text or ""))]


def find_cue(words, cue, start=0):
    """Index in `words` (from narration_words) where the cue's words begin, searching from `start`,
    else None."""
    wanted = [w for _, w in narration_words(cue)]
    if not wanted:
        return None
    for i in range(start, len(words) - len(wanted) + 1):
        if all(words[i + k][1] == w for k, w in enumerate(wanted)):
            return i
    return None


# What a formula or a badge means, shown by its colour ("tone"): a result (green), a warning (amber),
# something wrong (red: the misconception, a contradiction), a key point (the theme's accent).
TONES = ("result", "warning", "wrong", "key")
TONED_TYPES = ("TEX_FORMULA", "ARROW_ANNOTATION")
# "emphasize": {"action": "emphasize", "target": <id>, "effect": "shake" | "pulse"}: a contradiction
# shakes (and flashes red), a result pulses; on any component, formula or badge.
EFFECTS = ("shake", "pulse")


def emphasis_problem(action, ids):
    """Why an "emphasize" action is wrong, or None. `ids`: the scene's entity ids."""
    if action.get("target") not in ids:
        return f"emphasize needs a \"target\": an entity of the scene, got {action.get('target')!r}"
    if action.get("effect") not in EFFECTS:
        return f"emphasize needs an \"effect\": one of {list(EFFECTS)}, got {action.get('effect')!r}"
    return None


def measure_problem(action, types):
    """Why a "measure" action is wrong, or None. `types` maps the scene's entity ids to their type.
    {"action": "measure", "target": <VOLTMETER_PROBES id>, "target_pin_a": "<id>.<port>" (red probe),
     "target_pin_b": "<id>.<port>" (black probe), "value": volts, "unit": "V" (optional)}; on a breadboard,
    a part's lead: "<board id>.<part id>.<lead>" (or "<board id>.<part id>", its first lead)."""
    if types.get(action.get("target")) not in INSTRUMENT_TYPES:
        return f"measure needs a VOLTMETER_PROBES target, got {action.get('target')!r}"
    pins = []
    for key in ("target_pin_a", "target_pin_b"):
        pin = split_pin(action.get(key))
        if pin is None:
            return f'measure {key} must be "<entity id>.<port>", got {action.get(key)!r}'
        entity_id, port = pin
        board = entity_id.split(".", 1)[0]
        if types.get(board) == ComponentType.BREADBOARD or (ComponentType.BREADBOARD == types.get(entity_id)):
            pins.append(pin)              # a lead on the breadboard: "<board>.<part>.<lead>" or "<board>.<part>"
            continue
        if entity_id not in types:
            return f"measure {key} refers to unknown entity {entity_id!r}"
        ports = COMPONENT_PORTS.get(ComponentType(types[entity_id]), ())
        if port not in ports:
            return f"measure {key}: {entity_id} has no port {port!r} (ports: {list(ports)})"
        pins.append(pin)
    if pins[0] == pins[1]:
        return "measure: the two probes must touch two different pins"
    value = action.get("value")
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return f"measure needs a numeric value (volts), got {value!r}"
    return None

# CURVE_PLOT draws either
#   "func": y = f(x), a maths expression of x ("np.sin(x)", "0.5 * x**2 - 1"), or
#   "x_func" and "y_func": a parametric curve (x(t), y(t)), maths expressions of t, for t from "t_min"
#   to "t_max" (numbers; default 0 and 2*pi: one full turn). A circle of radius 2: "2*np.cos(t)",
#   "2*np.sin(t)"; an orbit (ellipse): "3*np.cos(t)", "2*np.sin(t)". Circles, orbits, ellipses,
#   spirals: what y = f(x) cannot draw. Never both forms on one curve.
# The expressions are checked here because the renderers evaluate them. Only the variable (x or t),
# numbers, pi, e, + - * / ** % and these numpy functions are allowed: no names, attributes or calls
# beyond them, so an LLM-written string can never run arbitrary code.
SAFE_MATH_FUNCTIONS = ("sin", "cos", "tan", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "exp", "log",
                       "log10", "log2", "sqrt", "abs", "floor", "ceil", "sign", "maximum", "minimum")
_SAFE_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Name, ast.Load, ast.Call, ast.Attribute,
               ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd)


def check_function_expression(text, variable="x", field="func"):
    """Raise ValueError unless `text` is a safe expression of `variable`, e.g. "np.sin(x)", "0.5 * x**2 - 1"
    (or "np.cos(t)" for a parametric curve's x_func / y_func)."""
    if not isinstance(text, str) or not text.strip() or len(text) > 200:
        raise ValueError(f"{field} must be a short maths expression of {variable}")
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"{field} is not a valid expression: {exc.msg}") from exc
    for node in ast.walk(tree):
        if not isinstance(node, _SAFE_NODES):
            raise ValueError(f"{field} may not contain {type(node).__name__}")
        if isinstance(node, ast.Constant) and not isinstance(node.value, (int, float)):
            raise ValueError(f"{field} may only contain numbers")
        if isinstance(node, ast.Name) and node.id not in (variable, "np", "pi", "e") + SAFE_MATH_FUNCTIONS:
            raise ValueError(f"{field} may not use {node.id!r} (only {variable}, pi, e and "
                             f"np.{', np.'.join(SAFE_MATH_FUNCTIONS[:4])}...)")
        if isinstance(node, ast.Attribute) and not (isinstance(node.value, ast.Name) and node.value.id == "np"
                                                    and node.attr in SAFE_MATH_FUNCTIONS + ("pi", "e")):
            raise ValueError(f"{field} may not use .{node.attr}")
        if isinstance(node, ast.Call) and node.keywords:
            raise ValueError(f"{field} calls take no keyword arguments")


DEFAULT_T_RANGE = (0.0, 2 * math.pi)
MAX_T_SPAN = 1000.0


def is_parametric(state):
    """Does a CURVE_PLOT's initial_state describe a parametric curve (x_func / y_func)?"""
    return "x_func" in (state or {}) or "y_func" in (state or {})


def parameter_range(state):
    """A parametric curve's (t_min, t_max): the brief's numbers, else DEFAULT_T_RANGE."""
    low, high = (state or {}).get("t_min", DEFAULT_T_RANGE[0]), (state or {}).get("t_max", DEFAULT_T_RANGE[1])
    return float(low), float(high)


def check_curve(state):
    """Raise ValueError unless a CURVE_PLOT's initial_state has a safe "func" of x, or a safe "x_func"
    and "y_func" of t with numbers t_min < t_max (see above)."""
    if not is_parametric(state):
        check_function_expression(state.get("func"))
        return
    if "func" in state:
        raise ValueError('CURVE_PLOT has "func" or "x_func" + "y_func", not both')
    for field in ("x_func", "y_func"):
        if field not in state:
            raise ValueError(f'a parametric CURVE_PLOT needs both "x_func" and "y_func" (expressions of t); {field} is missing')
        check_function_expression(state[field], "t", field)
    for field in ("t_min", "t_max"):
        value = state.get(field)
        if field in state and (not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value)):
            raise ValueError(f"{field} must be a number, got {value!r}")
    low, high = parameter_range(state)
    if not low < high <= low + MAX_T_SPAN:
        raise ValueError(f"t_min must be below t_max (at most {MAX_T_SPAN:g} apart), got {low} and {high}")


class Layer(str, Enum):
    """Drawing order, back to front."""
    BACKGROUND = "BACKGROUND"
    CIRCUIT = "CIRCUIT"
    FLOW = "FLOW"
    OVERLAY = "OVERLAY"
    HUD = "HUD"


class StrictModel(BaseModel):
    # Unknown fields are an error, so a hallucinated field fails validation instead of being ignored.
    model_config = ConfigDict(extra="forbid")


class ConnectionSpec(StrictModel):
    """A wire from one component's port to another's, by logical port name."""
    source_id: str
    source_port: str = Field(description='e.g. "positive", "out"')
    target_id: str
    target_port: str = Field(description='e.g. "negative", "in"')
    dashed: bool = Field(default=False, description="an optional link (e.g. earth to chassis): drawn dashed")


class TextOverlay(StrictModel):
    title: str | None = None
    subtitle: str | None = None
    clear_previous: bool = True
    duration: float | None = Field(default=None, gt=0, description="Seconds on screen; None = until replaced")


class VisualEntity(StrictModel):
    id: str
    type: ComponentType
    layer: Layer = Layer.CIRCUIT
    position: tuple[float, float, float] | str = Field(
        description='Scene coordinates (x, y, z), x right and y up, or a semantic placement like "LEFT"')
    initial_state: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def concept_data_is_valid(self):
        """CURVE_PLOT needs a safe "func" (or "x_func" + "y_func"); TEX_FORMULA needs a "latex" string; an arrow's "direction",
        when given, is a cardinal or a vector [x, y] (see CARDINAL_DIRECTIONS)."""
        anchor = self.initial_state.get("anchor")
        if anchor is not None and self.type.value in RIDING_TYPES:
            if not (isinstance(anchor, dict) and set(anchor) == {"body"} and isinstance(anchor["body"], str)):
                raise ValueError(f'{self.id}: a {self.type.value} takes only "anchor": {{"body": "<BODY or OBJECT id>"}} '
                                 f'(it rides in it); got {anchor!r}')
        elif anchor is not None and self.type.value not in ANCHORED_TYPES:
            raise ValueError(f"{self.id}: a {self.type.value} takes no \"anchor\" (only VECTOR_ARROW, BODY, OBJECT, "
                             f"and the icon types riding in a body); drop it")
        elif anchor is not None:
            check_anchor(anchor, rides=True, curve=self.type != ComponentType.OBJECT)
        anchored = isinstance(anchor, dict) and ("curve" in anchor or "body" in anchor)   # TANGENT / CENTER need one
        if self.type.value in DIRECTED_TYPES and "direction" in self.initial_state:
            problem = direction_problem(self.initial_state["direction"], anchored)
            if problem:
                raise ValueError(f"{self.id}: {problem}")
        if self.type == ComponentType.VECTOR_ARROW and "symbol" in self.initial_state:
            symbol = self.initial_state["symbol"]
            if not isinstance(symbol, str) or not VECTOR_SYMBOL.fullmatch(symbol):
                raise ValueError(f'{self.id}: "symbol" is the short name drawn by the arrow (1 to 3 letters or digits, '
                                 f'e.g. "P", "R", "g", "v", "F_1"); its "label" goes in the legend; got {symbol!r}')
        if "tone" in self.initial_state and (self.type.value not in TONED_TYPES or self.initial_state["tone"] not in TONES):
            raise ValueError(f'{self.id}: "tone" is for a TEX_FORMULA or an ARROW_ANNOTATION, one of {list(TONES)}; '
                             f'got {self.initial_state["tone"]!r} on a {self.type.value}')
        if self.type == ComponentType.CURVE_PLOT:
            check_curve(self.initial_state)
        if "illustration" in self.initial_state:
            if self.type != ComponentType.OBJECT:
                raise ValueError(f'{self.id}: only an OBJECT takes an "illustration" (a picture of a concrete thing), '
                                 f'not a {self.type.value}; drop it')
            problem = illustration_problem(self.initial_state["illustration"])
            if problem:
                raise ValueError(f"{self.id}: {problem}")
        if self.type == ComponentType.OBJECT and self.initial_state.get("icon", DEFAULT_OBJECT_ICON) not in OBJECT_ICON_NAMES:
            raise ValueError(f"{self.id}: OBJECT icon must be one of {list(OBJECT_ICON_NAMES)}, "
                             f"got {self.initial_state.get('icon')!r}")
        if self.type == ComponentType.SEESAW and seesaw_problem(self.initial_state):
            raise ValueError(f"{self.id}: {seesaw_problem(self.initial_state)}")
        if self.type == ComponentType.VECTOR_ARROW and "value" in self.initial_state and (
                not is_number(self.initial_state["value"]) or self.initial_state["value"] == 0):
            raise ValueError(f'{self.id}: a vector\'s "value" is its magnitude, a number other than 0 (588 for 588 N); '
                             f'got {self.initial_state["value"]!r}')
        if self.type == ComponentType.LANES and lanes_problem(self.initial_state):
            raise ValueError(f"{self.id}: {lanes_problem(self.initial_state)}")
        if self.type == ComponentType.SPEED_RACE and race_problem(self.initial_state):
            raise ValueError(f"{self.id}: {race_problem(self.initial_state)}")
        if self.type == ComponentType.LOGIC_CIRCUIT and logic_problem(self.initial_state):
            raise ValueError(f"{self.id}: {logic_problem(self.initial_state)}")
        if self.type == ComponentType.BREADBOARD and breadboard_problem(self.initial_state):
            raise ValueError(f"{self.id}: {breadboard_problem(self.initial_state)}")
        if self.type == ComponentType.MICROCONTROLLER and mcu_problem(self.initial_state):
            raise ValueError(f"{self.id}: {mcu_problem(self.initial_state)}")
        if self.type.value in PHYS_PIECES and phys_piece_problem(self.type.value, self.initial_state):
            raise ValueError(f"{self.id}: {phys_piece_problem(self.type.value, self.initial_state)}")
        if self.type.value in SIMPLE_PIECES and simple_piece_problem(self.type.value, self.initial_state):
            raise ValueError(f"{self.id}: {simple_piece_problem(self.type.value, self.initial_state)}")
        for kind, check in ((ComponentType.TABLE, table_problem), (ComponentType.CHAIN, chain_problem)):
            if self.type == kind and check(self.initial_state):
                raise ValueError(f"{self.id}: {check(self.initial_state)}")
        if self.type == ComponentType.WAVE and wave_problem(self.initial_state):
            raise ValueError(f"{self.id}: {wave_problem(self.initial_state)}")
        if self.type == ComponentType.TUNNEL and tunnel_problem(self.initial_state):
            raise ValueError(f"{self.id}: {tunnel_problem(self.initial_state)}")
        if self.type == ComponentType.FPGA_GRID and fpga_problem(self.initial_state):
            raise ValueError(f"{self.id}: {fpga_problem(self.initial_state)}")
        if self.type == ComponentType.POPULATION and population_problem(self.initial_state):
            raise ValueError(f"{self.id}: {population_problem(self.initial_state)}")
        if self.type in (ComponentType.NE555,):
            from app import signals
            if signals.ne555_problem(self.initial_state):
                raise ValueError(f"{self.id}: {signals.ne555_problem(self.initial_state)}")
        if self.type == ComponentType.TEX_FORMULA:
            latex = self.initial_state.get("latex")
            if not isinstance(latex, str) or not latex.strip() or len(latex) > 200:
                raise ValueError("TEX_FORMULA needs initial_state.latex: a short LaTeX string")
        return self


class SceneVisualBrief(StrictModel):
    scene_id: str
    text_overlay: TextOverlay | None
    entities: list[VisualEntity]
    connections: list[ConnectionSpec]
    actions: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def ohmmeter_is_the_multimeter(cls, data):
        return ohmmeter_alias(data)

    @model_validator(mode="after")
    def references_are_valid(self):
        """Entity ids are unique, every connection joins two entities of this scene, an anchored vector
        or body sits on a CURVE_PLOT of this scene, with "t" (within t_min..t_max) on a parametric
        curve, "x" on y = f(x), a point anchor names an AXES_GRAPH (or CURVE_PLOT) of this scene, a vector
        riding on a body names a BODY or an OBJECT (a BODY on a curve for TANGENT / CENTER / OUTWARD), and
        a BODY or OBJECT riding in another one names one that rides in nothing."""
        ids = [entity.id for entity in self.entities]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"duplicate entity ids: {duplicates}")
        by_id = {entity.id: entity for entity in self.entities}
        for entity in self.entities:
            anchor = entity.initial_state.get("anchor") if entity.type.value in ANCHORED_TYPES + RIDING_TYPES else None
            if anchor is None:
                continue
            if "axes" in anchor:
                axes = by_id.get(anchor["axes"])
                if axes is None or axes.type not in (ComponentType.AXES_GRAPH, ComponentType.CURVE_PLOT):
                    raise ValueError(f"{entity.id}: anchor axes {anchor['axes']!r} is not an AXES_GRAPH (or a CURVE_PLOT) of this scene")
                continue
            if "body" in anchor:
                body = by_id.get(anchor["body"])
                if body is None or body.type not in (ComponentType.BODY, ComponentType.OBJECT) or body.id == entity.id:
                    raise ValueError(f"{entity.id}: anchor body {anchor['body']!r} is not a BODY or an OBJECT of this scene")
                if entity.type != ComponentType.VECTOR_ARROW and "body" in ((body.initial_state.get("anchor") or {})
                                                                            if isinstance(body.initial_state.get("anchor"), dict) else {}):
                    raise ValueError(f"{entity.id}: {body.id} rides in another one already: ride in that one "
                                     f"({body.initial_state['anchor']['body']!r})")
                host_anchor = body.initial_state.get("anchor") if isinstance(body.initial_state.get("anchor"), dict) else {}
                if entity.type == ComponentType.VECTOR_ARROW and "body" in host_anchor:   # on a passenger: its host's curve
                    host = by_id.get(host_anchor["body"])
                    host_anchor = (host.initial_state.get("anchor") or {}) if host and host.type == ComponentType.BODY else {}
                    on_curve = isinstance(host_anchor, dict) and "curve" in host_anchor
                else:
                    on_curve = body.type == ComponentType.BODY and "curve" in host_anchor
                direction = entity.initial_state.get("direction")
                if not on_curve and isinstance(direction, str) and direction.upper() in ANCHORED_DIRECTIONS:
                    raise ValueError(f"{entity.id}: direction {direction!r} needs a body anchored on a curve (or riding "
                                     f"in one); {body.id} is not: give a cardinal or [dx, dy]")
                continue
            curve = by_id.get(anchor["curve"])
            if curve is None or curve.type != ComponentType.CURVE_PLOT:
                raise ValueError(f"{entity.id}: anchor curve {anchor['curve']!r} is not a CURVE_PLOT of this scene")
            if is_parametric(curve.initial_state):
                low, high = parameter_range(curve.initial_state)
                if "t" not in anchor or not low <= anchor["t"] <= high:
                    raise ValueError(f"{entity.id}: {curve.id} is parametric: the anchor needs \"t\" between {low:g} and {high:g}")
            elif "x" not in anchor:
                raise ValueError(f"{entity.id}: {curve.id} is y = f(x): the anchor needs \"x\", not \"t\"")
        generators = [e.id for e in self.entities if e.type == ComponentType.FUNCTION_GENERATOR]
        for scope in [e for e in self.entities if e.type in (ComponentType.OSCILLOSCOPE, ComponentType.SPECTRUM)]:
            from app import signals
            check = signals.scope_problem if scope.type == ComponentType.OSCILLOSCOPE else signals.spectrum_problem
            problem = check(scope.initial_state, generators)
            if problem:
                raise ValueError(f"{scope.id}: {problem}")
        for connection in self.connections:
            for end in (connection.source_id, connection.target_id):
                if end not in ids:
                    raise ValueError(f"connection refers to unknown entity {end!r}")
        return self
