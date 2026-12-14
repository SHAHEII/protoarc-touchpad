# SPDX-License-Identifier: GPL-3.0-or-later
"""Identity of the ProtoArc T1 Plus. Do not treat the BlueZ appearance as authoritative."""

from __future__ import annotations

# Bluetooth LE HID-over-GATT. USB-C on this pad is charge-only.
BT_NAME = "ProtoArc T1 Plus"
KERNEL_NAME = "ProtoArc T1 Plus Touchpad"

# HID bus Bluetooth (Bus=0005). The VID is Samsung's; the pad is not a Samsung keyboard.
BUS_BLUETOOTH = 0x0005
VID = 0x04E8
PID = 0x7021
VERSION = 0x0125

# Decimal forms KWin writes into kcminputrc group names.
VID_DECIMAL = VID  # 1256
PID_DECIMAL = PID  # 28705
# Xorg on the reference machine reported product 0 for this pad. Plasma matches either group.
PLASMA_PRODUCT_IDS = (0, PID_DECIMAL)

# BlueZ reports a keyboard appearance and icon. The kernel still creates a touchpad.
APPEARANCE_KEYBOARD = 0x03C1
ICON_KEYBOARD = "input-keyboard"

HID_UUID = "00001812-0000-1000-8000-00805f9b34fb"
BATTERY_UUID = "0000180f-0000-1000-8000-00805f9b34fb"

# INPUT_PROP_POINTER (bit 0) + INPUT_PROP_BUTTONPAD (bit 2) = 5.
EXPECTED_INPUT_PROP = 0x5

# Physical size reported by udev on the reference kernel. Informational.
SIZE_MM = (160, 100)

# libinput XI property names (xf86-input-libinput).
PROP_TAPPING = "libinput Tapping Enabled"
PROP_TAPPING_DRAG = "libinput Tapping Drag Enabled"
PROP_TAPPING_DRAG_LOCK = "libinput Tapping Drag Lock Enabled"
PROP_TAPPING_BUTTON_MAP = "libinput Tapping Button Mapping Enabled"
PROP_NATURAL = "libinput Natural Scrolling Enabled"
PROP_HSCROLL = "libinput Horizontal Scroll Enabled"
PROP_SCROLL_METHOD = "libinput Scroll Method Enabled"
PROP_CLICK_METHOD = "libinput Click Method Enabled"
PROP_MIDDLE = "libinput Middle Emulation Enabled"
PROP_LEFT = "libinput Left Handed Enabled"
PROP_DWT = "libinput Disable While Typing Enabled"
PROP_ACCEL = "libinput Accel Speed"
PROP_ACCEL_PROFILE = "libinput Accel Profile Enabled"

# libinput enum values stored by KWin in kcminputrc.
SCROLL_NO = 0
SCROLL_TWO_FINGER = 1
SCROLL_EDGE = 2
SCROLL_BUTTON = 4
CLICK_NONE = 0
CLICK_AREAS = 1
CLICK_CLICKFINGER = 2
ACCEL_FLAT = 1
ACCEL_ADAPTIVE = 2
