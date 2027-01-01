"""
Which tests a change concerns (2026-12-25, the user: « lancer les tests dans le périmètre du changement uniquement »).

Each test that passes leaves what it used (trace/sitecustomize.py) with its state at that moment: the functions it entered, the files it read, the folders it
listed. `python app/tests/run_tests.py changed` runs again the tests for which one of these is no longer the same, and the tests never recorded.

What it does not see: a constant changed in a module of which the test entered no function; a process killed before it could write its notes. That is why the
whole suite stays: before a real video, or after a change of the common code.
"""

import ast
import functools
import glob
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAP = os.path.join(ROOT, "app", "instance", "tests_seen.json")
LIVING = {"app/assets/footage/index.json", "app/schemas/pronunciations.json"}      # written by the runs themselves: not a change of the program
short = lambda text: hashlib.sha1(text if isinstance(text, bytes) else text.encode()).hexdigest()[:12]      # noqa: E731


@functools.lru_cache(maxsize=None)
def code_state(path):
    """{function: its state, "": the rest of the module}, comments and layout left out; {} when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except (OSError, SyntaxError, ValueError):
        return {}
    found, rest = {}, []

    def walk(body, prefix, rest):
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found[prefix + node.name] = short(found.get(prefix + node.name, "") + ast.dump(node))
            elif isinstance(node, ast.ClassDef):
                walk(node.body, f"{prefix}{node.name}.", rest)
                rest.append(node.name + "".join(map(ast.dump, node.bases + node.decorator_list)))
            else:
                rest.append(ast.dump(node))
    walk(tree.body, "", rest)
    found[""] = short("\n".join(rest))
    return found


@functools.lru_cache(maxsize=None)
def file_state(path):
    try:
        with open(path, "rb") as f:
            return short(f.read())
    except OSError:
        return "absent"


@functools.lru_cache(maxsize=None)
def folder_state(path):
    try:
        return short("\n".join(sorted(n for n in os.listdir(path) if not n.startswith((".", "__pycache__")) and not n.endswith((".tmp", ".pyc")))))
    except OSError:
        return "absent"


def state_of(key):
    kind, path, name = key.split("|", 2)
    full = os.path.join(ROOT, path)
    if kind == "code":
        return code_state(full).get(name, "absent")
    return file_state(full) if kind == "file" else folder_state(full)


def used(folder):
    """What one test's processes used, as keys."""
    keys = set()
    for path in glob.glob(os.path.join(folder, "*.json")):
        with open(path, encoding="utf-8") as f:
            note = json.load(f)
        for where, name in note["entered"]:
            at = os.path.relpath(where, ROOT)  # ANY_SYSTEM: the trace keeps only files of the project
            if name in ("<module>", "<lambda>", "<genexpr>") or name not in code_state(where):      # a module entered only at its import: not a use of it...
                if not (name == "<module>" and len(code_state(where)) > 1):                          # ...unless it only holds constants
                    keys.add(f"code|{at}|")
                continue
            keys |= {f"code|{at}|{name}", f"code|{at}|"}
        keys |= {f"file|{os.path.relpath(p, ROOT)}|" for p in note["opened"]} | {f"folder|{os.path.relpath(p, ROOT)}|" for p in note["listed"]}  # ANY_SYSTEM: the trace keeps only files of the project
    return {k for k in keys if k.split("|")[1] not in LIVING and "/media/" not in k and "__pycache__" not in k}


def load():
    try:
        with open(MAP, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def record(name, folder, passed):
    """After a test: its uses and their state when it passed; forgotten when it failed, so that it runs again."""
    seen = load()
    seen.pop(name, None)
    if passed:
        seen[name] = {k: state_of(k) for k in sorted(used(folder) | {f"code|app/tests/{name}|{n}" for n in code_state(os.path.join(ROOT, "app", "tests", name))})}
    os.makedirs(os.path.dirname(MAP), exist_ok=True)
    with open(MAP + ".tmp", "w", encoding="utf-8") as f:
        json.dump(seen, f)
    os.replace(MAP + ".tmp", MAP)


def concerned(names, seen=None):
    """{test: why} of the tests a change concerns."""
    for cached in (code_state, file_state, folder_state):
        cached.cache_clear()
    seen, why = load() if seen is None else seen, {}
    for name in names:
        if name not in seen:
            why[name] = "never recorded"
            continue
        changed = [k for k, state in seen[name].items() if state_of(k) != state]
        if changed:
            _, path, function = changed[0].split("|", 2)
            why[name] = path + (f" ({function})" if function else "") + (f" and {len(changed) - 1} more" if len(changed) > 1 else "")
    return why
