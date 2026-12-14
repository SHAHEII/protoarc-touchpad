# SPDX-License-Identifier: GPL-3.0-or-later
"""Install the optional udev rule, hwdb entry, and uhid module load.

Root is required. The GUI asks with a clear explanation, then re-executes through pkexec.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from protoarc_touchpad.paths import read_package_text

RULE_NAME = "99-protoarc-t1plus.rules"
HWDB_NAME = "99-protoarc-t1plus.hwdb"
MODULES_NAME = "protoarc-uhid.conf"
POLICY_NAME = "io.github.shaheii.ProtoArcTouchpad.policy"


def rule_text() -> str:
    return read_package_text("udev", RULE_NAME)


def hwdb_text() -> str:
    return read_package_text("hwdb", HWDB_NAME)


def modules_text() -> str:
    return read_package_text("modules-load.d", MODULES_NAME)


def policy_text(executable: str) -> str:
    return read_package_text("polkit", POLICY_NAME).replace("@BIN@", executable)


def install_system_files(executable: str | None = None) -> list[str]:
    if os.geteuid() != 0:
        raise PermissionError("Installing udev rules requires root. Run through pkexec.")
    binary = executable or _resolve_executable()
    written: list[str] = []
    targets = [
        (Path("/etc/udev/rules.d") / RULE_NAME, rule_text()),
        (Path("/etc/udev/hwdb.d") / HWDB_NAME, hwdb_text()),
        (Path("/etc/modules-load.d") / MODULES_NAME, modules_text()),
        (Path("/usr/share/polkit-1/actions") / POLICY_NAME, policy_text(binary)),
    ]
    for path, text in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(str(path))
    _run(["udevadm", "control", "--reload"])
    _run(["systemd-hwdb", "update"])
    _run(["udevadm", "trigger", "--subsystem-match=hid"])
    _run(["modprobe", "uhid"])
    return written


def _run(command: list[str]) -> None:
    if shutil.which(command[0]) is None:
        return
    subprocess.run(command, check=False, timeout=20)


def _resolve_executable() -> str:
    found = shutil.which("protoarc-touchpad")
    if found:
        return found
    return sys.executable


def pkexec_install() -> tuple[bool, str]:
    """Ask polkit to run the system install. The caller should explain why first."""
    if shutil.which("pkexec") is None:
        return False, "pkexec is not installed. Install polkit, or copy the udev files in data/ as root."
    command = ["pkexec", sys.executable, "-m", "protoarc_touchpad", "--install-udev-system"]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"Could not start pkexec: {exc}"
    if proc.returncode == 0:
        detail = (proc.stdout or "").strip()
        return True, detail or "Installed the udev rule, hwdb entry, uhid module load, and polkit policy."
    if proc.returncode == 126 or proc.returncode == 127:
        return False, "Authorization was dismissed or pkexec could not run the installer."
    err = (proc.stderr or proc.stdout or "").strip()
    return False, err or f"pkexec exited with status {proc.returncode}"
