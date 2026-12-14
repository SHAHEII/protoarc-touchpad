# SPDX-License-Identifier: GPL-3.0-or-later
"""Write kcminputrc and, on a live KWin, the InputDevice D-Bus properties."""

from __future__ import annotations

import os
from pathlib import Path

from protoarc_touchpad.backends.plan import kwin_dbus_properties, plasma_sections
from protoarc_touchpad.iniutil import update_sections
from protoarc_touchpad.models import ApplyResult, TouchpadSettings
from protoarc_touchpad.paths import kcminputrc_path

KWIN_SERVICE = "org.kde.KWin"
KWIN_MANAGER = "/org/kde/KWin/InputDevice"
KWIN_DEVICE_IFACE = "org.kde.KWin.InputDevice"
KWIN_MANAGER_IFACE = "org.kde.KWin.InputDeviceManager"


def write_kcminputrc(
    settings: TouchpadSettings,
    path: Path | None = None,
    device_names: list[str] | None = None,
) -> Path:
    target = path or kcminputrc_path()
    try:
        existing = target.read_text(encoding="utf-8")
    except OSError:
        existing = ""
    updated = update_sections(existing, plasma_sections(settings, device_names))
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(updated, encoding="utf-8")
    os.replace(temporary, target)
    return target


def _session_bus():
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtDBus import QDBusConnection

    if QCoreApplication.instance() is None:
        QCoreApplication([])
    return QDBusConnection.sessionBus()


def kwin_device_paths() -> list[str]:
    from PySide6.QtDBus import QDBusMessage

    bus = _session_bus()
    if not bus.isConnected():
        return []
    message = QDBusMessage.createMethodCall(
        KWIN_SERVICE,
        KWIN_MANAGER,
        "org.freedesktop.DBus.Properties",
        "Get",
    )
    message.setArguments([KWIN_MANAGER_IFACE, "devices"])
    reply = bus.call(message, timeout=3000)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage or not reply.arguments():
        return []
    value = reply.arguments()[0]
    paths: list[str] = []
    # A variant wrapping a list of object paths.
    from PySide6.QtCore import QVariant
    from PySide6.QtDBus import QDBusObjectPath, QDBusVariant

    if isinstance(value, QDBusVariant):
        value = value.variant()
    if isinstance(value, QVariant):
        value = value.value()
    if isinstance(value, (list, tuple)):
        for item in value:
            if isinstance(item, QDBusObjectPath):
                paths.append(item.path())
            else:
                paths.append(str(item))
    return paths


def _get_prop(path: str, name: str):
    from PySide6.QtCore import QVariant
    from PySide6.QtDBus import QDBusMessage, QDBusVariant

    bus = _session_bus()
    message = QDBusMessage.createMethodCall(
        KWIN_SERVICE,
        path,
        "org.freedesktop.DBus.Properties",
        "Get",
    )
    message.setArguments([KWIN_DEVICE_IFACE, name])
    reply = bus.call(message, timeout=2000)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage or not reply.arguments():
        return None
    value = reply.arguments()[0]
    if isinstance(value, QDBusVariant):
        value = value.variant()
    if isinstance(value, QVariant):
        value = value.value()
    return value


def _set_prop(path: str, name: str, value: object) -> str | None:
    from PySide6.QtDBus import QDBusMessage, QDBusVariant

    bus = _session_bus()
    message = QDBusMessage.createMethodCall(
        KWIN_SERVICE,
        path,
        "org.freedesktop.DBus.Properties",
        "Set",
    )
    message.setArguments([KWIN_DEVICE_IFACE, name, QDBusVariant(value)])
    reply = bus.call(message, timeout=3000)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        return reply.errorMessage() or name
    return None


def apply_kwin_dbus(settings: TouchpadSettings) -> tuple[int, list[str]]:
    """Push settings to matching KWin input devices. Returns (count, errors)."""
    from protoarc_touchpad.constants import KERNEL_NAME, VID

    paths = kwin_device_paths()
    matched: list[str] = []
    for path in paths:
        name = str(_get_prop(path, "name") or "")
        vendor = _get_prop(path, "vendor")
        touchpad = _get_prop(path, "touchpad")
        try:
            vendor_int = int(vendor)
        except (TypeError, ValueError):
            vendor_int = -1
        name_match = "protoarc t1 plus" in name.casefold() or name.casefold() == KERNEL_NAME.casefold()
        if name_match or (touchpad and vendor_int == VID):
            matched.append(path)
    errors: list[str] = []
    props = kwin_dbus_properties(settings)
    for path in matched:
        for key, value in props.items():
            problem = _set_prop(path, key, value)
            if problem:
                errors.append(f"{key}: {problem}")
    return len(matched), errors


def apply_plasma(settings: TouchpadSettings, path: Path | None = None, use_dbus: bool = True) -> ApplyResult:
    target = write_kcminputrc(settings, path)
    messages = [
        f"Wrote Plasma libinput groups to {target.name} for vendor 1256, products 0 and 28705."
    ]
    ok = True
    if use_dbus:
        try:
            count, errors = apply_kwin_dbus(settings)
        except Exception as exc:  # Qt/DBus may be missing in odd environments
            count, errors = 0, [str(exc)]
        if count:
            messages.append(f"Updated {count} KWin input device(s) over D-Bus.")
        elif errors:
            messages.append("KWin D-Bus was not updated (" + "; ".join(errors[:3]) + "). The config file is in place for the next reconnect.")
        else:
            messages.append("KWin is not exposing this touchpad on the session bus. The config file will apply when KWin next reads it.")
        if errors and count:
            messages.append("Some KWin properties were rejected: " + "; ".join(errors[:4]))
    return ApplyResult("plasma", ok, " ".join(messages))
