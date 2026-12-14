#!/bin/sh
# Build a Debian package for Debian 13 (trixie) and newer.
# The package uses the system PySide6 packages; it does not vendor Qt.
# Usage, from the repository root:  packaging/debian/build-deb.sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' "$ROOT/pyproject.toml")
PKG=protoarc-touchpad
ARCH=all
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

PREFIX=$STAGE/usr
SHARE=$PREFIX/share/protoarc-touchpad

mkdir -p \
  "$SHARE/src" \
  "$PREFIX/bin" \
  "$PREFIX/share/applications" \
  "$PREFIX/share/icons/hicolor/scalable/apps" \
  "$PREFIX/share/polkit-1/actions" \
  "$PREFIX/lib/udev/rules.d" \
  "$PREFIX/lib/udev/hwdb.d" \
  "$PREFIX/lib/modules-load.d" \
  "$PREFIX/lib/systemd/user" \
  "$STAGE/DEBIAN"

cp -a "$ROOT/src/protoarc_touchpad" "$SHARE/src/"
# Drop caches that may have been created by local test runs.
# prune so find does not descend into a directory it is deleting (that exits non-zero under set -e).
find "$SHARE" -type d -name '__pycache__' -prune -exec rm -rf {} + || true
find "$SHARE" -name '*.pyc' -delete || true

cat > "$PREFIX/bin/protoarc-touchpad" << EOF
#!/usr/bin/python3
import sys
sys.path.insert(0, "/usr/share/protoarc-touchpad/src")
from protoarc_touchpad.__main__ import main
raise SystemExit(main())
EOF
chmod 755 "$PREFIX/bin/protoarc-touchpad"

install -m 644 "$ROOT/src/protoarc_touchpad/data/applications/io.github.shaheii.ProtoArcTouchpad.desktop" \
  "$PREFIX/share/applications/io.github.shaheii.ProtoArcTouchpad.desktop"
install -m 644 "$ROOT/src/protoarc_touchpad/data/icons/hicolor/scalable/apps/io.github.shaheii.ProtoArcTouchpad.svg" \
  "$PREFIX/share/icons/hicolor/scalable/apps/io.github.shaheii.ProtoArcTouchpad.svg"
install -m 644 "$ROOT/src/protoarc_touchpad/data/udev/99-protoarc-t1plus.rules" \
  "$PREFIX/lib/udev/rules.d/99-protoarc-t1plus.rules"
install -m 644 "$ROOT/src/protoarc_touchpad/data/hwdb/99-protoarc-t1plus.hwdb" \
  "$PREFIX/lib/udev/hwdb.d/99-protoarc-t1plus.hwdb"
install -m 644 "$ROOT/src/protoarc_touchpad/data/modules-load.d/protoarc-uhid.conf" \
  "$PREFIX/lib/modules-load.d/protoarc-uhid.conf"
install -m 644 "$ROOT/src/protoarc_touchpad/data/systemd/protoarc-touchpad.service" \
  "$PREFIX/lib/systemd/user/protoarc-touchpad.service"

# Point the packaged policy at the packaged executable.
sed "s|@BIN@|/usr/bin/protoarc-touchpad|" \
  "$ROOT/src/protoarc_touchpad/data/polkit/io.github.shaheii.ProtoArcTouchpad.policy" \
  > "$PREFIX/share/polkit-1/actions/io.github.shaheii.ProtoArcTouchpad.policy"
chmod 644 "$PREFIX/share/polkit-1/actions/io.github.shaheii.ProtoArcTouchpad.policy"

cat > "$STAGE/DEBIAN/control" << EOF
Package: $PKG
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: ProtoArc Touchpad contributors <https://github.com/SHAHEII/protoarc-touchpad>
Depends: python3 (>= 3.11), python3-pyside6, bluez, pkexec, udev, libxi6
Recommends: libinput-tools
Homepage: https://github.com/SHAHEII/protoarc-touchpad
Description: Pair and configure the ProtoArc T1 Plus touchpad
 GUI for the ProtoArc T1 Plus Bluetooth LE touchpad. Pairs the channel
 that is advertising, applies libinput settings on KDE Plasma, GNOME,
 and X11, and re-applies them when the pad reconnects.
EOF

cat > "$STAGE/DEBIAN/postinst" << 'EOF'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
  if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules || true
    udevadm trigger --subsystem-match=hid || true
  fi
  if command -v systemd-hwdb >/dev/null 2>&1; then
    systemd-hwdb update || true
  fi
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/DEBIAN/postrm" << 'EOF'
#!/bin/sh
set -e
if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
  if command -v udevadm >/dev/null 2>&1; then
    udevadm control --reload-rules || true
  fi
  if command -v systemd-hwdb >/dev/null 2>&1; then
    systemd-hwdb update || true
  fi
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postrm"

OUT=$ROOT/dist
mkdir -p "$OUT"
dpkg-deb --root-owner-group --build "$STAGE" "$OUT/${PKG}_${VERSION}_${ARCH}.deb"
echo "Wrote $OUT/${PKG}_${VERSION}_${ARCH}.deb"
