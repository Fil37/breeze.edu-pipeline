"""
A run up to the voice, on a copy of the app, with the models of AWS, or of Neon on --writer neon: the real loop of agent000 (writing, drawing, review,
pictures looked at, revisions), to find why a video is sent back before one is paid for.
  python app/trial.py "breeze_(physics)" "Pourquoi un bateau en acier flotte-t-il ?" [--writer kimi|glm|neon|oracle] [--name float]
Nothing of the real channels is read for writing or written: the copy has its own instance, settings and films' index. It gets the keys of ALLOWED only,
so DeepSeek, ElevenLabs, YouTube and TikTok cannot be reached, nor Neon without --writer neon (its models only, never its database), nor Oracle without --writer oracle (Gemini 2.5: older than the real videos' models). It stops when agent010 would begin (the voice).
What it leaves: app/instance/trials/<name>/ (run.log, research, script, storyboard, qa, look/, trial.json = verdict, revisions and why).
"""

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIALS = os.path.join(BASE_DIR, "app", "instance", "trials")
ALLOWED = ("AWS_BEDROCK_ACCESS_KEY_ID", "AWS_DEFAULT_REGION", "GEMINI_API_KEY", "SNAPGEN_API_KEY", "PIXABAY_API_KEY",
           "STABLE_HORDE_API_KEY", "HUGGING_FACE_API_KEY", "POLINATION_API_KEY")
MODELS = {"kimi": "mantle:moonshotai.kimi-k2.5", "glm": "mantle:zai.glm-5", "neon": "neon:gemini-3-8-flash", "oracle": "oracle:google.gemini-2.5-flash"}
PRO = "oracle:google.gemini-2.5-pro"
ORACLE = {"oracle:google.gemini-2.5-flash": {"input_per_million": 0.3, "output_per_million": 2.5}, PRO: {"input_per_million": 1.25, "output_per_million": 10}}      # Google's list prices: Oracle's own are to be read on its bill
KEYS = {"neon": ("NEON_AI_GATEWAY_BASE_URL", "NEON_AI_GATEWAY_TOKEN"), "oracle": ("ORACLE_API_KEY",)}      # what one writer alone may use
KEPT = ("research.json", "outline.json", "script.json", "storyboard.json", "qa.json", "series.json", "costs.json", "look")

INSIDE = """
import sys, json
sys.path.insert(0, {root!r})
from app.agent import agent000_breeze as breeze
def before_the_voice(channel_id, settings, routes):
    return {{"status": "critical", "output_path": None, "error": "TRIAL_REACHED_THE_VOICE"}}
breeze.AGENTS["agent010"] = before_the_voice
breeze.main(["--channel", {channel!r}, "--topic", {topic!r}, "--skip-agents", "agent007,agent008,agent009"])
"""


def link(source, target):
    """ANY_SYSTEM: a link, or a copy where the system asks for special rights to make one (Windows)."""
    try:
        os.symlink(source, target)
    except OSError:
        shutil.copytree(source, target) if os.path.isdir(source) else shutil.copy2(source, target)


def copy_app(root):
    app, real = os.path.join(root, "app"), os.path.join(BASE_DIR, "app")
    shutil.copytree(real, app, ignore=lambda folder, names: [n for n in names if n == "__pycache__" or (folder == real and n in ("instance", "assets", "media", "tests"))])
    os.makedirs(os.path.join(app, "assets", "footage"))
    os.makedirs(os.path.join(app, "instance"))
    for name in os.listdir(os.path.join(real, "assets")):
        if name != "footage":
            link(os.path.join(real, "assets", name), os.path.join(app, "assets", name))
    for name in os.listdir(os.path.join(real, "assets", "footage")):      # the films are read; their index is the copy's own
        source, target = os.path.join(real, "assets", "footage", name), os.path.join(app, "assets", "footage", name)
        shutil.copy2(source, target) if name.endswith(".json") else link(source, target)
    with closing(sqlite3.connect(f"file:{os.path.join(real, 'instance', 'breeze.db')}?mode=ro", uri=True)) as a, closing(sqlite3.connect(os.path.join(app, "instance", "breeze.db"))) as b:
        a.backup(b)


def set_models(root, writer):
    path = os.path.join(root, "app", "schemas", "settings.json")
    with open(path, encoding="utf-8") as f:
        settings = json.load(f)
    write, review = MODELS[writer], MODELS["glm" if writer == "kimi" else "kimi"]
    provider, _, model = write.partition(":")
    settings.update(llm_provider=provider, llm_model=model)
    if writer == "oracle":                     # the same roles as the real videos: a quick model writes, a stronger one reviews and takes the hard cases
        settings.update(llm_by_agent={**{a: write for a in ("agent002", "agent003", "agent004")}, "agent005": PRO})
        settings["llm_hard_cases"]["model"] = PRO
        settings["look_backup"] = [b for b in settings["look_backup"] if b["model"].startswith("google:")] + [{"model": write, "paid_voice": False, "confirm": [PRO]}]
        settings["prices"]["llm"].update(ORACLE)
    elif writer != "neon":                     # with Neon: the real videos' own models, only the research leaves DeepSeek
        settings.update(llm_by_agent={"agent005": review}, llm_hard_cases={})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=1)


def environment(writer="glm"):
    from dotenv import dotenv_values
    keys = {**os.environ, **{k: v for k, v in dotenv_values(os.path.join(BASE_DIR, ".env")).items() if v}}
    return {**{k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "XDG_RUNTIME_DIR", "DISPLAY")},
            **{k: keys[k] for k in ALLOWED + KEYS.get(writer, ()) if keys.get(k)}, "PYTHONUNBUFFERED": "1"}


def verdict(log):
    asked = re.findall(r"^\s+\S+: (revision \d+ -> .*)$", log, re.M)
    return {"reached_the_voice": "TRIAL_REACHED_THE_VOICE" in log, "revisions": len(asked), "why": asked,
            "stopped": re.findall(r"(?:not delivered|stopped), .*", log), "warnings": re.findall(r"^WARNING.*", log, re.M)[:20]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("channel"), parser.add_argument("topic"), parser.add_argument("--name"), parser.add_argument("--writer", choices=MODELS, default="kimi")
    args = parser.parse_args()
    name = args.name or re.sub(r"\W+", "_", args.topic.lower()).strip("_")[:40]
    out = os.path.join(TRIALS, time.strftime("%m-%dT%H-%M-") + name)
    root = os.path.join(out, "copy")
    os.makedirs(root)
    copy_app(root)
    set_models(root, args.writer)
    start = time.time()
    with open(os.path.join(out, "run.log"), "w", encoding="utf-8") as log:
        subprocess.run([sys.executable, "-c", INSIDE.format(root=root, channel=args.channel, topic=args.topic)], cwd=root, env=environment(args.writer),
                       stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, check=False)
    made = os.path.join(root, "app", "instance", args.channel)
    for item in KEPT:
        source = os.path.join(made, item)
        if os.path.exists(source):
            (shutil.copytree if os.path.isdir(source) else shutil.copy2)(source, os.path.join(out, item))
    with open(os.path.join(out, "run.log"), encoding="utf-8") as log:
        with closing(sqlite3.connect(os.path.join(root, "app", "instance", "breeze.db"))) as db:      # what each agent said of its failure
            errors = [f"{agent}: {error}" for agent, error in db.execute(
                "SELECT agent, error FROM reports WHERE run_id = (SELECT run_id FROM runs WHERE channel = ? ORDER BY started_at DESC LIMIT 1) "
                "AND channel = ? AND error IS NOT NULL", (args.channel, args.channel))]
        result = {"errors": errors, "channel": args.channel, "topic": args.topic, "writer": args.writer, "minutes": round((time.time() - start) / 60, 1), **verdict(log.read())}
    with open(os.path.join(out, "trial.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    shutil.rmtree(root)
    print(out)
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
