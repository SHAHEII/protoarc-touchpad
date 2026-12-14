# SPDX-License-Identifier: GPL-3.0-or-later
"""Find the kernel touchpad node and see which HID driver claimed 04E8:7021."""

from __future__ import annotations

import os
import re
from pathlib import Path

from protoarc_touchpad.constants import BUS_BLUETOOTH, KERNEL_NAME, PID, VID
from protoarc_touchpad.models import HidBinding, InputNode

_INPUT_MODALIAS = re.compile(
    r"input:b([0-9A-Fa-f]{4})v([0-9A-Fa-f]{4})p([0-9A-Fa-f]{4})e([0-9A-Fa-f]{4})"
)
_HID_MODALIAS = re.compile(
    r"hid:b([0-9A-Fa-f]{4})g([0-9A-Fa-f]{4})v([0-9A-Fa-f]{8})p([0-9A-Fa-f]{8})"
)


def parse_proc_input(text: str) -> list[InputNode]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            if current:
                blocks.append(current)
                current = []
            continue
        current.append(line)
    if current:
        blocks.append(current)
    return [_parse_block(block) for block in blocks]


def _parse_block(lines: list[str]) -> InputNode:
    name = ""
    bus = vendor = product = version = 0
    sysfs = ""
    handlers: tuple[str, ...] = ()
    phys = ""
    prop: int | None = None
    uniq = ""
    for line in lines:
        if line.startswith("N: Name="):
            raw = line.split("=", 1)[1].strip()
            if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
                raw = raw[1:-1]
            name = raw
        elif line.startswith("I: "):
            parts = {}
            for piece in line[3:].split():
                if "=" in piece:
                    key, value = piece.split("=", 1)
                    parts[key] = value
            bus = _hex_int(parts.get("Bus"))
            vendor = _hex_int(parts.get("Vendor"))
            product = _hex_int(parts.get("Product"))
            version = _hex_int(parts.get("Version"))
        elif line.startswith("S: Sysfs="):
            sysfs = line.split("=", 1)[1].strip()
        elif line.startswith("H: Handlers="):
            handlers = tuple(line.split("=", 1)[1].split())
        elif line.startswith("P: Phys="):
            phys = line.split("=", 1)[1].strip()
        elif line.startswith("B: PROP="):
            prop = _hex_int(line.split("=", 1)[1].strip())
        elif line.startswith("U: Uniq="):
            uniq = line.split("=", 1)[1].strip()
    events = tuple(handler for handler in handlers if handler.startswith("event"))
    return InputNode(
        name=name,
        bus=bus,
        vendor=vendor,
        product=product,
        version=version,
        sysfs=sysfs,
        handlers=handlers,
        event_nodes=events,
        phys=phys,
        prop=prop,
        uniq=uniq,
    )


def _hex_int(value: str | None) -> int:
    if not value:
        return 0
    try:
        return int(value, 16)
    except ValueError:
        return 0


def read_proc_input(path: Path | None = None) -> list[InputNode]:
    target = path or Path("/proc/bus/input/devices")
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return parse_proc_input(text)


def is_protoarc_input(node: InputNode) -> bool:
    folded = node.name.strip().casefold()
    if folded == KERNEL_NAME.casefold() or folded.startswith("protoarc t1 plus"):
        return True
    return node.bus == BUS_BLUETOOTH and node.vendor == VID and node.product == PID


def find_protoarc_input(nodes: list[InputNode]) -> InputNode | None:
    matches = [node for node in nodes if is_protoarc_input(node)]
    if not matches:
        return None
    # Prefer the node the kernel named as a touchpad.
    for node in matches:
        if node.name.strip().casefold() == KERNEL_NAME.casefold():
            return node
    return matches[0]


def parse_input_modalias(modalias: str) -> dict[str, int] | None:
    match = _INPUT_MODALIAS.search(modalias)
    if not match:
        return None
    return {
        "bus": int(match.group(1), 16),
        "vendor": int(match.group(2), 16),
        "product": int(match.group(3), 16),
        "version": int(match.group(4), 16),
    }


def parse_hid_modalias(modalias: str) -> dict[str, int] | None:
    match = _HID_MODALIAS.search(modalias)
    if not match:
        return None
    return {
        "bus": int(match.group(1), 16),
        "group": int(match.group(2), 16),
        "vendor": int(match.group(3), 16),
        "product": int(match.group(4), 16),
    }


def hid_binding(sysfs_root: Path | None = None) -> HidBinding | None:
    """Return the driver bound to 0005:04E8:7021.*, if that HID device exists."""
    root = sysfs_root or Path("/sys")
    devices = root / "bus" / "hid" / "devices"
    if not devices.is_dir():
        return None
    prefix = "0005:04E8:7021".upper()
    for entry in sorted(devices.iterdir()):
        if not entry.name.upper().startswith(prefix):
            continue
        driver = _symlink_leaf(entry / "driver")
        return HidBinding(sysfs_name=entry.name, driver=driver)
    return None


def _symlink_leaf(path: Path) -> str | None:
    if not path.is_symlink():
        return None
    return Path(os.readlink(path)).name


def module_present(name: str, sysfs_root: Path | None = None) -> bool:
    root = sysfs_root or Path("/sys")
    modules = root / "module"
    candidates = {name, name.replace("-", "_"), name.replace("_", "-")}
    return any((modules / candidate).exists() for candidate in candidates)


def driver_problem(binding: HidBinding | None) -> str | None:
    if binding is None or not binding.driver:
        return None
    leaf = binding.driver.replace("_", "-")
    if leaf in {"samsung", "hid-samsung"}:
        return (
            "hid-samsung claimed 04E8:7021, so the pad will behave like a keyboard. "
            "Install the optional udev rule to move it onto hid-multitouch."
        )
    return None
