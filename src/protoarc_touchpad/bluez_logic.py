# SPDX-License-Identifier: GPL-3.0-or-later
"""Pure BlueZ decisions: which address is live, which entries are stale, how to explain errors.

Each channel button (B1, B2, B3) advertises a different random LE address. Pair the address
that has an RSSI right now. A saved MAC with no RSSI is a different channel or a sleeping pad.
"""

from __future__ import annotations

from protoarc_touchpad.constants import APPEARANCE_KEYBOARD, BT_NAME, HID_UUID, ICON_KEYBOARD
from protoarc_touchpad.models import BtDevice


def normalize_mac(value: str) -> str:
    text = value.strip().upper().replace("-", ":")
    parts = text.split(":")
    if len(parts) != 6 or any(len(part) > 2 or not part for part in parts):
        raise ValueError(f"Not a Bluetooth address: {value}")
    try:
        numbers = [int(part, 16) for part in parts]
    except ValueError as exc:
        raise ValueError(f"Not a Bluetooth address: {value}") from exc
    return ":".join(f"{number:02X}" for number in numbers)


def mac_to_device_suffix(mac: str) -> str:
    return "dev_" + normalize_mac(mac).replace(":", "_")


def address_from_path(path: str) -> str:
    leaf = path.rstrip("/").split("/")[-1]
    if leaf.startswith("dev_"):
        leaf = leaf[4:]
    parts = leaf.split("_")
    if len(parts) == 6 and all(len(part) == 2 for part in parts):
        try:
            return normalize_mac(":".join(parts))
        except ValueError:
            return ""
    return ""


def adapter_from_path(path: str) -> str:
    parts = path.rstrip("/").split("/")
    if len(parts) >= 4 and parts[1] == "org" and parts[2] == "bluez":
        return "/" + "/".join(parts[1:4])
    return ""


def is_protoarc_name(name: str | None) -> bool:
    if not name:
        return False
    folded = " ".join(name.strip().casefold().split())
    expected = BT_NAME.casefold()
    return folded == expected or folded.startswith(expected + " ")


def device_from_properties(
    path: str,
    props: dict[str, object],
    battery: dict[str, object] | None = None,
) -> BtDevice:
    """Build a device from plain dicts. Appearance/icon are recorded and then ignored."""
    address = str(props.get("Address") or "") or address_from_path(path)
    try:
        address = normalize_mac(address) if address else ""
    except ValueError:
        address = address.upper()
    rssi_raw = props.get("RSSI", None)
    rssi = int(rssi_raw) if isinstance(rssi_raw, (int, float)) and not isinstance(rssi_raw, bool) else None
    appearance_raw = props.get("Appearance")
    appearance = int(appearance_raw) if isinstance(appearance_raw, int) and not isinstance(appearance_raw, bool) else None
    uuids_raw = props.get("UUIDs") or []
    uuids = tuple(str(item) for item in uuids_raw) if isinstance(uuids_raw, (list, tuple)) else ()
    battery_pct = None
    if battery and isinstance(battery.get("Percentage"), int):
        battery_pct = int(battery["Percentage"])
    icon = props.get("Icon")
    return BtDevice(
        path=path,
        address=address,
        name=str(props.get("Name") or ""),
        alias=str(props.get("Alias") or ""),
        paired=bool(props.get("Paired")),
        bonded=bool(props.get("Bonded")),
        trusted=bool(props.get("Trusted")),
        connected=bool(props.get("Connected")),
        rssi=rssi,
        appearance=appearance,
        icon=str(icon) if icon else None,
        uuids=uuids,
        battery=battery_pct,
        adapter=adapter_from_path(path),
    )


def is_protoarc(device: BtDevice) -> bool:
    # Name match wins. A keyboard appearance (0x03c1 / input-keyboard) is normal for this pad
    # and must not exclude it.
    return is_protoarc_name(device.name) or is_protoarc_name(device.alias)


def has_hid_service(device: BtDevice) -> bool:
    return any(item.lower() == HID_UUID for item in device.uuids)


def misleading_keyboard_identity(device: BtDevice) -> bool:
    return device.appearance == APPEARANCE_KEYBOARD or device.icon == ICON_KEYBOARD


def protoarc_devices(devices: list[BtDevice]) -> list[BtDevice]:
    return [device for device in devices if is_protoarc(device)]


def choose_pair_target(devices: list[BtDevice]) -> BtDevice | None:
    """Pick the ProtoArc that is advertising now. RSSI means this channel is awake."""
    advertising = [device for device in protoarc_devices(devices) if device.advertising]
    if not advertising:
        return None
    # Prefer a pad we are not already connected to, then the strongest signal.
    fresh = [device for device in advertising if not device.connected]
    pool = fresh or advertising
    return max(pool, key=lambda device: device.rssi if device.rssi is not None else -999)


def stale_entries(devices: list[BtDevice], keep_address: str | None = None) -> list[BtDevice]:
    """Paired ProtoArc addresses that are not connected and not the one we just used.

    These are usually another channel button. Removing them stops the desktop from
    showing a device that can never reconnect.
    """
    keep = ""
    if keep_address:
        try:
            keep = normalize_mac(keep_address)
        except ValueError:
            keep = keep_address.upper()
    stale: list[BtDevice] = []
    for device in protoarc_devices(devices):
        if keep and device.address == keep:
            continue
        if device.connected:
            continue
        if device.paired and not device.advertising:
            stale.append(device)
    return stale


def explain_bluez_error(name: str, message: str) -> str:
    blob = f"{name} {message}".lower()
    if "le-connection-abort-by-local" in blob:
        return (
            "The connection was aborted before it finished. The pad is probably not advertising "
            "(asleep, powered off, or on a different channel), or a Bluetooth scan was still "
            "running. Discovery is stopped before connecting. Wake the pad and hold the same "
            "channel button for 3–5 seconds until the LED blinks fast, then try again."
        )
    if "authentication" in blob or "auth" in blob and "fail" in blob:
        return (
            "Bluetooth rejected the pairing. Hold the channel button until the LED blinks fast "
            "and try again. A desktop Bluetooth prompt may also be waiting for confirmation."
        )
    if "notready" in blob or "not ready" in blob or "notavailable" in blob:
        return "The Bluetooth adapter is off or not ready. Turn Bluetooth on and retry."
    if "inprogress" in blob:
        return "BlueZ is already pairing or connecting. Wait a few seconds and retry."
    if "alreadyexists" in blob or "already connected" in blob:
        return "This address is already paired. Connecting it now."
    if "notconnected" in blob:
        return "BlueZ dropped the connection. Put the pad back into pairing mode and retry."
    if name and message:
        return f"{message} ({name})"
    return message or name or "Bluetooth request failed."
