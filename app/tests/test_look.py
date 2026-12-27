"""The pictures looked at before the voice (app/render/look.py): the faults the user and I found by eye are the exercises (look_cases/): every
known one is found, no right picture is refused. The readings by the model need Neon's key (some cents); the rest runs without it."""
import json
import os
import sys

os.environ["LBREEZE_LIVE_TEST"] = "1"      # this test pays some cents, on purpose (app/env.py)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app.pieces import DRAWN, timing            # noqa: E402
from app.render import look            # noqa: E402

CASES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "look_cases")


def main():
    problems = []
    # every piece says how its steps are held to the voice: a new one cannot be forgotten
    declared = set(timing.STEP_WORDS) | timing.JUDGED | {"BIT_VALUES", "SUMMARY_FLOW"}
    if set(DRAWN) != declared:
        problems.append(f"pieces with no declared timing (STEP_WORDS or JUDGED in timing.py): {sorted(set(DRAWN) ^ declared)}")
    cases = json.load(open(os.path.join(CASES, "cases.json"), encoding="utf-8"))["cases"]
    shots = [{"id": c["image"], "image": os.path.join(CASES, c["image"] + ".jpg"), "says": c["says"], "before": c.get("before")} for c in cases]
    for name, wanted in (("chip_alone", True), ("chip_missing", True), ("small_curve", True), ("grid", False), ("lamp_lit", False), ("processor", False)):
        share = look.empty(os.path.join(CASES, name + ".jpg"))
        if (share < look.EMPTY_BELOW) != wanted:
            problems.append(f"{name}: {share:.2f} of the stage, empty expected: {wanted}")
    # two readings, a third where they disagree; the same picture with the same words is not read again
    asked = []

    def fake(content, model):
        ids = [c["text"].split("\n")[0].split()[1] for c in content[1:] if c["type"] == "text"]
        asked.append(len(ids))
        said = [c["text"] for c in content[1:] if c["type"] == "text"]
        return json.dumps({"pictures": [{"id": i, "sees": "x", "fault": "wrong_look" if "carré noir" in s else "missing", "severe": "carré noir" in s, "text": "t"} for i, s in zip(ids, said)]})
    look.VERDICTS.clear()
    if [f["id"] for f in look.judged(shots, fake)] != ["black_square"] or sum(asked) != 2 * len(shots):
        problems.append("two readings: the fault is not kept, or a mere « incomplete » is")
    before = len(asked)
    look.judged(shots, fake)
    if len(asked) != before:
        problems.append("an unchanged picture is read again")
    look.VERDICTS.clear()
    try:
        look.judged(shots[:1], lambda content, model: "no")
        problems.append("an answer that cannot be read passes for « all right »")
    except RuntimeError:
        pass
    for at, moments, wanted in ((5.0, [1.0], 5.0), (5.0, [4.9], 5.9), (5.0, [4.9, 5.4], 5.35), (5.0, [], 5.0)):
        if abs(look.settled(at, moments) - wanted) > 0.01:
            problems.append(f"the picture at {look.settled(at, moments)}, expected {wanted}")
    from app.agent.agent004_visualbriefgenerator import footage_problems
    if footage_problems(["1"], {}, {"1": {"footage": {"clip": "snapgen:x", "over_words": 9}}}):
        problems.append("a film already made is refused at each revision")
    lines = look.said_lines("À 0 V, le courant est bloqué. Dès que vous appliquez 5 V, la lampe s'allume.", look.estimated_words("À 0 V, le courant est bloqué. Dès que vous appliquez 5 V, la lampe s'allume.", 8), 8)
    if len(lines) < 2 or lines[0][1] != lines[1][0] or lines[-1][1] != 8:
        problems.append(f"the voice cut in lines: {lines}")
    problems += backup_problems(shots) + confirm_problems(shots)
    live = os.environ.get("NEON_AI_GATEWAY_TOKEN") or look_key()
    if live:
        look.VERDICTS.clear()
        found = {f["id"] for f in look.judged(shots)}
        problems += [f"a known fault is not seen: {c['image']}" for c in cases if c["fault"] is True and c["image"] not in found]
        problems += [f"a right picture is refused: {c['image']}" for c in cases if c["fault"] is False and c["image"] in found]
    print(("FAIL  " if problems else "PASS  ") + "the pictures looked at before the voice" + ("" if live else "  (no Neon key: the model's own readings SKIPPED)"))
    for p in problems:
        print("      problem:", p)
    return 1 if problems else 0


def confirm_problems(shots):
    """A backup's refusal counts when a second model sees it too, or cannot answer."""
    def ask(content, _model):
        said = " ".join(c.get("text", "") for c in content)
        if "REPROACH: down" in said:
            raise RuntimeError("down")
        return '{"pictures": [{"id": "1", "sees": "x", "real": %s}]}' % ("true" if "REPROACH: missing" in said else "false")
    one = shots[0]
    found = [{"id": one["id"], "text": t} for t in ("missing cable", "no metaphor", "down")]
    got = [f["text"] for f in look.confirmed(found, [one], ask, "x")]
    return [] if got == ["missing cable", "down"] else [f"confirmed: {got}"]


def backup_problems(shots):
    """Neon refuses: the backups in order, a weak one never for a paid voice, and an error when nobody could look."""
    problems, asked, original = [], [], look.ask_backup
    settings = {"voice_by_channel": {"free": {"edge": {"voice": "x"}}, "paid": {"voice_id": "y"}},
                "look_backup": [{"model": "google:a", "paid_voice": False}, {"model": "bedrock:b", "paid_voice": False}]}

    def refuse(content, model):
        raise OSError("429")

    def backup(down):
        def make(name):
            def ask(content, model):
                asked.append(name)
                if name in down:
                    raise OSError("503")
                return json.dumps({"pictures": [{"id": c["text"].split("\n")[0].split()[1], "sees": "x", "fault": None} for c in content[1:] if c["type"] == "text"]})
            return ask
        return make
    key = os.environ.get("ELEVENLABS_API_KEY")
    os.environ["ELEVENLABS_API_KEY"] = "test"
    try:
        for channel, down, paid, wanted in (("free", (), False, "google:a"), ("free", ("google:a",), False, "bedrock:b"), ("paid", (), False, None), ("paid", (), True, "google:a"),
                                            ("free", ("google:a", "bedrock:b"), False, None)):
            look.VERDICTS.clear()
            asked.clear()
            look.ask_backup, settings["look_backup"][0]["paid_voice"] = backup(down), paid
            try:
                by = look.judged_by(shots[:2], settings, channel, refuse)[1]
            except RuntimeError:
                by = None
            if by != wanted or (channel == "paid" and not paid and asked):
                problems.append(f"backup, {channel} voice, down {down}, allowed {paid}: {by}, expected {wanted} (asked {asked})")
    finally:
        look.ask_backup = original
        look.VERDICTS.clear()
        os.environ.pop("ELEVENLABS_API_KEY") if key is None else os.environ.update(ELEVENLABS_API_KEY=key)
    return problems


def look_key():
    from app import agent            # noqa: F401 - reads .env
    return os.environ.get("NEON_AI_GATEWAY_TOKEN")


if __name__ == "__main__":
    raise SystemExit(main())
