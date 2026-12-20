"""The snow characters' art (engine/js/snow.js), drawn by Google's Gemini
image model. One sheet: generate.py <name> <aspect> <prompt-file>, e.g.
generate.py plow 1:1 plow.txt; it saves "temp files/snow-art/<name>.png"
(raw, not committed). Then cut.py makes the kiosk's strips. The API key is
read from ~/.config/gemini/key (never in the repo). Aspects used: plow,
downhill, sled 1:1 (2x2 grid); blower, skater, xc 16:9 (4x2 grid)."""
import base64, json, sys, urllib.request
from pathlib import Path
name, aspect, prompt_file = sys.argv[1], sys.argv[2], sys.argv[3]
out = Path.home() / "Desktop/Projects/juk3box Platform/temp files/snow-art"
key = (Path.home() / ".config/gemini/key").read_text().strip()
body = {"contents": [{"parts": [{"text": Path(prompt_file).read_text()}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect, "imageSize": "2K"}}}
req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/gemini-3-pro-image:generateContent",
                             data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
try:
    data = json.load(urllib.request.urlopen(req, timeout=300))
except urllib.error.HTTPError as e:
    sys.exit(f"{name}: HTTP {e.code} {e.read()[:300]!r}")
for part in data.get("candidates", [{}])[0].get("content", {}).get("parts", []):
    if "inlineData" in part:
        (out / f"{name}.png").write_bytes(base64.b64decode(part["inlineData"]["data"]))
        print(f"{name}: saved"); break
else:
    print(f"{name}: no image", json.dumps(data)[:400])
