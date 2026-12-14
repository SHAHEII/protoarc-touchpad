# SPDX-License-Identifier: GPL-3.0-or-later
"""Main window: status, pairing wizard, touchpad settings, gestures, diagnostics."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from protoarc_touchpad import __version__
from protoarc_touchpad.bluez_logic import choose_pair_target, is_protoarc
from protoarc_touchpad.models import BtDevice, StatusSnapshot, TouchpadSettings
from protoarc_touchpad.ui.theme import build_icon, colors_for, status_color
from protoarc_touchpad.ui.widgets import (
    ChoiceRow,
    SpeedRow,
    SwitchRow,
    button,
    card,
    heading,
    page_container,
)


class MainWindow(QMainWindow):
    def __init__(self, services) -> None:
        super().__init__()
        self.services = services
        self.setWindowTitle("ProtoArc Touchpad")
        self.setWindowIcon(build_icon())
        self.resize(1020, 700)
        self.setMinimumSize(860, 580)
        self._colors = colors_for(self._app())
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._sidebar())
        self.stack_host = QVBoxLayout()
        self.stack_host.setContentsMargins(0, 0, 0, 0)
        host = QWidget()
        host.setLayout(self.stack_host)
        outer.addWidget(host, 1)

        self.status_page = StatusPage(self)
        self.pairing_page = PairingPage(self)
        self.settings_page = SettingsPage(self)
        self.gestures_page = GesturesPage(self)
        self.diagnostics_page = DiagnosticsPage(self)
        self.pages = [
            self.status_page,
            self.pairing_page,
            self.settings_page,
            self.gestures_page,
            self.diagnostics_page,
        ]
        for page in self.pages:
            self.stack_host.addWidget(page)
        self.set_page(0)
        self.statusBar().hide()
        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()

    def _app(self):
        from PySide6.QtWidgets import QApplication

        return QApplication.instance()

    def _sidebar(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("sidebar")
        frame.setFixedWidth(220)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(6)
        brand = QLabel("ProtoArc")
        brand.setObjectName("brand")
        tag = QLabel("T1 Plus touchpad")
        tag.setObjectName("muted")
        layout.addWidget(brand)
        layout.addWidget(tag)
        layout.addSpacing(16)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for index, label in enumerate(("Status", "Pairing", "Touchpad", "Gestures", "Diagnostics")):
            nav = QPushButton(label)
            nav.setObjectName("nav")
            nav.setCheckable(True)
            nav.setCursor(Qt.CursorShape.PointingHandCursor)
            nav.clicked.connect(lambda _checked=False, i=index: self.set_page(i))
            self.nav_group.addButton(nav)
            self.nav_buttons.append(nav)
            layout.addWidget(nav)
        layout.addStretch(1)
        version = QLabel(f"v{__version__}\nGPL-3.0-or-later")
        version.setObjectName("muted")
        layout.addWidget(version)
        return frame

    def page_count(self) -> int:
        return len(self.pages)

    def set_page(self, index: int) -> None:
        for position, page in enumerate(self.pages):
            page.setVisible(position == index)
        if 0 <= index < len(self.nav_buttons):
            self.nav_buttons[index].setChecked(True)
        shown = self.pages[index]
        if hasattr(shown, "on_show"):
            shown.on_show()

    def closeEvent(self, event) -> None:  # noqa: N802
        worker = getattr(self.services, "_worker", None)
        if worker is not None and worker.isRunning():
            worker.requestInterruption()
            worker.wait(1500)
        super().closeEvent(event)

    def refresh(self) -> None:
        if hasattr(self.services, "poll"):
            self.services.poll()
        snapshot = self.services.snapshot()
        self.status_page.show_status(snapshot)
        self.pairing_page.show_devices(self.services.devices(), self.services.scanning())

    def open_pairing(self) -> None:
        self.set_page(1)

    def open_settings(self) -> None:
        self.set_page(2)


class StatusPage(QWidget):
    def __init__(self, window: MainWindow) -> None:
        super().__init__()
        self.window = window
        _area, _inner, layout = page_container()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(_area)
        layout.addWidget(heading("Status", "Whether the pad is asleep, pairing, or connected, and which driver owns it."))
        hero, hero_layout = card()
        row = QHBoxLayout()
        self.dot = QLabel("●")
        self.dot.setStyleSheet("font-size: 22px;")
        self.state = QLabel("—")
        self.state.setObjectName("heroState")
        row.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.state, 1)
        hero_layout.addLayout(row)
        self.detail = QLabel("")
        self.detail.setWordWrap(True)
        hero_layout.addWidget(self.detail)
        self.warning = QLabel("")
        self.warning.setWordWrap(True)
        hero_layout.addWidget(self.warning)
        layout.addWidget(hero)

        facts, facts_layout = card()
        self.battery_label = QLabel("Battery")
        self.battery = QProgressBar()
        self.battery.setRange(0, 100)
        self.battery.setTextVisible(True)
        facts_layout.addWidget(self.battery_label)
        facts_layout.addWidget(self.battery)
        self.facts = QLabel("")
        self.facts.setWordWrap(True)
        self.facts.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        facts_layout.addWidget(self.facts)
        layout.addWidget(facts)

        actions = QHBoxLayout()
        pair = button("Pair or reconnect", "primary")
        pair.clicked.connect(window.open_pairing)
        settings = button("Touchpad settings")
        settings.clicked.connect(window.open_settings)
        refresh = button("Refresh")
        refresh.clicked.connect(window.refresh)
        actions.addWidget(pair)
        actions.addWidget(settings)
        actions.addWidget(refresh)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addStretch(1)

    def show_status(self, snapshot: StatusSnapshot) -> None:
        colors = self.window._colors
        color = status_color(snapshot.state, colors)
        self.dot.setStyleSheet(f"font-size: 22px; color: {color};")
        self.state.setText(snapshot.state_label)
        self.detail.setText(snapshot.detail)
        if snapshot.warning:
            self.warning.setText(snapshot.warning)
            self.warning.setStyleSheet(f"color: {colors.warning};")
            self.warning.show()
        else:
            self.warning.hide()
        if snapshot.battery is None:
            self.battery_label.setText("Battery  ·  not reported")
            self.battery.setValue(0)
            self.battery.setFormat("—")
        else:
            self.battery_label.setText(f"Battery  ·  {snapshot.battery}%")
            self.battery.setFormat("%p%")
            self.battery.setValue(snapshot.battery)
        driver = snapshot.driver or "—"
        event = snapshot.input_event or "—"
        address = snapshot.address or "—"
        adapter = "on" if snapshot.adapter_powered else "off" if snapshot.adapter_powered is False else "unknown"
        self.facts.setText(
            f"Address: {address}\n"
            f"Driver: {driver}\n"
            f"Input: {snapshot.input_name or '—'} ({event})\n"
            f"Session: {snapshot.session_type}    Desktop: {snapshot.desktop}\n"
            f"Adapter power: {adapter}\n"
            f"Will apply with: {snapshot.backend_summary}"
        )


class PairingPage(QWidget):
    def __init__(self, window: MainWindow) -> None:
        super().__init__()
        self.window = window
        self._step = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.intro = self._build_intro()
        self.scan = self._build_scan()
        self.result = self._build_result()
        outer.addWidget(self.intro)
        outer.addWidget(self.scan)
        outer.addWidget(self.result)
        self._show_step(0)

    def _show_step(self, index: int) -> None:
        self._step = index
        self.intro.setVisible(index == 0)
        self.scan.setVisible(index == 1)
        self.result.setVisible(index == 2)

    def _build_intro(self) -> QWidget:
        area, _inner, layout = page_container()
        layout.addWidget(
            heading(
                "Pair a channel",
                "The pad has three channel buttons. Each one advertises a different random Bluetooth address. "
                "Pair the address that is advertising now, not an older saved one.",
            )
        )
        steps, steps_layout = card()
        title = QLabel("Put the pad in pairing mode")
        title.setObjectName("sectionTitle")
        steps_layout.addWidget(title)
        body = QLabel(
            "1. Power switch ON. USB-C only charges the battery; there is no dongle.\n"
            "2. If the pad has been idle for a while, tap the surface to wake it. It sleeps after about 30 minutes.\n"
            "3. Short-press B1, B2, or B3 to choose a channel.\n"
            "4. Hold that button for 3–5 seconds until the LED blinks fast."
        )
        body.setWordWrap(True)
        steps_layout.addWidget(body)
        layout.addWidget(steps)

        leds, leds_layout = card()
        led_title = QLabel("LED")
        led_title.setObjectName("sectionTitle")
        leds_layout.addWidget(led_title)
        legend = QLabel(
            "Fast blink — pairing. This is the moment to scan.\n"
            "Solid — connected.\n"
            "Dark — off or asleep. A host cannot connect until the pad advertises again."
        )
        legend.setWordWrap(True)
        leds_layout.addWidget(legend)
        note = QLabel(
            "BlueZ calls this pad a keyboard (appearance 0x03c1). That label is wrong. "
            "After HID setup the kernel creates a touchpad named “ProtoArc T1 Plus Touchpad”."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        leds_layout.addWidget(note)
        layout.addWidget(leds)

        go = button("The LED is blinking fast — scan", "primary")
        go.clicked.connect(self._begin_scan)
        layout.addWidget(go, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        return area

    def _build_scan(self) -> QWidget:
        area, _inner, layout = page_container()
        layout.addWidget(heading("Scan", "Pick the ProtoArc row that has a signal. Rows without a signal are other channels."))
        self.scan_state = QLabel("Not scanning")
        self.scan_state.setObjectName("muted")
        layout.addWidget(self.scan_state)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Address", "Signal", "Paired", "Connected", "What it is"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setFixedHeight(220)
        layout.addWidget(self.table)
        self.empty = QLabel("No ProtoArc is visible yet. Keep holding the channel button until the LED blinks fast.")
        self.empty.setWordWrap(True)
        layout.addWidget(self.empty)
        row = QHBoxLayout()
        self.pair_button = button("Pair and connect", "primary")
        self.pair_button.clicked.connect(self._pair_selected)
        stop = button("Stop scanning")
        stop.clicked.connect(self._stop)
        back = button("Back")
        back.clicked.connect(lambda: self._show_step(0))
        row.addWidget(self.pair_button)
        row.addWidget(stop)
        row.addWidget(back)
        row.addStretch(1)
        layout.addLayout(row)
        self.progress = QLabel("")
        self.progress.setWordWrap(True)
        layout.addWidget(self.progress)
        layout.addStretch(1)
        return area

    def _build_result(self) -> QWidget:
        area, _inner, layout = page_container()
        layout.addWidget(heading("After pairing", "Other saved ProtoArc addresses are usually a different channel."))
        self.result_text = QLabel("")
        self.result_text.setWordWrap(True)
        self.result_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.result_text)
        stale_card, stale_layout = card()
        stale_title = QLabel("Stale channels")
        stale_title.setObjectName("sectionTitle")
        stale_layout.addWidget(stale_title)
        self.stale_hint = QLabel(
            "These addresses are paired but not connected and not advertising. Removing them keeps the Bluetooth panel honest."
        )
        self.stale_hint.setWordWrap(True)
        self.stale_hint.setObjectName("muted")
        stale_layout.addWidget(self.stale_hint)
        self.stale_host = QVBoxLayout()
        stale_layout.addLayout(self.stale_host)
        remove = button("Remove selected", "primary")
        remove.clicked.connect(self._remove_stale)
        stale_layout.addWidget(remove, 0, Qt.AlignmentFlag.AlignLeft)
        self.stale_card = stale_card
        layout.addWidget(stale_card)
        self.stale_boxes: list[tuple[object, str]] = []
        actions = QHBoxLayout()
        again = button("Scan again")
        again.clicked.connect(self._begin_scan)
        settings = button("Touchpad settings", "primary")
        settings.clicked.connect(self.window.open_settings)
        actions.addWidget(settings)
        actions.addWidget(again)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addStretch(1)
        return area

    def on_show(self) -> None:
        return

    def _begin_scan(self) -> None:
        message = self.window.services.start_scan()
        self._show_step(1)
        self.progress.setText(message)
        self.window.refresh()

    def _stop(self) -> None:
        self.window.services.stop_scan()
        self.scan_state.setText("Not scanning")
        self.window.refresh()

    def show_devices(self, devices: list[BtDevice], scanning: bool) -> None:
        pads = [device for device in devices if is_protoarc(device)]
        previous = self._selected()
        self.scan_state.setText("Scanning for the advertising channel…" if scanning else "Not scanning")
        self.table.setRowCount(len(pads))
        self.empty.setVisible(not pads)
        for row, device in enumerate(pads):
            values = [
                device.address,
                f"{device.rssi} dBm" if device.rssi is not None else "—",
                "yes" if device.paired else "no",
                "yes" if device.connected else "no",
                _role(device),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, device.address)
                self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()
        target = previous
        if target is None:
            chosen = choose_pair_target(pads)
            target = chosen.address if chosen else None
        if target:
            for row in range(self.table.rowCount()):
                item = self.table.item(row, 0)
                if item and item.text() == target:
                    self.table.selectRow(row)
                    break

    def _selected(self) -> str | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return None
        item = self.table.item(rows[0].row(), 0)
        return item.text() if item else None

    def _device(self, address: str) -> BtDevice | None:
        for device in self.window.services.devices():
            if device.address == address:
                return device
        return None

    def _pair_selected(self) -> None:
        address = self._selected()
        if not address:
            chosen = choose_pair_target(self.window.services.devices())
            address = chosen.address if chosen else None
        if not address:
            self.progress.setText("Nothing is advertising. Hold a channel button until the LED blinks fast.")
            return
        device = self._device(address)
        if device is not None and not device.advertising and not device.connected:
            self.progress.setText(
                f"{address} has no signal. That is a saved channel, not the pad in your hand. "
                "Wait until a row shows an RSSI, then pair that one."
            )
            return
        self.pair_button.setEnabled(False)
        self.progress.setText(f"Pairing {address}…")

        def progress(text: str) -> None:
            self.progress.setText(text)

        def done(ok: bool, message: str) -> None:
            self.pair_button.setEnabled(True)
            self.progress.setText(message)
            self.result_text.setText(message)
            self._fill_stale(address if ok else None)
            self._show_step(2)
            self.window.refresh()

        self.window.services.pair(address, progress, done)

    def _fill_stale(self, keep: str | None) -> None:
        while self.stale_host.count():
            item = self.stale_host.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.stale_boxes = []
        stale = self.window.services.stale(keep)
        self.stale_card.setVisible(bool(stale))
        from PySide6.QtWidgets import QCheckBox

        for device in stale:
            box = QCheckBox(f"{device.address}  ·  paired, not connected")
            box.setChecked(True)
            self.stale_host.addWidget(box)
            self.stale_boxes.append((box, device.address))

    def _remove_stale(self) -> None:
        messages = []
        for box, address in self.stale_boxes:
            if box.isChecked():
                _ok, message = self.window.services.remove(address)
                messages.append(message)
        self.result_text.setText((self.result_text.text() + "\n" + "\n".join(messages)).strip())
        self._fill_stale(None)
        self.window.refresh()


class SettingsPage(QWidget):
    def __init__(self, window: MainWindow) -> None:
        super().__init__()
        self.window = window
        self._loaded = False
        area, _inner, layout = page_container()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)
        layout.addWidget(
            heading(
                "Touchpad",
                "These are applied through the desktop that is running now, and saved so they can be put back after a reconnect.",
            )
        )
        self.backend = QLabel("")
        self.backend.setObjectName("muted")
        self.backend.setWordWrap(True)
        layout.addWidget(self.backend)

        toggles, toggle_layout = card()
        toggle_layout.addWidget(_section("Taps and clicks"))
        self.tap = SwitchRow("Tap to click", "One, two, and three fingers click left, right, and middle.")
        self.drag = SwitchRow("Tap and drag", "Tap, then slide, to drag. Drag lock stays off unless you enable it below.")
        self.drag_lock = SwitchRow("Drag lock", "Keep dragging after you lift your finger.")
        self.tap_map = ChoiceRow(
            "Tap button order",
            "Left/right/middle matches the usual touchpad. Left/middle/right is the other mapping.",
            [("Left / right / middle", "lrm"), ("Left / middle / right", "lmr")],
        )
        self.click = ChoiceRow(
            "Click method",
            "Button areas keep the physical bottom corners as left and right click. Clickfinger uses finger count instead.",
            [("Button areas", "areas"), ("Clickfinger", "clickfinger")],
        )
        self.middle = SwitchRow("Middle-button emulation", "Press left and right together for a middle click.")
        for widget in (self.tap, self.drag, self.drag_lock, self.tap_map, self.click, self.middle):
            toggle_layout.addWidget(widget)
        layout.addWidget(toggles)

        scroll, scroll_layout = card()
        scroll_layout.addWidget(_section("Scrolling and pointer"))
        self.natural = SwitchRow("Natural scrolling", "Content follows your fingers.")
        self.horizontal = SwitchRow(
            "Horizontal scrolling",
            "On X11 this is set directly. Plasma and GNOME do not expose it separately; two-finger scrolling leaves libinput’s horizontal scroll at its default, which is on for this pad.",
        )
        self.scroll = ChoiceRow(
            "Scroll method",
            "Two-finger is the one this pad is meant to use.",
            [
                ("Two-finger", "twofinger"),
                ("Edge", "edge"),
                ("Button", "button"),
                ("Off", "none"),
            ],
        )
        self.dwt = SwitchRow(
            "Disable while typing",
            "Useful with a laptop keyboard. libinput ignores it when it cannot see a keyboard.",
        )
        self.left = SwitchRow(
            "Left-handed",
            "Swap the primary button. GNOME stores this as left or right, rather than following the mouse setting.",
        )
        self.profile = ChoiceRow(
            "Acceleration",
            "Adaptive is the libinput default. Flat keeps a constant gain.",
            [("Adaptive", "adaptive"), ("Flat", "flat")],
        )
        self.speed = SpeedRow()
        for widget in (self.natural, self.horizontal, self.scroll, self.dwt, self.left, self.profile, self.speed):
            scroll_layout.addWidget(widget)
        layout.addWidget(scroll)

        keep, keep_layout = card()
        keep_layout.addWidget(_section("After a reconnect"))
        self.reapply = SwitchRow(
            "Re-apply when the touchpad reconnects",
            "Installs a small user service and a login autostart entry. Bluetooth reconnects reset tapping to off unless something puts the settings back.",
        )
        keep_layout.addWidget(self.reapply)
        layout.addWidget(keep)

        actions = QHBoxLayout()
        apply = button("Apply", "primary")
        apply.clicked.connect(self._apply)
        reset = button("Recommended defaults")
        reset.clicked.connect(lambda: self.load(TouchpadSettings()))
        actions.addWidget(apply)
        actions.addWidget(reset)
        actions.addStretch(1)
        layout.addLayout(actions)
        self.result = QLabel("")
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.result)
        layout.addStretch(1)

    def on_show(self) -> None:
        session = self.window.services.session()
        self.backend.setText(f"This session will use: {session.session_type}, {session.desktop or 'desktop unset'}.")
        if not self._loaded:
            settings = self.window.services.load_settings()
            self.load(settings)
            if self.window.services.reapply_installed():
                self.reapply.set_value(True)
            self._loaded = True

    def load(self, settings: TouchpadSettings) -> None:
        self.tap.set_value(settings.tap_to_click)
        self.drag.set_value(settings.tap_and_drag)
        self.drag_lock.set_value(settings.tap_drag_lock)
        self.tap_map.set_value(settings.tap_button_map)
        self.natural.set_value(settings.natural_scroll)
        self.horizontal.set_value(settings.horizontal_scroll)
        self.scroll.set_value(settings.scroll_method)
        self.click.set_value(settings.click_method)
        self.middle.set_value(settings.middle_emulation)
        self.left.set_value(settings.left_handed)
        self.dwt.set_value(settings.disable_while_typing)
        self.speed.set_value(settings.accel_speed)
        self.profile.set_value(settings.accel_profile)
        self.reapply.set_value(settings.reapply_on_reconnect)

    def gather(self) -> TouchpadSettings:
        return TouchpadSettings(
            tap_to_click=self.tap.value(),
            tap_and_drag=self.drag.value(),
            tap_drag_lock=self.drag_lock.value(),
            tap_button_map=self.tap_map.value(),
            natural_scroll=self.natural.value(),
            horizontal_scroll=self.horizontal.value(),
            scroll_method=self.scroll.value(),
            click_method=self.click.value(),
            middle_emulation=self.middle.value(),
            left_handed=self.left.value(),
            disable_while_typing=self.dwt.value(),
            accel_speed=self.speed.value(),
            accel_profile=self.profile.value(),
            reapply_on_reconnect=self.reapply.value(),
        )

    def _apply(self) -> None:
        settings = self.gather()
        results = self.window.services.apply_settings(settings)
        lines = []
        for result in results:
            mark = "OK" if result.ok else "Note"
            lines.append(f"{mark} · {result.backend}: {result.detail}")
        session = self.window.services.session()
        if not session.is_x11:
            lines.append(
                "Horizontal scrolling is applied on X11. Other desktops keep libinput’s own horizontal-scroll default."
            )
        self.result.setText("\n".join(lines))


class GesturesPage(QWidget):
    def __init__(self, window: MainWindow) -> None:
        super().__init__()
        self.window = window
        self._loaded = False
        area, _inner, layout = page_container()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)
        layout.addWidget(heading("Gestures", "What this session can do with one to five fingers."))
        frame, frame_layout = card()
        self.text = QLabel("")
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        frame_layout.addWidget(self.text)
        layout.addWidget(frame)
        layout.addStretch(1)

    def on_show(self) -> None:
        if not self._loaded:
            self.text.setText(self.window.services.gesture_text())
            self._loaded = True


class DiagnosticsPage(QWidget):
    def __init__(self, window: MainWindow) -> None:
        super().__init__()
        self.window = window
        self._report_text = ""
        area, _inner, layout = page_container()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(area)
        layout.addWidget(
            heading(
                "Diagnostics",
                "The same checks used to confirm a working setup: BlueZ connected, hid-multitouch bound, an input node, and libinput on X11.",
            )
        )
        actions = QHBoxLayout()
        run = button("Run checks", "primary")
        run.clicked.connect(self.run)
        self.copy_button = button("Copy report")
        self.copy_button.clicked.connect(self.copy)
        udev = button("Install udev rule…")
        udev.clicked.connect(self.install_udev)
        actions.addWidget(run)
        actions.addWidget(self.copy_button)
        actions.addWidget(udev)
        actions.addStretch(1)
        layout.addLayout(actions)
        self.checks_host = QVBoxLayout()
        layout.addLayout(self.checks_host)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(220)
        self.output.setPlaceholderText(
            "Click Run checks. The report is plain text, so you can copy it. "
            "Checks are not run just by opening this page."
        )
        layout.addWidget(self.output)
        self.udev_note = QLabel(
            "The udev rule is optional. Install it if diagnostics say hid-samsung claimed 04E8:7021, "
            "or if you want the pad marked as an external touchpad and uhid loaded at boot. "
            "It asks for an administrator password through pkexec."
        )
        self.udev_note.setWordWrap(True)
        self.udev_note.setObjectName("muted")
        layout.addWidget(self.udev_note)

    def on_show(self) -> None:
        return

    def run(self) -> None:
        report = self.window.services.diagnostics()
        self._report_text = report.text
        self.output.setPlainText(report.text)
        while self.checks_host.count():
            item = self.checks_host.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        colors = self.window._colors
        for check in report.checks:
            label = QLabel(f"{check.severity.upper():4}   {check.name} — {check.detail}")
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            color = {
                "pass": colors.success,
                "fail": colors.danger,
                "warn": colors.warning,
            }.get(check.severity, colors.muted)
            label.setStyleSheet(f"color: {color};")
            self.checks_host.addWidget(label)

    def copy(self) -> None:
        QGuiApplication.clipboard().setText(self.output.toPlainText())
        self.copy_button.setText("Copied")
        QTimer.singleShot(1600, lambda: self.copy_button.setText("Copy report"))

    def install_udev(self) -> None:
        answer = QMessageBox.question(
            self.window,
            "Install ProtoArc udev rule",
            "This installs three system files, then reloads udev:\n\n"
            "• /etc/udev/rules.d/99-protoarc-t1plus.rules\n"
            "    If hid-samsung binds 04E8:7021, unbind it and bind hid-multitouch.\n"
            "• /etc/udev/hwdb.d/99-protoarc-t1plus.hwdb\n"
            "    Mark the pad as an external touchpad.\n"
            "• /etc/modules-load.d/protoarc-uhid.conf\n"
            "    Load uhid so Bluetooth LE HID works after boot.\n\n"
            "A polkit policy is installed too, so the password prompt names this action. "
            "You will be asked for an administrator password.",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Ok:
            return
        ok, message = self.window.services.install_udev()
        QMessageBox.information(self.window, "udev rule" if ok else "udev rule was not installed", message)


def _section(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("sectionTitle")
    return label


def _role(device: BtDevice) -> str:
    if device.connected:
        return "Connected"
    if device.advertising:
        return "Advertising now"
    if device.paired:
        return "Saved, not advertising"
    return "Seen earlier"

