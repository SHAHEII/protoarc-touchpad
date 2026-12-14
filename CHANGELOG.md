# Changelog

## 0.1.1

- Fix the X11 crash on Debian Plasma. `XIQueryDevice` was read with an XInput1-shaped ctypes struct, so the device name pointer was a small integer and Diagnostics, `--diagnose`, and Apply died with SIGSEGV. The struct now matches XI2 (`deviceid` is an `int`, `name` is at offset 8 on amd64).
- Diagnostics no longer runs those checks just by opening the page.
- Hyprland 0.51 and newer: natural scrolling and pointer speed are applied with `hl.device` through `hyprctl`, and the same Lua is required from `hyprland.lua`. The old `device { }` block was ignored, so those two settings never reached the compositor. The mouse's natural scrolling is not changed.
- Debian package depends on `libxi6`. The package build no longer aborts while deleting its own `__pycache__` directories.
- Arch and CachyOS `PKGBUILD` finds the checkout whether `makepkg` is started from the repository root or from `packaging/arch`, and no longer depends on `systemd-libs`.
