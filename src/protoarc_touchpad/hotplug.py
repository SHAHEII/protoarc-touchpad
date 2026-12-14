# SPDX-License-Identifier: GPL-3.0-or-later
"""Re-apply settings when the pad reappears.

Bluetooth reconnect resets libinput to defaults (tapping off). This watcher listens for
udev input events and polls BlueZ Connected, then applies the saved settings once per
new input node.
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable

from protoarc_touchpad.detect import find_protoarc_input, read_proc_input


class UdevMonitor:
    """Netlink udev monitor for the input subsystem. fd is None when libudev is missing."""

    def __init__(self) -> None:
        self.fd: int | None = None
        self._lib = None
        self._udev = None
        self._monitor = None
        try:
            lib = ctypes.CDLL("libudev.so.1")
        except OSError:
            return
        lib.udev_new.restype = ctypes.c_void_p
        lib.udev_monitor_new_from_netlink.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        lib.udev_monitor_new_from_netlink.restype = ctypes.c_void_p
        lib.udev_monitor_filter_add_match_subsystem_devtype.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
        ]
        lib.udev_monitor_enable_receiving.argtypes = [ctypes.c_void_p]
        lib.udev_monitor_get_fd.argtypes = [ctypes.c_void_p]
        lib.udev_monitor_get_fd.restype = ctypes.c_int
        lib.udev_monitor_receive_device.argtypes = [ctypes.c_void_p]
        lib.udev_monitor_receive_device.restype = ctypes.c_void_p
        lib.udev_device_unref.argtypes = [ctypes.c_void_p]
        udev = lib.udev_new()
        if not udev:
            return
        monitor = lib.udev_monitor_new_from_netlink(udev, b"udev")
        if not monitor:
            return
        lib.udev_monitor_filter_add_match_subsystem_devtype(monitor, b"input", None)
        lib.udev_monitor_enable_receiving(monitor)
        fd = lib.udev_monitor_get_fd(monitor)
        if fd < 0:
            return
        self._lib = lib
        self._udev = udev
        self._monitor = monitor
        self.fd = fd

    def drain(self) -> int:
        if self._lib is None or self._monitor is None:
            return 0
        count = 0
        while True:
            device = self._lib.udev_monitor_receive_device(self._monitor)
            if not device:
                break
            count += 1
            self._lib.udev_device_unref(device)
        return count


def current_event_node() -> str | None:
    node = find_protoarc_input(read_proc_input())
    if node is None or not node.event_nodes:
        return None
    return node.event_nodes[0]


class ReapplyController:
    """Decides when a hotplug transition should re-apply settings. No Qt dependency."""

    def __init__(self) -> None:
        self._signature: tuple[str | None, bool] | None = None

    def observe(self, event_node: str | None, connected: bool) -> bool:
        """Return True when the pad just became ready or its event node changed."""
        signature = (event_node, connected and event_node is not None)
        previous = self._signature
        self._signature = signature
        if event_node is None:
            return False
        if previous is None:
            return True
        return signature != previous and signature[0] is not None


def run_watch(on_log: Callable[[str], None] | None = None) -> int:
    """Block in a Qt event loop until the process is stopped."""
    import sys

    from PySide6.QtCore import SLOT, QCoreApplication, QObject, QSocketNotifier, QTimer, Slot

    from protoarc_touchpad.backends.apply import apply_settings
    from protoarc_touchpad.bluez import list_devices, system_bus
    from protoarc_touchpad.session import detect_session
    from protoarc_touchpad.settings_store import load_settings
    from protoarc_touchpad.status import is_protoarc_connected

    def log(text: str) -> None:
        print(text, flush=True)
        if on_log:
            on_log(text)

    app = QCoreApplication.instance() or QCoreApplication(sys.argv)

    class Watcher(QObject):
        def __init__(self) -> None:
            super().__init__()
            self.controller = ReapplyController()
            self.udev = UdevMonitor()
            self.debounce = QTimer(self)
            self.debounce.setSingleShot(True)
            self.debounce.setInterval(500)
            self.debounce.timeout.connect(self.apply_if_ready)
            self.poll = QTimer(self)
            self.poll.setInterval(2000)
            self.poll.timeout.connect(self.consider)
            self.poll.start()
            if self.udev.fd is not None:
                self.notifier = QSocketNotifier(self.udev.fd, QSocketNotifier.Type.Read, self)
                self.notifier.activated.connect(self.on_udev)
                log("Watching udev input events and BlueZ")
            else:
                log("libudev monitor unavailable; polling every 2 seconds")
            self._connect_bluez_signal()
            self.consider()

        def _connect_bluez_signal(self) -> None:
            try:
                bus = system_bus()
            except Exception as exc:
                log(f"BlueZ signals unavailable: {exc}")
                return
            connected = bus.connect(
                "org.bluez",
                "",
                "org.freedesktop.DBus.Properties",
                "PropertiesChanged",
                "sa{sv}as",
                self,
                SLOT("on_bluez_properties(QString,QVariantMap,QStringList)"),
            )
            if connected:
                log("Listening for BlueZ PropertiesChanged")
            else:
                log("BlueZ PropertiesChanged could not be subscribed; polling instead")

        @Slot(str, "QVariantMap", "QStringList")
        def on_bluez_properties(self, interface, changed, invalidated):  # noqa: ARG002
            if interface == "org.bluez.Device1":
                self.schedule()

        def on_udev(self, *_args) -> None:
            self.udev.drain()
            self.schedule()

        def schedule(self) -> None:
            self.debounce.start()

        def consider(self) -> None:
            event = current_event_node()
            connected = False
            try:
                connected = is_protoarc_connected(list_devices())
            except Exception:
                connected = event is not None
            if self.controller.observe(event, connected):
                self.schedule()

        def apply_if_ready(self) -> None:
            event = current_event_node()
            if event is None:
                return
            settings = load_settings()
            if not settings.reapply_on_reconnect:
                log(f"{event} is present; re-apply is turned off in settings")
                return
            session = detect_session()
            log(f"Re-applying touchpad settings for {event}")
            try:
                results = apply_settings(settings, session)
            except Exception as exc:
                log(f"Apply failed: {exc}")
                return
            for result in results:
                state = "ok" if result.ok else "not applied"
                log(f"  {result.backend}: {state}: {result.detail}")

    _watcher = Watcher()
    return app.exec()
