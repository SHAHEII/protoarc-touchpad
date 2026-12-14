# SPDX-License-Identifier: GPL-3.0-or-later
"""Pure translations from TouchpadSettings to Plasma, GNOME, X11, Sway, and Hyprland."""

from __future__ import annotations

import json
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


# Hyprland's deviceNameToInternalString: lowercase, spaces become dashes.
HYPRLAND_DEVICE_SLUG = "protoarc-t1-plus-touchpad"
HYPRLAND_REQUIRE = 'require("protoarc_touchpad")'


def hyprland_device_name_from_json(payload: str) -> str | None:
    """Pick the ProtoArc name from `hyprctl devices -j`. Touchpads are listed under mice."""
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    for key in ("mice", "touchpads"):
        devices = data.get(key) or []
        if not isinstance(devices, list):
            continue
        for device in devices:
            if not isinstance(device, dict):
                continue
            name = str(device.get("name") or "")
            if "protoarc" in name.casefold():
                return name
    return None


def _lua_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def hyprland_lua(settings: TouchpadSettings, device_name: str = HYPRLAND_DEVICE_SLUG) -> str:
    """One `hl.device` call. Hyprland 0.51+ does not read a hyprlang `device { }` block.

    Field names are the DEVICE_FIELDS spellings (`tap_to_click`, not `tap-to-click`).
    `drag_lock` is an int 0..2. `sensitivity` is libinput accel speed, not scroll_factor.
    Natural scroll is set on this device only, never on the global mouse option.
    """
    scroll = {
        "twofinger": "2fg",
        "edge": "edge",
        "button": "on_button_down",
        "none": "no_scroll",
    }.get(settings.scroll_method, "2fg")
    profile = "flat" if settings.accel_profile == "flat" else "adaptive"
    speed = max(-1.0, min(1.0, float(settings.accel_speed)))
    drag_lock = 1 if settings.tap_drag_lock else 0
    lines = [
        "hl.device({",
        f"    name = {_lua_string(device_name)},",
        f"    sensitivity = {speed:.3f},",
        f"    accel_profile = {_lua_string(profile)},",
        f"    natural_scroll = {_kbool(settings.natural_scroll)},",
        f"    tap_to_click = {_kbool(settings.tap_to_click)},",
        f"    tap_and_drag = {_kbool(settings.tap_and_drag)},",
        f"    drag_lock = {drag_lock},",
        f"    disable_while_typing = {_kbool(settings.disable_while_typing)},",
        f"    left_handed = {_kbool(settings.left_handed)},",
        f"    middle_button_emulation = {_kbool(settings.middle_emulation)},",
        f"    scroll_method = {_lua_string(scroll)},",
        f"    clickfinger_behavior = {_kbool(settings.click_method == 'clickfinger')},",
        "})",
    ]
    return "\n".join(lines)


def hyprland_module(settings: TouchpadSettings, device_name: str = HYPRLAND_DEVICE_SLUG) -> str:
    return (
        "-- Generated by ProtoArc Touchpad. Loaded from hyprland.lua.\n"
        "-- Pointer speed is sensitivity. Natural scroll is set on this pad only.\n"
        + hyprland_lua(settings, device_name)
        + "\n"
    )


def ensure_hyprland_require(text: str) -> str:
    """Append the ProtoArc require once. Existing requires are left in place."""
    if HYPRLAND_REQUIRE in text or "require('protoarc_touchpad')" in text:
        return text
    suffix = (
        "\n-- protoarc-touchpad: re-apply the T1 Plus when Hyprland loads its config\n"
        f"{HYPRLAND_REQUIRE}\n"
    )
    if text and not text.endswith("\n"):
        text += "\n"
    return text + suffix


def hyprland_snippet(settings: TouchpadSettings) -> str:
    """Compatibility name. The text is Lua, not a hyprlang device block."""
    return hyprland_module(settings)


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
        "KDE Plasma and GNOME apply these directly. Sway gets a config snippet. Hyprland 0.51 and newer uses hl.device.",
        "",
    ]
    return "\n".join(lines)
