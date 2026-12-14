# SPDX-License-Identifier: GPL-3.0-or-later
"""Write compositor config. Sway gets a snippet. Hyprland 0.51+ gets hl.device."""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from protoarc_touchpad.backends.plan import (
    HYPRLAND_DEVICE_SLUG,
    ensure_hyprland_require,
    generic_snippet,
    hyprland_device_name_from_json,
    hyprland_lua,
    hyprland_module,
    sway_snippet,
)
from protoarc_touchpad.models import ApplyResult, TouchpadSettings
from protoarc_touchpad.paths import config_home, snippet_dir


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


def run_hyprctl(args: list[str]) -> tuple[int, str]:
    if shutil.which(args[0]) is None:
        return 127, f"{args[0]} is not installed"
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=8, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def apply_hyprland(
    settings: TouchpadSettings,
    directory: Path | None = None,
    runner: Callable[[list[str]], tuple[int, str]] | None = None,
    config_dir: Path | None = None,
) -> ApplyResult:
    """Apply per-device libinput settings on a running Hyprland and persist them in Lua.

    A hyprlang `device { }` block is ignored since Hyprland 0.51. `hl.device` from
    `hyprctl eval` lasts until the next config reload, so the same call is required
    from hyprland.lua.
    """
    invoke = runner or run_hyprctl
    device_name = HYPRLAND_DEVICE_SLUG
    listed, listing = invoke(["hyprctl", "devices", "-j"])
    if listed == 0:
        found = hyprland_device_name_from_json(listing)
        if found:
            device_name = found
    lua = hyprland_lua(settings, device_name)
    hypr_dir = config_dir if config_dir is not None else config_home() / "hypr"
    hypr_dir.mkdir(parents=True, exist_ok=True)
    module_path = hypr_dir / "protoarc_touchpad.lua"
    _write(module_path.name, hyprland_module(settings, device_name), hypr_dir)
    # Retire the pre-0.51 file so a leftover `source` does not look like it still applies.
    _write(
        "hyprland-device.conf",
        "# Retired by ProtoArc Touchpad 0.1.1.\n"
        "# Hyprland 0.51 and newer ignores device { } blocks.\n"
        "# Settings are in ~/.config/hypr/protoarc_touchpad.lua, required from hyprland.lua.\n",
        directory,
    )
    notes: list[str] = [f"Wrote {module_path} for {device_name}."]
    entry = hypr_dir / "hyprland.lua"
    if entry.is_file():
        original = entry.read_text(encoding="utf-8")
        updated = ensure_hyprland_require(original)
        if updated != original:
            temporary = entry.with_suffix(".lua.tmp")
            temporary.write_text(updated, encoding="utf-8")
            os.replace(temporary, entry)
            notes.append(f'Added require("protoarc_touchpad") to {entry}.')
        else:
            notes.append(f"{entry.name} already loads the ProtoArc module.")
    else:
        notes.append(
            "No hyprland.lua was found, so the module is not loaded on startup yet. "
            'Add require("protoarc_touchpad") to your Hyprland Lua config. '
            "A hyprlang device block will not apply natural scrolling or pointer speed."
        )
    status, output = invoke(["hyprctl", "eval", lua])
    if status == 127:
        return ApplyResult("hyprland", False, " ".join(notes) + " hyprctl is not available, so the running compositor was not updated.")
    if status != 0:
        detail = output.strip() or f"hyprctl eval exited {status}"
        return ApplyResult("hyprland", False, " ".join(notes) + f" hyprctl eval failed: {detail}")
    err_status, errors = invoke(["hyprctl", "configerrors"])
    error_text = errors.lower()
    if err_status == 0 and ("hl.device" in error_text or "protoarc_touchpad" in error_text):
        return ApplyResult(
            "hyprland",
            False,
            " ".join(notes) + " Hyprland reported a config error for this device: " + errors.strip(),
        )
    notes.append(
        "Applied natural scrolling and pointer speed on the running Hyprland. "
        "They are stored for this touchpad only, not for the mouse."
    )
    return ApplyResult("hyprland", True, " ".join(notes))


def apply_unsupported_wayland(settings: TouchpadSettings, directory: Path | None = None) -> ApplyResult:
    path = _write("wayland-compositor.txt", generic_snippet(settings), directory)
    return ApplyResult(
        "unsupported-wayland",
        False,
        "This Wayland compositor does not let an ordinary app change libinput settings. "
        f"Your choices were saved and a copy was written to {path}. "
        "KDE Plasma, GNOME, Sway, and Hyprland are the desktops this app can configure directly.",
    )
