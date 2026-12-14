# SPDX-License-Identifier: GPL-3.0-or-later
"""Update selected INI sections without rewriting the rest of the file.

KDE stores a device as one header whose name itself contains brackets:

    [Libinput][1256][28705][ProtoArc T1 Plus Touchpad]
"""

from __future__ import annotations

import re

_HEADER = re.compile(r"^\[(.+)\]\s*$")


def update_sections(text: str, updates: dict[str, dict[str, str]]) -> str:
    if not updates:
        return text
    newline = "\n"
    body = text.replace("\r\n", "\n")
    if body and not body.endswith("\n"):
        body += "\n"
    lines = body.split("\n")
    # split() drops a trailing empty only when the string ends with newline... keep it simple.
    if body.endswith("\n"):
        lines = body[:-1].split("\n") if body[:-1] else []
    else:
        lines = body.split("\n") if body else []

    sections: list[tuple[str | None, list[str]]] = []
    current_name: str | None = None
    current_lines: list[str] = []
    for line in lines:
        match = _HEADER.match(line.strip())
        if match and not line.strip().startswith("#") and not line.strip().startswith(";"):
            sections.append((current_name, current_lines))
            current_name = match.group(1)
            current_lines = []
        else:
            current_lines.append(line)
    sections.append((current_name, current_lines))

    seen: set[str] = set()
    output: list[str] = []
    for name, content in sections:
        if name is None:
            output.extend(content)
            continue
        if name in updates:
            seen.add(name)
            rendered = _merge(content, updates[name])
            if output and output[-1] != "":
                output.append("")
            output.append(f"[{name}]")
            output.extend(rendered)
        else:
            if output and output[-1] != "":
                output.append("")
            output.append(f"[{name}]")
            output.extend(content)

    for name, values in updates.items():
        if name in seen:
            continue
        if output and output[-1] != "":
            output.append("")
        output.append(f"[{name}]")
        for key, value in values.items():
            output.append(f"{key}={value}")

    rendered_text = "\n".join(output).rstrip() + newline
    return rendered_text


def _merge(existing: list[str], values: dict[str, str]) -> list[str]:
    remaining = dict(values)
    result: list[str] = []
    for line in existing:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith(";") or "=" not in stripped:
            result.append(line)
            continue
        key = stripped.split("=", 1)[0].strip()
        if key in remaining:
            result.append(f"{key}={remaining.pop(key)}")
        else:
            result.append(line)
    for key, value in remaining.items():
        result.append(f"{key}={value}")
    while result and result[-1] == "":
        result.pop()
    return result
