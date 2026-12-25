"""Loaded by every Python a test starts (run_tests.py puts this folder on PYTHONPATH): notes what the test really used, for app/tests/scope.py.
Functions entered (sys.monitoring, each one reported once: nearly free), project files opened, project folders listed. One JSON per process, at its end."""
import atexit
import json
import os
import sys

OUT, ROOT = os.environ.get("TEST_TRACE_DIR"), os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if OUT and hasattr(sys, "monitoring"):
    entered, opened, listed = set(), set(), set()
    mine = lambda path: isinstance(path, str) and os.path.abspath(path).startswith(ROOT + os.sep) and "/.venv/" not in path and "/app/instance/" not in path      # noqa: E731

    def on_start(code, _offset):
        if mine(code.co_filename):
            entered.add((os.path.abspath(code.co_filename), code.co_qualname.split(".<locals>")[0]))
        return sys.monitoring.DISABLE

    def on_event(event, args):                          # never raises: an exception here would refuse the opening itself
        try:
            note(event, args)
        except Exception:                               # noqa: BLE001
            pass

    def note(event, args):
        if event == "open" and args and mine(args[0]) and not (isinstance(args[1], str) and set(args[1]) & set("wax+")):
            if not (args[0].endswith((".py", ".pyc")) and any("importlib" in str(f.f_globals.get("__name__", "")) for f in callers())):
                opened.add(os.path.abspath(args[0]))
        elif event in ("os.listdir", "os.scandir") and args and mine(args[0]):
            listed.add(os.path.abspath(args[0]))

    def callers():
        frame = sys._getframe(1)
        for _ in range(8):
            if frame is None:
                return
            yield frame
            frame = frame.f_back

    def save():
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, f"{os.getpid()}.json"), "w", encoding="utf-8") as f:
            json.dump({"entered": sorted(entered), "opened": sorted(opened), "listed": sorted(listed)}, f)

    sys.monitoring.use_tool_id(4, "breeze-tests")
    sys.monitoring.register_callback(4, sys.monitoring.events.PY_START, on_start)
    sys.monitoring.set_events(4, sys.monitoring.events.PY_START)
    sys.addaudithook(on_event)
    atexit.register(save)
