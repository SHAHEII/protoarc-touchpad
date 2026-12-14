# SPDX-License-Identifier: GPL-3.0-or-later
"""Turn BlueZ devices and the kernel node into the three states the UI shows."""

from __future__ import annotations

from protoarc_touchpad.bluez_logic import has_hid_service, is_protoarc, protoarc_devices
from protoarc_touchpad.detect import driver_problem
from protoarc_touchpad.models import BtDevice, HidBinding, InputNode, SessionInfo, StatusSnapshot


def derive_status(
    *,
    devices: list[BtDevice] | None,
    adapter_powered: bool | None,
    input_node: InputNode | None,
    binding: HidBinding | None,
    session: SessionInfo,
    backend_summary: str,
    bluez_error: str | None = None,
) -> StatusSnapshot:
    pads = protoarc_devices(devices or [])
    connected = [device for device in pads if device.connected]
    advertising = [device for device in pads if device.advertising and not device.connected]
    primary = _primary(connected, advertising, pads)
    warning = driver_problem(binding)
    driver = binding.driver if binding else None
    event = input_node.event_nodes[0] if input_node and input_node.event_nodes else None

    if devices is None:
        state = "unavailable"
        label = "Bluetooth unavailable"
        detail = bluez_error or "BlueZ is not reachable. Is bluetoothd running?"
    elif connected and input_node is not None:
        state = "connected"
        label = "Connected"
        detail = "Bluetooth is up and the kernel exposes a touchpad."
        if primary and not has_hid_service(primary):
            warning = warning or "Connected, but the HID service UUID 00001812 is not listed yet."
    elif connected:
        state = "connected"
        label = "Connected"
        detail = "Bluetooth is connected. Waiting for the touchpad input device."
        warning = warning or "No /dev/input node yet. If this persists, check that uhid and hid-multitouch are loaded."
    elif advertising:
        state = "pairing"
        label = "Pairing"
        detail = "The pad is advertising. Pair this address — other saved addresses are different channels."
    else:
        state = "off"
        label = "Off / asleep"
        if any(device.paired for device in pads):
            detail = (
                "A ProtoArc is saved but nothing is advertising. The pad may be asleep, "
                "powered off, or on another channel. Tap it to wake, or hold a channel button for 3–5 seconds."
            )
            warning = warning or (
                "Paired but not connected. That saved address only works while its channel is the one awake."
            )
        else:
            detail = "No ProtoArc is paired or advertising. Turn the pad on and hold a channel button to pair."

    if warning and state == "connected" and driver and "samsung" in driver:
        detail = "Bluetooth is connected, but the wrong HID driver claimed the device."

    return StatusSnapshot(
        state=state,
        state_label=label,
        detail=detail,
        battery=primary.battery if primary else None,
        address=primary.address if primary else None,
        paired=bool(primary and primary.paired),
        trusted=bool(primary and primary.trusted),
        connected=bool(connected),
        advertising=bool(advertising or (primary and primary.advertising)),
        adapter_powered=adapter_powered,
        driver=driver,
        input_event=event,
        input_name=input_node.name if input_node else None,
        session_type=session.session_type,
        desktop=session.desktop or "unknown",
        backend_summary=backend_summary,
        warning=warning,
        bluez_available=devices is not None,
    )


def _primary(
    connected: list[BtDevice],
    advertising: list[BtDevice],
    pads: list[BtDevice],
) -> BtDevice | None:
    if connected:
        return connected[0]
    if advertising:
        return max(advertising, key=lambda device: device.rssi if device.rssi is not None else -999)
    paired = [device for device in pads if device.paired]
    return paired[0] if paired else (pads[0] if pads else None)


def is_protoarc_connected(devices: list[BtDevice] | None) -> bool:
    return any(is_protoarc(device) and device.connected for device in devices or [])
