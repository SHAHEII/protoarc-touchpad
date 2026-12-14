# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop backends that turn TouchpadSettings into something the session will honor."""

from protoarc_touchpad.backends.apply import apply_settings

__all__ = ["apply_settings"]
