"""
breeze's test launcher: every app/tests/test_*.py, one after the other, PASS / FAIL per file, exit 1 if any fails.
It refuses to start while a real run is in progress (the studio kit's busy_runs: a run of app/instance/breeze.db still
"running" with a live process), since the suite's browsers and renders could starve that run of memory.

  .venv/bin/python app/tests/run_tests.py changed    # only the files what changed since their last pass concerns (scope.py)
  .venv/bin/python app/tests/run_tests.py            # every file
  .venv/bin/python app/tests/run_tests.py free ...   # any of these, without a paid call (test_look asks Neon, test_elevenlabs_tts ElevenLabs)
  .venv/bin/python app/tests/run_tests.py web curr   # only the files whose name holds one of these words
"""

import glob
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scope                                                         # noqa: E402
from app.supervision import busy_runs                                # noqa: E402

DB_PATH = os.path.join(ROOT, "app", "instance", "breeze.db")


def main(words=(), db_path=DB_PATH):
    words = list(words)
    if "free" in words:                    # held here and in app/env.py: the user's « pas de Neon, pas d'ElevenLabs » was broken by the full suite (2026-12-25)
        words.remove("free")
        os.environ["LBREEZE_NO_PAID"] = "1"
        for key in ("NEON_AI_GATEWAY_TOKEN", "ELEVENLABS_API_KEY"):
            os.environ.pop(key, None)
    busy = busy_runs(db_path)
    if busy:
        print(f"refused: a real run is in progress ({', '.join(busy)}); start the tests once it is over")
        return 2
    files = sorted(f for f in glob.glob(os.path.join(ROOT, "app", "tests", "test_*.py"))
                   if not words or list(words) == ["changed"] or any(w in os.path.basename(f) for w in words))
    if list(words) == ["changed"]:
        why = scope.concerned([os.path.basename(f) for f in files])
        print(f"{len(why)} of {len(files)} files concerned by what changed")
        for name, reason in why.items():
            print(f"      {name}: {reason}")
        files = [f for f in files if os.path.basename(f) in why]
    failed = []
    for path in files:
        started = time.perf_counter()
        name = os.path.basename(path)
        with tempfile.TemporaryDirectory() as notes:
            trace = os.path.join(ROOT, "app", "tests", "trace")
            env = {**os.environ, "TEST_TRACE_DIR": notes, "PYTHONFAULTHANDLER": "1", "PYTHONPATH": os.pathsep.join(filter(None, [trace, os.environ.get("PYTHONPATH")]))}
            result = subprocess.run([sys.executable, path], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
            scope.record(name, notes, result.returncode == 0)
        print(f'{"PASS" if result.returncode == 0 else "FAIL"}  {name}  ({time.perf_counter() - started:.0f} s)')
        if result.returncode:
            failed.append(name)
            if result.returncode not in (1, 2):       # a crash prints nothing of its own (macOS, 2027-01-01): a negative code is the signal
                print(f"      ended with code {result.returncode}, without finishing")
                print("      " + "\n      ".join(result.stderr.strip().splitlines()[:25]))
            lines = (result.stdout + result.stderr).strip().splitlines()
            said = [i for i, line in enumerate(lines[:-8]) if line.lstrip().startswith(("FAIL", "problem", "- "))]      # a failure above the last lines
            print("      " + "\n      ".join([lines[i] for i in said[:12]] + lines[-8:]))
    print(f"{len(files) - len(failed)}/{len(files)} files passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
