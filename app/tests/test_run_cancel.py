"""
Cancel a run and its time left (2026-12-07, the user: « je veux un bouton cancel pour les runs et voir sur le site
le temps d'estimation restant »), app/run_progress.py:
  1. the time left: per agent its usual time (the median over the channel's last runs, revisions included) minus
     what this run already spent in it, the skipped agents left out; past its usual time, the agent at work is
     « longer than usual »
  2. the cancel refuses a run that is not running, a pid that is no longer the orchestrator, a pid not leading its
     group; else SIGTERM to its group
  3. for real: a fake orchestrator leading its group, with a child process, cancelled: both stop, its progress says
     'cancelled', it exits 130
  4. agent000: a cancelled channel writes 'cancelled' in its progress and in `runs`, no per-agent report, and the
     cancellation goes on up to main
  5. the site: the page shows the run at work (its step, time left) and a Cancel button; /runs/progress as JSON;
     a cancel needs the CSRF token; a site run cancelled reads « cancelled »; the channel page follows the light/dark
     choice (its video theme no longer takes the name "theme")
Offline; nothing here touches the real instance (temporary folders, fake pids except our own children).

  .venv/bin/python app/tests/test_run_cancel.py
"""

import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
from app import run_progress                                              # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_estimate():
    problems = []
    now = 10_000.0
    usual = {"agent001": 30, "agent003": 50, "agent004": 400, "agent005": 100, "agent010": 300, "agent007": 10}
    progress = {"state": "running", "started_at": now - 300, "current": "agent004", "current_since": now - 50,
                "spent": {"agent001": 40, "agent003": 60, "agent004": 100}, "skip": ["agent007"], "revision": 1}
    got = run_progress.estimate(progress, usual, now)
    if got["left"] != 250 + 100 + 300 or got["over"] or got["elapsed"] != 300:
        problems.append(f"at work in agent004: {got}")
    progress["current_since"] = now - 400
    got = run_progress.estimate(progress, usual, now)
    if not got["over"] or got["left"] != 400:
        problems.append(f"agent004 past its usual time: {got}")
    if run_progress.estimate({**progress, "state": "finished"}, usual, now) or run_progress.estimate(progress, {}, now):
        problems.append("an estimate for a finished run, or without history")
    with tempfile.TemporaryDirectory() as folder:
        db = os.path.join(folder, "breeze.db")
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE reports (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, channel TEXT, agent TEXT, "
                    "status TEXT, duration_sec REAL, error TEXT, timestamp TEXT)")
        for i, seconds in enumerate([900, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100]):
            con.execute("INSERT INTO reports (run_id, channel, agent, status, duration_sec) VALUES (?, 'c', 'agent004', "
                        "'healthy', ?)", (str(i), seconds))
        con.execute("INSERT INTO reports (run_id, channel, agent, status, duration_sec) VALUES ('x', 'c', 'agent005', 'skipped', 5)")
        con.execute("INSERT INTO reports (run_id, channel, agent, status, duration_sec) VALUES ('x', 'd', 'agent005', 'healthy', 9)")
        con.commit()
        con.close()
        usual = run_progress.usual_times(db, "c")
        if usual != {"agent004": 900.0}:          # the last 5 (700..1100): median 900 (older runs were made another way); skipped and other channels out
            problems.append(f"usual times: {usual}")
    going = {"state": "running", "started_at": now - 300, "current": "agent004", "current_since": now - 50, "spent": {"agent001": 40, "agent004": 100, "agent005": 30},
             "skip": ["agent008"], "revision": 1}
    states = [s["state"] for s in run_progress.steps(going, {}, now)]
    if states != ["done", "done", "done", "now", "next", "next", "next", "skipped"]:          # sent back to the storyboard: the check comes again
        problems.append(f"the steps after a revision: {states}")
    half, late = run_progress.percent(going, {"agent004": 450}, now), run_progress.percent(going, {"agent004": 10}, now)
    if half != 50 or late != 99 or run_progress.percent(going, {}, now) != 42:
        problems.append(f"the share done: {half} (50), {late} (99, never 100 before the end), {run_progress.percent(going, {}, now)} (3 steps of 7)")
    return report("1. time left: usual time per agent minus what this run spent, skipped ones left out", problems)


def case_cancel_refusals():
    problems = []
    sent = []
    kill = lambda pid, sig: sent.append((pid, sig))          # noqa: E731
    running = {"state": "running", "pid": 4321}
    for label, progress, check, group in (("not running", {**running, "state": "finished"}, True, 4321),
                                          ("not the orchestrator", running, False, 4321),
                                          ("not leading its group", running, True, 1),
                                          ("no progress", None, True, 4321)):
        done, _ = run_progress.cancel(progress, kill=kill, getpgid=lambda pid: group, check=lambda pid: check)
        if done:
            problems.append(f"cancelled though {label}")
    done, _ = run_progress.cancel(running, kill=kill, getpgid=lambda pid: 4321, check=lambda pid: True)
    if not done or sent != [(4321, signal.SIGTERM)]:
        problems.append(f"the right run not cancelled: {sent}")
    if run_progress.is_orchestrator(os.getpid()):
        problems.append("this test process taken for an orchestrator")
    import subprocess as sp
    said = lambda argv, **_: sp.CompletedProcess(argv, 0, "python app/agent/agent000_breeze.py\n", "")          # noqa: E731
    real = run_progress.command_line
    run_progress.command_line = lambda pid: real(pid, run=said)
    if not run_progress.is_orchestrator(4321, proc_dir="/no/such/folder"):
        problems.append("without /proc (macOS, Windows) the run is not recognised")
    run_progress.command_line = real
    windows = ("import os\nfor n in ('killpg', 'getpgid', 'getpgrp', 'setpgid'): hasattr(os, n) and delattr(os, n)\n"
               "from app import run_progress as r\nr.lead_group()\nasked = []\nr.subprocess.run = lambda a, **k: asked.append(a[0])\n"
               "print(r.cancel({'state': 'running', 'pid': 4321}, check=lambda p: True), asked)")
    out = sp.run([sys.executable, "-c", windows], cwd=ROOT, capture_output=True, text=True)
    if out.stdout.strip() != "(True, 'stopping') ['taskkill']":
        problems.append(f"without process groups (Windows): {out.stdout} {out.stderr[-300:]}")
    return report("2. the cancel refuses what is not this run's orchestrator; else SIGTERM to its group", problems)


def case_ended_by_force():
    """Windows: the run could write nothing; the preparation it was redoing, already paid for, comes back."""
    from app import prepared
    from app.supervision import ClosingConnection
    problems = []
    with tempfile.TemporaryDirectory() as folder:
        progress = run_progress.Progress(folder, "c", "r1")
        progress.data["stage"] = "remarks"
        progress.start("agent004", 2)
        before = os.path.join(folder, "c", prepared.BEFORE)
        os.makedirs(before)
        with open(os.path.join(before, prepared.FILE), "w", encoding="utf-8") as f:
            f.write('{"spent": 0.5}')
        db = os.path.join(folder, "breeze.db")

        def connect():
            con = sqlite3.connect(db, factory=ClosingConnection)
            con.execute("CREATE TABLE IF NOT EXISTS runs (run_id TEXT, channel TEXT, started_at TEXT, finished_at TEXT, "
                        "duration_sec REAL, overall_status TEXT, topic TEXT, revisions INTEGER, PRIMARY KEY (run_id, channel))")
            return con
        run_progress.cancel(run_progress.read_progress(folder, "c"), kill=lambda *_: None, getpgid=lambda pid: pid,
                            check=lambda pid: True, folder=folder, connect=connect, forced=True)
        said = run_progress.read_progress(folder, "c")
        if said["state"] != "cancelled" or "agent004" not in said["spent"]:
            problems.append(f"its progress: {said}")
        with connect() as con:
            rows = con.execute("SELECT run_id, overall_status, revisions FROM runs").fetchall()
        if [tuple(r) for r in rows] != [("r1", "cancelled", 2)]:
            problems.append(f"its row: {rows}")
        if not os.path.isfile(os.path.join(folder, "c", prepared.FILE)) or os.path.exists(before):
            problems.append("the preparation shown before did not come back")
    return report("6. ended by force (Windows): the site closes the run and puts the preparation back", problems)


FAKE = textwrap.dedent("""
    import os, signal, subprocess, sys, time
    sys.path.insert(0, {root!r})
    from app import run_progress
    signal.signal(signal.SIGTERM, run_progress.on_sigterm)
    progress = run_progress.Progress({folder!r}, "c", "r1")
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    open({child_pid!r}, "w").write(str(child.pid))
    progress.start("agent004")
    try:
        time.sleep(60)
    except run_progress.RunCancelled:
        progress.finish("cancelled")
        sys.exit(130)
""")


def case_cancel_for_real():
    problems = []
    with tempfile.TemporaryDirectory() as folder:
        child_pid = os.path.join(folder, "child.pid")
        script = os.path.join(folder, "agent000_breeze.py")      # its name: what is_orchestrator looks for
        with open(script, "w", encoding="utf-8") as f:
            f.write(FAKE.format(root=ROOT, folder=folder, child_pid=child_pid))
        proc = subprocess.Popen([sys.executable, script], start_new_session=True)
        for _ in range(100):
            progress = run_progress.read_progress(folder, "c")
            if progress and progress.get("current") and os.path.exists(child_pid) and os.path.getsize(child_pid):
                break
            time.sleep(0.1)
        child = int(open(child_pid, encoding="utf-8").read())
        done, reason = run_progress.cancel(run_progress.read_progress(folder, "c"), folder=folder)
        try:
            code = proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            code = None
        time.sleep(0.3)
        child_alive = os.path.exists(f"/proc/{child}") and "Z" not in open(f"/proc/{child}/stat", encoding="utf-8").read().split()[2]
        if not done or code != (1 if os.name == "nt" else 130):
            problems.append(f"the run: cancel {done} ({reason}), exit {code}")
        if child_alive:
            problems.append("its child still runs")
            os.kill(child, signal.SIGKILL)
        if (run_progress.read_progress(folder, "c") or {}).get("state") != "cancelled":
            problems.append(f"its progress: {run_progress.read_progress(folder, 'c')}")
        if (run_progress.read_progress(folder, "c") or {}).get("spent", {}).get("agent004") is None:
            problems.append("the time spent in the agent at work not kept")
    return report("3. a real cancel: the run and its child stop, progress 'cancelled', exit 130", problems)


def case_agent000():
    from app.agent import agent000_breeze as agent000
    problems = []
    with tempfile.TemporaryDirectory() as folder:
        db = os.path.join(folder, "breeze.db")
        saved = (agent000.INSTANCE_DIR, agent000.db_connect, agent000.log_status, agent000._run_channel)
        logged = []

        from app.supervision import ClosingConnection

        def connect():
            con = sqlite3.connect(db, factory=ClosingConnection)
            con.execute("CREATE TABLE IF NOT EXISTS runs (run_id TEXT, channel TEXT, started_at TEXT, finished_at TEXT, "
                        "duration_sec REAL, overall_status TEXT, topic TEXT, revisions INTEGER, PRIMARY KEY (run_id, channel))")
            con.execute("CREATE TABLE IF NOT EXISTS reports (agent TEXT)")
            return con

        def interrupted(route, *args):
            next(a for a in args if isinstance(a, run_progress.Progress)).start("agent004", 2)
            raise run_progress.RunCancelled()
        agent000.INSTANCE_DIR, agent000.db_connect = folder, connect
        agent000.log_status = lambda *a, **k: logged.append(a)
        agent000._run_channel = interrupted
        try:
            agent000.run_channel({"channel_id": "c"}, {}, [], "r1", "skipped")
            problems.append("the cancellation stopped at the channel")
        except run_progress.RunCancelled:
            pass
        finally:
            agent000.INSTANCE_DIR, agent000.db_connect, agent000.log_status, agent000._run_channel = saved
        con = sqlite3.connect(db)
        runs = con.execute("SELECT overall_status, revisions FROM runs").fetchall()
        reports = con.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
        con.close()
        if runs != [("cancelled", 2)] or reports:
            problems.append(f"runs {runs}, reports {reports}")
        if (run_progress.read_progress(folder, "c") or {}).get("state") != "cancelled":
            problems.append("the progress does not say cancelled")
        if not any("cancelled" in a for a in logged):
            problems.append("the cancellation not logged")
    return report("4. agent000: a cancelled channel says so in its progress and runs, no report, and goes on up", problems)


def case_site():
    from app.web import app as web
    from app.web import page
    problems = []
    channel = page.routes()[0]["channel_id"]
    quoted = channel.replace("(", "%28").replace(")", "%29")
    with tempfile.TemporaryDirectory() as folder:
        runs_dir = os.path.join(folder, "runs")
        os.makedirs(runs_dir)
        progress = run_progress.Progress(folder, channel, "r1")      # this process: alive
        progress.start("agent004", 1)
        con = sqlite3.connect(os.path.join(folder, "breeze.db"))
        con.execute("CREATE TABLE reports (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, channel TEXT, agent TEXT, "
                    "status TEXT, duration_sec REAL, error TEXT, timestamp TEXT)")
        for agent, seconds in (("agent004", 600), ("agent005", 120), ("agent010", 300)):
            con.execute("INSERT INTO reports (channel, agent, status, duration_sec) VALUES (?, ?, 'healthy', ?)",
                        (channel, agent, seconds))
        con.commit()
        con.close()
        name = "20261207T120000_test"
        with open(os.path.join(runs_dir, name + ".json"), "w", encoding="utf-8") as f:
            json.dump({"name": name, "channel": channel, "pid": os.getpid(), "started_at": "2026-12-07 12:00:00"}, f)
        cancelled = []
        web.app.config.update(INSTANCE_DIR=folder, RUNS_DIR=runs_dir, SUPERVISION_DB=os.path.join(folder, "sup.db"),
                              CANCELLER=lambda p: (cancelled.append(p["pid"]) or True, "stopping"))
        try:
            client = web.app.test_client()
            html = client.get(f"/channel/{quoted}").get_data(as_text=True)
            for want in ("Cancel the run", 'action="/runs/cancel"', "data-progress", "storyboard", "Left"):
                if want not in html:
                    problems.append(f"the page does not show {want!r}")
            body = client.get(f"/runs/progress/{quoted}").get_json()
            if not body.get("running") or "storyboard" not in body.get("text", "") or "1 " not in body.get("text", ""):
                problems.append(f"/runs/progress: {body}")
            block = body.get("html", "")
            if block.count("<li") != 8 or 'aria-current="step"' not in block or "<progress" not in block or "style=" in block or "<progress" not in html:
                problems.append(f"the block of the run, on the page and refreshed: {block[:300]}")
            if client.post("/runs/cancel", data={"channel": channel, "csrf": "forged"}).status_code != 400 or cancelled:
                problems.append("a cancel without the CSRF token")
            token = client.get_cookie("csrf").value
            response = client.post("/runs/cancel", data={"channel": channel, "csrf": token})
            if cancelled != [os.getpid()] or "run=cancelling" not in response.headers.get("Location", ""):
                problems.append(f"the cancel: {cancelled} {response.headers.get('Location')}")
            meta = json.load(open(os.path.join(runs_dir, name + ".json"), encoding="utf-8"))
            if not meta.get("cancelled_at"):
                problems.append("the site run not marked cancelled")
            meta["pid"] = 999999                                    # gone now
            json.dump(meta, open(os.path.join(runs_dir, name + ".json"), "w", encoding="utf-8"))
            progress.finish("cancelled")
            if [r["state"] for r in web.web_runs() if r["name"] == name] != ["cancelled"]:
                problems.append(f"the run's state: {[r['state'] for r in web.web_runs()]}")
            if client.get(f"/runs/progress/{quoted}").get_json() != {"running": False}:
                problems.append("a cancelled run still in progress")
            client.set_cookie("theme", "dark")
            if 'data-theme="dark"' not in client.get(f"/channel/{quoted}").get_data(as_text=True):
                problems.append("the channel page not dark when chosen (its video theme took the name)")
            if client.get("/runs/progress/breeze_(nope)").status_code != 404:
                problems.append("an unknown channel's progress served")
        finally:
            for key in ("INSTANCE_DIR", "RUNS_DIR", "SUPERVISION_DB", "CANCELLER"):
                web.app.config.pop(key, None)
    return report("5. the site: the step and time left, a Cancel button guarded by CSRF, « cancelled » after", problems)


if __name__ == "__main__":
    results = [case_estimate(), case_cancel_refusals(), case_cancel_for_real(), case_agent000(), case_site(), case_ended_by_force()]
    sys.exit(0 if all(results) else 1)
