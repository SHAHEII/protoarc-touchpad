# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply org.gnome.desktop.peripherals.touchpad through gsettings."""

from __future__ import annotations

import shutil
import subprocess

from protoarc_touchpad.backends.plan import gnome_commands
from protoarc_touchpad.models import ApplyResult, TouchpadSettings


def apply_gnome(settings: TouchpadSettings) -> ApplyResult:
    if shutil.which("gsettings") is None:
        return ApplyResult(
            "gnome",
            False,
            "gsettings is not installed, so GNOME touchpad keys were not changed.",
        )
    failures: list[str] = []
    applied = 0
    for command in gnome_commands(settings):
        try:
            proc = subprocess.run(command, capture_output=True, text=True, timeout=8, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            failures.append(f"{command[3]}: {exc}")
            continue
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "gsettings failed").strip()
            failures.append(f"{command[3]}: {detail}")
        else:
            applied += 1
    if applied == 0:
        return ApplyResult("gnome", False, "gsettings rejected the touchpad keys. " + "; ".join(failures[:4]))
    text = f"Updated {applied} GNOME touchpad settings."
    if failures:
        text += " Some keys were skipped: " + "; ".join(failures[:4])
        text += ". Horizontal scrolling is not a separate GNOME key; two-finger scrolling covers it."
    else:
        text += " These keys apply to every touchpad in the session, which is how GNOME stores them."
    return ApplyResult("gnome", True, text)
