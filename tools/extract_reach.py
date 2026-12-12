"""Cut the reaching-up row (cat on its hind legs swatting upward, facing right) into reach_<i>.png (+ _flip).
usage: python extract_reach.py "Pixel-Art Tabby Cat Sprite Sheet.png" ../frames/normal
Scaled so the first (crouching, looking up) frame is as tall as the roaming cat sitting (frames/<size>/idle_0.png),
and lined up on the hind feet so the cat stays planted while it reaches."""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_desk import gap_cells  # noqa: E402  (same "find frames by the gaps" logic)

REACH_ROW = 4  # rows 0-3 are the desk frames
src, out = sys.argv[1], sys.argv[2]
sheet = Image.open(src).convert("RGBA")
cells = [cell for _, cell in gap_cells(sheet, {(REACH_ROW, c): [f"reach_{c}"] for c in range(6)})]

idle = np.array(Image.open(os.path.join(out, "idle_0.png")))[..., 3] > 0
sit_h = np.ptp(np.nonzero(idle.any(axis=1))[0]) + 1
first_h = np.ptp(np.nonzero((cells[0][..., 3] > 128).any(axis=1))[0]) + 1
scale = sit_h / first_h

frames = []
for cell in cells:
    im = Image.fromarray(cell)
    a = np.array(im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS))
    a[..., 3] = np.where(a[..., 3] > 110, 255, 0)  # hard edge for Windows colour-key transparency
    ys, xs = np.nonzero(a[..., 3] > 0)
    bottom = ys.max()
    feet = xs[ys >= bottom - max(2, round(a.shape[0] * 0.06))].mean()  # hind feet: the anchor
    frames.append((a, feet, bottom))

half = max(max(f, a.shape[1] - f) for a, f, _ in frames)
W, H = int(np.ceil(half * 2)) + 2, max(b for *_, b in frames) + 2
for i, (a, feet, bottom) in enumerate(frames):
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    im = Image.fromarray(a)
    canvas.paste(im, (round(W / 2 - feet), H - 1 - bottom), im)
    canvas.save(os.path.join(out, f"reach_{i}.png"))
    canvas.transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(out, f"reach_{i}_flip.png"))
print("wrote 6 reaching frames", (W, H), "to", out)
