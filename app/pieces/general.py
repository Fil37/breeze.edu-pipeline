"""
The drawings the engine makes from their values alone (bars, a race of speeds, a moving body...), told step by step like the ready ones.

They had no steps: the plan's sentences stayed vague (« un mobile en mouvement uniforme »), the writer was told « one picture » and guessed the rest, the
storyboard's model drew them again, and the figures of the voice were compared with nothing (trial « orage », 2026-12-27: 340 m/s said over a ball drawn at 3,4 m/s).

  STEPS                   the ones told here
  steps(name, state)      [(what this step puts on screen, the set_state that plays it)], [] when the values are wrong
  problem(name, state)    why these values cannot be drawn, "upto" included, or None
"""

SEVERAL = 4                     # bars or slices told one by one; more of them come in by halves


def _bars(s):
    from app.agent.agent010_html_renderer import figure
    unit, bars = str(s.get("unit") or ""), s["bars"]
    told = [f"« {b['label']} » {figure(b['value'])} {unit}".strip() for b in bars]
    line = f"; a dashed line at {figure(s['line'])} {unit}".rstrip() if s.get("line") is not None else ""
    if len(bars) <= SEVERAL:
        return [(("the bar " if n else f"the first bar{line}: ") + t, {"step": n + 1}) for n, t in enumerate(told)]
    half = (len(bars) + 1) // 2
    return [(f"the first {half} bars{line}: " + ", ".join(told[:half]), {"step": half}), (f"the {len(bars) - half} others: " + ", ".join(told[half:]), {"step": len(bars)})]


def _slices(s):
    from app.agent.agent010_html_renderer import figure, shares
    unit, rows = str(s.get("unit") or ""), s["slices"]
    told = [f"« {r['label']} » {figure(r['value'])} {unit}".strip() + f", {p}" for r, p in zip(rows, shares([r["value"] for r in rows]))]
    half = len(rows) if len(rows) <= SEVERAL else (len(rows) + 1) // 2
    return [("the slice " + t, {"step": n + 1}) for n, t in enumerate(told)] if half == len(rows) else [
        ("the first slices: " + ", ".join(told[:half]), {"step": half}), ("the others: " + ", ".join(told[half:]), {"step": len(rows)})]


def _race(s):
    from app.agent.agent010_html_renderer import race_data
    race = race_data(s, "#000000")
    slow = min(race["runners"], key=lambda r: r["share"])
    return [(f"one same track of {race['distance']}, the runners on the line: " + " ; ".join(f"« {r['label']} » with its speed written under its name, {r['speed']}" for r, q in zip(race["runners"], s["runners"])), {"ready": True}),
            (f"all set off together, to one scale{', « ' + slow['label'] + ' » hardly moves' if slow['share'] < 0.05 else ''}; at the end of each lane, the time it takes: " + " ; ".join(f"« {r['label']} » {r['time']}" for r in race["runners"]), {"go": True}),
            (f"written under them: {race['ratio']}", {"ratio": True})]


def _moving(s):
    from app.agent.agent010_html_renderer import figure, phys_data
    p, kind = phys_data("KINEMATICS", s), s.get("kind", "projectile")
    if kind in ("uniform", "accelerated"):
        marks = ", ".join(f"{m['time']}: {m['far']}" for m in p["marks"])
        how = "always at the same speed" if kind == "uniform" else "faster and faster"
        return [(f"a ball goes along a straight line, {how}; written under it: {p['text']}", {"go": True}),
                (f"its place after {"each second" if p["marks"][0]["at"] == 1 else "each quarter of the time"}: {marks}" + (", equal gaps" if kind == "uniform" else ", wider and wider gaps"), {"strobe": True}),
                (f"an arrow on the ball, its speed: {figure(p['vx'], 1)} m/s" + (" all along" if kind == "uniform" else " at the start, longer at the end"), {"vectors": True})]
    fall = "a ball let go, falling" if kind == "free_fall" else "a ball thrown, its curved path"
    return [(f"{fall}{', beside the same ball only let go: level with each other all the way down' if s.get('beside') else ''}; written under it: {p['text']}", {"go": True}),
            ("its places at equal times", {"strobe": True}),
            ("two arrows: its advance, always the same, and its fall, growing" if kind == "projectile" else "its speed (green arrow) and its weight's pull (red arrow)", {"components": True} if kind == "projectile" else {"vectors": True})]


def _shock(s):
    from app.agent.agent010_html_renderer import phys_data
    p = phys_data("COLLISION", s)
    return [(f"two bodies of {p['masses'][0]} and {p['masses'][1]} meet, at {p['speeds'][0]} and {p['speeds'][1]}, then go on at {p['speeds'][2]} and {p['speeds'][3]}", {"go": True}),
            (f"written under them: {p['before']} | {p['after']} | {p['verdict']}", {"balance": True})]


def _forces(s):
    from app.agent.agent010_html_renderer import phys_data
    p = phys_data("FREE_BODY", s)
    return [(f"the arrow of a force: {f['name']}, {f['text']}", {"step": n}) for n, f in enumerate(p["forces"], 1)] + [(f"all of them added: {p['sum_text']}", {"sum": True})]


def _dots(s):
    from app.agent.agent010_html_renderer import french_amount
    per, unit = s.get("per", 1), s.get("unit") or ""
    each = f"each dot is {french_amount(per)} {unit}" if per != 1 else "one dot each"
    head = f"{french_amount(s['total'] * per)} {unit} as grey dots, {each}".replace("  ", " ")
    rest = f"; the others: {s['rest']}, {french_amount((s['total'] - sum(g['count'] for g in s['groups'])) * per)}" if s.get("rest") else ""
    return [(head, {"focus": []})] + [(f"{french_amount(g['count'] * per)} of them coloured: {g['label']}{rest if n == len(s['groups']) - 1 else ''}", {"show": g["id"]}) for n, g in enumerate(s["groups"])]


def _parts(s):
    parts, total = s["parts"], s["total"]
    done = sum(p["n"] for p in parts)
    return [(f"a bar cut in {total} equal parts, {p['n']} of them coloured{': ' + str(p['label']) if p.get('label') else ''}" if not n else f"{p['n']} more{': ' + str(p['label']) if p.get('label') else ''}", {"step": n + 1})
            for n, p in enumerate(parts)] + [(f"their sum worked out: {done} of {total}", {"sum": True})]


def _tree(s):
    from app.agent.agent010_html_renderer import figure
    levels = []

    def walk(rows, depth, above):
        for r in rows or []:
            while len(levels) <= depth:
                levels.append([])
            levels[depth].append(f"{above}« {r['label']} » {figure(r['p'])}" if r.get("p") is not None else f"{above}« {r['label']} »")
            walk(r.get("branches"), depth + 1, f"after {r['label']}, ")
    walk(s["branches"], 0, "")
    return [(f"from « {s.get('root') or 'the start'} », " * (not n) + "the branches " + ", ".join(rows), {"level": n + 1}) for n, rows in enumerate(levels)]


def _lines(s):
    notes = s.get("notes") or []
    return [((f"the line under it ({notes[n - 1]}): " if n and n - 1 < len(notes) else "the line under it: " if n else "the first line: ") + str(line), {"step": n + 1}) for n, line in enumerate(s["steps"])]


def _tides(_):
    return [("the Earth in its ocean, the Moon on its right; three points marked: the near one, the centre, the far one", {"points": True}),
            ("the Moon's pull on each of them, an arrow: strongest at the near point, weakest at the far one", {"forces": True}),
            ("what is left once the centre's pull is taken away: the water moves away from the centre on BOTH sides", {"relative": True}),
            ("the ocean stretches into two bulges, high tide on both sides, low tide between them", {"stretch": True}),
            ("the Earth turns with a port on it: it passes under both bulges, two high tides a day", {"spin": True})]


def _wave(s):
    if s.get("kind") == "standing":
        return [("a rope tied at both ends swings: points that never move (nodes) and points that swing the most (antinodes), both named", {"go": True}),
                ("over it, the two waves that go opposite ways, each on its own rope: their sum is this rope", {"parts": True})]
    what = {"rope": "a rope", "water": "the water", "crowd": "spectators standing up in turn", "spring": "a spring, its coils pressed then loose"}.get(s.get("mode", "rope"), "a rope")
    back = "back and forth" if s.get("mode") == "spring" else "up and down"
    return [(f"{what}: {'one bump' if s.get('kind', 'pulse') == 'pulse' else 'waves, one after the other,'} going from one end to the other", {"go": True, "mark": False}),
            (f"one point picked out: it only goes {back}, it does not travel", {"mark": True}), ("an arrow « Énergie » travels with the wave", {"energy": True})]


def _units(s):
    from app.agent.agent010_html_renderer import simple_data
    z = simple_data("UNIT_CONVERTER", s)
    return [(f"the ladder of the units, one after the other, from {s['from']} to {s['to']}", {"ready": True}), (f"{str(s['value']).replace('.', ',')} {s['from']} goes along it: " + " | ".join(str(v) for k, v in z.items() if k in ("result", "factor", "text")), {"go": True})]


def _match(s):
    a, b = s["players"]
    return [(f"a table of the gains of « {a} » (rows) and « {b} » (columns): {', '.join(map(str, s['strategies'][0]))}", {"focus": 0}),
            (f"the best answers of « {a} » underlined", {"best": 0}), (f"the best answers of « {b} » underlined", {"best": 1}),
            ("the case where nobody gains by changing alone is coloured, if there is one: the Nash equilibrium", {"nash": True})]


STEPS = {"BAR_CHART": _bars, "PIE_CHART": _slices, "SPEED_RACE": _race, "KINEMATICS": _moving, "COLLISION": _shock, "FREE_BODY": _forces, "POPULATION": _dots, "FRACTION_BAR": _parts,
         "TREE": _tree, "EQUATION_STEPS": _lines, "TIDES": _tides, "WAVE": _wave, "UNIT_CONVERTER": _units, "GAME_MATRIX": _match}


def bare(state):
    return {k: v for k, v in state.items() if k != "upto"}


def steps(name, state):
    from app.pieces import show
    state = state if isinstance(state, dict) else {}
    if name not in STEPS or show.instrument_problem(name, bare(state)):
        return []
    clean = lambda t: " ".join(str(t).replace("\u202f", " ").replace("\xa0", " ").split())      # noqa: E731
    rows, upto = [(clean(text), event) for text, event in STEPS[name](bare(state))], state.get("upto")
    return rows[:upto] if isinstance(upto, int) and not isinstance(upto, bool) and upto > 0 else rows


def problem(name, state):
    from app.pieces import show
    why, upto = show.instrument_problem(name, bare(state)), state.get("upto")
    if why or upto is None:
        return why
    most = len(steps(name, bare(state))) if name in STEPS else 0
    return None if isinstance(upto, int) and not isinstance(upto, bool) and 1 <= upto <= most else f'"upto": how many of its steps are drawn, 1 to {most} with these values' if most else f'{name} has no "upto"'
