# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

from protoarc_touchpad.detect import (
    find_protoarc_input,
    hid_binding,
    is_protoarc_input,
    module_present,
    parse_hid_modalias,
    parse_input_modalias,
    parse_proc_input,
)

PROC = """
I: Bus=0005 Vendor=04e8 Product=7021 Version=0125
N: Name="ProtoArc T1 Plus Touchpad"
P: Phys=aa:bb
S: Sysfs=/devices/virtual/misc/uhid/0005:04E8:7021.0001/input/input23
U: Uniq=
H: Handlers=event14 mouse1
B: PROP=5
B: EV=b

I: Bus=0003 Vendor=1234 Product=5678 Version=0111
N: Name="Other Mouse"
H: Handlers=event3 mouse0
B: PROP=0

I: Bus=0005 Vendor=04e8 Product=7021 Version=0125
N: Name="ProtoArc T1 Plus"
H: Handlers=event9
B: PROP=0
"""


def test_parse_proc_input_finds_touchpad():
    nodes = parse_proc_input(PROC)
    assert len(nodes) == 3
    pad = find_protoarc_input(nodes)
    assert pad is not None
    assert pad.name == "ProtoArc T1 Plus Touchpad"
    assert pad.bus == 0x0005
    assert pad.vendor == 0x04E8
    assert pad.product == 0x7021
    assert pad.version == 0x0125
    assert pad.event_nodes == ("event14",)
    assert pad.prop == 5
    assert pad.sysfs.endswith("input23")
    assert not is_protoarc_input(nodes[1])


def test_modaliases():
    input_id = parse_input_modalias("input:b0005v04E8p7021e0125-e0,1,2,...")
    assert input_id == {"bus": 5, "vendor": 0x04E8, "product": 0x7021, "version": 0x0125}
    hid = parse_hid_modalias("hid:b0005g0002v000004E8p00007021")
    assert hid["group"] == 2
    assert hid["vendor"] == 0x04E8
    assert hid["product"] == 0x7021
    assert parse_input_modalias("not-a-modalias") is None


def test_hid_driver_symlink(tmp_path: Path):
    device = tmp_path / "bus" / "hid" / "devices" / "0005:04E8:7021.0003"
    driver = tmp_path / "bus" / "hid" / "drivers" / "hid-multitouch"
    device.mkdir(parents=True)
    driver.mkdir(parents=True)
    (device / "driver").symlink_to("../../drivers/hid-multitouch")
    binding = hid_binding(tmp_path)
    assert binding is not None
    assert binding.driver == "hid-multitouch"
    assert binding.sysfs_name == "0005:04E8:7021.0003"


def test_samsung_driver_and_modules(tmp_path: Path):
    device = tmp_path / "bus" / "hid" / "devices" / "0005:04E8:7021.0001"
    device.mkdir(parents=True)
    (device / "driver").symlink_to("../../../../bus/hid/drivers/samsung")
    binding = hid_binding(tmp_path)
    assert binding is not None
    assert binding.driver == "samsung"
    module = tmp_path / "module" / "uhid"
    module.mkdir(parents=True)
    assert module_present("uhid", tmp_path)
    assert module_present("hid-multitouch", tmp_path) is False
