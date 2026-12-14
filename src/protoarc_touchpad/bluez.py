# SPDX-License-Identifier: GPL-3.0-or-later
"""BlueZ D-Bus client: scan, pair, trust, connect, battery, and a Just-Works agent."""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable

from protoarc_touchpad.bluez_logic import (
    device_from_properties,
    explain_bluez_error,
    mac_to_device_suffix,
)
from protoarc_touchpad.detect import find_protoarc_input, hid_binding, read_proc_input
from protoarc_touchpad.models import BtDevice

BLUEZ = "org.bluez"
OBJECT_MANAGER = "org.freedesktop.DBus.ObjectManager"
PROPERTIES = "org.freedesktop.DBus.Properties"
AGENT_PATH = "/io/github/shaheii/ProtoArcTouchpad/Agent"


class BlueZError(Exception):
    def __init__(self, message: str, dbus_name: str = "") -> None:
        super().__init__(message)
        self.dbus_name = dbus_name


def ensure_core_app():
    from PySide6.QtCore import QCoreApplication

    app = QCoreApplication.instance()
    if app is None:
        app = QCoreApplication([])
    return app


def system_bus(connection_name: str | None = None):
    from PySide6.QtDBus import QDBusConnection

    ensure_core_app()
    if connection_name:
        bus = QDBusConnection.connectToBus(QDBusConnection.BusType.SystemBus, connection_name)
    else:
        bus = QDBusConnection.systemBus()
    if not bus.isConnected():
        raise BlueZError(bus.lastError().message() or "System D-Bus is not available")
    return bus


def _unwrap(value):
    from PySide6.QtCore import QByteArray, QVariant
    from PySide6.QtDBus import QDBusObjectPath, QDBusVariant

    if isinstance(value, QDBusVariant):
        return _unwrap(value.variant())
    if isinstance(value, QVariant):
        if not value.isValid():
            return None
        return _unwrap(value.value())
    if isinstance(value, QDBusObjectPath):
        return value.path()
    if isinstance(value, QByteArray):
        return bytes(value.data())
    if isinstance(value, dict):
        return {_unwrap(key): _unwrap(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_unwrap(item) for item in value]
    return value


def _call(bus, path: str, interface: str, method: str, args: list | None = None, timeout_ms: int = 30000):
    from PySide6.QtDBus import QDBus, QDBusMessage

    message = QDBusMessage.createMethodCall(BLUEZ, path, interface, method)
    if args:
        message.setArguments(list(args))
    reply = bus.call(message, QDBus.CallMode.Block, timeout_ms)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        friendly = explain_bluez_error(reply.errorName(), reply.errorMessage())
        raise BlueZError(friendly, reply.errorName())
    return [_unwrap(item) for item in reply.arguments()]


def _looks_like_objects(value) -> bool:
    if not isinstance(value, dict):
        return False
    for item in value.values():
        return isinstance(item, dict)
    return True


def decode_busctl_variant(variant):
    if not isinstance(variant, dict) or "type" not in variant:
        return variant
    kind = variant["type"]
    data = variant["data"]
    if kind == "b":
        return bool(data)
    if kind == "d":
        return float(data)
    if kind in {"y", "n", "q", "i", "u", "x", "t", "h"}:
        return int(data)
    if kind in {"s", "o", "g"}:
        return data
    if kind == "as":
        return list(data)
    if kind == "ay":
        return bytes(data)
    if kind.startswith("a{") and isinstance(data, list):
        decoded = {}
        for key, item in data:
            decoded_key = decode_busctl_variant(key) if isinstance(key, dict) else key
            decoded[decoded_key] = decode_busctl_variant(item)
        return decoded
    return data


def parse_busctl_managed(payload: str) -> dict[str, dict[str, dict]]:
    document = json.loads(payload)
    result: dict[str, dict[str, dict]] = {}
    for path, interfaces in document.get("data", []):
        ifaces: dict[str, dict] = {}
        for iface_name, props in interfaces:
            parsed = {}
            for key, variant in props:
                parsed[key] = decode_busctl_variant(variant)
            ifaces[iface_name] = parsed
        result[path] = ifaces
    return result


def _managed_via_busctl() -> dict[str, dict[str, dict]] | None:
    try:
        proc = subprocess.run(
            [
                "busctl",
                "--system",
                "--json=short",
                "call",
                BLUEZ,
                "/",
                OBJECT_MANAGER,
                "GetManagedObjects",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        return parse_busctl_managed(proc.stdout)
    except (json.JSONDecodeError, TypeError, ValueError, KeyError):
        return None


def managed_objects(bus=None) -> dict[str, dict[str, dict]]:
    own = bus is None
    if own:
        bus = system_bus()
    try:
        args = _call(bus, "/", OBJECT_MANAGER, "GetManagedObjects", timeout_ms=8000)
    except BlueZError:
        fallback = _managed_via_busctl()
        if fallback is not None:
            return fallback
        raise
    if args and _looks_like_objects(args[0]):
        return args[0]
    fallback = _managed_via_busctl()
    if fallback is not None:
        return fallback
    if args and isinstance(args[0], dict):
        return args[0]
    raise BlueZError("BlueZ returned a device list this app could not read.")


def _devices_from_objects(objects: dict) -> list[BtDevice]:
    found: list[BtDevice] = []
    for path, ifaces in objects.items():
        if not isinstance(ifaces, dict) or "org.bluez.Device1" not in ifaces:
            continue
        props = ifaces.get("org.bluez.Device1") or {}
        battery = ifaces.get("org.bluez.Battery1") or None
        if not isinstance(props, dict):
            continue
        found.append(device_from_properties(str(path), props, battery if isinstance(battery, dict) else None))
    return found


def list_devices(bus=None) -> list[BtDevice]:
    return _devices_from_objects(managed_objects(bus))


def adapter_state(bus=None) -> tuple[str | None, bool | None]:
    objects = managed_objects(bus)
    for path, ifaces in objects.items():
        adapter = ifaces.get("org.bluez.Adapter1") if isinstance(ifaces, dict) else None
        if isinstance(adapter, dict):
            return str(path), bool(adapter.get("Powered"))
    return None, None


def ensure_powered(bus=None) -> str:
    bus = bus or system_bus()
    path, powered = adapter_state(bus)
    if path is None:
        raise BlueZError("No Bluetooth adapter found. A Bluetooth 4+ adapter is required.")
    if not powered:
        set_property(bus, path, "org.bluez.Adapter1", "Powered", True)
    return path


def set_property(bus, path: str, interface: str, name: str, value) -> None:
    from PySide6.QtDBus import QDBusVariant

    _call(bus, path, PROPERTIES, "Set", [interface, name, QDBusVariant(value)], timeout_ms=15000)


def start_discovery(bus=None) -> None:
    bus = bus or system_bus()
    path = ensure_powered(bus)
    try:
        set_property(bus, path, "org.bluez.Adapter1", "Discoverable", False)
    except BlueZError:
        pass
    try:
        from PySide6.QtDBus import QDBusVariant

        _call(
            bus,
            path,
            "org.bluez.Adapter1",
            "SetDiscoveryFilter",
            [{"Transport": QDBusVariant("le")}],
            timeout_ms=5000,
        )
    except BlueZError:
        # Dual-mode discovery still sees LE advertisements.
        pass
    try:
        _call(bus, path, "org.bluez.Adapter1", "StartDiscovery", timeout_ms=8000)
    except BlueZError as exc:
        if "InProgress" not in exc.dbus_name and "in progress" not in str(exc).lower():
            raise


def stop_discovery(bus=None) -> None:
    bus = bus or system_bus()
    path, _powered = adapter_state(bus)
    if not path:
        return
    try:
        _call(bus, path, "org.bluez.Adapter1", "StopDiscovery", timeout_ms=8000)
    except BlueZError:
        return


def find_device(address: str, bus=None) -> BtDevice:
    from protoarc_touchpad.bluez_logic import normalize_mac

    wanted = normalize_mac(address)
    for device in list_devices(bus):
        if device.address == wanted:
            return device
    suffix = mac_to_device_suffix(wanted)
    raise BlueZError(
        f"{wanted} is not in BlueZ's device list. Hold the channel button until the LED blinks fast, then scan again."
        f" (looked for {suffix})"
    )


def remove_device(address: str, bus=None) -> None:
    bus = bus or system_bus()
    device = find_device(address, bus)
    adapter, _powered = adapter_state(bus)
    if adapter is None:
        raise BlueZError("No Bluetooth adapter found.")
    from PySide6.QtDBus import QDBusObjectPath

    _call(bus, adapter, "org.bluez.Adapter1", "RemoveDevice", [QDBusObjectPath(device.path)], timeout_ms=20000)


def pair_trust_connect(address: str, progress: Callable[[str], None] | None = None, bus=None) -> str:
    """Pair, trust, and connect. Caller should run this off the GUI thread with its own bus."""

    def say(text: str) -> None:
        if progress:
            progress(text)

    bus = bus or system_bus("protoarc-pair")
    say("Stopping discovery so the connection is not aborted")
    stop_discovery(bus)
    device = find_device(address, bus)
    if not device.paired:
        say(f"Pairing {device.address}")
        try:
            _call(bus, device.path, "org.bluez.Device1", "Pair", timeout_ms=90000)
        except BlueZError as exc:
            if "AlreadyExists" not in exc.dbus_name and "already" not in str(exc).lower():
                raise
            say("Already paired, continuing")
    else:
        say(f"{device.address} is already paired")
    say("Marking the device trusted so it can reconnect")
    set_property(bus, device.path, "org.bluez.Device1", "Trusted", True)
    say("Connecting")
    try:
        _call(bus, device.path, "org.bluez.Device1", "Connect", timeout_ms=60000)
    except BlueZError as exc:
        if "le-connection-abort-by-local" in str(exc).lower() or "Abort" in exc.dbus_name:
            say("Connection was aborted. Stopping discovery and retrying once")
            stop_discovery(bus)
            time.sleep(0.6)
            _call(bus, device.path, "org.bluez.Device1", "Connect", timeout_ms=60000)
        elif "already connected" in str(exc).lower():
            pass
        else:
            raise
    say("Waiting for the kernel touchpad")
    node = None
    binding = None
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        node = find_protoarc_input(read_proc_input())
        binding = hid_binding()
        if node is not None:
            break
        time.sleep(0.4)
    event = node.event_nodes[0] if node and node.event_nodes else None
    driver = binding.driver if binding else "not bound yet"
    if node is None:
        return (
            f"Connected to {device.address}, but the touchpad input device has not appeared yet. "
            f"HID driver: {driver}. If the cursor never moves, confirm uhid is loaded and the driver is hid-multitouch."
        )
    return f"Connected to {device.address}. Input device {event or node.name}, driver {driver}."


def register_agent(parent=None):
    """Register a NoInputNoOutput agent so Just-Works pairing can finish without a desktop prompt.

    If the desktop already owns the default agent, BlueZ keeps using that one. We still register
    so a session with no agent can pair the pad.
    """
    from PySide6.QtCore import ClassInfo, QObject, Slot
    from PySide6.QtDBus import QDBusAbstractAdaptor, QDBusObjectPath

    @ClassInfo(**{"D-Bus Interface": "org.bluez.Agent1"})
    class _Agent(QDBusAbstractAdaptor):
        def __init__(self, owner):
            super().__init__(owner)

        @Slot()
        def Release(self):
            return

        @Slot(QDBusObjectPath, result=str)
        def RequestPinCode(self, device):  # noqa: ARG002
            return "0000"

        @Slot(QDBusObjectPath, str)
        def DisplayPinCode(self, device, pincode):  # noqa: ARG002
            return

        @Slot(QDBusObjectPath, result="uint")
        def RequestPasskey(self, device):  # noqa: ARG002
            return 0

        @Slot(QDBusObjectPath, "uint", "ushort")
        def DisplayPasskey(self, device, passkey, entered):  # noqa: ARG002
            return

        @Slot(QDBusObjectPath, "uint")
        def RequestConfirmation(self, device, passkey):  # noqa: ARG002
            return

        @Slot(QDBusObjectPath)
        def RequestAuthorization(self, device):  # noqa: ARG002
            return

        @Slot(QDBusObjectPath, str)
        def AuthorizeService(self, device, uuid):  # noqa: ARG002
            # HID (00001812) and battery (0000180f) are the services this pad exposes.
            return

        @Slot()
        def Cancel(self):
            return

    owner = parent or QObject()
    adaptor = _Agent(owner)
    bus = system_bus()
    if not bus.registerObject(AGENT_PATH, owner):
        # Already registered in this process.
        return owner, adaptor
    try:
        from PySide6.QtDBus import QDBusObjectPath as Path

        _call(
            bus,
            "/org/bluez",
            "org.bluez.AgentManager1",
            "RegisterAgent",
            [Path(AGENT_PATH), "NoInputNoOutput"],
            timeout_ms=8000,
        )
    except BlueZError:
        return owner, adaptor
    return owner, adaptor
