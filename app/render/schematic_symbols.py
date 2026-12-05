"""
Schematic symbols for the two-lead parts the renderer had no drawing for (2026-12-05): capacitor, inductor, Zener
diode, photodiode, photoresistor (LDR), fuse, quartz crystal, motor, buzzer, loudspeaker.

Sources (app/assets/schematic/LICENSE.txt): schemdraw (MIT), drawn here once; the Electrical Symbol Library (CC0)
for the buzzer and the loudspeaker (app/assets/schematic/esl/). build() writes app/assets/schematic/symbols.json:
  {TYPE: {"w": px, "h": px, "ports": [left, right], "body": "<path .../>..."}}
each drawn horizontally, its leads at (0, h/2) and (w, h/2), in currentColor (agent010 colours it), strokes 4 px.
The renderer reads only symbols.json (symbol()): neither schemdraw nor the network is needed to render.

  python app/render/schematic_symbols.py      rebuild symbols.json
"""

import json
import os
import re
import xml.etree.ElementTree as ET

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SYMBOL_DIR = os.path.join(BASE_DIR, "app", "assets", "schematic")
SYMBOLS_PATH = os.path.join(SYMBOL_DIR, "symbols.json")
LENGTH = 140              # px between the two leads (as agent010's RESISTOR)
STROKE = 4                # px, as agent010's INK
SVG_NS = "http://www.w3.org/2000/svg"
ALLOWED_TAGS = {"g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon", "text", "tspan"}
ALLOWED_ATTRS = {"d", "points", "x", "y", "cx", "cy", "r", "rx", "ry", "width", "height", "transform", "style",
                 "x1", "y1", "x2", "y2", "text-anchor", "font-size", "font-family", "fill", "stroke", "stroke-width"}

# type -> (source, what to draw, its two leads' names (left, right))
PARTS = {
    "CAPACITOR": ("schemdraw", "Capacitor", ("left", "right")),
    "CAPACITOR_POLARIZED": ("schemdraw", "Capacitor:polar", ("left", "right")),     # the + on the left lead
    "INDUCTOR": ("schemdraw", "Inductor", ("left", "right")),
    "ZENER_DIODE": ("schemdraw", "Zener", ("anode", "cathode")),
    "PHOTODIODE": ("schemdraw", "Photodiode", ("anode", "cathode")),
    "LDR": ("schemdraw", "PhotoresistorIEC", ("left", "right")),
    "FUSE": ("schemdraw", "FuseIEC", ("left", "right")),
    "CRYSTAL": ("schemdraw", "Crystal", ("left", "right")),
    "MOTOR": ("schemdraw", "Motor", ("left", "right")),
    "BUZZER": ("esl", "piezo.svg", ("left", "right")),
    "SPEAKER": ("esl", "loudspeaker.svg", ("left", "right")),
}


def clean(node):
    """`node` and its children kept only if they draw (no script, no link, no foreign namespace), black made
    currentColor. Returns the markup."""
    tag = node.tag.split("}")[-1]
    if tag not in ALLOWED_TAGS:
        return ""
    attrs = {}
    for key, value in node.attrib.items():
        name = key.split("}")[-1]
        if "}" in key or name not in ALLOWED_ATTRS:
            continue
        value = re.sub(r"#000000|#000\b|\bblack\b", "currentColor", value)
        if re.search(r"url\(|javascript:|expression\(", value, re.I):
            continue
        attrs[name] = value
    inner = (node.text or "").strip() if tag in ("text", "tspan") else ""
    children = "".join(clean(child) for child in node)
    text = "".join(f' {k}="{v}"' for k, v in attrs.items())
    return f"<{tag}{text}>{_escape(inner)}{children}</{tag}>" if (children or inner or tag != "g") else ""


def _escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _stroke(style, width):
    """A style with its stroke width set to `width` (drawing units)."""
    style = re.sub(r"stroke-width:[^;]*;?", "", style or "")
    return f"stroke-width:{width:.3g};{style}"


def from_schemdraw(what):
    """A schemdraw element drawn left to right at its usual size, the whole drawing scaled so its leads are LENGTH
    apart (its strokes STROKE px once scaled)."""
    import schemdraw
    import schemdraw.elements as elm
    schemdraw.use("svg")
    name, _, option = what.partition(":")
    probe = schemdraw.Drawing(show=False)
    element = probe.add(getattr(elm, name)(**({option: True} if option else {})).right())
    scale = LENGTH / ((element.absanchors["end"][0] - element.absanchors["start"][0]) * 36)   # 36 px a unit
    drawing = schemdraw.Drawing(show=False, lw=STROKE / scale)
    drawing.add(getattr(elm, name)(**({option: True} if option else {})).right())
    root = ET.fromstring(drawing.get_imagedata("svg"))
    _, y0, _, h = (float(v) for v in root.get("viewBox").split())
    half = max(-y0, y0 + h) * scale
    body = "".join(clean(child) for child in root)
    return {"w": LENGTH, "h": round(2 * half, 1),
            "body": f'<g transform="translate(0 {half:.2f}) scale({scale:.4f})">{body}</g>'}


def from_esl(filename):
    """A vertical Electrical Symbol Library drawing (leads at the top and the bottom, in its middle), turned a
    quarter so they are on the left and the right, scaled so they are LENGTH apart."""
    root = ET.parse(os.path.join(SYMBOL_DIR, "esl", filename)).getroot()
    _, _, w, h = (float(v) for v in root.get("viewBox").split())
    layer = next(g for g in root.iter(f"{{{SVG_NS}}}g") if g.get("id") == "layer1")
    scale = LENGTH / h
    for node in layer.iter():
        if node.get("style") and "stroke" in node.get("style") and "stroke:none" not in node.get("style"):
            node.set("style", _stroke(node.get("style"), STROKE / scale))
    body = "".join(clean(child) for child in layer)
    # (x, y) -> rotate(-90): (y, -x); + w/2: the leads on y = 0; scaled; + half the height
    transform = (f"translate(0 {w * scale / 2:.2f}) scale({scale:.4f}) translate(0 {w / 2:.4f}) rotate(-90) "
                 f"{layer.get('transform') or ''}")
    return {"w": LENGTH, "h": round(w * scale, 1), "body": f'<g transform="{transform.strip()}">{body}</g>'}


def build(path=SYMBOLS_PATH):
    out = {}
    for kind, (source, what, ports) in PARTS.items():
        drawn = from_schemdraw(what) if source == "schemdraw" else from_esl(what)
        if kind == "MOTOR":                # the French symbol: an M in the circle
            drawn["body"] += (f'<text x="{LENGTH / 2:g}" y="{drawn["h"] / 2 + 10:.1f}" text-anchor="middle" '
                              f'font-size="28" font-family="DejaVu Sans, Arial, sans-serif" style="fill:currentColor;font-weight:700">M</text>')
        out[kind] = {**drawn, "ports": list(ports), "source": source}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return out


_CACHE = {}


def symbols():
    if not _CACHE:
        with open(SYMBOLS_PATH, encoding="utf-8") as f:
            _CACHE.update(json.load(f))
    return _CACHE


STATE_COLOURS = {"on": "#22C55E", "lit": "#EAB308", "blown": "#EF4444"}
# the state each part shows (agent010 fades the coloured image in over the plain one)
STATE_OF = {"CAPACITOR": "charged", "INDUCTOR": "on", "ZENER_DIODE": "on", "CRYSTAL": "on", "PHOTODIODE": "lit",
            "LDR": "lit", "FUSE": "blown", "MOTOR": "on", "BUZZER": "on", "SPEAKER": "on"}


def data_uri(drawn, colour):
    """The symbol as an SVG image (a data: URI, shown with <image>: an SVG shown that way runs nothing), in `colour`."""
    import base64
    w, h = round(drawn["w"]), max(30, round(drawn["h"]))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" overflow="visible" '
           f'color="{colour}"><g transform="translate(0 {(h - drawn["h"]) / 2:.1f})">{drawn["body"]}</g></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def page_symbol(kind, polarized=False, ink="#0F172A"):
    """What agent010's page needs to draw a part: its size, its image in ink and, for its state, in its colour."""
    drawn = symbol(kind, polarized)
    if not drawn:
        return None
    state = STATE_OF.get(kind)
    return {"w": round(drawn["w"]), "h": max(30, round(drawn["h"])), "state": state, "image": data_uri(drawn, ink),
            "active": data_uri(drawn, STATE_COLOURS[state]) if state in STATE_COLOURS else None}


def symbol(kind, polarized=False):
    """The drawing of a part type (a polarized capacitor's own), or None."""
    table = symbols()
    return table.get(f"{kind}_POLARIZED") if polarized and f"{kind}_POLARIZED" in table else table.get(kind)


if __name__ == "__main__":
    for kind, s in build().items():
        print(f"{kind:20} {s['w']:>6} x {s['h']:<6} {s['source']}")
