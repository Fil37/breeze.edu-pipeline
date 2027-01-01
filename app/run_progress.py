"""
A run's progress, its time left and its cancellation (user request 2026-12-07: « je veux un bouton cancel pour les
runs et voir sur le site le temps d'estimation restant »).

agent000 writes app/instance/<channel>/progress.json as it goes (Progress): its pid, the agent at work and since
when, the seconds already spent in each agent (a revision calls agent004 and agent005 again), the agents skipped.
The site reads it (read_progress), estimates the time left from this channel's past runs (estimate: per agent, the
median of its total time in a run, revisions included, over the last runs; minus what this run already spent in it)
and can cancel the run (cancel: SIGTERM to the run's process group, after checking that the pid is still this
orchestrator, never a process found by name). agent000 turns the signal into RunCancelled, closes its run as
'cancelled' and stops: everything it started (Chromium, ffmpeg) is in its group and gets the signal too.
"""

from __future__ import annotations

import json
import os
import signal
import sqlite3
import statistics
import subprocess
import time

PIPELINE = ("agent001", "agent002", "agent003", "agent004", "agent005", "agent010", "agent007", "agent008")
HISTORY_RUNS = 5             # the last runs of the channel an agent's usual time is taken from
ORCHESTRATOR = "agent000_breeze.py"
STALE_SEC = 6 * 3600         # a progress file left 'running' by a process that is gone is not shown as running


class RunCancelled(BaseException):
    """SIGTERM in agent000: a BaseException, so that no agent's `except Exception` swallows it."""


def path_for(instance_dir, channel):
    return os.path.join(instance_dir, channel, "progress.json")


class Progress:
    """What agent000 writes for the site, at each agent's start and end (one small JSON file, replaced whole)."""

    def __init__(self, instance_dir, channel, run_id, skip=()):
        self.path = path_for(instance_dir, channel)
        self.data = {"run_id": run_id, "channel": channel, "pid": os.getpid(), "started_at": time.time(),
                     "skip": sorted(skip), "current": None, "current_since": None, "spent": {}, "revision": 0,
                     "state": "running"}
        self.save()

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f)
            os.replace(tmp, self.path)
        except OSError:
            pass                              # the progress is a display: it never stops a run

    def start(self, agent, revision=None):
        self.data.update(current=agent, current_since=time.time())
        if revision is not None:
            self.data["revision"] = revision
        self.save()

    def end(self, agent):
        if self.data.get("current") == agent and self.data.get("current_since"):
            spent = self.data["spent"]
            spent[agent] = round(spent.get(agent, 0) + time.time() - self.data["current_since"], 1)
        self.data.update(current=None, current_since=None)
        self.save()

    def finish(self, state):
        if self.data.get("current"):
            self.end(self.data["current"])
        self.data.update(state=state, finished_at=time.time())
        self.save()


def read_progress(instance_dir, channel, alive=None):
    """The channel's progress, or None. A 'running' one whose process is gone reads 'interrupted'."""
    try:
        with open(path_for(instance_dir, channel), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if data.get("state") == "running":
        gone = alive is not None and not alive(data.get("pid"))
        if gone or time.time() - float(data.get("started_at") or 0) > STALE_SEC:
            data["state"] = "interrupted"
    return data


def usual_times(db_path, channel, runs=HISTORY_RUNS):
    """{agent: median seconds of its total time in one run} over the channel's last `runs` runs where it ran."""
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    except sqlite3.Error:
        return {}
    try:
        rows = con.execute("SELECT agent, duration_sec FROM reports WHERE channel=? AND status NOT IN ('skipped', 'not_run') "
                           "AND duration_sec > 0 ORDER BY id DESC", (channel,)).fetchall()
    except sqlite3.Error:
        return {}
    finally:
        con.close()
    seen = {}
    for agent, seconds in rows:
        if agent in PIPELINE and len(seen.setdefault(agent, [])) < runs:
            seen[agent].append(float(seconds))
    return {agent: statistics.median(values) for agent, values in seen.items() if values}


def estimate(progress, usual, now=None):
    """{elapsed, left, current, over, basis}: the seconds left = for each agent still to come (or at work), its usual
    time minus what this run already spent in it; `over`: the agent at work is past its usual time (left then counts
    only what comes after it). None without a running progress or without any usual time."""
    if not progress or progress.get("state") != "running" or not usual:
        return None
    now = now or time.time()
    spent = dict(progress.get("spent") or {})
    current = progress.get("current")
    if current and progress.get("current_since"):
        spent[current] = spent.get(current, 0) + max(0.0, now - float(progress["current_since"]))
    skip = set(progress.get("skip") or [])
    left, over = 0.0, False
    for agent in PIPELINE:
        if agent in skip or agent not in usual:
            continue
        rest = usual[agent] - spent.get(agent, 0)
        if agent == current and rest <= 0:
            over = True
        left += max(0.0, rest)
    return {"elapsed": round(now - float(progress.get("started_at") or now)), "left": round(left), "current": current,
            "over": over, "basis": len(usual), "revision": progress.get("revision", 0)}


def steps(progress, usual, now=None):
    """[{agent, state: done | now | next | skipped, spent, usual}] of the pipeline, in order. A revision goes back: the steps after the one at work are to
    come again, whatever they already took."""
    now, current, spent = now or time.time(), progress.get("current"), dict(progress.get("spent") or {})
    skip = set(progress.get("skip") or [])
    if current and progress.get("current_since"):
        spent[current] = spent.get(current, 0) + max(0.0, now - float(progress["current_since"]))
    at = PIPELINE.index(current) if current in PIPELINE else max((PIPELINE.index(a) + 1 for a in spent if a in PIPELINE), default=0)
    return [{"agent": a, "spent": spent.get(a), "usual": usual.get(a),
             "state": "skipped" if a in skip else "now" if a == current else "done" if i < at else "next"} for i, a in enumerate(PIPELINE)]


def percent(progress, usual, now=None):
    """0 to 99: the time spent over the time expected in all; without any usual time, the steps done. 100 only when the run is over."""
    now, guess = now or time.time(), estimate(progress, usual, now)
    if guess:
        share = guess["elapsed"] / max(1, guess["elapsed"] + guess["left"])
    else:
        rows = [s for s in steps(progress, usual, now) if s["state"] != "skipped"]
        share = sum(s["state"] == "done" for s in rows) / max(1, len(rows))
    return max(0, min(99, int(100 * share)))


def command_line(pid, run=subprocess.run):
    """The command of a process where there is no /proc; empty when it is gone or cannot be read."""
    try:
        argv = (["powershell", "-NoProfile", "-Command", f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"]
                if os.name == "nt" else ["ps", "-o", "command=", "-p", str(int(pid))])
        return run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20).stdout or ""
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return ""


def stop_group(pid, sig):
    """The run and all it started. Windows has no process group and no SIGTERM: the whole tree is ended."""
    if not hasattr(os, "killpg"):
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=20)
    else:
        os.killpg(pid, sig)


def group_of(pid):
    return os.getpgid(pid) if hasattr(os, "getpgid") else pid


def is_orchestrator(pid, proc_dir="/proc"):
    """The pid is still an agent000 (not another process that got its number since)."""
    if not os.path.isdir(proc_dir):          # ANY_SYSTEM (2027-01-01): macOS and Windows have no /proc
        return ORCHESTRATOR in command_line(pid)
    try:
        with open(os.path.join(proc_dir, str(int(pid)), "cmdline"), "rb") as f:
            return ORCHESTRATOR in f.read().decode("utf-8", "replace")
    except (OSError, ValueError, TypeError):
        return False


def close_ended(progress, folder, connect=None):
    """CANCEL_BY_FORCE (2027-01-01): Windows ends a run without warning it, so agent000 writes nothing. What it does on
    its own elsewhere is done here: the progress, its row in `runs`, and the preparation already paid for comes back."""
    from app import prepared
    channel, stage = progress["channel"], progress.get("stage")
    closing = Progress.__new__(Progress)
    closing.path, closing.data = path_for(folder, channel), progress
    closing.finish("cancelled")
    if connect:
        started = float(progress.get("started_at") or time.time())
        stamp = lambda at: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))          # noqa: E731
        with connect() as conn:
            conn.execute("INSERT OR REPLACE INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (progress["run_id"], channel, stamp(started), stamp(time.time()), round(time.time() - started, 3),
                          "cancelled", None, progress.get("revision", 0)))
    where = os.path.join(folder, channel)
    if not prepared.read(channel, folder=where):
        if stage in ("remarks", "prepare"):
            prepared.restore(channel, "the run stopped before its end", folder=where)
        elif stage == "approved":
            prepared.stopped(channel, "the run stopped before its end", folder=where)


def cancel(progress, kill=stop_group, getpgid=group_of, check=is_orchestrator, folder=None, connect=None, forced=None):
    """SIGTERM to a running run's process group. Returns (done, reason). Ended by force (Windows): `folder`, the
    instance's, and `connect`, its base, are what close_ended writes in."""
    if not progress or progress.get("state") != "running":
        return False, "no run in progress"
    pid = progress.get("pid")
    if not isinstance(pid, int) or pid <= 1 or not check(pid):
        return False, "the run's process is gone"
    try:
        if getpgid(pid) != pid:          # agent000 leads its group (lead_group): else only it would stop
            return False, "the run does not lead its process group"
        kill(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError) as exc:
        return False, f"not stopped: {type(exc).__name__}"
    if folder and (not hasattr(os, "killpg") if forced is None else forced):
        close_ended(progress, folder, connect)
    return True, "stopping"


def lead_group():
    """agent000 at its start: the leader of its own process group, so that a cancel reaches all it starts."""
    if not hasattr(os, "getpgrp"):           # Windows: taskkill follows the tree, no group needed
        return
    try:
        if os.getpgrp() != os.getpid():
            os.setpgid(0, 0)
    except OSError:
        pass


def on_sigterm(signum, frame):
    raise RunCancelled()
