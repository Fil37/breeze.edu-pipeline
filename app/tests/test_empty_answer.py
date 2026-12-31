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
    sent = "PROMPT\n" + agent.DATA_RULE.strip()                 # DATA_NOT_ORDERS: joined to every prompt
    one, two, none = run(["ok"]), run(["", "ok"]), run(["", ""])
    cases = {"answered at once": one == ("ok", [sent]),
             "empty, then answered": two[0] == "ok" and two[1] == [sent, sent + agent.THINK_LESS],
             "empty twice: an error, two calls": isinstance(none[0], RuntimeError) and "empty answer" in str(none[0]) and len(none[1]) == 2}
    import json
    import tempfile
    right = {"scenes": [{"say": 'La « limite », dite "c", tient.', "n": 1}, {"say": 'Il dit "oui"', "n": 2}]}
    text = json.dumps(right, ensure_ascii=False, indent=1)
    broken = {"a quotation mark not escaped": text.replace('\\"c\\"', '"c"').replace('\\"oui\\"', '"oui"'), "a comma left out between objects": text.replace("},", "}"),
              "a comma left out between keys": text.replace('tient.",', 'tient."'), "an object closed by the wrong bracket": text.replace("\n  },\n", "\n  ],\n"), "an object not closed": text.replace("\n  }\n ]", "\n ]"), "a comma too many": text.replace("\n  }\n ]", ",\n  }\n ]")}
    for name, bad in broken.items():
        try:
            json.loads(bad)
            cases[f"{name}: the example is not broken"] = False
        except ValueError:
            try:
                cases[f"{name}: repaired"] = agent.parse_llm_json(bad) == right
            except ValueError as exc:
                cases[f"{name}: repaired ({exc})"] = False
    asked, replies = [], ['{"a": }', '{"a": ', '{"a": }', '{"a": 1}']
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(agent, "INSTANCE_DIR", folder):
        try:
            agent.ask_json(lambda p: (asked.append(p), replies[len(asked) - 1])[1], "P")
            cases["three bad answers: an error"] = False
        except ValueError:
            cases["three bad answers: an error, all kept to read"] = len(asked) == 3 and len(os.listdir(os.path.join(folder, "bad_answers"))) >= 1
        asked.clear()
        replies[2] = '{"a": 1}'
        cases["its form alone repaired, the third time"] = agent.ask_json(lambda p: (asked.append(p), replies[len(asked) - 1])[1], "P") == {"a": 1} and "only its form" in asked[2]
    for name, good in cases.items():
        print("PASS" if good else "FAIL", name)
    return 0 if all(cases.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
