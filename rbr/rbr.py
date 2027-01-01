#!/usr/bin/python3
"""Rev lights for Richard Burns Rally (NGP physics plugin, e.g. RallySimFans).

Reads the UDP telemetry of the NGP plugin and drives the RPM LEDs exported by
the hid-fanatec driver. The packet layout is documented in the game folder in
Plugins/NGP/sdk/rbr.telemetry.data.TelemetryData.h. Telemetry has no rev limit,
so the shift points are read from the physics files of the current car.
"""
import argparse
import configparser
import glob
import math
import os
import re
import signal
import socket
import struct
import sys
import time

LED_ROOT = "/sys/class/leds"
LED_NAME = re.compile(r"0003:0EB7:[0-9A-F]{4}\.[0-9A-F]+:([0-9a-f]*):RPM(\d+)")

PACKET_SIZE = 664
OFFSET_GEAR = 44  # int, 0 = reverse, 1 = neutral, 2 = first gear, ...
OFFSET_CAR = 56  # int, car slot 0-7
OFFSET_RPM = 136  # float

# folder in Physics/ for each car slot
PHYSICS_DIRS = ["c_xsara", "h_accent", "mg_zr", "m_lancer",
                "p_206", "s_i2003", "t_coroll", "s_i2000"]

BAR_LEDS = 9  # LEDs of a plain rev bar, see Leds

IDLE_SECONDS = 1.0
BLINK_HZ = 4


class Leds:
    """The RPM LEDs of the wheel; only writes when something changes.

    The driver sends one USB report per LED file, so switching a whole bar
    takes nine. Together with force feedback that can be more than the
    wheelbase accepts ("output queue full" in the kernel log). Rims with a
    plain 9 LED bar therefore get the state of all LEDs in a single report,
    sent through hidraw. All others use the LED files.
    """

    def __init__(self):
        self.paths = []
        self.state = []
        self.hidraw = None

    def find(self):
        groups = {}
        for path in glob.glob(os.path.join(LED_ROOT, "*RPM*")):
            match = LED_NAME.fullmatch(os.path.basename(path))
            if match:
                groups.setdefault(match[1], []).append((int(match[2]), path))
        # prefer the LEDs of the rim to those of the wheelbase (empty rim id)
        rim = max(groups, default=None)
        self.paths = [p for _, p in sorted(groups[rim])] if groups else []
        self.state = [None] * len(self.paths)
        self.close()
        if rim and len(self.paths) == BAR_LEDS and not any(
                os.path.exists(os.path.join(p, "multi_index"))
                for p in self.paths):
            self.open_hidraw()
        return bool(self.paths)

    def open_hidraw(self):
        """Open the hidraw device of the wheelbase the LEDs belong to."""
        interface = re.match(r"(.*?)/0003:0EB7:", os.path.realpath(self.paths[0]))
        if not interface:
            return
        for path in sorted(glob.glob(
                os.path.join(interface[1], "0003:0EB7:*", "hidraw", "hidraw*"))):
            try:
                self.hidraw = os.open(
                    os.path.join("/dev", os.path.basename(path)), os.O_WRONLY)
                return
            except OSError:
                continue

    def close(self):
        if self.hidraw is not None:
            os.close(self.hidraw)
            self.hidraw = None

    def show(self, fraction):
        """Light up the given fraction (0 to 1) of the LEDs."""
        if not self.paths and not self.find():
            return
        lit = math.ceil(min(max(fraction, 0), 1) * len(self.paths))
        state = [i < lit for i in range(len(self.paths))]
        if state == self.state:
            return
        if self.hidraw is not None:
            try:
                os.write(self.hidraw, bar_report(state))
                self.state = state
                return
            except OSError as e:
                print("Cannot set all LEDs at once, using the LED files:", e)
                self.close()
                self.state = [None] * len(self.paths)
        try:
            for i, path in enumerate(self.paths):
                if self.state[i] != state[i]:
                    with open(os.path.join(path, "brightness"), "w") as f:
                        f.write("1" if state[i] else "0")
                    self.state[i] = state[i]
        except PermissionError:
            raise
        except OSError as e:  # wheel unplugged or rim changed
            print("Lost the LEDs, searching again:", e)
            self.paths = []


def bar_report(state):
    """The report for a plain LED bar, as the driver builds it.

    The first LED is the highest bit.
    """
    bits = 0
    for on in state:
        bits = bits << 1 | on
    return bytes([0x01, 0xf8, 0x09, 0x08, bits >> 8, bits & 0xff, 0x00, 0x00])


class Car:
    """Shift points of a car, taken from its common.lsp."""

    def __init__(self, fallback_rpm):
        self.fallback = fallback_rpm
        self.upshift = {}
        self.limit = None

    @classmethod
    def load(cls, game_dir, slot, fallback_rpm):
        car = cls(fallback_rpm)
        for path in cls.candidates(game_dir, slot):
            try:
                with open(path, encoding="latin-1") as f:
                    text = f.read()
            except OSError:
                continue
            for gear, rpm in re.findall(
                    r"^\s*Gear(\d+)Upshift\s+([\d.]+)", text, re.M | re.I):
                if float(rpm) > 0:
                    car.upshift[int(gear)] = float(rpm)
            limit = re.search(r"^\s*RPMLimit\s+([\d.]+)", text, re.M | re.I)
            if limit and float(limit[1]) > 0:
                car.limit = float(limit[1])
            if car.upshift or car.limit:
                print(f"Car slot {slot}: {path}")
                print(f"  upshift: {car.upshift}, limit: {car.limit}")
                return car
        print(f"Car slot {slot}: no physics file found, "
              f"using {fallback_rpm:.0f} rpm for all gears")
        return car

    @staticmethod
    def candidates(game_dir, slot):
        if not game_dir:
            return
        if 0 <= slot < len(PHYSICS_DIRS):
            yield os.path.join(
                game_dir, "Physics", PHYSICS_DIRS[slot], "common.lsp")
        ini = configparser.ConfigParser(
            strict=False, interpolation=None, allow_no_value=True)
        try:
            ini.read(os.path.join(game_dir, "Cars", "Cars.ini"), "latin-1")
        except configparser.Error as e:
            print("Cannot read Cars.ini:", e)
            return
        physics = ini.get(f"Car{slot:02}", "RSFCarPhysics", fallback=None)
        if physics:
            yield os.path.join(
                game_dir, *physics.strip('"').split("\\"), "common.lsp")

    def target(self, gear):
        """Return (rpm at which all LEDs are on, whether to blink above it)."""
        if gear in self.upshift:
            return self.upshift[gear], True
        if gear < 2 and 2 in self.upshift:  # reverse, neutral
            return self.upshift[2], False
        if self.limit:
            return self.limit, False
        if self.upshift:
            return max(self.upshift.values()), False
        return self.fallback, True


def fraction(rpm, target, blink, start, now):
    if blink and rpm >= target:
        return 1 if int(now * BLINK_HZ * 2) % 2 == 0 else 0
    return (rpm - start * target) / (target - start * target)


def run(leds, args):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((args.ip, args.port))
    print(f"Waiting for RBR telemetry on {args.ip}:{args.port}")

    car = slot = None
    while True:
        # without data (menu, pause, replay) switch off and read the car anew
        sock.settimeout(IDLE_SECONDS if car else None)
        try:
            data = sock.recv(2048)
            sock.setblocking(False)
            while True:  # skip to the latest packet
                data = sock.recv(2048)
        except BlockingIOError:
            pass
        except TimeoutError:
            print("No telemetry, LEDs off")
            leds.show(0)
            car = None
            continue

        if len(data) < PACKET_SIZE:
            continue
        gear, = struct.unpack_from("<i", data, OFFSET_GEAR)
        new_slot, = struct.unpack_from("<i", data, OFFSET_CAR)
        rpm, = struct.unpack_from("<f", data, OFFSET_RPM)

        if car is None or new_slot != slot:
            slot = new_slot
            car = Car.load(args.game_dir, slot, args.shift_rpm)
        target, blink = car.target(gear)
        leds.show(fraction(rpm, target, blink, args.start, time.monotonic()))
        time.sleep(0.01)


def sweep(leds):
    count = len(leds.paths)
    for i in [*range(count + 1), 0, count, 0, count, 0]:
        leds.show(i / count)
        time.sleep(0.2)


def start_value(text):
    value = float(text)
    if not 0 <= value < 1:
        raise argparse.ArgumentTypeError("must be at least 0 and below 1")
    return value


def main():
    parser = argparse.ArgumentParser(
        description="Rev lights for Richard Burns Rally (NGP telemetry)")
    parser.add_argument(
        "--game-dir", help="folder of RBR, used to read the shift points")
    parser.add_argument(
        "--shift-rpm", type=float, default=7000,
        help="shift point if the car is unknown (default: %(default)s)")
    parser.add_argument(
        "--start", type=start_value, default=0.7,
        help="fraction of the shift point at which the first LED turns on "
             "(default: %(default)s)")
    parser.add_argument("--ip", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=6776)
    parser.add_argument(
        "--test", action="store_true", help="run through the LEDs and exit")
    args = parser.parse_args()

    if args.game_dir and not os.path.isdir(args.game_dir):
        parser.error(f"folder not found: {args.game_dir}")

    leds = Leds()
    if not leds.find():
        sys.exit("No Fanatec RPM LEDs found. Is the wheel on and in PC mode?")
    print(f"Found {len(leds.paths)} RPM LEDs")

    signal.signal(signal.SIGTERM, lambda *_: sys.exit())
    try:
        if args.test:
            sweep(leds)
        else:
            run(leds, args)
    except KeyboardInterrupt:
        pass
    except PermissionError as e:
        sys.exit(f"{e}\nYour user has to be in the 'games' group.")
    finally:
        try:
            leds.show(0)
        except OSError:
            pass


if __name__ == "__main__":
    main()
