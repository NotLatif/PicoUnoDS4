"""Read a physical gamepad (e.g. an Xbox controller) through Linux evdev.

Dependency-free: parses /dev/input/event* directly. Linux only; on other
systems `available()` is False and the UI simply hides gamepad input.
"""
import fcntl
import glob
import os
import struct
import sys

# input_event: struct timeval (two longs), __u16 type, __u16 code, __s32 value
EVENT = struct.Struct("llHHi")
EV_KEY, EV_ABS = 1, 3
ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ = 0, 1, 2, 3, 4, 5
ABS_HAT0X, ABS_HAT0Y = 16, 17
BTN_SOUTH = 0x130

# Physical inputs are named by id: "btn_<evdev code>", "hat_up/down/left/right",
# "lt"/"rt" (trigger pressed past half way). xpad reports Xbox A/B/X/Y as
# 0x130/0x131/0x133/0x134 (verified on a ThrustMaster XB1 Classic Controller).
INPUT_LABELS = {
    "btn_304": "A", "btn_305": "B", "btn_306": "C", "btn_307": "X", "btn_308": "Y",
    "btn_309": "Z", "btn_310": "LB", "btn_311": "RB", "btn_312": "LT (button)",
    "btn_313": "RT (button)", "btn_314": "View", "btn_315": "Menu", "btn_316": "Xbox",
    "btn_317": "Left stick click", "btn_318": "Right stick click",
    "hat_up": "D-pad up", "hat_down": "D-pad down", "hat_left": "D-pad left",
    "hat_right": "D-pad right", "lt": "LT (pulled)", "rt": "RT (pulled)",
}
# PS4 output -> physical input ids. LT/RT pressure is always sent as analog L2/R2 too.
DEFAULT_MAP = {
    "Up": ["hat_up"], "Down": ["hat_down"], "Left": ["hat_left"], "Right": ["hat_right"],
    "Cross": ["btn_304"], "Circle": ["btn_305"], "Square": ["btn_307"], "Triangle": ["btn_308"],
    "L1": ["btn_310"], "R1": ["btn_311"], "L2": [], "R2": [],
    "Share": ["btn_314"], "Options": ["btn_315"], "L3": ["btn_317"], "R3": ["btn_318"],
    "PS": ["btn_316"], "Touchpad": [],
}


def input_label(input_id):
    return INPUT_LABELS.get(input_id, input_id.replace("btn_", "button "))
STICKS = (ABS_X, ABS_Y, ABS_RX, ABS_RY)  # -> packet LX, LY, RX, RY
TRIGGERS = (ABS_Z, ABS_RZ)               # -> L2, R2 pressure
DEADZONE = 0.06                          # fraction of half-range snapped to centre
IGNORE_NAMES = ("GP2040",)               # never read our own Pico back


def available():
    return sys.platform.startswith("linux")


def _eviocgabs(fd, code):
    buf = bytearray(24)  # struct input_absinfo: value, min, max, fuzz, flat, resolution
    request = (2 << 30) | (len(buf) << 16) | (ord("E") << 8) | (0x40 + code)
    fcntl.ioctl(fd, request, buf)
    return struct.unpack("6i", buf)


def _bits(path):
    try:
        words = open(path).read().split()
    except OSError:
        return 0
    value = 0
    for word in words:
        value = (value << 64) | int(word, 16)
    return value


def find_devices():
    """Return [(path, name)] for gamepads: devices with a South button and an X axis."""
    found = []
    for path in sorted(glob.glob("/dev/input/event*"), key=lambda p: int(p[16:])):
        base = f"/sys/class/input/{os.path.basename(path)}/device"
        try:
            name = open(f"{base}/name").read().strip()
        except OSError:
            continue
        if any(skip in name for skip in IGNORE_NAMES):
            continue
        keys, axes = _bits(f"{base}/capabilities/key"), _bits(f"{base}/capabilities/abs")
        if keys >> BTN_SOUTH & 1 and axes >> ABS_X & 1:
            found.append((path, name))
    return found


class Gamepad:
    """Non-blocking reader. Call poll() each tick; read pressed/axes/triggers."""

    def __init__(self, path, name):
        self.path, self.name = path, name
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.ranges = {}
        self.raw = {}
        for code in STICKS + TRIGGERS + (ABS_HAT0X, ABS_HAT0Y):
            try:
                value, low, high = _eviocgabs(self.fd, code)[:3]
            except OSError:
                continue
            self.ranges[code] = (low, high)
            self.raw[code] = value
        self.keys = set()

    def poll(self):
        """Drain pending events. Raises OSError if the device was unplugged."""
        while True:
            try:
                data = os.read(self.fd, EVENT.size * 64)
            except BlockingIOError:
                return
            if not data:
                raise OSError("gamepad disconnected")
            for offset in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, etype, code, value = EVENT.unpack_from(data, offset)
                if etype == EV_KEY:
                    (self.keys.add if value else self.keys.discard)(code)
                elif etype == EV_ABS:
                    self.raw[code] = value

    def _unit(self, code):
        """Axis as -1.0..1.0 (sticks) with deadzone."""
        low, high = self.ranges.get(code, (-32768, 32767))
        mid, half = (low + high) / 2, (high - low) / 2 or 1
        x = max(-1.0, min(1.0, (self.raw.get(code, mid) - mid) / half))
        return 0.0 if abs(x) < DEADZONE else x

    @property
    def active_inputs(self):
        """Ids of every physical input currently held."""
        ids = {f"btn_{code}" for code in self.keys}
        hx, hy = self.raw.get(ABS_HAT0X, 0), self.raw.get(ABS_HAT0Y, 0)
        if hx < 0: ids.add("hat_left")
        if hx > 0: ids.add("hat_right")
        if hy < 0: ids.add("hat_up")
        if hy > 0: ids.add("hat_down")
        lt, rt = self.triggers
        if lt > 127: ids.add("lt")
        if rt > 127: ids.add("rt")
        return ids

    def pressed(self, mapping):
        """PS4 button names for the held inputs, given {output: [input ids]}."""
        held = self.active_inputs
        return {output for output, inputs in mapping.items() if held.intersection(inputs)}

    @property
    def axes(self):
        # evdev: up/left negative, like the packet (0 = up/left, 32768 = centre).
        return tuple(min(65535, round(32768 + self._unit(c) * 32768)) for c in STICKS)

    @property
    def triggers(self):
        out = []
        for code in TRIGGERS:
            low, high = self.ranges.get(code, (0, 255))
            span = (high - low) or 1
            out.append(max(0, min(255, round((self.raw.get(code, low) - low) * 255 / span))))
        return tuple(out)

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass
