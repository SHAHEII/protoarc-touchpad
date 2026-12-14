# SPDX-License-Identifier: GPL-3.0-or-later
"""The XI2 struct layout is what kept Diagnostics and Apply from SIGSEGV on X11."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time

import pytest

from protoarc_touchpad.backends.x11 import _decode_device_name, _XIDeviceInfo


def test_xi_device_info_matches_the_xi2_header():
    """Offsets measured from XIDeviceInfo in libXi on LP64 (gcc, XInput2.h)."""
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        pytest.skip("XIDeviceInfo padding assertion is for 64-bit")
    assert _XIDeviceInfo.deviceid.offset == 0
    assert _XIDeviceInfo.deviceid.size == ctypes.sizeof(ctypes.c_int)
    # The crashing struct put `name` at 16, which is `use` in the real struct.
    assert _XIDeviceInfo.name.offset == 8
    assert _XIDeviceInfo.name.offset != 16
    assert _XIDeviceInfo.use.offset == 16
    assert _XIDeviceInfo.attachment.offset == 20
    assert _XIDeviceInfo.enabled.offset == 24
    assert _XIDeviceInfo.num_classes.offset == 28
    assert _XIDeviceInfo.classes.offset == 32
    assert ctypes.sizeof(_XIDeviceInfo) == 40


def test_small_integer_is_not_treated_as_a_name_pointer():
    # `use` on a slave pointer is often 3. Decoding that as a char* is the SIGSEGV.
    assert _decode_device_name(3) == ""
    assert _decode_device_name(0) == ""
    assert _decode_device_name(None) == ""


def test_xi_query_device_survives_a_real_x_server():
    xvfb = shutil.which("Xvfb")
    if xvfb is None:
        pytest.skip("Xvfb is not installed")
    display = f":{90 + (os.getpid() % 50)}"
    server = subprocess.Popen(
        [xvfb, display, "-screen", "0", "640x480x24"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        script = (
            "from protoarc_touchpad.backends.x11 import list_device_names\n"
            "for device_id, name in list_device_names():\n"
            "    print(f'{device_id}\\t{name}')\n"
        )
        result = None
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if server.poll() is not None:
                pytest.skip(f"Xvfb exited before {display} was ready")
            result = subprocess.run(
                [sys.executable, "-c", script],
                env={**os.environ, "DISPLAY": display},
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            if result.returncode == 0 and "\t" in result.stdout:
                break
            time.sleep(0.15)
        assert result is not None
    finally:
        server.terminate()
        try:
            server.wait(timeout=3)
        except subprocess.TimeoutExpired:
            server.kill()
    assert result.returncode == 0, result.stderr
    names = []
    for line in result.stdout.splitlines():
        if "\t" not in line:
            continue
        _device_id, name = line.split("\t", 1)
        names.append(name)
        assert name
        assert name.isprintable()
    assert any("pointer" in name.casefold() for name in names)
