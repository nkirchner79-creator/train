"""TUI helpers — rich-based, no prompt_toolkit yet to keep deps minimal.

Falls back to plain stdout if rich is unavailable.
"""
from __future__ import annotations

import sys
from typing import Iterable

try:
    from rich.console import Console
    from rich.markdown import Markdown
    from rich.table import Table
    _HAVE_RICH = True
except Exception:
    _HAVE_RICH = False

from .config import Settings


class Screen:
    def __init__(self, settings: Settings):
        self.no_color = settings.no_color or not _HAVE_RICH
        self._console = Console(no_color=settings.no_color, highlight=False) if _HAVE_RICH else None

    def print(self, msg: str = "") -> None:
        if self._console is not None:
            self._console.print(msg)
        else:
            print(msg)

    def markdown(self, md: str) -> None:
        if self._console is not None:
            self._console.print(Markdown(md))
        else:
            print(md)

    def header(self, text: str) -> None:
        sep = "=" * max(40, len(text) + 4)
        self.print(f"\n{sep}\n  {text}\n{sep}")

    def table(self, columns: list[str], rows: Iterable[Iterable]) -> None:
        if self._console is not None:
            t = Table(*columns, show_lines=False)
            for row in rows:
                t.add_row(*[str(c) for c in row])
            self._console.print(t)
        else:
            print(" | ".join(columns))
            for r in rows:
                print(" | ".join(str(c) for c in r))

    def prompt(self, text: str) -> str:
        sys.stdout.write(text)
        sys.stdout.flush()
        try:
            return input()
        except EOFError:
            return ""
