# Airtable Duplicate Record Remover

Delete duplicate records from an Airtable table via the Airtable REST API, keeping the newest record per unique key.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)

## Features

- Fetches all Airtable records with pagination (100/page) and rate-limit backoff
- Deduplicates by a unique key field (case-insensitive, whitespace-trimmed)
- Keeps the newest record per key (by a configurable date field, with fallback to `createdTime`)
- Deletes in safe batches (10 records/request) with progress bars
- Dry-run mode to preview deletions without modifying Airtable
- Writes an audit CSV (`audit_log_YYYYMMDD_HHMMSS.csv`) for rollback and verification

## Prerequisites

- Python 3.8+
- An Airtable Personal Access Token (PAT) with permissions to read and delete records in the target base/table

## Installation

```bash
git clone https://github.com/syedmusadiqhussain/Python-Airtable-Engineer-for-Data-Cleanup.git
cd Python-Airtable-Engineer-for-Data-Cleanup
python -m pip install -r requirements.txt
```

Create your `.env`:

```bash
cp .env.example .env
```

Then edit `.env` with your values.

## Configuration

| Environment Variable | Type | Description | Example |
|---|---|---|---|
| `AIRTABLE_PAT` | string | Airtable Personal Access Token | `patXXXXXXXXXXXXXX` |
| `AIRTABLE_BASE_ID` | string | Airtable Base ID | `appXXXXXXXXXXXXXX` |
| `AIRTABLE_TABLE_NAME` | string | Table name (as shown in Airtable) | `Table 1` |
| `UNIQUE_KEY_FIELD` | string | Field used as the dedupe key | `Email` |
| `DATE_FIELD` | string | Field used to choose the newest record | `Created Time` |
| `DRY_RUN` | bool | If true, no deletions happen | `true` |

## Usage

Dry run:

```bash
python main.py --dry-run
```

Live run (uses `DRY_RUN` from `.env` and asks for confirmation):

```bash
python main.py
```

CI / non-interactive (skips confirmation prompt):

```bash
python main.py --no-confirm
```

## Expected Terminal Output

```text
===============================
Airtable Duplicate Record Remover
===============================
+-------------------+----------------------+
| AIRTABLE_PAT       | pat************1234 |
| AIRTABLE_BASE_ID   | appXXXXXXXXXXXXXX   |
| AIRTABLE_TABLE_NAME| YourTableName       |
| UNIQUE_KEY_FIELD   | Email               |
| DATE_FIELD         | Created Time        |
| DRY_RUN            | True                |
+-------------------+----------------------+

[12:00:01] Fetching records from Airtable...

┌──────────────────────────────┐
│ Total records fetched  8,241  │
│ Unique key groups      6,100  │
│ Duplicate groups       1,200  │
│ Records to DELETE      1,523  │
│ Records to KEEP        6,718  │
└──────────────────────────────┘

[12:00:20] Audit log written: /path/to/audit_log_YYYYMMDD_HHMMSS.csv
[12:00:20] Estimated deletion time: ~39s
[12:00:20] Dry run complete. Set DRY_RUN=false (or omit --dry-run) to execute deletions.
```

## Project Structure

```text
.
├── .env.example
├── .gitignore
├── README.md
├── airtable_client.py
├── config.py
├── deduplicator.py
├── logger.py
├── main.py
└── requirements.txt
```

## Safety & Rollback

- Dry run first: use `--dry-run` or set `DRY_RUN=true`.
- Review the generated `audit_log_*.csv` before deleting.
- If you need to restore a record, use the audit CSV as a reference to re-create it in Airtable.

## Rate Limits

- Airtable enforces rate limits and can return HTTP 429.
- This project retries HTTP 429 using exponential backoff (1s, 2s, 4s, 8s) and paces requests with a 0.25s delay.

## Contributing

Pull requests are welcome. Please keep changes focused, add clear commit messages, and test the CLI locally.

## License

MIT
