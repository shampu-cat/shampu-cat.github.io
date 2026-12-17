<p align="center">
  <img src="docs/media/banner.png" alt="Shampu, a pixel cat that lives on your desktop" width="100%">
</p>

<p align="center">
  <a href="https://github.com/shampu-cat/shampu-cat.github.io/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/shampu-cat/shampu-cat.github.io?color=3fc1a5&label=download"></a>
  <img alt="Windows 10 and 11" src="https://img.shields.io/badge/windows-10%20%7C%2011-e9a85c">
  <a href="LICENSE"><img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-f49aab"></a>
</p>

<p align="center">
  <b>Shampu is a pixel cat that lives on your Windows desktop.</b><br>
  It walks along your taskbar, chases your cursor, naps when you step away, and types along with you.<br>
  <a href="https://shampu-cat.github.io/">Meet Shampu on the website</a> (it's alive there too) &nbsp;·&nbsp;
  <a href="https://github.com/shampu-cat/shampu-cat.github.io/releases/latest/download/Shampu.exe">Download Shampu.exe</a>
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/media/desk.gif" alt="Shampu typing along, letters floating off the keys"><br><b>Types along with you.</b> In Desk mode each key you press lights up on Shampu's keyboard and floats away in colour.</td>
    <td width="50%"><img src="docs/media/reach.gif" alt="Shampu standing up to swat at the cursor"><br><b>Chases your cursor.</b> Wiggle your mouse nearby and Shampu leaps for it, then stands up and swats.</td>
  </tr>
  <tr>
    <td><img src="docs/media/sleep.gif" alt="Shampu asleep with floating Zs"><br><b>Naps when you're away.</b> A few quiet minutes and it curls up on the taskbar. Come back and it hops awake.</td>
    <td><img src="docs/media/pet.gif" alt="Shampu being petted, eyes shut, hearts floating"><br><b>Loves a pat.</b> Press and hold to pet it. Drag to pick it up and throw it.</td>
  </tr>
</table>

## Get Shampu

1. Download **[Shampu.exe](https://github.com/shampu-cat/shampu-cat.github.io/releases/latest/download/Shampu.exe)** from the latest release.
2. Double-click it. Windows may say it doesn't recognise the app because it isn't signed: choose **More info**, then **Run anyway**.
3. Right-click Shampu to change its size, switch on Desk mode, send it for a nap or say goodbye.

To have Shampu start with Windows, put a shortcut to `Shampu.exe` in `shell:startup` (type that into Win+R).

<details>
<summary>Run it from the source instead</summary>

- Install Python 3 from [python.org](https://www.python.org/) (tick "Add python.exe to PATH").
- Double-click **`Start Shampu.bat`**, or run `pythonw cat_pet.py`. Shampu only uses Python's standard library.
- To make your own `Shampu.exe`, double-click **`build.bat`** (it uses PyInstaller).
- It also runs on a Mac as a preview (`python3 cat_pet.py`), on a small dark box, with Control-click for the menu.
</details>

## Things to try

| Do this | Shampu does this |
| --- | --- |
| Move your cursor near it | Gives chase. Hold the cursor just above it and it pounces, then stands up and swats |
| Click it | A hop, a play swat or a curious head tilt. Click it four times quickly and it runs off in a huff |
| Press and hold | Leans into your hand, then sits with its eyes shut and little hearts |
| Drag it | Picks it up by the scruff. Let go or fling it and it falls back down |
| Right-click it | Size (mini, normal, big), Desk mode, Take a nap, Goodbye. In Desk mode it also shows today's key count |
| Leave your computer | After 2 minutes it daydreams, after 5 it naps. Touch the keyboard or mouse and it hops awake |
| <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>L</kbd> | Clicks pass straight through Shampu, for games or busy moments. Press again to bring it back |

### Desk mode
Shampu sits at its own little keyboard and mouse.
- When you type, it taps with the paw on that side, the key lights up and the letter floats away in colour.
- When you move your mouse, its paw goes onto its mouse and both slide along; its head follows your cursor. Hold a button and it presses its mouse.
- There's an easter egg hidden in Desk mode. See if you can find it.

## What Shampu sees
- Shampu only reads your keyboard while **Desk mode** is on. It uses the key only to pick a paw, light a key and show a letter. **Nothing is saved or sent anywhere.**
- In a **password box** it shows little paw prints instead of letters, so nothing on screen reveals what you typed. If Windows can't tell what kind of box you're typing in, it assumes a password box. Passwords typed into plain text boxes (some terminals) can't be detected, so switch Desk mode off for those or when sharing your screen.
- It counts today's keys (a number only) so the menu can show it. Settings live in `.cat_pet.json` in your user folder.
- Some antivirus tools are wary of apps that read the keyboard. The code is all here in [`cat_pet.py`](cat_pet.py) if you want to check.
- When a game or app runs as administrator, Windows hides your key presses from normal apps. If you want Shampu to type along there too, right-click `Shampu.exe` → **Run as administrator**.

## For tinkerers

<details>
<summary>How it's built</summary>

- **One file, standard library only:** [`cat_pet.py`](cat_pet.py) is a Tkinter window with a see-through background (`-transparentcolor` on Windows), kept on top and out of the taskbar. A small state machine (`Cat`) decides what Shampu does; the window code draws it.
- **Art:** the sheets in [`art/`](art) were drawn with ChatGPT, then cut into aligned frames by the scripts in [`tools/`](tools). Frames live in `frames/mini`, `frames/normal` and `frames/big`.
- **Speed:** `ANIM_SPEED` at the top of `cat_pet.py` (0.7) slows or speeds up every animation.
- **Errors** while Shampu runs are written to `shampu-errors.log` in your user folder, and Shampu keeps going.
</details>

<details>
<summary>Re-cutting the frames</summary>

Needs `pip install pillow numpy`. For each size (mini 0.38 / 38, normal 0.55 / 54, big 0.8 / 78; art/moves.png at mini 0.32, normal 0.47, big 0.68):

```
python tools/extract_frames.py art/roaming.png frames/big 0.8
python tools/extract_frames.py art/moves.png frames/big 0.68 run,sneak,play   # after roaming.png: the gallop, sneak and play
python tools/extract_desk.py art/desk.png frames/big 78 art/desk-mouse-and-reach.png art/desk-looking-down-left.png
python tools/extract_reach.py art/desk-mouse-and-reach.png frames/big
python tools/make_font.py frames/font.json        # the pop-up letters (needs a Mac for the Arial Rounded font)
python tools/make_media.py                         # the banner and GIFs in docs/media
python tools/make_gifs.py                          # the clips in art/gifs, backgrounds cut out (needs rembg)
```

The petting frames (`pet_*`) come from the bottom row of `art/petting.png`.
</details>

<details>
<summary>Checks</summary>

- `python cat_pet.py --check` simulates an hour of Shampu's life, plus Desk mode, petting, chasing and running off.
- `python tools/live_check.py` opens the real window for a few seconds with pretend typing (including a password box and the easter egg), changes size, turns Desk mode off and on, naps and quits. It prints `ok` if nothing went wrong.
- Both run on Windows for every push, and every `v*` tag builds `Shampu.exe` and attaches it to a release ([workflow](.github/workflows/build.yml)).
</details>

## Credits
- Made by [Rahul Vashist](https://github.com/Rahul-Vashist).
- Cat art drawn with ChatGPT, cut into frames by the scripts in `tools/`.
- Sound effect by x_bass6668 on [Pixabay](https://pixabay.com/), used under the Pixabay Content License.
- A few hidden clips are GIFs found on [Tenor](https://tenor.com/). They belong to their creators and aren't covered by the MIT licence.
- Pop-up letters are small bitmaps rendered from Arial Rounded.
- Code under the [MIT licence](LICENSE).
