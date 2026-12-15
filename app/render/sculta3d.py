"""
3D objects KiCad does not have (a magnifying glass, gears, a piston cut open...), modelled by text with sculta
(github.com/wrong-nebula/sculta, GPL-3.0) and pre-rendered as images, as the parts of kicad3d.py (the user, 2026-12-15).

Our models are app/assets/sculta/models/<part>.sculta. `build` runs sculta on them ONCE, as a separate program (never
imported, none of its code here: GPL), at one version checked against its hash (a project begun on 2026-12-02), its WASM in a
browser page that sees no network and no file of this computer. Its mesh (GLB) then goes through kicad3d's renderer into a strip of views, app/assets/sculta/<part>.png, kept in git: making a
video never runs sculta. PART_3D shows these strips like KiCad's.

  .venv/bin/python app/render/sculta3d.py                 # render every object again
  .venv/bin/python app/render/sculta3d.py gears torus     # some
"""

import base64
import hashlib
import io
import json
import os
import struct
import sys
import tarfile
import urllib.request

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from app.render import kicad3d                                             # noqa: E402

DIR = os.path.join(ROOT, "app", "assets", "sculta")
MODELS = os.path.join(DIR, "models")
TOOL = os.path.join(DIR, "tool")                                           # the program, fetched on first use, not in git
VERSION = "0.4.7"
URL = f"https://registry.npmjs.org/sculta-3d/-/sculta-3d-{VERSION}.tgz"
SHA512 = "a1e5859c487b1e8a637bfea1e464e79004028c4c528851c5b3ff582b3de696c320f774f4d1012daffc3d96e70b209be5998fb359e0c6b7988afafb44949d253a"
MAX_BYTES = 20_000_000
TIMEOUT_SEC = 60

PARTS = {
    "magnifying-glass": "Loupe",
    "gears": "Engrenages",
    "bar-magnet": "Aimant droit",
    "coil": "Bobine et son noyau de fer",
    "pendulum": "Pendule",
    "plate-capacitor": "Condensateur plan",
    "piston-cutaway": "Piston (vue en coupe)",
    "mosfet-cutaway": "MOSFET (vue en coupe)",
    "coins": "Pièces de monnaie",
    "torus": "Tore",
}


class ScultaError(Exception):
    """The program is missing, refused the model, or cannot be run safely."""


def install():
    """The pinned program in TOOL, its archive checked before anything is written."""
    entry = os.path.join(TOOL, "package", "bin", "sculta.mjs")
    if os.path.exists(entry):
        return entry
    with urllib.request.urlopen(URL, timeout=TIMEOUT_SEC) as answer:
        data = answer.read(MAX_BYTES + 1)
    if hashlib.sha512(data).hexdigest() != SHA512:
        raise ScultaError(f"sculta {VERSION}: the archive is not the one that was checked")
    os.makedirs(TOOL, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        archive.extractall(TOOL, filter="data")
    return entry


PAGE = "http://sculta.invalid/"              # answered below from the package's own files: no such host exists
RUN = """async ([model]) => {
  const {loadSculta} = await import('/lib/edge.mjs');
  const engine = await loadSculta(await (await fetch('/wasm/sculta.wasm')).arrayBuffer());
  const session = engine.createSession();
  session.eval(model, {strict: true});
  const bytes = session.exportSceneBytes('glb');
  let text = ''; for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768));
  return btoa(text); }"""


def run(sources):
    """{part: its GLB}: sculta run in a browser page of its own, which sees two files of its package and nothing else: no
    file of this computer, no network (every other request is refused)."""
    from playwright.sync_api import sync_playwright
    package = os.path.dirname(os.path.dirname(install()))
    files = {"": (b"<!doctype html>", "text/html")}
    for name, kind in (("lib/edge.mjs", "text/javascript"), ("wasm/sculta.wasm", "application/wasm")):
        with open(os.path.join(package, name), "rb") as f:
            files[name] = (f.read(), kind)

    def answer(route):
        body, kind = files.get(route.request.url.removeprefix(PAGE), (None, None))
        route.abort() if body is None else route.fulfill(body=body, content_type=kind)
    out = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(service_workers="block")
        context.route("**/*", answer)
        page = context.new_page()
        page.goto(PAGE)
        for part, source in sources.items():
            try:
                out[part] = base64.b64decode(page.evaluate(RUN, [source]))
            except Exception as exc:
                raise ScultaError(f"{part}: {str(exc)[:500]}") from exc
        browser.close()
    return out


def to_srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def read_glb(data):
    """[(vertices, triangles, material)] of a GLB as kicad3d.read_wrl gives a VRML: z up, colours as seen on a screen."""
    if data[:4] != b"glTF":
        raise ScultaError("not a GLB file")
    length = struct.unpack_from("<I", data, 12)[0]
    doc, binary = json.loads(data[20:20 + length]), data[20 + length + 8:]

    def accessor(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind, width = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]], {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        start, stride = view.get("byteOffset", 0) + a.get("byteOffset", 0), view.get("byteStride")
        size = np.dtype(kind).itemsize * width
        if stride and stride != size:
            rows = [np.frombuffer(binary, kind, width, start + k * stride) for k in range(a["count"])]
            return np.array(rows)
        return np.frombuffer(binary, kind, a["count"] * width, start).reshape(-1, width)

    out = []

    def walk(index, matrix):
        node = doc["nodes"][index]
        if "matrix" in node:
            local = np.array(node["matrix"], float).reshape(4, 4).T
        else:
            x, y, z, w = node.get("rotation", (0, 0, 0, 1))
            turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            local = np.eye(4)
            local[:3, :3], local[:3, 3] = turn * np.array(node.get("scale", (1, 1, 1))), node.get("translation", (0, 0, 0))
        matrix = matrix @ local
        for primitive in doc["meshes"][node["mesh"]]["primitives"] if "mesh" in node else []:
            v = accessor(primitive["attributes"]["POSITION"]).astype(float) @ matrix[:3, :3].T + matrix[:3, 3]
            tris = accessor(primitive["indices"]).reshape(-1, 3).astype(int) if "indices" in primitive else np.arange(len(v)).reshape(-1, 3)
            pbr = (doc["materials"][primitive["material"]] if "material" in primitive else {}).get("pbrMetallicRoughness", {})
            colour, rough, metal = pbr.get("baseColorFactor", (0.6, 0.6, 0.6, 1)), pbr.get("roughnessFactor", 1), pbr.get("metallicFactor", 1)
            shine = (1 - rough) * (0.25 + 0.35 * metal)
            out.append((np.stack([v[:, 0], -v[:, 2], v[:, 1]], axis=1), tris,      # glTF has y up
                        {"diffuseColor": tuple(to_srgb(c) for c in colour[:3]), "specularColor": (shine,) * 3,
                         "shininess": max(0.05, (1 - rough) * 0.6), "transparency": 0.0}))
        for child in node.get("children", []):
            walk(child, matrix)
    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(root, np.eye(4))
    return out


def model_path(part):
    return os.path.join(MODELS, part + ".sculta")


def sprite_path(part):
    return os.path.join(DIR, part + ".png")


def source(part):
    with open(model_path(part), encoding="utf-8") as f:
        return f.read()


def build(parts=None):
    for part, glb in run({part: source(part) for part in parts or PARTS}).items():
        found = read_glb(glb)
        size = kicad3d.save_strip(found, sprite_path(part))
        print(f"{part}: {len(found)} meshes, {sum(len(t) for _, t, _ in found)} triangles -> {size // 1024} Ko", flush=True)


if __name__ == "__main__":
    build(sys.argv[1:] or None)
