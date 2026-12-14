# SPDX-License-Identifier: GPL-3.0-or-later
import json

from protoarc_touchpad.bluez import decode_busctl_variant, parse_busctl_managed
from protoarc_touchpad.bluez_logic import (
    address_from_path,
    choose_pair_target,
    device_from_properties,
    explain_bluez_error,
    is_protoarc,
    misleading_keyboard_identity,
    normalize_mac,
    stale_entries,
)
from protoarc_touchpad.constants import APPEARANCE_KEYBOARD, HID_UUID, ICON_KEYBOARD


def _device(**overrides):
    props = {
        "Address": "e6:44:88:2c:74:27",
        "Name": "ProtoArc T1 Plus",
        "Alias": "ProtoArc T1 Plus",
        "Paired": False,
        "Bonded": False,
        "Trusted": False,
        "Connected": False,
        "Appearance": APPEARANCE_KEYBOARD,
        "Icon": ICON_KEYBOARD,
        "UUIDs": [HID_UUID],
    }
    props.update(overrides)
    if "Name" in overrides and "Alias" not in overrides:
        props["Alias"] = overrides["Name"]
    path = "/org/bluez/hci0/dev_" + str(props["Address"]).upper().replace(":", "_")
    battery = {"Percentage": 81} if overrides.get("battery") else None
    return device_from_properties(path, props, battery)


def test_normalize_and_path():
    assert normalize_mac("e6-44-88-2c-74-27") == "E6:44:88:2C:74:27"
    assert address_from_path("/org/bluez/hci0/dev_E6_44_88_2C_74_27") == "E6:44:88:2C:74:27"


def test_keyboard_appearance_is_still_the_touchpad():
    device = _device()
    assert is_protoarc(device)
    assert misleading_keyboard_identity(device)
    assert device.battery is None


def test_choose_advertising_address_not_the_stale_one():
    stale = _device(Address="E6:44:88:2C:73:27", Paired=True, Connected=False)
    live = _device(Address="E6:44:88:2C:74:27", RSSI=-48)
    other = _device(Name="Headphones", Address="11:22:33:44:55:66", RSSI=-40)
    chosen = choose_pair_target([stale, live, other])
    assert chosen is not None
    assert chosen.address == "E6:44:88:2C:74:27"
    assert [item.address for item in stale_entries([stale, live], keep_address=live.address)] == [
        "E6:44:88:2C:73:27"
    ]


def test_no_rssi_is_not_a_pair_target():
    saved = _device(Paired=True, Connected=False)
    assert choose_pair_target([saved]) is None


def test_connection_abort_message():
    text = explain_bluez_error(
        "org.bluez.Error.Failed",
        "le-connection-abort-by-local",
    )
    assert "not advertising" in text
    assert "3–5 seconds" in text


def test_busctl_managed_objects():
    payload = json.dumps(
        {
            "type": "a{oa{sa{sv}}}",
            "data": [
                [
                    "/org/bluez/hci0/dev_E6_44_88_2C_74_27",
                    [
                        [
                            "org.bluez.Device1",
                            [
                                ["Name", {"type": "s", "data": "ProtoArc T1 Plus"}],
                                ["Address", {"type": "s", "data": "E6:44:88:2C:74:27"}],
                                ["Connected", {"type": "b", "data": False}],
                                ["Paired", {"type": "b", "data": True}],
                                ["RSSI", {"type": "n", "data": -55}],
                                ["UUIDs", {"type": "as", "data": [HID_UUID]}],
                            ],
                        ],
                        ["org.bluez.Battery1", [["Percentage", {"type": "y", "data": 81}]]],
                    ],
                ]
            ],
        }
    )
    objects = parse_busctl_managed(payload)
    props = objects["/org/bluez/hci0/dev_E6_44_88_2C_74_27"]["org.bluez.Device1"]
    assert props["Name"] == "ProtoArc T1 Plus"
    assert props["RSSI"] == -55
    assert props["Connected"] is False
    assert decode_busctl_variant({"type": "b", "data": True}) is True
    device = device_from_properties(
        "/org/bluez/hci0/dev_E6_44_88_2C_74_27",
        props,
        objects["/org/bluez/hci0/dev_E6_44_88_2C_74_27"]["org.bluez.Battery1"],
    )
    assert device.advertising
    assert device.battery == 81
    assert is_protoarc(device)
