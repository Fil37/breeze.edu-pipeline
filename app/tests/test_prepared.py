"""
Check « Préparer » (the user, 2026-12-28): the run stops before the voice with what it made, remarks go back to their scene, « Valider et lancer » makes
exactly what was shown. The agents are stubbed, app/instance/ is never touched.
  1. --prepare: no voice, prepared.json waits; pictures or a review still wrong after the revisions: shown with what is wrong, never delivered
  2. --remarks: the writer and the drawer get them on their scene, then it waits again, the money spent added up
  3. --approved: the voice, nothing written again, then nothing waits; what the page's check sends back is still drawn again
  4. a file changed since: nothing to approve
  5. the site: Prepare, the pictures, the remarks, the approval; a forged picture name refused
"""

import contextlib
import io
import json
import os
import sqlite3
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app.agent as helpers                             # noqa: E402
from app import prepared, provenance                    # noqa: E402
from app.agent import agent000_breeze as orchestrator   # noqa: E402
from app.agent import agent008_platformpublisher        # noqa: E402

CHANNEL = "breeze_(test)"
ROUTE = {"channel_id": CHANNEL, "name": "Test", "domain": "electronics", "schedule_cron": "0 6 * * *", "enabled": True}


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def write(folder, name, content):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        json.dump(content, f, ensure_ascii=False)


def run(root, argv, qa="healthy", seen=(), gate=(), broken=None, look=None):
    """The orchestrator on stubs: [(agent, its feedback)], what it printed."""
    folder, called = os.path.join(root, CHANNEL), []
    write(os.path.join(root, "schemas"), "settings.json", {"max_revisions": 1})
    write(os.path.join(root, "schemas"), "routes.json", [ROUTE])
    write(os.path.join(root, "schemas"), "words.json", {"x": 1})
    seen, gate = list(seen), list(gate)
    with contextlib.suppress(OSError):
        os.remove(os.path.join(root, "breeze.db"))         # two runs in the same second have the same number

    def agent(name):
        def go(channel_id, settings, routes):
            told = os.environ.get(orchestrator.QA_FEEDBACK_ENV)
            called.append((name, json.loads(told) if told else None))
            if name == broken:
                return {"status": "critical", "output_path": None, "error": "model down"}
            if name == "agent001":
                write(folder, "research.json", {"concept": "C"})
            if name == "agent003":
                write(folder, "script.json", {"n": len(called), "scenes": [{"scene_id": 1, "narration_text": "a"}, {"scene_id": 2, "narration_text": "b"}]})
            if name == "agent004":
                write(folder, "storyboard.json", {"n": len(called), "scenes": []})
            if name == "agent005":
                write(folder, "qa.json", {"verdict": "pass" if qa == "healthy" else "reject", "blocking_count": 0 if qa == "healthy" else 1, "reject_to": "agent003", "issues": [{"scene_id": "1", "text": "faux", "severity": "blocking"}]})
                return {"status": qa, "output_path": None, "error": None}
            if name in ("agent010", "agent008"):              # their REAL condition on the review: stubbed away, it hid that an approved video was refused (2026-12-28)
                refused = agent008_platformpublisher.qa_problem(folder)
                if refused:
                    return {"status": "critical", "output_path": None, "error": refused}
            if name == "agent010":
                write(folder, "render_manifest.json", {"gate": gate.pop(0) if gate else []})
            return {"status": "healthy", "output_path": None, "error": None}
        return go

    connect = orchestrator.db_connect

    def db_connect():
        saved = helpers.DB_PATH, helpers.INSTANCE_DIR
        helpers.DB_PATH, helpers.INSTANCE_DIR = os.path.join(root, "breeze.db"), root
        try:
            return connect()
        finally:
            helpers.DB_PATH, helpers.INSTANCE_DIR = saved
    patched = {"AGENTS": {n: agent(n) for n in orchestrator.AGENTS}, "SCHEMAS_DIR": os.path.join(root, "schemas"), "INSTANCE_DIR": root, "db_connect": db_connect,
               "REPORTS_PATH": os.path.join(root, "reports.json"), "ROWS_PATH": os.path.join(root, "rows.json"), "log_status": lambda *a, **k: None, "skill_active": lambda name: True,
               "render_problems": lambda manifest: manifest["gate"], "drawn_channel": lambda c: True, "placed": types.SimpleNamespace(of_the_script=lambda *a: False),
               "look": look or types.SimpleNamespace(check=lambda c, f: {"problems": seen.pop(0) if seen else []}, ALWAYS=orchestrator.look.ALWAYS, MODEL="m")}
    originals, before, out = {n: getattr(orchestrator, n) for n in patched}, (provenance.INSTANCE_DIR, helpers.RUN_ID, prepared._folder), io.StringIO()
    code = 0
    try:
        for n, v in patched.items():
            setattr(orchestrator, n, v)
        provenance.INSTANCE_DIR, prepared._folder = root, lambda c: (_ for _ in ()).throw(AssertionError("the run looked in the real folder: a test erased what waited there (2026-12-28)"))
        with contextlib.redirect_stdout(out):
            orchestrator.main(["--channel", CHANNEL, *argv])
    except SystemExit as exc:
        code = exc.code
    finally:
        for n, v in originals.items():
            setattr(orchestrator, n, v)
        provenance.INSTANCE_DIR, helpers.RUN_ID, prepared._folder = before
        os.environ.pop(provenance.RUN_ID_ENV, None)
    return called, out.getvalue(), code


names = lambda called: [n for n, _ in called]                  # noqa: E731
VOICE = {"agent010", "agent007", "agent008", "agent009"}
wrong = [{"scene_id": "2", "text": "vide", "kind": "empty", "to": "agent004"}]


def case_prepare():
    problems = []
    with tempfile.TemporaryDirectory() as root:
        called, out, _ = run(root, ["--prepare", "--topic", "t"])
        folder = os.path.join(root, CHANNEL)
        if VOICE & set(names(called)) or not prepared.read(CHANNEL, folder) or "waits for your yes" not in out:
            problems.append(f"prepared: {names(called)} {prepared.read(CHANNEL, folder)}")
        for what, kw in (("pictures", {"seen": [wrong, wrong, wrong]}), ("review", {"qa": "revision_needed", "seen": [wrong]})):
            called, out, _ = run(root, ["--prepare"], **kw)
            kept = prepared.read(CHANNEL, folder)
            if VOICE & set(names(called)) or not kept or not any("vide" in p for p in kept["problems"]):
                problems.append(f"{what} still wrong: {names(called)} {kept}")
        ceiling, orchestrator.REVISION_COST = orchestrator.REVISION_COST, 99      # the spending limit: 1.54 $ thrown away and « failed » (2026-12-30)
        try:
            for what, kw in (("review", {"qa": "revision_needed"}), ("pictures", {"seen": [wrong]})):
                called, _, code = run(root, ["--prepare"], **kw)
                kept = prepared.read(CHANNEL, folder)
                if code or VOICE & set(names(called)) or not kept or "limite" not in kept["problems"][0] or len(kept["problems"]) < 2:
                    problems.append(f"the spending limit ({what}) throws away what was prepared: {code} {kept}")
            called, out, _ = run(root, [], qa="revision_needed")
            if VOICE & set(names(called)) - {"agent009"} or "spending ceiling" not in out:
                problems.append("an ordinary run over the limit goes on")
        finally:
            orchestrator.REVISION_COST = ceiling
        blind = types.SimpleNamespace(check=lambda c, f: (_ for _ in ()).throw(RuntimeError("no network")), ALWAYS=(), MODEL="m")
        _, _, code = run(root, ["--prepare"], look=blind)
        kept = prepared.read(CHANNEL, folder)
        if code or not kept or "contrôlées" not in kept["problems"][0]:
            problems.append(f"pictures that could not be looked at throw everything away: {code} {kept}")
        called, _, _ = run(root, [])                           # an ordinary run: as before, and nothing waits any more
        if names(called).count("agent010") != 1 or prepared.read(CHANNEL, folder):
            problems.append(f"an ordinary run: {names(called)}")
    return report("1. it stops before the voice, with what is still wrong", problems)


def case_remarks_and_yes():
    problems = []
    with tempfile.TemporaryDirectory() as root:
        folder = os.path.join(root, CHANNEL)
        run(root, ["--prepare"])
        called, _, _ = run(root, ["--remarks", json.dumps({"2": "montre la 3 × 3", "1": " "})])
        told = dict((n, f) for n, f in called if f)
        if names(called)[:2] != ["agent003", "agent004"] or "agent001" in names(called) or VOICE & set(names(called)):
            problems.append(f"remarks: {names(called)}")
        issues = (told.get("agent003") or {}).get("blocking_issues") or []
        if [i["scene_id"] for i in issues] != ["2"] or "3 × 3" not in issues[0]["text"] or "agent005" in told:
            problems.append(f"the remark is not on its scene: {told}")
        if (prepared.read(CHANNEL, folder) or {}).get("rounds") != 2:
            problems.append(f"it does not wait again: {prepared.read(CHANNEL, folder)}")
        shown = prepared.marks(folder)
        called, _, _ = run(root, ["--approved"])
        if {"agent001", "agent002", "agent003", "agent004", "agent005"} & set(names(called)) or not {"agent010", "agent007", "agent008", "agent009"} <= set(names(called)):
            problems.append(f"approved: {names(called)}")
        if prepared.marks(folder) != shown or prepared.read(CHANNEL, folder):
            problems.append("approved: what was shown was changed, or still waits")
        run(root, ["--prepare"])
        called, _, _ = run(root, ["--approved"], gate=[["scene 2: overlap"]], qa="revision_needed", seen=[wrong])      # the reviewer would send the text back: it is not asked
        if names(called).count("agent010") != 2 or "agent004" not in names(called) or {"agent003", "agent005"} & set(names(called)):
            problems.append(f"approved, then a defect of the page: {names(called)}")
        run(root, ["--prepare"], qa="revision_needed")          # the reviewer still says no, the user says yes
        called, _, _ = run(root, ["--approved"])
        if "agent008" not in names(called) or prepared.read(CHANNEL, folder):
            problems.append(f"the user's yes is not enough: {names(called)}")
        run(root, ["--prepare"])
        run(root, ["--approved"], gate=[["scene 2: overlap"]] * 5)
        if "overlap" not in str((prepared.read(CHANNEL, folder) or {}).get("stopped")):
            problems.append("a video that could not be finished: nothing says why")
        run(root, ["--prepare"])
        write(folder, "script.json", {"scenes": []})
        called, _, code = run(root, ["--approved"])
        if called or not code:
            problems.append(f"a script changed since is approved: {names(called)} {code}")
    return report("2 to 4. remarks on their scene, then exactly what was shown", problems)


def case_not_lost():
    problems = []
    with tempfile.TemporaryDirectory() as root:
        folder = os.path.join(root, CHANNEL)
        run(root, ["--prepare"])
        with contextlib.closing(sqlite3.connect(os.path.join(root, "breeze.db"))) as conn:
            state = conn.execute("SELECT overall_status FROM runs").fetchone()[0]
        if state != "prepared":
            problems.append(f"a prepared video is recorded « {state} »: its subject counts as made")
        shown = prepared.marks(folder)
        _, _, code = run(root, ["--remarks", '{"1": "x"}'], broken="agent004")
        kept = prepared.read(CHANNEL, folder) or {}
        if prepared.marks(folder) != shown or "model down" not in str(kept.get("not_applied")) or code != 1:
            problems.append(f"remarks that fail lose what was prepared: {kept} {code}")
        run(root, ["--remarks", '{"1": "x"}'])
        kept = prepared.read(CHANNEL, folder) or {}
        if prepared.marks(folder) == shown or kept.get("not_applied") or os.path.isdir(os.path.join(folder, prepared.BEFORE)):
            problems.append(f"remarks after a failure: {kept}")
        shown = prepared.marks(folder)
        run(root, ["--prepare"], broken="agent004")          # a new preparation that fails erased the one that waited (Maxwell 2/4, 2026-12-28)
        kept = prepared.read(CHANNEL, folder) or {}
        if prepared.marks(folder) != shown or "model down" not in str(kept.get("not_applied")):
            problems.append(f"a new preparation that fails loses the one that waited: {kept}")
        run(root, ["--prepare"])
        kept = prepared.read(CHANNEL, folder) or {}
        if not kept or kept.get("not_applied") or kept.get("rounds") != 1 or os.path.isdir(os.path.join(folder, prepared.BEFORE)):
            problems.append(f"a new preparation after a failure: {kept}")
        _, _, code = run(root, ["--approved"], broken="agent010")
        if code != 1 or "model down" not in str((prepared.read(CHANNEL, folder) or {}).get("stopped")):
            problems.append("a stopped approval says nothing, or is « succeeded »")
        _, _, code = run(root, ["--approved"])
        if code or prepared.read(CHANNEL, folder):
            problems.append("it cannot be launched again")
    return report("2d. what was prepared is never lost, nor counted as made", problems)


def case_words():
    from app.pieces import DRAWN, placed
    problems = []
    if not any("point E" in w for w in prepared.as_written("Voici le signe nabla point E. Il égale rô, la charge par volume.")):
        problems.append("the page spells the voice's words")
    scene = {"scene_id": 1, "narration_text": "a", "show": {"piece": "FIELD_BOX", "state": {"kind": "electric"}}}
    board = {"visual_brief": {"actions": [{"action": "set_state", "at": n, "state": {"step": n}} for n in range(1, 5)]}}
    if "ε₀" not in placed.told(scene, board)["what appears"][-1]["appears"]:
        problems.append("the reviewer is not told of ε₀, which is drawn")
    from test_drawn_pieces import EXAMPLES
    for name, state in EXAMPLES.items():                      # every drawing: nothing written is hidden from the reviewer
        for layer in DRAWN[name].draw(state, *DRAWN[name].size)["layers"]:
            told = set(placed.texts_of(layer, scale=False).split(" | ")) | set(placed.greys_of(layer).split(" | "))
            if set(placed.texts_of(layer).split(" | ")) - told - {"a drawing without text"}:
                problems.append(f"{name}: a text is not told")
    return report("2c. the reviewer is told every word drawn, the page shows the words as written", problems)


def case_free():
    problems = []
    with tempfile.TemporaryDirectory() as folder:
        one, two = {"piece": "MATRIX", "state": {"kind": "a"}}, {"piece": "MATRIX", "state": {"kind": "b"}}
        write(folder, "outline.json", {"series": {"kept": [one, two]}})
        write(folder, "script.json", {"scenes": [{"scene_id": 1, "show": one}, {"scene_id": 2, "show": two}]})
        prepared.free_scenes("c", {"2"}, folder)
        left = json.load(open(os.path.join(folder, "outline.json"), encoding="utf-8"))["series"]["kept"]
        if left != [one]:
            problems.append(f"a scene kept word for word would write over the remark: {left}")
    return report("2b. a remark frees a scene kept word for word", problems)


def case_site():
    import test_web_runs as t
    client, token, started, root = t.setup()
    problems, folder = [], os.path.join(root, t.CHANNEL)
    post = lambda **data: client.post("/runs/start", data={"channel": t.CHANNEL, "csrf": token, **data})      # noqa: E731
    if "nothing-prepared" not in post(stage="approved").headers["Location"] or started:
        problems.append("approved with nothing prepared")
    post(stage="prepare", topic="L'inverse")
    if "--prepare" not in started[0].argv or "--topic=L'inverse" not in started[0].argv:
        problems.append(f"prepare: {started[0].argv}")
    started[0].code = 0
    write(folder, "script.json", {"title": "T", "series": {"question": "Q ?", "subject": "S"}, "scenes": [{"scene_id": 1, "narration_text": "Un <b>champ</b>."}]})
    write(folder, "storyboard.json", {"scenes": [{"scene_id": 1, "visual_brief": {"text_overlay": {"title": "Le titre"}}}]})
    write(folder, "series.json", {"series": [{"parts": [{"question": "Q ?", "idea": "i"}, {"question": "Suite ?", "idea": "j"}], "subject": "S", "left_out": [{"question": "Oubli ?", "idea": "k", "example": "l", "why": "cas général", "shows": ["LOAN"]}, {"question": "Sans dessin ?", "idea": "k", "example": "l", "why": "w", "shows": []}]}]})
    write(os.path.join(folder, "look"), "look.json", {"pictures": [{"id": "1.1", "says": "Un <b>champ</b>.", "image": "look_1_1.jpg"}, {"id": "1.2", "says": "x", "image": "../../.env"}]})
    open(os.path.join(folder, "look", "look_1_1.jpg"), "wb").write(b"x")
    prepared.mark(t.CHANNEL, "r", 0.4, ["un défaut"], folder)
    html = client.get(f"/channel/{t.CHANNEL}").get_data(as_text=True)
    for need in ("Suite ?", "Le titre", "look_1_1.jpg", "un défaut", "0,40 $", 'name="remark_1"', "Un &lt;b&gt;"):
        if need not in html:
            problems.append(f"the page lacks {need!r}")
    if html.count('action="/series/add"') != 1 or "Sans dessin ?" not in html:
        problems.append("what the parts leave out is not shown, or its button")
    import app.agent as agent
    real, agent.channel_dir = agent.channel_dir, lambda channel: folder
    try:
        add = lambda **data: client.post("/series/add", data={"channel": t.CHANNEL, "subject": "S", "question": "Oubli ?", **data}).status_code      # noqa: E731
        if add(csrf="forged") != 400 or add(csrf=token) != 302 or len(started) != 1:
            problems.append("« add this part »: without its token, or it starts a run")
    finally:
        agent.channel_dir = real
    if len(json.load(open(os.path.join(folder, "series.json"), encoding="utf-8"))["series"][0]["parts"]) != 3 or not prepared.read(t.CHANNEL, folder):
        problems.append("the part is not added, or what waited no longer waits")
    if ".env" in html or client.get(f"/prepared/look_1_1.jpg/{t.CHANNEL}").status_code != 200 or client.get(f"/prepared/look.json/{t.CHANNEL}").status_code != 404:
        problems.append("the pictures' addresses")
    if "no-remark" not in post(stage="remarks", remark_1=" ").headers["Location"] or len(started) != 1:
        problems.append("an empty remark starts a run")
    post(stage="remarks", remark_1="plus gros")
    if started[-1].argv[-1] != '--remarks={"1": "plus gros"}':
        problems.append(f"remarks: {started[-1].argv}")
    started[-1].code = 0
    post(stage="approved")
    if "--approved" not in started[-1].argv or any(a.startswith("--topic") for a in started[-1].argv):
        problems.append(f"approved: {started[-1].argv}")
    started[-1].code = 0
    name = max(n[:-5] for n in os.listdir(os.path.join(root, "runs")) if n.endswith(".json"))
    with open(os.path.join(root, "runs", name + ".log"), "a", encoding="utf-8") as f:
        f.write(f"  {t.CHANNEL}       critical     001:skipped 010:critical\n")
    kept, t.web.RUNNING = t.web.RUNNING, {}                    # the site restarted: only the log knows
    if next(r["state"] for r in t.web.web_runs() if r["name"] == name) != "failed":
        problems.append("after a restart of the site, a run that stopped is « succeeded »")
    t.web.RUNNING = kept
    if post(stage="nope").status_code not in (302, 400):
        problems.append("an unknown stage")
    t.done()
    return report("5. the site: prepare, look, remark, approve", problems)


if __name__ == "__main__":
    sys.exit(0 if all([case_prepare(), case_remarks_and_yes(), case_free(), case_words(), case_not_lost(), case_site()]) else 1)
