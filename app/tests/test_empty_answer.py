"""
An empty answer from deepseek (all its budget spent thinking) is asked once more, told to think less; twice empty: an error.
No network: the openai client is replaced.

  .venv/bin/python app/tests/test_empty_answer.py
"""

import os
import sys
from types import SimpleNamespace as NS
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from app import agent   # noqa: E402


def run(answers):
    asked = []

    def create(**kwargs):
        asked.append(kwargs["messages"][0]["content"])
        text = answers[len(asked) - 1]
        return NS(choices=[NS(message=NS(content=text), finish_reason="stop" if text else "length")], usage=None)
    client = NS(chat=NS(completions=NS(create=create)))
    with mock.patch.dict(sys.modules, {"openai": NS(OpenAI=lambda **_: client)}), mock.patch.dict(os.environ, {"DEEPSEEK_API_KEY": "x"}), \
            mock.patch.object(agent, "load_json", return_value={"llm_provider": "deepseek", "llm_model": "m"}), \
            mock.patch.object(agent, "tracked", side_effect=lambda response, *_: response):
        try:
            return agent.llm_call("PROMPT"), asked
        except RuntimeError as exc:
            return exc, asked


def main():
    one, two, none = run(["ok"]), run(["", "ok"]), run(["", ""])
    cases = {"answered at once": one == ("ok", ["PROMPT"]),
             "empty, then answered": two[0] == "ok" and two[1] == ["PROMPT", "PROMPT" + agent.THINK_LESS],
             "empty twice: an error, two calls": isinstance(none[0], RuntimeError) and "empty answer" in str(none[0]) and len(none[1]) == 2}
    for name, good in cases.items():
        print("PASS" if good else "FAIL", name)
    return 0 if all(cases.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
