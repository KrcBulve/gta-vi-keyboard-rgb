# Keyboard RGB for GTA VI

Your Corsair keyboard reacts to what happens in single-player GTA VI.

> **Photosensitivity warning:** this mod flashes red and blue light. The police effect is limited to
> 2 cycles per second, but do not use it if flashing lights affect you.

| In the game | On the keyboard |
|---|---|
| Wanted | Left and right halves swap red and blue, faster with more stars |
| Health under 30% | Pulses red |
| Wanted with low health | Red pulse in the middle, police lights on the sides |
| Taking a hit | Quick amber flash |
| Losing the cops | Green fade |
| Dead | Solid dark red |
| Anything else | Your normal iCUE lighting |

## What you need

- Windows and a Corsair RGB keyboard, with [iCUE](https://www.corsair.com/icue) installed and running
- [VISE](https://github.com/letilav0/VISE) installed in your game port's folder
- [Python](https://www.python.org/downloads/) 3.9 or newer, with "Add python.exe to PATH" ticked during setup

Developed with a Corsair K100 RGB, VODKA 0.7.3, VISE 0.5.2 and Python 3.13. Other Corsair keyboards and
ports that VISE supports may work, but have not been tested. Other keyboard brands are not supported.

## Install

1. Download this repository (**Code > Download ZIP**) and extract it, ideally next to your game folder.
2. Install Corsair's Python package:
   ```
   python -m pip install -r requirements.txt
   ```
3. Copy `keyboard-rgb.luau` into the `scripts` folder next to `vodka.exe` (or your port's `.exe`).
4. In iCUE's settings, allow third-party / SDK control.

## Use

Double-click `start-rgb.cmd`, leave its window open, then start the game.

To preview every effect without the game:

```
start-rgb.cmd --demo
```

The helper looks for the game next to its own folder. If it can't find it, it asks once and saves the answer
in `game-folder.txt`. Delete that file to choose again.

## Settings

Edit the values at the top of `rgb_helper.py`, such as `LOW_HEALTH` (when the red pulse starts) and
`HIT_FRACTION` (how much damage triggers the amber flash). Keep `POLICE_MAX_HZ` below 3.

## Troubleshooting

| Problem | Try |
|---|---|
| `Could not connect to iCUE` | Open iCUE and allow third-party / SDK control. Run iCUE and the helper the same way: both normally, or both as administrator. |
| Window stays on `health=-1/-1` in the game | Check `vise.log` next to the game's `.exe` for lines starting with `keyboard-rgb`. If there are none, VISE isn't loading the script. |
| Dying doesn't turn the keyboard dark red | Note the health number shown when you die and set `HEALTH_FLOOR` to it. |

## How it works

VISE scripts can't talk to iCUE, so `keyboard-rgb.luau` saves your wanted level and health to
`scripts/.data/keyboard-rgb.json`. `rgb_helper.py` reads that file and sets the colours through Corsair's
iCUE SDK. The mod only reads from the game and doesn't use the internet.

## Licence

[MIT](LICENSE). Not affiliated with Corsair, VISE, Rockstar Games or Take-Two Interactive. Contains no game files.

portwatch-verify-neby5vsfjwju
