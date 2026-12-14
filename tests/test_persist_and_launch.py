# SPDX-License-Identifier: GPL-3.0-or-later
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_udev_rule_text():
    from protoarc_touchpad.udev_install import hwdb_text, modules_text, policy_text, rule_text

    rule = rule_text()
    assert 'KERNEL=="0005:04E8:7021.*"' in rule
    assert "hid-multitouch" in rule
    assert "samsung" in rule
    hwdb = hwdb_text()
    assert "ID_INPUT_TOUCHPAD_INTEGRATION=external" in hwdb
    assert hwdb.split("ID_INPUT")[0].endswith("\n ") or " ID_INPUT_TOUCHPAD_INTEGRATION=external" in hwdb
    assert modules_text().strip().endswith("uhid")
    policy = policy_text("/usr/bin/protoarc-touchpad")
    assert "/usr/bin/protoarc-touchpad" in policy
    assert "@BIN@" not in policy
    assert "04E8:7021" in policy


def test_reapply_files(tmp_path, monkeypatch):
    config = tmp_path / "config"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    from protoarc_touchpad import persist

    monkeypatch.setattr(persist, "_systemctl", lambda *_args: None)
    unit = persist.user_unit_text(["/usr/bin/protoarc-touchpad", "--watch"])
    assert "ExecStart=/usr/bin/protoarc-touchpad --watch" in unit
    assert "graphical-session.target" in unit
    assert "Exec=" in persist.autostart_text(["/usr/bin/protoarc-touchpad", "--watch"])
    ok, message = persist.enable_reapply()
    assert ok
    assert (config / "autostart" / "protoarc-touchpad.desktop").is_file()
    assert (config / "systemd" / "user" / "protoarc-touchpad.service").is_file()
    assert persist.reapply_installed()
    assert "Autostart" in message


def test_hotplug_controller():
    from protoarc_touchpad.hotplug import ReapplyController

    controller = ReapplyController()
    assert controller.observe(None, False) is False
    assert controller.observe("event3", True) is True
    assert controller.observe("event3", True) is False
    assert controller.observe(None, False) is False
    assert controller.observe("event8", True) is True


def test_offscreen_launch_and_live_services():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from protoarc_touchpad.__main__ import main
    from protoarc_touchpad.ui.services import LiveServices

    assert main(["--self-check"]) == 0
    app = QApplication.instance() or QApplication([])
    services = LiveServices()
    snapshot = services.snapshot()
    assert snapshot.state in {"off", "pairing", "connected", "unavailable"}
    report = services.diagnostics()
    assert "ProtoArc Touchpad diagnostics" in report.text
    assert app is not None
