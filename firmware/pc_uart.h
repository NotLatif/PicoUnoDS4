// Included in GP2040-CE's core-0 translation unit by scripts/prepare.py.
#pragma once
#include <cstring>
#include "hardware/uart.h"
#include "pico/stdlib.h"
#include "gamepad.h"
#include "tusb.h"

namespace pc_uart {
constexpr size_t packet_size = 18;
constexpr uint32_t timeout_ms = 300;
static uint8_t window[packet_size] = {};
static size_t used = 0;
static uint32_t last_packet = 0;
static bool received = false;
static GamepadState remote;

inline uint16_t le16(const uint8_t *p) {
    return uint16_t(p[0]) | (uint16_t(p[1]) << 8);
}

inline uint16_t crc16(const uint8_t *data, size_t size) {
    uint16_t crc = 0xffff;
    for (size_t i = 0; i < size; ++i) {
        crc ^= uint16_t(data[i]) << 8;
        for (unsigned bit = 0; bit < 8; ++bit)
            crc = (crc & 0x8000) ? uint16_t((crc << 1) ^ 0x1021) : uint16_t(crc << 1);
    }
    return crc;
}

inline void setup(Gamepad *gamepad) {
    uart_init(uart0, 38400);
    gpio_set_function(0, GPIO_FUNC_UART); // Pico TX (optional status output)
    gpio_set_function(1, GPIO_FUNC_UART); // Pico RX (commands)
    gpio_pull_up(1);                    // idle high with no cable
    uart_set_format(uart0, 8, 1, UART_PARITY_NONE);
    uart_set_hw_flow(uart0, false, false);
    gamepad->hasLeftAnalogStick = true;
    gamepad->hasRightAnalogStick = true;
    gamepad->hasAnalogTriggers = true;
}

inline void accept(const uint8_t *p, uint32_t now) {
    remote.buttons = le16(p + 3) & 0x3fff;
    remote.dpad = p[5] & 15;
    if ((remote.dpad & 3) == 3) remote.dpad &= ~3;
    if ((remote.dpad & 12) == 12) remote.dpad &= ~12;
    remote.lx = le16(p + 6);
    remote.ly = le16(p + 8);
    remote.rx = le16(p + 10);
    remote.ry = le16(p + 12);
    remote.lt = p[14];
    remote.rt = p[15];
    if (remote.lt) remote.buttons |= GAMEPAD_MASK_L2;
    if (remote.rt) remote.buttons |= GAMEPAD_MASK_R2;
    received = true;
    last_packet = now;
}

inline void apply(Gamepad *gamepad) {
    const uint32_t now = to_ms_since_boot(get_absolute_time());
    // Bound UART work so even continuous garbage cannot starve the USB task.
    for (unsigned count = 0; count < 64 && uart_is_readable(uart0); ++count) {
        window[used++] = uint8_t(uart_getc(uart0));
        if (used == packet_size) {
            if (window[0] == 0xa5 && window[1] == 0x5a && window[2] == 1 &&
                crc16(window + 2, 14) == le16(window + 16)) {
                accept(window, now);
                used = 0;
            } else {
                memmove(window, window + 1, packet_size - 1);
                used = packet_size - 1;
            }
        }
    }
    if (received && uint32_t(now - last_packet) <= timeout_ms) {
        gamepad->state.buttons |= remote.buttons;
        gamepad->state.dpad |= remote.dpad;
        gamepad->state.lx = remote.lx;
        gamepad->state.ly = remote.ly;
        gamepad->state.rx = remote.rx;
        gamepad->state.ry = remote.ry;
        gamepad->state.lt = remote.lt;
        gamepad->state.rt = remote.rt;
    }
    // Gamepad::read() resets the state each loop: stale UART presses disappear.
}
} // namespace pc_uart
