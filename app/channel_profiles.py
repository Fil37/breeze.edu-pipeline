"""
INPUT:  a channel's domain (routes.json) and the step that asks: "plan" (agent002), "script" (agent003), "visual" (agent004)
OUTPUT: the lines of style to add to that agent's prompt
NOTES:  How a channel tells things, with or without the story mode (docs/ROADMAP_EXCELLENCE.md, 2026-12-15, from the
        user's Riemann simulation). Colours, fonts and background stay agent010's (CHANNEL_THEMES). The common rules go
        to every domain but "language", whose five acts are its own contract.
HEALTH: pure functions, no file and no network.
"""

COMMON = {
    "plan": ["each beat answers the question the one before left open, and leaves one for the next",
             "every idea is shown on ONE small example with true values, never stated alone",
             "when people commonly confuse it, one beat says what the subject does NOT say (never in a part of a series)"],
    "script": ["each scene hands over to the next, by a question or by a link said plainly: not a question every time, it turns "
               "into a tic",
               "an example is followed from its data to its result, the result said aloud",
               "a scene starts on something to look at: name in its first sentence the thing the screen shows"],
    "visual": ["no empty start: the scene's main element is there in its first second",
               "something changes at least every 3 seconds, on the word that speaks of it (a step, a focus, a value)",
               "the example is the largest thing on screen; few words, large enough for a phone"],
}
PROFILES = {
    "math": {
        "plan": ["an example is a calculation done step by step, or a case counted one by one"],
        "script": ["say what we are looking for before calculating it, then what the result means in plain words",
                   "doing the calculation on many cases is not proving: say so when the two could be confused"],
        "visual": ["the calculation builds line by line, or on a grid, a table, a curve; never a formula alone on screen: the same "
                   "idea is also drawn or worked out with numbers"],
    },
    "physics_math": {
        "plan": ["an example is an experiment: what is done, what is measured, what the law says"],
        "script": ["say what we see first, then the quantity measured with its unit, then the law that explains it",
                   "an analogy is always followed by the real quantity it stands for"],
        "visual": ["the experiment moves (bodies, forces, waves) and its quantity is read on it or on a graph that follows it"],
    },
    "electronics": {
        "plan": ["an example is a circuit that works: its values, what is measured at its terminals, what changes when one part does"],
        "script": ["name the real part before its symbol, and say what it does before how it does it"],
        "visual": ["the real part first, then its place in the circuit; the current and the voltages shown with their values"],
    },
    "economics": {
        "plan": ["an example is a household's, a firm's or a country's case with amounts; a real figure has its date and its source"],
        "script": ["start from the concrete case (a price, a wage, a loan), then the general mechanism",
                   "say who gains and who pays, without taking sides"],
        "visual": ["amounts compared to scale (bars, a dated curve, shares) rather than written; a real series shows its dates"],
    },
    "language": {
        "plan": ["the sentence lives in a situation of everyday life or of the exam, the same from the first act to the last"],
        "script": ["the German sentence is the thing to watch: say what moves in it, not the grammar's name first"],
        "visual": ["the two versions of the sentence, the part that changes picked out; nothing else competes with it"],
    },
}


def section(domain, step):
    """The style lines of a domain for a step, as a prompt section; "" for an unknown domain."""
    profile = PROFILES.get(domain)
    if not profile:
        return ""
    lines = ([] if domain == "language" else COMMON[step]) + profile[step]
    return "\nTHIS CHANNEL'S STYLE:\n" + "\n".join(f"- {line}." for line in lines) + "\n"
