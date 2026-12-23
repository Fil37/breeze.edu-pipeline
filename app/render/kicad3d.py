"""
KiCad's 3D part models (github.com/KiCad/kicad-packages3D, CC BY-SA 4.0 with KiCad's exception), pre-rendered here
as images: the roadmap's "pièces 3D exactes" (2026-12-05). Breeze's pages are drawn in 2D, so each model (its VRML
file, app/assets/kicad3d/models/) is rendered once, by this small renderer (numpy z-buffer, smoothed normals,
two lights and a highlight, 2x supersampling, a soft shadow), into a strip of TURN views going round it
(app/assets/kicad3d/<part>.png). The page shows view 0, or turns the part round (PART_3D, state {"turn": true}).

  .venv/bin/python app/render/kicad3d.py            # render every part again (about two minutes)
  .venv/bin/python app/render/kicad3d.py led        # one part
"""

import math
import os
import re
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(ROOT, "app", "assets", "kicad3d")
MODELS = os.path.join(DIR, "models")
FRAME = (720, 540)          # one view, px (480 x 360 until 2026-12-23: blurred once shown large, alone)
TURN = 12                   # views going round (30° apart)
ELEVATION = 28              # degrees above the board
SUPERSAMPLE = 2

# part -> (French name, the KiCad model it was taken from)
PARTS = {
    "resistor": ("Résistance", "Resistor_THT/R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"),
    "led": ("LED 5 mm", "LED_THT/LED_D5.0mm"),
    "diode": ("Diode 1N4007 (DO-41)", "Diode_THT/D_DO-41_SOD81_P10.16mm_Horizontal"),
    "capacitor-ceramic": ("Condensateur céramique", "Capacitor_THT/C_Disc_D5.0mm_W2.5mm_P5.00mm"),
    "capacitor-electrolytic": ("Condensateur chimique", "Capacitor_THT/CP_Radial_D8.0mm_P3.50mm"),
    "transistor-to92": ("Transistor (boîtier TO-92)", "Package_TO_SOT_THT/TO-92_Inline"),
    "transistor-to220": ("Transistor de puissance (TO-220)", "Package_TO_SOT_THT/TO-220-3_Vertical"),
    "ic-dip8": ("Circuit intégré DIP-8 (NE555)", "Package_DIP/DIP-8_W7.62mm"),
    "ic-dip14": ("Circuit intégré DIP-14", "Package_DIP/DIP-14_W7.62mm"),
    "pushbutton": ("Bouton-poussoir", "Button_Switch_THT/SW_PUSH_6mm"),
    "crystal": ("Quartz (HC-49)", "Crystal/Crystal_HC49-U_Vertical"),
    "buzzer": ("Buzzer", "Buzzer_Beeper/Buzzer_12x9.5RM7.6"),
    "potentiometer": ("Potentiomètre d'ajustement", "Potentiometer_THT/Potentiometer_Bourns_3296W_Vertical"),
    "inductor": ("Bobine", "Inductor_THT/L_Axial_L5.3mm_D2.2mm_P10.16mm_Horizontal_Vishay_IM-1"),
    "pin-header": ("Barrette de broches", "Connector_PinHeader_2.54mm/PinHeader_1x04_P2.54mm_Vertical"),
}
CREDIT = ("Composants en 3D d'après les modèles KiCad (github.com/KiCad/kicad-packages3D, CC BY-SA 4.0). "
          "Cette vidéo est donc proposée sous licence CC BY-SA 4.0 : https://creativecommons.org/licenses/by-sa/4.0/deed.fr")
DEFAULT = {"diffuseColor": (0.6, 0.6, 0.6), "specularColor": (0.2, 0.2, 0.2), "shininess": 0.3, "transparency": 0.0}


# ---------- reading the VRML ----------
NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def _material(body):
    out = dict(DEFAULT)
    for key in ("diffuseColor", "specularColor"):
        m = re.search(key + r"\s+(" + NUMBER + r")\s+(" + NUMBER + r")\s+(" + NUMBER + ")", body)
        if m:
            out[key] = tuple(float(v) for v in m.groups())
    for key in ("shininess", "transparency"):
        m = re.search(key + r"\s+(" + NUMBER + ")", body)
        if m:
            out[key] = float(m.group(1))
    return out


def read_wrl(path):
    """[(vertices (n, 3), triangles (m, 3), material)] of a KiCad StepUp VRML file (its materials DEF'd once, its
    shapes IndexedFaceSets that USE them; polygons fanned into triangles)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    materials = {m.group(1): _material(m.group(2)) for m in re.finditer(r"DEF\s+(\S+)\s+Material\s*\{([^}]*)\}", text)}
    meshes = []
    for block in re.split(r"\bShape\s*\{", text)[1:]:
        if "IndexedFaceSet" not in block:
            continue
        idx = re.search(r"coordIndex\s*\[([^\]]*)\]", block)
        pts = re.search(r"point\s*\[([^\]]*)\]", block)
        if not (idx and pts):
            continue
        vertices = np.array([float(v) for v in re.findall(NUMBER, pts.group(1))]).reshape(-1, 3)
        tris, poly = [], []
        for v in (int(x) for x in re.findall(r"-?\d+", idx.group(1))):
            if v < 0:
                tris += [(poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1)]
                poly = []
            else:
                poly.append(v)
        tris += [(poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1)]
        use = re.search(r"material\s+USE\s+([\w\-.]+)", block)
        inline = re.search(r"Material\s*\{([^}]*)\}", block)
        material = materials.get(use.group(1)) if use else _material(inline.group(1)) if inline else DEFAULT
        if tris:
            meshes.append((vertices, np.array(tris, dtype=int), material or DEFAULT))
    return meshes


def corner_normals(vertices, tris, crease=math.radians(35)):
    """A normal per triangle corner, smoothed over the faces around that vertex that bend less than `crease`
    (a cylinder looks round, a box keeps its edges)."""
    a, b, c = vertices[tris[:, 0]], vertices[tris[:, 1]], vertices[tris[:, 2]]
    fn = np.cross(b - a, c - a)
    area = np.linalg.norm(fn, axis=1, keepdims=True)
    fn = fn / np.maximum(area, 1e-12)
    # vertices at the same place are one vertex here (the models repeat them between faces)
    key = np.round(vertices / 1e-5).astype(np.int64)
    _, ids = np.unique(key, axis=0, return_inverse=True)
    ids = ids.reshape(-1)
    corners = ids[tris]                                   # (m, 3)
    around = {}
    for f, row in enumerate(corners):
        for v in row:
            around.setdefault(v, []).append(f)
    cos = math.cos(crease)
    out = np.empty((len(tris), 3, 3))
    for f, row in enumerate(corners):
        for k, v in enumerate(row):
            faces = around[v]
            near = fn[faces]
            keep = near @ fn[f] >= cos
            n = (near[keep] * area[faces][keep]).sum(axis=0)
            out[f, k] = n / (np.linalg.norm(n) or 1)
    return out


# ---------- rendering ----------
def camera(azimuth, elevation=ELEVATION):
    """(right, up, toward the eye) unit vectors; the model's z is up."""
    az, el = math.radians(azimuth), math.radians(elevation)
    eye = np.array([math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)])
    right = np.cross(-eye, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    return right, np.cross(right, -eye), eye


def prepared(meshes):
    """The meshes with their corner normals, centred; and the radius that holds them (one scale for every view)."""
    allv = np.vstack([v for v, _, _ in meshes])
    centre = (allv.min(axis=0) + allv.max(axis=0)) / 2
    out = [(v - centre, t, corner_normals(v, t), m) for v, t, m in meshes]
    radius = max(np.linalg.norm(v, axis=1).max() for v, _, _, _ in out)
    return out, radius, allv[:, 2].min() - centre[2]


def hull(points):
    """Convex hull (monotone chain) of 2D points."""
    pts = sorted(set(map(tuple, np.round(points, 1))))
    if len(pts) < 3:
        return pts

    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    lower, upper = half(pts), half(reversed(pts))
    return lower[:-1] + upper[:-1]


def render(model, azimuth, size=FRAME):
    """One view of a prepared model: an RGBA PIL image, transparent around it."""
    from PIL import Image, ImageDraw, ImageFilter
    meshes, radius, floor = model
    W, H = size[0] * SUPERSAMPLE, size[1] * SUPERSAMPLE
    scale = (min(W, H) / 2 - 18 * SUPERSAMPLE) / radius
    right, up, eye = camera(azimuth)
    depth = np.full((H, W), -np.inf)
    normal = np.zeros((H, W, 3))
    matid = np.full((H, W), -1, dtype=int)
    mats = []
    for v, tris, cn, mat in meshes:
        if mat.get("transparency", 0) > 0.85:
            continue
        mats.append(mat)
        mid = len(mats) - 1
        sx = W / 2 + (v @ right) * scale
        sy = H / 2 - (v @ up) * scale
        sz = v @ eye
        ncam = np.stack([cn @ right, cn @ up, cn @ eye], axis=-1)       # corner normals in the camera's frame
        for f, (i, j, k) in enumerate(tris):
            x0, y0, x1, y1, x2, y2 = sx[i], sy[i], sx[j], sy[j], sx[k], sy[k]
            det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(det) < 1e-9:
                continue
            xa, xb = max(int(min(x0, x1, x2)), 0), min(int(max(x0, x1, x2)) + 1, W - 1)
            ya, yb = max(int(min(y0, y1, y2)), 0), min(int(max(y0, y1, y2)) + 1, H - 1)
            if xa > xb or ya > yb:
                continue
            gx, gy = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
            w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / det
            w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / det
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not inside.any():
                continue
            z = w0 * sz[i] + w1 * sz[j] + w2 * sz[k]
            region = depth[ya:yb + 1, xa:xb + 1]
            win = inside & (z > region)
            if not win.any():
                continue
            region[win] = z[win]
            n = (w0[..., None] * ncam[f, 0] + w1[..., None] * ncam[f, 1] + w2[..., None] * ncam[f, 2])
            normal[ya:yb + 1, xa:xb + 1][win] = n[win]
            matid[ya:yb + 1, xa:xb + 1][win] = mid
    hit = matid >= 0
    n = normal / np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-9)
    n[n[..., 2] < 0] *= -1                                   # a face seen from behind lit as its front
    key, fill = np.array([-0.45, 0.75, 0.55]), np.array([0.6, -0.1, 0.8])
    key, fill = key / np.linalg.norm(key), fill / np.linalg.norm(fill)
    half_vec = (key + [0, 0, 1]) / np.linalg.norm(key + [0, 0, 1])
    diffuse = np.array([m["diffuseColor"] for m in mats])[np.maximum(matid, 0)]
    specular = np.array([m["specularColor"] for m in mats])[np.maximum(matid, 0)]
    shine = np.array([max(4.0, 128 * m["shininess"]) for m in mats])[np.maximum(matid, 0)]
    lam = 0.38 + 0.72 * np.clip(n @ key, 0, None) + 0.22 * np.clip(n @ fill, 0, None)
    spec = np.clip(n @ half_vec, 0, None) ** shine
    rgb = np.clip(diffuse * lam[..., None] + (specular * 1.4 + 0.08) * spec[..., None], 0, 1)
    rim = (1 - np.abs(n[..., 2])) ** 3 * 0.12                # a little light on the edges (they read on white)
    rgb = np.clip(rgb + rim[..., None], 0, 1)
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[..., :3] = (rgb * 255).astype(np.uint8)
    rgba[..., 3] = np.where(hit, 255, 0)
    part = Image.fromarray(rgba, "RGBA")
    # a soft shadow: the model's outline flattened onto the floor under it
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    allv = np.vstack([v for v, _, _, _ in meshes])
    flat = allv.copy()
    flat[:, 2] = floor
    pts = np.stack([W / 2 + (flat @ right) * scale, H / 2 - (flat @ up) * scale], axis=1)
    ImageDraw.Draw(shadow).polygon([tuple(p) for p in hull(pts)], fill=(15, 23, 42, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(9 * SUPERSAMPLE))
    shadow.alpha_composite(part)
    return shadow.resize(size, Image.LANCZOS)


def model_path(part):
    return os.path.join(MODELS, part + ".wrl")


def sprite_path(part):
    return os.path.join(DIR, part + ".png")


def save_strip(meshes, path):
    """Render TURN views of a model into one strip (a PNG); its size in bytes."""
    from PIL import Image
    model = prepared(meshes)
    strip = Image.new("RGBA", (FRAME[0] * TURN, FRAME[1]), (0, 0, 0, 0))
    for k in range(TURN):
        strip.paste(render(model, 30 + 360 * k / TURN), (FRAME[0] * k, 0))
    strip.save(path, optimize=True)
    return os.path.getsize(path)


def build(parts=None):
    """Render each part's TURN views into one strip (app/assets/kicad3d/<part>.png)."""
    for part in parts or PARTS:
        meshes = read_wrl(model_path(part))
        print(f"{part}: {sum(len(t) for _, t, _ in meshes)} triangles -> {save_strip(meshes, sprite_path(part)) // 1024} Ko")


def names():
    """{part: its French name}: every part PART_3D can show, KiCad's and those modelled with sculta."""
    from app.render import sculta3d
    return {**{part: name for part, (name, _) in PARTS.items()}, **sculta3d.PARTS}


def page_image(part):
    """The strip as a data: URI for agent010's page (a PNG: nothing in it runs), its frame size and view count."""
    import base64
    from app.render import sculta3d
    with open(sprite_path(part) if part in PARTS else sculta3d.sprite_path(part), "rb") as f:
        return {"image": "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii"),
                "frame": list(FRAME), "turn": TURN}


if __name__ == "__main__":
    build(sys.argv[1:] or None)
