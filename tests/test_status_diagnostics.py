# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

from protoarc_touchpad.bluez_logic import device_from_properties
from protoarc_touchpad.constants import HID_UUID, KERNEL_NAME
from protoarc_touchpad.diagnostics import evaluate
from protoarc_touchpad.models import HidBinding, InputNode, SessionInfo
from protoarc_touchpad.status import derive_status


def _pad(**props):
    base = {
        "Address": "E6:44:88:2C:74:27",
        "Name": "ProtoArc T1 Plus",
        "Paired": True,
        "Trusted": True,
        "Connected": False,
        "UUIDs": [HID_UUID],
    }
    base.update(props)
    return device_from_properties("/org/bluez/hci0/dev_E6_44_88_2C_74_27", base, {"Percentage": 81})


def _node():
    return InputNode(
        name=KERNEL_NAME,
        bus=5,
        vendor=0x04E8,
        product=0x7021,
        version=0x0125,
        sysfs="/sys/devices/virtual/misc/uhid/0005:04E8:7021.0001/input/input12",
        handlers=("event7", "mouse0"),
        event_nodes=("event7",),
        phys="",
        prop=5,
        uniq="",
    )


def _session():
    return SessionInfo("x11", "KDE", ("KDE",), ":0", "")


def test_states():
    session = _session()
    off = derive_status(
        devices=[_pad()],
        adapter_powered=True,
        input_node=None,
        binding=None,
        session=session,
        backend_summary="x11",
    )
    assert off.state == "off"
    assert off.state_label == "Off / asleep"
    assert "Paired but not connected" in (off.warning or "")

    pairing = derive_status(
        devices=[_pad(Connected=False, Paired=False, RSSI=-40)],
        adapter_powered=True,
        input_node=None,
        binding=None,
        session=session,
        backend_summary="x11",
    )
    assert pairing.state == "pairing"
    assert pairing.battery == 81

    connected = derive_status(
        devices=[_pad(Connected=True, RSSI=-40)],
        adapter_powered=True,
        input_node=_node(),
        binding=HidBinding("0005:04E8:7021.0001", "hid-multitouch"),
        session=session,
        backend_summary="x11",
    )
    assert connected.state == "connected"
    assert connected.driver == "hid-multitouch"
    assert connected.input_event == "event7"

    missing = derive_status(
        devices=None,
        adapter_powered=None,
        input_node=None,
        binding=None,
        session=session,
        backend_summary="x11",
        bluez_error="bluetoothd is not running",
    )
    assert missing.state == "unavailable"


def test_diagnostics_pass_and_samsung_fail():
    good = evaluate(
        bluez_error=None,
        devices=[_pad(Connected=True)],
        adapter_powered=True,
        nodes=[_node()],
        binding=HidBinding("0005:04E8:7021.0001", "hid-multitouch"),
        uhid=True,
        multitouch=True,
        session=_session(),
        x11_tapping=b"\x01",
        settings_present=True,
        udev_props={"ID_INPUT_TOUCHPAD": "1", "ID_BUS": "bluetooth"},
    )
    assert good.ok
    assert any(item.name == "libinput tapping" and item.severity == "pass" for item in good.checks)
    assert "Connected" in good.text

    bad = evaluate(
        bluez_error=None,
        devices=[_pad(Connected=False, Paired=True)],
        adapter_powered=True,
        nodes=[],
        binding=HidBinding("0005:04E8:7021.0001", "samsung"),
        uhid=True,
        multitouch=True,
        session=_session(),
        x11_tapping=None,
        settings_present=False,
        udev_props={},
    )
    assert not bad.ok
    names = {item.name: item.severity for item in bad.checks}
    assert names["Connected"] == "fail"
    assert names["HID driver"] == "fail"
    assert "stale-channel" in bad.text


def test_settings_round_trip(tmp_path):
    from protoarc_touchpad.models import TouchpadSettings
    from protoarc_touchpad.settings_store import load_settings, save_settings

    settings = TouchpadSettings(accel_speed=0.25, scroll_method="edge", click_method="clickfinger")
    path = tmp_path / "settings.json"
    save_settings(settings, path)
    loaded = load_settings(path)
    assert loaded.accel_speed == 0.25
    assert loaded.scroll_method == "edge"
    assert loaded.click_method == "clickfinger"
    junk = TouchpadSettings.from_dict({"tap_to_click": "yes", "accel_speed": 9, "scroll_method": "nope", "extra": 1})
    assert junk.tap_to_click is True
    assert junk.accel_speed == 1.0
    assert junk.scroll_method == "twofinger"


def test_no_personal_paths():
    root = Path(__file__).resolve().parents[1]
    banned = ("tea" + "-nas", "/home/" + "tea" + "-nas")
    for path in root.rglob("*"):
        if not path.is_file() or any(part in {".git", ".venv", "__pycache__"} for part in path.parts):
            continue
        if path.suffix in {".png", ".pyc", ".svg"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for needle in banned:
            assert needle not in text, path
