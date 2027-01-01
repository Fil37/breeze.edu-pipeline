"""
The keys of .env, and what a test may not do. On 2026-12-23 two tests, run in the real app, paid real models (0.31 $) and left a series and a cost
row in the real physics channel: each test isolated what it knew of, and the series, added later, was not on its list.
So it is held here, for every test, those to come included: a program of app/tests/ (and what it starts) has no key, and cannot write a real channel's files.
  load()          .env into the environment; nothing under test, unless the test says LBREEZE_LIVE_TEST=1 before its imports (it pays, on purpose)
                  and never with LBREEZE_NO_PAID=1 (run_tests.py free): no test pays then, not even those
  under_test()    a program of app/tests/, or one it started
  guard(path)     raises when a test is about to write in the real app/instance/breeze_(...)/ or its costs
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL = os.path.join(BASE_DIR, "app", "instance")


def under_test():
    main = os.path.abspath(getattr(sys.modules.get("__main__"), "__file__", None) or "")
    if main.startswith(os.path.join(BASE_DIR, "app", "tests") + os.sep):
        os.environ["LBREEZE_UNDER_TEST"] = "1"
    return os.environ.get("LBREEZE_UNDER_TEST") == "1"


def live():
    return not under_test() or os.environ.get("LBREEZE_LIVE_TEST") == "1" and os.environ.get("LBREEZE_NO_PAID") != "1"


def may_read(path):
    """The real .env is closed to a test; the one a test writes for itself is not."""
    return live() or os.path.abspath(path) != os.path.join(BASE_DIR, ".env")


def load(path=None):
    if not may_read(path or os.path.join(BASE_DIR, ".env")):
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        return                         # python-dotenv not installed: the variables already in the environment
    load_dotenv(path or os.path.join(BASE_DIR, ".env"))


def guard(path):
    if not under_test():
        return
    try:
        inside = os.path.relpath(os.path.abspath(path), REAL)
    except ValueError:                 # Windows: another disk, so not the real folder
        return
    if inside.startswith("breeze_(") or inside == "costs_history.json":
        raise RuntimeError(f"a test was about to write the real {inside}: give it a temporary folder")
