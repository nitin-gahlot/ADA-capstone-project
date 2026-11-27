"""Tiny dependency-free helpers for colourful, readable terminal traces."""

from __future__ import annotations

import os
import re
import sys
from typing import List, Sequence

_USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
if os.name == "nt":
    os.system("")                      # enables ANSI escape codes on Windows 10+
try:
    sys.stdout.reconfigure(encoding="utf-8")   # box-drawing chars on any console
except Exception:  # pragma: no cover
    pass

_CODES = {"bold": 1, "dim": 2, "red": 31, "green": 32, "yellow": 33, "blue": 34,
          "magenta": 35, "cyan": 36, "white": 37, "grey": 90}
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def c(text, *styles: str) -> str:
    if not _USE_COLOR or not styles:
        return str(text)
    return "".join(f"\x1b[{_CODES[s]}m" for s in styles) + str(text) + "\x1b[0m"


def vlen(s: str) -> int:
    """Visible length (ignores ANSI codes)."""
    return len(_ANSI.sub("", s))


def pad(s: str, width: int, align: str = "<") -> str:
    gap = max(0, width - vlen(s))
    if align == ">":
        return " " * gap + s
    if align == "^":
        return " " * (gap // 2) + s + " " * (gap - gap // 2)
    return s + " " * gap


BANNER = r"""
  ____                     _ ____  _ _       _
 |  _ \ __ _ _ __ ___ ___ | |  _ \(_) | ___ | |_
 | |_) / _` | '__/ __/ _ \| | |_) | | |/ _ \| __|
 |  __/ (_| | | | (_|  __/| |  __/| | | (_) | |_
 |_|   \__,_|_|  \___\___||_|_|   |_|_|\___/ \__|
"""


def banner(subtitle: str = "Intelligent Courier Planning System") -> None:
    print(c(BANNER, "cyan", "bold"))
    print("  " + c(subtitle, "bold") + c("   sort -> pack -> path -> route", "grey"))
    print()


def phase(number: int, title: str) -> None:
    """Big divider that opens one assessment phase."""
    text = f"  PHASE {number}  ·  {title.upper()}  "
    width = max(78, len(text) + 4)
    print()
    print()
    print(c("╔" + "═" * (width - 2) + "╗", "magenta", "bold"))
    print(c("║", "magenta", "bold") + c(pad(text, width - 2), "bold", "white") + c("║", "magenta", "bold"))
    print(c("╚" + "═" * (width - 2) + "╝", "magenta", "bold"))


def section(title: str, step: str = "") -> None:
    tag = c(f" {step} ", "bold", "white") if step else ""
    line = "─" * max(4, 74 - len(title) - len(step))
    print()
    print(c("┌─", "cyan") + tag + c(f" {title} ", "bold", "cyan") + c(line, "cyan"))


def info(label: str, value) -> None:
    print(c("│ ", "cyan") + c(f"{label:<26}", "grey") + str(value))


def note(text: str) -> None:
    print(c("│ ", "cyan") + c(text, "dim"))


def table(headers: Sequence[str], rows: List[Sequence], aligns: str = "") -> None:
    cols = len(headers)
    aligns = (aligns or "<" * cols).ljust(cols, "<")
    srows = [[str(x) for x in r] for r in rows]
    widths = [max([vlen(headers[i])] + [vlen(r[i]) for r in srows]) for i in range(cols)]
    bar = c("│ ", "cyan")
    sep = "  "
    print(bar + sep.join(c(pad(h, widths[i], aligns[i]), "bold") for i, h in enumerate(headers)))
    print(bar + c(sep.join("─" * w for w in widths), "grey"))
    for r in srows:
        print(bar + sep.join(pad(r[i], widths[i], aligns[i]) for i in range(cols)))


def meter(value: float, maximum: float, width: int = 24, color: str = "green") -> str:
    frac = 0 if maximum <= 0 else max(0.0, min(1.0, value / maximum))
    full = int(round(frac * width))
    return c("█" * full, color) + c("░" * (width - full), "grey")


PRIORITY_STYLE = {"EXPRESS": ("red", "bold"), "PRIORITY": ("yellow",), "STANDARD": ("green",)}


def prio(p: str) -> str:
    return c(p, *PRIORITY_STYLE.get(p, ()))
