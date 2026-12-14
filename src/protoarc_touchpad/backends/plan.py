# SPDX-License-Identifier: GPL-3.0-or-later
"""Pure translations from TouchpadSettings to Plasma, GNOME, X11, Sway, and Hyprland."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from protoarc_touchpad.constants import (
    ACCEL_ADAPTIVE,
    ACCEL_FLAT,
    CLICK_AREAS,
    CLICK_CLICKFINGER,
    KERNEL_NAME,
    PLASMA_PRODUCT_IDS,
    PROP_ACCEL,
    PROP_ACCEL_PROFILE,
    PROP_CLICK_METHOD,
    PROP_DWT,
    PROP_HSCROLL,
    PROP_LEFT,
    PROP_MIDDLE,
    PROP_NATURAL,
    PROP_SCROLL_METHOD,
    PROP_TAPPING,
    PROP_TAPPING_BUTTON_MAP,
    PROP_TAPPING_DRAG,
    PROP_TAPPING_DRAG_LOCK,
    SCROLL_BUTTON,
    SCROLL_EDGE,
    SCROLL_NO,
    SCROLL_TWO_FINGER,
    VID_DECIMAL,
)
from protoarc_touchpad.models import TouchpadSettings

GNOME_SCHEMA = "org.gnome.desktop.peripherals.touchpad"


@dataclass(frozen=True)
class XiProperty:
    name: str
    type_name: str  # INTEGER (8-bit) or FLOAT (32-bit)
    data: bytes
    count: int


def _bool_byte(value: bool) -> int:
    return 1 if value else 0


def _kbool(value: bool) -> str:
    return "true" if value else "false"


def scroll_bits(method: str) -> bytes:
    two = edge = button = 0
    if method == "twofinger":
        two = 1
    elif method == "edge":
        edge = 1
    elif method == "button":
        button = 1
    return bytes((two, edge, button))


def click_bits(method: str) -> bytes:
    if method == "clickfinger":
        return bytes((0, 1))
    return bytes((1, 0))


def tap_map_bits(tap_map: str) -> bytes:
    if tap_map == "lmr":
        return bytes((0, 1))
    return bytes((1, 0))


def accel_profile_bits(profile: str) -> bytes:
    # Order is adaptive, flat. Exactly one is set.
    if profile == "flat":
        return bytes((0, 1))
    return bytes((1, 0))


def x11_properties(settings: TouchpadSettings) -> list[XiProperty]:
    integer = "INTEGER"
    flags = [
        (PROP_TAPPING, bytes((_bool_byte(settings.tap_to_click),))),
        (PROP_TAPPING_DRAG, bytes((_bool_byte(settings.tap_and_drag),))),
        (PROP_TAPPING_DRAG_LOCK, bytes((_bool_byte(settings.tap_drag_lock),))),
        (PROP_TAPPING_BUTTON_MAP, tap_map_bits(settings.tap_button_map)),
        (PROP_NATURAL, bytes((_bool_byte(settings.natural_scroll),))),
        (PROP_HSCROLL, bytes((_bool_byte(settings.horizontal_scroll),))),
        (PROP_SCROLL_METHOD, scroll_bits(settings.scroll_method)),
        (PROP_CLICK_METHOD, click_bits(settings.click_method)),
        (PROP_MIDDLE, bytes((_bool_byte(settings.middle_emulation),))),
        (PROP_LEFT, bytes((_bool_byte(settings.left_handed),))),
        (PROP_DWT, bytes((_bool_byte(settings.disable_while_typing),))),
        (PROP_ACCEL_PROFILE, accel_profile_bits(settings.accel_profile)),
    ]
    props = [XiProperty(name, integer, data, len(data)) for name, data in flags]
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    props.append(XiProperty(PROP_ACCEL, "FLOAT", struct.pack("=f", speed), 1))
    return props


def plasma_scroll_method(method: str) -> int:
    return {
        "twofinger": SCROLL_TWO_FINGER,
        "edge": SCROLL_EDGE,
        "button": SCROLL_BUTTON,
        "none": SCROLL_NO,
    }.get(method, SCROLL_TWO_FINGER)


def plasma_click_method(method: str) -> int:
    if method == "clickfinger":
        return CLICK_CLICKFINGER
    return CLICK_AREAS


def plasma_profile(profile: str) -> int:
    if profile == "flat":
        return ACCEL_FLAT
    return ACCEL_ADAPTIVE


def plasma_keys(settings: TouchpadSettings) -> dict[str, str]:
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    return {
        "Enabled": "true",
        "TapToClick": _kbool(settings.tap_to_click),
        "TapAndDrag": _kbool(settings.tap_and_drag),
        "TapDragLock": _kbool(settings.tap_drag_lock),
        "LmrTapButtonMap": _kbool(settings.tap_button_map == "lmr"),
        "NaturalScroll": _kbool(settings.natural_scroll),
        "ScrollMethod": str(plasma_scroll_method(settings.scroll_method)),
        "ClickMethod": str(plasma_click_method(settings.click_method)),
        "MiddleButtonEmulation": _kbool(settings.middle_emulation),
        "LeftHanded": _kbool(settings.left_handed),
        "DisableWhileTyping": _kbool(settings.disable_while_typing),
        "PointerAcceleration": f"{speed:.3f}",
        "PointerAccelerationProfile": str(plasma_profile(settings.accel_profile)),
    }


def plasma_group_name(product: int, device_name: str = KERNEL_NAME, vendor: int = VID_DECIMAL) -> str:
    # The brackets are part of how KConfig nests groups. The section parser stores the
    # inside of the outer brackets, so the name still contains ']['.
    return f"Libinput][{vendor}][{product}][{device_name}"


def plasma_sections(
    settings: TouchpadSettings,
    device_names: list[str] | None = None,
    products: tuple[int, ...] = PLASMA_PRODUCT_IDS,
) -> dict[str, dict[str, str]]:
    names = device_names or [KERNEL_NAME]
    keys = plasma_keys(settings)
    sections: dict[str, dict[str, str]] = {}
    for name in names:
        for product in products:
            sections[plasma_group_name(product, name)] = dict(keys)
    return sections


def kwin_dbus_properties(settings: TouchpadSettings) -> dict[str, object]:
    """Properties on org.kde.KWin.InputDevice. Only the desired option is set true.

    KWin treats a false click-method or accel-profile as "enable the other one".
    Scroll is different: setting the active method false selects no scrolling.
    """
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    props: dict[str, object] = {
        "tapToClick": settings.tap_to_click,
        "tapAndDrag": settings.tap_and_drag,
        "tapDragLock": settings.tap_drag_lock,
        "lmrTapButtonMap": settings.tap_button_map == "lmr",
        "naturalScroll": settings.natural_scroll,
        "middleEmulation": settings.middle_emulation,
        "leftHanded": settings.left_handed,
        "disableWhileTyping": settings.disable_while_typing,
        "pointerAcceleration": speed,
    }
    if settings.click_method == "clickfinger":
        props["clickMethodClickfinger"] = True
    else:
        props["clickMethodAreas"] = True
    if settings.accel_profile == "flat":
        props["pointerAccelerationProfileFlat"] = True
    else:
        props["pointerAccelerationProfileAdaptive"] = True
    if settings.scroll_method == "twofinger":
        props["scrollTwoFinger"] = True
    elif settings.scroll_method == "edge":
        props["scrollEdge"] = True
    elif settings.scroll_method == "button":
        props["scrollOnButtonDown"] = True
    else:
        props["scrollTwoFinger"] = False
        props["scrollEdge"] = False
        props["scrollOnButtonDown"] = False
    return props


def _gset(key: str, value: str) -> list[str]:
    return ["gsettings", "set", GNOME_SCHEMA, key, value]


def gnome_commands(settings: TouchpadSettings) -> list[list[str]]:
    click = "fingers" if settings.click_method == "clickfinger" else "areas"
    profile = "flat" if settings.accel_profile == "flat" else "adaptive"
    two = "true" if settings.scroll_method == "twofinger" else "false"
    edge = "true" if settings.scroll_method == "edge" else "false"
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    pairs = [
        ("tap-to-click", _kbool(settings.tap_to_click)),
        ("tap-and-drag", _kbool(settings.tap_and_drag)),
        ("tap-and-drag-lock", _kbool(settings.tap_drag_lock)),
        ("natural-scroll", _kbool(settings.natural_scroll)),
        ("two-finger-scrolling-enabled", two),
        ("edge-scrolling-enabled", edge),
        ("click-method", click),
        ("left-handed", "left" if settings.left_handed else "right"),
        ("disable-while-typing", _kbool(settings.disable_while_typing)),
        ("speed", f"{speed:.3f}"),
        ("accel-profile", profile),
    ]
    return [_gset(key, value) for key, value in pairs]


def _enabled(value: bool) -> str:
    return "enabled" if value else "disabled"


def sway_snippet(settings: TouchpadSettings) -> str:
    click = "clickfinger" if settings.click_method == "clickfinger" else "button_areas"
    scroll = {
        "twofinger": "two_finger",
        "edge": "edge",
        "button": "on_button_down",
        "none": "none",
    }.get(settings.scroll_method, "two_finger")
    profile = "flat" if settings.accel_profile == "flat" else "adaptive"
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    identifier = "1256:28705:ProtoArc_T1_Plus_Touchpad"
    lines = [
        "# Generated by ProtoArc Touchpad. Add this to your Sway config:",
        "#   include ~/.config/protoarc-touchpad/sway-input.conf",
        "# Confirm the identifier with: swaymsg -t get_inputs",
        f'input "{identifier}" {{',
        f"    tap {_enabled(settings.tap_to_click)}",
        f"    drag {_enabled(settings.tap_and_drag)}",
        f"    drag_lock {_enabled(settings.tap_drag_lock)}",
        "    tap_button_map lmr" if settings.tap_button_map == "lmr" else "    tap_button_map lrm",
        f"    natural_scroll {_enabled(settings.natural_scroll)}",
        f"    scroll_method {scroll}",
        f"    click_method {click}",
        f"    middle_emulation {_enabled(settings.middle_emulation)}",
        f"    left_handed {_enabled(settings.left_handed)}",
        f"    dwt {_enabled(settings.disable_while_typing)}",
        f"    accel_profile {profile}",
        f"    pointer_accel {speed:.3f}",
        "}",
        "",
    ]
    return "\n".join(lines)


def hyprland_snippet(settings: TouchpadSettings) -> str:
    scroll = {
        "twofinger": "2fg",
        "edge": "edge",
        "button": "on_button_down",
        "none": "no_scroll",
    }.get(settings.scroll_method, "2fg")
    profile = "flat" if settings.accel_profile == "flat" else "adaptive"
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    clickfinger = "true" if settings.click_method == "clickfinger" else "false"
    lines = [
        "# Generated by ProtoArc Touchpad.",
        "# Confirm the device name with: hyprctl devices",
        "# Then include this file from hyprland.conf, or paste the device block.",
        "device {",
        "    name = protoarc-t1-plus-touchpad",
        f"    sensitivity = {speed:.3f}",
        f"    accel_profile = {profile}",
        f"    natural_scroll = {_kbool(settings.natural_scroll)}",
        f"    tap-to-click = {_kbool(settings.tap_to_click)}",
        f"    tap-and-drag = {_kbool(settings.tap_and_drag)}",
        f"    drag_lock = {_kbool(settings.tap_drag_lock)}",
        f"    disable_while_typing = {_kbool(settings.disable_while_typing)}",
        f"    left_handed = {_kbool(settings.left_handed)}",
        f"    middle_button_emulation = {_kbool(settings.middle_emulation)}",
        f"    scroll_method = {scroll}",
        f"    clickfinger_behavior = {clickfinger}",
        "}",
        "",
    ]
    return "\n".join(lines)


def generic_snippet(settings: TouchpadSettings) -> str:
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    lines = [
        "ProtoArc T1 Plus touchpad settings",
        "This Wayland compositor does not let an unprivileged app set libinput properties.",
        "Paste the equivalent into the compositor's input configuration.",
        "",
        f"tap-to-click: {settings.tap_to_click}",
        f"tap-and-drag: {settings.tap_and_drag}",
        f"tap-drag-lock: {settings.tap_drag_lock}",
        f"tap-button-map: {settings.tap_button_map}",
        f"natural-scroll: {settings.natural_scroll}",
        f"horizontal-scroll: {settings.horizontal_scroll}",
        f"scroll-method: {settings.scroll_method}",
        f"click-method: {settings.click_method}",
        f"middle-emulation: {settings.middle_emulation}",
        f"left-handed: {settings.left_handed}",
        f"disable-while-typing: {settings.disable_while_typing}",
        f"pointer-speed: {speed:.3f}",
        f"accel-profile: {settings.accel_profile}",
        "",
        "KDE Plasma and GNOME apply these directly. Sway and Hyprland get a ready-made snippet.",
        "",
    ]
    return "\n".join(lines)
