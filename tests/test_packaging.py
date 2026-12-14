# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_debian_package_depends_on_libxi_and_survives_pycache_cleanup():
    script = (ROOT / "packaging" / "debian" / "build-deb.sh").read_text(encoding="utf-8")
    assert "libxi6" in script
    assert "python3-pyside6" in script
    assert "-prune" in script


def test_pkgbuild_finds_the_checkout_from_either_directory():
    text = (ROOT / "packaging" / "arch" / "PKGBUILD").read_text(encoding="utf-8")
    assert "systemd-libs" not in text
    assert "libxi" in text
    assert "pyproject.toml" in text
    assert "_repo_root" in text
    assert "pkgver=0.1.1" in text
