// For classic AVR Uno R3 / Nano (ATmega328P) ONLY.
// USB Serial -> software UART on D8. No return link is required.
// D8 is 5 V: use the resistor divider in README.md before connecting to Pico!
#include <SoftwareSerial.h>

SoftwareSerial picoLink(9, 8); // unused RX, TX

// USB side runs at 19200, slower than the 38400 link to the Pico. SoftwareSerial
// disables interrupts for ~260 us per transmitted byte; at 115200 incoming bytes
// (one per 87 us) overran the hardware UART and were silently dropped.
void setup() {
  Serial.begin(19200);
  picoLink.begin(38400);
  picoLink.stopListening(); // transmit only, no RX interrupts
}

void loop() {
  while (Serial.available()) {
    picoLink.write(static_cast<uint8_t>(Serial.read()));
  }
}

