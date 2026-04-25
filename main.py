from __future__ import annotations

import argparse
import math
import os
import sys
from typing import Any

from airtable_client import AirtableClient
from config import load, print_summary
from deduplicator import Deduplicator
from logger import banner, error, info, success, warning


def _safe_print(line: str) -> None:
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    sys.stdout.write(line.encode(encoding, errors="replace").decode(encoding, errors="replace") + "\n")


def _color_red(text: str) -> str:
    return f"\033[31m{text}\033[0m"


def _color_green(text: str) -> str:
    return f"\033[32m{text}\033[0m"


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Airtable duplicate record remover (keep newest record per key).")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in dry-run mode (overrides DRY_RUN from .env to True).",
    )
    p.add_argument(
        "--no-confirm",
        action="store_true",
        help="Skip the YES confirmation prompt (useful for CI).",
    )
    return p.parse_args()


def _print_stats_panel(stats: dict[str, Any]) -> None:
    total = str(stats.get("total_records", 0))
    unique = str(stats.get("unique_keys", 0))
    dup = str(stats.get("duplicate_groups", 0))
    to_delete = str(stats.get("records_to_delete", 0))
    to_keep = str(stats.get("records_to_keep", 0))

    lines = [
        ("Total records fetched", total, None),
        ("Unique key groups", unique, None),
        ("Duplicate groups", dup, None),
        ("Records to DELETE", to_delete, "red"),
        ("Records to KEEP", to_keep, "green"),
    ]

    label_width = max(len(l) for l, _, _ in lines)
    value_width = max(len(v) for _, v, _ in lines)
    inner_width = label_width + 2 + value_width

    _safe_print(f"┌{'─' * inner_width}┐")
    for label, value, color in lines:
        padded = f"{label.ljust(label_width)}  {value.rjust(value_width)}"
        if color == "red":
            padded = f"{label.ljust(label_width)}  {_color_red(value.rjust(value_width))}"
        if color == "green":
            padded = f"{label.ljust(label_width)}  {_color_green(value.rjust(value_width))}"
        _safe_print(f"│ {padded} │")
    _safe_print(f"└{'─' * inner_width}┘")


def _format_seconds(seconds: float) -> str:
    if seconds < 1:
        return "~0s"
    return f"~{int(math.ceil(seconds))}s"


def main() -> int:
    args = _parse_args()

    try:
        cfg = load()
    except ValueError as exc:
        error(str(exc))
        return 1

    effective_dry_run = True if args.dry_run else cfg.dry_run

    banner("Airtable Duplicate Record Remover")
    print_summary(cfg)
    info("")

    client = AirtableClient(base_id=cfg.base_id, table_name=cfg.table_name, pat=cfg.pat)

    info("Fetching records from Airtable...")
    try:
        records = client.fetch_all_records()
    except Exception as exc:
        error(str(exc))
        return 1

    if not records:
        success("No records found. Nothing to deduplicate.")
        return 0

    deduper = Deduplicator(key_field=cfg.key_field, date_field=cfg.date_field)
    groups = deduper.group_records(records)
    ids_to_delete, stats = deduper.find_duplicates(groups)

    info("")
    _print_stats_panel(stats)
    info("")

    audit_file = deduper.save_audit_log(ids_to_delete, records)
    audit_path = os.path.abspath(audit_file)
    info(f"Audit log written: {audit_path}")

    batch_count = int(math.ceil(len(ids_to_delete) / 10)) if ids_to_delete else 0
    estimate_seconds = batch_count * 0.25
    info(f"Estimated deletion time: {_format_seconds(estimate_seconds)}")

    if effective_dry_run:
        success("Dry run complete. Set DRY_RUN=false (or omit --dry-run) to execute deletions.")
        return 0

    if not ids_to_delete:
        success("No duplicates found. Nothing to delete.")
        return 0

    if not args.no_confirm:
        warning(_color_red("WARNING: You are about to permanently delete Airtable records."))
        resp = input("Type YES to proceed with deletion: ").strip()
        if resp != "YES":
            warning("Aborted. No records were deleted.")
            return 0

    info(f"Deleting {len(ids_to_delete)} duplicate records...")
    result = client.delete_records(ids_to_delete, dry_run=False)

    deleted = int(result.get("deleted", 0))
    failed = int(result.get("failed", 0))
    if failed:
        warning(f"Deletion completed with errors. Deleted={deleted}, Failed={failed}")
        errors = result.get("errors", [])
        if isinstance(errors, list) and errors:
            error(f"First error: {errors[0]}")
        return 1

    success(f"Deletion complete. Deleted={deleted}, Failed={failed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

