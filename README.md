# ProtoArc Touchpad

Linux setup tool for the [ProtoArc T1 Plus](docs/hardware.md), a Bluetooth LE touchpad that is sold as Windows-only and speaks standard HID-over-GATT.

The app pairs the channel that is advertising right now, applies tap / scroll / click settings through KDE Plasma, GNOME, or X11, and puts those settings back when the pad reconnects. App id: `io.github.shaheii.ProtoArcTouchpad`.

It was written against a pad that was brought up on Debian 13, kernel 6.12, BlueZ 5.82, libinput 1.28, and Plasma 6.3 on X11. The same stack exists on Arch, CachyOS, and NixOS. See [what was not tested on hardware](#what-this-tree-has-not-verified-on-a-real-pad).

License: GPL-3.0-or-later.

## What it fixes

Two separate failures show up with this pad:

1. **Paired but dead.** BlueZ says paired and trusted, `Connected` is no, and connect fails with `le-connection-abort-by-local`. Each channel button (B1, B2, B3) uses a different random LE address. The saved address is a channel that is not advertising. The wizard scans and pairs the address that has an RSSI, then offers to delete the stale ones.
2. **Connected, but it acts like a plain mouse.** The kernel driver is fine (`hid-multitouch`). Tap-to-click defaults to off. The settings page turns on tapping and natural scrolling, keeps two-finger scrolling, and keeps click method on button areas so the physical corners stay left and right click.

BlueZ reports appearance `0x03c1` (keyboard). Ignore that. The kernel name is `ProtoArc T1 Plus Touchpad`.

## Requirements

- Linux with BlueZ (`bluetoothd`), a Bluetooth 4+ adapter, and a graphical session.
- Python 3.11+.
- PySide6 (Qt 6).
- Kernel modules `uhid`, `hid-multitouch`, and `bluetooth`. `uhid` is often built in.
- For the optional driver fix: `pkexec` (polkit). Pairing and X11 settings do not need root.
- A desktop that uses libinput. KDE Plasma and GNOME are configured directly. Sway gets a config snippet. Hyprland 0.51 and newer is configured with `hl.device`. Other Wayland compositors are told why the app cannot push settings itself.

You do not need a vendor driver, `xinput`, or membership of the `input` group.

## Install

### pipx (Debian, Ubuntu, Arch, CachyOS, and other distros)

```bash
pipx install .
# or, once this repository is published on a forge you can reach:
# pipx install git+https://github.com/SHAHEII/protoarc-touchpad.git
```

`pipx ensurepath` if the command is not on `PATH`. A normal virtualenv works too:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/protoarc-touchpad
```

PySide6 is installed from PyPI (`PySide6-Essentials`). You still need system libraries for Qt (on Debian/Ubuntu: `libegl1`, `libgl1`, `libxkbcommon0`, `libdbus-1-3`, `libglib2.0-0`).

### Debian 13 package

The `.deb` uses Debian's `python3-pyside6` rather than a bundled Qt. Ubuntu 24.04 does not ship PySide6 in apt; use pipx there.

```bash
sudo apt install python3 python3-pyside6 bluez pkexec udev dpkg-dev
packaging/debian/build-deb.sh
sudo apt install ./dist/protoarc-touchpad_0.1.1_all.deb
```

The package also installs the udev rule, hwdb entry, `uhid` module load, a user service unit, the desktop file, and a polkit policy.

### Arch Linux and CachyOS

CachyOS uses Arch packages, so the same `PKGBUILD` applies. From a git checkout:

```bash
makepkg -p packaging/arch/PKGBUILD -si
```

Runtime packages: `python`, `pyside6`, `bluez`, `polkit`, `libxi`.

### NixOS

```bash
nix run .#protoarc-touchpad
```

The udev rule is not installed by `nix run`. Add the module from this flake:

```nix
{
  inputs.protoarc.url = "path:/path/to/protoarc-touchpad"; # or the github flake
  outputs = { nixpkgs, protoarc, ... }: {
    nixosConfigurations.host = nixpkgs.lib.nixosSystem {
      modules = [
        protoarc.nixosModules.default
        { hardware.protoarc-t1plus.enable = true; }
      ];
    };
  };
}
```

That loads `uhid` and installs the hid-samsung workaround plus the external-touchpad hwdb entry.

## Use

Launch **ProtoArc Touchpad** from the application menu, or run `protoarc-touchpad`.

1. **Pairing.** Power the pad on. Short-press B1, B2, or B3, then hold that button for 3–5 seconds until the LED blinks fast. Fast blink means pairing, solid means connected, dark means off or asleep (tap the pad to wake it). Press **The LED is blinking fast — scan**, select the row that shows a signal, and pair. If older ProtoArc addresses are saved and not connected, remove them.
2. **Touchpad.** Turn on tap-to-click, natural scrolling, and the click method you want, then **Apply**. The page names the backend it will use.
3. Leave **Re-apply when the touchpad reconnects** on. That installs `~/.config/autostart/protoarc-touchpad.desktop` and a systemd user service. Both may be present; `--watch` locks so only one stays running. Reconnects reset tapping to off unless this helper runs.
4. **Diagnostics** runs the checks (BlueZ connected, `hid-multitouch` bound, input node, libinput tapping on X11) and copies the report.

If diagnostics say `hid-samsung` claimed `04E8:7021`, use **Install udev rule**. The dialog lists the files, then pkexec asks for an administrator password. The password prompt names the action after the polkit policy is installed; the dialog is the explanation either way.

### Command line

```bash
protoarc-touchpad                 # window
protoarc-touchpad --apply         # apply the saved settings once
protoarc-touchpad --watch         # wait for reconnect and re-apply
protoarc-touchpad --diagnose      # print the report; exit 1 if a check failed
protoarc-touchpad --install-udev  # pkexec install of the optional system files
```

Headless check used by CI:

```bash
QT_QPA_PLATFORM=offscreen protoarc-touchpad --self-check
```

## X11 and Wayland

Details are in [docs/x11-wayland.md](docs/x11-wayland.md).

- **X11:** libinput properties are set on the live device. Plasma also gets `kcminputrc`. Three-finger swipes need a compositor gesture path that this Xorg does not provide.
- **Plasma Wayland:** KWin D-Bus (`org.kde.KWin.InputDevice`) plus `kcminputrc`. Three-finger swipes are KWin's.
- **GNOME:** `gsettings` under `org.gnome.desktop.peripherals.touchpad` (session-wide, which is how GNOME stores touchpad settings).
- **Sway:** a snippet in `~/.config/protoarc-touchpad/`.
- **Hyprland:** `hyprctl eval` of `hl.device` for the running session, plus `require("protoarc_touchpad")` in `hyprland.lua` so natural scrolling and pointer speed survive a reload. The mouse is not changed.
- **Other Wayland compositors:** the app saves your choices and says it cannot push libinput settings itself.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ruff check .
.venv/bin/pytest
QT_QPA_PLATFORM=offscreen .venv/bin/protoarc-touchpad --self-check
```

GitHub Actions runs ruff, pytest, and the offscreen launch on Python 3.11 and 3.12.

## Layout

```
src/protoarc_touchpad/    application
docs/hardware.md          device, channels, LED, the two failure modes
docs/architecture.md      process and backends
docs/x11-wayland.md       what each session can change
packaging/debian/         .deb build script
packaging/arch/PKGBUILD   Arch and CachyOS
flake.nix                 Nix package and NixOS module
```

## Uninstall

- pipx: `pipx uninstall protoarc-touchpad`
- Debian: `sudo apt remove protoarc-touchpad`
- The reconnect helper, if you enabled it: turn the checkbox off and Apply, or delete `~/.config/autostart/protoarc-touchpad.desktop` and `~/.config/systemd/user/protoarc-touchpad.service`, then `systemctl --user disable --now protoarc-touchpad.service`.
- Optional system files, if you installed them by hand: `/etc/udev/rules.d/99-protoarc-t1plus.rules`, `/etc/udev/hwdb.d/99-protoarc-t1plus.hwdb`, `/etc/modules-load.d/protoarc-uhid.conf`, and the polkit policy under `/usr/share/polkit-1/actions/`.

## What this tree has not verified on a real pad

CI and the development environment do not contain a ProtoArc T1 Plus, so these paths are implemented from the engineering notes and unit-tested as data, not exercised against hardware:

- BlueZ discovery, pairing, the Just-Works agent, and removal of a stale channel.
- The `hid-samsung` unbind rule.
- Live KWin D-Bus property changes, GNOME `gsettings` on a running session, and Sway/Hyprland reload.
- Battery percentage updates and the reconnect helper across a real sleep/wake.
- Plasma Wayland gestures and an Xorg that does advertise XGesture (the reference machine did not).

The logic those features depend on (address choice, input-node parsing, property bytes, `kcminputrc` groups, diagnostic pass/fail) is covered by unit tests.
