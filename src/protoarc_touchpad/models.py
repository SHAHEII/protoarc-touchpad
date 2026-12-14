# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared data objects. Settings match the libinput configuration that made the pad usable."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields


@dataclass
class BtDevice:
    path: str
    address: str
    name: str
    alias: str
    paired: bool
    bonded: bool
    trusted: bool
    connected: bool
    rssi: int | None
    appearance: int | None
    icon: str | None
    uuids: tuple[str, ...]
    battery: int | None
    adapter: str

    @property
    def advertising(self) -> bool:
        return self.rssi is not None


@dataclass
class InputNode:
    name: str
    bus: int
    vendor: int
    product: int
    version: int
    sysfs: str
    handlers: tuple[str, ...]
    event_nodes: tuple[str, ...]
    phys: str
    prop: int | None
    uniq: str


@dataclass
class HidBinding:
    sysfs_name: str
    driver: str | None


@dataclass
class TouchpadSettings:
    """User preferences. Defaults are the setup that worked on Plasma 6.3 / X11."""

    tap_to_click: bool = True
    tap_and_drag: bool = True
    tap_drag_lock: bool = False
    tap_button_map: str = "lrm"
    natural_scroll: bool = True
    horizontal_scroll: bool = True
    scroll_method: str = "twofinger"
    click_method: str = "areas"
    middle_emulation: bool = False
    left_handed: bool = False
    disable_while_typing: bool = True
    accel_speed: float = 0.0
    accel_profile: str = "adaptive"
    reapply_on_reconnect: bool = True

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object] | None) -> TouchpadSettings:
        if not isinstance(data, dict):
            return cls()
        payload = data.get("settings") if isinstance(data.get("settings"), dict) else data
        if not isinstance(payload, dict):
            return cls()
        base = cls()
        values: dict[str, object] = {}
        allowed = {item.name: item for item in fields(cls)}
        for key, raw in payload.items():
            if key not in allowed or key == "version":
                continue
            current = getattr(base, key)
            values[key] = _coerce(current, raw, key)
        return cls(**{**asdict(base), **values})


def _coerce(current: object, raw: object, key: str) -> object:
    if isinstance(current, bool):
        if isinstance(raw, bool):
            return raw
        if isinstance(raw, str):
            return raw.strip().lower() in {"1", "true", "yes", "on"}
        return bool(raw)
    if isinstance(current, float):
        try:
            value = float(raw)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return current
        return max(-1.0, min(1.0, value))
    if isinstance(current, str):
        text = str(raw).strip().lower()
        choices = {
            "tap_button_map": {"lrm", "lmr"},
            "scroll_method": {"twofinger", "edge", "button", "none"},
            "click_method": {"areas", "clickfinger"},
            "accel_profile": {"adaptive", "flat"},
        }
        allowed = choices.get(key)
        if allowed is not None and text not in allowed:
            return current
        return text if allowed is not None else str(raw)
    return raw


@dataclass
class SessionInfo:
    session_type: str
    desktop: str
    desktops: tuple[str, ...]
    display: str
    wayland_display: str

    @property
    def is_x11(self) -> bool:
        return self.session_type == "x11"

    @property
    def is_wayland(self) -> bool:
        return self.session_type == "wayland"

    @property
    def is_kde(self) -> bool:
        return "KDE" in self.desktops or "PLASMA" in self.desktops

    @property
    def is_gnome(self) -> bool:
        return "GNOME" in self.desktops or "UNITY" in self.desktops

    @property
    def is_sway(self) -> bool:
        return "SWAY" in self.desktops

    @property
    def is_hyprland(self) -> bool:
        return "HYPRLAND" in self.desktops


@dataclass
class ApplyResult:
    backend: str
    ok: bool
    detail: str


@dataclass
class Check:
    name: str
    severity: str
    detail: str


@dataclass
class DiagnosticReport:
    checks: list[Check]
    text: str

    @property
    def ok(self) -> bool:
        return not any(item.severity == "fail" for item in self.checks)


@dataclass
class StatusSnapshot:
    state: str
    state_label: str
    detail: str
    battery: int | None
    address: str | None
    paired: bool
    trusted: bool
    connected: bool
    advertising: bool
    adapter_powered: bool | None
    driver: str | None
    input_event: str | None
    input_name: str | None
    session_type: str
    desktop: str
    backend_summary: str
    warning: str | None
    bluez_available: bool
