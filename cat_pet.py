"""Shampu: a little tabby cat that lives on your desktop.

Run:  pythonw cat_pet.py      (pythonw = no console window on Windows)
Click: it reacts.  Press and hold: pet it (hearts).  Drag: pick it up and throw it.
Right-click (Control-click on a Mac): size / Desk mode / nap / quit.  Ctrl+Alt+L: lock or unlock (clicks pass through).
Standard library only; the frames in ./frames come from tools/extract_frames.py.
"""
import json
import math
import os
import random
import sys
import time

WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))  # _MEIPASS: inside the .exe
FRAMES = os.path.join(HERE, "frames")
SIZES = ["mini", "normal", "big"]
SETTINGS = os.path.join(os.path.expanduser("~"), ".cat_pet.json")
ERROR_LOG = os.path.join(os.path.expanduser("~"), "shampu-errors.log")  # if anything goes wrong, it's noted here
KEY = "#ff00fe"  # colour Windows makes see-through (and click-through)
TICK_MS = 33
SLEEP_TICK_MS = 150  # asleep or daydreaming: redraw ~7 times a second instead of 30, to save battery
ANIM_SPEED = 0.7  # every animation plays at this fraction of the fps below; lower = calmer cat
GRAVITY, WALK, RUN = 1900, 70 * ANIM_SPEED, 240 * ANIM_SPEED  # feet keep pace with the slower legs
DAYDREAM_AFTER, SLEEP_AFTER = 120, 300  # seconds without keyboard/mouse use
PAT_HOLD_MS = 350
POPUP_LIFE = 0.9  # seconds a typed letter floats before it's gone
# which way each row of the sheet faces: 1 right, -1 left, missing = faces the viewer (never flipped)
FACES = {"walk": 1, "run": 1, "sneak": 1, "jump": 1, "play": 1, "paw": 1, "sleep": -1, "stretch": -1, "pet": 1, "reach": 1}
# (row, frame order, fps, loops)
ANIMS = {
    "idle":     ("idle", [0] * 14 + [1, 2, 3, 4, 5, 6, 7], 6, True),   # mostly still, a blink now and then
    "daydream": ("idle", [0] * 40 + [1, 2, 1], 4, True),               # sits up and stares, rare slow blink
    "pat_in":   ("pet", [3, 4], 4, False),                              # leans into your hand, hearts start
    "pat":      ("pet", [5, 6, 7, 6], 3, True),                         # sits up, eyes shut, hearts float
    "look":     ("look", [0, 1, 5, 6, 7, 7, 6, 5, 0], 4, False),        # glance around
    "tilt":     ("look", [5, 6, 7, 7, 7, 6], 5, False),                 # curious head tilt
    "drowsy":   ("look", [0, 2, 3, 4, 3, 2, 3, 3], 3, False),           # heavy eyes before a nap
    "walk":     ("walk", list(range(8)), 10, True),
    "run":      ("run", list(range(8)), 16, True),                      # a real gallop (art/moves.png)
    "sneak":    ("sneak", list(range(7)), 8, True),                     # low and slow, creeping up on the cursor
    "sleep":    ("sleep", list(range(8)), 2.5, True),
    "stretch":  ("stretch", list(range(8)), 6, False),                  # ends sitting, facing the viewer
    "play":     ("play", list(range(8)) + [7] * 4, 10, False),          # once: wiggle, spring up, swat at the air, sit
    "swipe":    ("paw", [2, 3, 4, 5, 4, 3], 12, True),
    "reach":    ("reach", [0, 1, 2, 3, 4, 5], 8, True),                # up on its hind legs, swatting at the cursor
    "crouch":   ("jump", [0, 1, 1], 12, False),
    "land":     ("jump", [5, 6, 7], 12, False),
    "rise":     ("jump", [2], 1, True),
    "apex":     ("jump", [3], 1, True),
    "fall":     ("jump", [4], 1, True),
    "held":     ("jump", [2], 1, True),
    # desk mode: frames desk_<row>_<col> from the keyboard sheet (row 0 rest/blink, 1 left paw, 2 right paw, 3 mouse)
    "desk":          ("desk", ["0_0"] * 30 + ["0_3", "0_4", "0_5", "0_6"], 6, True),
    "desk_blink":    ("desk", ["0_3", "0_4", "0_5", "0_6"], 8, False),
    "desk_daydream": ("desk", ["0_0"] * 50 + ["0_3", "0_4", "0_3"], 4, True),
    "desk_pat":      ("desk", ["0_3", "0_4", "0_5", "0_4"], 3, True),
    "desk_sleep":    ("desk", ["0_4"], 1, True),
    "desk_held":     ("desk", ["0_0"], 1, True),
}
CALM = {"idle", "walk", "run", "look", "tilt", "play", "chase", "stretch", "reach"}  # states "you went away" may interrupt


class Cat:
    """All behaviour, no GUI: step() moves the cat, frame() names the image to show."""

    def __init__(self, area, w, h):
        self.area, self.w, self.h = area, w, h
        self.x = random.uniform(area[0] + w, area[2] - w)
        self.y = area[1] + h  # starts high and drops in
        self.vx = self.vy = 0.0
        self.facing = 1
        self.chase_until = 0.0
        self.clicks = []
        self.pointer = (0, 0)
        self.away_nap = False  # asleep because you left: wakes when you're back
        self.desk = False  # desk mode: sits at its keyboard and types/mouses along with you
        self.tap = None  # desk mode: ((paw-up frame, paw-down frame), when)
        self.mouse_at = -10.0  # last time you moved or clicked the mouse
        self.fleeing = False  # running off after too many clicks: more clicks don't stop it
        self.lunged_at = -1e9  # when it last lunged at the cursor: one lunge, then it plays with it
        self.pounced = False  # mid-pounce at the cursor: after landing it tries to reach it for a bit
        self.flee_after_landing = False
        self.clicking = False
        self.go("air")

    @property
    def ground(self):
        return self.area[3]

    def go(self, state, anim=None, dur=None):
        self.state, self.t = state, 0.0
        self.anim = anim or (state if state in ANIMS else "fall")  # "air" and "chase" pick poses as they go
        self.dur = dur if dur is not None else random.uniform(2, 5)
        self.anim_t = 0.0

    def set_anim(self, anim):
        if anim != self.anim:
            self.anim, self.anim_t = anim, 0.0

    def anim_done(self):
        _, order, fps, loop = ANIMS[self.anim]
        return not loop and self.anim_t * fps * ANIM_SPEED >= len(order)

    def frame(self):
        if self.desk and self.state == "desk":
            age = time.monotonic() - self.tap[1] if self.tap else 1.0
            if age < 0.16:
                return "desk_" + self.tap[0][0 if age < 0.06 else 1]  # paw lifts, then presses
            row, col = self.gaze()
            if self.clicking:
                return f"desk_click_look_{row}_{col}"  # paw pressing the mouse, head following the cursor
            if time.monotonic() - self.mouse_at < 0.6:
                return f"desk_mouse_look_{row}_{col}"  # paw on the mouse while you move yours
            _, order, fps, _ = ANIMS[self.anim]
            resting = self.anim == "desk" and order[int(self.anim_t * fps * ANIM_SPEED) % len(order)] == "0_0"
            if resting and age > 0.8:  # paused typing (and not blinking): looks toward your cursor
                return f"desk_look_{row}_{col}"
        row, order, fps, loop = ANIMS[self.anim]
        i = int(self.anim_t * fps * ANIM_SPEED)
        i = i % len(order) if loop else min(i, len(order) - 1)
        native = FACES.get(row)
        return f"{row}_{order[i]}" + ("_flip" if native and native != self.facing else "")

    def gaze(self):
        """(row, col) of where your cursor is from its head: 0 up/left, 1 level/centre, 2 down/right."""
        dx = self.pointer[0] - self.x
        dy = self.pointer[1] - (self.y - self.h * 0.7)
        return (0 if dy < -50 else 2 if dy > 50 else 1), (0 if dx < -60 else 2 if dx > 60 else 1)

    @property
    def sink(self):
        return 4 if self.state == "sleep" else 0  # curls slightly into the taskbar

    # ---- decisions -------------------------------------------------------
    def settle(self):
        self.fleeing = False
        if self.flee_after_landing:
            self.run_off()
        elif time.monotonic() < self.chase_until:
            self.go("chase", "run")
        else:
            self.go("idle")

    def pick_next(self):
        choice = random.choices(
            ["walk", "run", "look", "play", "jump", "chase", "stretch", "idle"],
            [30, 8, 12, 7, 6, 20, 4, 10])[0]
        if choice in ("walk", "run"):
            self.target = random.uniform(self.area[0] + self.w, self.area[2] - self.w)
            self.facing = 1 if self.target > self.x else -1
            self.go(choice, dur=30)
        elif choice == "jump":
            self.jump(random.choice([-1, 1]) * random.uniform(60, 200), random.uniform(450, 750))
        elif choice == "chase":
            self.chase_until = time.monotonic() + random.uniform(8, 15)
            self.go("chase", "run")
        elif choice == "play":
            self.go("play")
        else:
            self.go(choice, dur=random.uniform(2, 6))

    def cursor_above(self, px, py, within, low=0.7):
        """The cursor is a little above the cat (not too high to reach) and within `within` px sideways."""
        return self.ground - 320 < py < self.ground - self.h * low and abs(px - self.x) < within  # 0.7: just over its head

    def paw_reach(self):
        """How far in front of its middle the swatting paw lands (the paw frames, measured)."""
        return self.h * 0.28

    def pounce(self, px, py):
        """Leap in an arc whose top is right at the cursor."""
        rise = max(40.0, min(320.0, self.ground - py))
        vy = min(900.0, (2 * GRAVITY * rise) ** 0.5)
        vx = max(-700.0, min(700.0, (px - self.x) / (vy / GRAVITY)))  # reach the cursor's x at the top
        self.jump(vx, vy)
        self.pounced = True

    def jump(self, vx, power):
        self.go("crouch")
        self.jump_v = (vx, -power)
        if vx:
            self.facing = 1 if vx > 0 else -1

    def wake(self):
        self.away_nap = False
        self.jump(0, 450)  # jolts awake with a little hop

    # ---- input -------------------------------------------------------------
    def set_desk(self, on):
        self.desk, self.tap = on, None
        self.go("desk" if on else "air")  # turning it off: drops to the taskbar and carries on roaming

    def key(self, xfrac):
        """Desk mode: you pressed a key this far (0..1) across the keyboard."""
        if not self.desk:
            return
        if self.state in ("desk_sleep", "desk_daydream", "desk_blink"):
            self.go("desk")
        if self.state != "desk":
            return
        now = time.monotonic()
        if xfrac < 0.5:
            if now - self.mouse_at < 1.0:
                pair = ("3_5", "3_6")  # other paw is still on the mouse
            else:
                pair = ("1_1", "1_2") if xfrac < 0.25 else ("1_3", "1_4")
        else:
            pair = ("2_1", "2_2") if xfrac > 0.75 else ("2_3", "2_4")
        self.tap = (pair, now)

    def clicked(self):
        now = time.monotonic()
        self.clicks = [c for c in self.clicks if now - c < 2] + [now]
        if self.desk:
            if self.state != "held":
                self.go("desk" if self.state in ("desk_sleep", "desk_daydream") else "desk_blink")
            return
        if self.fleeing and self.state == "run":
            return
        if self.state in ("air", "held", "crouch", "land"):
            if len(self.clicks) >= 4:
                self.flee_after_landing = True  # too much fuss mid-hop: runs off once it's down
            return
        if self.state in ("sleep", "drowsy", "daydream"):  # startled
            self.wake()
        elif len(self.clicks) >= 4:  # too much fuss: run off
            self.run_off()
        else:
            r = random.random()
            if r < 0.35:
                self.jump(0, random.uniform(350, 500))  # happy hop
            elif r < 0.65:
                self.go("play")
            else:
                self.go("tilt")

    def run_off(self):
        self.clicks = []
        self.flee_after_landing = False
        self.facing = 1 if self.x < (self.area[0] + self.area[2]) / 2 else -1
        self.target = self.area[2] - self.w if self.facing > 0 else self.area[0] + self.w
        self.go("run", dur=30)
        self.fleeing = True

    def pat_start(self):
        if self.desk:
            if self.state != "desk_sleep":
                self.go("desk_pat")
        elif self.state not in ("sleep", "air", "held", "crouch") and not self.fleeing:  # sleeping: keeps sleeping
            self.go("pat_in")

    def pat_end(self):
        if self.state in ("pat_in", "pat"):
            self.go("idle")
        elif self.state == "desk_pat":
            self.go("desk")

    def pick_up(self):
        self.go("held", "desk_held" if self.desk else None)

    def drag_to(self, px, py, vx, vy):
        self.x, self.y = px, py + self.h * 0.45  # held by the scruff
        self.vx, self.vy = vx, vy

    def drop(self):
        self.vx = max(-900, min(900, self.vx))
        self.vy = max(-900, min(600, self.vy))
        self.go("desk" if self.desk else "air")  # a desk stays where you put it

    def nap(self):
        self.away_nap = False
        self.go("desk_sleep" if self.desk else "drowsy", dur=random.uniform(25, 70))

    def cursor_tempts(self, moved, px, py):
        """A cursor moving near the cat: it (almost always) goes after it."""
        return moved > 15 and abs(px - self.x) < 300 and abs(py - self.y) < 300 and random.random() < 0.5

    def step_desk(self, moved, away):
        s = self.state
        if s in ("held", "desk_pat"):
            return
        if s == "desk_sleep":
            if (self.away_nap and away < 1) or (not self.away_nap and self.t > self.dur):
                self.away_nap = False
                self.go("desk_blink")
            return
        if away >= SLEEP_AFTER:
            self.go("desk_sleep")
            self.away_nap = True
        elif away >= DAYDREAM_AFTER and s == "desk":
            self.go("desk_daydream")
        elif s == "desk_daydream" and away < 1:
            self.go("desk_blink")
        elif s == "desk_blink" and self.anim_done():
            self.go("desk")
        elif s == "desk":
            if moved > 2 or self.clicking:
                self.mouse_at = time.monotonic()  # frame() puts its paw on the mouse

    # ---- per-frame update ----------------------------------------------------
    def step(self, dt, pointer, away=0.0):
        """away: seconds since you last touched the keyboard or mouse."""
        self.t += dt
        self.anim_t += dt
        px, py = pointer
        moved = abs(px - self.pointer[0]) + abs(py - self.pointer[1])
        self.pointer = pointer
        left, top, right = self.area[0] + self.w / 2, self.area[1], self.area[2] - self.w / 2

        if self.desk:
            self.step_desk(moved, away)
            self.x = max(left, min(right, self.x))
            if self.state != "held":
                self.y = max(top + self.h, min(self.ground, self.y))
            return

        if away >= SLEEP_AFTER and self.state in CALM | {"daydream"}:
            self.chase_until = 0
            self.nap()
            self.away_nap = True
        elif away >= DAYDREAM_AFTER and self.state in CALM:
            self.chase_until = 0
            self.go("daydream")
        s = self.state

        if s == "idle":
            if self.cursor_tempts(moved, px, py):
                self.chase_until = time.monotonic() + random.uniform(6, 12)
                self.go("chase", "run")
            elif self.t > self.dur:
                self.pick_next()
        elif s in ("walk", "run"):
            if s == "walk" and self.cursor_tempts(moved, px, py):
                self.chase_until = time.monotonic() + random.uniform(6, 12)
                self.go("chase", "run")
                return
            speed = WALK if s == "walk" else RUN
            self.x += self.facing * speed * dt
            arrived = (self.target - self.x) * self.facing <= 0
            if arrived or self.x <= left or self.x >= right or self.t > self.dur or (s == "walk" and random.random() < 0.002):
                self.settle()
        elif s == "chase":
            dx = px - self.x
            if abs(dx) > 6:
                self.facing = 1 if dx > 0 else -1
            aim = dx - self.facing * self.paw_reach()  # the swatting paw, not its middle, goes to the cursor
            above, now = self.cursor_above(px, py, 260), time.monotonic()
            playing = self.anim in ("swipe", "tilt")  # got to it: stays put and only turns until it goes well away
            if above and abs(dx) > 60 and self.t > 0.6 and not playing:
                self.pounce(px, py)  # a little above and to the side: leap at it diagonally
            elif abs(dx) > 160:
                self.set_anim("run")
                self.x += self.facing * RUN * 1.1 * dt
            elif playing:
                if self.t > 0.6 and self.cursor_above(px, py, 160, low=0.5):
                    self.go("reach")
                else:
                    self.set_anim("swipe" if py > self.ground - self.h * 1.2 else "tilt")
            elif above and abs(dx) <= 60:  # just over its head: looks up, then up on its hind legs; stays put
                if self.t > 0.6:
                    self.go("reach")
                else:
                    self.set_anim("tilt")
            elif self.anim == "sneak" and abs(dx) <= 100 and now - self.lunged_at > 3:
                # crept up close enough: a quick, flat lunge (no crouch) that lands with its paw on it; once, then it plays
                self.vx, self.vy = aim / (2 * 180 / GRAVITY), -180
                self.lunged_at = now
                self.go("air")
            elif py < self.ground - self.h * 1.2:
                self.set_anim("tilt")  # too high to reach: just watches it
            elif abs(aim) > 20:
                self.set_anim("sneak")  # close now: creeps up on it (or into place after the cursor moved)
                self.x += (1 if aim > 0 else -1) * WALK * 1.2 * dt
            else:
                self.set_anim("swipe")
            if now > self.chase_until:
                self.go("idle")
        elif s == "crouch":
            if self.anim_done():
                self.vx, self.vy = self.jump_v
                self.go("air")
        elif s == "air":
            self.vy += GRAVITY * dt
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.x < left or self.x > right:
                self.vx = -self.vx * 0.3
            self.set_anim("rise" if self.vy < -150 else "apex" if self.vy < 250 else "fall")
            self.anim_t = 0  # pose follows speed, not time
            if self.y >= self.ground:
                self.y, self.vx, self.vy = self.ground, 0, 0
                self.go("land")
        elif s == "land":
            if self.anim_done():
                if self.pounced and self.cursor_above(px, py, 150):  # missed it: keeps trying for a bit
                    self.facing = 1 if px >= self.x else -1
                    self.go("reach")
                else:
                    self.settle()
                self.pounced = False
        elif s == "reach":
            if abs(px - self.x) > 6:
                self.facing = 1 if px > self.x else -1
            # stays up and only turns while the cursor hovers anywhere over it; a cursor well away: back to chasing
            if not self.cursor_above(px, py, 160, low=0.5):
                self.settle()
                if self.state == "chase" and abs(px - self.x) <= 160:
                    self.set_anim("swipe")  # cursor came down beside it: plays on where it is
        elif s == "pat_in":
            if self.anim_done():
                self.go("pat")
        elif s in ("held", "pat"):
            pass  # held: moved by drag_to; pat: lasts while the button is down
        elif s == "daydream":
            if away < 1:  # you're back: it notices
                self.go("look")
        elif s == "drowsy":
            if self.anim_done():
                self.go("sleep", dur=random.uniform(25, 70))
        elif s == "sleep":
            if self.away_nap and away < 1:
                self.wake()
            elif not self.away_nap and self.t > self.dur:
                self.go("stretch")
        elif s in ("look", "tilt", "stretch", "play"):
            if self.anim_done():
                self.go("idle")

        self.x = max(left, min(right, self.x))
        if self.state != "held":
            self.y = max(top + self.h, min(self.ground, self.y))


# ---- window ------------------------------------------------------------------

Z_GLYPH = ["#####", "...#.", "..#..", ".#...", "#####"]


def z_image(tk, cell):
    """A pixel-art Z with a dark outline, built in code so it has no soft edges to fringe."""
    n = len(Z_GLYPH) + 2
    img = tk.PhotoImage(width=n * cell, height=n * cell)
    on = {(r + 1, c + 1) for r, row in enumerate(Z_GLYPH) for c, ch in enumerate(row) if ch == "#"}
    edge = {(r + dr, c + dc) for r, c in on for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))} - on
    for color, cells in (("#3a2a1f", edge), ("#f4eee4", on)):
        for r, c in cells:
            img.put(color, to=(c * cell, r * cell, c * cell + cell, r * cell + cell))
    return img


def work_area(root):
    if WIN:
        import ctypes
        r = (ctypes.c_long * 4)()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, r, 0)  # SPI_GETWORKAREA: screen minus taskbar
        return tuple(r)
    # shortcut: guesses the Dock height off Windows; Windows is the target
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 70


def idle_seconds():
    """Seconds since the last key press or mouse move anywhere (Windows); None elsewhere."""
    if not WIN:
        return None
    import ctypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
    return ((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


def hwnd_of(root):
    import ctypes
    return ctypes.windll.user32.GetParent(root.winfo_id())


def make_quiet(root, on=True):
    """No taskbar button, and clicking the cat never steals focus from your app."""
    if not WIN:
        return
    import ctypes
    u = ctypes.windll.user32
    hwnd = hwnd_of(root)
    style = u.GetWindowLongW(hwnd, -20) | 0x80  # TOOLWINDOW
    u.SetWindowLongW(hwnd, -20, style | 0x08000000 if on else style & ~0x08000000)  # NOACTIVATE


def set_click_through(root, on):
    import ctypes
    u = ctypes.windll.user32
    hwnd = hwnd_of(root)
    style = u.GetWindowLongW(hwnd, -20) | 0x80000  # LAYERED
    u.SetWindowLongW(hwnd, -20, style | 0x20 if on else style & ~0x20)  # TRANSPARENT = clicks fall through


def listen_for_lock_hotkey(pressed):
    """Ctrl+Alt+L from anywhere. Returns False if another app already owns it."""
    import ctypes
    import threading
    from ctypes import wintypes
    ready, ok = threading.Event(), []

    def run():
        u = ctypes.windll.user32
        ok.append(bool(u.RegisterHotKey(None, 1, 0x1 | 0x2 | 0x4000, ord("L"))))  # ALT | CONTROL | NOREPEAT
        ready.set()
        if not ok[0]:
            return
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                pressed.append(1)  # picked up by the Tk loop; Tk must not be touched from this thread

    threading.Thread(target=run, daemon=True).start()
    ready.wait(2)
    return bool(ok and ok[0])


OEM = {"`": 0xC0, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, "\\": 0xDC, ";": 0xBA, "'": 0xDE,
       ",": 0xBC, ".": 0xBE, "/": 0xBF}  # US-layout punctuation keys -> virtual-key codes
KEY_LABELS = {**{v: k for k, v in OEM.items()},
              **{c: chr(c) for c in range(ord("A"), ord("Z") + 1)},
              **{c: chr(c) for c in range(ord("0"), ord("9") + 1)}}  # the letter that pops up


def key_positions():
    """Virtual-key code -> (how far across the keyboard 0..1, row 0..4) on a US layout."""
    oem = OEM
    pos = {}
    for row, (keys, indent) in enumerate(zip(["`1234567890-=", "QWERTYUIOP[]\\", "ASDFGHJKL;'", "ZXCVBNM,./"],
                                             [0, 1.5, 1.75, 2.25])):
        for i, ch in enumerate(keys):
            pos[oem.get(ch, ord(ch))] = ((indent + i + 0.5) / 15, row)
    pos.update({0x08: (0.95, 0), 0x1B: (0.03, 0), 0x09: (0.05, 1), 0x14: (0.06, 2), 0x0D: (0.93, 2),
                0xA0: (0.07, 3), 0xA1: (0.9, 3), 0x20: (0.5, 4), 0xA2: (0.04, 4), 0xA4: (0.17, 4),
                0xA5: (0.8, 4), 0xA3: (0.95, 4)})
    return pos


# Mac key codes -> the Windows virtual-key codes the rest of the code uses (US layout)
MAC_CHARS = {"a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12,
             "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23,
             "=": 24, "9": 25, "7": 26, "-": 27, "8": 28, "0": 29, "]": 30, "o": 31, "u": 32, "[": 33, "i": 34,
             "p": 35, "l": 37, "j": 38, "'": 39, "k": 40, ";": 41, "\\": 42, ",": 43, "/": 44, "n": 45, "m": 46,
             ".": 47, "`": 50}
MAC_TO_VK = {**{code: OEM.get(ch, ord(ch.upper())) for ch, code in MAC_CHARS.items()},
             36: 0x0D, 48: 0x09, 49: 0x20, 51: 0x08, 53: 0x1B, 56: 0xA0, 60: 0xA1, 59: 0xA2, 58: 0xA4, 61: 0xA5,
             55: 0xA4, 54: 0xA5, 57: 0x14, 123: 0x25, 124: 0x27, 125: 0x28, 126: 0x26}


class MacInput:
    """Desk mode on a Mac: key and mouse-button state, idle time and secure (password) input, from macOS.
    Reading keys needs Input Monitoring permission for the app running this (macOS asks once)."""

    def __init__(self):
        import ctypes
        from ctypes import c_bool, c_double, c_int32, c_uint16, c_uint32
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGEventSourceKeyState.argtypes, cg.CGEventSourceKeyState.restype = [c_int32, c_uint16], c_bool
        cg.CGEventSourceButtonState.argtypes, cg.CGEventSourceButtonState.restype = [c_int32, c_uint32], c_bool
        cg.CGEventSourceSecondsSinceLastEventType.argtypes = [c_int32, c_uint32]
        cg.CGEventSourceSecondsSinceLastEventType.restype = c_double
        cg.CGRequestListenEventAccess.restype = c_bool
        carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        carbon.IsSecureEventInputEnabled.restype = c_bool
        self.cg, self.carbon, self.down, self.asked = cg, carbon, {}, False

    def poll(self, _unused=None):
        if not self.asked:  # first use: macOS shows its Input Monitoring prompt if it hasn't been allowed
            self.asked = True
            self.cg.CGRequestListenEventAccess()
        pressed = []
        for code, vk in MAC_TO_VK.items():
            down = self.cg.CGEventSourceKeyState(1, code)  # 1 = the hardware's state
            if down and not self.down.get(code):
                pressed.append(vk)
            self.down[code] = down
        return pressed

    def buttons(self):
        return self.cg.CGEventSourceButtonState(1, 0), self.cg.CGEventSourceButtonState(1, 1)

    def idle(self):
        return self.cg.CGEventSourceSecondsSinceLastEventType(1, 0xFFFFFFFF)  # any input, keyboard included

    def secure(self):
        return self.carbon.IsSecureEventInputEnabled()  # on while a password box has the keyboard


def mac_input():
    try:
        return MacInput()
    except (OSError, AttributeError):
        return None


def poll_keys(was_down):
    """Desk mode, Windows: which keys went down since the last tick.
    Only the key code is used, to pick a paw and a spot on the cat's keyboard; nothing is kept or sent."""
    import ctypes
    get = ctypes.windll.user32.GetAsyncKeyState
    pressed = []
    for vk in range(8, 256):
        if vk in (0x10, 0x11, 0x12):  # generic Shift/Ctrl/Alt: the left/right versions are reported too
            continue
        st = get(vk)
        down = bool(st & 0x8000)
        if (down and not was_down[vk]) or (st & 1 and not down):  # st & 1 catches taps shorter than a tick
            pressed.append(vk)
        was_down[vk] = down
    return pressed


def mouse_buttons():
    """(left down, right down) right now (Windows)."""
    import ctypes
    get = ctypes.windll.user32.GetAsyncKeyState
    return bool(get(1) & 0x8000), bool(get(2) & 0x8000)


def password_field_check():
    """Returns a function: True when the box you're typing in is a password box (or Windows can't say).
    Uses UI Automation's IsPassword, which Windows, browsers and most apps report for password fields."""
    import ctypes
    from ctypes import POINTER, byref, c_int, c_long, c_ushort, c_void_p, c_longlong

    class GUID(ctypes.Structure):
        _fields_ = [("d1", ctypes.c_ulong), ("d2", ctypes.c_ushort), ("d3", ctypes.c_ushort), ("d4", ctypes.c_ubyte * 8)]

    class VARIANT(ctypes.Structure):  # 24 bytes: big enough on 32- and 64-bit Windows
        _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort), ("val", c_longlong), ("pad", c_longlong)]

    ole = ctypes.windll.ole32

    def guid(text):
        g = GUID()
        ole.CLSIDFromString(ctypes.c_wchar_p(text), byref(g))
        return g

    def method(obj, index, *argtypes):  # call slot `index` of a COM object's vtable
        vtbl = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(c_long, c_void_p, *argtypes)(vtbl[index])
        return lambda *args: fn(obj, *args)

    try:
        ole.CoInitializeEx(None, 2)  # apartment-threaded, on the Tk thread that will make the calls
        uia = c_void_p()
        hr = ole.CoCreateInstance(byref(guid("{FF48DBA4-60EF-4201-AA87-54103EEF594E}")), None, 1,  # CUIAutomation
                                  byref(guid("{30CBE57D-D9D0-452A-AB13-7AC5AC4825EE}")), byref(uia))  # IUIAutomation
        if hr != 0 or not uia:
            return lambda: True
        get_focused = method(uia, 8, POINTER(c_void_p))  # IUIAutomation::GetFocusedElement
    except Exception:
        return lambda: True

    def is_private():
        try:
            el = c_void_p()
            if get_focused(byref(el)) != 0 or not el:
                return True
            try:
                v = VARIANT()
                # IUIAutomationElement::GetCurrentPropertyValue(UIA_IsPasswordPropertyId)
                if method(el, 10, c_int, POINTER(VARIANT))(30019, byref(v)) != 0:
                    return True
                return v.vt == 11 and bool(v.val & 0xFFFF)  # VT_BOOL, VARIANT_TRUE
            finally:
                method(el, 2)()  # Release
        except Exception:
            return True  # can't tell: keep it hidden

    return is_private


COLOURS = ["#ff6b6b", "#ffa94d", "#ffe066", "#69db7c", "#38d9a9", "#4dabf7", "#9775fa", "#f783ac"]  # pop-up colours
PAW_PRINT = ["..##.##..", "..##.##..", "##.....##", "##.###.##", "..#####..", ".#######.", ".#######.", "..#####.."]


def letter_image(tk, rows, cell, fade=0, colour="#ffffff"):
    """A typed letter (or paw print) in colour, with a thin dark outline so it reads on any background.
    fade 0-3 drops a quarter more of its pixels each step (a pixel-art dissolve: Windows' see-through
    window can't do soft transparency)."""
    on = {(y + 1, x + 1) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == "#"}
    edge = {(y + dy, x + dx) for y, x in on for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))} - on
    img = tk.PhotoImage(width=(len(rows[0]) + 2) * cell, height=(len(rows) + 2) * cell)
    for color, cells in (("#2b2320", edge), (colour, on)):
        for y, x in cells:
            if (0, 2, 3, 1)[(y % 2) * 2 + x % 2] >= fade:  # 2x2 ordered-dither order
                img.put(color, to=(x * cell, y * cell, x * cell + cell, y * cell + cell))
    return img


CLIPS = ("SCUBA", "CLAP", "BOOM", "HELLO")  # typed in Desk mode: frames/gifs/<word> plays once in Shampu's place
MODIFIERS = {0x14, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}  # Caps Lock, Shift, Ctrl, Alt (left/right)


def last_letters(typed, vk):
    """The last five letters typed in a row: a letter adds on, Shift & co. are ignored, anything else starts over."""
    if vk in MODIFIERS:
        return typed
    label = KEY_LABELS.get(vk, "")
    return (typed + label)[-5:] if label.isalpha() else ""


def play_sound(path):
    """Play a .wav without waiting for it (Windows: winsound; Mac preview: afplay). Silent if neither works."""
    try:
        if WIN:
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        elif MAC:
            import subprocess
            subprocess.Popen(["afplay", path])
    except Exception:
        pass  # no sound is fine


def load_settings():
    try:
        with open(SETTINGS) as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {}
    return {"size": s.get("size") if s.get("size") in SIZES else "normal", "desk": bool(s.get("desk")),
            "keys_day": s.get("keys_day", ""), "keys_today": int(s.get("keys_today", 0) or 0)}


def save_settings(settings):
    try:
        with open(SETTINGS, "w") as f:
            json.dump(settings, f)
    except OSError:
        pass  # still works this session, just not remembered


def main():
    if WIN:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # crisp pixels instead of Windows' blurry upscale
        except Exception:
            pass
    import tkinter as tk

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    if WIN:
        root.attributes("-transparentcolor", KEY)
        bg = KEY
    else:
        # Mac (preview only): Tk 9 never clears old frames on a see-through window, leaving ghost cats,
        # so the cat sits on a small dark box here instead. Windows stays see-through.
        bg = "#1e1e24"
        try:
            root.tk.call("::tk::unsupported::MacWindowStyle", "style", root._w, "plain", "none")  # no title bar
        except tk.TclError:
            pass
    root.config(bg=bg)
    canvas = tk.Canvas(root, bg=bg, highlightthickness=0, bd=0)
    canvas.pack()
    sprite = canvas.create_image(0, 0, anchor="s")
    # desk mode: copies of the paw + mouse at the in-between positions while it slides, so the paw stays joined
    # to the arm (created first, so they sit underneath)
    trail = [canvas.create_image(0, 0, anchor="s", state="hidden") for _ in range(6)]
    mouse_item = canvas.create_image(0, 0, anchor="s", state="hidden")  # desk mode: the cat's mouse, slides with yours
    with open(os.path.join(FRAMES, "font.json")) as f:
        font = json.load(f)

    settings = load_settings()
    look = {}  # current size: images, cat size, window size, Z images

    def load_size(name):
        folder = os.path.join(FRAMES, name)
        images = {f[:-4]: tk.PhotoImage(file=os.path.join(folder, f)) for f in os.listdir(folder) if f.endswith(".png")}
        w = max(i.width() for i in images.values())
        h = max(i.height() for i in images.values())
        zpad = int(h * 0.9)  # empty (see-through) room above the cat for the Zs to float in
        cell = max(1, round(h / 40))
        with open(os.path.join(folder, "desk.json")) as f:
            desk = json.load(f)
        look.update(name=name, images=images, w=w, h=h, wh=h + zpad, keyboard=desk["keyboard"], mouse=desk["mouse"], mice=desk.get("mice", {}),
                    letters={}, letter_cell=max(1, round(h / 90)),
                    desk_size=(images["desk_0_0"].width(), images["desk_0_0"].height()),
                    z=[z_image(tk, cell), z_image(tk, cell + 1), z_image(tk, cell * 2)])
        canvas.config(width=w, height=h + zpad, scrollregion=(0, 0, w, h + zpad))
        canvas.coords(sprite, w // 2, h + zpad)
        # anything still showing a picture of the old size would point at a deleted image: reset it
        canvas.itemconfig(sprite, image="")
        canvas.itemconfig(mouse_item, image="", state="hidden")
        for item in trail:
            canvas.itemconfig(item, image="", state="hidden")
        for z in state["zs"]:
            canvas.delete(z["id"])
        state["zs"].clear()
        for p in state["popups"]:
            canvas.delete(p["id"])
        state["popups"].clear()
        state["img"] = state["pos"] = None

    state = {"last": time.monotonic(), "pos": None, "img": None, "top": 0, "locked": False,
             "zs": [], "next_z": 0.0, "mouse_at": time.monotonic(), "mouse": None, "lit": [], "popups": [],
             "pointer": None, "pv": (0.0, 0.0), "typed": "", "meowed": 0.0, "colour": 0, "meow_colour": 0,
             "errors": set()}
    load_size(settings["size"])
    root.update_idletasks()
    make_quiet(root)
    cat = Cat(work_area(root), look["w"], look["h"])
    if settings["desk"]:
        cat.y = cat.ground
        cat.set_desk(True)
    keys_down = [False] * 256
    key_pos = key_positions()
    mac = mac_input() if MAC else None
    if WIN:
        read_keys, read_buttons, is_private = poll_keys, mouse_buttons, password_field_check()
    elif mac:
        read_keys, read_buttons, is_private = mac.poll, mac.buttons, mac.secure
    else:
        read_keys = None  # typing along isn't available here
    if settings["desk"]:
        keys_down[:] = [False] * 256
        if read_keys:
            read_keys(keys_down)  # same as forget_old_presses(): don't replay keys typed before Shampu started

    def set_size(name):
        settings["size"] = name
        load_size(name)
        cat.w, cat.h = look["w"], look["h"]
        save_settings(settings)

    def toggle_desk():
        settings["desk"] = not settings["desk"]
        desk_var.set(settings["desk"])
        cat.set_desk(settings["desk"])
        if settings["desk"]:
            forget_old_presses()
        save_settings(settings)

    def forget_old_presses():
        """Windows remembers "pressed since you last asked" for every key, so the first look after Desk mode
        starts would replay keys typed while it was off (even into password boxes). Look once and ignore it."""
        keys_down[:] = [False] * 256
        if read_keys:
            read_keys(keys_down)

    # ---- mouse on the cat: click / press-and-hold pat / drag ----
    drag = {}

    def press(e):
        if canvas.itemcget(cover, "state") == "normal":  # a clip stands in for Shampu: nothing to pet or pick up
            return
        drag.update(start=(e.x_root, e.y_root), last=(e.x_root, e.y_root, time.monotonic()),
                    moving=False, patting=False, v=(0, 0))
        drag["timer"] = root.after(PAT_HOLD_MS, start_pat)

    def start_pat():
        if drag and not drag["moving"]:
            drag["patting"] = True
            cat.pat_start()

    def motion(e):
        if not drag:
            return
        sx, sy = drag["start"]
        if not drag["moving"] and not drag["patting"] and abs(e.x_root - sx) + abs(e.y_root - sy) > 5:
            drag["moving"] = True
            root.after_cancel(drag["timer"])
            cat.pick_up()
        if drag["moving"]:
            lx, ly, lt = drag["last"]
            now = time.monotonic()
            dt = max(now - lt, 1e-3)
            drag["v"] = ((e.x_root - lx) / dt, (e.y_root - ly) / dt)
            drag["last"] = (e.x_root, e.y_root, now)
            cat.drag_to(e.x_root, e.y_root, *drag["v"])

    def release(e):
        if drag:
            root.after_cancel(drag["timer"])
            if drag["moving"]:
                cat.drop()
            elif drag["patting"]:
                cat.pat_end()
            else:
                cat.clicked()
        drag.clear()

    # ---- lock: clicks pass through until unlocked ----
    hotkey_presses = []
    if WIN:
        listen_for_lock_hotkey(hotkey_presses)

    def toggle_lock():
        state["locked"] = not state["locked"]
        set_click_through(root, state["locked"])

    recent_keys = []  # press times in the last minute, for keys per minute
    counter = {"saved": time.monotonic()}

    def count_keys(n, now):
        today = time.strftime("%Y-%m-%d")
        if settings["keys_day"] != today:  # new day: start again from 0
            settings["keys_day"], settings["keys_today"] = today, 0
        settings["keys_today"] += n
        recent_keys[:] = [t for t in recent_keys if now - t < 60] + [now] * n
        if now - counter["saved"] > 30:  # remembered across restarts, written at most every 30 s
            counter["saved"] = now
            save_settings(settings)

    def counter_label():
        recent = sum(1 for t in recent_keys if time.monotonic() - t < 60)
        today = settings["keys_today"] if settings["keys_day"] == time.strftime("%Y-%m-%d") else 0
        return f"Today: {today:,} keys  \u00b7  {recent} per minute"

    def quit_cat():
        state["quit"] = True
        save_settings(settings)
        root.destroy()

    size_var = tk.StringVar(value=settings["size"])
    desk_var = tk.BooleanVar(value=settings["desk"])

    def build_menu():
        """Rebuilt each time it opens, so the Desk-mode-only key count appears only in Desk mode."""
        menu.delete(0, "end")
        for name in SIZES:
            menu.add_radiobutton(label=f"{name.title()} size", variable=size_var, value=name,
                                 command=lambda: set_size(size_var.get()))
        menu.add_separator()
        menu.add_checkbutton(label="Desk mode (types along with you)", variable=desk_var,
                             command=lambda: settings["desk"] != desk_var.get() and toggle_desk())
        menu.add_command(label="Take a nap", command=cat.nap)
        if read_keys and cat.desk:
            menu.add_separator()
            menu.add_command(label=counter_label(), state="disabled")  # keys are only watched in Desk mode
        menu.add_separator()
        menu.add_command(label="Goodbye, Shampu", command=quit_cat)

    menu = tk.Menu(root, tearoff=0, postcommand=build_menu)
    build_menu()

    def show_menu(e):
        size_var.set(settings["size"])
        desk_var.set(settings["desk"])
        if not WIN:
            menu.tk_popup(e.x_root, e.y_root)
            return
        import ctypes
        u = ctypes.windll.user32
        hwnd = hwnd_of(root)
        previous = u.GetForegroundWindow()
        # Windows only closes a menu on a click elsewhere if the menu's window is in front, so let the
        # cat's window come forward just while the menu is open
        make_quiet(root, False)
        u.SetForegroundWindow(hwnd)
        try:
            menu.tk_popup(e.x_root, e.y_root)  # on Windows this returns once the menu has closed
        finally:
            if not state.get("quit"):  # Goodbye was picked: the window is already gone
                menu.grab_release()
                make_quiet(root, True)
                if previous and u.GetForegroundWindow() == hwnd:
                    u.SetForegroundWindow(previous)  # hand the keyboard back to the app you were using

    canvas.bind("<ButtonPress-1>", press)
    canvas.bind("<B1-Motion>", motion)
    canvas.bind("<ButtonRelease-1>", release)
    canvas.bind("<Button-3>", show_menu)
    if MAC:  # right-click is Button-2 on older Tk, Button-3 on Tk 9; and Control-click
        canvas.bind("<Button-2>", show_menu)
        canvas.bind("<Control-ButtonPress-1>", show_menu)  # more specific than the plain click, so it wins

    def update_zs(now, dt):
        w, wh, h = look["w"], look["wh"], look["h"]
        asleep = cat.state in ("sleep", "desk_sleep")
        if asleep and now >= state["next_z"]:
            state["next_z"] = now + 1.3
            if cat.desk:  # sits facing you: Zs rise beside its head
                dw, dh = look["desk_size"]
                x, y, drift = w / 2 + dw * 0.3, wh - dh * 0.8, 1
            else:  # lying down: Zs rise from the head end
                x, y, drift = w / 2 + cat.facing * w * 0.28, wh - h * 0.6, cat.facing
            state["zs"].append({"x": x, "y": y, "drift": drift, "age": 0.0, "id": canvas.create_image(0, 0, anchor="c")})
        for z in list(state["zs"]):
            z["age"] += dt
            if not asleep or z["age"] > 2.6:
                canvas.delete(z["id"])
                state["zs"].remove(z)
                continue
            a = z["age"]
            canvas.itemconfig(z["id"], image=look["z"][min(2, int(a / 0.9))])  # grows as it rises
            f = a / 2.6
            # curves out a little toward the head's side, then floats back toward the middle as it rises
            x = z["x"] + z["drift"] * w * 0.14 * math.sin(math.pi * f) + (w / 2 - z["x"]) * f
            x += math.sin(a * 9) * w * 0.03  # wiggles side to side as it goes
            half = look["z"][2].width() / 2  # biggest Z: never cut off at the window's edge
            canvas.coords(z["id"], max(half, min(w - half, x)), z["y"] * (1 - a * 0.29))

    def desk_origin():
        dw, dh = look["desk_size"]
        return look["w"] // 2 - dw // 2, look["wh"] - dh  # where a desk frame's top-left sits on the canvas

    def pop_up(label, rows, colour, cx, cy, now):
        """A typed letter (or, in a password box, a paw print) comes up out of the keyboard, floats up
        drifting outward and dissolves away by halfway up the window."""
        letters, key = look["letters"], (label, colour)
        if key not in letters:
            letters[key] = [letter_image(tk, rows, look["letter_cell"], fade, colour) for fade in range(4)]
        img = letters[key][0]
        half = img.width() / 2
        x = max(half, min(look["w"] - half, cx))
        item = canvas.create_image(round(x), round(cy), image=img, anchor="c")
        side = 1 if x >= look["w"] / 2 else -1  # left keys drift left, right keys right: no pile-ups
        state["popups"].append({"id": item, "x": x, "y": cy, "born": now, "half": half, "label": key,
                                "drift": side * random.uniform(0.1, 0.25) * look["w"], "end": look["wh"] / 2,
                                "life": POPUP_LIFE})
        while len(state["popups"]) > 12:  # very fast typing: oldest goes first
            canvas.delete(state["popups"].pop(0)["id"])

    def next_colour():
        state["colour"] = (state["colour"] + 1) % len(COLOURS)
        return COLOURS[state["colour"]]

    def paw_print(xf, now):
        """Password box: a colourful paw print on the side of the paw that tapped, never the key itself."""
        kx0, ky0, kx1, ky1 = look["keyboard"]
        ox, oy = desk_origin()
        x = ox + kx0 + (0.25 if xf < 0.5 else 0.75) * (kx1 - kx0) + random.uniform(-0.1, 0.1) * (kx1 - kx0)
        pop_up("paw", PAW_PRINT, next_colour(), x, oy + ky0, now)

    def meow(now):
        """You typed "meow": Shampu meows back, blinks, and "MEOW" floats up over its head."""
        if now - state["meowed"] < 1.0:
            return
        state["meowed"] = now
        play_sound(os.path.join(FRAMES, "meow.wav"))
        if cat.state == "desk":  # not while you're holding it
            cat.go("desk_blink")
        dw, dh = look["desk_size"]
        float_word("MEOW", look["wh"] - dh - 6, now)

    def float_word(text, y, now):
        """A word floats up over Shampu's head, each letter its own colour; the colours move along each time."""
        state["meow_colour"] = (state["meow_colour"] + 1) % len(COLOURS)
        letters = look["letters"]
        imgs = []
        for i, ch in enumerate(text):
            key = (ch, COLOURS[(state["meow_colour"] + i) % len(COLOURS)])
            if key not in letters:
                letters[key] = [letter_image(tk, font[ch], look["letter_cell"], fade, key[1]) for fade in range(4)]
            imgs.append((key, letters[key][0]))
        x = look["w"] / 2 - sum(img.width() - 1 for _, img in imgs) / 2  # centred, letters touching
        for key, img in imgs:
            x += (img.width() - 1) / 2
            item = canvas.create_image(round(x), round(y), image=img, anchor="c")
            state["popups"].append({"id": item, "x": x, "y": y, "born": now, "half": img.width() / 2,
                                    "label": key, "drift": 0, "end": y - look["h"] * 0.4, "life": 1.6})
            x += (img.width() - 1) / 2

    # A clip plays inside Shampu's own window: no second window that could take the keyboard from your app
    # (and the Mac preview never drew one). A cover in the see-through colour hides Shampu and its desk meanwhile.
    cover = canvas.create_rectangle(0, 0, 0, 0, fill=bg, width=0, state="hidden")
    clip_item = canvas.create_image(0, 0, anchor="s", state="hidden")
    clips, clip = {}, {"job": None, "shift": (0, 0)}  # clip frames load the first time their word is typed

    def stop_clip():
        if clip["job"]:
            root.after_cancel(clip["job"])
            clip["job"] = None
        canvas.itemconfig(cover, state="hidden")
        canvas.itemconfig(clip_item, state="hidden", image="")
        canvas.config(width=look["w"], height=look["wh"], scrollregion=(0, 0, look["w"], look["wh"]))
        clip["shift"] = (0, 0)  # Shampu's window goes back to its size and spot next tick

    def play_clip(word):
        """You typed a clip word: its GIF plays once, standing in for Shampu, then Shampu is back."""
        if word not in clips:
            folder = os.path.join(FRAMES, "gifs", word.lower())
            with open(os.path.join(folder, "play.json")) as f:
                play = json.load(f)
            frames = {i: tk.PhotoImage(file=os.path.join(folder, f"{i}.png")) for i, _ in play}
            clips[word] = [(frames[i], ms) for i, ms in play]
        stop_clip()
        play, size = clips[word], look["name"]
        cw, ch = play[0][0].width(), play[0][0].height()
        w, wh = look["w"], look["wh"]
        x0, x1 = min(0, w // 2 - cw // 2), max(w, w // 2 - cw // 2 + cw)
        y0 = min(0, wh - ch)
        # the window grows to fit the clip; the view shifts so everything already drawn keeps its place
        canvas.config(width=x1 - x0, height=wh - y0, scrollregion=(x0, y0, x1, wh))
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)
        clip["shift"] = (x0, y0)
        canvas.coords(cover, x0, y0, x1, wh)
        canvas.itemconfig(cover, state="normal")
        canvas.coords(clip_item, w // 2, wh)  # stands where Shampu sat
        canvas.itemconfig(clip_item, state="normal")

        def show(i):  # plays once through, then goes and Shampu is back
            if i >= len(play) or not cat.desk or look["name"] != size:
                stop_clip()
                return
            canvas.tag_raise(cover)  # over anything drawn since (letters, lit keys)
            canvas.tag_raise(clip_item)
            canvas.itemconfig(clip_item, image=play[i][0])
            clip["job"] = root.after(play[i][1], show, i + 1)
        show(0)

    def light_key(vk, now):
        """Light up the matching key on the cat's little keyboard for a moment."""
        xf, row = key_pos.get(vk, (0.92, 4))  # keys off the main block (arrows etc.): bottom right
        kx0, ky0, kx1, ky1 = look["keyboard"]
        ox, oy = desk_origin()
        kw, rh = (kx1 - kx0) / 15, (ky1 - ky0) / 5
        half = kw * (2.5 if vk == 0x20 else 0.5)
        cx, top = ox + kx0 + xf * (kx1 - kx0), oy + ky0 + row * rh
        colour = next_colour()  # the key lights up in the same colour as its letter
        rect = canvas.create_rectangle(round(cx - half), round(top), round(cx + half) - 1, round(top + rh) - 1,
                                       fill=colour, width=0)
        state["lit"].append((rect, now + 0.15))
        label = KEY_LABELS.get(vk)
        if label:
            pop_up(label, font[label], colour, cx, top + rh / 2, now)  # out of the key itself
        return xf

    def update_desk(now, dt):
        for rect, until in list(state["lit"]):
            if now > until or not cat.desk:
                canvas.delete(rect)
                state["lit"].remove((rect, until))
        for p in list(state["popups"]):
            age = now - p["born"]
            if age > p["life"] or not cat.desk:
                canvas.delete(p["id"])
                state["popups"].remove(p)
            else:
                f = age / p["life"]
                x = max(p["half"], min(look["w"] - p["half"], p["x"] + p["drift"] * f))  # stays fully visible
                y = p["y"] + (p["end"] - p["y"]) * f  # letters: gone by halfway up the window
                fade = 0 if f < 0.5 else min(3, int((f - 0.5) * 8))  # dissolves over the second half
                canvas.itemconfig(p["id"], image=look["letters"][p["label"]][fade])
                canvas.coords(p["id"], round(x), round(y))
        # how your mouse is moving, smoothed: the cat's mouse leans the same way
        ptr = root.winfo_pointerxy()
        last = state["pointer"] or ptr
        state["pointer"] = ptr
        vx, vy = state["pv"]
        k = min(1.0, dt * 10)
        state["pv"] = (vx + ((ptr[0] - last[0]) / max(dt, 1e-3) - vx) * k, vy + ((ptr[1] - last[1]) / max(dt, 1e-3) - vy) * k)
        if cat.desk and read_keys:
            cat.clicking = any(read_buttons())  # paw presses the mouse while you hold a button
            pressed = read_keys(keys_down)
            if pressed:
                count_keys(len(pressed), now)
            # in a password box nothing on screen may show which key it was: no pop-ups, no lit keys
            private = bool(pressed) and is_private()
            for vk in pressed:
                if private or not cat.state.startswith("desk"):
                    xf = key_pos.get(vk, (0.92, 4))[0]
                    cat.key(xf)  # paws still tap left or right
                    if private and vk not in MODIFIERS and cat.state.startswith("desk"):
                        paw_print(xf, now)  # a paw print on that side instead of the letter
                else:
                    cat.key(light_key(vk, now))
                if not private:  # the last five letters only, in memory, to spot "meow" and the clip words
                    typed = state["typed"] = last_letters(state["typed"], vk)
                    if typed.endswith("MEOW"):
                        state["typed"] = ""
                        meow(now)
                    for word in CLIPS:
                        if typed.endswith(word):
                            state["typed"] = ""
                            play_clip(word)
        frame = cat.frame()
        if frame + "_m" not in look["images"]:  # only paw-on-mouse frames have a sliding mouse piece
            canvas.itemconfig(mouse_item, state="hidden")
            for item in trail:
                canvas.itemconfig(item, state="hidden")
            return
        reach = max(1, round(look["desk_size"][0] * 0.03))
        dx = round(max(-1.0, min(1.0, state["pv"][0] / 900)) * reach)
        dy = round(max(-1.0, min(1.0, state["pv"][1] / 900)) * reach)
        piece = look["images"][frame + "_m"]
        canvas.itemconfig(mouse_item, image=piece, state="normal")  # mouse + paw together
        canvas.coords(mouse_item, look["w"] // 2 + dx, look["wh"] + dy)
        # the arm comes from the upper left: a gap only opens when the paw slides right or down
        steps = max(abs(dx), abs(dy)) if dx > 0 or dy > 0 else 0
        paw = look["images"].get(frame + "_p")
        for i, item in enumerate(trail):  # the paw alone at the in-between positions: joins it to the arm, no ghost mouse
            if paw and i < steps:
                canvas.itemconfig(item, image=paw, state="normal")
                canvas.coords(item, look["w"] // 2 + round(dx * i / steps), look["wh"] + round(dy * i / steps))
            else:
                canvas.itemconfig(item, state="hidden")

    def away_now(now):
        secs = idle_seconds() if WIN else (mac.idle() if mac else None)
        if secs is not None:
            return secs
        p = root.winfo_pointerxy()  # off Windows: pointer movement only
        if p != state["mouse"]:
            state["mouse"], state["mouse_at"] = p, now
        return now - state["mouse_at"]

    def tick():
        if state.get("quit"):
            return
        try:
            update(time.monotonic())
        except Exception:  # never freeze over one bad update: note it and carry on (so Goodbye still works)
            import traceback
            error = traceback.format_exc()
            if error not in state["errors"]:  # each different error once, not 30 times a second
                state["errors"].add(error)
                try:
                    with open(ERROR_LOG, "a") as f:
                        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + error + "\n")
                except OSError:
                    pass
        if state.get("quit"):  # Goodbye was chosen during this update: the window is gone
            return
        resting = cat.state in ("sleep", "desk_sleep", "daydream", "desk_daydream")
        root.after(SLEEP_TICK_MS if resting else TICK_MS, tick)

    def update(now):
        dt = min(now - state["last"], 0.1)
        state["last"] = now
        while hotkey_presses:
            hotkey_presses.pop()
            toggle_lock()
        if now - state["top"] > 3:  # taskbar and other windows can push it down; climb back on top
            state["top"] = now
            root.attributes("-topmost", True)
            cat.area = work_area(root)  # taskbar may have moved or auto-hidden
        cat.step(dt, root.winfo_pointerxy(), away_now(now))
        img = cat.frame()
        if img != state["img"]:
            canvas.itemconfig(sprite, image=look["images"][img])
            state["img"] = img
        update_desk(now, dt)
        update_zs(now, dt)
        pos = (round(cat.x - look["w"] / 2), round(cat.y - look["wh"] + cat.sink))
        pos = (pos[0] + clip["shift"][0], pos[1] + clip["shift"][1])  # a playing clip widens the window
        if pos != state["pos"]:
            root.geometry(f"+{pos[0]}+{pos[1]}")
            state["pos"] = pos

    tick()
    root.mainloop()


def self_check():
    """Simulate cat life without a window: stays on screen, every behaviour shows up, away/back and pats work."""
    for size in SIZES:
        names = {f[:-4] for f in os.listdir(os.path.join(FRAMES, size)) if f.endswith(".png")}
        gazes = [f"{r}_{c}" for r in range(3) for c in range(3)]
        need = {f"desk_{kind}_{g}{m}" for kind in ("look", "mouse_look", "click_look") for g in gazes for m in ("", "_m")
                if not (kind == "look" and m)}  # every gaze, at rest / paw on the mouse / clicking (+ sliding pieces)
        assert need <= names, sorted(need - names)
        assert {"desk_3_5_m", "desk_3_6_m"} <= names  # typing with the other paw on the mouse
        assert os.path.exists(os.path.join(FRAMES, size, "desk.json"))
    assert {ANIMS[a][0] + "_" + str(f) for a in ANIMS for f in ANIMS[a][1]} <= names, "an animation names a missing frame"
    area, w, h = (0, 0, 1920, 1040), 82, 80
    random.seed(1)
    clock = [1000.0]
    time.monotonic = lambda: clock[0]
    cat = Cat(area, w, h)
    seen, pointer = set(), (500, 500)

    def run(seconds, away_from=None, clicks=True):
        for i in range(int(seconds / 0.033)):
            clock[0] += 0.033
            nonlocal pointer
            if i % 300 == 0:
                pointer = (random.randint(0, 1920), random.randint(700, 1040))
            if clicks and i % 4000 == 0:
                cat.clicked()
            if clicks and i % 9000 == 0:
                cat.pick_up(); cat.drag_to(900, 300, 400, -200); cat.drop()
            away = 0.0 if away_from is None else away_from + i * 0.033
            cat.step(0.033, pointer, away)
            seen.add(cat.state)
            assert cat.frame() in names, cat.frame()
            assert w / 2 <= cat.x <= area[2] - w / 2 and h <= cat.y <= area[3], (cat.state, cat.x, cat.y)

    run(3600)  # an hour while you work: it never falls asleep on its own
    assert "sleep" not in seen and "daydream" not in seen
    run(DAYDREAM_AFTER + 20, away_from=0, clicks=False)  # you step away...
    assert cat.state == "daydream", cat.state
    run(SLEEP_AFTER, away_from=DAYDREAM_AFTER + 20, clicks=False)  # ...for a while
    assert cat.state == "sleep" and cat.away_nap, cat.state
    run(1, clicks=False)  # you're back
    assert cat.state != "sleep", cat.state
    run(5, clicks=False)
    cat.go("idle"); cat.pat_start(); assert cat.state == "pat_in"
    run(1, clicks=False); assert cat.state == "pat" and cat.frame().startswith("pet_"), cat.frame()
    run(3, clicks=False); assert cat.state == "pat"  # stays content while you hold
    cat.pat_end(); assert cat.state == "idle"
    cat.nap(); run(5, clicks=False); assert cat.state == "sleep"  # a nap you asked for isn't broken by your typing
    # desk mode: types along, mouses along, dozes when you leave, stays where you put it
    cat.go("idle"); run(3, clicks=False)
    cat.set_desk(True); run(1, clicks=False)
    assert cat.state == "desk" and cat.frame().startswith("desk_"), cat.frame()
    clock[0] += 2; cat.step(0.033, pointer, 0)  # mouse still for a bit: both paws back on the keyboard
    cat.key(0.1); clock[0] += 0.03; assert cat.frame() == "desk_1_1", cat.frame()  # far-left key: paw lifts
    clock[0] += 0.07; assert cat.frame() == "desk_1_2", cat.frame()  # ...and presses
    cat.key(0.6); clock[0] += 0.1; assert cat.frame() == "desk_2_4", cat.frame()  # right of middle: other paw
    clock[0] += 0.5
    cat.clicking = True; cat.step(0.033, pointer, 0)
    assert cat.frame().startswith("desk_click_look_"), cat.frame()  # holding a click: paw presses, head follows
    cat.clicking = False; cat.step(0.033, pointer, 0)
    assert cat.frame().startswith("desk_mouse_look_"), cat.frame()  # ...then the paw rests on the mouse
    cat.key(0.2); clock[0] += 0.1; assert cat.frame() == "desk_3_6", cat.frame()  # left paw types, right holds mouse
    clock[0] += 2; cat.step(0.033, pointer, 0)
    cat.go("desk")
    cat.step(0.033, (cat.x - 400, cat.y - 600), 0)
    assert cat.frame() == "desk_mouse_look_0_0", cat.frame()  # moving the mouse up-left: paw on mouse, looks up-left
    clock[0] += 1; cat.step(0.033, cat.pointer, 0)
    assert cat.frame() == "desk_look_0_0", cat.frame()  # mouse still: paws back, still looking at the cursor
    cat.step(0.033, (cat.x + 5, cat.y - cat.h * 0.7), 0); clock[0] += 1
    assert cat.frame() == "desk_look_1_1", cat.frame()  # cursor on its face: looks straight at you
    cat.key(0.7); clock[0] += 0.1; assert cat.frame().startswith("desk_2_"), cat.frame()  # typing wins over looking
    clock[0] += 1; cat.step(0.033, (cat.x + 400, cat.y - cat.h * 0.7), 0); clock[0] += 1
    assert cat.frame() == "desk_look_1_2", cat.frame()  # paused: looks right toward the cursor
    x0, y0 = cat.x, cat.y
    run(DAYDREAM_AFTER + 5, away_from=0, clicks=False); assert cat.state == "desk_daydream", cat.state
    run(SLEEP_AFTER, away_from=DAYDREAM_AFTER + 5, clicks=False); assert cat.state == "desk_sleep", cat.state
    assert (cat.x, cat.y) == (x0, y0)  # never wanders off its desk
    run(1, clicks=False); assert cat.state in ("desk", "desk_blink"), cat.state
    cat.pat_start(); assert cat.state == "desk_pat"; cat.pat_end(); assert cat.state == "desk"
    cat.pick_up(); cat.drag_to(700, 500, 0, 0); cat.drop(); run(1, clicks=False)
    assert cat.state == "desk" and (cat.x, cat.y) == (700, 500 + h * 0.45), (cat.state, cat.x, cat.y)
    cat.set_desk(False); run(3, clicks=False); assert cat.y == area[3] and not cat.desk  # drops back to the taskbar
    # too many clicks: it runs off, and more clicks don't stop it until it gets there
    cat.go("idle"); cat.x = 300; cat.clicks = []
    for _ in range(4):
        clock[0] += 0.1
        cat.clicked()
        cat.step(0.033, cat.pointer, 0)
    run(2, clicks=False)  # if the first click made it hop, it runs off once it lands
    assert cat.state == "run" and cat.fleeing, cat.state
    for _ in range(6):
        clock[0] += 0.1
        cat.clicked(); cat.pat_start(); cat.step(0.033, cat.pointer, 0)
        assert cat.state == "run" or not cat.fleeing, cat.state  # never stopped by clicks
    run(15, clicks=False); assert not cat.fleeing  # got there, calmed down
    # chasing, cursor on the ground ahead: runs, sneaks the last bit, then lunges onto it
    cat.go("chase", "run"); cat.chase_until = clock[0] + 20; cat.t = 1; cat.x = 700; cat.y = area[3]
    anims = []
    for _ in range(300):
        clock[0] += 0.033
        cat.step(0.033, (900, area[3] - 10), 0)
        anims.append(cat.anim)
        if cat.state == "air":
            break
    assert "sneak" in anims and cat.state == "air" and cat.vx > 0 and 800 < cat.x < 900, (cat.state, cat.x, set(anims))
    for _ in range(60):  # lands, then swats with its paw (not its middle) at the cursor
        clock[0] += 0.033
        cat.step(0.033, (900, area[3] - 10), 0)
    assert cat.state == "chase" and cat.anim == "swipe" and abs(900 - cat.x - cat.paw_reach()) < 20, (cat.state, cat.anim, cat.x, cat.paw_reach())
    cat.chase_until = clock[0] + 20
    for _ in range(90):  # keeps playing: no second lunge
        clock[0] += 0.033
        cat.step(0.033, (900, area[3] - 10), 0)
        assert cat.state == "chase" and cat.anim == "swipe", (cat.state, cat.anim)
    x0 = cat.x
    for i in range(400):  # cursor wandering low beside it, then over its head, then low again: only turns, never moves
        clock[0] += 0.033
        h = 0.05 if i < 100 or i >= 300 else 0.75 if i < 200 else 0.6
        cat.step(0.033, (x0 + (i % 40) * 5 - 100, area[3] - cat.h * h), 0)
        assert abs(cat.x - x0) < 1 and (i < 130 or i >= 300 or cat.state == "reach"), (i, cat.state, cat.x, x0)
    cat.step(0.033, (x0 + 400, area[3] - 10), 0)  # cursor goes well away: back to chasing it
    assert cat.state == "chase" and cat.anim == "run", (cat.state, cat.anim)
    # chasing, cursor up and to the right: it leaps diagonally at it, then reaches up while it's still there
    cat.go("chase", "run"); cat.chase_until = clock[0] + 20; cat.t = 1; cat.x = 900; cat.y = area[3]
    target = (1050, area[3] - 180)
    cat.step(0.033, target, 0)
    assert cat.state == "crouch" and cat.pounced and cat.jump_v[0] > 0, (cat.state, cat.jump_v)
    peak_x, top = None, area[3]
    for _ in range(200):
        clock[0] += 0.033
        cat.step(0.033, target, 0)
        if cat.state == "air" and cat.y < top:
            top, peak_x = cat.y, cat.x
        if cat.state == "reach":
            break
    assert abs(peak_x - target[0]) < 40 and area[3] - top > 150, (peak_x, top)  # arc tops out near the cursor
    assert cat.state == "reach", cat.state
    for _ in range(int(2.5 / 0.033)):  # cursor stays put above it
        clock[0] += 0.033
        cat.step(0.033, target, 0)
    assert cat.state == "reach", cat.state  # ...keeps reaching for it while it stays there
    # a cursor moving near it: it goes after it
    cat.go("idle"); cat.pointer = (cat.x, cat.y)
    for _ in range(10):
        cat.step(0.033, (cat.pointer[0] + 40, cat.y - 20), 0)
    assert cat.state in ("chase", "crouch", "air", "land"), cat.state
    # typing "meow" (any case, Shift in between is fine; a space or digit breaks it)
    typed = ""
    for vk in [0xA0, ord("M"), ord("E"), ord("O"), ord("W")]:
        typed = last_letters(typed, vk)
    assert typed == "MEOW", typed
    for word in CLIPS:  # each clip word plays its GIF: every frame and its timing are there
        typed = ""
        for ch in "X" + word:
            typed = last_letters(typed, ord(ch))
        assert typed.endswith(word), typed
        folder = os.path.join(FRAMES, "gifs", word.lower())
        with open(os.path.join(folder, "play.json")) as f:
            assert all(os.path.exists(os.path.join(folder, f"{i}.png")) for i, _ in json.load(f))
    typed = ""
    for vk in [ord("M"), ord("E"), 0x20, ord("O"), ord("W")]:
        typed = last_letters(typed, vk)
    assert typed != "MEOW", typed
    assert os.path.exists(os.path.join(FRAMES, "meow.wav"))
    missing = {"idle", "walk", "run", "look", "tilt", "drowsy", "sleep", "stretch", "play", "chase",
               "crouch", "air", "land", "daydream", "pat_in", "pat", "desk", "desk_daydream", "desk_sleep"} - seen
    assert not missing, missing
    print("ok: states seen", sorted(seen))


if __name__ == "__main__":
    self_check() if "--check" in sys.argv else main()
