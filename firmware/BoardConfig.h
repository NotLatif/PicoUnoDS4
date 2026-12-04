#pragma once
#include "enums.pb.h"
#include "class/hid/hid.h"
#define BOARD_CONFIG_LABEL "Pico PC UART"
#define DEFAULT_INPUT_MODE INPUT_MODE_PS4
#define DEFAULT_PS4CONTROLLER_TYPE PS4_CONTROLLER
// Console mode is required for direct PS4 use. Remote/Emulation is for PC clients.
#define DEFAULT_PS4_ID_MODE PS4_ID_CONSOLE
#define DEFAULT_PS4AUTHENTICATION_TYPE INPUT_MODE_AUTH_TYPE_NONE
#define GPIO_PIN_00 GpioAction::ASSIGNED_TO_ADDON
#define GPIO_PIN_01 GpioAction::ASSIGNED_TO_ADDON
#define GPIO_PIN_02 GpioAction::BUTTON_PRESS_UP
#define GPIO_PIN_03 GpioAction::BUTTON_PRESS_DOWN
#define GPIO_PIN_04 GpioAction::BUTTON_PRESS_RIGHT
#define GPIO_PIN_05 GpioAction::BUTTON_PRESS_LEFT
#define GPIO_PIN_06 GpioAction::BUTTON_PRESS_B1
#define GPIO_PIN_07 GpioAction::BUTTON_PRESS_B2
#define GPIO_PIN_11 GpioAction::BUTTON_PRESS_B4
#define GPIO_PIN_20 GpioAction::BUTTON_PRESS_A1
// UART occupies GP0/GP1. Do not enable the stock Pico's I2C display there.
#define I2C0_ENABLED 0
#define I2C1_ENABLED 0
#define HAS_I2C_DISPLAY 0
#define TURBO_ENABLED 0
// Required upstream keyboard-mode defaults (not used by PS4 mode).
#define KEY_DPAD_UP HID_KEY_ARROW_UP
#define KEY_DPAD_DOWN HID_KEY_ARROW_DOWN
#define KEY_DPAD_RIGHT HID_KEY_ARROW_RIGHT
#define KEY_DPAD_LEFT HID_KEY_ARROW_LEFT
#define KEY_BUTTON_B1 HID_KEY_SHIFT_LEFT
#define KEY_BUTTON_B2 HID_KEY_Z
#define KEY_BUTTON_B3 HID_KEY_CONTROL_LEFT
#define KEY_BUTTON_B4 HID_KEY_ALT_LEFT
#define KEY_BUTTON_L1 HID_KEY_C
#define KEY_BUTTON_R1 HID_KEY_SPACE
#define KEY_BUTTON_L2 HID_KEY_V
#define KEY_BUTTON_R2 HID_KEY_X
#define KEY_BUTTON_S1 HID_KEY_5
#define KEY_BUTTON_S2 HID_KEY_1
#define KEY_BUTTON_L3 HID_KEY_EQUAL
#define KEY_BUTTON_R3 HID_KEY_MINUS
#define KEY_BUTTON_A1 HID_KEY_9
#define KEY_BUTTON_A2 HID_KEY_F2
#define KEY_BUTTON_FN -1

