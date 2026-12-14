# SPDX-License-Identifier: GPL-3.0-or-later
"""Verification checks from the engineering notes, with pass / fail / warn lines."""

from __future__ import annotations

import os
import subprocess

from protoarc_touchpad.bluez_logic import has_hid_service, protoarc_devices
from protoarc_touchpad.constants import EXPECTED_INPUT_PROP, HID_UUID, KERNEL_NAME, PID, VID
from protoarc_touchpad.detect import (
    find_protoarc_input,
    hid_binding,
    module_present,
    read_proc_input,
)
from protoarc_touchpad.models import (
    BtDevice,
    Check,
    DiagnosticReport,
    HidBinding,
    InputNode,
    SessionInfo,
)
from protoarc_touchpad.session import backend_summary, detect_session


def _udev_properties(event_name: str) -> dict[str, str]:
    node = event_name if event_name.startswith("/dev/") else f"/dev/input/{event_name}"
    try:
        proc = subprocess.run(
            ["udevadm", "info", "-q", "property", node],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if proc.returncode != 0:
        return {}
    props: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            props[key] = value
    return props


def evaluate(
    *,
    bluez_error: str | None,
    devices: list[BtDevice] | None,
    adapter_powered: bool | None,
    nodes: list[InputNode],
    binding: HidBinding | None,
    uhid: bool,
    multitouch: bool,
    session: SessionInfo,
    x11_tapping: bytes | None,
    settings_present: bool,
    udev_props: dict[str, str] | None = None,
) -> DiagnosticReport:
    checks: list[Check] = []

    def add(name: str, severity: str, detail: str) -> None:
        checks.append(Check(name, severity, detail))

    if bluez_error or devices is None:
        add("BlueZ", "fail", bluez_error or "org.bluez is not available")
    else:
        add("BlueZ", "pass", "org.bluez answered on the system bus")
        if adapter_powered is True:
            add("Adapter power", "pass", "A Bluetooth adapter is powered")
        elif adapter_powered is False:
            add("Adapter power", "fail", "The Bluetooth adapter is powered off")
        else:
            add("Adapter power", "fail", "No Bluetooth adapter was found")

    add(
        "uhid",
        "pass" if uhid else "warn",
        "uhid is loaded" if uhid else "uhid is not visible in /sys/module. BLE HID needs it (modprobe uhid) unless it is built in under another name.",
    )
    add(
        "hid-multitouch",
        "pass" if multitouch else "warn",
        "hid-multitouch is loaded" if multitouch else "hid-multitouch is not visible in /sys/module",
    )

    pads = protoarc_devices(devices or [])
    connected = [device for device in pads if device.connected]
    node = find_protoarc_input(nodes)

    if not pads and node is None:
        add("ProtoArc device", "warn", "No ProtoArc is paired and no touchpad input node is present. The pad may be off or asleep.")
    elif pads:
        summary = ", ".join(
            f"{device.address} paired={device.paired} connected={device.connected} rssi={device.rssi}"
            for device in pads
        )
        add("ProtoArc BlueZ entries", "info", summary)

    if connected:
        device = connected[0]
        add("Connected", "pass", f"{device.address} is connected")
        if device.trusted:
            add("Trusted", "pass", f"{device.address} is trusted")
        else:
            add("Trusted", "warn", f"{device.address} is connected but not trusted, so reconnects may need a prompt")
        if has_hid_service(device):
            add("HID service", "pass", f"UUID {HID_UUID} is present")
        else:
            add("HID service", "warn", "Connected, but UUID 00001812 (HID) is not listed")
        if device.battery is None:
            add("Battery", "info", "Battery1 Percentage is not available")
        else:
            add("Battery", "info", f"Battery {device.battery}%")
    elif any(device.paired for device in pads):
        stale = ", ".join(device.address for device in pads if device.paired)
        add(
            "Connected",
            "fail",
            f"Paired but not connected ({stale}). This is the stale-channel failure: the saved address is not advertising. "
            "Hold the channel button you want for 3–5 seconds and pair the address that shows an RSSI.",
        )
    elif devices is not None:
        add("Connected", "info", "Nothing is paired yet")

    if node is None:
        add("Input node", "warn" if not connected else "fail", f"No input device named {KERNEL_NAME}")
    else:
        event = node.event_nodes[0] if node.event_nodes else "no event handler"
        ident = f"bus={node.bus:04x} vendor={node.vendor:04x} product={node.product:04x} version={node.version:04x}"
        ok_id = node.vendor == VID and node.product == PID
        add(
            "Input node",
            "pass" if ok_id else "warn",
            f"{node.name} on {event} ({ident})",
        )
        if node.prop is None:
            add("Input properties", "info", "PROP bits were not listed")
        elif node.prop == EXPECTED_INPUT_PROP:
            add("Input properties", "pass", "PROP=5 (pointer + buttonpad)")
        else:
            add("Input properties", "warn", f"PROP={node.prop:#x}, expected {EXPECTED_INPUT_PROP:#x} for a clickpad")

    if binding is None:
        if node is not None or connected:
            add("HID driver", "warn", "No HID device 0005:04E8:7021.* is in sysfs")
    elif binding.driver and binding.driver.replace("_", "-") in {"hid-multitouch", "multitouch"}:
        add("HID driver", "pass", f"hid-multitouch is bound to {binding.sysfs_name}")
    elif binding.driver and "samsung" in binding.driver.replace("_", "-"):
        add(
            "HID driver",
            "fail",
            f"{binding.driver} claimed {binding.sysfs_name}. Gestures and touchpad detection will be wrong. "
            "Install the udev rule to unbind samsung and bind hid-multitouch.",
        )
    else:
        add("HID driver", "warn", f"Driver is {binding.driver or 'unbound'} on {binding.sysfs_name}")

    props = udev_props or {}
    if node and node.event_nodes:
        if not props:
            add("udev", "info", "udevadm did not return properties (it may be unavailable in this environment)")
        else:
            touchpad = props.get("ID_INPUT_TOUCHPAD")
            bus = props.get("ID_BUS")
            if touchpad == "1":
                add("udev touchpad", "pass", f"ID_INPUT_TOUCHPAD=1 ID_BUS={bus or '?'}")
            else:
                add("udev touchpad", "warn", f"ID_INPUT_TOUCHPAD={touchpad or 'missing'} ID_BUS={bus or '?'}")

    add("Session", "info", f"{session.session_type} / {session.desktop or 'desktop unset'} — {backend_summary(session)}")

    if session.is_x11 and node is not None:
        if x11_tapping is None:
            add("libinput tapping", "warn", "Could not read the X11 tapping property")
        elif x11_tapping[:1] == b"\x01":
            add("libinput tapping", "pass", "libinput Tapping Enabled = 1")
        else:
            add("libinput tapping", "warn", f"libinput Tapping Enabled = {list(x11_tapping[:1]) or 'empty'}. Apply touchpad settings to turn taps on.")
    elif session.is_x11:
        add("libinput tapping", "info", "No touchpad node, so X11 properties were not read")

    add(
        "Saved settings",
        "info" if settings_present else "info",
        "Settings file is present" if settings_present else "No settings file yet. Defaults are used until you press Apply.",
    )

    text = render_report(checks, session, pads, node, binding, props)
    return DiagnosticReport(checks, text)


def render_report(
    checks: list[Check],
    session: SessionInfo,
    pads: list[BtDevice],
    node: InputNode | None,
    binding: HidBinding | None,
    udev_props: dict[str, str],
) -> str:
    lines = [
        "ProtoArc Touchpad diagnostics",
        "=============================",
        f"Session: {session.session_type}  desktop: {session.desktop or '-'}",
        f"DISPLAY={session.display or '-'}  WAYLAND_DISPLAY={session.wayland_display or '-'}",
        "",
    ]
    for check in checks:
        lines.append(f"[{check.severity.upper():4}] {check.name}: {check.detail}")
    lines.append("")
    lines.append("BlueZ ProtoArc devices:")
    if not pads:
        lines.append("  (none)")
    for device in pads:
        lines.append(
            f"  {device.address} name={device.name!r} paired={device.paired} bonded={device.bonded} "
            f"trusted={device.trusted} connected={device.connected} rssi={device.rssi} "
            f"battery={device.battery} appearance={device.appearance} icon={device.icon} uuids={len(device.uuids)}"
        )
    lines.append("")
    if node is None:
        lines.append("Input: (no ProtoArc node)")
    else:
        lines.append(
            f"Input: {node.name} handlers={' '.join(node.handlers)} sysfs={node.sysfs} prop={node.prop}"
        )
    if binding:
        lines.append(f"HID: {binding.sysfs_name} driver={binding.driver}")
    if udev_props:
        interesting = [
            "ID_INPUT",
            "ID_INPUT_TOUCHPAD",
            "ID_INPUT_TOUCHPAD_INTEGRATION",
            "ID_BUS",
            "ID_VENDOR_ID",
            "ID_MODEL_ID",
            "ID_INPUT_WIDTH_MM",
            "ID_INPUT_HEIGHT_MM",
        ]
        lines.append("udev:")
        for key in interesting:
            if key in udev_props:
                lines.append(f"  {key}={udev_props[key]}")
    lines.append("")
    return "\n".join(lines)


def collect_report() -> DiagnosticReport:
    from protoarc_touchpad.paths import settings_path

    session = detect_session()
    devices: list[BtDevice] | None = None
    powered: bool | None = None
    error: str | None = None
    try:
        from protoarc_touchpad.bluez import adapter_state, list_devices

        devices = list_devices()
        _path, powered = adapter_state()
    except Exception as exc:
        error = str(exc)
        devices = None
    nodes = read_proc_input()
    binding = hid_binding()
    node = find_protoarc_input(nodes)
    udev: dict[str, str] = {}
    tapping = None
    if node and node.event_nodes:
        udev = _udev_properties(node.event_nodes[0])
        if session.is_x11 and os.environ.get("DISPLAY"):
            try:
                from protoarc_touchpad.backends.x11 import matching_device_ids, read_property
                from protoarc_touchpad.constants import PROP_TAPPING

                ids = matching_device_ids()
                if ids:
                    tapping = read_property(ids[0], PROP_TAPPING)
            except Exception:
                tapping = None
    return evaluate(
        bluez_error=error,
        devices=devices,
        adapter_powered=powered,
        nodes=nodes,
        binding=binding,
        uhid=module_present("uhid"),
        multitouch=module_present("hid_multitouch"),
        session=session,
        x11_tapping=tapping,
        settings_present=settings_path().is_file(),
        udev_props=udev,
    )
