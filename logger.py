from __future__ import annotations

import sys
from datetime import datetime
from typing import Final

_RESET: Final[str] = "\033[0m"
_GREEN: Final[str] = "\033[32m"
_YELLOW: Final[str] = "\033[33m"
_RED: Final[str] = "\033[31m"


def _ts() -> str:
    return datetime.now().strftime("[%H:%M:%S]")


def _write(line: str) -> None:
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    safe = line.encode(encoding, errors="replace").decode(encoding, errors="replace")
    sys.stdout.write(safe + "\n")


def info(msg: str) -> None:
    _write(f"{_ts()} {msg}")


def success(msg: str) -> None:
    _write(f"{_GREEN}{_ts()} {msg}{_RESET}")


def warning(msg: str) -> None:
    _write(f"{_YELLOW}{_ts()} {msg}{_RESET}")


def error(msg: str) -> None:
    _write(f"{_RED}{_ts()} {msg}{_RESET}")


def banner(title: str) -> None:
    line = "=" * len(title)
    _write(line)
    _write(title)
    _write(line)
