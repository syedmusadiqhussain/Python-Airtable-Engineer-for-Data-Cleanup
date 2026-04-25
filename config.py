from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Final

from dotenv import load_dotenv

from logger import info


def _parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes", "y", "on"}:
        return True
    if normalized in {"false", "0", "no", "n", "off"}:
        return False
    raise ValueError(f"DRY_RUN must be a boolean (true/false). Got: {value!r}")


def _require(name: str) -> str:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        raise ValueError(f"Missing required environment variable: {name}")
    return value.strip()


@dataclass(frozen=True)
class Config:
    pat: str
    base_id: str
    table_name: str
    key_field: str
    date_field: str
    dry_run: bool


PAT: Final[str]
BASE_ID: Final[str]
TABLE_NAME: Final[str]
KEY_FIELD: Final[str]
DATE_FIELD: Final[str]
DRY_RUN: Final[bool]


def load() -> Config:
    load_dotenv()
    missing: list[str] = []
    for name in (
        "AIRTABLE_PAT",
        "AIRTABLE_BASE_ID",
        "AIRTABLE_TABLE_NAME",
        "UNIQUE_KEY_FIELD",
        "DATE_FIELD",
    ):
        if os.getenv(name) is None or str(os.getenv(name)).strip() == "":
            missing.append(name)

    if missing:
        raise ValueError(
            "Missing required environment variables: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill in values."
        )

    pat = _require("AIRTABLE_PAT")
    base_id = _require("AIRTABLE_BASE_ID")
    table_name = _require("AIRTABLE_TABLE_NAME")
    key_field = _require("UNIQUE_KEY_FIELD")
    date_field = _require("DATE_FIELD")
    dry_run = _parse_bool(os.getenv("DRY_RUN", "true"))

    return Config(
        pat=pat,
        base_id=base_id,
        table_name=table_name,
        key_field=key_field,
        date_field=date_field,
        dry_run=dry_run,
    )


def _mask_secret(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return value[:3] + "*" * (len(value) - 7) + value[-4:]


def print_summary(cfg: Config) -> None:
    rows = [
        ("AIRTABLE_PAT", _mask_secret(cfg.pat)),
        ("AIRTABLE_BASE_ID", cfg.base_id),
        ("AIRTABLE_TABLE_NAME", cfg.table_name),
        ("UNIQUE_KEY_FIELD", cfg.key_field),
        ("DATE_FIELD", cfg.date_field),
        ("DRY_RUN", str(cfg.dry_run)),
    ]
    key_width = max(len(k) for k, _ in rows)
    val_width = max(len(v) for _, v in rows)
    border = f"+-{'-' * key_width}-+-{'-' * val_width}-+"
    info(border)
    for k, v in rows:
        info(f"| {k.ljust(key_width)} | {v.ljust(val_width)} |")
    info(border)

