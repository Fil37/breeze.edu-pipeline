"""A test has no key and cannot write a real channel's files (app/env.py; the user's channel written by two tests, 2026-12-23)."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
KEYS = ("NEON_AI_GATEWAY_TOKEN", "DEEPSEEK_API_KEY", "ELEVENLABS_API_KEY", "SNAPGEN_API_KEY")
for key in KEYS:
    os.environ.pop(key, None)
import app.agent as agent            # noqa: E402
from app import costs, env, tts_manager            # noqa: E402,F401

problems = [f"a test holds {key}" for key in KEYS if os.environ.get(key)]
real = os.path.join(env.REAL, "breeze_(physics)", "never_written.json")
for name, write in (("save_json", lambda: agent.save_json(real, {})), ("the cost history", lambda: costs.remember({}))):
    try:
        write()
        problems.append(f"{name} writes the real channel")
    except RuntimeError:
        pass
child = subprocess.run([sys.executable, "-c", "from app import env; print(env.under_test())"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
if child != "True":
    problems.append("a program started by a test escapes")
clean = {k: v for k, v in os.environ.items() if k != "LBREEZE_UNDER_TEST"}
if subprocess.run([sys.executable, "-c", "from app import env; print(env.under_test())"], cwd=ROOT, capture_output=True, text=True, env=clean).stdout.strip() != "False":
    problems.append("the app itself is taken for a test")
voices = agent.load_json(os.path.join(env.BASE_DIR, "app", "schemas", "settings.json"))["voice_by_channel"]
problems += [f"{channel}: its chosen voice {v.get('name')} is replaced by a free trial voice (\"edge\")" for channel, v in voices.items()      # a trial's
             if v.get("voice_id") and "edge" in v and "pocket" not in v]      # setting went to the real app: two videos without Nicolas (2026-12-23)
print(("FAIL  " if problems else "PASS  ") + "a test has no key and writes no real channel")
for p in problems:
    print("      problem:", p)
sys.exit(1 if problems else 0)
