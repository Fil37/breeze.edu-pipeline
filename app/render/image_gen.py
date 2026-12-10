"""
Image generation for breeze's ILLUSTRATION entities.

Two free backends, tried in this order when settings.image_gen.backend is "auto":
  1. Stable Horde  (anonymous, no account, unlimited, queue of a few minutes)
  2. Hugging Face Inference  (FLUX.1-schnell, ~80 images/month with the free tier; HUGGING_FACE_API_KEY in .env)

The image is cached on disk by sha256(prompt + style + seed), like voice_cache and
render_cache. An unchanged scene never calls the API twice.

BREEZE_OFFLINE=1, or both backends failing, returns None: the caller (agent010)
draws the entity's Lucide icon instead, and the render goes on.

Only the prompt (and the style's words) is sent to the backends.

  .venv/bin/python app/render/image_gen.py     # the 5 pilot prompts
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
INSTANCE = HERE.parent / "instance"
SCHEMAS = HERE.parent / "schemas"
CLIENT_AGENT = "breeze:0.1:anonymous"      # Stable Horde asks clients to name themselves (no contact detail)


def _settings() -> dict:
    with open(SCHEMAS / "settings.json", encoding="utf-8") as f:
        return json.load(f)["image_gen"]


def _cache_key(prompt: str, style: str, seed: int) -> str:
    raw = f"{prompt.strip()}|{style}|{seed}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:32]


def _write_meta(cache_dir: Path, key: str, *, prompt, style, seed, source, cost, ext) -> None:
    meta = {
        "prompt": prompt, "style": style, "seed": seed,
        "source": source, "cost": cost, "ext": ext,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (cache_dir / f"{key}.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _horde(prompt: str, suffix: str, negative: str, seed: int, cfg: dict, timeout: int):
    api_key = os.environ.get(cfg["api_key_env"]) or cfg["anonymous_key"]
    headers = {"apikey": api_key, "Content-Type": "application/json", "Client-Agent": CLIENT_AGENT}
    params = {
        "width": cfg["size"], "height": cfg["size"],
        "steps": cfg["steps"], "cfg_scale": cfg["cfg_scale"],
        "sampler_name": cfg["sampler"], "karras": True, "n": 1,
        "seed": str(seed),
    }
    full = f"{prompt}, {suffix}" if suffix else prompt
    if negative:
        full = f"{full} ### {negative}"        # Stable Horde's way of giving a negative prompt
    body = {
        "prompt": full,
        "params": params, "nsfw": False, "censor_nsfw": True,
        "models": cfg["models"], "r2": True,
    }

    r = requests.post("https://stablehorde.net/api/v2/generate/async",
                      headers=headers, json=body, timeout=30)
    r.raise_for_status()
    job_id = r.json()["id"]

    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(cfg["poll_interval_s"])
        check = requests.get(f"https://stablehorde.net/api/v2/generate/check/{job_id}",
                             headers={"Client-Agent": CLIENT_AGENT}, timeout=30)
        check.raise_for_status()
        if check.json().get("done"):
            break
    else:
        requests.delete(f"https://stablehorde.net/api/v2/generate/status/{job_id}",
                        headers={"Client-Agent": CLIENT_AGENT}, timeout=30)
        raise TimeoutError(f"Stable Horde: no image after {timeout}s")

    status = requests.get(f"https://stablehorde.net/api/v2/generate/status/{job_id}",
                          headers={"Client-Agent": CLIENT_AGENT}, timeout=60)
    status.raise_for_status()
    gens = status.json().get("generations", [])
    if not gens:
        raise RuntimeError("Stable Horde: empty result")
    field = gens[0].get("img") or gens[0].get("url") or ""
    if field.startswith("data:"):
        return base64.b64decode(field.split(",", 1)[1]), "webp", 0.0
    if field.startswith("http"):
        r2 = requests.get(field, timeout=60)
        r2.raise_for_status()
        return r2.content, "webp", 0.0
    return base64.b64decode(field), "webp", 0.0


def _hf(prompt: str, suffix: str, seed: int, cfg: dict):
    token = os.environ.get(cfg["token_env"])
    if not token:
        raise RuntimeError(f"{cfg['token_env']} missing")
    # FLUX.1-schnell is served through the Hugging Face router by fal-ai (checked 2026-12-10: hf-inference
    # dropped it, /v1/images/generations does not exist). A 402 means the account has no credit left.
    width, height = (int(v) for v in cfg["size"].split("x"))
    body = {
        "prompt": f"{prompt}, {suffix}" if suffix else prompt,
        "image_size": {"width": width, "height": height},
        "seed": seed, "num_images": 1,
    }
    r = requests.post(f"https://router.huggingface.co/fal-ai/{cfg['provider_model']}",
                      headers={"Authorization": f"Bearer {token}",
                               "Content-Type": "application/json"},
                      json=body, timeout=cfg["timeout_s"])
    r.raise_for_status()
    url = r.json()["images"][0]["url"]
    if url.startswith("data:"):
        return base64.b64decode(url.split(",", 1)[1]), "png", cfg.get("cost", 0.0012)
    img = requests.get(url, timeout=60)
    img.raise_for_status()
    ext = "jpg" if "jpeg" in img.headers.get("content-type", "") else "png"
    return img.content, ext, cfg.get("cost", 0.0012)


def generate_image(prompt: str, style: str, seed: int, *, channel: str | None = None) -> dict | None:
    """Generate (or fetch from cache) one image.

    Returns {"path": Path, "source": "cache"|"horde"|"hf", "cost": float, "cached": bool}
    or None if no image can be produced (offline, both backends down).
    Raises ValueError on a bad input (unknown style, prompt under 3 words).
    """
    s = _settings()
    if style not in s["styles"]:
        raise ValueError(f"unknown illustration style: {style!r}")
    if not prompt or len(prompt.split()) < 3:
        raise ValueError(f"illustration prompt too short: {prompt!r}")

    base = INSTANCE / (channel or "_shared") / s["cache_dir"]
    base.mkdir(parents=True, exist_ok=True)
    key = _cache_key(prompt, style, seed)

    for candidate in base.glob(f"{key}.*"):
        if candidate.suffix in {".webp", ".png", ".jpg", ".jpeg"}:
            return {"path": candidate, "source": "cache", "cost": 0.0, "cached": True}

    if os.environ.get("BREEZE_OFFLINE") == "1":
        return None

    suffix = s["styles"][style]
    negative = s.get("negative_prompt", "")
    order = {"auto": ["horde", "hf"], "horde": ["horde"], "hf": ["hf"]}[s.get("backend", "auto")]

    errors = []
    for name in order:
        try:
            if name == "horde":
                data, ext, cost = _horde(prompt, suffix, negative, seed, s["horde"], s["horde"]["timeout_s"])
            else:
                data, ext, cost = _hf(prompt, suffix, seed, s["hf"])
        except Exception as e:  # noqa: BLE001 — try the next backend
            errors.append(f"{name}: {type(e).__name__}: {e}")
            continue
        tmp = base / f"{key}.tmp"
        tmp.write_bytes(data)
        tmp.rename(base / f"{key}.{ext}")
        _write_meta(base, key, prompt=prompt, style=style, seed=seed,
                    source=name, cost=cost, ext=ext)
        return {"path": base / f"{key}.{ext}", "source": name, "cost": cost, "cached": False}

    print(f"WARNING image_gen: all backends failed for {prompt!r}: {'; '.join(errors)}",
          file=sys.stderr)
    return None


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv
        load_dotenv(HERE.parent.parent / ".env")
    except ImportError:
        pass
    # Test mode: the 5 pilot prompts from the real storyboards.
    TESTS = [
        ("timbre-poste ancien vu à travers une loupe, image agrandie occupant tout le cadre, fibres du papier visibles",
         "photo_realiste", 1214, "video_4"),
        ("transistor TO-92 en gros plan posé sur un circuit imprimé vert, trois pattes métalliques, marquage sérigraphié",
         "macro", 4004, "video_2"),
        ("microprocesseur Intel 4004 en céramique blanche et capot doré, posé sur fond gris neutre",
         "macro", 1971, "video_2"),
        ("portrait de Godfrey Harold Hardy, mathématicien anglais, costume trois-pièces, photographie d'archives, Cambridge 1914",
         "portrait_archive", 1877, "video_1"),
        ("œil humain vu de profil derrière une lentille biconvexe en verre, cils nets, lumière naturelle douce",
         "macro", 2024, "video_4"),
    ]
    total = 0.0
    for prompt, style, seed, ch in TESTS:
        print(f"[{ch}] {prompt[:70]}…", flush=True)
        t0 = time.time()
        result = generate_image(prompt, style, seed, channel=ch)
        dt = time.time() - t0
        if result is None:
            print(f"  → ECHEC après {dt:.1f}s", flush=True)
            continue
        total += result["cost"]
        print(f"  → {result['path']}  source={result['source']}  {dt:.1f}s  "
              f"coût={result['cost']:.4f}$", flush=True)
    print(f"Total: {total:.4f}$")
