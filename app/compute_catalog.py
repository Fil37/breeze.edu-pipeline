"""
INPUT:  the outline's "computed" requests (agent002): [{"beat": 2, "compute_id": "basel_sum", "inputs": {"terms": 10}}]
OUTPUT: the same with their "result": {"say": a French sentence, "show": the line for the screen, "values": {name:
        [digits]}, "data": what a drawing needs}
NOTES:  A CLOSED list (docs/ROADMAP_EXCELLENCE.md): the LLM picks an example and its inputs, never a result, and no code
        of its own is run. Worked out right after the outline, BEFORE agent003 writes, so the script is written with the
        true figures. Every input has bounds; an unknown id or an input out of bounds is dropped, and said in the log.
HEALTH: pure functions, no file and no network.
"""

import math
import re

GAMMA = 0.5772156649015329
MAX_COMPUTED = 8


def fr(value, decimals=None):
    """A figure the French way: 1.6449 -> "1,6449", 25000 -> "25 000"."""
    if decimals is None or float(value) == int(value) and decimals == 0:
        text = f"{int(value):,}" if float(value) == int(value) else f"{value:,}"
    else:
        text = f"{value:,.{decimals}f}"
    return text.replace(",", " ").replace(".", ",").replace("-", "−")


# ---- maths
def primes(n):
    sieve = bytearray([1]) * (n + 1)
    sieve[:2] = b"\0\0"[: n + 1]
    for p in range(2, math.isqrt(n) + 1):
        if sieve[p]:
            sieve[p * p::p] = bytes(len(range(p * p, n + 1, p)))
    return [i for i, kept in enumerate(sieve) if kept]


def li(x):
    """The logarithmic integral li(x), by its series."""
    log, term, total = math.log(x), 1.0, 0.0
    for k in range(1, 400):
        term *= log / k
        total += term / k
        if term < 1e-15 * total:
            break
    return GAMMA + math.log(log) + total


def zeta(s, terms=60):
    """zeta(s), s complex with a real part over 0 and s != 1, by the Euler-Maclaurin formula."""
    total = sum(n ** -s for n in range(1, terms)) + terms ** (1 - s) / (s - 1) + terms ** -s / 2
    rise, power, factorial = s, terms ** (-s - 1), 2.0
    for k, bernoulli in enumerate((1 / 6, -1 / 30, 1 / 42, -1 / 30, 5 / 66, -691 / 2730), 1):
        total += bernoulli * rise * power / factorial
        rise *= (s + 2 * k - 1) * (s + 2 * k)
        power /= terms ** 2
        factorial *= (2 * k + 1) * (2 * k + 2)
    return total


def hardy_z(t):
    """Hardy's Z(t): real, and zero exactly where zeta(1/2 + it) is."""
    theta = t / 2 * math.log(t / (2 * math.pi)) - t / 2 - math.pi / 8 + 1 / (48 * t) + 7 / (5760 * t ** 3)
    return (complex(math.cos(theta), math.sin(theta)) * zeta(complex(0.5, t))).real


def zeros_on_line(count):
    found, t, step = [], 10.0, 0.1
    while len(found) < count:
        a, b = t, t + step
        if hardy_z(a) * hardy_z(b) < 0:
            for _ in range(50):
                m = (a + b) / 2
                a, b = (a, m) if hardy_z(a) * hardy_z(m) <= 0 else (m, b)
            found.append((a + b) / 2)
        t += step
    return found


def sieve(n):
    p = primes(n)
    return {"say": f"jusqu'à {fr(n)}, il reste {fr(len(p))} nombres premiers", "show": f"π({fr(n)}) = {fr(len(p))}",
            "values": {"count": [fr(len(p))]}, "data": {"primes": p}}


def basel_sum(terms):
    rows, total = [], 0.0
    for n in range(1, terms + 1):
        total += 1 / n ** 2
        rows.append([n, fr(1 / n ** 2, 4), fr(total, 4)])
    limit = math.pi ** 2 / 6
    return {"say": f"après {fr(terms)} termes, la somme vaut environ {fr(total, 2)} ; elle s'approche de pi au carré sur six, environ {fr(limit, 2)}",
            "show": f"1 + 1/4 + 1/9 + … + 1/{fr(terms ** 2)} ≈ {fr(total, 4)}  →  π²/6 ≈ {fr(limit, 4)}",
            "values": {"sum": [fr(total, d) for d in (4, 3, 2)]}, "data": {"columns": ["n", "1/n²", "somme"], "rows": rows[:6] + rows[6:][-2:]}}


def euler_product(factors):
    p = primes(100)[:factors]
    rows, product = [], 1.0
    for q in p:
        product *= 1 / (1 - q ** -2)
        rows.append([q, fr(1 / (1 - q ** -2), 4), fr(product, 4)])
    return {"say": f"avec les nombres premiers jusqu'à {p[-1]}, le produit vaut environ {fr(product, 2)} ; la somme des inverses des carrés vaut environ {fr(math.pi ** 2 / 6, 2)}",
            "show": " × ".join(f"1/(1−1/{q}²)" for q in p[:4]) + (" × …" if factors > 4 else "") + f" ≈ {fr(product, 4)}",
            "values": {"product": [fr(product, d) for d in (4, 3, 2)]}, "data": {"columns": ["p", "facteur", "produit"], "rows": rows}}


def prime_count(x):
    count, rough, fine = len(primes(x)), x / math.log(x), li(x)
    return {"say": f"jusqu'à {fr(x)}, il y a {fr(count)} nombres premiers ; x divisé par le logarithme de x annonce {fr(round(rough))}, et l'intégrale logarithmique {fr(round(fine))}",
            "show": f"π({fr(x)}) = {fr(count)} ;  x/ln x ≈ {fr(round(rough))} ;  li(x) ≈ {fr(round(fine))}",
            "values": {"count": [fr(count)]}, "data": {"count": count, "x_over_log": round(rough, 1), "li": round(fine, 1)}}


def zeta_zeros(count):
    found = zeros_on_line(count)
    return {"say": f"le premier zéro non trivial est à la hauteur {fr(found[0], 2)} sur la droite critique",
            "show": "   ".join(f"½ + {fr(t, 2)} i" for t in found), "values": {"first": [fr(found[0], d) for d in (2, 1)] + ["14"]},
            "data": {"heights": [round(t, 4) for t in found]}}


def percentage_chain(start, up, down):
    middle = start * (1 + up / 100)
    end = middle * (1 - down / 100)
    return {"say": f"{fr(start)} augmenté de {fr(up)} pour cent donne {fr(round(middle, 2))}, puis baissé de {fr(down)} pour cent donne {fr(round(end, 2))}",
            "show": f"{fr(start)} × {fr(round(1 + up / 100, 4))} = {fr(round(middle, 2))} ;  × {fr(round(1 - down / 100, 4))} = {fr(round(end, 2))}",
            "values": {"end": [fr(round(end, 2))]}, "data": {"start": start, "middle": round(middle, 2), "end": round(end, 2)}}


# ---- economics
def compound_interest(capital, rate, years):
    final, simple = capital * (1 + rate / 100) ** years, capital * (1 + rate / 100 * years)
    return {"say": f"{fr(capital)} euros placés à {fr(rate)} pour cent deviennent {fr(round(final))} euros en {fr(years)} ans",
            "show": f"{fr(capital)} × (1 + {fr(rate)} %)^{years} ≈ {fr(round(final))} €", "values": {"final": [fr(round(final))]},
            "data": {"final": round(final, 2), "without_compounding": round(simple, 2),
                     "by_year": [round(capital * (1 + rate / 100) ** y, 2) for y in range(years + 1)]}}


def purchasing_power(amount, inflation, years):
    left = amount / (1 + inflation / 100) ** years
    return {"say": f"avec {fr(inflation)} pour cent d'inflation par an, {fr(amount)} euros n'achètent plus, au bout de {fr(years)} ans, que l'équivalent de {fr(round(left))} euros d'aujourd'hui",
            "show": f"{fr(amount)} / (1 + {fr(inflation)} %)^{years} ≈ {fr(round(left))} €", "values": {"left": [fr(round(left))]},
            "data": {"by_year": [round(amount / (1 + inflation / 100) ** y, 2) for y in range(years + 1)]}}


# ---- physics
def free_fall(height):
    t = math.sqrt(2 * height / 9.81)
    v = 9.81 * t
    return {"say": f"sans l'air, une chute de {fr(height)} mètres dure {fr(t, 1)} secondes et finit à {fr(v, 1)} mètres par seconde",
            "show": f"t = √(2h/g) ≈ {fr(t, 1)} s ;  v = g·t ≈ {fr(v, 1)} m/s", "values": {"time": [fr(t, 1)]},
            "data": {"time_s": round(t, 2), "speed_m_s": round(v, 2)}}


def pendulum(length):
    period = 2 * math.pi * math.sqrt(length / 9.81)
    return {"say": f"un pendule de {fr(length)} mètre{'s' if length >= 2 else ''} fait un aller-retour en {fr(period, 1)} secondes",
            "show": f"T = 2π√(L/g) ≈ {fr(period, 1)} s", "values": {"period": [fr(period, 1)]}, "data": {"period_s": round(period, 3)}}


# ---- electronics
def ohm_current(voltage, resistance):
    ma = voltage / resistance * 1000
    return {"say": f"{fr(voltage)} V divisés par {fr(resistance)} Ω donnent {fr(round(ma, 1))} mA",
            "show": f"I = U/R = {fr(voltage)} V / {fr(resistance)} Ω ≈ {fr(round(ma, 1))} mA", "values": {"current": [fr(round(ma, 1))]},
            "data": {"current_mA": round(ma, 2)}}


def voltage_divider(voltage, r1, r2):
    out = voltage * r2 / (r1 + r2)
    return {"say": f"la tension de sortie vaut {fr(round(out, 2))} V",
            "show": f"Vs = {fr(voltage)} × {fr(r2)} / ({fr(r1)} + {fr(r2)}) ≈ {fr(round(out, 2))} V", "values": {"out": [fr(round(out, 2))]},
            "data": {"out_V": round(out, 3)}}


def rc_charge(voltage, resistance_kohm, capacitance_uf):
    tau = resistance_kohm * capacitance_uf
    v = voltage * (1 - math.exp(-1))
    return {"say": f"la constante de temps vaut {fr(round(tau, 1))} millisecondes : à ce moment, le condensateur atteint {fr(round(v, 2))} V",
            "show": f"τ = R·C = {fr(round(tau, 1))} ms ;  V(τ) ≈ {fr(round(v, 2))} V", "values": {"tau": [fr(round(tau, 1))]},
            "data": {"tau_ms": round(tau, 3), "v_tau": round(v, 3)}}


# id: (domains, what it shows, {input: (lowest, highest, whole number?)}, function)
CATALOG = {
    "sieve": (("math",), "the prime numbers up to n (Eratosthenes' sieve), and how many", {"n": (10, 200, True)}, sieve),
    "basel_sum": (("math",), "1 + 1/4 + 1/9 + ... term by term, towards pi squared over 6", {"terms": (3, 1000, True)}, basel_sum),
    "euler_product": (("math",), "Euler's product over the first primes, at s = 2", {"factors": (2, 10, True)}, euler_product),
    "prime_count": (("math",), "how many primes up to x, against x/ln x and li(x) (Gauss, Legendre)", {"x": (10, 1000000, True)}, prime_count),
    "zeta_zeros": (("math",), "the heights of the first non-trivial zeros of zeta on the critical line", {"count": (1, 10, True)}, zeta_zeros),
    "percentage_chain": (("math", "economics"), "a rise of up % then a fall of down %: not back to the start",
                         {"start": (1, 1000000, False), "up": (0, 500, False), "down": (0, 100, False)}, percentage_chain),
    "compound_interest": (("economics", "math"), "a capital at a yearly rate in %, interest on interest",
                          {"capital": (1, 10000000, False), "rate": (0.1, 30, False), "years": (1, 60, True)}, compound_interest),
    "purchasing_power": (("economics",), "what an amount still buys after years of inflation in %",
                         {"amount": (1, 10000000, False), "inflation": (0.1, 100, False), "years": (1, 60, True)}, purchasing_power),
    "free_fall": (("physics_math",), "a fall from a height in metres, without air", {"height": (0.5, 1000, False)}, free_fall),
    "pendulum": (("physics_math",), "the period of a pendulum of a length in metres, small swings", {"length": (0.05, 100, False)}, pendulum),
    "ohm_current": (("electronics", "physics_math"), "the current through a resistance in ohms",
                    {"voltage": (0.1, 400, False), "resistance": (1, 10000000, False)}, ohm_current),
    "voltage_divider": (("electronics",), "the output of a divider, taken across r2 (ohms)",
                        {"voltage": (0.1, 400, False), "r1": (1, 10000000, False), "r2": (1, 10000000, False)}, voltage_divider),
    "rc_charge": (("electronics",), "the time constant of a resistor (kilo-ohms) and a capacitor (microfarads)",
                  {"voltage": (0.1, 400, False), "resistance_kohm": (0.001, 10000, False), "capacitance_uf": (0.000001, 10000, False)}, rc_charge),
}


def compute(compute_id, inputs):
    """The result of one entry; ValueError says what is wrong with the request."""
    if compute_id not in CATALOG:
        raise ValueError(f"{compute_id!r} is not in the catalogue")
    _, _, bounds, function = CATALOG[compute_id]
    if not isinstance(inputs, dict) or set(inputs) != set(bounds):
        raise ValueError(f"{compute_id}: the inputs are {', '.join(bounds)}, got {inputs!r}")
    for name, (low, high, whole) in bounds.items():
        value = inputs[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high or (whole and value != int(value)):
            raise ValueError(f"{compute_id}: {name} must be a {'whole ' if whole else ''}number from {low} to {high}, got {value!r}")
    return function(**{k: int(v) if bounds[k][2] else v for k, v in inputs.items()})


def prompt_section(domain):
    """The catalogue as agent002 reads it; "" for a domain without any entry."""
    lines = [f'  {cid} {{{", ".join(f"{k}: {lo} to {hi}" for k, (lo, hi, _) in bounds.items())}}}: {what}'
             for cid, (domains, what, bounds, _) in CATALOG.items() if domain in domains]
    if not lines:
        return ""
    return ('\nWORKED EXAMPLES: a program can work these out exactly. When one of them shows what a beat teaches, add to your answer '
            f'"computed": [{{"beat": <the beat\'s place, from 1>, "compute_id": "...", "inputs": {{...}}}}] ({MAX_COMPUTED} at most, each compute_id once, small '
            "values easy to follow, none when nothing fits). Never write a result yourself:\n" + "\n".join(lines) + "\n")


def resolve(requests, beats):
    """(the requests worked out, why the others were dropped). `beats`: how many beats the outline has."""
    done, dropped = [], []
    for request in requests if isinstance(requests, list) else []:
        try:
            if not isinstance(request, dict) or isinstance(request.get("beat"), bool) or request.get("beat") not in range(1, beats + 1):
                raise ValueError(f"no such beat: {request!r}"[:200])
            if any(d["compute_id"] == request.get("compute_id") for d in done):
                raise ValueError(f"{request.get('compute_id')} is already worked out for another beat: the same count told twice bores")
            if len(done) == MAX_COMPUTED:
                raise ValueError(f"more than {MAX_COMPUTED} examples")
            done.append({"beat": int(request["beat"]), "compute_id": request.get("compute_id"), "inputs": request.get("inputs"),
                         "result": compute(request.get("compute_id"), request.get("inputs"))})
        except (ValueError, TypeError) as exc:
            dropped.append(str(exc))
    return done, dropped


# ---- is the result said?
UNITS = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit "
         "dix-neuf").split()
TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 8: "quatre-vingt"}


def in_words(n):
    """A whole number from 0 to 999 999 in French words."""
    if n < 20:
        return UNITS[n]
    if n < 100:
        ten, unit = divmod(n, 10)
        if ten in (7, 9):
            ten, unit = ten - 1, unit + 10
        if unit == 0:
            return TENS[ten] + ("s" if ten == 8 else "")
        return TENS[ten] + (" et " if unit in (1, 11) and ten != 8 else "-") + UNITS[unit]
    big, rest, word = (*divmod(n, 1000), "mille") if n >= 1000 else (*divmod(n, 100), "cent")
    head = word if big == 1 else f"{in_words(big)} {word}" + ("s" if word == "cent" and not rest else "")
    return head + (f" {in_words(rest)}" if rest else "")


def spoken_forms(figure):
    """A figure as the narration may write it: "1,64" -> "1,64", "un virgule soixante-quatre", "un virgule six quatre";
    "2,0" -> "2" and "deux" too."""
    if "," in figure and figure.endswith("0"):
        return [figure] + spoken_forms(figure.rstrip("0").rstrip(","))
    whole, _, decimals = figure.replace(" ", "").replace("−", "").partition(",")
    forms = [figure.replace(" ", "")]
    if len(whole) <= 6:
        head = in_words(int(whole))
        if not decimals:
            return forms + [head]
        zeros = len(decimals) - len(decimals.lstrip("0"))
        grouped = " ".join(["zéro"] * zeros + ([in_words(int(decimals))] if int(decimals) else []))
        forms += [f"{head} virgule {grouped}", f"{head} virgule " + " ".join(in_words(int(d)) for d in decimals)]
    return forms


def flat(text):
    """Text compared without spaces inside figures, nor hyphens, nor capitals."""

    text = re.sub(r"(?<=\d)[   ](?=\d{3}(?!\d))", "", str(text or "")).lower().replace("-", " ")
    return f" {' '.join(re.sub(r'(?<![0-9])[,.;:!?]|[.,;:!?](?![0-9])', ' ', text).split())} "


def unsaid(computed, texts):
    """The worked examples whose result is in none of the narration texts."""
    said = flat(" ".join(str(t or "") for t in texts))
    out = []
    for item in computed or []:
        forms = [flat(f) for figures in item["result"]["values"].values() for figure in figures for f in spoken_forms(figure)]
        if not any(f in said for f in forms):
            out.append(f'the worked example of beat {item["beat"]} is not said: « {item["result"]["say"]} » (its figure as given)')
    return out
