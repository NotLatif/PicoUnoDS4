# Third-party notices

The MIT license in `LICENSE` covers only this repository's own files
(`firmware/`, `scripts/`, `pc/`, `arduino/`, and the documentation).

The build scripts download the following projects at build time. Their source
is **not** included in this repository. Each keeps its own license, and any
firmware image (`.uf2`) built from them contains their code. Anyone
redistributing such an image must include these projects' license texts.

| Project | Version | License |
|---|---|---|
| [GP2040-CE](https://github.com/OpenStickCommunity/GP2040-CE) | v0.7.12 | MIT |
| [Raspberry Pi Pico SDK](https://github.com/raspberrypi/pico-sdk) | 2.1.1 | BSD-3-Clause |
| [TinyUSB](https://github.com/hathach/tinyusb) | as pinned by GP2040-CE / Pico SDK | MIT |
| [Pico-PIO-USB](https://github.com/sekigon-gonnoc/Pico-PIO-USB) | as pinned by GP2040-CE | MIT |
| [lwIP](https://savannah.nongnu.org/projects/lwip/) | as pinned by Pico SDK | BSD-3-Clause |
| [Mbed TLS](https://github.com/Mbed-TLS/mbedtls) | as pinned by Pico SDK | Apache-2.0 |
| [ArduinoJson](https://github.com/bblanchon/ArduinoJson) | v6.21.2 | MIT |
| [nanopb](https://github.com/nanopb/nanopb) | as bundled with GP2040-CE | zlib |
| [picotool](https://github.com/raspberrypi/picotool) | 2.1.1 (build tool only) | BSD-3-Clause |
| [pyserial](https://github.com/pyserial/pyserial) | 3.5 (PC side, installed via pip) | BSD-3-Clause |

GP2040-CE firmware images also embed its web configurator, which bundles
further open-source JavaScript packages under their own licenses. See the
GP2040-CE repository for those.

"PlayStation", "PS4" and "DUALSHOCK" are trademarks of Sony Interactive
Entertainment Inc. They are used here only to describe compatibility. This
project is not affiliated with or endorsed by Sony, Raspberry Pi, Arduino, or
the GP2040-CE maintainers. It contains no Sony authentication keys or code.
