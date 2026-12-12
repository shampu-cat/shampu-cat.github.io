"""Cut the desk sprite sheets (cat at keyboard + mouse) into aligned frames.
usage: python extract_desk.py BASE_SHEET OUT_DIR KEYBOARD_WIDTH [PAW_SHEET [DOWN_LEFT_SHEET]]
  BASE_SHEET   "Pixel-Art Tabby Cat Computer Sprite Sheet.png" (6x4: resting, blinking, typing, looking)
  PAW_SHEET        "Pixel-Art Tabby Cat Sprite Sheet.png" (paw on / clicking the mouse while looking around)
  DOWN_LEFT_SHEET  "Pixel Tabby Cat Keyboard Sprite Sheet (1).png" (only its resting, looking down-left frame)
  KEYBOARD_WIDTH how wide the keyboard comes out, in pixels (mini 38, normal 54, big 78)
Writes desk_*.png, a _m.png piece (mouse + the paw on it, so they slide together) and a _p.png (the paw alone,
for the in-between positions while sliding) for every paw-on-mouse frame, and desk.json with the keyboard and mouse boxes, used to light up keys and buttons."""
import json
import os
import sys

import numpy as np
from PIL import Image

# base sheet cell (row, col) -> frame names cat_pet.py uses
BASE = {
    (0, 0): ["desk_0_0", "desk_look_1_1"],        # resting, looking straight at you
    (0, 1): ["desk_0_3", "desk_0_5"],             # eyes half closed (blink in and out)
    (0, 2): ["desk_0_4"],                         # eyes closed (blink, pat, doze)
    (0, 3): ["desk_look_0_0"], (0, 4): ["desk_look_0_1"], (0, 5): ["desk_look_0_2"],  # looking up-left, up, up-right
    (1, 0): ["desk_look_1_0"], (1, 1): ["desk_look_1_2"],                             # looking left, right
    (1, 3): ["desk_look_2_1", "desk_look_2_0"],  # down (+ down-left until the other sheets); (1, 4) looks sideways, unused
    # (1, 2) was meant to be down-left but the cat looks the wrong way there, so it isn't used
    (1, 5): ["desk_3_0"],                         # right paw resting on the mouse
    (2, 0): ["desk_1_1"], (2, 1): ["desk_1_2"],   # left paw: lifted / pressing, far left
    (2, 2): ["desk_1_3"], (2, 3): ["desk_1_4"],   # left paw: lifted / pressing, near the middle
    (2, 4): ["desk_3_2"],                         # right paw clicking the mouse
    (2, 5): ["desk_3_5"],                         # left paw lifted, right paw on the mouse
    (3, 0): ["desk_2_1"], (3, 1): ["desk_2_2"],   # right paw: lifted / pressing, far right
    (3, 2): ["desk_2_3"], (3, 3): ["desk_2_4"],   # right paw: lifted / pressing, near the middle
    (3, 4): ["desk_3_6"],                         # left paw pressing, right paw on the mouse
    (3, 5): ["desk_0_6"],                         # resting again (end of a blink)
}
# extra sheets: frames found by the empty gaps between them -> names
# gaze is <row>_<col>: 0 up/left, 1 level/centre, 2 down/right
PAW_SHEET = {  # "Pixel-Art Tabby Cat Sprite Sheet.png": paw drawn on top of the mouse (+ a reaching row, see extract_reach.py)
    (0, 0): ["desk_mouse_look_0_0"], (0, 1): ["desk_mouse_look_0_1"], (0, 2): ["desk_mouse_look_0_2"],
    (0, 3): ["desk_mouse_look_1_0"], (0, 4): ["desk_mouse_look_1_1"], (1, 0): ["desk_mouse_look_1_2"],
    (1, 1): ["desk_mouse_look_2_0"], (1, 2): ["desk_mouse_look_2_1"], (1, 3): ["desk_mouse_look_2_2"],
    (1, 4): ["desk_look_2_2"],  # resting (paws on the keyboard): its body is used for down-right, with a mirrored head
    (2, 0): ["desk_click_look_0_0"], (2, 1): ["desk_click_look_0_1"], (2, 2): ["desk_click_look_0_2"],
    (2, 3): ["desk_click_look_1_0"], (2, 4): ["desk_click_look_1_1"], (3, 0): ["desk_click_look_1_2"],
    # the clicking down row came out shuffled: (3, 3) looks down-left, (3, 1) down, (3, 2) a little right
    (3, 3): ["desk_click_look_2_0"], (3, 1): ["desk_click_look_2_1"], (3, 2): ["desk_click_look_2_2"],
}
# frames whose head looks the wrong way: keep the body (paw on / pressing the mouse), take the head from a frame
# of the same sheet that looks the right way (same drawing, size and position)
# (applied in order: the paw-on-mouse set is fixed first, then every clicking frame takes its matching head,
# since several of the sheet's clicking heads look the wrong way)
# ("mirror", name): the donor's head flipped left-right. No sheet has a convincing down-right head, so it's the
# down-left one mirrored (a cat's face is near symmetrical).
HEAD_FROM = {
    "desk_mouse_look_2_2": ("mirror", "desk_mouse_look_2_0"),
    "desk_look_2_2": ("mirror", "desk_mouse_look_2_0"),
    **{f"desk_click_look_{r}_{c}": f"desk_mouse_look_{r}_{c}" for r in range(3) for c in range(3)},
}
DOWN_LEFT_SHEET = {  # "Pixel Tabby Cat Keyboard Sprite Sheet (1).png": only its resting, looking down-left frame
    (1, 4): ["desk_look_2_0"],
}
OVERFLOW = 24  # base sheet pixels; keyboards start ~50 px into their cell, so this never touches the cat


def paw_on_mouse(name):
    return name in ("desk_3_0", "desk_3_2", "desk_3_5", "desk_3_6") or name.startswith(("desk_mouse_look_", "desk_click_look_"))


def keyboard_run(m):
    """(left, right) of the keyboard: the opaque run along the bottom edge, starting at its left end."""
    ys, xs = np.nonzero(m)
    y = ys.max() - 3
    left = xs[ys >= ys.max() - 3].min()
    right = left
    while right + 1 < m.shape[1] and m[y, right + 1]:
        right += 1
    return left, right


def base_cells(sheet):
    """6x4 grid. The drawn mouse sometimes pokes past its cell's right edge: crop a little wider, blank the
    left strip (where the previous cell's mouse would show) and cut at the first empty column past the edge."""
    cw, ch = sheet.width // 6, sheet.height // 4
    for (row, col), names in BASE.items():
        x_end = min(sheet.width, (col + 1) * cw + OVERFLOW)
        cell = np.array(sheet.crop((col * cw, row * ch, x_end, (row + 1) * ch)))
        cell[:, :OVERFLOW, 3] = 0
        filled = (cell[..., 3] > 0).any(axis=0)
        gap = next((x for x in range(cw, cell.shape[1]) if not filled[x]), cell.shape[1])
        cell[:, gap:, 3] = 0
        yield names, cell


def bands(filled, min_gap=6):
    """(start, end) runs of True separated by at least min_gap False."""
    idx = np.nonzero(filled)[0]
    breaks = np.nonzero(np.diff(idx) > min_gap)[0]
    starts = [idx[0]] + [idx[b + 1] for b in breaks]
    ends = [idx[b] for b in breaks] + [idx[-1]]
    return list(zip(starts, ends))


def gap_cells(sheet, mapping):
    """Frames found by the empty gaps between them (grids that aren't evenly spaced; rows may hold different
    numbers of frames). Rows that touch are split at their emptiest line."""
    a = np.array(sheet)
    m = a[..., 3] > 128
    rows = bands(m.any(axis=1))
    usual = np.median([y1 - y0 for y0, y1 in rows])
    split = []
    for y0, y1 in rows:
        if y1 - y0 > usual * 1.5:  # two rows drawn touching: cut between them
            third = (y1 - y0) // 3
            cut = y0 + third + int(np.argmin(m[y0 + third:y1 - third].sum(axis=1)))
            split += [(y0, cut), (cut + 1, y1)]
        else:
            split.append((y0, y1))
    for (row, col), names in mapping.items():
        y0, y1 = split[row]
        x0, x1 = bands(m[y0:y1 + 1].any(axis=0))[col]
        yield names, a[y0:y1 + 1, x0:x1 + 1].copy()


def scaled(cells, target_kb):
    """Scale a sheet's frames so its keyboard comes out target_kb wide (one scale per sheet)."""
    cells = list(cells)
    l, r = keyboard_run(cells[0][1][..., 3] > 128)
    scale = target_kb / (r - l + 1)
    for names, cell in cells:
        im = Image.fromarray(cell)
        a = np.array(im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS))
        a[..., 3] = np.where(a[..., 3] > 110, 255, 0)  # hard edge for Windows colour-key transparency
        ys, xs = np.nonzero(a[..., 3] > 0)
        bottom = ys.max()
        yield names, a, xs[ys >= bottom - 3].min(), bottom  # keyboard's left end and bottom: the anchor


def grey_of(a):
    """Keyboard and mouse pixels: grey (red and blue about equal), unlike the warm fur and paws."""
    rgb = a[..., :3].astype(int)
    return (a[..., 3] > 0) & (np.abs(rgb[..., 0] - rgb[..., 2]) < 30)


def keyboard_box(a):
    """(x0, top, x1) of the keyboard in a lined-up frame whose mouse doesn't touch the keyboard (the resting one)."""
    op = a[..., 3] > 0
    x0, x1 = keyboard_run(op)
    share = grey_of(a)[:, x0:x1 + 1].mean(axis=1)  # how much of each row, across the keyboard, is grey
    top = np.nonzero(op[:, x0:x1 + 1].any(axis=1))[0].max()  # bottom row
    while top > 0 and share[top - 1] > 0.6:  # walk up while the row is mostly keyboard (paws above are warm)
        top -= 1
    return x0, top, x1


def mouse_box(a, top, x1):
    """The mouse: dark pixels right of the keyboard, level with it (the arm above it isn't the mouse)."""
    area = np.zeros(a.shape[:2], bool)
    area[top - 3:, x1 + 2:] = True
    ys, xs = np.nonzero(area & grey_of(a))
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def largest_blob(mask):
    """Only the biggest 8-connected group of True pixels."""
    seen, best = np.zeros_like(mask), []
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        stack, blob = [(y, x)], []
        seen[y, x] = True
        while stack:
            cy, cx = stack.pop()
            blob.append((cy, cx))
            for ny in (cy - 1, cy, cy + 1):
                for nx in (cx - 1, cx, cx + 1):
                    if 0 <= ny < mask.shape[0] and 0 <= nx < mask.shape[1] and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        best = blob if len(blob) > len(best) else best
    out = np.zeros_like(mask)
    if best:
        ys, xs = zip(*best)
        out[list(ys), list(xs)] = True
    return out


def grow(mask, steps, allowed):
    """Grow mask by `steps` pixels (4-neighbour), only into `allowed` pixels."""
    for _ in range(steps):
        g = mask.copy()
        g[1:, :] |= mask[:-1, :]; g[:-1, :] |= mask[1:, :]
        g[:, 1:] |= mask[:, :-1]; g[:, :-1] |= mask[:, 1:]
        mask = g & (allowed | mask)
    return mask


def smooth_fill(img, hole):
    """Fill hole from its edges inward with the average of the already-filled neighbours around each pixel.
    Background (transparent) neighbours don't count, so the fill only continues the fur around it."""
    hole = hole & (img[..., 3] == 0)
    while hole.any():
        filled = img[..., 3] > 0
        total = np.zeros(img.shape[:2] + (3,))
        count = np.zeros(img.shape[:2])
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            n_ok = np.roll(filled, (-dy, -dx), axis=(0, 1))
            n_rgb = np.roll(img[..., :3].astype(float), (-dy, -dx), axis=(0, 1))
            total += n_rgb * n_ok[..., None]
            count += n_ok
        edge = hole & (count >= 2)
        if not edge.any():
            return  # the rest of the hole touches only background: leave it see-through
        img[edge, :3] = (total[edge] / count[edge][:, None]).round().astype(img.dtype)
        img[edge, 3] = 255
        hole &= ~edge


def spread(img, empty_mask, directions, depth):
    """Fill transparent pixels of img inside empty_mask by copying neighbours from the given (dy, dx) sides."""
    for _ in range(depth):
        empty = empty_mask & (img[..., 3] == 0)
        if not empty.any():
            return
        for dy, dx in directions:
            src = np.roll(img, (-dy, -dx), axis=(0, 1))  # src[y, x] = img[y + dy, x + dx]
            take = empty & (src[..., 3] > 0)
            img[take] = src[take]
            empty &= ~take


def split_mouse(a, top, x1):
    """(body, piece): piece = the whole mouse plus the paw's own pixels on it (never the keyboard or the fur
    behind it); the fur and keyboard the paw hid are painted into the body, so sliding leaves no hole.
    top, x1: the keyboard's top edge and right end, from the resting frame (every frame is lined up)."""
    H, W = a.shape[:2]
    op, grey = a[..., 3] > 0, grey_of(a)
    mx0, my0, mx1, my1 = mouse_box(a, top, x1)
    mw, mh = mx1 - mx0 + 1, my1 - my0 + 1
    mouse_area = np.zeros((H, W), bool)
    mouse_area[my0 - 1:, x1 + 2:] = True
    paw_area = np.zeros((H, W), bool)  # where a paw on the mouse can be: over its top half and just above it
    paw_area[max(0, my0 - round(mh * 0.8)):my0 + round(mh * 0.6), mx0 - round(mw * 0.7):] = True
    keyboard = np.zeros((H, W), bool)
    keyboard[top:, :x1 + 1] = True
    rgb = a[..., :3].astype(int)
    light = op & paw_area & (rgb.sum(axis=2) > 3 * 150) & (rgb[..., 0] - rgb[..., 2] > 40)  # warm, light: toes
    light = largest_blob(light)  # not stray fur highlights nearby
    shading = op & paw_area & (rgb.sum(axis=2) > 3 * 115) & (rgb[..., 0] - rgb[..., 2] > 30)
    near = grow(light, 2, shading)  # take the toes' darker shading too, so no bits of paw get left behind...
    near = grow(near, 1, op & ~(keyboard & grey))  # ...and the dark outline, but never a piece of the keyboard
    paw = op & near & paw_area
    mouse = op & mouse_area & ~paw
    body = a.copy()
    body[paw | mouse, 3] = 0
    piece = np.zeros_like(a)
    piece[paw | mouse] = a[paw | mouse]
    paw_only = np.zeros_like(a)  # drawn at the in-between positions while sliding, so the paw stays joined to the arm
    paw_only[paw] = a[paw]
    # paint what the paw hid so sliding leaves no hole: over the keyboard the keys carry on from the left;
    # above it, the surrounding fur is blended inward (copying from one side smeared ghost paws or streaks)
    on_keys = np.zeros((H, W), bool)
    on_keys[top:, :] = True
    hole = paw & ~mouse_area
    spread(body, hole & on_keys, ((0, -1),), depth=W)
    smooth_fill(body, hole & ~on_keys)
    return body, piece, paw_only


def main():
    base_path, out, target_kb = sys.argv[1], sys.argv[2], int(sys.argv[3])
    crops = list(scaled(base_cells(Image.open(base_path).convert("RGBA")), target_kb))
    for path, mapping in zip(sys.argv[4:6], (PAW_SHEET, DOWN_LEFT_SHEET)):
        crops += list(scaled(gap_cells(Image.open(path).convert("RGBA"), mapping), target_kb))

    # every frame on one shared canvas, keyboard left and bottom on the same spot
    lpad = max(k for _, _, k, _ in crops)
    right = max(a.shape[1] - k for _, a, k, _ in crops)
    H = max(b for *_, b in crops) + 2
    W = lpad + right + 1
    frames = []
    for names, a, k, b in crops:
        canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        canvas.paste(Image.fromarray(a), (lpad - k, H - 1 - b), Image.fromarray(a))
        frames.append((names, np.array(canvas)))

    # the keyboard's real edges, from the resting frame (its mouse doesn't touch the keyboard)
    x0, top, x1 = keyboard_box(frames[0][1])
    by_name = {n: full for names, full in frames for n in names}
    for target, donor in HEAD_FROM.items():
        mirror = isinstance(donor, tuple)
        donor = donor[1] if mirror else donor
        if target in by_name and donor in by_name:
            a, d = by_name[target].copy(), by_name[donor]
            head_top = min(np.nonzero(a[..., 3])[0].min(), np.nonzero(d[..., 3])[0].min())
            # cut below the chin, above the arms: a head looking down sits lower, so cut lower for those
            neck = head_top + round((top - head_top) * (0.75 if "_look_2_" in target else 0.55))
            head = d[:neck]
            if mirror:  # flip around the body's middle (at the neck), so the head leans the other way
                xs = np.nonzero(d[neck, :, 3])[0]
                axis = (xs.min() + xs.max()) / 2
                head = np.roll(head[:, ::-1], round(2 * axis - (W - 1)), axis=1)
            a[:neck] = head
            for names, full in frames:
                if target in names:
                    full[:] = a
    os.makedirs(out, exist_ok=True)
    mice = {}  # each paw-on-mouse frame's own mouse box, so a click lights up the right spot
    for names, full in frames:  # later sheets override earlier names (the mouse sheet's down-left)
        for name in names:
            if name.startswith("head_"):
                continue  # only used for its head
            if paw_on_mouse(name):
                mice[name] = list(mouse_box(full, top, x1))
                body, piece, paw_only = split_mouse(full, top, x1)
                Image.fromarray(paw_only).save(os.path.join(out, f"{name}_p.png"))
                Image.fromarray(body).save(os.path.join(out, f"{name}.png"))
                Image.fromarray(piece).save(os.path.join(out, f"{name}_m.png"))
            else:
                Image.fromarray(full).save(os.path.join(out, f"{name}.png"))  # mouse stays put, whole

    # keyboard and mouse boxes, for lighting keys and buttons
    box, mouse = [int(x0), int(top), int(x1), int(H - 2)], list(mouse_box(frames[0][1], top, x1))
    with open(os.path.join(out, "desk.json"), "w") as f:
        json.dump({"keyboard": box, "mouse": mouse, "mice": mice}, f)
    print(f"wrote {len(crops)} desk cells", (W, H), "keyboard", box, "mouse", mouse, "to", out)


if __name__ == "__main__":
    main()
