# Pico PS4 controller experiment

This project adds a PC-controlled UART input to **GP2040-CE v0.7.12** on an
original RP2040 Raspberry Pi Pico. The PS4 connects to the Pico's micro-USB port.
The PC connects through a separate serial bridge (an Arduino can provide this).

**This is not a guaranteed solution for the first-time “connect DUALSHOCK 4”
screen.** Third-party controller support differs between first-time setup, Safe
Mode, and normal login. The firmware does not include authentication credentials
or a working authentication bypass. Without authentication, normal PS4 use may
stop after approximately eight minutes. A PS-button report is not equivalent to
Bluetooth pairing, PS4 authentication, or waking a powered-off console.

GP2040-CE's PS4 **Console** identification mode is used. Its **Remote/Emulation**
mode is intended for PC applications such as Remote Play and is documented as not
being detected when connected directly to a console. Changing Sony VID/PID alone
does not solve initial setup or authentication.

## Try the hardware before building

Download the official, unmodified `GP2040-CE_0.7.12_Pico.uf2` from the
[GP2040-CE v0.7.12 release](https://github.com/OpenStickCommunity/GP2040-CE/releases/tag/v0.7.12).
It has physical button support, **not the UART bridge** below.

1. Disconnect the Pico from the PS4. Hold BOOTSEL while plugging it into the PC,
   then release BOOTSEL. A drive called `RPI-RP2` should appear.
2. Copy the UF2 onto that drive. It ejects and the Pico reboots automatically.
3. Unplug the Pico. Temporarily connect **GP11 (physical pin 15)** to **GND
   (physical pin 13)** while plugging the Pico into the PS4. Remove the jumper
   after startup. This selects PS4 input mode in the stock firmware.
4. Briefly connect **GP20 (pin 26)** to **GND (pin 28)** to press PS, then remove
   the connection to release it.

With the USB connector at the top and the components facing you, physical pin 1
is at the top left. Pins 1–20 run down the left edge, then 21–40 run up the right
edge. **GP numbers and physical pin numbers are different.**

Additional temporary button connections to GND work on stock and custom firmware:

| Action | GPIO | Physical pin |
|---|---|---|
| Up | GP2 | 4 |
| Down | GP3 | 5 |
| Right | GP4 | 6 |
| Left | GP5 | 7 |
| Cross / confirm | GP6 | 9 |
| Circle / back | GP7 | 10 |
| PS | GP20 | 26 |

Use the console's power button to start it. BOOTSEL enters the Pico's firmware
loader when held at power-up; it is not the emulated PS button. A board marked
“Raspberry Pi Pico ©2020”, without a wireless antenna/shield, is consistent with
the original RP2040 Pico, but verify the chip marking and `RPI-RP2` drive before
using this UF2. This build targets `pico`, not Pico 2 or Pico W.

## Standalone seven-button controller (no Arduino or PC required)

The custom firmware already flashed to the Pico supports PS, X, O, and all four
directions. No firmware change or additional serial hardware is required for
these controls. Disconnect USB while wiring. Connect **GND / physical pin 3** to
the breadboard's common ground rail. Connect a normally-open momentary button
between each GPIO in the table above and this ground rail. Each button is
independent; pressing it connects only that GPIO to GND, and releasing opens it.
Internal pull-ups are enabled, so no external resistors or 3.3 V/5 V connections
are needed for the buttons. For four-legged tactile switches, check which two
contacts are actually disconnected until pressed; some pairs are permanently
joined internally.

Keep the Pico's micro-USB port connected to the PS4 during use. Try **X / GP6 /
physical pin 9** to acknowledge a shutdown warning. If the screen explicitly asks
for PS, press and release **PS / GP20 / physical pin 26**, then try X. A notification
appearing after a button press suggests the console is receiving something; it
does not establish that the controller has authenticated or been accepted at
the startup gate. The reported blue prohibition icon has not been positively
identified. If X/arrows work but PS cannot pass the startup gate, changing the
button wiring alone does not resolve that compatibility limitation.

## Diagnostic LED build

Download **`picoDS4-crashfix.uf2`** from this repository's
[Releases page](https://github.com/NotLatif/PicoUnoDS4/releases/latest) and flash
it the same way as above. It includes the UART bridge, the LED feedback below,
and the USB request fixes. Building it yourself produces the same features (see
[Build the custom Pico UART firmware](#build-the-custom-pico-uart-firmware)).
The latest image uses the original
Pico's onboard green LED (GP25). Button
indications take priority over the idle USB indication:

| LED behavior | Meaning |
|---|---|
| Slow blink: half a second on, half off | Firmware is running, but USB is unconfigured/suspended or no report has been queued recently |
| One short flash every two seconds | USB is configured and the firmware is regularly queuing gamepad reports |
| Solid while PS is held | Firmware detected PS and queued a report with PS held during this press |
| Rapid flashing while PS is held | The physical/processed PS input is detected, but a PS report has not been queued during this press |
| Repeated pairs of short flashes while another button is held | Firmware detects another button or direction |

For a clear test, hold only **GP20 / physical pin 26** to **GND / physical pin
28** for one second, then release. Solid light proves local PS detection and
report queuing; it does **not** prove console authentication, user assignment,
or that the PS4 accepted the PS button. A charge-only USB cable can still power
the firmware, so the idle USB indication matters too.

This build also forces the normal USB driver to PS4 mode. In stock GP2040-CE,
holding Cross during connection selects Switch mode, which can explain an
apparently working controller stopping after a reconnect with a button held.
The diagnostic build prevents that protocol change; the explicit configuration
mode remains available. The upstream board LED add-on is disabled so core 1
cannot overwrite the diagnostic LED patterns.

If a **3.3 V logic USB-to-UART adapter** becomes available, GP0 / physical pin 1
transmits a diagnostic line every second at **38400 baud, 8N1**. It includes USB
mount/suspend status, raw GP20 level, logical PS state, PS-report queuing, press
count and report count. The desktop UI displays this line on the adapter's
return link. Transmission is buffered without blocking the USB loop. An ordinary
USB cable is not a UART adapter, and RS-232 voltages must not be used.

The latest build also fixes two unauthenticated USB request paths in the pinned
PS4 driver. SET_REPORT authentication challenges are ignored safely when no auth
provider exists, rather than dereferencing a null pointer. Public calibration,
controller-definition and version feature reports are answered independently of
authentication, with lengths bounded by both the caller's buffer and the source
object. Authentication reset also tolerates a missing provider. These changes
prevent crashes/invalid replies; they do not supply authentication credentials.

`scripts/check_usb.py` can verify these public feature reports and send a
CRC-valid challenge to check that the no-provider path remains responsive. It
selects only a Linux hidraw device named GP2040-CE (PS4). Use it with this project's
unauthenticated firmware while the Pico is connected to the PC.

## USB and power wiring

Use a normal **USB-A to micro-USB data cable** from the PS4 to the Pico. USB data
is not available on arbitrary header GPIOs. Do not cut the cable if it fits.
Never connect both PC and PS4 to the same USB data pair or join their +5 V rails.

If repairing a cable is unavoidable, the USB 2.0 electrical connections are:

| USB-A signal | Micro-B signal |
|---|---|
| Pin 1, VBUS +5 V | Pin 1, VBUS |
| Pin 2, D− | Pin 2, D− |
| Pin 3, D+ | Pin 3, D+ |
| Pin 4, GND | Pin 5, GND |
| — | Pin 4, ID: leave unconnected |

Determine connector orientation from a connector drawing and verify continuity
while unplugged. Common red/white/green/black wire colours are not proof of the
signal. Keep D+/D− twisted and short, and insulate every joint. Do not connect USB
VBUS to a GPIO, `3V3`, or either UART signal. The standard cable powers the Pico
from the PS4; no second power connection is required.

## Arduino bridge: classic Uno R3 or Nano with ATmega328P

**Verify the Arduino model before using this section.** Other boards (Uno R4,
Mega, Leonardo, Micro, ESP-based boards, etc.) need different serial code or pin
choices. The supplied sketch is specifically for classic AVR Uno/Nano boards.

Upload `arduino/SerialBridge/SerialBridge.ino` to the Arduino. It receives USB
serial at 19200 baud (slower than the Pico link, so SoftwareSerial never drops bytes) and transmits at 38400 baud from digital pin **D8**. The
Arduino's USB cable stays connected to the PC. Close Arduino Serial Monitor
before opening the desktop controller. Opening serial may reset the Arduino;
allow two seconds for its bootloader.

The classic Uno/Nano outputs 5 V logic, which must be reduced for the Pico:

![Wiring: Uno D8 through a 1 kΩ / 2 kΩ divider to Pico GP1 (pin 2), Uno GND to Pico GND (pin 3) via the breadboard ground rail](docs/wiring.svg)

```text
PC USB ── Arduino
            D8 ── R1 = 1 kΩ ──┬── Pico GP1 / physical pin 2 (UART RX)
                              │
                         R2 = 2 kΩ
                              │
Arduino GND ──────────────────┴── Pico GND / physical pin 3

PS4 USB ── Pico micro-USB (power + controller data)
```

Two 1 kΩ resistors in series can make R2 = 2 kΩ. The divider gives about 3.33 V
from 5 V; 1.2 kΩ over 2.2 kΩ gives about 3.24 V. Check the resistor values and,
if available, measure the output before connecting the Pico. Do not connect D8
directly to the Pico. Leave Arduino 5 V/3.3 V/VIN, Pico VBUS/VSYS/3V3, Arduino D9,
and Pico GP0 disconnected from each other. Only signal and ground cross between
the boards. Avoid powering just the Arduino while driving an unpowered Pico:
connect the Pico to the powered PS4 first; disconnect the Arduino first.

This bridge is intentionally one-way. The UI can confirm that serial writes
succeed, but cannot confirm the Pico received them or that the PS4 accepted them.
For a **3.3 V logic** USB-to-UART adapter instead: adapter TX → Pico GP1/pin 2,
adapter RX ← Pico GP0/pin 1, GND ↔ Pico GND/pin 3, power pins disconnected. Select
**38400** baud in the UI for that adapter. The optional return link reports only
USB mounting, not authentication or acceptance by the startup screen.

## Desktop UI

For live PC control without an Arduino, a **3.3 V logic USB-to-UART adapter** can
use the existing firmware and UI as described above. A second USB device port
implemented with PIO is another possible hardware design, but is **not implemented
by the current image**. The pinned Pico-PIO-USB library contains a device-mode
example; integrating it requires a separate GPIO data pair, suitable series and
pull-up resistors, and a new firmware/PC transport. Do not connect a PC USB data
pair to the UART pins or join the PC and PS4 power rails.

Requires Python 3 and Tk. On Linux, install your distribution's Python Tk
package if `import tkinter` fails.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python pc/controller.py
```

Select the Arduino's serial port and **19200** baud, then Connect. Hold buttons
with the mouse or use the keyboard shortcuts shown in the window. `Tap PS` sends
a 250 ms press. Sliders control both analog sticks and trigger pressures. Escape,
losing window focus, or disconnecting releases all controls. The Pico discards
UART input after 300 ms without a valid full-state packet; physical buttons
continue to work. A busy PC or broken cable can therefore cause a safe release.

### Using an Xbox (or other) gamepad

On Linux the UI also reads a physical gamepad plugged into the PC (`pc/gamepad.py`,
no extra packages: it reads `/dev/input/event*` directly). It is picked up automatically,
re-found after unplugging, and works while the window is in the background. Untick
**Use gamepad** to ignore it. Gamepad, keyboard, mouse and sliders combine: buttons
add up, and for each stick axis whichever input is further from centre wins.

| Xbox | PS4 |
|---|---|
| A / B / X / Y | Cross / Circle / Square / Triangle |
| LB / RB | L1 / R1 |
| LT / RT (analog) | L2 / R2 pressure |
| View / Menu | Share / Options |
| Xbox button | PS |
| Stick clicks | L3 / R3 |
| D-pad, both sticks | D-pad, both sticks (6% centre deadzone) |

The touchpad has no Xbox equivalent by default; use the UI's Touchpad button, the T key,
or bind a controller button to it. Verified with a ThrustMaster XB1 Classic Controller on
the `xpad` driver.

**Share button acts as PS** (checkbox) turns every Share press, from any input, into PS:
useful when the console keeps asking for PS and the controller's Xbox button is not usable.

**Remap buttons…** opens a window listing every PS4 button with its controller input and
keyboard key. Click Bind and press the new button, D-pad direction, trigger (pulled past
half way) or key; Esc cancels. Each physical input drives one PS4 button, so binding it
elsewhere removes the old binding. LT/RT always also send analog L2/R2 pressure. Settings
(including the Share toggle) save immediately to `~/.config/picods4/settings.json`;
**Reset to defaults** restores the table above.

To inspect the UI without hardware or pyserial:

```sh
python3 pc/controller.py --demo
```

## Build the custom Pico UART firmware

The downloaded stock UF2 does not contain our additions. Build and flash the
custom image for the UI to control the Pico.

Host requirements: Python **3.12 or 3.13** (the pinned upstream protobuf toolchain
has binary packages for these versions; Python 3.14 can require a lengthy source build),
Node.js and npm (for the upstream configurator assets), CMake, a C/C++ host compiler,
make or Ninja, and an ARM embedded toolchain
(`arm-none-eabi-gcc`, `arm-none-eabi-g++`, newlib). Source preparation downloads
GP2040-CE v0.7.12, its exact USB submodule revisions, Pico SDK 2.1.1 and required
dependencies, ArduinoJson v6.21.2, and picotool 2.1.1. The build's protobuf
generator installs Python packages into its own virtual environment, so the first
build needs internet access. No git clone, checkout, submodule update, or commit
is required by this workflow.

```sh
python3 scripts/prepare.py
npm --prefix deps/gp2040/www ci
npm --prefix deps/gp2040/www run build
cmake -S deps/gp2040 -B build -G Ninja \
  -DPICO_SDK_PATH="$PWD/deps/pico-sdk" \
  -DPICO_BOARD=pico -DGP2040_BOARDCONFIG=PicoPC \
  -DPython3_EXECUTABLE="$(command -v python3.13)" \
  -DSKIP_SUBMODULES=ON -DSKIP_WEBBUILD=ON \
  -DFETCHCONTENT_SOURCE_DIR_ARDUINOJSON="$PWD/deps/arduinojson" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 2
```

Use the path to Python 3.12 instead if that is your installed version. If using a
portable ARM toolchain, also pass `-DPICO_TOOLCHAIN_PATH=/path/to/toolchain` (the
directory containing `bin/arm-none-eabi-gcc`). The local build used xPack ARM GCC
15.2.1 and Python 3.13; its compiler is installed under `deps/toolchain`, with
`/tmp/picods4-toolchain` retained as a compatibility symlink for the existing CMake cache.

Flash the resulting `build/*.uf2` using BOOTSEL as above. The custom board defaults
to PS4 Console mode with GP0/GP1 reserved for UART and the conflicting I2C display
disabled. GP20 remains the physical PS button. Saved settings from an earlier
GP2040-CE installation can override these defaults: if necessary, use GP2040-CE's
documented factory-reset procedure before flashing the custom build. A UF2 flash
normally preserves settings. Never erase the PS4 to troubleshoot this firmware.

To reapply edits to the integration header or board configuration, rerun
`python3 scripts/prepare.py`, then build again. It checks patch anchors and refuses
to overwrite unrelated downloaded source directories. The larger upstream source
tree remains in `deps/`, separate from this project's small integration files.

## Serial protocol and integration

Every 20 ms, the PC sends an 18-byte full-state frame:

| Bytes | Contents |
|---|---|
| 0–1 | Magic `A5 5A` |
| 2 | Version `01` |
| 3–4 | Little-endian button mask: Cross, Circle, Square, Triangle, L1, R1, L2, R2, Share, Options, L3, R3, PS, Touchpad |
| 5 | D-pad bits: up=1, down=2, left=4, right=8 |
| 6–13 | LX, LY, RX, RY: four little-endian uint16 values; center=32768, up/left=0 |
| 14–15 | L2 and R2 pressure, 0–255 |
| 16–17 | Little-endian CRC-16/CCITT-FALSE of bytes 2–15; init=FFFF, polynomial=1021 |

`firmware/pc_uart.h` applies CRC-checked state on core 0 before GP2040-CE's normal
SOCD processing and USB driver. A sliding parser recovers from corrupt/partial
frames, and the per-loop UART budget prevents garbage from starving USB work.
The Arduino forwards bytes without interpreting this protocol. The existing
upstream PS4 driver owns reports, descriptors, and any future authentication
configuration. No custom HID implementation or invented authentication replies
are used. Audio, motion sensing, touch coordinates, and rumble feedback are not
implemented by the PC UI.

## Verification status and references

An earlier custom build (`GP2040-CE_0.7.12_PicoPC.uf2`, not published) was successfully compiled,
checked for valid RP2040 UF2 family/address fields, and flashed onto the connected
Pico. After reboot, this Linux PC enumerated it as **GP2040-CE (PS4)** with USB
VID/PID `1532:0401` and joystick handler `js0`. The desktop UI initialized
successfully.

The published **`picoDS4-crashfix.uf2`** was also built, validated and
flashed. On the actual Pico, `scripts/check_usb.py` verified the 48-byte controller
definition, short and oversized GET_REPORT requests, reset without an auth
provider, and continued responsiveness after a CRC-valid authentication challenge.
Before this update, Linux also captured real PS-button down/up events while GP20
was grounded and released. These checks verify the local input and USB request
paths; a PS4 console retest is still required. The image's SHA-256 checksum is
listed on the release page.

The user subsequently identified the PC-versus-PS4 LED difference as a **cable
problem**: using the same working cable as the PC restored a PS-button input on
the PS4. The upstream USB-request guards remain valid robustness fixes, but have
not been established as the cause of that reported failure. The additional
early-startup LED experiment was removed and was never flashed to the Pico.

Hardware startup acceptance, authentication, and Arduino forwarding require an
actual console and the identified Arduino board. They must be verified before
claiming the two user requirements are fulfilled.

- [Raspberry Pi board layout, pinout and BOOTSEL documentation](https://www.raspberrypi.com/documentation/microcontrollers/pico-series.html)
- [GP2040-CE input/identification mode settings](https://gp2040-ce.info/web-configurator/menu-pages/settings/)
- [GP2040-CE console compatibility and authentication timeout](https://gp2040-ce.info/faq/faq-console-compatibility/)
- [Initial setup screen compatibility issue](https://github.com/OpenStickCommunity/GP2040-CE/issues/609)
- [Official GP2040-CE v0.7.12 release](https://github.com/OpenStickCommunity/GP2040-CE/releases/tag/v0.7.12)

Upstream GP2040-CE source and binaries retain their upstream licences and notices.
The archive preparation preserves those files. This project is not affiliated
with Sony, Raspberry Pi, Arduino, or the GP2040-CE maintainers.
