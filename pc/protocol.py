"""Full-state packets shared by the desktop UI and the UART firmware bridge."""
import binascii
import struct

BUTTONS = ("Cross", "Circle", "Square", "Triangle", "L1", "R1", "L2", "R2",
           "Share", "Options", "L3", "R3", "PS", "Touchpad")
DPAD = {"Up": 1, "Down": 2, "Left": 4, "Right": 8}
BODY = struct.Struct("<BHB4H2B")
MAGIC = b"\xa5\x5a"


def packet(pressed=(), axes=(32768, 32768, 32768, 32768), triggers=(0, 0)):
    pressed = set(pressed)
    buttons = sum(1 << i for i, name in enumerate(BUTTONS) if name in pressed)
    dpad = sum(mask for name, mask in DPAD.items() if name in pressed)
    # Opposite directions cancel, consistently with the firmware.
    if dpad & 3 == 3:
        dpad &= ~3
    if dpad & 12 == 12:
        dpad &= ~12
    lt, rt = triggers
    lt = 255 if "L2" in pressed else lt
    rt = 255 if "R2" in pressed else rt
    if lt:
        buttons |= 1 << 6
    if rt:
        buttons |= 1 << 7
    body = BODY.pack(1, buttons, dpad, *axes, lt, rt)
    return MAGIC + body + struct.pack("<H", binascii.crc_hqx(body, 0xffff))

