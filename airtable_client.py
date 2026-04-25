from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import requests
from requests import Response
from tqdm import tqdm

from logger import error, info, warning


def _chunks(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


@dataclass(frozen=True)
class AirtableClient:
    base_id: str
    table_name: str
    pat: str

    def __post_init__(self) -> None:
        session = requests.Session()
        session.headers.update({"Authorization": f"Bearer {self.pat}"})
        object.__setattr__(self, "_session", session)

    @property
    def base_url(self) -> str:
        table = quote(self.table_name, safe="")
        return f"https://api.airtable.com/v0/{self.base_id}/{table}"

    def fetch_all_records(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        offset: str | None = None
        progress = tqdm(desc="Fetching pages", unit="page")
        pages = 0

        try:
            while True:
                params: dict[str, Any] = {"pageSize": 100}
                if offset:
                    params["offset"] = offset

                data = self._request_json("GET", params=params)
                page_records = data.get("records", [])
                if not isinstance(page_records, list):
                    raise RuntimeError("Unexpected API response: 'records' is not a list.")

                records.extend(page_records)
                pages += 1
                progress.update(1)
                progress.set_postfix(pages=pages, total_records=len(records))

                offset = data.get("offset")
                if not offset:
                    break
        except Exception as exc:
            raise RuntimeError(f"Failed to fetch records: {exc}") from exc
        finally:
            progress.close()

        return records

    def delete_records(self, record_ids: list[str], dry_run: bool) -> dict[str, Any]:
        cleaned = [rid for rid in record_ids if rid and rid.strip()]
        if dry_run:
            if cleaned:
                info(f"DRY RUN: would delete {len(cleaned)} records.")
                for rid in cleaned[:10]:
                    info(f"DRY RUN: would delete record {rid}")
                if len(cleaned) > 10:
                    info(f"DRY RUN: ...and {len(cleaned) - 10} more")
            else:
                info("DRY RUN: no records to delete.")
            return {"deleted": 0, "skipped": len(cleaned)}

        batches = _chunks(cleaned, 10)
        if not batches:
            return {"deleted": 0, "failed": 0, "errors": []}

        summary: dict[str, Any] = {"deleted": 0, "failed": 0, "errors": []}
        progress = tqdm(total=len(batches), desc="Deleting batches", unit="batch")
        try:
            for batch in batches:
                try:
                    params = [("records[]", rid) for rid in batch]
                    data = self._request_json("DELETE", params=params)
                    deleted_records = data.get("records", [])
                    if isinstance(deleted_records, list):
                        summary["deleted"] += len(deleted_records)
                    else:
                        summary["failed"] += len(batch)
                        summary["errors"].append(
                            {"batch": batch, "error": "Unexpected API response: 'records' is not a list."}
                        )
                except Exception as exc:
                    summary["failed"] += len(batch)
                    summary["errors"].append({"batch": batch, "error": str(exc)})
                finally:
                    progress.update(1)
                    time.sleep(0.25)
        finally:
            progress.close()

        return summary

    def _request_json(self, method: str, params: Any) -> dict[str, Any]:
        backoffs = [1, 2, 4, 8]
        attempt = 0

        while True:
            response: Response | None = None
            try:
                response = self._session.request(method, self.base_url, params=params, timeout=30)
                if response.status_code == 429:
                    if attempt >= len(backoffs):
                        raise RuntimeError("HTTP 429 rate limit persists after maximum retries.")
                    wait = backoffs[attempt]
                    warning(f"HTTP 429 rate limited. Retrying in {wait}s...")
                    time.sleep(wait)
                    attempt += 1
                    continue

                if response.status_code >= 400:
                    details: Any
                    try:
                        details = response.json()
                    except Exception:
                        details = response.text
                    raise RuntimeError(f"HTTP {response.status_code}: {details}")

                data = response.json()
                if not isinstance(data, dict):
                    raise RuntimeError("Unexpected API response: JSON root is not an object.")
                return data
            except requests.RequestException as exc:
                if attempt >= len(backoffs):
                    raise RuntimeError(str(exc)) from exc
                wait = backoffs[attempt]
                warning(f"Network error. Retrying in {wait}s...")
                time.sleep(wait)
                attempt += 1
            except ValueError as exc:
                body = ""
                if response is not None:
                    body = response.text
                error(f"Invalid JSON response: {body}")
                raise RuntimeError("Invalid JSON response from Airtable API.") from exc
            finally:
                time.sleep(0.25)

