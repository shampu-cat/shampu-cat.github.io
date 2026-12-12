"""Rasterise keycap labels into a tiny bitmap font (frames/font.json); run once on a Mac (needs Pillow).
usage: python make_font.py ../frames/font.json"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789`-=[]\\;',./"
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", 9)  # chunky, rounded
glyphs = {}
for ch in CHARS:
    im = Image.new("1", (16, 18), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"  # no smoothing: hard pixels only
    d.text((2, 1), ch, fill=1, font=font)
    px = im.load()
    glyphs[ch] = {(x, y) for y in range(18) for x in range(16) if px[x, y]}
# one shared box for every glyph so letters sit on the same baseline
ys = [y for g in glyphs.values() for _, y in g]
xs = [x for g in glyphs.values() for x, _ in g]
y0, y1, x0, x1 = min(ys), max(ys), min(xs), max(xs)
out = {ch: ["".join("#" if (x, y) in g else "." for x in range(x0, x1 + 1)) for y in range(y0, y1 + 1)]
       for ch, g in glyphs.items()}
with open(sys.argv[1], "w") as f:
    json.dump(out, f)
print(len(out), "glyphs", x1 - x0 + 1, "x", y1 - y0 + 1)
