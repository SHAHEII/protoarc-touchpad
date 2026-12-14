# SPDX-License-Identifier: GPL-3.0-or-later
"""Persist touchpad preferences under $XDG_CONFIG_HOME/protoarc-touchpad/settings.json."""

from __future__ import annotations

import json
import os
from pathlib import Path

from protoarc_touchpad.models import TouchpadSettings
from protoarc_touchpad.paths import settings_path


def load_settings(path: Path | None = None) -> TouchpadSettings:
    target = path or settings_path()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return TouchpadSettings()
    if not isinstance(raw, dict):
        return TouchpadSettings()
    return TouchpadSettings.from_dict(raw)


def save_settings(settings: TouchpadSettings, path: Path | None = None) -> Path:
    target = path or settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "settings": settings.to_dict()}
    text = json.dumps(payload, indent=2) + "\n"
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, target)
    return target
