"""
Check normalize_text_for_tts (app/tts_manager.py): what the voice reads, never what is shown.
Offline (no ElevenLabs, no edge-tts call):
  1. "10x = 0,999..." -> "10 ixe égal 0 virgule neuf neuf neuf à l'infini" (said "999", the number
     would be finite: the run of 2026-11-01 on 0,999... = 1 said it so a dozen times)
  2. the other rules (ellipsis, digit + letter, decimal comma, = + × * / -, the maths minus, exponents,
     units, letters alone, acronyms), and the French text they must leave alone: "c'est-à-dire",
     "a-t-il", "Covid-19", "1er", "2e siècle", "10h30", "L'ascenseur", "NASA"...
  3. generate_voice sends the normalized text to ElevenLabs and to edge-tts (the fallback), and the
     caller's text is unchanged (script.json and the storyboard are never touched)
  4. agent010 still times a cue written "10x" / "0,999" on the voice's words ("10", "ixe" / "0",
     "virgule", "999")
Prints PASS or FAIL per case.

  .venv/bin/python app/tests/test_tts_normalization.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the project, above app/tests/
sys.path.insert(0, ROOT)
from app import tts_manager                                     # noqa: E402
from app.agent import agent010_html_renderer as renderer        # noqa: E402
from app.tts_manager import normalize_text_for_tts              # noqa: E402

RULES = [
    ("10x = 0,999...", "10 ixe égal 0 virgule neuf neuf neuf à l'infini"),
    ("0,999… = 1", "0 virgule neuf neuf neuf à l'infini égal 1"),
    ("0,999 et 2,5", "0 virgule 999 et 2 virgule 5"),
    ("f(x) = 2x + 1", "effe de ixe égal 2 ixe plus 1"),
    ("U = R × I", "u égal erre fois i"),
    ("2*3", "2 fois 3"),
    ("1/2 et U/I", "1 sur 2 et u sur i"),
    ("x - 2", "ixe moins 2"),
    ("10-x", "10 moins ixe"),
    ("-3 degrés", "moins 3 degrés"),
    ("4,5 V", "4 virgule 5 volts"),
    ("1 − 10⁻ⁿ", "1 moins 10 puissance moins enne"),
    ("x² et 10^3", "ixe au carré et 10 au cube"),
    ("9/10 + 9/100 + …", "9 sur 10 plus 9 sur 100 et ainsi de suite"),
    ("1/(1 − 1/10)", "1 sur (1 moins 1 sur 10)"),
    ("6 V, 0,5 A, 12 Ω", "6 volts, 0 virgule 5 ampères, 12 ohms"),
    ("I = U / R", "i égal u sur erre"),
    ("l'IPC et le PIB", "l'i-pé-cé et le pé-i-bé"),
    ("Un FPGA", "Un èf-pé-jé-a"),
    ("la NASA, l'ONU", "la NASA, l'ONU"),
    # French text that must stay as it is
    ("c'est-à-dire", "c'est-à-dire"),
    ("y a-t-il, va-t-on, dis-moi, peut-être", "y a-t-il, va-t-on, dis-moi, peut-être"),
    ("Covid-19", "Covid-19"),
    ("130 km/h", "130 kilomètres à l'heure"),
    ("le 1er, le 2e siècle, le 21ème", "le 1er, le 2e siècle, le 21ème"),
    ("à 10h30, à 10h", "à 10h30, à 10 heures"),
    ("L'ascenseur, d'abord, il y a", "L'ascenseur, d'abord, il y a"),
    ("en 2024, 3 personnes", "en 2024, 3 personnes"),
    # every letter by its name (the Gauss run of 2026-11-06 said "y" as in "il y a", "z" as written)
    ("y égale trois, donc deux x plus y moins z égale huit", "i grec égale trois, donc deux ixe plus i grec moins zède égale huit"),
    ("il y a une solution, on y va", "il y a une solution, on y va"),
    # "y" a word but in maths (said "i grec" everywhere, "y compris" became "i grec compris")
    ("y compris les riches, pour y voir clair, allez-y", "y compris les riches, pour y voir clair, allez-y"),
    ("Y a-t-il une solution ? x et y sont positifs", "Y a-t-il une solution ? ixe et i grec sont positifs"),
    ("On ajoute 2L1 à L3", "On ajoute 2 elle 1 à elle 3"),
    ("b c d e f g h i j k l m n o p q r s t u v w x y z", "bé cé dé eu effe gé ache i ji ka elle emme enne o pé ku erre esse té u vé double vé ixe i grec zède"),
    # a unit over another: « kilomètres S » in the first sentence of a real video (2026-12-27)
    ("à 300 000 km/s", "à 300 000 kilomètres par seconde"),
    ("5 kg/m³, 12 €/mois, 3 N/m", "5 kilos par mètre au cube, 12 euros par mois, 3 newtons par mètre"),
    ("2 kPa, 4 eV, 3 L, 5 $", "2 kilopascals, 4 électronvolts, 3 litres, 5 dollars"),
    ("il parcourt 100 m en 10 s", "il parcourt 100 mètres en 10 secondes"),
]


def report(label, problems, notes=()):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      {n}" for n in notes)
          + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def case_in_words():
    """What ElevenLabs is sent: numbers in words (98 % was said « 88 »), their times given back to the text."""
    from app.models.visual_brief_schema import RACE_SPEED_UNITS
    from app.tts_manager import back_to_digits, in_words
    problems = []
    for text, want in (("à 98 %, puis 98,6 %.", "à quatre-vingt-dix-huit pour cent, puis quatre-vingt-dix-huit virgule six pour cent."), ("21 poussées, 1 seconde, 1 volt, 21 jours", "vingt et une poussées, une seconde, un volt, vingt et un jours"),
                       ("300 000 km/s", "trois cent mille kilomètres par seconde"), ("1 000 000 € et 3 000 000 m", "un million d'euros et trois millions de mètres"), ("0,05 A", "zéro virgule zéro cinq ampères"),
                       ("le 1er à 10h30, Covid-19", "le 1er à 10h30, Covid-19"), ("1,3 poussée", "un virgule trois poussée"), ("(23 personnes) à 1, l'une", "(vingt-trois personnes) à un, l'une")):
        said = normalize_text_for_tts(text)
        written, counts = in_words(said)
        if written != want:
            problems.append(f"{text!r} -> {written!r}, expected {want!r}")
        back = back_to_digits([(n / 2, w) for n, w in enumerate(written.split())], said, counts)
        if [w for _, w in back] != said.split() or [t for t, _ in back] != sorted(t for t, _ in back):
            problems.append(f"{text!r}: the times given back: {back}")
    problems += [f"5 {u} -> {normalize_text_for_tts(f'5 {u}')}" for u in RACE_SPEED_UNITS if "/" in normalize_text_for_tts(f"5 {u}") or "par" not in normalize_text_for_tts(f"5 {u}") and "à l'heure" not in normalize_text_for_tts(f"5 {u}")]
    return report("0. numbers and units in words for ElevenLabs", problems)


def case_example():
    want = "10 ixe égal 0 virgule neuf neuf neuf à l'infini"
    got = normalize_text_for_tts("10x = 0,999...")
    return report(f'1. "10x = 0,999..." -> "{want}"', [] if got == want else [repr(got)],
                  [f"-> {got!r}"])


def case_rules():
    problems = [f"{text!r} -> {normalize_text_for_tts(text)!r}, expected {expected!r}"
                for text, expected in RULES if normalize_text_for_tts(text) != expected]
    return report(f"2. {len(RULES)} rules and French text left alone", problems)


def case_engines():
    """generate_voice with both engines stubbed: what text does each one receive?"""
    sent, problems = {}, []
    narration = "On a 10x = 0,999..."
    original = {name: getattr(tts_manager, name) for name in ("elevenlabs_voice", "edge_voice", "media_duration")}

    def failing_elevenlabs(text, mp3_path, key, voice_id=None, speed=None):
        sent["elevenlabs"], sent["voice_id"] = text, voice_id
        raise tts_manager.ElevenLabsError("HTTP 401 (test)", retry=False)

    def edge(text, mp3_path, words=None):
        sent["edge-tts"] = text
    saved_key = os.environ.get("ELEVENLABS_API_KEY")
    try:
        tts_manager.elevenlabs_voice, tts_manager.edge_voice = failing_elevenlabs, edge
        tts_manager.media_duration = lambda path: 1.0
        os.environ["ELEVENLABS_API_KEY"] = "test-key"
        stderr, sys.stderr = sys.stderr, open(os.devnull, "w", encoding="utf-8")      # the fallback's WARNING
        try:
            tts_manager.generate_voice(narration, os.devnull, voice_id="channel-voice")
        finally:
            sys.stderr.close()
            sys.stderr = stderr
    finally:
        for name, value in original.items():
            setattr(tts_manager, name, value)
        if saved_key is None:
            os.environ.pop("ELEVENLABS_API_KEY", None)
        else:
            os.environ["ELEVENLABS_API_KEY"] = saved_key
    expected = "On a 10 ixe égal 0 virgule neuf neuf neuf à l'infini"
    for engine in ("elevenlabs", "edge-tts"):
        if sent.get(engine) != expected:
            problems.append(f"{engine} received {sent.get(engine)!r}, expected {expected!r}")
    if sent.get("voice_id") != "channel-voice":
        problems.append(f"the channel's voice not passed on: {sent.get('voice_id')!r}")
    if narration != "On a 10x = 0,999...":
        problems.append("the caller's text changed")
    return report("3. ElevenLabs and edge-tts both receive the normalized text; the channel's voice is used", problems,
                  [f"{engine}: {text!r}" for engine, text in sent.items() if engine != "voice_id"])


def case_cues():
    brief = {"entities": [{"id": "f", "type": "TEX_FORMULA", "position": "CENTER", "initial_state": {"latex": "10x"}},
                          {"id": "g", "type": "TEX_FORMULA", "position": "LEFT", "initial_state": {"latex": "0,999"}}],
             "actions": [{"at": 0.5, "action": "spawn", "target": "f", "cue": "10x"},
                         {"at": 1.0, "action": "spawn", "target": "g", "cue": "0,999"}], "connections": []}
    # The voice's words for "On a 10x = 0,999...", as ElevenLabs returns them for the normalized text.
    spoken = [(0.0, "On"), (0.2, "a"), (0.5, "10"), (0.9, "ixe"), (1.3, "égal"), (1.8, "0"), (2.1, "virgule"), (2.6, "999")]
    events = {e["target"]: e["at"] for e in renderer.timeline(brief, 4.0, 4, spoken) if e["action"] == "spawn"}
    problems = [f"{target} spawns at {events.get(target)}, expected {at} (when its cue is said)"
                for target, at in (("f", 0.5), ("g", 1.8)) if events.get(target) != at]
    return report('4. agent010: cues "10x" and "0,999" timed on the spoken "10 ixe" and "0 virgule 999"', problems)


def case_foreign_voice():
    """A channel teaching a language on edge-tts reads its examples with a voice of that language: the French
    multilingual voice read « Der Kurs fängt um 9 Uhr an » the French way (« Der Turfon um neuf Uhr », the German
    run of 2026-12-05, heard back with Whisper); a German voice reads it right."""
    import json
    settings = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "schemas", "settings.json"),
                              encoding="utf-8"))
    problems = []
    for channel, voice in (settings.get("voice_by_channel") or {}).items():
        language, edge = voice.get("language"), voice.get("edge")
        if language and edge and not str(edge.get("foreign_voice") or "").lower().startswith(language.lower() + "-"):
            problems.append(f"{channel}: examples in {language!r} read by {edge.get('foreign_voice') or edge.get('voice')!r}")
    return report("5. settings: a language channel's examples read by a voice of that language", problems)


results = [case_in_words(), case_example(), case_rules(), case_engines(), case_cues(), case_foreign_voice()]
sys.exit(0 if all(results) else 1)
