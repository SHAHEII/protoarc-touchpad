# SPDX-License-Identifier: GPL-3.0-or-later
"""Set xf86-input-libinput properties through libXi. The xinput binary is not required."""

from __future__ import annotations

import ctypes
import os
from ctypes import c_char_p, c_int, c_long, c_ubyte, c_ulong, c_void_p

from protoarc_touchpad.backends.plan import x11_properties
from protoarc_touchpad.constants import KERNEL_NAME
from protoarc_touchpad.models import ApplyResult, TouchpadSettings

XI_ALL_DEVICES = 0
PROP_MODE_REPLACE = 0
SUCCESS = 0


class _XIDeviceInfo(ctypes.Structure):
    """XI2 XIDeviceInfo. There is no leading `type` field, and deviceid is an int.

    An XInput1-shaped struct makes `name` land on `use` (often 3). Decoding that
    pointer is a SIGSEGV inside libc, which Python cannot catch.
    """

    _fields_ = [
        ("deviceid", c_int),
        ("name", c_void_p),
        ("use", c_int),
        ("attachment", c_int),
        ("enabled", c_int),
        ("num_classes", c_int),
        ("classes", c_void_p),
    ]


class _XErrorEvent(ctypes.Structure):
    _fields_ = [
        ("type", c_int),
        ("display", c_void_p),
        ("resourceid", c_ulong),
        ("serial", c_ulong),
        ("error_code", c_ubyte),
        ("request_code", c_ubyte),
        ("minor_code", c_ubyte),
    ]


_ERROR = {"code": 0}
_HANDLER_REF = None
_ERROR_HANDLER = ctypes.CFUNCTYPE(c_int, c_void_p, ctypes.POINTER(_XErrorEvent))
_MAX_DEVICES = 256


def _error_handler(display, event):  # noqa: ANN001
    if event:
        _ERROR["code"] = int(event.contents.error_code)
    return 0


def _decode_device_name(pointer: int | None) -> str:
    """Read a C string only when the pointer cannot be a small integer field."""
    if not pointer or pointer < 0x10000:
        return ""
    try:
        raw = ctypes.string_at(pointer)
    except (OSError, ValueError):
        return ""
    text = raw.split(b"\x00", 1)[0]
    return text.decode("utf-8", "replace")


def _libs():
    x11 = ctypes.CDLL("libX11.so.6")
    xi = ctypes.CDLL("libXi.so.6")
    x11.XOpenDisplay.argtypes = [c_char_p]
    x11.XOpenDisplay.restype = c_void_p
    x11.XCloseDisplay.argtypes = [c_void_p]
    x11.XInternAtom.argtypes = [c_void_p, c_char_p, c_int]
    x11.XInternAtom.restype = c_ulong
    x11.XFlush.argtypes = [c_void_p]
    x11.XSync.argtypes = [c_void_p, c_int]
    x11.XSetErrorHandler.argtypes = [_ERROR_HANDLER]
    x11.XSetErrorHandler.restype = _ERROR_HANDLER
    x11.XQueryExtension.argtypes = [c_void_p, c_char_p, ctypes.POINTER(c_int), ctypes.POINTER(c_int), ctypes.POINTER(c_int)]
    x11.XQueryExtension.restype = c_int
    xi.XIQueryDevice.argtypes = [c_void_p, c_int, ctypes.POINTER(c_int)]
    xi.XIQueryDevice.restype = ctypes.POINTER(_XIDeviceInfo)
    xi.XIFreeDeviceInfo.argtypes = [ctypes.POINTER(_XIDeviceInfo)]
    xi.XIChangeProperty.argtypes = [
        c_void_p,
        c_int,
        c_ulong,
        c_ulong,
        c_int,
        c_int,
        c_void_p,
        c_int,
    ]
    xi.XIChangeProperty.restype = c_int
    xi.XIGetProperty.argtypes = [
        c_void_p,
        c_int,
        c_ulong,
        c_long,
        c_long,
        c_int,
        c_ulong,
        ctypes.POINTER(c_ulong),
        ctypes.POINTER(c_int),
        ctypes.POINTER(c_ulong),
        ctypes.POINTER(c_ulong),
        ctypes.POINTER(ctypes.POINTER(c_ubyte)),
    ]
    xi.XIGetProperty.restype = c_int
    x11.XFree.argtypes = [c_void_p]
    return x11, xi


def xgesture_available() -> bool | None:
    if not os.environ.get("DISPLAY"):
        return None
    try:
        x11, _xi = _libs()
    except OSError:
        return None
    display = x11.XOpenDisplay(None)
    if not display:
        return None
    try:
        opcode = c_int()
        event = c_int()
        error = c_int()
        found = x11.XQueryExtension(display, b"XGesture", ctypes.byref(opcode), ctypes.byref(event), ctypes.byref(error))
        return bool(found)
    finally:
        x11.XCloseDisplay(display)


def _install_error_handler(x11) -> None:
    global _HANDLER_REF
    _HANDLER_REF = _ERROR_HANDLER(_error_handler)
    x11.XSetErrorHandler(_HANDLER_REF)


def _query_names(display, x11, xi) -> list[tuple[int, str]]:
    _install_error_handler(x11)
    count = c_int(0)
    info = xi.XIQueryDevice(display, XI_ALL_DEVICES, ctypes.byref(count))
    if not info:
        return []
    total = count.value
    if total < 0 or total > _MAX_DEVICES:
        xi.XIFreeDeviceInfo(info)
        raise RuntimeError(f"XIQueryDevice returned an implausible device count ({total})")
    found: list[tuple[int, str]] = []
    try:
        for index in range(total):
            entry = info[index]
            found.append((int(entry.deviceid), _decode_device_name(entry.name)))
    finally:
        xi.XIFreeDeviceInfo(info)
    return found


def list_device_names() -> list[tuple[int, str]]:
    x11, xi = _libs()
    display = x11.XOpenDisplay(None)
    if not display:
        raise RuntimeError("Could not open the X display")
    try:
        return _query_names(display, x11, xi)
    finally:
        x11.XCloseDisplay(display)


def matching_device_ids(names: list[tuple[int, str]] | None = None) -> list[int]:
    devices = names if names is not None else list_device_names()
    target = KERNEL_NAME.casefold()
    ids = [device_id for device_id, name in devices if name.casefold() == target or name.casefold().startswith("protoarc t1 plus")]
    return ids


def apply_x11(settings: TouchpadSettings) -> ApplyResult:
    if not os.environ.get("DISPLAY"):
        return ApplyResult("x11", False, "DISPLAY is not set, so X11 properties were not changed.")
    try:
        x11, xi = _libs()
    except OSError as exc:
        return ApplyResult("x11", False, f"libXi or libX11 is not available ({exc}).")
    display = x11.XOpenDisplay(None)
    if not display:
        return ApplyResult("x11", False, "Could not open the X display.")
    try:
        ids = [
            device_id
            for device_id, name in _query_names(display, x11, xi)
            if name.casefold() == KERNEL_NAME.casefold() or "protoarc t1 plus" in name.casefold()
        ]
        if not ids:
            return ApplyResult(
                "x11",
                False,
                "X11 is running but ProtoArc T1 Plus Touchpad is not in the device list yet.",
            )
        integer = x11.XInternAtom(display, b"INTEGER", False)
        floating = x11.XInternAtom(display, b"FLOAT", False)
        applied: list[str] = []
        failed: list[str] = []
        for device_id in ids:
            for prop in x11_properties(settings):
                atom = x11.XInternAtom(display, prop.name.encode("utf-8"), False)
                type_atom = floating if prop.type_name == "FLOAT" else integer
                fmt = 32 if prop.type_name == "FLOAT" else 8
                buffer = ctypes.create_string_buffer(prop.data)
                _ERROR["code"] = 0
                xi.XIChangeProperty(
                    display,
                    device_id,
                    atom,
                    type_atom,
                    fmt,
                    PROP_MODE_REPLACE,
                    ctypes.cast(buffer, c_void_p),
                    prop.count,
                )
                x11.XSync(display, False)
                if _ERROR["code"]:
                    failed.append(f"{prop.name} (X error {_ERROR['code']})")
                else:
                    applied.append(prop.name)
        if not applied:
            return ApplyResult("x11", False, "No libinput properties were accepted: " + "; ".join(failed))
        detail = f"Set {len(applied)} libinput properties on X device id {', '.join(str(i) for i in ids)}."
        if failed:
            detail += " Skipped: " + "; ".join(failed) + "."
        return ApplyResult("x11", True, detail)
    finally:
        x11.XCloseDisplay(display)


def read_property(device_id: int, name: str) -> bytes | None:
    """Read one XI property. Used by diagnostics. Returns None when it is missing."""
    if not os.environ.get("DISPLAY"):
        return None
    try:
        x11, xi = _libs()
    except OSError:
        return None
    display = x11.XOpenDisplay(None)
    if not display:
        return None
    try:
        atom = x11.XInternAtom(display, name.encode("utf-8"), True)
        if atom == 0:
            return None
        type_ret = c_ulong()
        fmt = c_int()
        nitems = c_ulong()
        after = c_ulong()
        data = ctypes.POINTER(c_ubyte)()
        status = xi.XIGetProperty(
            display,
            device_id,
            atom,
            0,
            64,
            False,
            0,
            ctypes.byref(type_ret),
            ctypes.byref(fmt),
            ctypes.byref(nitems),
            ctypes.byref(after),
            ctypes.byref(data),
        )
        if status != SUCCESS or not data:
            return None
        width = 1 if fmt.value == 8 else 4
        size = int(nitems.value) * width
        raw = ctypes.string_at(data, size)
        x11.XFree(data)
        return raw
    finally:
        x11.XCloseDisplay(display)
