"""Every name a function uses exists somewhere in its file: a variable of another function, or a module never imported, only crashes when the line runs,
and a trial of 5 minutes was lost each time (« name 'steps' is not defined », four trials of round 15; `json` in agent001 before it, 2026-12-25)."""
import builtins
import glob
import os
import symtable
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def unknown(source, name="<code>"):
    top = symtable.symtable(source, name, "exec")
    known = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()} | set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__spec__", "__path__", "__annotations__"}

    def tables(table):
        yield table
        for child in table.get_children():
            yield from tables(child)
    every = list(tables(top))
    known |= {s.get_name() for t in every for s in t.get_symbols() if s.is_declared_global() and s.is_assigned()}
    return sorted({(s.get_name(), t.get_name()) for t in every for s in t.get_symbols() if s.is_referenced() and s.is_global() and s.get_name() not in known})


def main():
    problems = []
    if unknown("def a(steps):\n    return steps\ndef b():\n    return steps\n") != [("steps", "b")]:
        problems.append("a variable of another function is not seen")
    files = [f for f in glob.glob(os.path.join(ROOT, "app", "**", "*.py"), recursive=True) if os.sep + "instance" + os.sep not in f]
    for path in files:
        with open(path, encoding="utf-8") as fh:
            problems += [f"{os.path.relpath(path, ROOT)}: « {name} » in {where} is defined nowhere" for name, where in unknown(fh.read(), path)]  # ANY_SYSTEM: both inside the project
    print(f"{'FAIL' if problems else 'PASS'}  names: {len(files)} files read")
    for problem in problems:
        print(f"      problem: {problem}")
    return not problems


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
