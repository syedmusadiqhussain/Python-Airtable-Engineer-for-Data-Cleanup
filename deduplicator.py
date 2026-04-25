from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


def _parse_dt(value: Any) -> datetime:
    if value is None:
        return datetime.min.replace(tzinfo=timezone.utc)
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str):
        value = str(value)
    raw = value.strip()
    if not raw:
        return datetime.min.replace(tzinfo=timezone.utc)
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        try:
            dt = datetime.strptime(raw, "%d/%m/%Y").replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            return datetime.min.replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class Deduplicator:
    key_field: str
    date_field: str

    def group_records(self, records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        groups: dict[str, list[dict[str, Any]]] = {}
        for record in records:
            fields = record.get("fields", {})
            if not isinstance(fields, dict):
                continue
            raw_key = fields.get(self.key_field)
            if raw_key is None:
                continue
            key = str(raw_key).strip().lower()
            if not key:
                continue
            groups.setdefault(key, []).append(record)
        return groups

    def find_duplicates(
        self, groups: dict[str, list[dict[str, Any]]]
    ) -> tuple[list[str], dict[str, Any]]:
        total_records = sum(len(v) for v in groups.values())
        unique_keys = len(groups)
        duplicate_groups = 0
        ids_to_delete: list[str] = []

        for records in groups.values():
            if len(records) <= 1:
                continue
            duplicate_groups += 1

            def sort_key(r: dict[str, Any]) -> tuple[datetime, str]:
                fields = r.get("fields", {})
                dt_value: Any = None
                if isinstance(fields, dict):
                    dt_value = fields.get(self.date_field)
                if dt_value is None:
                    dt_value = r.get("createdTime")
                return _parse_dt(dt_value), str(r.get("id", ""))

            ordered = sorted(records, key=sort_key, reverse=True)
            ids_to_delete.extend([r["id"] for r in ordered[1:] if "id" in r])

        stats = {
            "total_records": total_records,
            "unique_keys": unique_keys,
            "duplicate_groups": duplicate_groups,
            "records_to_delete": len(ids_to_delete),
            "records_to_keep": max(0, total_records - len(ids_to_delete)),
        }
        return ids_to_delete, stats

    def save_audit_log(self, ids_to_delete: list[str], all_records: list[dict[str, Any]]) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"audit_log_{ts}.csv"

        by_id = {str(r.get("id")): r for r in all_records if r.get("id")}
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["record_id", "key_field_value", "date_field_value", "all_fields_json"])
            for rid in ids_to_delete:
                r = by_id.get(rid)
                if not r:
                    continue
                fields = r.get("fields", {})
                key_value = ""
                date_value = ""
                if isinstance(fields, dict):
                    key_value = "" if fields.get(self.key_field) is None else str(fields.get(self.key_field))
                    date_value = "" if fields.get(self.date_field) is None else str(fields.get(self.date_field))
                writer.writerow(
                    [
                        rid,
                        key_value,
                        date_value,
                        json.dumps(fields, ensure_ascii=False, separators=(",", ":")),
                    ]
                )

        return filename

