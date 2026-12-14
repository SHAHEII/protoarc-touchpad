# SPDX-License-Identifier: GPL-3.0-or-later
"""Small layout helpers shared by the pages."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)


def button(text: str, kind: str = "secondary") -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName("primary" if kind == "primary" else "secondary")
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget


def card() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    return frame, layout


def page_container() -> tuple[QScrollArea, QWidget, QVBoxLayout]:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    inner = QWidget()
    inner.setObjectName("page")
    layout = QVBoxLayout(inner)
    layout.setContentsMargins(28, 24, 28, 24)
    layout.setSpacing(14)
    area.setWidget(inner)
    return area, inner, layout


def heading(title: str, subtitle: str) -> QWidget:
    box = QWidget()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(2)
    title_label = QLabel(title)
    title_label.setObjectName("pageTitle")
    subtitle_label = QLabel(subtitle)
    subtitle_label.setObjectName("pageSubtitle")
    subtitle_label.setWordWrap(True)
    layout.addWidget(title_label)
    layout.addWidget(subtitle_label)
    return box


class SwitchRow(QWidget):
    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        text = QVBoxLayout()
        text.setSpacing(0)
        name = QLabel(title)
        text.addWidget(name)
        if subtitle:
            detail = QLabel(subtitle)
            detail.setObjectName("muted")
            detail.setWordWrap(True)
            text.addWidget(detail)
        layout.addLayout(text, 1)
        self.box = QCheckBox()
        self.box.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.box, 0, Qt.AlignmentFlag.AlignVCenter)

    def value(self) -> bool:
        return self.box.isChecked()

    def set_value(self, value: bool) -> None:
        self.box.setChecked(value)


class ChoiceRow(QWidget):
    def __init__(self, title: str, subtitle: str, options: list[tuple[str, str]]) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        text = QVBoxLayout()
        text.setSpacing(0)
        name = QLabel(title)
        text.addWidget(name)
        detail = QLabel(subtitle)
        detail.setObjectName("muted")
        detail.setWordWrap(True)
        text.addWidget(detail)
        layout.addLayout(text, 1)
        self.combo = QComboBox()
        self.combo.setMinimumWidth(180)
        for label, value in options:
            self.combo.addItem(label, value)
        layout.addWidget(self.combo, 0, Qt.AlignmentFlag.AlignVCenter)

    def value(self) -> str:
        return str(self.combo.currentData())

    def set_value(self, value: str) -> None:
        index = self.combo.findData(value)
        if index >= 0:
            self.combo.setCurrentIndex(index)


class SpeedRow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        header = QHBoxLayout()
        header.addWidget(QLabel("Pointer speed"))
        self.value_label = QLabel("0.00")
        self.value_label.setObjectName("muted")
        header.addStretch(1)
        header.addWidget(self.value_label)
        layout.addLayout(header)
        note = QLabel("libinput acceleration, from slow (−1) to fast (+1). 0 is the neutral speed.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(-100, 100)
        self.slider.setValue(0)
        self.slider.valueChanged.connect(self._show)
        layout.addWidget(self.slider)

    def _show(self, raw: int) -> None:
        self.value_label.setText(f"{raw / 100:.2f}")

    def value(self) -> float:
        return self.slider.value() / 100

    def set_value(self, value: float) -> None:
        self.slider.setValue(int(round(max(-1.0, min(1.0, value)) * 100)))
        self._show(self.slider.value())
