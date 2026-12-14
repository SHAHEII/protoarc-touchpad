# SPDX-License-Identifier: GPL-3.0-or-later
"""Command line entry point for ProtoArc Touchpad."""

from __future__ import annotations

import argparse
import os
import sys

from protoarc_touchpad import APP_NAME, __version__


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="protoarc-touchpad",
        description="Pair and configure the ProtoArc T1 Plus Bluetooth LE touchpad.",
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true", help="Re-apply saved settings when the touchpad reconnects")
    mode.add_argument("--apply", action="store_true", help="Apply saved settings once and exit")
    mode.add_argument("--diagnose", action="store_true", help="Print the diagnostics report and exit")
    mode.add_argument(
        "--self-check",
        action="store_true",
        help="Build the window on the offscreen Qt platform and exit",
    )
    mode.add_argument(
        "--install-udev",
        action="store_true",
        help="Install the optional udev rule through pkexec",
    )
    mode.add_argument(
        "--install-udev-system",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    return parser.parse_args(argv)


def self_check() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from protoarc_touchpad.ui.services import PreviewServices
    from protoarc_touchpad.ui.window import MainWindow

    app = QApplication.instance() or QApplication(["protoarc-touchpad"])
    window = MainWindow(PreviewServices())
    window.resize(1020, 700)
    window.show()
    for index in range(window.page_count()):
        window.set_page(index)
        app.processEvents()
    window.close()
    app.processEvents()
    return 0


def apply_once() -> int:
    from protoarc_touchpad.backends.apply import apply_settings
    from protoarc_touchpad.bluez import ensure_core_app
    from protoarc_touchpad.session import detect_session
    from protoarc_touchpad.settings_store import load_settings

    ensure_core_app()
    settings = load_settings()
    results = apply_settings(settings, detect_session())
    ok = True
    for result in results:
        state = "ok" if result.ok else "not applied"
        print(f"{result.backend}: {state}: {result.detail}")
        ok = ok and result.ok
    return 0 if ok else 1


def diagnose() -> int:
    from protoarc_touchpad.bluez import ensure_core_app
    from protoarc_touchpad.diagnostics import collect_report

    ensure_core_app()
    report = collect_report()
    print(report.text)
    return 0 if report.ok else 1


def watch() -> int:
    from protoarc_touchpad.hotplug import run_watch
    from protoarc_touchpad.persist import acquire_watch_lock

    lock = acquire_watch_lock()
    if lock is None:
        print("Another ProtoArc Touchpad watcher is already running.", flush=True)
        return 0
    return run_watch()


def install_udev_system() -> int:
    from protoarc_touchpad.udev_install import install_system_files

    try:
        written = install_system_files()
    except PermissionError as exc:
        print(exc, file=sys.stderr)
        return 1
    print("Installed:")
    for path in written:
        print(f"  {path}")
    print("Reloaded udev rules and hwdb.")
    return 0


def launch_gui() -> int:
    from PySide6.QtWidgets import QApplication

    from protoarc_touchpad.ui.services import LiveServices
    from protoarc_touchpad.ui.theme import apply_theme
    from protoarc_touchpad.ui.window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv)
    apply_theme(app)
    services = LiveServices()
    window = MainWindow(services)
    window.show()
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.self_check:
            return self_check()
        if args.watch:
            return watch()
        if args.apply:
            return apply_once()
        if args.diagnose:
            return diagnose()
        if args.install_udev_system:
            return install_udev_system()
        if args.install_udev:
            from protoarc_touchpad.udev_install import pkexec_install

            ok, message = pkexec_install()
            print(message)
            return 0 if ok else 1
        return launch_gui()
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
