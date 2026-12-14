# SPDX-License-Identifier: GPL-3.0-or-later
"""Session type and which settings backends apply."""

from __future__ import annotations

import os

from protoarc_touchpad.models import SessionInfo


def detect_session(env: dict[str, str] | None = None) -> SessionInfo:
    source = env if env is not None else dict(os.environ)
    desktop = source.get("XDG_CURRENT_DESKTOP", "")
    tokens = []
    for piece in desktop.replace(";", ":").split(":"):
        item = piece.strip().upper()
        if item:
            tokens.append(item)
    # Some compositors only set a dedicated variable.
    if source.get("SWAYSOCK"):
        tokens.append("SWAY")
    if source.get("HYPRLAND_INSTANCE_SIGNATURE"):
        tokens.append("HYPRLAND")
    session_type = source.get("XDG_SESSION_TYPE", "").strip().lower()
    if session_type not in {"x11", "wayland", "tty", "mir"}:
        if source.get("WAYLAND_DISPLAY"):
            session_type = "wayland"
        elif source.get("DISPLAY"):
            session_type = "x11"
        else:
            session_type = "unknown"
    # A Wayland session can still export DISPLAY for XWayland. Touchpads are not
    # delivered through XWayland, so the session type stays Wayland.
    if session_type == "x11" and source.get("WAYLAND_DISPLAY") and "X11" not in tokens:
        # XDG_SESSION_TYPE is authoritative when it is explicitly x11.
        pass
    deduped = tuple(dict.fromkeys(tokens))
    return SessionInfo(
        session_type=session_type,
        desktop=desktop,
        desktops=deduped,
        display=source.get("DISPLAY", ""),
        wayland_display=source.get("WAYLAND_DISPLAY", ""),
    )


def backend_ids(session: SessionInfo) -> list[str]:
    """Ordered backends that should receive settings for this session."""
    chosen: list[str] = []
    if session.is_kde:
        chosen.append("plasma")
    if session.is_gnome:
        chosen.append("gnome")
    if session.is_sway:
        chosen.append("sway")
    if session.is_hyprland:
        chosen.append("hyprland")
    if session.is_x11:
        chosen.append("x11")
    if session.is_wayland and not any(
        name in chosen for name in ("plasma", "gnome", "sway", "hyprland")
    ):
        chosen.append("unsupported-wayland")
    if not chosen:
        chosen.append("none")
    return chosen


def backend_summary(session: SessionInfo) -> str:
    names = {
        "plasma": "KDE Plasma (kcminputrc and KWin)",
        "gnome": "GNOME (gsettings)",
        "sway": "Sway config snippet",
        "hyprland": "Hyprland (hl.device)",
        "x11": "X11 libinput properties",
        "unsupported-wayland": "this Wayland compositor has no supported settings API",
        "none": "no supported settings backend for this session",
    }
    return "; ".join(names.get(item, item) for item in backend_ids(session))


def gesture_help(session: SessionInfo, xgesture: bool | None) -> str:
    """Explain which gestures this session can actually perform.

    Three- and four-finger swipes are compositor gestures. The reference Xorg had no
    XGesture extension and the XI device had no Gesture class, so those swipes did nothing.
    """
    lines = [
        "The pad reports one to five fingers (no pressure axis). One-finger move, taps, "
        "two-finger scroll, and physical corner clicks are libinput features and work on both X11 and Wayland.",
        "",
        "Three-finger and four-finger swipes, and pinch, are desktop gestures. They are not a separate driver feature.",
    ]
    if session.is_x11:
        if xgesture is True:
            lines.append(
                "This X11 server advertises the XGesture extension. Even then, Plasma and GNOME on Xorg "
                "often do not map three-finger swipes the way their Wayland sessions do. If Overview or "
                "virtual-desktop swipes do nothing, use a Wayland session."
            )
        elif xgesture is False:
            lines.append(
                "This X11 server does not provide the XGesture extension, so three- and four-finger "
                "swipes cannot become Overview or workspace switches here. Tap, scroll, and click settings "
                "still apply. A Plasma or GNOME Wayland session handles those swipes in the compositor."
            )
        else:
            lines.append(
                "Could not query the XGesture extension (no DISPLAY, or X11 is unreachable). "
                "On Xorg, three-finger swipes usually do nothing. Wayland Plasma and GNOME do handle them."
            )
    elif session.is_wayland and session.is_kde:
        lines.append(
            "Plasma Wayland: KWin reads libinput gestures itself. Three-finger swipes can open Overview "
            "and switch desktops. Assign them in System Settings, under Gestures. This app sets tap, scroll, "
            "click method, and pointer speed; it leaves those global gesture shortcuts alone."
        )
    elif session.is_wayland and session.is_gnome:
        lines.append(
            "GNOME Wayland: mutter uses three-finger swipes for Activities and workspaces. "
            "This app sets the touchpad keys in org.gnome.desktop.peripherals.touchpad."
        )
    elif session.is_hyprland:
        lines.append(
            "Hyprland applies tap, scroll, natural scrolling, and pointer speed with hl.device on this pad. "
            "The mouse's natural scrolling is left alone. Gesture bindings stay in your Hyprland config."
        )
    elif session.is_sway:
        lines.append(
            "Sway can bind libinput gestures in its own config. This app writes an input snippet for tap "
            "and scroll. Gesture bindings stay in your Sway config."
        )
    else:
        lines.append(
            "On an unsupported Wayland compositor this app cannot push libinput settings. "
            "The Gestures and Touchpad pages still tell you the values to copy into the compositor."
        )
    return "\n".join(lines)
