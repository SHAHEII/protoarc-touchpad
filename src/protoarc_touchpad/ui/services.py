# SPDX-License-Identifier: GPL-3.0-or-later
"""Glue between the window and BlueZ, settings, and diagnostics."""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread, Signal

from protoarc_touchpad.bluez_logic import is_protoarc, stale_entries
from protoarc_touchpad.models import (
    ApplyResult,
    BtDevice,
    DiagnosticReport,
    SessionInfo,
    StatusSnapshot,
    TouchpadSettings,
)
from protoarc_touchpad.session import backend_summary, detect_session, gesture_help


class _PairThread(QThread):
    progress = Signal(str)
    finished_with = Signal(bool, str)

    def __init__(self, address: str) -> None:
        super().__init__()
        self.address = address

    def run(self) -> None:
        from protoarc_touchpad.bluez import BlueZError, pair_trust_connect

        try:
            message = pair_trust_connect(self.address, self.progress.emit)
        except BlueZError as exc:
            self.finished_with.emit(False, str(exc))
        except Exception as exc:
            self.finished_with.emit(False, f"Pairing failed: {exc}")
        else:
            self.finished_with.emit(True, message)


class LiveServices(QObject):
    """Real machine services. Safe to construct when bluetoothd is absent."""

    def __init__(self) -> None:
        super().__init__()
        self._devices: list[BtDevice] | None = None
        self._error: str | None = None
        self._powered: bool | None = None
        self._scanning = False
        self._worker: _PairThread | None = None
        self._agent = None
        self._gesture: str | None = None
        try:
            from protoarc_touchpad.bluez import register_agent

            self._agent = register_agent(self)
        except Exception:
            self._agent = None
        self.poll()

    def poll(self) -> None:
        try:
            from protoarc_touchpad.bluez import adapter_state, list_devices

            self._devices = list_devices()
            _path, self._powered = adapter_state()
            self._error = None
        except Exception as exc:
            self._devices = None
            self._powered = None
            self._error = str(exc)

    def snapshot(self) -> StatusSnapshot:
        from protoarc_touchpad.detect import find_protoarc_input, hid_binding, read_proc_input
        from protoarc_touchpad.status import derive_status

        session = self.session()
        return derive_status(
            devices=self._devices,
            adapter_powered=self._powered,
            input_node=find_protoarc_input(read_proc_input()),
            binding=hid_binding(),
            session=session,
            backend_summary=backend_summary(session),
            bluez_error=self._error,
        )

    def devices(self) -> list[BtDevice]:
        if not self._devices:
            return []
        return [device for device in self._devices if is_protoarc(device)]

    def scanning(self) -> bool:
        return self._scanning

    def start_scan(self) -> str:
        from protoarc_touchpad.bluez import BlueZError, start_discovery

        try:
            start_discovery()
        except BlueZError as exc:
            self._scanning = False
            return str(exc)
        except Exception as exc:
            self._scanning = False
            return f"Could not start scanning: {exc}"
        self._scanning = True
        self.poll()
        return ""

    def stop_scan(self) -> None:
        self._scanning = False
        try:
            from protoarc_touchpad.bluez import stop_discovery

            stop_discovery()
        except Exception:
            return

    def pair(self, address: str, on_progress, on_done) -> None:
        if self._worker is not None and self._worker.isRunning():
            on_done(False, "Pairing is already running.")
            return
        self.stop_scan()

        def finished(ok: bool, message: str) -> None:
            self.poll()
            on_done(ok, message)

        self._worker = _PairThread(address)
        self._worker.progress.connect(on_progress)
        self._worker.finished_with.connect(finished)
        self._worker.start()

    def remove(self, address: str) -> tuple[bool, str]:
        from protoarc_touchpad.bluez import BlueZError, remove_device

        try:
            remove_device(address)
        except BlueZError as exc:
            return False, str(exc)
        except Exception as exc:
            return False, str(exc)
        self.poll()
        return True, f"Removed {address}."

    def stale(self, keep: str | None) -> list[BtDevice]:
        return stale_entries(self.devices(), keep)

    def load_settings(self) -> TouchpadSettings:
        from protoarc_touchpad.settings_store import load_settings

        return load_settings()

    def apply_settings(self, settings: TouchpadSettings) -> list[ApplyResult]:
        from protoarc_touchpad.backends.apply import apply_settings
        from protoarc_touchpad.persist import disable_reapply, enable_reapply
        from protoarc_touchpad.settings_store import save_settings

        path = save_settings(settings)
        results = apply_settings(settings, self.session())
        if settings.reapply_on_reconnect:
            _ok, note = enable_reapply()
        else:
            _ok, note = disable_reapply()
        results.append(ApplyResult("saved", True, f"Saved {path}. {note}"))
        return results

    def diagnostics(self) -> DiagnosticReport:
        from protoarc_touchpad.diagnostics import collect_report

        return collect_report()

    def install_udev(self) -> tuple[bool, str]:
        from protoarc_touchpad.udev_install import pkexec_install

        return pkexec_install()

    def reapply_installed(self) -> bool:
        from protoarc_touchpad.persist import reapply_installed

        return reapply_installed()

    def session(self) -> SessionInfo:
        return detect_session()

    def gesture_text(self) -> str:
        if self._gesture is None:
            from protoarc_touchpad.backends.x11 import xgesture_available

            self._gesture = gesture_help(self.session(), xgesture_available() if self.session().is_x11 else None)
        return self._gesture


class PreviewServices:
    """Static data so the window can be built without hardware or BlueZ."""

    def __init__(self) -> None:
        self._scanning = False
        session = detect_session()
        self._session = session
        self._devices = [
            BtDevice(
                path="/org/bluez/hci0/dev_E6_44_88_2C_74_27",
                address="E6:44:88:2C:74:27",
                name="ProtoArc T1 Plus",
                alias="ProtoArc T1 Plus",
                paired=False,
                bonded=False,
                trusted=False,
                connected=False,
                rssi=-52,
                appearance=0x03C1,
                icon="input-keyboard",
                uuids=("00001812-0000-1000-8000-00805f9b34fb",),
                battery=81,
                adapter="/org/bluez/hci0",
            )
        ]

    def poll(self) -> None:
        return

    def snapshot(self) -> StatusSnapshot:
        from protoarc_touchpad.status import derive_status

        return derive_status(
            devices=self._devices,
            adapter_powered=True,
            input_node=None,
            binding=None,
            session=self._session,
            backend_summary=backend_summary(self._session),
        )

    def devices(self) -> list[BtDevice]:
        return list(self._devices)

    def scanning(self) -> bool:
        return self._scanning

    def start_scan(self) -> str:
        self._scanning = True
        return ""

    def stop_scan(self) -> None:
        self._scanning = False

    def pair(self, address: str, on_progress, on_done) -> None:
        on_progress(f"Preview mode does not pair {address}.")
        on_done(False, "Preview mode does not talk to BlueZ.")

    def remove(self, address: str) -> tuple[bool, str]:
        return False, f"Preview mode cannot remove {address}."

    def stale(self, keep: str | None) -> list[BtDevice]:
        return stale_entries(self._devices, keep)

    def load_settings(self) -> TouchpadSettings:
        return TouchpadSettings()

    def apply_settings(self, settings: TouchpadSettings) -> list[ApplyResult]:
        return [ApplyResult("preview", True, "Preview mode does not change the system.")]

    def diagnostics(self) -> DiagnosticReport:
        from protoarc_touchpad.models import Check

        checks = [
            Check("BlueZ", "info", "Preview mode skipped the live checks"),
            Check("Input node", "info", "No hardware probe in preview mode"),
        ]
        text = "ProtoArc Touchpad diagnostics\n=============================\n[INFO] Preview mode\n"
        return DiagnosticReport(checks, text)

    def install_udev(self) -> tuple[bool, str]:
        return False, "Preview mode does not install system files."

    def reapply_installed(self) -> bool:
        return False

    def session(self) -> SessionInfo:
        return self._session

    def gesture_text(self) -> str:
        return gesture_help(self._session, False if self._session.is_x11 else None)
