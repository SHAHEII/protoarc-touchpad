# SPDX-License-Identifier: GPL-3.0-or-later
"""Install a user service and an autostart entry that re-apply settings on reconnect.

Both can be installed. `--watch` takes a lock so only one of them stays running.
Autostart is what actually sees DISPLAY and WAYLAND_DISPLAY. The user service covers
logins that honor graphical-session.target.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from protoarc_touchpad.paths import config_home


def watch_argv() -> list[str]:
    found = shutil.which("protoarc-touchpad")
    if found:
        return [found, "--watch"]
    return [sys.executable, "-m", "protoarc_touchpad", "--watch"]


def user_unit_text(argv: list[str] | None = None) -> str:
    command = " ".join(_quote(part) for part in (argv or watch_argv()))
    return (
        "[Unit]\n"
        "Description=Re-apply ProtoArc T1 Plus touchpad settings\n"
        "After=graphical-session.target bluetooth.target\n"
        "PartOf=graphical-session.target\n"
        "\n"
        "[Service]\n"
        "Type=simple\n"
        f"ExecStart={command}\n"
        "Restart=on-failure\n"
        "RestartSec=3\n"
        "\n"
        "[Install]\n"
        "WantedBy=graphical-session.target\n"
    )


def autostart_text(argv: list[str] | None = None) -> str:
    command = " ".join(_quote(part) for part in (argv or watch_argv()))
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        "Name=ProtoArc Touchpad helper\n"
        "Comment=Re-apply ProtoArc T1 Plus settings when the touchpad reconnects\n"
        f"Exec={command}\n"
        "Icon=io.github.shaheii.ProtoArcTouchpad\n"
        "Terminal=false\n"
        "Categories=Utility;\n"
        "X-GNOME-Autostart-enabled=true\n"
        "NoDisplay=true\n"
    )


def _quote(part: str) -> str:
    if part and all(ch.isalnum() or ch in "/._-+@" for ch in part):
        return part
    escaped = part.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def unit_path() -> Path:
    return config_home() / "systemd" / "user" / "protoarc-touchpad.service"


def autostart_path() -> Path:
    return config_home() / "autostart" / "protoarc-touchpad.desktop"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def _systemctl(*args: str) -> subprocess.CompletedProcess[str] | None:
    if shutil.which("systemctl") is None:
        return None
    try:
        return subprocess.run(
            ["systemctl", "--user", *args],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def enable_reapply() -> tuple[bool, str]:
    _write(unit_path(), user_unit_text())
    _write(autostart_path(), autostart_text())
    reload = _systemctl("daemon-reload")
    enabled = _systemctl("enable", "--now", "protoarc-touchpad.service")
    notes = [
        f"Autostart entry: {autostart_path()}",
        f"User service: {unit_path()}",
    ]
    if enabled is not None and enabled.returncode == 0:
        notes.append("systemd user service is enabled.")
    elif reload is None and enabled is None:
        notes.append("systemctl is not available; the autostart entry will launch the helper at login.")
    else:
        detail = ""
        if enabled is not None:
            detail = (enabled.stderr or enabled.stdout or "").strip()
        notes.append(
            "The user service file is installed. systemctl did not enable it"
            + (f" ({detail})" if detail else "")
            + ". The autostart entry still launches the helper inside the graphical session."
        )
    return True, " ".join(notes)


def disable_reapply() -> tuple[bool, str]:
    _systemctl("disable", "--now", "protoarc-touchpad.service")
    removed = []
    for path in (unit_path(), autostart_path()):
        if path.exists():
            path.unlink()
            removed.append(str(path))
    _systemctl("daemon-reload")
    if not removed:
        return True, "Reconnect helper is not installed."
    return True, "Removed " + " and ".join(removed)


def reapply_installed() -> bool:
    if autostart_path().is_file() or unit_path().is_file():
        return True
    enabled = _systemctl("is-enabled", "protoarc-touchpad.service")
    return bool(enabled and enabled.returncode == 0)


def acquire_watch_lock():
    """Return an open file holding an exclusive lock, or None if another watcher is running."""
    import fcntl

    from protoarc_touchpad.paths import runtime_home

    path = runtime_home() / "protoarc-touchpad.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+", encoding="utf-8")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return None
    handle.seek(0)
    handle.truncate()
    handle.write(str(os.getpid()))
    handle.flush()
    return handle
