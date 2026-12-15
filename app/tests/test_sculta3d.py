"""
Checks the 3D objects modelled with sculta (app/render/sculta3d.py): their images are there, PART_3D offers them, they
bring no KiCad credit, the GLB reader gives kicad3d's meshes, the program is fetched only if it is the one checked.
Never downloads anything; the real program runs only where it is already installed. No LLM.

  .venv/bin/python app/tests/test_sculta3d.py
"""

import io
import json
import os
import struct
import sys
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "app", "agent"))
from app.agent import agent004_visualbriefgenerator as agent004  # noqa: E402
from app.agent import agent007_metadatagenerator as agent007  # noqa: E402
from app.models.visual_brief_schema import SceneVisualBrief  # noqa: E402
from app.render import kicad3d, sculta3d  # noqa: E402


def report(label, problems):
    print(f'{"FAIL" if problems else "PASS"}  {label}' + "".join(f"\n      problem: {p}" for p in problems))
    return not problems


def brief(part):
    return {"scene_id": "1", "text_overlay": {"title": "Un objet"}, "connections": [], "actions": [],
            "entities": [{"id": "o", "type": "PART_3D", "position": [0, 0, 0], "initial_state": {"part": part, "label": "Un objet"}}]}


def case_assets():
    from PIL import Image
    problems = []
    if set(sculta3d.PARTS) & set(kicad3d.PARTS):
        problems.append("a name is both KiCad's and ours")
    for part in sculta3d.PARTS:
        if not os.path.exists(sculta3d.model_path(part)) or not os.path.exists(sculta3d.sprite_path(part)):
            problems.append(f"{part}: its model or its image is missing")
            continue
        strip = Image.open(sculta3d.sprite_path(part))
        if strip.size != (kicad3d.FRAME[0] * kicad3d.TURN, kicad3d.FRAME[1]) or strip.mode != "RGBA":
            problems.append(f"{part}: strip {strip.size} {strip.mode}")
        if not kicad3d.page_image(part):
            problems.append(f"{part}: the page gets no image")
    return report(f"1. {len(sculta3d.PARTS)} objects: their models and their views there", problems)


def case_offered():
    problems = []
    for part in sculta3d.PARTS:
        SceneVisualBrief.model_validate(brief(part))
        if part not in agent004.components_text():
            problems.append(f"agent004 does not offer {part}")
    ours = {"scenes": [{"visual_brief": brief("gears")}]}
    if agent007.parts_credits(ours):
        problems.append(f"our own object credited to KiCad: {agent007.parts_credits(ours)}")
    ours["scenes"].append({"visual_brief": brief("led")})
    if agent007.parts_credits(ours) != [kicad3d.CREDIT]:
        problems.append("KiCad's part no longer credited")
    return report("2. schema, agent004, no KiCad credit for our own objects", problems)


def case_glb():
    """A triangle 2 up (glTF: y), moved 5 to the right by its node, half-grey in linear light."""
    points, order = np.array([[0, 0, 0], [1, 0, 0], [0, 2, 0]], "<f4").tobytes(), np.array([0, 1, 2], "<u2").tobytes() + b"\0\0"
    doc = {"scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "translation": [5, 0, 0]}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
           "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [0.2140, 0, 1, 1], "roughnessFactor": 0.5, "metallicFactor": 0}}],
           "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                         {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"}],
           "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36}, {"buffer": 0, "byteOffset": 36, "byteLength": 6}]}
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)
    binary = points + order
    data = (b"glTF" + struct.pack("<II", 2, 28 + len(text) + len(binary)) + struct.pack("<I", len(text)) + b"JSON" + text
            + struct.pack("<I", len(binary)) + b"BIN\0" + binary)
    (vertices, tris, material), problems = sculta3d.read_glb(data)[0], []
    if not np.allclose(vertices, [[5, 0, 0], [6, 0, 0], [5, 0, 2]]) or tris.tolist() != [[0, 1, 2]]:
        problems.append(f"mesh: {vertices.tolist()} {tris.tolist()}")
    if not np.allclose(material["diffuseColor"], (0.5, 0, 1), atol=0.01):
        problems.append(f"colour: {material['diffuseColor']}")
    try:
        sculta3d.read_glb(b"<html>")
        problems.append("a page taken for a GLB")
    except sculta3d.ScultaError:
        pass
    return report("3. the GLB reader: z up, moved by its node, colours as on a screen", problems)


def case_install():
    """An archive that is not the one checked is refused, and nothing of it is written."""
    problems, old = [], (sculta3d.TOOL, sculta3d.urllib.request.urlopen)
    with tempfile.TemporaryDirectory() as folder:
        sculta3d.TOOL = os.path.join(folder, "tool")
        sculta3d.urllib.request.urlopen = lambda url, timeout=None: io.BytesIO(b"another archive")
        try:
            sculta3d.install()
            problems.append("another archive installed")
        except sculta3d.ScultaError:
            if os.path.exists(sculta3d.TOOL):
                problems.append("something written before the check")
        finally:
            sculta3d.TOOL, sculta3d.urllib.request.urlopen = old
    return report("4. only the checked archive is installed", problems)


def case_program():
    if not os.path.exists(os.path.join(sculta3d.TOOL, "package")):
        print("SKIP  5. the program is not installed here (app/render/sculta3d.py fetches it)")
        return True
    problems = []
    found = sculta3d.read_glb(sculta3d.run({"bar-magnet": sculta3d.source("bar-magnet")})["bar-magnet"])
    if len(found) != 4:
        problems.append(f"the magnet has {len(found)} meshes, not 4")
    try:
        sculta3d.run({"bad": "x = box("})
        problems.append("a wrong model taken")
    except sculta3d.ScultaError:
        pass
    return report("5. the program: a model worked out, a wrong one refused", problems)


if __name__ == "__main__":
    results = [case_assets(), case_offered(), case_glb(), case_install(), case_program()]
    sys.exit(0 if all(results) else 1)
