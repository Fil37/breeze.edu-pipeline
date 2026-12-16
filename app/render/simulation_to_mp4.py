"""Render a self-contained breeze simulation HTML file as a narrated MP4.

Usage:
    .venv/bin/python app/render/simulation_to_mp4.py input.html output.mp4
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright

from app.agent.agent010_html_renderer import HEIGHT, JPEG_QUALITY, VIDEO_CODEC, WIDTH
from app.render.video import concat_scenes, mux_scene
from app.tts_manager import edge_voice, media_duration, normalize_text_for_tts

FPS = 30
TAIL_PAUSE = 0.4
VOICE = "fr-FR-VivienneMultilingualNeural"
VOICE_RATE = "+3%"
TOKEN = re.compile(r"\w+", re.UNICODE)


def browser_ready_html(source):
    source = re.sub(r'type="[^\"]+-text/javascript"', 'type="text/javascript"', source)
    source = re.sub(r'<script src="/cdn-cgi/[^>]*rocket-loader\.min\.js"[^>]*></script>', "", source)
    source = source.replace("<body>", '<body class="clean">', 1)
    return source


def tokens(text):
    return [match.group(0).lower() for match in TOKEN.finditer(str(text or ""))]


def matched_time(phrase, spoken, start=0):
    wanted = tokens(normalize_text_for_tts(phrase))
    spoken_tokens = []
    for at, text in spoken:
        spoken_tokens.extend((word, float(at)) for word in tokens(text))
    for index in range(start, len(spoken_tokens) - len(wanted) + 1):
        if [word for word, _ in spoken_tokens[index:index + len(wanted)]] == wanted:
            return spoken_tokens[index][1]
    return None


def sentences(text):
    return [(match.group(0).strip(), match.start(), match.end())
            for match in re.finditer(r"\S.*?(?:[.!?…](?=\s|$)|$)", text)]


def voice_timing(narration, cues, spoken, duration):
    cue_times = {}
    for key, cue in cues.items():
        found = matched_time(cue, spoken)
        if found is None:
            offset = narration.find(cue)
            found = 0.4 + max(0, offset) / max(1, len(narration)) * max(0, duration - 1.2)
        cue_times[key] = round(min(duration, max(0, found)), 3)

    subtitle_rows = []
    search_from = 0
    for text, char_start, char_end in sentences(narration):
        start = matched_time(text, spoken, search_from)
        phrase_tokens = tokens(normalize_text_for_tts(text))
        spoken_tokens = []
        for at, spoken_text in spoken:
            spoken_tokens.extend((word, float(at)) for word in tokens(spoken_text))
        wanted = phrase_tokens
        matched_index = next((index for index in range(search_from, len(spoken_tokens) - len(wanted) + 1)
                              if [word for word, _ in spoken_tokens[index:index + len(wanted)]] == wanted), None)
        if matched_index is not None:
            start = spoken_tokens[matched_index][1]
            end = (spoken_tokens[matched_index + len(wanted)][1]
                   if matched_index + len(wanted) < len(spoken_tokens) else duration)
            search_from = matched_index + len(wanted)
        else:
            start = 0.4 + char_start / max(1, len(narration)) * max(0, duration - 1.2)
            end = 0.4 + char_end / max(1, len(narration)) * max(0, duration - 1.2)
        subtitle_rows.append({"a": round(max(0, start), 3), "b": round(max(start + 0.25, end), 3), "t": text})
    return {"duration": round(duration, 3), "cues": cue_times, "subs": subtitle_rows}


def patch_timing(html, timings):
    replacement = """const WARN = [];
let DUR = 0;
const VOICE_TIMINGS = %s;
S.forEach((s, i) => {
  s.narr = NARR[i];
  s.dur = VOICE_TIMINGS[i].duration + %s;
  s.t0 = DUR; DUR += s.dur;
  s.K = VOICE_TIMINGS[i].cues;
  s.subs = VOICE_TIMINGS[i].subs;
});""" % (json.dumps(timings, ensure_ascii=False), TAIL_PAUSE)
    pattern = re.compile(r"const WARN = \[\];\s*let DUR = 0;\s*S\.forEach\(\(s, i\) => \{.*?\n\}\);", re.DOTALL)
    patched, count = pattern.subn(replacement, html, count=1)
    if count != 1:
        raise RuntimeError("Could not find the simulation's scene-timing block")
    return patched


def render_segment_visual(page, start, duration, visual_path):
    conflicts = page.evaluate("window.layoutConflicts || []")
    frames = max(1, round(duration * FPS))
    encoder = subprocess.Popen(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe",
                                "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", *VIDEO_CODEC, str(visual_path)],
                               stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for index in range(frames):
            page.evaluate(f"window.seek({start + index / FPS})")
            encoder.stdin.write(page.screenshot(type="jpeg", quality=JPEG_QUALITY))
    finally:
        encoder.stdin.close()
        error = encoder.stderr.read().decode(errors="replace")
        encoder.wait(timeout=600)
    if encoder.returncode != 0:
        raise RuntimeError(f"ffmpeg failed while encoding frames: {error.strip()[-300:]}")
    return conflicts


def render(source_path, output_path):
    source_path = Path(source_path).expanduser().resolve()
    output_path = Path(output_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    for command in ("ffmpeg", "ffprobe"):
        if not shutil.which(command):
            raise RuntimeError(f"{command} is required on PATH")

    html = browser_ready_html(source_path.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="breeze-simulation-") as temporary:
        work = Path(temporary)
        narration_page = work / "narration.html"
        narration_page.write_text(html, encoding="utf-8")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
            page.goto(narration_page.as_uri(), wait_until="load")
            page.wait_for_function("window.sceneReady === true", timeout=60_000)
            content = page.evaluate("({narrations: NARR, scenes: S.map(s => ({name: s.name, cues: s.cues}))})")
            browser.close()

        spoken_by_scene = []
        timings = []
        for index, (narration, scene) in enumerate(zip(content["narrations"], content["scenes"])):
            audio_path = work / f"voice_{index:03d}.mp3"
            spoken = []
            edge_voice(normalize_text_for_tts(narration), str(audio_path), spoken,
                       voice=VOICE, rate=VOICE_RATE)
            duration = media_duration(str(audio_path))
            spoken_by_scene.append(str(audio_path))
            timings.append(voice_timing(narration, scene["cues"], spoken, duration))
            print(f"Voix {index + 1}/{len(content['narrations'])}: {scene['name']} ({duration:.1f} s)", flush=True)

        render_page = work / "render.html"
        render_page.write_text(patch_timing(html, timings), encoding="utf-8")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
            page.goto(render_page.as_uri(), wait_until="load")
            page.wait_for_function("window.sceneReady === true", timeout=60_000)
            clips = []
            timeline_start = 0.0
            for index, timing in enumerate(timings):
                visual_path = work / f"visual_{index:03d}.mp4"
                clip_path = work / f"scene_{index:03d}.mp4"
                segment_duration = timing["duration"] + TAIL_PAUSE
                render_segment_visual(page, timeline_start, segment_duration, visual_path)
                mux_scene(str(visual_path), spoken_by_scene[index], timing["duration"] + TAIL_PAUSE, str(clip_path))
                clips.append(str(clip_path))
                print(f"Rendu {index + 1}/{len(timings)}: {timing['duration']:.1f} s de voix", flush=True)
                timeline_start += segment_duration
            browser.close()

        concat_scenes(clips, str(work / "scenes.txt"), str(output_path))
    print(f"MP4 créé : {output_path} ({media_duration(str(output_path)):.1f} s)", flush=True)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python app/render/simulation_to_mp4.py input.html output.mp4")
    render(sys.argv[1], sys.argv[2])


if __name__ == "__main__":
    main()