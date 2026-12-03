"""Tiny .env reader/writer (KEY=VALUE per line). No external dependency needed."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict

_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def parse_env(text: str) -> Dict[str, str]:
    """Parse .env text. Supports comments, blank lines, `export KEY=...` and quoted values."""
    out: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if not _KEY_RE.match(key):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            quote, value = value[0], value[1:-1]
            if quote == '"':
                value = value.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
        else:
            value = re.split(r"\s+#", value, 1)[0].rstrip()  # strip inline comment
        out[key] = value
    return out


def load_env_file(path: Path) -> Dict[str, str]:
    try:
        return parse_env(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError):
        return {}


def invalid_lines(text: str) -> list:
    """Line numbers (1-based) that are neither blank, comments, nor KEY=VALUE."""
    bad = []
    for i, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key = line.split("=", 1)[0].strip()
        if "=" not in line or not _KEY_RE.match(key):
            bad.append(i)
    return bad


def mask_env(text: str) -> str:
    """Hide values for display: TOKEN=abc123 -> TOKEN=••••••"""
    lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if s and not s.startswith("#") and "=" in s:
            key, value = raw.split("=", 1)
            lines.append(f"{key}={'•' * min(max(len(value.strip()), 4), 12) if value.strip() else ''}")
        else:
            lines.append(raw)
    return "\n".join(lines)
