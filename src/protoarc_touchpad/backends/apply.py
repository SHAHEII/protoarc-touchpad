# SPDX-License-Identifier: GPL-3.0-or-later
"""Run every backend that matches the current session."""

from __future__ import annotations

from pathlib import Path

from protoarc_touchpad.backends.gnome import apply_gnome
from protoarc_touchpad.backends.plasma import apply_plasma
from protoarc_touchpad.backends.snippets import (
    apply_hyprland,
    apply_sway,
    apply_unsupported_wayland,
)
from protoarc_touchpad.backends.x11 import apply_x11
from protoarc_touchpad.models import ApplyResult, SessionInfo, TouchpadSettings
from protoarc_touchpad.session import backend_ids


def apply_settings(
    settings: TouchpadSettings,
    session: SessionInfo,
    *,
    kcminputrc: Path | None = None,
    snippet_directory: Path | None = None,
    use_kwin_dbus: bool = True,
) -> list[ApplyResult]:
    results: list[ApplyResult] = []
    for name in backend_ids(session):
        if name == "plasma":
            results.append(apply_plasma(settings, kcminputrc, use_dbus=use_kwin_dbus))
        elif name == "gnome":
            results.append(apply_gnome(settings))
        elif name == "sway":
            results.append(apply_sway(settings, snippet_directory))
        elif name == "hyprland":
            results.append(apply_hyprland(settings, snippet_directory))
        elif name == "x11":
            results.append(apply_x11(settings))
        elif name == "unsupported-wayland":
            results.append(apply_unsupported_wayland(settings, snippet_directory))
        elif name == "none":
            results.append(
                ApplyResult(
                    "none",
                    False,
                    "This session is not X11 or Wayland, so touchpad settings were only saved.",
                )
            )
    return results
