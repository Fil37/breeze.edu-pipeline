"""
INPUT:  app/instance/{channel_id}/script.json + storyboard.json (from agent004) + research.json
        + routes (the channel's domain) + settings.qa_strict_mode
OUTPUT: app/instance/{channel_id}/qa.json = {verdict: "pass"|"reject", status: "healthy"|"warning"|"not_healthy",
        scores:{accuracy, simplicity, clarity}, rejection_notes, reject_to: "agent003"|"agent004"|null,
        issues: [{scene_id, text, kind, severity: "blocking"|"corrected"|"informative", fixed_by}],
        blocking_count, corrected_count, informative_count, corrections: [...], unsupported: [...]}
        (verdict vs status: see score_status(); severity, in observation mode: see issue_severities())
        + app/instance/{channel_id}/storyboard.json, auto-corrected in place.
NOTES:  Pedagogical and scientific QA judge, in two layers, applied in this order:
          1. LLM review against the channel domain's rules (electronics, physics, maths, economics):
             scores, plus corrections as small patches (overlay text, labels, arrow directions,
             states, actions). Each patch is validated; one that would break the brief is dropped.
             What the visual vocabulary cannot show at all (no light cone or bar chart type yet)
             is listed in "unsupported" instead of being faked.
          2. Deterministic circuit fixes, in code: ammeters in series, every flow on a closed loop
             (missing wires added between consecutive components of its path), no dead-end wire,
             switches closed before current crosses them, current stopped when a switch opens,
             a lamp lit only while current flows through it.
          3. Spatial arbiter (app/layout_solver.py, solve_layout): zones, orphan arrows, formula
             bands, title zone and box collisions, on boxes estimated in 1920 x 1080 pixels. What
             it cannot resolve is listed in qa.json under "layout_conflicts".
          4. Visual gate (skill visual_gate, once approved; 2026-12-07, the user after the transistor video of 2026-12-05: overlaps, a circuit across
             both panels of a comparison, empty screens, meters contradicting the voice): a comparison or focus page
             that does not fit its template (agent004's empty_panels, a fact of the storyboard) is a BLOCKING issue
             (kind "layout"): in strict mode the storyboard goes back to agent004 with it. What is only ESTIMATED here
             is never blocking: the solver's "layout_conflicts" (boxes guessed from sizes) and the time with nothing
             new on screen (no voice yet: times guessed from the letters). The runs of 2026-12-07 (microprocessors,
             Riemann) were rejected 3 times on such guesses, which agent004's measure of the real page contradicted,
             and nothing was rendered. Both are judged after the render, on the real page and the real voice
             (agent000's render gate, quality.render_problems).
             Two more circuit rules: a transistor conducts exactly while its collector current flows (its mode
             set with that current, never before), and a voltmeter's measure starts MEASURE_LEAD_SEC before the
             words it goes with, so its screen shows the value when the voice says it.
        The corrected storyboard is re-validated against the schema before it is saved.
        The ONLY agent that may return "revision_needed": scores are /10; with qa_strict_mode all
        three must be >= 7 to pass (without it the verdict is always "pass"). Visual problems are
        corrected here; a reject goes to agent003 only when the LLM says the script itself is
        wrong, otherwise to agent004 (the visuals are redone, the script is kept).
HEALTH: not_healthy if any score is exactly 7 (or below 7 when strict mode is off), something in
        the narration cannot be shown with the current components ("unsupported"), or the layout
        still has conflicts ("layout_conflicts");
        critical if an input is missing, the storyboard is invalid, or llm_call fails.
        "Reject after max_revisions" is turned into critical by the orchestrator.
"""

import copy
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # standalone runs

from pydantic import ValidationError

from app.agent import (channel_dir, finish, find_route, llm_call, load_json, ask_json, run_standalone, save_json,
                       skill_active)
from app.pieces.show import drawn_channel
from app import provenance, series
from app.layout_solver import solve_layout
from app.models.visual_brief_schema import (COMPONENT_PORTS, ComponentType, SceneVisualBrief, direction_problem, measure_problem,
                                        emphasis_problem, move_problem)

AGENT = "agent005"
# What this agent can do (the studio kit's skills, registered by agent000 at start: "proposed" until the
# user approves their activation on the standup).
SKILLS = [
    {"skill_id": "education_qa", "version": "1.0", "objective": "Review accuracy, simplicity and clarity of the video",
     "summary": "Pass, or reject to agent003/agent004 with blocking issues; domain rules per channel."},
    {"skill_id": "visual_gate", "version": "1.3",
     "objective": "Send back to agent004 a storyboard, or a rendered video, that still shows visual defects",
     "summary": "Blocking issues (kind layout): before the render, a comparison or focus page that does not fit (a "
                "circuit across both panels) and a box naming a kind of content instead of a real one (« Code source "
                "lisible »); after the render (agent000), what agent010 measured on the real page "
                "(overlaps, frame edges) and a scene with nothing new for more than 8 s on the real voice. Estimates "
                "never block. Still there after max_revisions: nothing delivered. Setting visual_gate. Seen in qa.json "
                "issues and the run's revisions.; on a drawn channel (theme chalk), a scene of cards, icons and formulas only (a slide)"},
]
PASS_SCORE = 7             # a score at this level passes, with a warning; below it fails
SWITCH_LEAD_SEC = 0.6      # an inserted "close the switch" comes this long before the flow
LAMP_DELAY_SEC = 0.5       # a lamp lights up this long after current starts through it
MEASURE_LEAD_SEC = 1.6     # agent010's probes reach their pins and the screen rolls to the value in about this long
CONDUCTING = ("saturated", "active")
VISUAL_GATE_SKILL = "visual_gate"

# Domain rules from the brief; the channel's domain picks which ones the LLM applies.
DOMAIN_RULES = {
    "electronics": """ELECTRONICS:
- A steady current flows only around a complete closed circuit; never across an open switch (a capacitor being charged or
  discharged, or fed with an alternating voltage, does pass a current in its branch).
- An ammeter is always in series (in the loop); a voltmeter is in parallel, across two terminals.
- Never a single wire left floating (a component connected by only one of its two ports).
- Measured values are read on instruments (AMMETER for a current, VOLTMETER_PROBES with a "measure"
  across two pins for a voltage). A worked-out piece (LED_RESISTOR, LAMPS, VOLTAGE_DIVIDER...) writes its own values: right.
- Probe polarity: target_pin_a is the red probe (V+), target_pin_b the black one (COM, reference);
  the reading is V(a) - V(b), so it is negative when the red probe is on the lower potential.
- Ground symbols: CHASSIS_MASS is the circuit's ground / 0 V reference, EARTH_GROUND the protective
  earth; an optional link between them is a dashed connection. No water metaphors in a circuit.""",
    "physics": """PHYSICS (mechanics and fluids):
- Force vectors point the way the force acts: weight points DOWN near the ground, towards the planet's centre in an orbit. The
  net force goes with the ACCELERATION, not with the velocity: opposite to it when a car brakes or a ball goes up.
- In a drawn pipe circuit, the fluid flows only through an open valve and connected pipes.""",
    "math": """MATHEMATICS:
- A plotted function must match its formula (linear = straight line, quadratic = parabola,
  a growing exponential e^x = ever steeper, a decay e^-x flattening towards 0).
- Coordinate frames have a clear origin and correctly oriented axes (x to the right, y up).""",
    "economics": """ECONOMICS:
- Supply curves slope upward; demand curves slope downward.
- On a free market, the equilibrium price rises when demand shifts right or supply shifts left (a tax, a legal minimum price or
  a producer's own decision are other causes).
- A balance scale tilts toward the side that is heavier: the greater quantity is the lower pan.""",
}
DOMAIN_RULES["language"] = """GERMAN FOR FRENCH SPEAKERS (B1/B2):
- Every German example is correct German (spelling, capital nouns, endings, case after the preposition)
  and its French meaning is faithful.
- Word order: in a main clause that states something the conjugated verb is in second position (first in a yes/no question and an order); after a subordinating
  conjunction (weil, dass, wenn, ob, als, obwohl...) it goes to the very end of the clause, with a comma
  before the conjunction; in that subordinate clause, with a modal or a compound tense, the conjugated verb is last, after the
  infinitive / participle (but before a double infinitive: « weil er nicht hat kommen können »); after "denn", "und", "aber", "oder" the order does not change.
- A German sentence on screen is a SENTENCE piece whose words, roles and orders match the narration
  (the verb tile is the conjugated verb); never a formula or a chain of boxes for a sentence.
- A SENTENCE shows the rule HAPPENING: its first "order" is the sentence BEFORE the change (the main
  clause alone, the subordinate clause without its verb yet, the wrong order of a French speaker) and a
  set_state {"order": [...]} makes it right. That first order is NOT an error: never "correct" it into
  the final sentence (the German run of 2026-11-16: three scenes lost their move that way); only the
  LAST order of each SENTENCE must be correct German. Capitals are set by the program from the place
  (a word moved to the front gets one): never report them.
- A sentence shown as THE ERROR (verdict "wrong", "Erreur fréquente") is really wrong German, never a
  correct sentence with another meaning (the German run 5 of 2026-11-20: « Ich gehe im Park », correct for
  "je me promène dans le parc", shown as the error): report it as blocking, with a truly wrong one."""
DOMAIN_GROUPS = {"electronics": ["electronics"], "physics_math": ["physics", "math"], "math": ["math"],
                 "economics": ["economics"], "language": ["language"]}

ACTIONS = ("spawn", "set_state", "start_flow", "stop_flow", "fade_out", "set_value", "measure", "move_along", "move", "zoom_in", "zoom_out", "connect",
           "emphasize")
STATE_KEYS = ("on", "closed", "active", "reading", "spinning", "highlighted", "dimmed", "level", "floating", "go",
              "show", "focus", "points", "forces", "relative", "stretch", "spin", "sun", "mode", "configure",
              "run", "ready", "ratio", "reconfigure", "bounce", "tunnel", "zoom", "wire", "high", "hot", "step", "mark", "energy", "parts", "fill", "row", "column", "total", "sum", "level", "path", "best", "nash", "output", "cc", "voltage", "axes", "project", "move", "strobe", "vectors", "graphs", "balance", "graph", "period", "force", "speed", "areas", "ratio", "count", "details", "order", "translation", "erupt")
INITIAL_STATE_KEYS = STATE_KEYS + ("view", "flows", "labels", "part", "cards", "links", "highlight", "title", "words", "verdict", "label", "text", "direction", "max", "func", "latex", "axes", "x_range",
                                   "y_range", "x_label", "y_label", "length", "size", "target", "kind",
                                   "x_func", "y_func", "t_min", "t_max", "anchor", "icon", "symbol", "tone", "value", "unit",
                                   "distance", "distance_unit", "runners", "total", "per", "groups", "rest", "inputs", "gates",
                                   "outputs", "values", "cols", "rows", "design", "design2", "particle", "barrier", "zoom", "instructions", "parts", "nets", "mode", "loops", "columns", "steps", "loop", "events", "parts", "slices", "from", "to", "root", "branches", "a", "b", "both",
                                   "players", "strategies", "payoffs", "bars", "line", "notes", "current_limit", "body", "mass", "incline", "forces", "v0", "a", "g", "m1", "v1", "m2", "v2", "type", "k", "m", "damping", "x0", "L", "theta0", "e", "central")
VOCABULARY = "\n".join(f"  * {t.value}: ports {list(p) if p else 'none'}" for t, p in COMPONENT_PORTS.items())

PROMPT = """ROLE: You are the lead pedagogical QA judge of an educational animation studio. You review a
French video plan for scientific and pedagogical errors, score it, and correct the storyboard.

DOMAIN RULES TO ENFORCE:
{rules}

RESEARCH (the facts the video must respect): {research}
SCRIPT (narration, one entry per scene): {script}
PLAN (shown on screen after the hook: what each later scene was announced to show): {plan}
STORYBOARD (one visual brief per scene, drawn by a deterministic renderer): {storyboard}
("footage_behind" on a scene: a real film clip of these words plays full-frame behind it, darkened;
the drawing over it is kept short on purpose. "opening_film": the film plays ALONE while these first words are said, the drawing
comes after them: these words are not judged on the drawing. Neither is part of the brief: never patch them.)

THE RENDERER CAN ONLY DRAW THESE COMPONENT TYPES:
{vocabulary}
ARROW_ANNOTATION.initial_state: "direction" (where it points: UP, DOWN, LEFT, RIGHT, or [dx, dy] when tilted,
e.g. [0.4, 0.9] for an axis 23.5° from the vertical) and "text".
States: LAMP {{"on": bool}}, SWITCH {{"closed": bool}}, BATTERY {{"active": bool}}, AMMETER
{{"reading": amps}}, PEDAL_CRANK / SPROCKET {{"spinning": bool}}, icon types (WATER_TANK, COINS...)
{{"active": bool}}; any component {{"highlighted": bool}}.
CURVE_PLOT.initial_state.func is a Python expression of x (np.sin(x), 0.5 * x**2...), or, for a closed curve
(circle, orbit, ellipse), x_func and y_func are expressions of t, with t_min / t_max (default 0 and 2*pi):
a circle is x_func "2*np.cos(t)", y_func "2*np.sin(t)". So a circle or an orbit IS representable: a sine
standing for one is an error to fix, not a renderer limit. A VECTOR_ARROW can start ON a curve:
initial_state.anchor {{"curve": "<CURVE_PLOT id>", "t": <t>}} (or "x" for y = f(x)), with direction
"TANGENT" (velocity), "CENTER" (gravity towards an orbit's centre) or "OUTWARD": a velocity or a force
floating off its orbit is fixed by a set_initial_state patch on "anchor" (then "direction"), not a
renderer limit. A BODY (a disc: satellite, planet, ball) anchored on a curve travels along it with the
action {{"action": "move_along", "target": <BODY id>, "to": <t or x>, "duration": <s>}}, and a vector
with anchor {{"body": <BODY id>}} rides on it: a moving satellite IS representable. A thing moving in a
straight line (an elevator falling, a car) needs no graph: {{"action": "move", "target": <OBJECT or BODY id,
not anchored>, "to": [x, y] (scene point), "duration": <s>, "easing": "fall" (speeds up) | "smooth" |
"linear"}}. A BODY or OBJECT with anchor {{"body": <id>}} rides in that one (drawn beside it, goes with it):
two bodies at one point (the ISS and its astronaut stacked) are fixed by a patch giving the second that
anchor, then removing its own moves. A force or a velocity of a drawn OBJECT or BODY drawn as a free arrow
(starting on nothing, or on a formula) is fixed by a set_initial_state patch giving the vector "anchor"
{{"body": "<that thing's id>"}}. A TEX_FORMULA or ARROW_ANNOTATION may have initial_state "tone": "result" (green),
"warning" (amber), "wrong" (red: a misconception, a contradiction) or "key"; a formula stating the false idea
coloured as a result is an error to fix by patch. {{"action": "emphasize", "target": <id>, "effect": "shake" |
"pulse"}} shakes a contradiction, makes a result pulse. An OBJECT draws any
concrete thing from a list of icons ("icon": elevator, rocket, satellite, person-standing, user, sun, moon,
earth, house, building, tree-pine, car...): an elevator drawn as a CART (a shopping cart) is an error to
fix (an OBJECT "elevator"), not a renderer limit. An OBJECT, BODY or VECTOR_ARROW can sit on a point of a
graph: initial_state.anchor {{"axes": "<AXES_GRAPH id>", "x": 0, "y": 0}} (graph units). A planet beside
its orbit instead of at its centre is fixed by a set_initial_state patch giving the planet that anchor
(the orbit's centre), never by moving the orbit to where the planet seems to be. VECTOR_ARROW.initial_state
.direction is UP/DOWN/LEFT/RIGHT or [dx, dy]; TEX_FORMULA.initial_state.latex is the formula.
VOLTMETER_PROBES reads a voltage: {{"action": "measure", "target": "<its id>", "target_pin_a": "<id>.<port>" (red
probe), "target_pin_b": "<id>.<port>" (black probe), "value": volts, "unit": "V"}}.

TASK:
1. Score from 0 to 10: accuracy (claims match the research and the domain rules; every real-world figure
   said or shown is in the research's "facts" (or, for a story, its "timeline": dates, people, events) or in its "computed" (worked out by a program: these results are exact, what is said and shown
   must match them), an example respects them: a figure out of nowhere, or an
   example that contradicts them (a fortune under the tax's threshold), scores accuracy 5 at most and
   rejects to agent003; the numbers an example CHOOSES (« écrivons 5 », a 220 Ω resistor) need no source, but what is worked
   out from them must be right; a computed result shown without the formula and values that give it ("-4 V"
   alone instead of "V_s = -R_2/R_1 × V_e = -2 × 2 = -4 V") lowers clarity and is fixed by a
   set_initial_state patch on its latex / text), simplicity
   (a story's dates are drawn over every scene by the program itself: a storyboard without any timeline is right, never ask
   for one; PRIME_SIEVE, PRIME_STAIRS, ZETA_LINE and CONVERGENCE "series" work out their own figures, exact)
   (the audience can follow), clarity (each visual supports its narration).
2. Correct the storyboard with patches, ONLY of these kinds (scene_id as in the storyboard):
   {{"op": "set_overlay", "scene_id": "1", "title": "...", "subtitle": "..."}}
   {{"op": "set_initial_state", "scene_id": "1", "entity_id": "arrow_1", "key": "direction", "value": "DOWN"}}
   {{"op": "add_action", "scene_id": "1", "action": {{"at": 3.0, "action": "set_state", "target": "lamp_1", "state": {{"on": true}}}}}}
   {{"op": "remove_action", "scene_id": "1", "index": 4}}  (the index in "actions" as given above, whatever your other patches)
   Keys allowed in set_initial_state: {initial_keys}. Actions: {actions}. "value": null removes the key.
   Consecutive set_initial_state patches on one scene are applied together and checked once: to turn
   a y = f(x) curve into a closed one, send "func": null, "x_func", "y_func", "t_min", "t_max" and, in
   the same row, the anchor of a body on it ({{"curve": ..., "t": ...}} instead of "x").
   Text you write (title, subtitle, label, text) is in PERFECT FRENCH.
3. List in "unsupported" what the narration needs but these component types cannot show
   (only what really has no type above and no other way to be shown). Do not fake it with other components.
4. Check the whole video too: the same example keeps the same values from scene to scene (a "Pile 6 V"
   that becomes "9 V" without the narration saying so is a factual issue: fix the label by patch, or the
   script if the narration changes it); and the last scene closes the video (answers the hook's
   question, sums up the idea, ends on a closing sentence). A video ending on a question, on a new
   example left unexplained or mid-thought is unfinished: set reject_to "agent003". Each scene shows
   what the PLAN announced for it: a part announced ("Le ressort bandé transfère son énergie") that its
   scene never draws (no spring, another topic under its title) is a factual issue: fix the title or a
   label by patch when that is enough, else set reject_to "agent004". A technical word
   ("bourrelet", "scripturale", "référentiel") the narration uses without explaining it in plain words
   the first time is a factual issue for agent003 (set reject_to "agent003"); a title using one before
   the narration explains it is fixed by a set_overlay patch.
5. If the SCRIPT itself is wrong, set reject_to "agent003"; if the visuals are wrong in a way
   patches cannot fix, set reject_to "agent004"; otherwise null. Whatever makes you set reject_to is ALSO an entry of "issues",
   "factual", with "patches": []: without it nothing is sent back.

Answer with JSON only:
{{"scores": {{"accuracy": 8, "simplicity": 8, "clarity": 8}},
  "issues": [{{"scene_id": "1", "text": "...", "kind": "factual", "patches": [0]}}], "patches": [],
  "unsupported": [], "rejection_notes": "...", "reject_to": null}}
Each issue: "kind" is "factual" (a scientific error, or narration and picture that disagree) or "style"
(a clarification or a suggestion, not an error); "patches" lists the indexes (from 0) in "patches" of
the patches that correct it ([] if none does)."""


# A demonstration channel (DEMO_FIRST, 2026-12-22). Rule 4 sent back every word without a definition: the processor video
# answered with four « X, c'est ... » in one scene. The muted test comes from an external audit the user gave.
DEMO_CHECK = """
6. THIS CHANNEL DEMONSTRATES: it shows one real example happening instead of defining words. This changes rule 4: a technical
   word is explained when the picture shows it as it is named; never ask for a definition ("X, c'est ...").
   THE MUTED TEST, for each scene: with the voice off, does the picture alone show part of the scene's "idea" (a change, a
   comparison, a measure, its "result" on screen at the end)? The worked-out pieces play their steps by themselves
   and pass; the values they work out or carry are exact or usual teaching values (5 V logic, an LED's 30 mA limit, an Arduino's
   machine code). Check that the voice says the same values, and that a sum, a count or a general sentence is true (4 cases write 0 to
   15, not « n'importe quel nombre »).
   What the pieces draw: {drawn}
   A scene of the storyboard given as "what appears" is read by the program on the drawing itself: this, "[written on screen: ...]" included, is exactly what the
   viewer sees, in this order, its figures worked out exactly; the notes above only say how the piece works in general. Never report that the piece does not draw it, nor
   its rounding (1,27 written 1,3), nor another example than the research's when its figures are right. What it says and the voice contradicts (10 kg said, 10 tonnes shown) is an issue.
   A scale or a list drawn only as far as the example reaches is right (« à partir de 29 580 € » without the next bracket): never an issue.
   BIT_VALUES with "worths" in its state: step 1 the empty cases, then one step for each case's worth WRITTEN over it as the voice says it
   (nothing lights), then the cases that light, last the total. The program places its steps on the voice: never patch nor report them.
   An action you add to a piece has its "cue", the words of the voice it starts on.
   The voice must describe what its piece draws: a thing it never shows is « mauvais visuel : ». The small drawings of a SUMMARY_FLOW are
   symbols of steps already shown, but what they write must be true for the example (0101 then 5; « 0 1 » then 5 is wrong: blocking). A scene of words, icons or a drawing where nothing changes fails: report it as "factual", its text starting with
   "sans la voix :", and set reject_to "agent004" (or "agent003" when its "show" itself cannot prove the idea).
   Exception: a scene that only shows a real thing (PHOTO, drawn as an OBJECT with an "illustration"; PART_3D; REAL_PART) is there to show what it
   looks like: it passes when it is the right thing and the next scene explains it. A TIMELINE, the one formula scene and the closing
   SUMMARY_FLOW pass too: they date, state or recall what the other scenes show.
   A formula is not asked beside a worked-out piece, and rule 1's « formula and values » does not apply to one.
   THE RIGHT PICTURE: each "show" says its "need" (what the viewer asks himself here) and "why". A picture that shows another thing than the
   one the voice speaks of, or that cannot answer that need, is "factual" and blocking, reject_to "agent003", its text starting with
   « mauvais visuel : ». A picture that answers it but that you would have done otherwise is never an issue."""


CONFIRM = """A reviewer wants to send scenes of a short educational video back to be made again. Making them again is slow and often worse: only a REAL fault is worth it.
For each doubt you get the scene's voice and what is on screen, read by the program on the drawing itself: it is exactly what the viewer sees, nothing is missing from it, its figures are right.
A doubt is REAL only when one of these is true, and you can quote it:
- the voice says something false (a wrong fact, a wrong sum);
- the voice and the screen contradict each other: another figure, another thing, an arrow, a colour or an action the voice describes and the screen does not have;
- a beginner is lost: a technical word that no scene so far explains or shows, or a step missing between two sentences;
- the thing the video is about is shown but its name is never said, or the voice announces a set (« quatre règles ») and says nothing at all of the ones it leaves for later;
- a verb or an image of the voice tells a beginner something untrue (a field that « s'écoule », a « borne » for a charge): an image is no excuse;
- the drawing has nothing to do with what the voice explains;
- the video stops before its answer: the cause or the result its question asks for is never said in words, only left to be guessed on the drawing.
It is NOT real when it only wishes for another or a richer drawing, a component, an arrow or a value the voice does not speak of; wants a word said that the voice does without; refuses a figure rounded to the unit; says a right figure has no source or no formula; repeats a rule; finds an
order, a title or a delay less good; or when the doubt itself ends by saying that it is consistent.
Doubts: {doubts}
Answer with JSON only: {{"checks": [{{"n": 1, "real": false, "voice": "<the words of the voice at fault, copied exactly, or empty>", "explained": "<when the doubt says a step or an explanation is missing and you find it is not: the words of the voice, here or said before, that give it, copied exactly; else empty>", "why": "<one sentence>"}}]}}"""


# « débutant : ... sans que leur traduction soit expliquée » was dropped with « the scene already shows it », no words to prove it, and the user was lost exactly there (2026-12-27)
STEP_MISSING = re.compile(r"^\s*débutant.{0,400}?(?:sans (?:que|étape|expli|dire|montrer)|étape|manqu|pas (?:expliqu|dit)|jamais (?:expliqu|dit|donn|nomm|défini|prononc)|(?:sans|pas|jamais) (?:être )?nomm|n.en (?:avoir )?(?:présent|montr|expliqu|cit)\w* que|que (?:une|deux|trois) (?:sur|des)|distinguer|deux sens)", re.I | re.S)


def quoted(proof, voice):
    """Whether the words given as proof are in the voice. Two passages may be quoted at once: « "mensualité", "chaque mois" » was looked for in one piece, not found, and a loan paid
    every year went on being told by the month (trial « credit », 2026-12-26)."""
    plain = lambda t: " ".join(re.findall(r"\w+", str(t or "").lower()))      # noqa: E731
    whole = plain(voice)
    if plain(proof) and plain(proof) in whole:
        return True
    pieces = [p for p in map(plain, re.split(r"[\"«»“”;/]|\.\.\.|…|\bet\b|,(?!\d)", str(proof or ""))) if p]
    return bool(pieces) and all(p in whole for p in pieces)


def only_rounded(text):
    """Why a « wrong sum » is none: the figure refused is the exact one, rounded to the unit (524 € for 523,81 €: two revisions of the trial « credit », 2026-12-26)."""
    if not re.search(r"calcul|exact|correct|et non|au lieu", text, re.I):
        return ""
    value = lambda t: float(re.sub(r"[\s\u202f\xa0]", "", t).replace(",", "."))      # noqa: E731
    refused = re.findall(r"(?:et non|et pas|non pas|n'est pas(?: de)?|au lieu de)(?: de)?\s+(\d[\d \u202f\xa0]*(?:,\d+)?)", text)
    refused = refused or re.findall(r"(?:indiquent?|affichent?|disent|dit|annoncent?)\b[^.\d]{0,40}(\d[\d \u202f\xa0]*(?:,\d+)?)", text)
    exact = [value(n) for n in re.findall(r"\d[\d \u202f\xa0]*,\d+", text)]
    near = lambda n: float(n).is_integer() and n >= 10 and any(0 < abs(n - e) <= 0.5 for e in exact)      # noqa: E731
    return "the figure is the exact one, rounded to the unit" if refused and all(near(value(n)) for n in refused) else ""


def confirm(issues, scenes, told_as, ask):
    """Each blocking doubt of the review read once more, alone with its evidence; one that does not hold, or that no words of the voice prove, does not send the video back
    (2026-12-25: « aucune lampe avec ses bornes », « 4,6 V non vérifiée »... three revisions out of four in the trials were for things that were right)."""
    doubts = [i for i in issues if i["severity"] == "blocking" and i["kind"] == "factual" and i["scene_id"] in {"global", *(str(s.get("scene_id")) for s in scenes)}]
    if not doubts:
        return
    texts = {str(s.get("scene_id")): str(s.get("narration_text") or "") for s in scenes}
    ids = list(texts)
    texts["global"], told_as = " ".join(texts.values()), {**told_as, "global": {"what appears": [told_as.get(k) for k in ids]}}
    answer = ask(CONFIRM.format(doubts=json.dumps([{"n": n, "scene": i["scene_id"], "said before": " ".join(texts[k] for k in (ids[:ids.index(i["scene_id"])] if i["scene_id"] in ids else [])), "voice": texts[i["scene_id"]],
                                                    "on screen": (told_as.get(i["scene_id"]) or {}).get("what appears") or "a drawing chosen by the script: " + json.dumps(next(s for s in scenes if str(s.get("scene_id")) == i["scene_id"]).get("show"), ensure_ascii=False), "doubt": i["text"]} for n, i in enumerate(doubts, 1)], ensure_ascii=False)))
    checks = {c.get("n"): c for c in (answer.get("checks") if isinstance(answer, dict) else None) or [] if isinstance(c, dict)}
    said_until = [" ".join(texts[k] for k in (ids[:ids.index(i["scene_id"]) + 1] if i["scene_id"] in ids else ids)) for i in doubts]
    for n, issue in enumerate(doubts, 1):
        check = checks.get(n)
        if check is None:                      # not answered: the doubt stays
            continue
        rounded = only_rounded(issue["text"])
        if not rounded and check.get("real") is not True and STEP_MISSING.search(issue["text"]) and not (len(str(check.get("explained") or "").split()) >= 4 and quoted(check.get("explained"), said_until[n - 1])):
            print(f"--- {AGENT}: scene {issue['scene_id']}: kept, no words of the voice give the missing step: {issue['text'][:160]}", file=sys.stderr, flush=True)
            continue
        if rounded or check.get("real") is not True or (str(check.get("voice") or "").strip() and not quoted(check.get("voice"), texts[issue["scene_id"]])):      # no words to quote for an answer never given, or a drawing beside the subject
            issue["severity"], issue["unconfirmed"] = "informative", rounded or str(check.get("why") or "")[:300]
            print(f"--- {AGENT}: scene {issue['scene_id']}: not confirmed, not sent back: {issue['text'][:160]} ({issue['unconfirmed'][:160]})", file=sys.stderr, flush=True)


def nothing_left(issues):
    """Every fault it sends back for was dropped (not confirmed, or on a scene accepted before and unchanged): a revision left with « 0 blocking issues » (trial « frigo », 2026-12-26)."""
    return any(i.get("unconfirmed") or i.get("late") for i in issues) and not any(i.get("severity") == "blocking" for i in issues)


def put_back(brief, scene):
    """The steps of the drawn pieces on their words again, whatever the patches did (app/pieces/timing.py); in place."""
    from app.pieces import timing
    done = copy.deepcopy(brief)
    if timing.on_the_words(done, str(scene.get("narration_text") or ""), scene.get("duration_sec"), bool(scene.get("told"))):
        try:
            SceneVisualBrief.model_validate(done)
        except ValidationError:
            return
        brief.update(done)


def drawn_by(script):
    """What each piece of this script draws, step by step (the reviewer only had their names, audit of 2026-12-23)."""
    from app.pieces import DRAWN
    names = [name for name in dict.fromkeys((s.get("show") or {}).get("piece") for s in script.get("scenes") or []) if name in DRAWN]
    from app.pieces import choice
    photos = [f"PHOTO {s['show']['state'].get('name')}: what is on it: « {choice.photo_shows(s['show']['state'].get('name'))} »; the voice says nothing else of it"
              for s in script.get("scenes") or [] if (s.get("show") or {}).get("piece") == "PHOTO" and isinstance(s["show"].get("state"), dict)]
    return " | ".join([f"{name}: {DRAWN[name].doc}" for name in names] + photos) or "none here"


def film_note(scene):
    """The scene's film as the reviewer is told of it: behind the drawing, or alone over the first words."""
    footage = scene.get("footage") or {}
    if isinstance(footage.get("over_words"), int):
        words = str(scene.get("narration_text") or "").split()[:footage["over_words"]]
        return {"opening_film": " ".join(words) or f"the first {footage['over_words']} words"}
    return {"footage_behind": footage.get("query")} if footage else {}


def picture_of_the_script(blocking, script):
    """Whether a blocking issue is about a picture the SCRIPT chose ("show": a piece and its values): agent004 must draw it as it
    is, so only agent003 can change it. Sent to agent004, it came back unchanged until the video was given up (the trial of
    2026-12-22: a closing picture with the bits of « 2 » alone, 2 revisions for nothing). A BUILT scene is agent004's."""
    chosen = {str(s.get("scene_id")) for s in (script or {}).get("scenes") or []
              if isinstance(s.get("show"), dict) and str(s["show"].get("piece") or "BUILT").upper() != "BUILT"}
    return any(str(i.get("scene_id")) in chosen for i in blocking if i.get("kind") != "layout")


# ---------------------------------------------------------------- LLM patches

def apply_patches(briefs, patches, corrections, applied=None, placed=()):
    """Apply the LLM's patches, each only if the brief still validates afterwards. Consecutive
    set_initial_state patches on one scene are first tried together and checked once (turning a
    curve's "func" into "x_func" + "y_func", then the anchor of the body on it from "x" to "t", goes
    through states that are not valid alone); if that fails, one by one. A remove_action on an entity
    whose set_initial_state was just refused is skipped too: the two made one fix (anchor the
    astronaut in the station, then drop its own move), half of it would break the scene. `applied`,
    if given, gets {index of the patch: what it did} for each patch applied."""
    patches = list(patches) if isinstance(patches, list) else []
    given = {scene_id: list(brief["actions"]) for scene_id, brief in briefs.items()}     # "index" is counted on these
    dropped = set()                  # (scene, entity) whose change was refused: its fix is not half done
    is_state = lambda p: isinstance(p, dict) and p.get("op") == "set_initial_state"

    def apply(group):
        """Apply patches[group] together to their scene: True if done, False if refused."""
        patch = patches[group[0]]
        scene_id = str(patch.get("scene_id"))
        if patch.get("op") == "remove_action" and scene_id in briefs and isinstance(patch.get("index"), int) \
                and 0 <= patch["index"] < len(given[scene_id]):       # where that action is now, after the patches before
            wanted = given[scene_id][patch["index"]]
            patch = patches[group[0]] = {**patch, "index": next((k for k, a in enumerate(briefs[scene_id]["actions"]) if a == wanted), -1)}
        if scene_id not in briefs:
            corrections.append(f"dropped patch for unknown scene {scene_id!r}")
            return False
        if scene_id in placed and patch.get("op") != "set_overlay":       # a formula over it, its steps moved: the drawing is ready, only its words can change
            corrections.append(f"scene {scene_id}: dropped patch {patch.get('op')!r}: a ready drawing is not retouched")
            return False
        if patch.get("op") == "remove_action" and isinstance(patch.get("index"), int) \
                and 0 <= patch["index"] < len(briefs[scene_id]["actions"]) \
                and (scene_id, briefs[scene_id]["actions"][patch["index"]].get("target")) in dropped:
            target = briefs[scene_id]["actions"][patch["index"]].get("target")
            corrections.append(f"scene {scene_id}: kept action #{patch['index']}: the change to {target} it went with was dropped")
            return False
        candidate = copy.deepcopy(briefs[scene_id])
        problem = next((p for p in (patch_problem(candidate, patches[i]) for i in group) if p), None)
        if problem is None:
            try:
                SceneVisualBrief.model_validate(candidate)
            except ValidationError as exc:
                problem = f"would make the scene invalid ({str(exc).splitlines()[0]})"
        if problem:
            if len(group) == 1:
                corrections.append(f"scene {scene_id}: dropped patch {patch.get('op')!r}: {problem}")
                if is_state(patch):
                    dropped.add((scene_id, patch.get("entity_id")))
            return False
        briefs[scene_id] = candidate
        for i in group:
            corrections.append(f"scene {scene_id}: {describe_patch(patches[i])}")
            if applied is not None:
                applied[i] = f"scene {scene_id}: {describe_patch(patches[i])}"
        return True

    index = 0
    while index < len(patches):
        group = [index]
        if is_state(patches[index]):
            while group[-1] + 1 < len(patches) and is_state(patches[group[-1] + 1]) \
                    and str(patches[group[-1] + 1].get("scene_id")) == str(patches[index].get("scene_id")):
                group.append(group[-1] + 1)
        index = group[-1] + 1
        if not isinstance(patches[group[0]], dict):
            continue
        if not apply(group) and len(group) > 1:   # together refused: one by one, as any patch
            for i in group:
                apply([i])


def patch_problem(brief, patch):
    """Apply one patch to `brief` in place; return why it is refused, or None."""
    op = patch.get("op")
    entities = {e["id"]: e for e in brief["entities"]}
    if op == "set_overlay":
        overlay = brief.get("text_overlay") or {"clear_previous": True}
        from app.pieces import DRAWN
        if any(e.get("type") in DRAWN for e in brief["entities"]):       # a line the voice does not say, over a drawing that says it all (2026-12-23)
            patch = {**patch, "subtitle": None}
            if not str(patch.get("title") or "").strip():
                return "a drawn piece takes no subtitle"
        for key in ("title", "subtitle"):
            if isinstance(patch.get(key), str) and patch[key].strip():
                overlay[key] = patch[key].strip()
        brief["text_overlay"] = overlay
        return None
    if op == "set_initial_state":
        entity, key, value = entities.get(patch.get("entity_id")), patch.get("key"), patch.get("value")
        if entity is None:
            return f"unknown entity {patch.get('entity_id')!r}"
        if key not in INITIAL_STATE_KEYS:
            return f"key {key!r} not allowed"
        if value is None:                     # null removes the key ("func", to turn a curve parametric)
            entity.setdefault("initial_state", {}).pop(key, None)
            return None
        anchored = "anchor" in (entity.get("initial_state") or {})   # TANGENT / CENTER / OUTWARD need one
        if key == "direction" and direction_problem(value, anchored):  # a cardinal or a vector [dx, dy], as the schema
            return direction_problem(value, anchored)
        if key == "direction":
            value = value.upper() if isinstance(value, str) else [float(v) for v in value]
        entity.setdefault("initial_state", {})[key] = value
        return None
    if op == "add_action":
        action = patch.get("action")
        problem = action_problem(action, entities)
        if problem:
            return problem
        brief["actions"].append(action)
        brief["actions"].sort(key=lambda a: a.get("at", 0))
        return None
    if op == "remove_action":
        index = patch.get("index")
        if not isinstance(index, int) or not 0 <= index < len(brief["actions"]):
            return f"no action #{index}"
        brief["actions"].pop(index)
        return None
    return f"unknown op {op!r}"


def action_problem(action, entities):
    if not isinstance(action, dict) or action.get("action") not in ACTIONS:
        return f"action must be one of {ACTIONS}"
    if not isinstance(action.get("at"), (int, float)) or action["at"] < 0:
        return "action needs a time 'at' >= 0"
    if action["action"] == "measure":
        return measure_problem(action, {i: e["type"] for i, e in entities.items()})
    if action["action"] == "emphasize":
        return emphasis_problem(action, entities)
    if action["action"] == "connect":
        ends = [action.get("source_id"), action.get("target_id")]
        return None if all(e in entities for e in ends) else f"connect refers to unknown entities {ends!r}"
    if action["action"] in ("move_along", "move"):
        return move_problem(action, {i: (ComponentType(e["type"]), e.get("initial_state") or {}) for i, e in entities.items()})
    referenced = action.get("path") if "flow" in action["action"] else [action.get("target")]
    if action["action"] == "stop_flow" and referenced is None:
        return None
    if not isinstance(referenced, list) or any(r not in entities for r in referenced):
        return f"action refers to unknown entities {referenced!r}"
    if action["action"] == "set_state" and not isinstance(action.get("state"), (dict, str)):
        return "set_state needs a state"
    return None


def describe_patch(patch):
    op = patch.get("op")
    if op == "set_overlay":
        return f"overlay set to {patch.get('title') or ''!r} / {patch.get('subtitle') or ''!r}"
    if op == "set_initial_state":
        return f"{patch.get('entity_id')}.{patch.get('key')} = {patch.get('value')!r}"
    if op == "add_action":
        return f"added action {patch.get('action')}"
    return f"removed action #{patch.get('index')}"


# ---------------------------------------------------------------- deterministic circuit fixes

def ports_of(brief, entity_id):
    entity = next(e for e in brief["entities"] if e["id"] == entity_id)
    return COMPONENT_PORTS[ComponentType(entity["type"])]


def used_ports(brief):
    used = {}
    for c in brief["connections"]:
        for end, port in ((c["source_id"], c["source_port"]), (c["target_id"], c["target_port"])):
            used.setdefault(end, set()).add(port)
    return used


THROUGH = {"BJT": (("collector", "emitter"),), "MOSFET": (("drain", "source"),), "POTENTIOMETER": (("left", "wiper"), ("wiper", "right"))}


def loop_is_closed(brief, battery_id):
    """True if the battery's positive leads back to its negative (current goes in by one port of a
    component and out by its other one, never through a battery)."""
    links = {}
    for c in brief["connections"]:
        a, b = (c["source_id"], c["source_port"]), (c["target_id"], c["target_port"])
        links.setdefault(a, set()).add(b)
        links.setdefault(b, set()).add(a)
    for entity in brief["entities"]:
        ports = COMPONENT_PORTS[ComponentType(entity["type"])]
        if entity["type"] != ComponentType.BATTERY.value and len(ports) == 2:
            links.setdefault((entity["id"], ports[0]), set()).add((entity["id"], ports[1]))
            links.setdefault((entity["id"], ports[1]), set()).add((entity["id"], ports[0]))
        for a, b in THROUGH.get(entity["type"], ()):        # the current goes through a transistor too (audit of 2026-12-23)
            links.setdefault((entity["id"], a), set()).add((entity["id"], b))
            links.setdefault((entity["id"], b), set()).add((entity["id"], a))
    from app.agent.agent004_visualbriefgenerator import one_net
    for a, b in one_net({e["id"]: (e["type"], str((e.get("initial_state") or {}).get("label") or "")) for e in brief["entities"]}):
        links.setdefault((a, "terminal"), set()).add((b, "terminal"))
        links.setdefault((b, "terminal"), set()).add((a, "terminal"))
    seen, todo = {(battery_id, "positive")}, [(battery_id, "positive")]
    while todo:
        for neighbour in links.get(todo.pop(), ()):
            if neighbour not in seen:
                seen.add(neighbour)
                todo.append(neighbour)
    return (battery_id, "negative") in seen


def put_ammeters_in_series(brief, where, corrections):
    """An ammeter measures the current only in series: one left outside every flow path is put into
    the first battery loop, just before the current returns to the battery."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    flows = [a for a in brief["actions"] if a.get("action") == "start_flow" and isinstance(a.get("path"), list)
             and types.get(a["path"][0]) == ComponentType.BATTERY.value]
    if not flows:
        return
    on_paths = {i for a in flows for i in a["path"]}
    for ammeter in [i for i, t in types.items() if t == ComponentType.AMMETER.value and i not in on_paths]:
        path = flows[0]["path"]
        position = len(path) - 1 if len(path) > 1 and path[-1] == path[0] else len(path)
        path.insert(position, ammeter)
        # Its old wires led nowhere useful (it was outside the loop): rewire it through the loop.
        old = [c for c in brief["connections"] if ammeter in (c["source_id"], c["target_id"])]
        for c in old:
            brief["connections"].remove(c)
        corrections.append(f"{where}: {ammeter} put in series in the loop {path} (an ammeter must be in series)"
                           + (f"; {len(old)} old wire(s) replaced" if old else ""))


def close_flow_paths(brief, where, corrections):
    """Every start_flow path becomes a closed, wired loop: the path is closed back to its start
    when it starts at a battery, and two consecutive components with no wire between them get one,
    from the first one's free "out" port to the second one's free "in" port."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    for action in brief["actions"]:
        if action.get("action") != "start_flow" or not isinstance(action.get("path"), list):
            continue
        path = action["path"]
        if types.get(path[0]) == ComponentType.BATTERY.value and path[-1] != path[0]:
            action["path"] = path = path + [path[0]]
            corrections.append(f"{where}: flow path closed back to {path[0]}")
        taken = []      # each step of the path needs its own wire: [bat, lamp, bat] needs two
        for a, b in zip(path, path[1:]):
            wire = next((c for c in brief["connections"]
                         if {c["source_id"], c["target_id"]} == {a, b} and c not in taken), None)
            if wire is not None:
                taken.append(wire)
                continue
            used = used_ports(brief)
            out_port = next((p for p in reversed(ports_of(brief, a)) if p not in used.get(a, ())), None)
            in_port = next((p for p in ports_of(brief, b) if p not in used.get(b, ())), None)
            if out_port is None or in_port is None:
                continue        # no free port: the loop check below reports it
            brief["connections"].append({"source_id": a, "source_port": out_port,
                                         "target_id": b, "target_port": in_port})
            taken.append(brief["connections"][-1])
            corrections.append(f"{where}: added missing wire {a}:{out_port} -> {b}:{in_port}")


def remove_dead_ends(brief, where, corrections):
    """A two-port component wired by only one port, on no flow path, is a floating dead end:
    remove that wire."""
    on_paths = {i for a in brief["actions"] if a.get("action") == "start_flow" for i in a.get("path") or []}
    used = used_ports(brief)
    for entity in brief["entities"]:
        ports = COMPONENT_PORTS[ComponentType(entity["type"])]
        if len(ports) == 2 and len(used.get(entity["id"], ())) == 1 and entity["id"] not in on_paths:
            dead = [c for c in brief["connections"] if entity["id"] in (c["source_id"], c["target_id"])]
            for c in dead:
                brief["connections"].remove(c)
                corrections.append(f"{where}: removed dead-end wire {c['source_id']}:{c['source_port']} -> "
                                   f"{c['target_id']}:{c['target_port']} ({entity['id']} had only one wire)")


def remove_open_flows(brief, where, corrections):
    """Current needs a closed loop: drop a flow whose battery's loop is still open."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    for action in list(brief["actions"]):
        if action.get("action") != "start_flow":
            continue
        batteries = [i for i in action.get("path") or [] if types.get(i) == ComponentType.BATTERY.value]
        if batteries and not all(loop_is_closed(brief, b) for b in batteries):
            brief["actions"].remove(action)
            corrections.append(f"{where}: removed start_flow {action.get('path')}: the circuit is not closed")


def state_at(brief, entity_id, key, time):
    """Value of a boolean state key for an entity at `time` (initial_state, then set_state actions)."""
    entity = next(e for e in brief["entities"] if e["id"] == entity_id)
    value = bool(entity.get("initial_state", {}).get(key, False))
    for action in sorted(brief["actions"], key=lambda a: a.get("at", 0)):
        if action.get("at", 0) > time:
            break
        state = action.get("state")
        if action.get("action") == "set_state" and action.get("target") == entity_id and isinstance(state, dict) \
                and key in state:
            value = bool(state[key])
    return value


def close_switches_before_flows(brief, where, corrections):
    """No current across an open switch: close it SWITCH_LEAD_SEC before the flow starts."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    for action in list(brief["actions"]):
        if action.get("action") != "start_flow":
            continue
        for switch in dict.fromkeys(i for i in action.get("path") or [] if types.get(i) == ComponentType.SWITCH.value):
            if not state_at(brief, switch, "closed", action["at"]):
                at = round(max(0.0, action["at"] - SWITCH_LEAD_SEC), 2)
                brief["actions"].append({"at": at, "action": "set_state", "target": switch, "state": {"closed": True}})
                corrections.append(f"{where}: {switch} closed at {at}s, before the current flows through it")


def stop_flows_when_switch_opens(brief, where, corrections):
    """Opening a switch while current flows through it stops that current and turns its lamps off."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    for action in list(brief["actions"]):
        state = action.get("state")
        if (action.get("action") != "set_state" or types.get(action.get("target")) != ComponentType.SWITCH.value
                or not isinstance(state, dict) or state.get("closed") is not False):
            continue
        at = action["at"]
        for flow in [a for a in brief["actions"] if a.get("action") == "start_flow"
                     and action["target"] in (a.get("path") or []) and a["at"] <= at]:
            path = flow["path"]
            stopped = any(a.get("action") == "stop_flow" and a.get("path") in (path, None) and flow["at"] < a["at"] <= at + 0.5
                          for a in brief["actions"])
            if stopped:
                continue
            brief["actions"].append({"at": at, "action": "stop_flow", "path": path})
            lamps = [i for i in dict.fromkeys(path) if types.get(i) == ComponentType.LAMP.value]
            for lamp in lamps:
                brief["actions"].append({"at": round(at + 0.2, 2), "action": "set_state", "target": lamp,
                                         "state": {"on": False}})
            corrections.append(f"{where}: {action['target']} opens at {at}s: current stopped"
                               + (f", {', '.join(lamps)} turned off" if lamps else ""))


def light_lamps_only_with_current(brief, where, corrections):
    """A lamp turned on before any current flows through it is turned on when the current arrives;
    if no current ever flows through it, the "on" is removed. The same for a lamp "on" from the start
    (its initial_state), unless its current flows from the start too."""
    flows = [(a["at"], set(a.get("path") or [])) for a in brief["actions"] if a.get("action") == "start_flow"]
    for entity in brief["entities"]:
        state = entity.get("initial_state") or {}
        if entity.get("type") != "LAMP" or state.get("on") is not True:
            continue
        starts = [at for at, ids in flows if entity["id"] in ids]
        if starts and min(starts) <= LAMP_DELAY_SEC:
            continue
        state.pop("on")
        if starts:
            new_at = round(min(starts) + LAMP_DELAY_SEC, 2)
            brief["actions"].append({"at": new_at, "action": "set_state", "target": entity["id"], "state": {"on": True}})
            brief["actions"].sort(key=lambda a: a.get("at", 0))
            corrections.append(f"{where}: {entity['id']} was on from the start: it now lights up at {new_at}s, when the current reaches it")
        else:
            corrections.append(f"{where}: {entity['id']} was on from the start, but no current flows through it: off")
    for action in list(brief["actions"]):
        state = action.get("state")
        if action.get("action") != "set_state" or not isinstance(state, dict) or state.get("on") is not True:
            continue
        starts = [at for at, ids in flows if action.get("target") in ids]
        if not starts:
            brief["actions"].remove(action)
            corrections.append(f"{where}: {action.get('target')} no longer lights up: no current flows through it")
        elif action["at"] < min(starts):
            new_at = round(min(starts) + LAMP_DELAY_SEC, 2)
            corrections.append(f"{where}: {action.get('target')} now lights up at {new_at}s, when the current "
                               f"reaches it (was {action['at']}s)")
            action["at"] = new_at


def transistors_follow_collector_current(brief, where, corrections):
    """A BJT shown conducting with no collector current yet (the transistor video of 2026-12-05: "saturé" with
    I_C = 0,00 A for 1.5 s) is set conducting when that current starts; one left conducting after it stops
    is blocked then. Its collector current = the largest flow through it (the base's is the small one)."""
    types = {e["id"]: e["type"] for e in brief["entities"]}
    for bjt in [i for i, t in types.items() if t == "BJT"]:
        flows = [a for a in brief["actions"] if a.get("action") == "start_flow" and bjt in (a.get("path") or [])]
        if not flows:
            continue
        big = max(float(a.get("current") or 0) for a in flows)
        collector = sorted((a for a in flows if float(a.get("current") or 0) == big), key=lambda a: a["at"])
        for action in brief["actions"]:
            state = action.get("state")
            if action.get("action") != "set_state" or action.get("target") != bjt or not isinstance(state, dict) \
                    or state.get("mode") not in CONDUCTING:
                continue
            nxt = next((f for f in collector if f["at"] >= action["at"] - 0.05), None)
            running = any(f["at"] <= action["at"] and not any(
                a.get("action") == "stop_flow" and a.get("path") == f.get("path") and f["at"] < a["at"] <= action["at"]
                for a in brief["actions"]) for f in collector)
            if not running and nxt is not None and nxt["at"] - action["at"] > 0.3:
                corrections.append(f"{where}: {bjt} now conducts at {nxt['at']}s, with its collector current "
                                   f"(was {action['at']}s)")
                action["at"] = nxt["at"]


def measures_lead_their_words(brief, where, corrections):
    """A voltmeter's "measure" starts MEASURE_LEAD_SEC before its words (the transistor video of 2026-12-05:
    « n'est pas nulle » said over 0,00 V), never before the current it measures starts."""
    flows = [a["at"] for a in brief["actions"] if a.get("action") == "start_flow"]
    for action in brief["actions"]:
        if action.get("action") != "measure" or action.get("at", 0) < MEASURE_LEAD_SEC / 2:
            continue
        floor = max([f + 0.1 for f in flows if f <= action["at"]], default=0.0)
        new_at = round(max(floor, action["at"] - MEASURE_LEAD_SEC), 2)
        if new_at < action["at"] - 0.05:
            corrections.append(f"{where}: {action.get('target')} measures from {new_at}s, so its screen shows the "
                               f"value when it is said (was {action['at']}s)")
            action["at"] = new_at


def fix_circuits(brief, corrections):
    where = f"scene {brief['scene_id']}"
    put_ammeters_in_series(brief, where, corrections)
    close_flow_paths(brief, where, corrections)
    remove_dead_ends(brief, where, corrections)
    remove_open_flows(brief, where, corrections)
    close_switches_before_flows(brief, where, corrections)
    stop_flows_when_switch_opens(brief, where, corrections)
    light_lamps_only_with_current(brief, where, corrections)
    transistors_follow_collector_current(brief, where, corrections)
    measures_lead_their_words(brief, where, corrections)
    brief["actions"].sort(key=lambda a: a.get("at", 0))


def visual_gate(briefs, templates, drawn=False):
    """The blocking visual problems of the corrected storyboard (see the module's docstring, 4.): a comparison or
    focus page that does not fit its template (agent004's empty_panels), and a box that names a kind of content
    instead of showing one (agent004's meta_labels, INSTANCE_NOT_LABEL). Only facts of the storyboard: what can only
    be estimated before the render (overlaps, still time) is judged after it, on the real page and voice."""
    from app.agent.agent004_visualbriefgenerator import empty_panels, meta_labels, slide_decks
    from app.models.visual_brief_schema import SceneVisualBrief as Brief
    valid = {}
    for scene_id, brief in briefs.items():
        try:
            valid[scene_id] = Brief.model_validate(brief)
        except ValueError:                     # the schema check of run() reports it
            pass
    return (list(empty_panels(valid, templates)) + meta_labels(list(valid), valid)
            + (slide_decks(list(valid), valid) if drawn else []))   # a slide, on a drawn channel (REJECT_SLIDE_DECK)


# ---------------------------------------------------------------- issue severity (observation mode)

# Every issue in qa.json gets a "severity", written and counted (blocking_count, corrected_count,
# informative_count). BLOCKING_REJECTS (2026-11-26, the user): a "blocking" issue left uncorrected rejects the
# video in strict mode, whatever the scores (before, observation only: the physics video of 2026-11-26 passed with
# "presque constante" said of the ideal spring's period, which is exactly constant).
#   "corrected"   the issue was found, then corrected here: every patch the LLM names for it
#                 ("patches": indexes into its own patch list) was applied (validated, not dropped).
#                 An issue that names no patch is corrected when a change in its scene (an applied
#                 patch or a deterministic rule: circuit fixes, layout) is about an entity the issue
#                 names, or sets the title / subtitle the issue talks about.
#   "blocking"    not corrected, and factual: a scientific error, or narration and picture that
#                 disagree. It is still in the storyboard (or the script) after every correction.
#   "informative" not corrected, and stylistic: a clarification or a suggestion, not an error.
# Decided by code, in that order: corrected first (checked against what was really applied), then
# the LLM's "kind" ("factual" / "style"). An issue given as plain text (older answer format) has
# no kind: it is stylistic when its wording is a suggestion (STYLE_WORDS), factual otherwise, and
# its scene is read from "Scène N".
SEVERITIES = ("blocking", "corrected", "informative")
STYLE_KINDS = ("style", "stylistic", "clarification", "suggestion")
STYLE_WORDS = re.compile(r"clarifi|pourrait|suggestion|stylist|lisibilit|reformul|trop long|plus court|plus clair",
                         re.IGNORECASE)
SCENE_IN_TEXT = re.compile(r"sc[eè]ne\s*(\w+)", re.IGNORECASE)
TITLE_WORDS = re.compile(r"titre|title", re.IGNORECASE)
SAID_WORDS = re.compile(r"narration|script|voix|dit |dit «|annonce|phrase|formul", re.IGNORECASE)   # BLOCKING_REJECTS
SHOWN_WORDS = re.compile(r"montr|affich|dessin|schéma|visuel|image|à l'écran|entit|storyboard", re.IGNORECASE)


def issue_severities(raw_issues, applied, rule_corrections, briefs):
    """The LLM's issues as {"scene_id", "text", "kind", "severity", "fixed_by"} (see above).
    applied: {patch index: what it did}; rule_corrections: what the deterministic rules changed
    ("scene N: ..."); briefs: {scene_id: brief}, for the entity ids an issue names."""
    issues = []
    for raw in raw_issues if isinstance(raw_issues, list) else []:
        if isinstance(raw, dict):
            text, scene_id = str(raw.get("text") or ""), raw.get("scene_id")
            kind = "style" if str(raw.get("kind", "")).lower() in STYLE_KINDS else "factual"
            named = raw.get("patches") if isinstance(raw.get("patches"), list) else None
        else:
            text, scene_id, named = str(raw), None, None
            kind = "style" if STYLE_WORDS.search(text) else "factual"
        if scene_id is None:
            found = SCENE_IN_TEXT.search(text)
            scene_id = found.group(1) if found else None
        scene_id = None if scene_id is None else str(scene_id)
        if named:                                   # judged on the patches it names, and only on them
            fixed_by = [applied[i] for i in named if i in applied] if all(i in applied for i in named) else []
        elif scene_id in briefs:                    # a change in its scene about what it names
            ids = [e["id"] for e in briefs[scene_id]["entities"] if re.search(rf"\b{re.escape(e['id'])}\b", text)]
            # « patches: [] »: the reviewer says that none of its patches corrects it; only a rule of the program can have
            fixed_by = [c for c in ([] if named == [] else list(applied.values())) + list(rule_corrections) if c.startswith(f"scene {scene_id}:")
                        and (any(re.search(rf"\b{re.escape(i)}\b", c) for i in ids)
                             or (TITLE_WORDS.search(text) and "overlay set" in c))]
        else:
            fixed_by = []
        severity = "corrected" if fixed_by else ("blocking" if kind == "factual" else "informative")
        issues.append({"scene_id": scene_id, "text": text, "kind": kind, "severity": severity, "fixed_by": fixed_by})
    return issues


# ---------------------------------------------------------------- agent

# Two separate answers in qa.json:
#   "verdict": can the pipeline go on?  "pass" -> render; "reject" -> revision (agent003 / agent004).
#              Decided as before: every score >= PASS_SCORE, or qa_strict_mode off. The renderers and
#              the orchestrator act on it (the orchestrator through this agent's return status:
#              "revision_needed" when the verdict is "reject").
#   "status":  how sound is the result, from the scores alone? Informative: nothing acts on it.
#              "healthy"     every score above PASS_SCORE (8 and more)
#              "warning"     none below, but at least one exactly at PASS_SCORE (7): passed, to watch
#              "not_healthy" at least one below PASS_SCORE (failed, or passed only because
#                            qa_strict_mode is off)
# So verdict "pass" + status "warning" is a pass, with a warning.
def score_status(scores):
    """qa.json "status" from the scores (see above)."""
    if any(score < PASS_SCORE for score in scores.values()):
        return "not_healthy"
    if any(score == PASS_SCORE for score in scores.values()):
        return "warning"
    return "healthy"


def scene_mark(narration, brief):
    """What a scene says and draws, as one short mark: the same mark, the same scene."""
    def full(x):
        return {k: full(v) for k, v in x.items() if v is not None} if isinstance(x, dict) else [full(v) for v in x] if isinstance(x, list) else x
    return hashlib.sha256(json.dumps([narration, full(SceneVisualBrief.model_validate(brief).model_dump(mode="json"))], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def run(channel_id: str, settings: dict, routes: list) -> dict:
    folder = channel_dir(channel_id)
    output_path = os.path.join(folder, "qa.json")
    storyboard_path = os.path.join(folder, "storyboard.json")
    run_id = provenance.check_inputs(channel_id, AGENT, ["script.json", "storyboard.json", "research.json"])
    script = load_json(os.path.join(folder, "script.json"))
    storyboard = load_json(storyboard_path)
    research = load_json(os.path.join(folder, "research.json"))
    if not (script and storyboard.get("scenes") and research):
        return finish(channel_id, AGENT, "qa", "critical", output_path, error="missing script, storyboard or research")
    if any("visual_brief" not in scene for scene in storyboard["scenes"]):
        return finish(channel_id, AGENT, "qa", "critical", output_path,
                      error="storyboard has scenes without visual_brief: rerun agent004")
    briefs = {str(scene["visual_brief"]["scene_id"]): copy.deepcopy(scene["visual_brief"])
              for scene in storyboard["scenes"]}

    route = find_route(routes, channel_id) or {}
    domains = DOMAIN_GROUPS.get(route.get("domain"), list(DOMAIN_RULES))
    from app.pieces import placed
    words_of = {str(s.get("scene_id")): s for s in script.get("scenes") or []}
    placed.mark_seen(script.get("scenes") or [])
    told_as = {i: {**placed.told(words_of[i], s), **film_note(s)} for s in storyboard["scenes"] if s.get("placed") and (i := str(s["visual_brief"]["scene_id"])) in words_of}
    prompt = PROMPT.format(rules="\n\n".join(DOMAIN_RULES[d] for d in domains),
                           research=json.dumps({**research, **({"computed": [{"example": c["compute_id"], "inputs": c["inputs"],
                                                                                "result": c["result"]["show"]} for c in script["computed"]]}
                                                               if script.get("computed") else {})}, ensure_ascii=False),
                           script=json.dumps(script.get("scenes"), ensure_ascii=False),
                           plan=json.dumps([{"scene_id": p.get("scene_id"), "text": p.get("text")}
                                            for p in (script.get("plan") or {}).get("parts") or []], ensure_ascii=False),
                           storyboard=json.dumps([told_as.get(str(scene["visual_brief"]["scene_id"])) or {**briefs[str(scene["visual_brief"]["scene_id"])],
                                                   **film_note(scene)}
                                                  for scene in storyboard["scenes"]], ensure_ascii=False),
                           vocabulary=VOCABULARY, initial_keys=", ".join(INITIAL_STATE_KEYS), actions=", ".join(ACTIONS))
    if drawn_channel(channel_id):
        prompt = prompt.replace("\n\nAnswer with JSON only", DEMO_CHECK.replace("{drawn}", drawn_by(script)) + series.qa_note(script) + "\n\nAnswer with JSON only", 1)
    try:
        answer = ask_json(llm_call, prompt)
        scores = {key: float(answer["scores"][key]) for key in ("accuracy", "simplicity", "clarity")}
    except (RuntimeError, ValueError, KeyError, TypeError) as exc:
        return finish(channel_id, AGENT, "qa", "critical", output_path, error=f"QA failed: {exc}")

    read = {str(s.get("scene_id")): scene_mark(s.get("narration_text"), briefs[str(s.get("scene_id"))]) for s in script["scenes"] if str(s.get("scene_id")) in briefs}
    # 1. The LLM's corrections, each validated; 2. the circuit rules, enforced by code.
    corrections, layout_conflicts, applied = [], [], {}
    apply_patches(briefs, answer.get("patches"), corrections, applied,
                  {str(s["visual_brief"]["scene_id"]) for s in storyboard["scenes"] if s.get("placed")})
    from_patches = len(corrections)
    if drawn_channel(channel_id):               # the reviewer's patches took the steps off their words (part 2, 2026-12-23): put back
        told = {str(s.get("scene_id")): s for s in script["scenes"]}
        for scene_id, brief in briefs.items():
            put_back(brief, told.get(scene_id) or {})
    templates = {str(scene["visual_brief"]["scene_id"]): scene.get("layout_template") or "circuit"
                 for scene in storyboard["scenes"]}
    for scene_id, brief in briefs.items():
        fix_circuits(brief, corrections)
        layout_conflicts += solve_layout(brief, corrections, templates.get(scene_id, "circuit"))
    raw_issues = answer.get("issues") if isinstance(answer.get("issues"), list) else []
    if answer.get("reject_to") in ("agent003", "agent004") and not raw_issues and answer.get("rejection_notes"):
        raw_issues = [{"text": str(answer["rejection_notes"]), "kind": "factual", "patches": []}]      # sent back, but listed nowhere: it passed
    issues = issue_severities(raw_issues, applied, corrections[from_patches:], briefs)
    if settings.get("visual_gate", True) and skill_active(VISUAL_GATE_SKILL):
        for text in visual_gate(briefs, templates, drawn_channel(channel_id)):
            found = SCENE_IN_TEXT.search(text)
            issues.append({"scene_id": found.group(1) if found else None, "text": f"layout: {text}", "kind": "layout",
                           "severity": "blocking", "fixed_by": []})
    try:
        for scene in storyboard["scenes"]:
            corrected = briefs[str(scene["visual_brief"]["scene_id"])]
            scene["visual_brief"] = SceneVisualBrief.model_validate(corrected).model_dump(mode="json")
    except ValidationError as exc:
        return finish(channel_id, AGENT, "qa", "critical", output_path,
                      error=f"corrected storyboard does not validate: {str(exc)[:300]}")
    if corrections:
        save_json(storyboard_path, storyboard)
        provenance.register_artifact(run_id, channel_id, "storyboard.json", AGENT)   # corrected in place

    # A scene accepted earlier in this run and unchanged since is not sent back: the reviewer took scene 4 three times, then refused it at the
    # last revision, with not a word changed (2026-12-23). What it says of it stays in the report ("late").
    said = {str(s.get("scene_id")): s.get("narration_text") for s in script["scenes"]}
    earlier = load_json(output_path) or {}
    accepted = earlier.get("accepted", {}) if earlier.get("accepted_run") == run_id else {}
    for issue in issues:
        if issue["severity"] == "blocking" and issue["kind"] == "factual" and issue["scene_id"] in read and accepted.get(issue["scene_id"]) == read[issue["scene_id"]]:
            issue["severity"], issue["late"] = "informative", True
    if drawn_channel(channel_id):
        try:
            confirm(issues, script["scenes"], told_as, lambda p: ask_json(llm_call, p))
        except (RuntimeError, ValueError) as exc:      # the review stands as it is
            print(f"--- {AGENT}: the doubts were not read again: {str(exc)[:200]}", file=sys.stderr, flush=True)
    refused = {i["scene_id"] for i in issues if i["severity"] == "blocking"}

    # The verdict is decided by code, not by the LLM.
    all_pass = all(score >= PASS_SCORE for score in scores.values())
    blocking = [i for i in issues if i["severity"] == "blocking"]
    dropped = nothing_left(issues)          # its scores counted faults that are not there, or a scene it had accepted
    verdict = "pass" if ((all_pass or dropped) and not blocking) or not settings.get("qa_strict_mode", True) else "reject"
    # Only a script the LLM calls wrong goes back to agent003; any other reject redoes the visuals. A reject for
    # blocking issues only: to agent003 when one of them is about what is said (the narration, the script).
    reject_to = "agent003" if answer.get("reject_to") == "agent003" else "agent004"
    if all_pass and blocking and any(SAID_WORDS.search(i["text"]) and not SHOWN_WORDS.search(i["text"])
                                     for i in blocking if i["kind"] != "layout"):    # a layout issue is agent004's
        reject_to = "agent003"
    if drawn_channel(channel_id) and picture_of_the_script(blocking, script):
        reject_to = "agent003"
    unsupported = [str(u) for u in answer.get("unsupported") or []]
    qa = {
        "verdict": verdict,                    # can we go on? (unchanged: the pipeline acts on it)
        "status": score_status(scores),        # is it sound, or passed with a warning? (informative)
        "scores": scores,
        "rejection_notes": (answer.get("rejection_notes") or "; ".join(i["text"] for i in blocking)[:1500])
                           if verdict == "reject" else "",
        "reject_to": reject_to if verdict == "reject" else None,
        "issues": issues,                      # each with its "severity" (a blocking one rejects: BLOCKING_REJECTS)
        **{f"{severity}_count": sum(i["severity"] == severity for i in issues) for severity in SEVERITIES},
        "corrections": corrections,
        "unsupported": unsupported,
        "layout_conflicts": layout_conflicts,
        "accepted_run": run_id,
        "accepted": {i: scene_mark(said.get(i), b) for i, b in briefs.items() if i not in refused},
    }
    save_json(output_path, qa)
    provenance.register_artifact(run_id, channel_id, "qa.json", AGENT)

    if verdict == "reject":
        status = "revision_needed"
    elif all_pass and PASS_SCORE not in scores.values() and not unsupported and not layout_conflicts:
        status = "healthy"
    else:
        status = "not_healthy"
    return finish(channel_id, AGENT, "qa", status, output_path,
                  data={**qa, "corrected_scenes": sorted({c.split(':')[0] for c in corrections})})


if __name__ == "__main__":
    run_standalone(run)
