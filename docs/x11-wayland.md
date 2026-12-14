# X11 and Wayland

The pad itself does not care which session you are in. libinput sees the same evdev node. What changes is who is allowed to configure libinput, and who turns three-finger swipes into Overview or workspace switches.

## X11

`xf86-input-libinput` exposes one XI property per setting (`libinput Tapping Enabled`, `libinput Scroll Method Enabled`, and so on). Any client that can open the display can change them. This app does that with libXi, so the `xinput` package is optional.

On the reference Xorg (Debian 13, Plasma 6.3) there was **no XGesture extension**, and the XI device had scroll valuators but no Gesture class. Three- and four-finger swipes and pinch did nothing. Tap, two-finger scroll, click method, natural scroll, and acceleration still work. The Gestures page says so when `XQueryExtension` does not find `XGesture`, and it does not pretend those swipes work just because the hardware reports five fingers.

Plasma on X11 also reads `kcminputrc`. The app writes that file and sets the live XI properties. GNOME on X11 is configured with `gsettings`; the XI properties are set as well so the change is visible immediately.

A reconnect creates a new X device with libinput defaults (tapping off). The `--watch` helper listens for udev and BlueZ and sets the properties again.

## Wayland

An ordinary client cannot set libinput device properties. The compositor owns libinput.

| Desktop | What the app does |
|---|---|
| KDE Plasma | Writes `kcminputrc` and sets `org.kde.KWin.InputDevice` properties (`tapToClick`, `scrollTwoFinger`, `clickMethodAreas`, `pointerAcceleration`, …). KWin applies them to the live device and stores them. |
| GNOME | `gsettings set org.gnome.desktop.peripherals.touchpad …`. mutter/gsd applies the keys. They are global to touchpads, which is how GNOME stores them. |
| Sway | Writes `~/.config/protoarc-touchpad/sway-input.conf`. You include it and reload Sway. Confirm the identifier with `swaymsg -t get_inputs`. |
| Hyprland | Calls `hl.device` through `hyprctl` (natural scroll and pointer speed included) and `require`s the same Lua from `hyprland.lua`. A `device { }` block is ignored on Hyprland 0.51 and newer. |
| Anything else | Saves your settings and writes a plain-text list. The page tells you the compositor has to apply them. |

`DISPLAY` is often still set under Wayland for XWayland. Touchpads are not delivered to XWayland, so the app does not try the X11 backend when `XDG_SESSION_TYPE=wayland`.

Plasma and GNOME on Wayland implement libinput gestures in the compositor. Three-finger swipes can open Overview and switch desktops. Those shortcuts are global desktop settings; this app does not rewrite them. Configure them in System Settings (Plasma) or leave GNOME's defaults.

## Disable while typing and horizontal scroll

Disable-while-typing is a libinput option and is exposed on X11, Plasma, and GNOME. It only has an effect when libinput can see a keyboard.

Horizontal scroll is its own X11 property (`libinput Horizontal Scroll Enabled`). Plasma's KWin config and the GNOME touchpad schema do not have a separate key. On those desktops the pad keeps libinput's default, which is enabled for this device. Turning the checkbox off is honored on X11.

## Helper process

`--watch` needs the session environment (`DISPLAY` or `WAYLAND_DISPLAY`, `DBUS_SESSION_BUS_ADDRESS`, `XDG_CURRENT_DESKTOP`). The autostart file gets that automatically. The systemd user unit is tied to `graphical-session.target`. Both may be installed; the helper takes a lock under `$XDG_RUNTIME_DIR` so a second copy exits.
