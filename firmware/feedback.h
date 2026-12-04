// Diagnostics for the original Pico's onboard GP25 LED and optional UART.
#pragma once
#include <cstdio>
#include <cstring>
#include "gamepad.h"
#include "hardware/uart.h"
#include "pico/stdlib.h"
#include "tusb.h"

namespace feedback {
static uint32_t last_report_ms = 0;
static uint32_t last_status_ms = 0;
static uint32_t report_count = 0;
static uint32_t ps_press_count = 0;
static bool previous_ps = false;
static bool ps_report_queued = false;
static char tx_buffer[180] = {};
static size_t tx_offset = 0, tx_length = 0;

inline void setup() {
    gpio_init(25);
    gpio_set_dir(25, GPIO_OUT);
    gpio_put(25, 1);
}

inline void update(Gamepad *gamepad, bool report_queued) {
    const uint32_t now = to_ms_since_boot(get_absolute_time());
    const bool ps = gamepad->pressedA1();
    const bool raw_ps = !gpio_get(20);
    if (ps && !previous_ps) {
        ++ps_press_count;
        ps_report_queued = false;
    }
    if (!ps) ps_report_queued = false;
    if (report_queued) {
        ++report_count;
        last_report_ms = now;
        if (ps) ps_report_queued = true;
    }
    previous_ps = ps;
    const bool active_usb = tud_mounted() && !tud_suspended() &&
                            report_count && uint32_t(now - last_report_ms) < 500;
    bool led;
    if (ps || raw_ps) {
        // Solid proves a PS-down report was queued this press, not console acceptance.
        led = ps && ps_report_queued ? true : (now % 250 < 125);
    } else if (gamepad->state.buttons || gamepad->state.dpad) {
        const uint32_t phase = now % 1000;
        led = phase < 80 || (phase >= 160 && phase < 240);
    } else if (active_usb) {
        led = now % 2000 < 100;
    } else {
        led = now % 1000 < 500;
    }
    gpio_put(25, led);
    if (uint32_t(now - last_status_ms) >= 1000) {
        char status[180];
        const int length = snprintf(status, sizeof(status),
            "PICO_DS4 usb=%s suspended=%u ps_raw=%u ps=%u ps_queued=%u "
            "presses=%lu reports=%lu buttons=%lx dpad=%x auth=none\n",
            tud_mounted() ? "mounted" : "unmounted", unsigned(tud_suspended()),
            unsigned(raw_ps), unsigned(ps), unsigned(ps_report_queued),
            static_cast<unsigned long>(ps_press_count),
            static_cast<unsigned long>(report_count),
            static_cast<unsigned long>(gamepad->state.buttons), unsigned(gamepad->state.dpad));
        // Telemetry is optional; write only if the hardware FIFO can take it
        // without blocking the USB loop. Send one character per loop below.
        last_status_ms = now;
        // Small software TX queue is replaced once per second, never waited on.
        if (tx_offset == tx_length && length > 0 && size_t(length) < sizeof(status)) {
            memcpy(tx_buffer, status, size_t(length));
            tx_offset = 0;
            tx_length = size_t(length);
        }
    }
}

inline void transmit() {
    if (tx_offset < tx_length && uart_is_writable(uart0))
        uart_putc_raw(uart0, tx_buffer[tx_offset++]);
}
} // namespace feedback
