"""Render the README / website images from the app's own frames: a banner and a few GIFs.
usage: python tools/make_media.py          (needs Pillow; writes docs/media/)"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from cat_pet import COLOURS, PAW_PRINT, Z_GLYPH  # noqa: E402  (the app's own pixel shapes and colours)

F = os.path.join(ROOT, "frames", "normal")
OUT = os.path.join(ROOT, "docs", "media")
BG = (23, 32, 54)  # night-desk navy, same as the website
SCALE = 3
font = json.load(open(os.path.join(ROOT, "frames", "font.json")))
os.makedirs(OUT, exist_ok=True)
random.seed(7)


def frame(name):
    return Image.open(os.path.join(F, name + ".png")).convert("RGBA")


def pixels(rows, colour, cell=1, outline=(43, 35, 32, 255)):
    """Same look as the app: coloured pixels with a thin dark outline."""
    on = {(y + 1, x + 1) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == "#"}
    edge = {(y + dy, x + dx) for y, x in on for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))} - on
    im = Image.new("RGBA", ((len(rows[0]) + 2) * cell, (len(rows) + 2) * cell), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for col, cells in ((outline, edge), (colour, on)):
        for y, x in cells:
            d.rectangle((x * cell, y * cell, x * cell + cell - 1, y * cell + cell - 1), fill=col)
    return im


def word(text, cell=1, start=0):
    blank = Image.new("RGBA", (5 * cell, (len(font["A"]) + 2) * cell), (0, 0, 0, 0))  # a space
    imgs = [blank if ch == " " else pixels(font[ch], COLOURS[(start + i) % len(COLOURS)], cell)
            for i, ch in enumerate(text)]
    w = sum(i.width - cell for i in imgs) + cell
    out = Image.new("RGBA", (w, max(i.height for i in imgs)), (0, 0, 0, 0))
    x = 0
    for i in imgs:
        out.paste(i, (x, 0), i)
        x += i.width - cell
    return out


def save_gif(frames, name, ms=80):
    big = [f.convert("RGB").resize((f.width * SCALE, f.height * SCALE), Image.NEAREST) for f in frames]
    big[0].save(os.path.join(OUT, name), save_all=True, append_images=big[1:], duration=ms, loop=0, optimize=True)
    print("wrote", name, big[0].size, len(big), "frames")


def canvas(w, h):
    return Image.new("RGBA", (w, h), BG + (255,))


def ground(c, y):
    ImageDraw.Draw(c).rectangle((0, y, c.width, c.height), fill=(13, 19, 34, 255))  # the taskbar


# --- galloping across the taskbar (two whole laps per loop, so the GIF loops without a jump) --------------------
def walk_gif():
    W, H = 220, 96
    out = []
    for i in range(48):
        c = canvas(W, H)
        ground(c, 86)
        f = frame(f"run_{i % 8}")
        x = round(i * 2 * (W + 60) / 48) % (W + 60)  # two laps: about a body length per stride, so the paws don't skate
        c.paste(f, (x - 50 - f.width // 2, 86 - f.height), f)
        out.append(c)
    save_gif(out, "walk.gif", 70)


# --- desk mode: paws tap, keys light up, colourful letters float ----------------------------------------
def desk_gif():
    desk = json.load(open(os.path.join(F, "desk.json")))
    kx0, ky0, kx1, ky1 = desk["keyboard"]
    base = frame("desk_0_0")
    W, H = 150, 125
    text = "HI SHAMPU"
    out, floats = [], []
    for i in range(len(text) * 4 + 12):
        c = canvas(W, H)
        ox, oy = (W - base.width) // 2, H - base.height
        k = i // 4
        ch = text[k] if k < len(text) else " "
        xf = 0.2 + 0.6 * random.random() if ch != " " else 0.5
        name = "desk_0_0"
        if k < len(text) and i % 4 in (0, 1) and ch != " ":
            name = ("desk_1_1" if i % 4 == 0 else "desk_1_2") if xf < 0.5 else ("desk_2_1" if i % 4 == 0 else "desk_2_2")
        f = frame(name)
        c.paste(f, (ox, oy), f)
        if k < len(text) and i % 4 == 1 and ch != " ":
            colour = COLOURS[k % len(COLOURS)]
            cx = ox + kx0 + xf * (kx1 - kx0)
            row = random.randint(0, 3)
            rh = (ky1 - ky0) / 5
            ImageDraw.Draw(c).rectangle((cx - 2, oy + ky0 + row * rh, cx + 2, oy + ky0 + row * rh + rh - 1), fill=colour)
            floats.append([pixels(font[ch], colour, 2), cx, oy + ky0, 0])
        for fl in floats:
            img, x, y, age = fl
            c.paste(img, (int(x - img.width / 2 + (x - W / 2) * age * 0.06), int(y - img.height - age * 5)), img)
            fl[3] += 1
        floats = [fl for fl in floats if fl[3] < 12]
        out.append(c)
    save_gif(out, "desk.gif", 90)


# --- napping with floating Zs ----------------------------------------------------------------------------
def sleep_gif():
    W, H = 140, 110
    zs = [pixels(Z_GLYPH, (244, 238, 228, 255), s) for s in (1, 1, 2)]
    out = []
    for i in range(36):
        c = canvas(W, H)
        ground(c, 100)
        f = frame(f"sleep_{(i // 4) % 8}")
        x = (W - f.width) // 2
        c.paste(f, (x, 104 - f.height), f)
        for start in (0, 12, 24):
            a = ((i - start) % 36) / 36
            z = zs[min(2, int(a * 3))]
            zx = x + 14 - a * 20 + math.sin(a * 12) * 3
            c.paste(z, (int(zx), int(70 - a * 60)), z)
        out.append(c)
    save_gif(out, "sleep.gif", 110)


# --- petting: hearts --------------------------------------------------------------------------------------
def pet_gif():
    W, H = 130, 110
    out = []
    order = ["idle_0"] * 4 + ["pet_3", "pet_4"] * 2 + ["pet_5", "pet_6", "pet_7", "pet_6"] * 5
    for name in order:
        c = canvas(W, H)
        ground(c, 100)
        f = frame(name)
        c.paste(f, ((W - f.width) // 2, 100 - f.height), f)
        out.append(c)
    save_gif(out, "pet.gif", 140)


# --- chasing the cursor: leap, then reach up ---------------------------------------------------------------
def reach_gif():
    W, H = 130, 130
    cursor = Image.new("RGBA", (9, 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(cursor)
    d.polygon([(0, 0), (0, 10), (3, 7), (5, 11), (7, 10), (5, 6), (9, 6)], fill=(255, 255, 255, 255), outline=(20, 20, 20, 255))
    out = []
    for i in range(30):
        c = canvas(W, H)
        ground(c, 120)
        f = frame(f"reach_{[0, 1, 2, 3, 4, 3, 4, 5][i % 8]}")
        c.paste(f, ((W - f.width) // 2, 120 - f.height), f)
        c.paste(cursor, (W // 2 + 8 + int(math.sin(i / 3) * 6), 8 + int(math.cos(i / 4) * 4)), cursor)
        out.append(c)
    save_gif(out, "reach.gif", 110)


# --- banner: the name in Shampu's own letters, Shampu at its keyboard ------------------------------------------
def rounded_text(text, size, start=0, outline=3):
    """Text in the app's rounded font at full size, each letter its own colour with a dark outline."""
    from PIL import ImageFont
    f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", size)
    pad = outline + 2
    w = int(f.getlength(text)) + 2 * pad
    out = Image.new("RGBA", (w, size + 2 * pad + size // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    x, colour_i = pad, start
    for ch in text:
        if ch != " ":
            d.text((x, pad), ch, font=f, fill=COLOURS[colour_i % len(COLOURS)],
                   stroke_width=outline, stroke_fill=(43, 35, 32, 255))
            colour_i += 1
        x += f.getlength(ch)
    return out


def banner():
    W, H = 1280, 400
    c = canvas(W, H)
    title = rounded_text("Shampu", 150, outline=7)
    c.paste(title, (70, 70), title)
    tag = rounded_text("a pixel cat that lives on your desktop", 40, start=3, outline=3)
    c.paste(tag, (82, 70 + title.height + 4), tag)
    f = frame("desk_0_0")
    f = f.resize((f.width * 4, f.height * 4), Image.NEAREST)
    c.paste(f, (W - f.width - 40, H - f.height), f)
    for i, (x, y) in enumerate([(820, 40), (880, 120), (790, 205)]):
        p = pixels(PAW_PRINT, COLOURS[(i * 3) % len(COLOURS)], 4)
        c.paste(p, (x, y), p)
    c.convert("RGB").save(os.path.join(OUT, "banner.png"))
    print("wrote banner.png", c.size)


walk_gif()
desk_gif()
sleep_gif()
pet_gif()
reach_gif()
banner()
