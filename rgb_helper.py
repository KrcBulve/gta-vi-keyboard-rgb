"""Drives a Corsair keyboard from GTA VI state published by keyboard-rgb.luau.

    python rgb_helper.py             follow the game
    python rgb_helper.py --demo      play every effect on the keyboard, no game needed
    python rgb_helper.py --dry-run   print effects instead of using iCUE (combine with --demo)
    python rgb_helper.py --game-dir "D:/Games/vodka-win64"   choose the game folder
"""
import argparse
import math
import re
import sys
import time
from collections import namedtuple
from pathlib import Path

# ---- Settings you may want to change ---------------------------------------
LOW_HEALTH = 0.30       # below this fraction of full health the keyboard pulses red
HEALTH_FLOOR = 0        # raw health value that means "dead"; older GTA games used 100
HIT_FRACTION = 0.03     # losing this much health in one sample counts as a hit
POLICE_MAX_HZ = 2.0     # full red/blue cycles per second at 6 stars; keep below 3 (seizure risk)
FPS = 20
# -----------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent
SAVED_FOLDER = HERE / "game-folder.txt"  # remembers the folder you typed in
STALE_SECONDS = 4.0     # no update for this long means the game is closed or loading
STATE_RE = re.compile(r"RGB1\|(\d+)\|(-?\d+)\|(-?\d+)\|(-?\d+)\|END")

RED, BLUE, GREEN, AMBER = (255, 0, 0), (0, 0, 255), (0, 255, 60), (255, 110, 0)
CLEAR = (0, 0, 0, 0)    # transparent: the normal iCUE lighting shows through

State = namedtuple("State", "wanted health max_health")
NO_GAME = State(0, -1, -1)
Led = namedtuple("Led", "id x")  # x is 0.0 (left edge) to 1.0 (right edge)


def vise_folder(path):
    """Return the folder VISE is installed in, given it or its parent, else None."""
    for folder in (path, path / "bin"):
        if (folder / "vise_core.dll").is_file():
            return folder
    return None


def nearby_game_folders():
    """VISE installs next to, around or just above this mod's folder."""
    places = [HERE, HERE.parent]
    try:
        places += sorted(p for p in HERE.parent.iterdir() if p.is_dir())
    except OSError:
        pass
    found = []
    for place in places:
        folder = vise_folder(place)
        if folder and folder not in found:
            found.append(folder)
    return found


def find_game_folder(chosen=None):
    if chosen:
        folder = vise_folder(chosen)
        return folder or sys.exit(f"VISE is not installed in {chosen} (no vise_core.dll there).")
    try:
        folder = vise_folder(Path(SAVED_FOLDER.read_text(encoding="utf-8").strip()))
        if folder:
            return folder
    except OSError:
        pass
    found = nearby_game_folders()
    if len(found) == 1:
        return found[0]
    print("Found more than one game folder:" if found else "Could not find the game folder.")
    for folder in found:
        print(f"  {folder}")
    print("It is the one with vodka.exe (or your port's .exe) and vise_core.dll in it.")
    while True:
        try:
            answer = input("Paste the folder path and press Enter: ").strip().strip('"')
        except (EOFError, KeyboardInterrupt):
            sys.exit("\nNo game folder chosen.")
        folder = vise_folder(Path(answer)) if answer else None
        if folder:
            SAVED_FOLDER.write_text(str(folder), encoding="utf-8")
            return folder
        print("VISE is not installed there (no vise_core.dll). Try again, or press Ctrl+C to quit.")


def parse_state(text):
    """Return (seq, State), or None if the text holds no complete record."""
    m = STATE_RE.search(text)
    if not m:
        return None
    seq, wanted, health, max_health = map(int, m.groups())
    return seq, State(max(0, min(6, wanted)), health, max_health)


class GameReader:
    def __init__(self, path):
        self.path = path
        self.seq = self._read_seq()  # ignore a record left over from an earlier session
        self.state = NO_GAME
        self.updated = -math.inf

    def _read(self):
        try:
            return parse_state(self.path.read_text(encoding="utf-8", errors="replace"))
        except OSError:  # not created yet, or being replaced right now
            return None

    def _read_seq(self):
        record = self._read()
        return record[0] if record else None

    def poll(self, now):
        record = self._read()
        if record and record[0] != self.seq:
            self.seq, self.state = record
            self.updated = now
        return self.state if now - self.updated < STALE_SECONDS else NO_GAME


class Effects:
    def __init__(self):
        self.prev = NO_GAME
        self.peak = 0
        self.hit_at = self.escaped_at = -math.inf
        self.phase = 0.0
        self.last_t = None

    def health_ratio(self, s):
        """0.0 to 1.0, or None if health is unknown."""
        if s.health < 0:
            return None
        self.peak = max(self.peak, s.health)
        full = s.max_health if s.max_health > HEALTH_FLOOR else self.peak
        if full <= HEALTH_FLOOR:
            return None
        return max(0.0, min(1.0, (s.health - HEALTH_FLOOR) / (full - HEALTH_FLOOR)))

    def frame(self, s, t, leds):
        """Return (effect name, [(r, g, b, a) per LED])."""
        dt = 0.0 if self.last_t is None else t - self.last_t
        self.last_t = t
        before, ratio = self.health_ratio(self.prev), self.health_ratio(s)
        if before is not None and ratio is not None and before - ratio >= HIT_FRACTION:
            if t - self.hit_at > 0.6:  # limits flashing under automatic fire
                self.hit_at = t
        if self.prev.wanted > 0 and s.wanted == 0 and ratio:
            self.escaped_at = t
        self.prev = s

        dead = ratio == 0.0
        low = ratio is not None and 0.0 < ratio < LOW_HEALTH
        if s.wanted:
            # Accumulate phase so a star change alters speed without a jump.
            self.phase += dt * min(POLICE_MAX_HZ, 0.8 + 0.2 * s.wanted)

        if dead:
            return "dead", [(120, 0, 0, 255)] * len(leds)
        if t - self.hit_at < 0.3:
            alpha = int(255 * (1 - (t - self.hit_at) / 0.3))
            return "hit", [(*AMBER, alpha)] * len(leds)

        pulse = (int(60 + 195 * (0.5 + 0.5 * math.sin(2 * math.pi * 1.1 * t))), 0, 0, 255)
        if s.wanted:
            swap = self.phase % 1.0 >= 0.5
            colors = []
            for led in leds:
                if low and 1 / 3 < led.x < 2 / 3:
                    colors.append(pulse)  # centre shows health, sides show police
                else:
                    colors.append((*(RED if (led.x < 0.5) != swap else BLUE), 255))
            return f"police x{s.wanted}" + (" + low health" if low else ""), colors
        if low:
            return "low health", [pulse] * len(leds)
        if t - self.escaped_at < 1.5:
            alpha = int(255 * (1 - (t - self.escaped_at) / 1.5))
            return "escaped", [(*GREEN, alpha)] * len(leds)
        return "normal", [CLEAR] * len(leds)


class DryRunKeyboard:
    leds = [Led(i, i / 11) for i in range(12)]

    def show(self, colors):
        pass

    def close(self):
        pass


class CorsairKeyboard:
    def __init__(self, timeout=15):
        try:
            import cuesdk
            from cuesdk import enums
        except ImportError:
            sys.exit("The Corsair SDK package is missing. Install it with: python -m pip install cuesdk")
        self.api, self.enums = cuesdk, enums
        self.sdk = cuesdk.CueSdk()
        self.session = None
        self.sdk.connect(self._on_state)
        # cuesdk 4.0.84 drops its native callback before disconnecting, while the SDK still
        # calls it, which crashes Python. Holding our own reference keeps it alive.
        self._native_callback = self.sdk.session_state_changed_event_handler
        deadline = time.monotonic() + timeout
        while self.session != enums.CorsairSessionState.CSS_Connected:
            if time.monotonic() > deadline:
                sys.exit(f"Could not connect to iCUE (state: {self.session}). Make sure iCUE is open and "
                         "third-party/SDK control is allowed in its settings.")
            time.sleep(0.1)
        self.device, self.leds = None, []
        self._find_keyboard()
        if not self.device:
            sys.exit("iCUE is connected but reports no Corsair keyboard.")

    def _on_state(self, event):
        self.session = event.state

    def _find_keyboard(self):
        wanted = self.api.CorsairDeviceFilter(
            device_type_mask=self.enums.CorsairDeviceType.CDT_Keyboard)
        devices, err = self.sdk.get_devices(wanted)
        if err != self.enums.CorsairError.CE_Success or not devices:
            return
        positions, err = self.sdk.get_led_positions(devices[0].device_id)
        if err != self.enums.CorsairError.CE_Success or not positions:
            return
        left = min(p.cx for p in positions)
        width = (max(p.cx for p in positions) - left) or 1
        self.leds = [Led(p.id, (p.cx - left) / width) for p in positions]
        self.device = devices[0].device_id
        print(f"Keyboard: {devices[0].model} ({len(self.leds)} lights)")

    def show(self, colors):
        if len(colors) != len(self.leds):
            return
        err = self.sdk.set_led_colors(self.device, [
            self.api.CorsairLedColor(id=led.id, r=c[0], g=c[1], b=c[2], a=c[3])
            for led, c in zip(self.leds, colors)])
        if err != self.enums.CorsairError.CE_Success:
            print(f"iCUE refused a colour update ({err}); looking for the keyboard again")
            time.sleep(1)
            self._find_keyboard()

    def close(self):
        self.show([CLEAR] * len(self.leds))
        self.sdk.disconnect()


DEMO = [  # seconds, state
    (2, State(0, 100, 100)), (3, State(1, 100, 100)), (3, State(5, 100, 100)),
    (3, State(5, 20, 100)), (3, State(0, 20, 100)), (2, State(0, 100, 100)),
    (2, State(3, 100, 100)), (3, State(0, 100, 100)), (2, State(0, 0, 100)),
]


def demo_state(elapsed):
    for seconds, state in DEMO:
        if elapsed < seconds:
            return state
        elapsed -= seconds
    return None


def main():
    parser = argparse.ArgumentParser(description="GTA VI lighting for Corsair keyboards")
    parser.add_argument("--demo", action="store_true", help="play every effect, no game needed")
    parser.add_argument("--dry-run", action="store_true", help="print effects, do not use iCUE")
    parser.add_argument("--game-dir", type=Path, help="folder VISE is installed in")
    args = parser.parse_args()

    reader = None
    if not args.demo:
        scripts = find_game_folder(args.game_dir) / "scripts"
        if not (scripts / "keyboard-rgb.luau").is_file():
            print(f"Warning: copy keyboard-rgb.luau into {scripts}, or the lights will not react.")
        reader = GameReader(scripts / ".data" / "keyboard-rgb.json")
    keyboard = DryRunKeyboard() if args.dry_run else CorsairKeyboard()
    effects = Effects()
    start, last_name, last_colors, last_state = time.monotonic(), None, None, None
    if not args.demo:
        print(f"Waiting for the game in {scripts.parent}. Press Ctrl+C to stop.", flush=True)
    try:
        while True:
            now = time.monotonic()
            state = demo_state(now - start) if args.demo else reader.poll(now)
            if state is None:
                break
            name, colors = effects.frame(state, now, keyboard.leds)
            if colors != last_colors:
                keyboard.show(colors)
                last_colors = colors
            if name != last_name or state != last_state:
                print(f"{now - start:7.1f}s  {name:24} stars={state.wanted} "
                      f"health={state.health}/{state.max_health}", flush=True)
                last_name, last_state = name, state
            time.sleep(1 / FPS)
    except KeyboardInterrupt:
        pass
    finally:
        keyboard.close()


if __name__ == "__main__":
    main()
