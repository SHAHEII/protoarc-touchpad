# SPDX-License-Identifier: GPL-3.0-or-later
import struct
from pathlib import Path

from protoarc_touchpad.backends.plan import (
    gnome_commands,
    hyprland_snippet,
    kwin_dbus_properties,
    plasma_group_name,
    plasma_sections,
    sway_snippet,
    x11_properties,
)
from protoarc_touchpad.backends.plasma import write_kcminputrc
from protoarc_touchpad.constants import (
    PROP_ACCEL,
    PROP_CLICK_METHOD,
    PROP_SCROLL_METHOD,
    PROP_TAPPING,
    PROP_TAPPING_BUTTON_MAP,
)
from protoarc_touchpad.iniutil import update_sections
from protoarc_touchpad.models import SessionInfo, TouchpadSettings
from protoarc_touchpad.session import backend_ids, gesture_help


def _by_name(props):
    return {item.name: item for item in props}


def test_x11_property_bytes_match_the_working_setup():
    props = _by_name(x11_properties(TouchpadSettings()))
    assert props[PROP_TAPPING].data == b"\x01"
    assert props[PROP_SCROLL_METHOD].data == bytes((1, 0, 0))
    assert props[PROP_CLICK_METHOD].data == bytes((1, 0))
    assert props[PROP_TAPPING_BUTTON_MAP].data == bytes((1, 0))
    assert props[PROP_ACCEL].data == struct.pack("=f", 0.0)
    clickfinger = TouchpadSettings(click_method="clickfinger", tap_button_map="lmr", scroll_method="edge")
    alt = _by_name(x11_properties(clickfinger))
    assert alt[PROP_CLICK_METHOD].data == bytes((0, 1))
    assert alt[PROP_TAPPING_BUTTON_MAP].data == bytes((0, 1))
    assert alt[PROP_SCROLL_METHOD].data == bytes((0, 1, 0))


def test_plasma_groups_cover_product_zero_and_7021(tmp_path: Path):
    sections = plasma_sections(TouchpadSettings())
    assert plasma_group_name(0) in sections
    assert plasma_group_name(0x7021) in sections
    keys = sections[plasma_group_name(28705)]
    assert keys["TapToClick"] == "true"
    assert keys["NaturalScroll"] == "true"
    assert keys["LmrTapButtonMap"] == "false"
    assert keys["ScrollMethod"] == "1"
    assert keys["ClickMethod"] == "1"
    assert keys["PointerAcceleration"] == "0.000"
    assert keys["PointerAccelerationProfile"] == "2"
    existing = (
        "[Mouse]\n"
        "Acceleration=1\n"
        "\n"
        "[Libinput][2][10][SynPS/2 Synaptics TouchPad]\n"
        "TapToClick=false\n"
    )
    path = tmp_path / "kcminputrc"
    path.write_text(existing, encoding="utf-8")
    write_kcminputrc(TouchpadSettings(click_method="clickfinger"), path)
    text = path.read_text(encoding="utf-8")
    assert "[Mouse]" in text
    assert "Acceleration=1" in text
    assert "TapToClick=false" in text
    assert "[Libinput][1256][28705][ProtoArc T1 Plus Touchpad]" in text
    assert "[Libinput][1256][0][ProtoArc T1 Plus Touchpad]" in text
    assert "ClickMethod=2" in text
    dbus = kwin_dbus_properties(TouchpadSettings())
    assert dbus["clickMethodAreas"] is True
    assert "clickMethodClickfinger" not in dbus
    assert dbus["scrollTwoFinger"] is True


def test_ini_round_trip_keeps_unknown_keys():
    original = "[Libinput][1256][28705][ProtoArc T1 Plus Touchpad]\nScrollFactor=1.5\nTapToClick=false\n"
    updated = update_sections(original, {plasma_group_name(28705): {"TapToClick": "true", "NaturalScroll": "true"}})
    assert "ScrollFactor=1.5" in updated
    assert "TapToClick=true" in updated
    assert "NaturalScroll=true" in updated


def test_gnome_and_snippets():
    commands = gnome_commands(TouchpadSettings())
    flat = [" ".join(part) for part in commands]
    assert any(item.endswith("tap-to-click true") for item in flat)
    assert any(item.endswith("left-handed right") for item in flat)
    assert any("click-method areas" in item for item in flat)
    assert any("natural-scroll true" in item for item in flat)
    sway = sway_snippet(TouchpadSettings())
    assert 'input "1256:28705:ProtoArc_T1_Plus_Touchpad"' in sway
    assert "tap enabled" in sway
    assert "click_method button_areas" in sway
    hypr = hyprland_snippet(TouchpadSettings(click_method="clickfinger", accel_profile="flat"))
    assert "clickfinger_behavior = true" in hypr
    assert "accel_profile = flat" in hypr


def test_backend_selection_and_x11_gesture_wording():
    def session(**kwargs):
        base = dict(session_type="x11", desktop="", desktops=(), display=":0", wayland_display="")
        base.update(kwargs)
        return SessionInfo(**base)

    kde_x11 = session(desktop="KDE", desktops=("KDE",))
    assert backend_ids(kde_x11) == ["plasma", "x11"]
    assert backend_ids(session(session_type="wayland", desktop="KDE", desktops=("KDE",), wayland_display="wayland-0")) == [
        "plasma"
    ]
    gnome = session(session_type="wayland", desktop="ubuntu:GNOME", desktops=("UBUNTU", "GNOME"), wayland_display="wayland-0")
    assert backend_ids(gnome) == ["gnome"]
    sway = session(session_type="wayland", desktop="sway", desktops=("SWAY",), wayland_display="wayland-1")
    assert backend_ids(sway) == ["sway"]
    other = session(session_type="wayland", desktop="river", desktops=("RIVER",), wayland_display="wayland-1")
    assert backend_ids(other) == ["unsupported-wayland"]
    help_text = gesture_help(kde_x11, False)
    assert "does not provide the XGesture extension" in help_text
    assert "still apply" in help_text
