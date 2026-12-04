#!/usr/bin/env python3
"""Download release sources and apply the small PC-UART integration (no git writes)."""
import argparse
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.request
from patch_ps4 import patch_ps4

ROOT = Path(__file__).resolve().parents[1]
DEPS = ROOT / "deps"
SOURCES = (
    ("gp2040", "OpenStickCommunity/GP2040-CE", "v0.7.12"),
    ("gp2040/lib/tinyusb", "OpenStickCommunity/tinyusb", "9865cba11ecbcdd25237ba9cf4ccbe3fd1fd821d"),
    ("gp2040/lib/pico_pio_usb", "OpenStickCommunity/Pico-PIO-USB", "37965f8895fffb4ffacace86e1f731f908dc18e0"),
    ("pico-sdk", "raspberrypi/pico-sdk", "2.1.1"),
    ("pico-sdk/lib/tinyusb", "hathach/tinyusb", "86ad6e56c1700e85f1c5678607a762cfe3aa2f47"),
    ("pico-sdk/lib/lwip", "lwip-tcpip/lwip", "0a0452b2c39bdd91e252aef045c115f88f6ca773"),
    ("pico-sdk/lib/mbedtls", "Mbed-TLS/mbedtls", "5a764e5555c64337ed17444410269ff21cb617b1"),
    ("arduinojson", "bblanchon/ArduinoJson", "v6.21.2"),
    ("picotool", "raspberrypi/picotool", "2.1.1"),
)


def download_source(destination, repo, ref):
    target = DEPS / destination
    stamp = target / ".picods4-source.json"
    identity = {"repo": repo, "ref": ref}
    if stamp.exists():
        if json.loads(stamp.read_text()) != identity:
            raise RuntimeError(f"Different source already exists at {target}")
        return
    if target.exists() and any(target.iterdir()):
        raise RuntimeError(f"Refusing to overwrite unstamped source directory: {target}")
    print(f"Downloading {repo}@{ref}", flush=True)
    cache = DEPS / ".downloads"
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / f"{repo.replace('/', '-')}-{ref}.tar.gz"
    if not archive.exists():
        partial = archive.with_suffix(".partial")
        request = urllib.request.Request(f"https://codeload.github.com/{repo}/tar.gz/{ref}",
                                         headers={"User-Agent": "picoDS4-source-preparation"})
        with urllib.request.urlopen(request, timeout=120) as source, partial.open("wb") as output:
            shutil.copyfileobj(source, output)
        partial.replace(archive)
    with tempfile.TemporaryDirectory(dir=DEPS) as temporary:
        with tarfile.open(archive, "r:gz") as source:
            source.extractall(temporary, filter="data")
        children = list(Path(temporary).iterdir())
        if len(children) != 1 or not children[0].is_dir():
            raise RuntimeError(f"Unexpected source archive: {archive}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            target.rmdir()  # only empty submodule placeholders may be removed
        shutil.move(str(children[0]), target)
    stamp.write_text(json.dumps(identity) + "\n")


def replace_once(text, old, new):
    if new in text:
        return text
    if text.count(old) != 1:
        raise RuntimeError(f"Upstream patch context did not match exactly once: {old!r}")
    return text.replace(old, new, 1)


def integrate(source):
    board = source / "configs/PicoPC"
    board.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "firmware/BoardConfig.h", board / "BoardConfig.h")
    shutil.copyfile(ROOT / "firmware/pc_uart.h", source / "headers/pc_uart.h")
    shutil.copyfile(ROOT / "firmware/feedback.h", source / "headers/feedback.h")
    main = source / "src/gp2040.cpp"
    text = main.read_text()
    text = replace_once(text, '#include "gp2040.h"', '#include "gp2040.h"\n#include "pc_uart.h"')
    text = replace_once(text, '#include "pc_uart.h"', '#include "pc_uart.h"\n#include "feedback.h"')
    text = replace_once(text, '\tgamepad->setup();', '\tgamepad->setup();\n\tpc_uart::setup(gamepad);')
    text = replace_once(text, '\tpc_uart::setup(gamepad);',
                        '\tpc_uart::setup(gamepad);\n\tfeedback::setup();')
    # A held Cross at power-up normally selects Switch mode and persists it.
    # This dedicated PS4 controller must not silently change USB protocols.
    text = replace_once(text, '\t// Setup USB Driver\n',
                        '\t// Keep this dedicated controller in PS4 mode, regardless of boot buttons.\n'
                        '\tif (inputMode != INPUT_MODE_CONFIG) inputMode = INPUT_MODE_PS4;\n'
                        '\t// Setup USB Driver\n')
    text = replace_once(text, '\t// Setup USB Driver\n\tDriverManager::getInstance().setup(inputMode);',
                        '\t// Setup USB Driver\n'
                        '\tif (inputMode == INPUT_MODE_PS4) gamepad->setInputMode(INPUT_MODE_PS4);\n'
                        '\tDriverManager::getInstance().setup(inputMode);')
    # Read remote state after firmware hotkeys, before the upstream SOCD/stick processing.
    text = replace_once(text, '\n\t\tgamepad->process(); // process through MPGS',
                        '\n\t\tpc_uart::apply(gamepad);\n\t\tgamepad->process(); // process through MPGS')
    text = replace_once(text, '\t\t// Post-Process Add-ons with USB Report Processed Sent',
                        '\t\tfeedback::update(gamepad, processed);\n\t\tfeedback::transmit();\n\n'
                        '\t\t// Post-Process Add-ons with USB Report Processed Sent')
    main.write_text(text)
    led = source / "src/addons/board_led.cpp"
    content = led.read_text()
    content = replace_once(content,
        '    return options.enabled && options.mode != OnBoardLedMode::ON_BOARD_LED_MODE_OFF;',
        '    return false; // The diagnostic LED is owned by feedback.h on core 0.')
    led.write_text(content)
    patch_ps4(source, replace_once)
    cmake = source / "CMakeLists.txt"
    text = cmake.read_text()
    start = text.index("# set the version for webconfig")
    end = text.index('configure_file("headers/version.h.in"', start)
    text = (text[:start] + '# set the version for webconfig (release archive, no git metadata)\n'
            'set(GIT_REPO_VERSION "v0.7.12-picopc")\n'
            'set(GIT_REPO_BUILD_ID "picopc")\n'
            'set(CMAKE_GIT_REPO_VERSION "0.7.12")\n' + text[end:])
    text = replace_once(text, 'target_link_libraries(${PROJECT_NAME}\npico_stdlib',
                        'target_link_libraries(${PROJECT_NAME}\nhardware_uart\npico_stdlib')
    cmake.write_text(text)
    package = source / "www/package.json"
    config = json.loads(package.read_text())
    config["scripts"]["build-proto"] = "python3 ../../../scripts/generate_web_enums.py"
    package.write_text(json.dumps(config, indent=2) + "\n")
    # This nanopb release still imports pkg_resources, removed in setuptools 81.
    requirements = source / "lib/nanopb/extra/requirements.txt"
    content = requirements.read_text()
    if "setuptools==80.9.0" not in content:
        requirements.write_text(content.rstrip() + "\nsetuptools==80.9.0\n")
    print(f"Prepared {source}")


def integrate_sdk():
    # GCC 16 no longer supplies uint8_t through unrelated standard headers.
    for name in ("pio_types.h", "output_format.h"):
        header = DEPS / "pico-sdk/tools/pioasm" / name
        content = header.read_text()
        if "#include <cstdint>" not in content:
            header.write_text("#include <cstdint>\n" + content)
    # SDK 2.1.1 uses the direct FetchContent_Populate API, which ignores the
    # FETCHCONTENT_SOURCE_DIR_PICOTOOL override. Point it at our release archive.
    path = DEPS / "pico-sdk/tools/Findpicotool.cmake"
    text = path.read_text()
    marker = '        set(picotool_SOURCE_DIR "${CMAKE_CURRENT_LIST_DIR}/../../picotool")'
    if marker not in text:
        start = text.index("        FetchContent_Populate(picotool QUIET")
        end = text.index("\n        )", start) + len("\n        )")
        text = (text[:start] + marker + '\n'
                '        set(picotool_BINARY_DIR "${picotool_INSTALL_DIR}/picotool-build")'
                + text[end:])
        path.write_text(text)
    # Forward CMake 4's compatibility policy into the host-tool sub-build.
    text = path.read_text()
    text = replace_once(text, '                CMAKE_ARGS\n',
                        '                CMAKE_ARGS\n                    "-DCMAKE_POLICY_VERSION_MINIMUM=3.5"\n')
    path.write_text(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Patch an existing v0.7.12 source tree; no downloads")
    args = parser.parse_args()
    if args.source:
        integrate(args.source.resolve())
    else:
        DEPS.mkdir(parents=True, exist_ok=True)
        for entry in SOURCES:
            download_source(*entry)
        integrate(DEPS / "gp2040")
        integrate_sdk()
        print("Next: run the CMake commands in README.md")

