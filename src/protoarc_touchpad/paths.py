# SPDX-License-Identifier: GPL-3.0-or-later
"""XDG paths and packaged data files. Nothing here points at a particular home directory."""

from __future__ import annotations

import os
from pathlib import Path


def config_home() -> Path:
    override = os.environ.get("XDG_CONFIG_HOME")
    if override:
        return Path(override)
    return Path.home() / ".config"


def data_home() -> Path:
    override = os.environ.get("XDG_DATA_HOME")
    if override:
        return Path(override)
    return Path.home() / ".local" / "share"


def runtime_home() -> Path:
    override = os.environ.get("XDG_RUNTIME_DIR")
    if override:
        return Path(override)
    fallback = Path.home() / ".cache" / "protoarc-touchpad"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def app_config_dir() -> Path:
    path = config_home() / "protoarc-touchpad"
    return path


def settings_path() -> Path:
    return app_config_dir() / "settings.json"


def kcminputrc_path() -> Path:
    return config_home() / "kcminputrc"


def snippet_dir() -> Path:
    return app_config_dir()


def package_data(*parts: str) -> Path:
    root = Path(__file__).resolve().parent / "data"
    return root.joinpath(*parts)


def read_package_text(*parts: str) -> str:
    return package_data(*parts).read_text(encoding="utf-8")
