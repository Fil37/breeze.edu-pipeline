"""Web side of the approvals (the standup's decision form; Flask test client, no server, no network, no cost).
Moved out of test_supervision.py (2026-12-08): that file is the harness's offline check, which copies only
app/supervision.py and its tests into a container without Flask; a test that opens the site belongs here.
Prints PASS / FAIL per case:
    .venv/bin/python app/tests/test_web_approvals.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))      # the project, above app/tests/
from app import supervision as sv  # noqa: E402


def store():
    return sv.SupervisionStore(Path(tempfile.mkdtemp()) / "db.sqlite", secrets=["sk-SECRET-123"])


def test_the_approval_buttons_send_once():
    """The standup's decision form is sent once (its buttons disabled at the first submit, the pressed one's value
    kept), and a second request on a decided approval goes back to the list (no 404, nothing applied)."""
    root = Path(__file__).resolve().parents[2]
    page = (root / "app" / "web" / "templates" / "breeze_standup.html").read_text(encoding="utf-8")
    js = (root / "app" / "static" / "js" / "breeze.js").read_text(encoding="utf-8")
    assert "approval_decide" in page and 'class="inline" data-once>' in page
    assert 'form[data-once]' in js and "button.disabled = true" in js and "pressed.value" in js
    from app.web.app import app
    st, calls = store(), []
    aid = st.request_approval("publish_video", "breeze_(math):youtube", {"video": "v.mp4"})
    app.config.update(SUPERVISION_DB=st.db_path,
                      HANDLERS={"publish_video": lambda target, p: (calls.append(target), {"applied": True})[1]})
    try:
        client = app.test_client()
        client.get("/standup")
        token = client.get_cookie("csrf").value
        codes = [client.post(f"/approvals/{aid}", data={"decision": "approve", "csrf": token}).status_code
                 for _ in range(2)]
        missing = client.post("/approvals/99999", data={"decision": "approve", "csrf": token}).status_code
    finally:
        app.config.pop("SUPERVISION_DB", None)
        app.config.pop("HANDLERS", None)
    assert codes == [302, 302] and calls == ["breeze_(math):youtube"] and missing == 404, (codes, calls, missing)


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted((k, v) for k, v in globals().items() if k.startswith("test_")):
        try:
            fn()
            print(f"PASS  {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
