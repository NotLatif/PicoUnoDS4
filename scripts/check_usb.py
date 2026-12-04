#!/usr/bin/env python3
"""Check Pico public feature replies and unauthenticated challenge handling on Linux.

Run only against this project's firmware, configured without an auth provider.
Only a hidraw device explicitly named GP2040-CE (PS4) is selected.
"""
import binascii
import fcntl
import json
import os
from pathlib import Path
import struct


def get_feature(fd, report_id, length):
    buffer = bytearray(length)
    buffer[0] = report_id
    result = fcntl.ioctl(fd, 0xC0004807 | (length << 16), buffer, True)
    return bytes(buffer[:result])


if __name__ == "__main__":
    devices = []
    for path in Path("/sys/class/hidraw").glob("hidraw*"):
        info = (path / "device/uevent").read_text()
        if "GP2040-CE (PS4)" in info and "00001532:00000401" in info:
            devices.append(Path("/dev") / path.name)
    if len(devices) != 1:
        raise SystemExit(f"Expected exactly one Pico PS4 hidraw device, found {devices}")
    fd = os.open(devices[0], os.O_RDWR | os.O_NONBLOCK)
    try:
        definition = get_feature(fd, 0x03, 48)
        assert len(definition) == 48, definition.hex()
        assert definition[:4] == bytes.fromhex("03 21 27 04"), definition.hex()
        short = get_feature(fd, 0x03, 4)
        assert short == definition[:4], short.hex()
        oversized = get_feature(fd, 0x03, 64)
        assert oversized == definition, oversized.hex()
        reset = get_feature(fd, 0xF3, 8)
        assert reset == bytes.fromhex("f3 00 38 38 00 00 00 00"), reset.hex()
        # A correctly sized, CRC-valid nonce page used to dereference a null
        # auth-data pointer in the unconfigured driver. It must now be ignored.
        challenge = bytearray(64)
        challenge[:4] = bytes((0xF0, 1, 0, 0))
        struct.pack_into("<I", challenge, 60, binascii.crc32(challenge[:60]))
        fcntl.ioctl(fd, 0xC0404806, challenge, True)
        after = get_feature(fd, 0x03, 48)
        assert after == definition, after.hex()
        print(json.dumps({"device": str(devices[0]), "definition_bytes": len(definition),
                          "short_and_oversized_reads": "passed", "reset_without_auth": "passed",
                          "valid_auth_challenge_without_crash": "passed",
                          "authentication": "not provided; not authenticated"}, indent=2))
    finally:
        os.close(fd)
