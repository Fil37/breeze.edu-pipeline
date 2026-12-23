"""Each task has its model (2026-12-23): the agent's own, the stronger one after a second refusal, the usual provider at the
ceiling or when Neon fails; and every model of the settings has its own price, or the ceiling would count nothing."""
import contextlib
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app import agent as llm, costs            # noqa: E402
from app.agent import agent003_scriptwriter as writer            # noqa: E402
from app.pieces import show            # noqa: E402

SETTINGS = {"llm_provider": "deepseek", "llm_model": "usual", "llm_by_agent": {"agent003": "neon:writer", "agent005": "neon:judge"},
            "llm_hard_cases": {"model": "neon:strong", "agents": ["agent003"], "from_revision": 2}, "neon_ceiling_per_video": 2}
FEEDBACK = "LBREEZE_QA_FEEDBACK"


def main():
    problems, spent, ask, load, keep = [], costs.neon_spent, llm.ask_provider, llm.load_json, os.environ.pop(FEEDBACK, None)

    def expect(what, got, wanted):
        if got != wanted:
            problems.append(f"{what}: {got!r}, expected {wanted!r}")
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            costs.neon_spent = lambda: 0.5
            expect("the writer", llm.chosen_model("agent003", SETTINGS), ("neon", "writer"))
            expect("an agent with no model of its own", llm.chosen_model("agent007", SETTINGS), ("deepseek", "usual"))
            expect("no settings", llm.chosen_model("agent003", {"llm_provider": "deepseek", "llm_model": "usual"}), ("deepseek", "usual"))
            for revision, wanted in ((1, "writer"), (2, "strong")):
                os.environ[FEEDBACK] = json.dumps({"revision": revision})
                expect(f"refusal {revision}", llm.chosen_model("agent003", SETTINGS), ("neon", wanted))
                expect(f"the judge, refusal {revision}", llm.chosen_model("agent005", SETTINGS), ("neon", "judge"))
            os.environ.pop(FEEDBACK)
            expect("a case said difficult", llm.chosen_model("agent003", SETTINGS, True), ("neon", "strong"))
            costs.neon_spent = lambda: 2.0
            expect("at the ceiling", llm.chosen_model("agent003", SETTINGS), ("deepseek", "usual"))
            costs.neon_spent = lambda: 0
            asked = []

            def broken(provider, model, prompt, settings):
                asked.append((provider, model))
                if provider == "neon":
                    raise RuntimeError("402: no credit left")
                return "answer"
            llm.ask_provider, llm.load_json = broken, lambda path: SETTINGS
            expect("Neon down", eval("llm_call('x')", vars(writer)), "answer")        # called from agent003's own module
            expect("who was asked", asked, [("neon", "writer"), ("deepseek", "usual")])
            asked.clear()
            llm.ask_provider = lambda provider, model, prompt, settings: asked.append((provider, model)) or '{"a": 1}'
            expect("asked through ask_json", eval("ask_json(llm_call, 'x')", vars(writer)), {"a": 1})
            expect("ask_json keeps the agent's model", asked, [("neon", "writer")])
    finally:
        costs.neon_spent, llm.ask_provider, llm.load_json = spent, ask, load
        os.environ.pop(FEEDBACK, None)
        if keep is not None:
            os.environ[FEEDBACK] = keep
    pending, channel = costs.PENDING[:], costs.CHANNEL
    costs.PENDING.clear(); costs.working_on(None)
    costs.record_llm("neon", "gemini-3-8-flash", 1_000_000, 0)
    if not costs.neon_spent() > 0:
        problems.append("a Neon call not settled yet is not counted")
    costs.PENDING[:] = pending; costs.working_on(channel)
    real = llm.load_json(os.path.join(llm.SCHEMAS_DIR, "settings.json"))
    models = list((real.get("llm_by_agent") or {}).values()) + [(real.get("llm_hard_cases") or {}).get("model") or "neon"]
    table = real["prices"]["llm"]
    for m in models:
        if not (table.get(m) or table.get(m.split(":")[0]) or {}).get("output_per_million"):
            problems.append(f"{m} has no price: the ceiling would not see it")
    if not show.BITS_SPELLED.search("cela donne zéro un zéro un") or show.BITS_SPELLED.search("les cases valent zéro ou un, un seul bit"):
        problems.append("bits read digit by digit: not found, or a plain sentence sent back")
    print("FAIL" if problems else "PASS", "test_model_by_task", *problems, sep="\n  " if problems else " ")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
