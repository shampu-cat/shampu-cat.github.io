"""Turn the GIFs in art/gifs/ (named after the word that plays them) into see-through frames the app can show.
usage: python tools/make_gifs.py      (needs Pillow, numpy and rembg: pip install "rembg[cpu]")
Writes frames/gifs/<word>/<n>.png (at most 180x180, each pixel fully see-through or fully solid, since that's
all Windows' see-through window colour can do) and frames/gifs/<word>/play.json: [[frame, ms], ...] in order.
The background goes: plain white is removed directly (hello), anything else by rembg's cut-out; boom's
explosion frames keep a round fireball with a ragged edge."""
import json
import os
import shutil

import numpy as np
from PIL import Image
from rembg import new_session, remove

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT, MAX = os.path.join(ROOT, "art", "gifs"), os.path.join(ROOT, "frames", "gifs"), 180
WHITE_BG = {"hello"}
REPEAT = {"hello": 8}
LONGEST_MS = {"scuba": 5000}  # only the first 5 seconds of the dance  # the whole hello GIF is a quarter of a second: shown 8 times over, it reads as a wave
session = new_session("isnet-general-use")
rng = np.random.default_rng(1)


def white_cutout(img):
    """Near-white pixels joined to the edge of the picture become see-through (inner white stays)."""
    a = np.array(img)
    white = (a[..., :3].min(axis=2) > 225)
    seen = np.zeros(white.shape, bool)
    stack = [(y, x) for y in range(white.shape[0]) for x in (0, white.shape[1] - 1)]
    stack += [(y, x) for x in range(white.shape[1]) for y in (0, white.shape[0] - 1)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < white.shape[0] and 0 <= x < white.shape[1] and white[y, x] and not seen[y, x]:
            seen[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    return np.where(seen, 0, 255)


def fireball(a):
    """Explosion frame (mostly bright): keep a round blast with a ragged edge."""
    h, w = a.shape[:2]
    lum = a[..., :3].mean(axis=2)
    if (lum > 200).mean() < 0.15:
        return None
    yy, xx = np.mgrid[0:h, 0:w]
    ys, xs = np.nonzero(lum > 200)
    cy, cx = ys.mean(), xs.mean()
    r = np.hypot(yy - cy, xx - cx) / (0.5 * min(h, w))
    return np.where(r + rng.uniform(-0.15, 0.15, r.shape) < 0.9, 255, 0)


for name in sorted(os.listdir(SRC)):
    if not name.endswith(".gif"):
        continue
    word, gif = name[:-4], Image.open(os.path.join(SRC, name))
    out = os.path.join(OUT, word)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    scale = min(1.0, MAX / max(gif.size))
    size = (round(gif.width * scale), round(gif.height * scale))
    play = []
    for i in range(gif.n_frames):
        if sum(ms for _, ms in play) >= LONGEST_MS.get(word, 10 ** 9):
            break
        gif.seek(i)  # convert() gives the whole picture at this point, with earlier frames filled in
        frame = gif.convert("RGBA").resize(size, Image.LANCZOS)
        a = np.array(frame)
        if word in WHITE_BG:
            alpha = white_cutout(frame)
        else:
            alpha = np.array(remove(frame, session=session))[..., 3]
            blast = fireball(a) if word == "boom" else None
            if blast is not None:
                alpha = np.maximum(alpha, blast)
        a[..., 3] = np.where(alpha >= 128, 255, 0)
        Image.fromarray(a).save(os.path.join(out, f"{i}.png"), optimize=True)
        play.append([i, max(20, gif.info.get("duration") or 100)])
    play *= REPEAT.get(word, 1)
    with open(os.path.join(out, "play.json"), "w") as f:
        json.dump(play, f)
    print(word, size, len(set(f for f, _ in play)), "frames,", sum(ms for _, ms in play), "ms")
