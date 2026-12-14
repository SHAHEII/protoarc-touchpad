# SPDX-License-Identifier: GPL-3.0-or-later
"""Write compositor snippets. Sway and Hyprland have no D-Bus settings API for libinput."""

from __future__ import annotations

import os
from pathlib import Path

from protoarc_touchpad.backends.plan import generic_snippet, hyprland_snippet, sway_snippet
from protoarc_touchpad.models import ApplyResult, TouchpadSettings
from protoarc_touchpad.paths import snippet_dir


def _write(name: str, text: str, directory: Path | None = None) -> Path:
    folder = directory or snippet_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, target)
    return target


def apply_sway(settings: TouchpadSettings, directory: Path | None = None) -> ApplyResult:
    path = _write("sway-input.conf", sway_snippet(settings), directory)
    return ApplyResult(
        "sway",
        True,
        f"Wrote {path}. Add `include {path}` to your Sway config and reload Sway. "
        "Check the input identifier with `swaymsg -t get_inputs`.",
    )


def apply_hyprland(settings: TouchpadSettings, directory: Path | None = None) -> ApplyResult:
    path = _write("hyprland-device.conf", hyprland_snippet(settings), directory)
    return ApplyResult(
        "hyprland",
        True,
        f"Wrote {path}. Source it from hyprland.conf or paste the device block. "
        "Confirm the device name with `hyprctl devices`.",
    )


def apply_unsupported_wayland(settings: TouchpadSettings, directory: Path | None = None) -> ApplyResult:
    path = _write("wayland-compositor.txt", generic_snippet(settings), directory)
    return ApplyResult(
        "unsupported-wayland",
        False,
        "This Wayland compositor does not let an ordinary app change libinput settings. "
        f"Your choices were saved and a copy was written to {path}. "
        "KDE Plasma, GNOME, Sway, and Hyprland are the desktops this app can configure directly.",
    )
