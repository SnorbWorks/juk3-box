"""Cut Gemini's sheets (generate.py) into the kiosk's sprite strips:
services/jb_ui/engine/snow/<name>.webp, every frame side by side, each the
same size, the character's feet (or wheels, skis, track) on the bottom edge,
facing right; and snow/sprites.json with each strip's frame size and count.

    python3 tools/snow-art/cut.py   (needs Pillow and numpy)

The background is magenta (asked for #FF00FF; Gemini sometimes gives a
duller pink): anything magenta-ish turns transparent, softly at the edges,
and the pink spill on the edges is taken out.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "temp files" / "snow-art"
OUT = REPO / "services" / "jb_ui" / "engine" / "snow"

# name: (columns, rows, height on a 1080-high screen in px, lined up by)
SHEETS = {
    "plow": (2, 2, 230, "width"),
    "blower": (4, 2, 205, "height"),
    "skater": (4, 2, 190, "height"),
    "xc": (4, 2, 200, "height"),
    "downhill": (2, 2, 150, "width"),
    "sled": (2, 2, 150, "width"),
}
SCALE = 1.25        # stored a little bigger than shown, for a sharp picture


def key(img: Image.Image) -> Image.Image:
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    # How magenta: red and blue both well above green.
    m = np.minimum(r, b) - g
    alpha = np.clip(1 - (m - 35) / 45, 0, 1)
    # Take the pink spill off the edges: red and blue down toward green.
    spill = np.clip(m, 0, None) * (alpha < 1)
    r2 = r - spill * 0.8
    b2 = b - spill * 0.8
    out = np.dstack([np.clip(r2, 0, 255), g, np.clip(b2, 0, 255), alpha * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def frames(img: Image.Image, cols: int, rows: int, by: str) -> list[Image.Image]:
    """Each cell's character, lined up with the others: the same size (by
    its width for a vehicle, its height for a person, the median of the
    sheet's), standing on the bottom edge, centred on its centre of mass.
    Gemini doesn't put them in exactly the same place in every cell."""
    w, h = img.size
    cells = [img.crop((c * w // cols, r * h // rows, (c + 1) * w // cols, (r + 1) * h // rows))
             for r in range(rows) for c in range(cols)]
    cut = []
    for c in cells:
        box = c.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
        if box:
            cut.append(c.crop(box))
    size = sorted(f.width if by == "width" else f.height for f in cut)[len(cut) // 2]
    out = []
    for f in cut:
        k = size / (f.width if by == "width" else f.height)
        f = f.resize((max(1, round(f.width * k)), max(1, round(f.height * k))), Image.LANCZOS)
        a = np.asarray(f.getchannel("A")).astype(np.float32)
        cx = (a.sum(axis=0) * np.arange(f.width)).sum() / max(1.0, a.sum())
        out.append((f, cx))
    left = max(cx for f, cx in out)
    right = max(f.width - cx for f, cx in out)
    hgt = max(f.height for f, _ in out)
    W = int(np.ceil(left + right))
    frames_ = []
    for f, cx in out:
        canvas = Image.new("RGBA", (W, hgt))
        canvas.paste(f, (round(left - cx), hgt - f.height))
        frames_.append(canvas)
    return frames_


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    for name, (cols, rows, shown, by) in SHEETS.items():
        fs = frames(key(Image.open(RAW / f"{name}.png")), cols, rows, by)
        fh = round(shown * SCALE)
        fw = round(fs[0].width * fh / fs[0].height)
        strip = Image.new("RGBA", (fw * len(fs), fh))
        for i, f in enumerate(fs):
            strip.paste(f.resize((fw, fh), Image.LANCZOS), (i * fw, 0))
        strip.save(OUT / f"{name}.webp", "WEBP", quality=88, method=6)
        meta[name] = {"src": f"{name}.webp", "w": fw, "h": fh, "frames": len(fs), "shown": shown}
        print(f"{name}: {len(fs)} frames of {fw}x{fh}, {(OUT / f'{name}.webp').stat().st_size // 1024} KB")
    (OUT / "sprites.json").write_text(json.dumps(meta, indent=1) + "\n")


if __name__ == "__main__":
    main()
