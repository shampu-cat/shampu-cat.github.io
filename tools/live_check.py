"""Run the real Shampu window for a few seconds with fake keyboard/mouse input and check nothing goes wrong.
usage: python tools/live_check.py        (Windows or Mac; opens Shampu briefly, plays the meow once)
Types with Shift, types "meow", "scuba" then "boom", types in a pretend password box, changes size while letters are floating,
turns Desk mode off and on, takes a nap and says Goodbye from the right-click menu.
Passes if no error was logged and the window closed by itself. Your saved settings are not touched."""
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cat_pet as c  # noqa: E402
import tkinter  # noqa: E402

log = os.path.join(tempfile.mkdtemp(), "errors.log")
c.ERROR_LOG = log
c.load_settings = lambda: {"size": "normal", "desk": True, "keys_day": "", "keys_today": 0}
c.save_settings = lambda settings: None
sounds = []
c.play_sound = lambda path: sounds.append(path)

M, E, O, W, SHIFT = ord("M"), ord("E"), ord("O"), ord("W"), 0xA0
script = [[], [SHIFT], [M], [E], [O], [W], [ord("H")], [ord("I")], [0x20], [ord("Q"), ord("P")]] + [[]] * 5
script += [[ord(ch)] for ch in "SCUBA"] + [[]] * 3 + [[ord(ch)] for ch in "BOOM"]  # a second clip replaces the first
secret = [[ord("S")], [ord("E")], [ord("C")]]  # typed while "a password box has the keyboard"
state = {"private": False}


def keys(_was_down=None):
    if script:
        return script.pop(0)
    if secret:
        state["private"] = True
        return secret.pop(0)
    state["private"] = False
    return [ord("A")]  # keep typing, so letters are floating when the size changes


class FakeMac:
    poll = staticmethod(keys)

    def buttons(self):
        return False, False

    def idle(self):
        return 0.0

    def secure(self):
        return state["private"]


c.mac_input = lambda: FakeMac()
c.poll_keys = keys
c.mouse_buttons = lambda: (False, False)
c.password_field_check = lambda: (lambda: state["private"])

steps = []


def pick(root, label):
    menu = [w for w in root.winfo_children() if w.winfo_class() == "Menu"][0]
    for i in range(menu.index("end") + 1):
        if menu.type(i) != "separator" and menu.entrycget(i, "label").startswith(label):
            steps.append(label)
            menu.invoke(i)
            return
    raise AssertionError(f"no menu item {label!r}")


clips, ends, windows = [], [], []  # clips started / finished (Shampu's window grows, then is put back); windows made
real_canvas_config = tkinter.Canvas.config


def canvas_config(self, cnf=None, **kw):
    region = kw.get("scrollregion")
    if region and region[0] < 0:
        clips.append(region)
    elif region and clips:
        ends.append(region)
    return real_canvas_config(self, cnf, **kw)


tkinter.Canvas.config = canvas_config
real_toplevel = tkinter.Toplevel.__init__
tkinter.Toplevel.__init__ = lambda self, *a, **k: (windows.append(1), real_toplevel(self, *a, **k))[1]
real_mainloop = tkinter.Tk.mainloop


def mainloop(root, n=0):
    # after the typing (slow CI machines tick slower, so leave room)
    for ms, label in [(2500, "Big size"), (3000, "Desk mode"), (3500, "Desk mode"), (4000, "Take a nap"),
                      (4500, "Normal size"), (5000, "Goodbye")]:
        root.after(ms, lambda label=label: pick(root, label))
    real_mainloop(root, n)


tkinter.Tk.mainloop = mainloop
threading.Timer(15, lambda: (print("FAIL: Shampu did not close", flush=True), os._exit(1))).start()
c.main()

problems = []
if os.path.exists(log):
    problems.append("errors were logged:\n" + open(log).read())
if len(sounds) != 1:
    problems.append(f"expected one meow, got {len(sounds)}")
if windows:
    problems.append(f"clips must play in Shampu's own window (a new window can take focus), made {len(windows)}")
if not ends:
    problems.append("Shampu's window was not put back after the clips")
if len(clips) != 2:
    problems.append(f"expected two clips (scuba, boom), got {len(clips)}")
if steps != ["Big size", "Desk mode", "Desk mode", "Take a nap", "Normal size", "Goodbye"]:
    problems.append(f"menu steps ran: {steps}")
print("FAIL:\n" + "\n".join(problems) if problems else "ok: typed, meowed, scuba + boom clips, password box, sizes, desk off/on, nap, goodbye", flush=True)
os._exit(1 if problems else 0)
