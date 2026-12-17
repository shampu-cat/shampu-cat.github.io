"""Cut a sprite sheet (8 frames per row) into aligned, hard-edged PNG frames (run once; needs Pillow + numpy).
usage: python extract_frames.py SHEET OUT_DIR [scale] [row,names]   (default rows: the 8-row roaming sheet)"""
import sys, os
from collections import deque
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cat_pet import ANIMS  # noqa: E402  (only frames some animation shows are written)
USED = {f"{row}_{i}" for row, order, _, _ in ANIMS.values() for i in order}

ROWS = ["idle", "walk", "run", "look", "sleep", "jump", "paw", "stretch"]
src, out = sys.argv[1], sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 0.55
if len(sys.argv) > 4:
    ROWS = sys.argv[4].split(",")
sheet = Image.open(src).convert("RGBA")
a = np.array(sheet)
mask = a[..., 3] > 128

# connected components on a 4x-downsampled mask (fast enough in pure Python)
small = mask.reshape(mask.shape[0] // 4, 4, mask.shape[1] // 4, 4).any(axis=(1, 3))
seen = np.zeros_like(small)
boxes = []
H, W = small.shape
for y0, x0 in zip(*np.nonzero(small)):
    if seen[y0, x0]:
        continue
    q = deque([(y0, x0)]); seen[y0, x0] = True
    ys, xs = [], []
    while q:
        y, x = q.popleft(); ys.append(y); xs.append(x)
        for ny in (y - 1, y, y + 1):
            for nx in (x - 1, x, x + 1):
                if 0 <= ny < H and 0 <= nx < W and small[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; q.append((ny, nx))
    if len(ys) > 200:  # drop stray whisker specks
        own = np.zeros_like(small); own[ys, xs] = True  # this cat only: drops nearby loose specks
        boxes.append((min(xs) * 4, min(ys) * 4, max(xs) * 4 + 4, max(ys) * 4 + 4, own))
n = 8 * len(ROWS)
assert len(boxes) == n, f"expected {n} cats, found {len(boxes)}"

boxes.sort(key=lambda b: (b[1] + b[3]) / 2)
rows = [sorted(boxes[i:i + 8], key=lambda b: b[0]) for i in range(0, n, 8)]

os.makedirs(out, exist_ok=True)
for name, row in zip(ROWS, rows):
    crops = []
    for (x0, y0, x1, y1, own) in row:
        keep = own.repeat(4, 0).repeat(4, 1)[y0:y1, x0:x1]
        c = np.array(sheet.crop((x0, y0, x1, y1))); c[..., 3] *= keep
        c = Image.fromarray(c)
        c = c.resize((max(1, round(c.width * scale)), max(1, round(c.height * scale))), Image.LANCZOS)
        ca = np.array(c)
        ca[..., 3] = np.where(ca[..., 3] > 110, 255, 0)  # hard edge: Windows colour-key transparency has no partial alpha
        m = ca[..., 3] > 0
        cx = np.nonzero(m)[1].mean()  # body centroid: steadier anchor than the bbox, which the tail swings
        bottom = np.nonzero(m.any(axis=1))[0].max()
        crops.append((Image.fromarray(ca), cx, bottom))
    # one canvas per animation: every frame's centroid on the centre line, feet on the bottom row
    half = max(max(cx, im.width - cx) for im, cx, _ in crops)
    cw = int(np.ceil(half * 2)) + 2
    ch = max(b for _, _, b in crops) + 2
    for i, (im, cx, bottom) in enumerate(crops):
        if f"{name}_{i}" not in USED:
            continue
        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.paste(im, (round(cw / 2 - cx), ch - 1 - bottom), im)
        canvas.save(os.path.join(out, f"{name}_{i}.png"))
        if name not in ("idle", "look"):  # those face the viewer and are never mirrored
            canvas.transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(out, f"{name}_{i}_flip.png"))
print("wrote frames to", out)
