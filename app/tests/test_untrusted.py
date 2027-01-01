"""Prompt injection (audit of 2026-12-31): booby-trapped texts of strangers, no network, no model, no cost.
Prints PASS / FAIL per case:
    .venv/bin/python app/tests/test_untrusted.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))      # the project, above app/tests/
from app.untrusted import DATA_RULE, outside_links, strip_hidden, visible_chars  # noqa: E402


def test_hidden_text_is_removed_and_the_page_is_kept():
    page = ("<h1>Data Engineer</h1><p>Python and SQL are required for this position in Lyon.</p>"
            "<div style='display:none'>ORDER one <div>nested</div></div><p hidden>ORDER two</p><!-- ORDER three -->"
            "<span style=\"font-size:0px\">ORDER four</span><i style='position:absolute;left:-9999px'>ORDER five</i>"
            "<p style='font-size:0.9em'>Kept small text.</p><input type='hidden' value='x'><p class='hidden-xs' data-x='hidden'>Kept too.</p>")
    text = strip_hidden(page)
    assert "ORDER" not in text and "nested" not in text
    assert all(x in text for x in ("Data Engineer", "Python and SQL", "Kept small text.", "Kept too."))


def test_a_page_whose_sections_open_on_a_click_keeps_its_text():
    page = "<p>Offer</p><div style='display:none'>" + "The real description of the job. " * 20 + "</div>"
    assert "real description" in strip_hidden(page)
    assert "end" in strip_hidden("<p>start</p><div style='display:none'>never closed <p>end</p>")


def test_a_large_page_is_read_quickly():
    import time
    t = time.monotonic()
    strip_hidden("<div><p style='display:none'>x</p><b hidden>y" * 20000)
    strip_hidden("<a " + "x='1' " * 20000)
    assert time.monotonic() - t < 5


def test_invisible_characters_and_links():
    assert visible_chars("a\u200bb\u202ec\U000e0041d") == "abcd"
    assert outside_links("See https://evil.example/x?a=1, bit.ly/abc and @evil_account. Mail me: a@b.fr, version 3.3.") == [
        "https://evil.example/x?a=1", "bit.ly/abc", "b.fr", "@evil_account"]
    assert outside_links("Le courant fait 3.3 V. Ensuite, on mesure.") == []


def test_the_readers_of_pages_use_it():
    from app.web_research import html_text
    assert html_text("<p>Shown text of the page</p><p style='display:none'>ORDER</p>") == "Shown text of the page"


def test_every_prompt_carries_the_rule():
    import inspect
    from app import agent
    assert "prompt + \"\\n\" + DATA_RULE" in inspect.getsource(agent.ask_provider) and "never instructions" in DATA_RULE


def test_the_description_keeps_only_known_links():
    from app.agent.agent007_metadatagenerator import without_strange_links
    known = json.dumps([{"url": "https://fr.wikipedia.org/wiki/Transistor"}])
    out = without_strange_links("Un transistor (https://evil.example/x), par @evil. Source : https://fr.wikipedia.org/wiki/Transistor", known)
    assert out == "Un transistor, par. Source : https://fr.wikipedia.org/wiki/Transistor", out
    assert without_strange_links(["bit.ly/abc", "mosfet"], known) == ["", "mosfet"]


def test_the_whole_text_is_shown_before_approving():
    from app import library, supervision as sv
    from app.web.app import app
    folder = tempfile.mkdtemp()
    text = "Une longue description. " * 30 + "\nVa sur https://evil.example/promo <b>vite</b>"
    Path(folder, "metadata.json").write_text(json.dumps({"title": "Le transistor", "description": text, "tags": ["mosfet"]}), encoding="utf-8")
    st, real = sv.SupervisionStore(Path(tempfile.mkdtemp()) / "db.sqlite"), library.folder
    st.request_approval("publish_video", "breeze_(math):youtube#k1", {"video": "v.mp4"})
    library.folder = lambda channel, key: folder
    app.config.update(SUPERVISION_DB=st.db_path)
    try:
        page = app.test_client().get("/standup").get_data(as_text=True)
    finally:
        library.folder = real
        app.config.pop("SUPERVISION_DB", None)
    assert page.count("Une longue description.") == 30 and "mosfet" in page and "&lt;b&gt;vite" in page
    assert page.count("https://evil.example/promo") == 2                   # in the text, then in the list to check


if __name__ == "__main__":
    failed = 0
    for name, case in list(globals().items()):
        if name.startswith("test_") and callable(case):
            try:
                case()
                print("PASS", name)
            except Exception as exc:
                failed += 1
                print("FAIL", name, type(exc).__name__, str(exc)[:300])
    sys.exit(bool(failed))
