"""
Signals worked out exactly, here in Python (the page only draws them): the roadmap's P2 instruments (2026-12-05).

  FUNCTION_GENERATOR  a waveform generator (GBF): {"wave": "sine" | "square" | "triangle" | "sawtooth" | "dc",
                      "frequency": 1000, "amplitude": 2 (peak volts), "offset": 0}; ports out, ground
  OSCILLOSCOPE        a two-channel scope: {"time_div": 0.0005, "ch1": <signal>, "ch2": <signal>}; a signal is
                      {"wave": ..., "frequency", "amplitude", "offset"} or {"source": "<FUNCTION_GENERATOR id>"}, or
                      {"wave": "charge" | "discharge", "amplitude": 5, "tau": 0.001} (an RC step), each with an
                      optional "filter": {"type": "lowpass" | "highpass", "fc": 1000} (a first-order RC filter, its
                      output in steady state, simulated exactly), "volt_div", "label"; ports ch1, ch2, ground
  BODE_PLOT           a filter's frequency response: {"filter": "lowpass" | "highpass" | "bandpass", "fc": 1000,
                      "order": 1 | 2, "q": 0.707, "phase": true}: the gain in dB and the phase on a log axis
  TIMING_DIAGRAM      logic signals step by step: {"steps": 16, "signals": [{"name": "CLK", "clock": 2},
                      {"name": "D", "bits": "0011..."}, {"name": "Q", "dff": {"d": "D", "clk": "CLK"}},
                      {"name": "Q2", "toggle": "CLK"}, {"name": "S", "gate": "and", "inputs": ["A", "B"]}]}
  SPECTRUM            a periodic signal's harmonics (its Fourier series, exact) and the signal rebuilt from the first
                      ones: {"wave": "square", "frequency": 1000, "amplitude": 1, "harmonics": 9} or {"source": "<id>"},
                      with an optional first-order "filter" (the harmonics after it)
  an RLC step         a scope channel {"wave": "rlc", "amplitude": 5, "r": 10, "l": 0.01, "c": 1e-6}: the capacitor's
                      voltage of a series RLC switched on (under-, critically or over-damped, exact)
  NE555               {"mode": "astable", "r1": 1000, "r2": 10000, "c": 1e-7}: its frequency and duty cycle
                      (f = 1,44 / ((R1 + 2 R2) C)); monostable: T = 1,1 R1 C

Every *_problem(state) says why a state is wrong (for the schema), or None.
"""

import math

import numpy as np

WAVES = ("sine", "square", "triangle", "sawtooth", "dc")
STEPS = ("charge", "discharge")
FILTERS = ("lowpass", "highpass")
BODE_FILTERS = ("lowpass", "highpass", "bandpass")
GATES = {"and": 2, "or": 2, "xor": 2, "nand": 2, "nor": 2, "not": 1}
SCREEN = (10, 8)                 # an oscilloscope's divisions across, up
SAMPLES = 500
TIMING_STEPS = (4, 32)
TIMING_SIGNALS = 6
WAVE_NAMES = {"sine": "Sinus", "square": "Carré", "triangle": "Triangle", "sawtooth": "Dent de scie", "dc": "Continu"}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


# ---------- French figures ----------
PREFIXES = ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"))


def si(value, unit, digits=3):
    """1500, "Hz" -> "1,5 kHz"; 0.0005, "s" -> "500 µs" (French decimal comma)."""
    if value == 0:
        return f"0 {unit}"
    for factor, prefix in PREFIXES:
        if abs(value) >= factor * 0.9999:
            break
    scaled = value / factor
    text = f"{scaled:.{digits}g}"
    if "e" in text:
        text = f"{scaled:.0f}"
    return f"{text.replace('.', ',')} {prefix}{unit}"


# ---------- waveforms ----------
def signal_problem(sig, generators=(), where="signal"):
    if not isinstance(sig, dict):
        return f'{where}: {{"wave": "sine", "frequency": 1000, "amplitude": 2}} or {{"source": "<FUNCTION_GENERATOR id>"}}'
    if "source" in sig:
        if generators is not None and sig["source"] not in generators:
            return f'{where} "source": the id of a FUNCTION_GENERATOR of this scene, got {sig["source"]!r}'
        rest = sig
    else:
        rest = sig
        wave = sig.get("wave", "sine")
        if wave not in WAVES + STEPS + ("rlc",):
            return f'{where} "wave": one of {list(WAVES + STEPS + ("rlc",))}, got {wave!r}'
        if wave == "rlc":
            if not all(_num(sig.get(k)) and sig[k] > 0 for k in ("r", "l", "c")):
                return f'{where}: an "rlc" step needs "r" (Ω), "l" (H) and "c" (F), all above 0'
        elif wave in STEPS:
            if not (_num(sig.get("tau")) and sig["tau"] > 0):
                return f'{where}: a "{wave}" needs "tau", the time constant R·C in seconds (0.001 for 1 ms)'
        elif wave != "dc" and not (_num(sig.get("frequency", 1000)) and 0 < sig.get("frequency", 1000) <= 1e9):
            return f'{where} "frequency": in Hz, above 0, got {sig.get("frequency")!r}'
        for key in ("amplitude", "offset"):
            if key in sig and not (_num(sig[key]) and abs(sig[key]) <= 1000):
                return f'{where} "{key}": volts (a number), got {sig[key]!r}'
    flt = rest.get("filter")
    if flt is not None and not (isinstance(flt, dict) and flt.get("type") in FILTERS and _num(flt.get("fc")) and flt["fc"] > 0):
        return f'{where} "filter": {{"type": "lowpass" | "highpass", "fc": <cutoff in Hz>}}, got {flt!r}'
    if "volt_div" in rest and not (_num(rest["volt_div"]) and rest["volt_div"] > 0):
        return f'{where} "volt_div": volts per division, above 0'
    if rest.get("label") is not None and not (isinstance(rest["label"], str) and len(rest["label"]) <= 24):
        return f'{where} "label": a short name (24 characters at most)'
    return None


def generator_problem(state):
    sig = {k: state[k] for k in ("wave", "frequency", "amplitude", "offset") if k in state}
    if state.get("wave", "sine") in STEPS:
        return 'FUNCTION_GENERATOR "wave": one of ' + str(list(WAVES))
    return signal_problem(sig, where="FUNCTION_GENERATOR")


def resolve(sig, generators):
    """A channel's signal with its generator's settings filled in."""
    if "source" in sig:
        gen = generators.get(sig["source"]) or {}
        base = {k: gen[k] for k in ("wave", "frequency", "amplitude", "offset") if k in gen}
        return {**base, **{k: v for k, v in sig.items() if k != "source"}}
    return dict(sig)


def raw_wave(sig, t):
    """The waveform's volts at times t (s): periodic waves start at 0 going up, at t = 0."""
    wave, a, off = sig.get("wave", "sine"), float(sig.get("amplitude", 1)), float(sig.get("offset", 0))
    if wave == "rlc":
        return off + a * rlc_step(sig, np.maximum(t, 0))
    if wave == "charge":
        return off + a * (1 - np.exp(-np.maximum(t, 0) / sig["tau"]))
    if wave == "discharge":
        return off + a * np.exp(-np.maximum(t, 0) / sig["tau"])
    if wave == "dc":
        return np.full_like(t, off + a)
    phase = (t * float(sig.get("frequency", 1000))) % 1.0
    if wave == "sine":
        y = np.sin(2 * np.pi * phase)
    elif wave == "square":
        y = np.where(phase < 0.5, 1.0, -1.0)
    elif wave == "triangle":
        y = np.where(phase < 0.25, 4 * phase, np.where(phase < 0.75, 2 - 4 * phase, 4 * phase - 4))
    else:                                   # sawtooth: from -1 up to 1 each period
        y = np.where(phase < 0.5, 2 * phase, 2 * phase - 2)
    return off + a * y


def filtered(sig, t):
    """The signal at times t, through its first-order RC filter when it has one: simulated from rest over many
    time constants and periods (exact discretisation of dv/dt = (vin - v) / RC), so the steady state is shown."""
    flt = sig.get("filter")
    if not flt:
        return raw_wave(sig, t)
    if sig.get("wave", "sine") == "sine":         # a sine: exactly A·G sin(ωt + φ), G = 1 / √(1 + x²), φ = −atan x
        x = float(sig.get("frequency", 1000)) / float(flt["fc"])
        h = 1 / (1 + 1j * x) if flt["type"] == "lowpass" else 1j * x / (1 + 1j * x)
        a, off = float(sig.get("amplitude", 1)), float(sig.get("offset", 0))
        w = 2 * np.pi * float(sig.get("frequency", 1000))
        return (off if flt["type"] == "lowpass" else 0) + a * abs(h) * np.sin(w * t + np.angle(h))
    tau = 1 / (2 * np.pi * float(flt["fc"]))
    span = t[-1] - t[0]
    period = 1 / float(sig.get("frequency", 1000)) if sig.get("wave", "sine") in ("sine", "square", "triangle", "sawtooth") else span
    settle = max(10 * tau, 4 * period)
    settle = math.ceil(settle / period) * period if sig.get("wave", "sine") in WAVES else settle
    dt = min(span / SAMPLES, tau / 20, period / 200)
    n_settle = int(settle / dt)
    n_show = int(math.ceil(span / dt)) + 1
    times = t[0] - n_settle * dt + dt * np.arange(n_settle + n_show)
    vin = raw_wave(sig, times)
    alpha = 1 - math.exp(-dt / tau)
    out = np.empty_like(vin)
    v = float(vin[0])
    for i, x in enumerate(vin):
        v += (x - v) * alpha
        out[i] = v
    low = out if flt["type"] == "lowpass" else vin - out
    return np.interp(t, times, low)


def nice_div(peak):
    """A 1-2-5 volts per division so that ±peak fills about 3 of the 4 divisions over the middle."""
    target = max(peak, 1e-3) / 3
    exp = math.floor(math.log10(target))
    for m in (1, 2, 5, 10):
        if m * 10 ** exp >= target:
            return m * 10 ** exp
    return 10 ** (exp + 1)


def rlc_numbers(sig):
    """(α, ω0, regime) of a series RLC: α = R / 2L, ω0 = 1 / √(LC)."""
    r, l, c = float(sig["r"]), float(sig["l"]), float(sig["c"])
    alpha, w0 = r / (2 * l), 1 / math.sqrt(l * c)
    regime = "under" if alpha < w0 * 0.999 else "critical" if alpha <= w0 * 1.001 else "over"
    return alpha, w0, regime


def rlc_step(sig, t):
    """The capacitor's voltage of a series RLC switched onto 1 V at t = 0 (from rest), exactly."""
    alpha, w0, regime = rlc_numbers(sig)
    if regime == "under":
        wd = math.sqrt(w0 ** 2 - alpha ** 2)
        return 1 - np.exp(-alpha * t) * (np.cos(wd * t) + alpha / wd * np.sin(wd * t))
    if regime == "critical":
        return 1 - (1 + alpha * t) * np.exp(-alpha * t)
    root = math.sqrt(alpha ** 2 - w0 ** 2)
    s1, s2 = -alpha + root, -alpha - root
    return 1 + (s2 * np.exp(s1 * t) - s1 * np.exp(s2 * t)) / (s1 - s2)


def nice_floor(value):
    """The largest 1-2-5 step not above value."""
    exp = math.floor(math.log10(value))
    return max(m * 10 ** exp for m in (1, 2, 5) if m * 10 ** exp <= value * 1.0001)


def nice_time_div(sigs):
    for s in sigs:
        if s.get("wave") == "rlc":
            alpha, w0, regime = rlc_numbers(s)
            span = min(5 / alpha, 4 * 2 * math.pi / math.sqrt(w0 ** 2 - alpha ** 2)) if regime == "under" else 6 / alpha
            if regime == "over":
                span = 6 / (alpha - math.sqrt(alpha ** 2 - w0 ** 2))
            return nice_floor(span / 10)
        if s.get("wave") in STEPS:
            return nice_div(s["tau"] * 5 / 10 * 3)        # about five time constants across
        if s.get("wave", "sine") != "dc":
            return nice_div(2 / float(s.get("frequency", 1000)) / 10 * 3)   # about two periods across
    return 1e-3


# ---------- the oscilloscope ----------
def scope_problem(state, generators=None):
    if "time_div" in state and not (_num(state["time_div"]) and 0 < state["time_div"] <= 100):
        return 'OSCILLOSCOPE "time_div": seconds per division (0.0005 for 0,5 ms), got ' + repr(state["time_div"])
    if not any(k in state for k in ("ch1", "ch2")):
        return 'OSCILLOSCOPE needs "ch1" (and "ch2"): {"wave": "sine", "frequency": 1000, "amplitude": 2} or {"source": "<generator id>"}'
    for ch in ("ch1", "ch2"):
        if ch in state:
            problem = signal_problem(state[ch], generators, f"OSCILLOSCOPE {ch}")
            if problem:
                return problem
    return None


def zero_crossings(t, y, level):
    """Times y crosses `level` going up."""
    up = np.nonzero((y[:-1] < level) & (y[1:] >= level))[0]
    return [float(t[i] + (t[i + 1] - t[i]) * (level - y[i]) / (y[i + 1] - y[i])) for i in up]


def scope_data(state, generators):
    """The traces in divisions (x 0..10, y -4..4 from the middle), the readouts and the measures (cursors)."""
    sigs = {ch: resolve(state[ch], generators) for ch in ("ch1", "ch2") if ch in state}
    time_div = float(state.get("time_div") or nice_time_div(list(sigs.values())))
    t = np.linspace(0, time_div * SCREEN[0], SAMPLES)
    out = {"time_div": time_div, "time_text": f"{si(time_div, 's')}/div", "traces": [], "measures": {}}
    values = {ch: filtered(sig, t) for ch, sig in sigs.items()}
    # one scale for both channels (an output compared with its input: never drawn bigger by its own scale)
    # a step (a charge, an RLC switched on) stays above 0 V: its 0 V moved down to 3,5 divisions under the middle, as
    # one turns a scope's position knob, so that it fills the screen
    peaks = [float(max(abs(y.max()), abs(y.min()), 1e-3)) for y in values.values()]
    one_sided = all(float(y.min()) >= -1e-6 * p for y, p in zip(values.values(), peaks)) and \
        any(s.get("wave") in STEPS + ("rlc",) for s in sigs.values())
    common = nice_div(max(peaks) * 3 / 7) if one_sided else nice_div(max(peaks))
    zero = -3.5 if one_sided else 0.0
    for ch, sig in sigs.items():
        y = values[ch]
        vdiv = float(sig.get("volt_div") or common)
        pts = [[round(float(x / time_div), 3), round(float(np.clip(zero + v / vdiv, -4.4, 4.4)), 3)] for x, v in zip(t, y)]
        out["traces"].append({"ch": ch, "points": pts, "volt_div": vdiv, "label": str(sig.get("label") or ""), "zero": zero,
                              "text": f"{ch.upper()} {si(vdiv, 'V')}/div"})
    first = "ch1" if "ch1" in values else "ch2"
    y, sig, vdiv = values[first], sigs[first], out["traces"][0]["volt_div"]
    hi, lo = float(y.max()), float(y.min())
    out["measures"]["amplitude"] = {"h": [round(hi / vdiv, 3), round(lo / vdiv, 3)],
                                    "text": f"ΔV = {si(hi - lo, 'V')} (crête à crête)"}
    mid = (hi + lo) / 2
    ups = zero_crossings(t, y, mid)
    if len(ups) >= 2:
        # a periodic wave's period is its generator's (exact), the crossings only place the cursors
        T = 1 / float(sig["frequency"]) if sig.get("wave", "sine") in WAVES[:4] and "frequency" in sig else ups[1] - ups[0]
        ups = [ups[0], ups[0] + T]
        out["measures"]["period"] = {"v": [round(ups[0] / time_div, 3), round(ups[1] / time_div, 3)],
                                     "text": f"Δt = T = {si(T, 's')}  →  f = {si(1 / T, 'Hz')}"}
    if sig.get("wave") == "rlc":
        alpha, w0, regime = rlc_numbers(sig)
        q = 1 / (2 * alpha / w0) if alpha else float("inf")
        a = float(sig.get("amplitude", 1))
        if regime == "under":
            wd = math.sqrt(w0 ** 2 - alpha ** 2)
            over = math.exp(-alpha * math.pi / wd)
            out["measures"]["period"] = {"v": [round(math.pi / wd / time_div, 3), round(3 * math.pi / wd / time_div, 3)],
                                         "text": f"pseudo-période T = {si(2 * math.pi / wd, 's')} · Q = {q:.2g}".replace(".", ",")}
            out["measures"]["amplitude"] = {"h": [round(a / vdiv, 3), round(a * (1 + over) / vdiv, 3)],
                                            "text": f"dépassement : {100 * over:.0f} % de {si(a, 'V')}"}
        else:
            out["measures"]["regime"] = {"text": ("régime critique" if regime == "critical" else "régime apériodique")
                                         + f" · Q = {q:.2g}".replace(".", ",")}
    if _num(sig.get("c")) and sig.get("wave") in STEPS + ("rlc",):
        v = float(sig.get("amplitude", 1)) if sig.get("wave") != "discharge" else float(sig.get("amplitude", 1))
        out["measures"]["energy"] = {"h": [round(v / vdiv, 3)],
                                     "text": f"E = ½ C U² = {si(0.5 * float(sig['c']) * v ** 2, 'J')} ({si(float(sig['c']), 'F')}, {si(v, 'V')})"}
    if sig.get("wave") in STEPS:
        tau = float(sig["tau"])
        a, off = float(sig.get("amplitude", 1)), float(sig.get("offset", 0))
        level = off + a * (1 - math.exp(-1)) if sig["wave"] == "charge" else off + a * math.exp(-1)
        out["measures"]["tau"] = {"v": [0, round(tau / time_div, 3)], "h": [round(level / vdiv, 3)],
                                  "text": f"τ = {si(tau, 's')} : {'63' if sig['wave'] == 'charge' else '37'} % de {si(a, 'V')}"}
    if "ch1" in values and "ch2" in values and sigs["ch1"].get("wave", "sine") in WAVES[:4]:
        y2 = values["ch2"]
        u1 = zero_crossings(t, values["ch1"], (values["ch1"].max() + values["ch1"].min()) / 2)
        u2 = zero_crossings(t, y2, (y2.max() + y2.min()) / 2)
        if u1 and u2:
            T = 1 / float(sigs["ch1"].get("frequency", 1000))
            later = [u for u in u2 if u >= u1[0] - 1e-12] or u2
            lag = (later[0] - u1[0]) % T
            if lag > T / 2:
                lag -= T
            same = sigs["ch1"].get("wave", "sine") == "sine" and sigs["ch2"].get("wave", "sine") == "sine" and \
                sigs["ch2"].get("frequency") == sigs["ch1"].get("frequency") and not sigs["ch1"].get("filter")
            if same and sigs["ch2"].get("filter"):        # exactly: the filter's own phase
                xf = float(sigs["ch2"]["frequency"]) / float(sigs["ch2"]["filter"]["fc"])
                phi = -math.atan(xf) if sigs["ch2"]["filter"]["type"] == "lowpass" else math.pi / 2 - math.atan(xf)
                lag = -phi / (2 * math.pi) * T
            out["measures"]["phase"] = {"v": [round(u1[0] / time_div, 3), round((u1[0] + lag) / time_div, 3)],
                                        "text": f"Δt = {si(abs(lag), 's')}  →  φ = {-360 * lag / T:.0f}°".replace(".", ",")}
            out["measures"]["gain"] = {"text": f"Vs / Ve = {(y2.max() - y2.min()) / (values['ch1'].max() - values['ch1'].min()):.2f}".replace(".", ",")}
    for m in out["measures"].values():          # the horizontal cursors from the moved 0 V
        if "h" in m:
            m["h"] = [round(v + zero, 3) for v in m["h"]]
    return out


def generator_data(state):
    wave = state.get("wave", "sine")
    a, f, off = float(state.get("amplitude", 1)), float(state.get("frequency", 1000)), float(state.get("offset", 0))
    icon = raw_wave({"wave": wave, "frequency": 1, "amplitude": 1}, np.linspace(0, 2, 81))
    return {"wave": wave, "wave_text": WAVE_NAMES[wave], "freq_text": "" if wave == "dc" else si(f, "Hz"),
            "amp_text": f"{si(2 * a, 'V')} c-c" if wave != "dc" else si(a + off, "V"),
            "offset_text": f"offset {si(off, 'V')}" if off and wave != "dc" else "",
            "icon": [[round(i / 40, 3), round(float(v), 3)] for i, v in enumerate(icon)]}


# ---------- Bode ----------
def bode_params(state):
    """(fc, order, q): given, or from the parts: "r" and "c" an RC (fc = 1 / 2πRC, order 1); "r", "l" and "c" a series
    RLC (f0 = 1 / 2π√(LC), Q = √(L/C) / R, order 2: the output across C a low-pass, across L a high-pass, across R a
    band-pass)."""
    r, l, c = (state.get(k) for k in ("r", "l", "c"))
    if all(_num(v) and v > 0 for v in (r, l, c)):
        return 1 / (2 * math.pi * math.sqrt(l * c)), 2, math.sqrt(l / c) / r
    if all(_num(v) and v > 0 for v in (r, c)) and l is None:
        return 1 / (2 * math.pi * r * c), 1, 0.707
    kind = state.get("filter")
    return state.get("fc"), state.get("order", 2 if kind == "bandpass" else 1), state.get("q", 0.707 if kind != "bandpass" else 2)


def bode_problem(state):
    if state.get("filter") not in BODE_FILTERS:
        return f'BODE_PLOT "filter": one of {list(BODE_FILTERS)}, got {state.get("filter")!r}'
    for k in ("r", "l", "c"):
        if k in state and not (_num(state[k]) and state[k] > 0):
            return f'BODE_PLOT "{k}": ohms for r, henries for l, farads for c, above 0'
    if "l" in state and not ("r" in state and "c" in state):
        return 'BODE_PLOT: a series RLC needs "r", "l" and "c"'
    if "r" in state and "c" in state:
        if state["filter"] == "bandpass" and "l" not in state:
            return 'BODE_PLOT: a band-pass needs "r", "l" and "c" (a series RLC)'
        return None
    if not (_num(state.get("fc")) and 0 < state["fc"] <= 1e9):
        return 'BODE_PLOT "fc": the cutoff (or centre) frequency in Hz, got ' + repr(state.get("fc"))
    order = state.get("order", 2 if state["filter"] == "bandpass" else 1)
    if order not in (1, 2) or (state["filter"] == "bandpass" and order != 2):
        return 'BODE_PLOT "order": 1 or 2 (a band-pass is of order 2)'
    if "q" in state and not (_num(state["q"]) and 0.1 <= state["q"] <= 50):
        return 'BODE_PLOT "q": the quality factor, 0.1 to 50'
    return None


def response(kind, order, q, x):
    """H(j x), x = f / fc."""
    jx = 1j * x
    if order == 1:
        return 1 / (1 + jx) if kind == "lowpass" else jx / (1 + jx)
    den = 1 - x ** 2 + jx / q
    return {"lowpass": 1 / den, "highpass": -x ** 2 / den, "bandpass": (jx / q) / den}[kind]


def bode_data(state, width, height):
    kind = state["filter"]
    fc, order, q = bode_params(state)
    fc, q = float(fc), float(q)
    f_lo = 10 ** math.floor(math.log10(fc) - 2)
    f_hi = 10 ** math.ceil(math.log10(fc) + 2)
    f = np.logspace(math.log10(f_lo), math.log10(f_hi), 300)
    h = response(kind, order, q, f / fc)
    gain = 20 * np.log10(np.abs(h))
    phase = np.degrees(np.unwrap(np.angle(h)))
    if kind == "highpass" and order == 2:
        phase = phase - 360 * np.round(phase[-1] / 360)
    lx = np.log10(f / fc)
    asym = {"lowpass": np.minimum(0, -20 * order * lx), "highpass": np.minimum(0, 20 * order * lx),
            "bandpass": -20 * math.log10(q) - 20 * np.abs(lx)}[kind]
    g_top = max(5, math.ceil((gain.max() + 3) / 10) * 10)
    g_bot = max(-80, min(-20, math.floor(gain.min() / 20) * 20))
    p_top, p_bot = math.ceil(phase.max() / 45) * 45, math.floor(phase.min() / 45) * 45
    if p_top == p_bot:
        p_top += 45
    show_phase = state.get("phase", True) is not False
    at_fc = response(kind, order, q, 1.0)
    return {"filter": kind, "fc": fc, "order": order, "phase_shown": show_phase,
            "f": [round(float(v), 6) for v in f], "gain": [round(float(v), 3) for v in gain],
            "phase": [round(float(v), 2) for v in phase], "asym": [round(float(v), 3) for v in asym],
            "f_range": [f_lo, f_hi], "decades": [si(10 ** d, "Hz", 2) for d in range(int(math.log10(f_lo)), int(math.log10(f_hi)) + 1)],
            "g_range": [g_bot, g_top], "p_range": [p_bot, p_top],
            "fc_text": f"{'f₀' if kind == 'bandpass' else 'fc'} = {si(fc, 'Hz')}",
            "fc_gain": round(20 * math.log10(abs(at_fc)), 2), "fc_phase": round(math.degrees(np.angle(at_fc)), 1),
            "parts_text": (f"R = {si(state['r'], 'Ω')}, L = {si(state['l'], 'H')}, C = {si(state['c'], 'F')} · Q = {q:.2g}".replace(".", ",")
                           if "l" in state else f"R = {si(state['r'], 'Ω')}, C = {si(state['c'], 'F')}" if "r" in state else ""),
            "slope_text": f"{-20 * order if kind == 'lowpass' else 20 * order} dB/décade" if kind != "bandpass" else "±20 dB/décade",
            "name": {"lowpass": "Passe-bas", "highpass": "Passe-haut", "bandpass": "Passe-bande"}[kind] + f" (ordre {order})"}


# ---------- timing diagrams ----------
def timing_problem(state):
    steps = state.get("steps", 16)
    if not (isinstance(steps, int) and TIMING_STEPS[0] <= steps <= TIMING_STEPS[1]):
        return f'TIMING_DIAGRAM "steps": {TIMING_STEPS[0]} to {TIMING_STEPS[1]} time steps, got {steps!r}'
    signals = state.get("signals")
    if not (isinstance(signals, list) and 1 <= len(signals) <= TIMING_SIGNALS):
        return f'TIMING_DIAGRAM "signals": 1 to {TIMING_SIGNALS} signals'
    names = []
    for s in signals:
        if not (isinstance(s, dict) and isinstance(s.get("name"), str) and 0 < len(s["name"]) <= 8):
            return f'TIMING_DIAGRAM signal {s!r}: each has a short "name" (8 characters at most)'
        kinds = [k for k in ("clock", "bits", "dff", "toggle", "gate") if k in s]
        if len(kinds) != 1:
            return f'TIMING_DIAGRAM {s["name"]}: exactly one of "clock", "bits", "dff", "toggle", "gate"'
        k = kinds[0]
        if k == "clock" and not (isinstance(s["clock"], int) and 2 <= s["clock"] <= steps and s["clock"] % 2 == 0):
            return f'TIMING_DIAGRAM {s["name"]} "clock": its period in steps, an even number (2, 4...)'
        if k == "bits" and not (isinstance(s["bits"], str) and s["bits"] and set(s["bits"]) <= {"0", "1"} and len(s["bits"]) <= steps):
            return f'TIMING_DIAGRAM {s["name"]} "bits": a string of 0 and 1, one per step ({steps} at most)'
        if k == "dff" and not (isinstance(s["dff"], dict) and s["dff"].get("d") in names and s["dff"].get("clk") in names):
            return f'TIMING_DIAGRAM {s["name"]} "dff": {{"d": "<an earlier signal>", "clk": "<an earlier signal>"}}'
        if k == "toggle" and s["toggle"] not in names:
            return f'TIMING_DIAGRAM {s["name"]} "toggle": the name of an earlier signal (its clock)'
        if k == "gate":
            n = GATES.get(s["gate"])
            if n is None or not (isinstance(s.get("inputs"), list) and len(s["inputs"]) == n and all(i in names for i in s["inputs"])):
                return f'TIMING_DIAGRAM {s["name"]} "gate": one of {list(GATES)} with "inputs": the names of {n or 2} earlier signals'
        names.append(s["name"])
    if len(set(names)) != len(names):
        return "TIMING_DIAGRAM: two signals with the same name"
    return None


def timing_levels(state):
    """[{name, levels: [0/1 per step], edges: [steps where a clock rises], derived}]: flip-flops sample on the rising
    edge of their clock (the value just before it), as real ones do."""
    steps = state.get("steps", 16)
    rows, by = [], {}
    for s in state["signals"]:
        if "clock" in s:
            p = s["clock"]
            lv = [1 if (i % p) >= p // 2 else 0 for i in range(steps)]
        elif "bits" in s:
            bits = s["bits"] + s["bits"][-1] * (steps - len(s["bits"]))
            lv = [int(b) for b in bits]
        elif "dff" in s:
            d, clk = by[s["dff"]["d"]], by[s["dff"]["clk"]]
            q, lv = int(s.get("init", 0)), []
            for i in range(steps):
                if i > 0 and clk[i] == 1 and clk[i - 1] == 0:
                    q = d[i - 1]
                lv.append(q)
        elif "toggle" in s:
            clk = by[s["toggle"]]
            q, lv = int(s.get("init", 0)), []
            for i in range(steps):
                if i > 0 and clk[i] == 1 and clk[i - 1] == 0:
                    q = 1 - q
                lv.append(q)
        else:
            ins = [by[n] for n in s["inputs"]]
            op = {"and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
                  "nand": lambda a, b: 1 - (a & b), "nor": lambda a, b: 1 - (a | b)}
            lv = [1 - ins[0][i] for i in range(steps)] if s["gate"] == "not" else \
                 [op[s["gate"]](ins[0][i], ins[1][i]) for i in range(steps)]
        by[s["name"]] = lv
        rows.append({"name": s["name"], "levels": lv, "clock": "clock" in s,
                     "edges": [i for i in range(1, steps) if lv[i] == 1 and lv[i - 1] == 0] if "clock" in s else [],
                     "derived": not ("clock" in s or "bits" in s)})
    return rows


# ---------- NE555 ----------
def ne555_problem(state):
    if state.get("mode", "astable") not in ("astable", "monostable"):
        return 'NE555 "mode": "astable" or "monostable"'
    for k in ("r1", "r2", "c"):
        if k in state and not (_num(state[k]) and state[k] > 0):
            return f'NE555 "{k}": ohms for r1, r2, farads for c (1e-7 for 100 nF), above 0'
    return None


def ne555_text(state):
    """Its frequency and duty cycle (astable) or its pulse (monostable), when R and C are given."""
    mode = state.get("mode", "astable")
    r1, r2, c = state.get("r1"), state.get("r2"), state.get("c")
    if mode == "astable" and r1 and r2 and c:
        f = 1.44 / ((r1 + 2 * r2) * c)
        duty = (r1 + r2) / (r1 + 2 * r2)
        return [f"f ≈ {si(f, 'Hz', 2)}", f"α = {round(100 * duty)} %"]
    if mode == "monostable" and r1 and c:
        return ["monostable", f"T ≈ {si(1.1 * r1 * c, 's', 2)}"]
    return [mode]


# ---------- spectrum ----------
def spectrum_problem(state, generators=None):
    problem = signal_problem(state, generators, "SPECTRUM")
    if problem:
        return problem
    if "source" not in state and state.get("wave", "square") not in WAVES[:4]:
        return f'SPECTRUM "wave": one of {list(WAVES[:4])} (a periodic signal)'
    n = state.get("harmonics", 9)
    if not (isinstance(n, int) and 1 <= n <= 25):
        return 'SPECTRUM "harmonics": 1 to 25, the highest harmonic shown'
    return None


def fourier(wave, n):
    """b_n of the waves of raw_wave (amplitude 1, sines only: each starts at 0 going up)."""
    if wave == "sine":
        return 1.0 if n == 1 else 0.0
    if wave == "square":
        return 4 / (math.pi * n) if n % 2 else 0.0
    if wave == "triangle":
        return 8 / (math.pi ** 2 * n ** 2) * (-1) ** ((n - 1) // 2) if n % 2 else 0.0
    return 2 / (math.pi * n) * (-1) ** (n + 1)          # sawtooth


def spectrum_data(state, generators):
    sig = resolve(state, generators or {})
    wave, f, a = sig.get("wave", "square"), float(sig.get("frequency", 1000)), float(sig.get("amplitude", 1))
    flt = sig.get("filter")
    top = int(state.get("harmonics", 9))

    def h(n):                                            # the filter at the n-th harmonic
        if not flt:
            return 1
        x = n * f / float(flt["fc"])
        return 1 / (1 + 1j * x) if flt["type"] == "lowpass" else 1j * x / (1 + 1j * x)
    lines = []
    for n in range(1, top + 1):
        c = a * fourier(wave, n) * h(n)
        if abs(c) > 1e-9:
            lines.append({"n": n, "amp": abs(c), "phase": float(np.angle(c)), "c": c,
                          "text": si(abs(c), "V", 2), "f_text": "f" if n == 1 else f"{n}f"})
    t = np.linspace(0, 2 / f, 240)
    target = sum(a * fourier(wave, n) * h(n) * np.exp(1j * 2 * np.pi * n * f * t) for n in range(1, 400)).imag \
        if flt else raw_wave(sig, t)
    partial, sums = np.zeros_like(t), []
    for line in lines:
        partial = partial + (line["c"] * np.exp(1j * 2 * np.pi * line["n"] * f * t)).imag
        sums.append([round(float(v), 4) for v in partial])
    peak = float(max(np.max(np.abs(target)), max(np.max(np.abs(s)) for s in sums) if sums else 0, 1e-6))
    for line in lines:
        del line["c"]
    return {"lines": lines, "target": [round(float(v), 4) for v in target], "sums": sums, "peak": peak,
            "top": top, "f_text": si(f, "Hz"), "name": WAVE_NAMES[wave], "biggest": max(l["amp"] for l in lines)}
