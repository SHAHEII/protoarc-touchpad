# Architecture

```
ProtoArc T1 Plus (BLE HOGP)
        │
     BlueZ  (bluetoothd, HID UUID 00001812)
        │
     uhid → hid-multitouch → /dev/input/eventN
        │
     libinput
        │
     Xorg (xf86-input-libinput)  or  KWin / mutter / wlroots
```

The GUI is a PySide6 application (`protoarc-touchpad`, app id `io.github.shaheii.ProtoArcTouchpad`). Pairing and device detection do not need root. Root, through pkexec, is only used to install the optional udev rule, hwdb entry, and `uhid` module load.

## Modules

| Module | Role |
|---|---|
| `bluez_logic` | Decide which address is advertising, which saved entries are stale, and how to explain BlueZ errors. No D-Bus. |
| `bluez` | BlueZ on the system bus via Qt D-Bus: discovery, pair, trust, connect, battery, and a NoInputNoOutput agent. `busctl` JSON is a fallback if Qt cannot unpack `GetManagedObjects`. |
| `detect` | Parse `/proc/bus/input/devices`, HID modaliases, and the sysfs driver link for `0005:04E8:7021`. |
| `status` | Map that information to off/asleep, pairing, or connected. |
| `backends/plan` | Pure translation of `TouchpadSettings` into X11 property bytes, Plasma keys, GNOME `gsettings` commands, and Sway/Hyprland snippets. |
| `backends/x11` | Set those properties with libXi. The `xinput` binary is not required. |
| `backends/plasma` | Write both `kcminputrc` groups KDE might match, and set `org.kde.KWin.InputDevice` properties when KWin is on the session bus. |
| `backends/gnome` | `gsettings` on `org.gnome.desktop.peripherals.touchpad`. |
| `hotplug` | udev netlink monitor plus a BlueZ `PropertiesChanged` subscription, with a 2 second poll behind them. Re-applies saved settings when the event node appears. |
| `persist` | User service and XDG autostart. `--watch` takes a lock so only one helper runs. |
| `diagnostics` | The verification list: BlueZ, uhid, hid-multitouch, connected, HID UUID, input node, driver, udev, X11 tapping. |

## Settings that get applied

Recommended defaults, taken from a working Plasma 6.3 / X11 session:

| Setting | Value |
|---|---|
| Tap to click | on (left / right / middle) |
| Tap and drag | on, drag lock off |
| Natural scrolling | on |
| Horizontal scrolling | on (X11 property) |
| Scroll method | two-finger |
| Click method | button areas |
| Middle emulation | off |
| Left-handed | off |
| Disable while typing | on |
| Pointer speed | 0 |
| Acceleration profile | adaptive |

Plasma stores this under `~/.config/kcminputrc` in two groups, because one X server reported product id 0 while udev reports `0x7021` (28705):

```
[Libinput][1256][0][ProtoArc T1 Plus Touchpad]
[Libinput][1256][28705][ProtoArc T1 Plus Touchpad]
```

`1256` is `0x04E8`. KWin on Wayland also accepts the same values over D-Bus (`tapToClick`, `naturalScroll`, `clickMethodAreas`, …). Setting a click-method property to false makes KWin enable the *other* method, so the app only sets the chosen method to true.

GNOME stores one set of touchpad keys for the whole session. Sway gets a snippet under `~/.config/protoarc-touchpad/` because it reads libinput options from its own config. Hyprland 0.51 and newer ignores a hyprlang `device` block; this app calls `hl.device` on the running compositor and writes `~/.config/hypr/protoarc_touchpad.lua`, required once from `hyprland.lua`. Other Wayland compositors get the same explanation: an unprivileged app cannot poke libinput the way X11 can.

User choices also live in `~/.config/protoarc-touchpad/settings.json` so the helper can re-apply them. A Bluetooth reconnect resets libinput tapping to off unless something writes the properties again.

## Pairing

1. Power the adapter and register a Just-Works agent (the desktop agent is used instead when one is already the default).
2. `SetDiscoveryFilter` transport `le` when BlueZ accepts it, then `StartDiscovery`.
3. Show `ProtoArc T1 Plus` devices that have an RSSI.
4. Stop discovery before `Pair`. An active LE scan is a common cause of `le-connection-abort-by-local`.
5. `Pair`, set `Trusted`, `Connect`, then wait for the input node and `hid-multitouch`.
6. Offer to remove other paired ProtoArc addresses that are not connected and not advertising.

## What this app does not do

It does not ship firmware, talk to a vendor driver, or bind the pad as a mouse-only device. It does not claim that three-finger compositor gestures work on X11. It does not hardcode a Bluetooth address or a home directory.
