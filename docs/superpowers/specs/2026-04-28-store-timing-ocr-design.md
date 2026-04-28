# Store Opening / Closing Time OCR — Design

**Date:** 2026-04-28
**Status:** Approved — pending implementation plan

## Summary

A Python CLI script that, for a configured list of stores, downloads two short surveillance clips per day (`<date>_first_10sec.mp4` and `<date>_last_10sec.mp4`) from S3, OCRs the timestamp burned into the top-left corner of the video, and writes the open / close times to a CSV.

## Goals

- One run produces one CSV row per configured store for one date.
- Pure config-driven (YAML) — no CLI parameters except the config path.
- Robust to missing files, OCR failures, and unreadable videos: those become a marked row, never a crash.
- Beginner-friendly code organization: small modules with one responsibility each.

## Non-goals

- Multi-date / backfill runs in one invocation. The script handles one date per run.
- Web UI or dashboard.
- Real-time / streaming processing.
- Cross-checking the OCR'd date against the config date.
- De-duplication of repeated store IDs in the config.

## Configuration

YAML file (default `config.yaml`, path overridable via `--config`).

```yaml
# AWS / S3
bucket: proactai-videostorage
client_id: davaindia

# Date to process. Optional. Format: YYYY-MM-DD.
# If omitted or null, today's date in local time is used.
date: 2026-04-26

# Stores to process, in this exact order. Folder names exactly as in S3.
stores:
  - davaindia_CDLIOC0021
  - davaindia_CGJBAR0022
  - davaindia_CGJSUR0600

# CSV output path. Optional.
# Default: output/store_timings_<date>.csv
output_path: output/store_timings.csv

# Delete downloaded videos from temp/ after OCR?
# Default: false (keep them — useful for debugging).
delete_after_ocr: false
```

A second file `config.example.yaml` with the same shape is committed to the repo as a template. The real `config.yaml` is git-ignored.

### S3 path construction

For each store and each video kind, the script builds:

```
s3://<bucket>/<client_id>/recordings/store_timing_clips/<store_id>/<date>_first_10sec.mp4
s3://<bucket>/<client_id>/recordings/store_timing_clips/<store_id>/<date>_last_10sec.mp4
```

### Validation rules (enforced on config load)

- `bucket`, `client_id`, `stores` are required and non-empty.
- `date`, if present, must parse as `YYYY-MM-DD`. If absent or `null`, defaults to today's date in local time.
- `stores` must be a list of strings. Duplicates are kept and processed in order (producing duplicate rows).
- Unknown top-level keys produce a warning, not a failure.

### AWS credentials

The script uses boto3's standard credential resolution chain (`~/.aws/credentials`, env vars, IAM role, etc.). Credentials are not read from the YAML config or a `.env` file by this code.

## CSV output format

**Columns, in this exact order:**

```
store_id, open_time, close_time, open_remarks, close_remarks
```

**Cell values:**

| Field | On success | On video missing in S3 | On unreadable / OCR-failed video |
|---|---|---|---|
| `open_time` / `close_time` | `2026-04-26 09:30:12` (date from OCR, time from OCR — re-formatted to `YYYY-MM-DD HH:MM:SS`) | `failed` | `failed` |
| `open_remarks` / `close_remarks` | empty string | `absent` | `no-ocr` |

The two remark values used are exactly `absent` and `no-ocr`. S3 transient errors (after retries) and corrupt-video read errors fold into `absent`; the operational distinction is preserved in the log file, not the CSV.

**Example output:**

```csv
store_id,open_time,close_time,open_remarks,close_remarks
davaindia_CDLIOC0021,2026-04-26 09:30:12,2026-04-26 22:14:58,,
davaindia_CGJBAR0022,2026-04-26 09:45:03,failed,,no-ocr
davaindia_CGJSUR0600,failed,failed,absent,absent
```

**Behavior:**
- Row order matches the `stores:` list order.
- One row per store, even if both videos are missing or failed.
- The output file is **overwritten** on each run (not appended).
- UTF-8 encoding, default `csv.writer` quoting (only quote fields that contain commas, quotes, or newlines).

## Architecture

### Project layout

```
opening_closing_checker/
├── pyproject.toml           # uv-managed project metadata + dependencies
├── uv.lock                  # committed lockfile
├── .python-version          # committed Python version pin
├── .gitignore
├── README.md
├── config.example.yaml      # committed template
├── config.yaml              # git-ignored, user-edited
│
├── src/
│   ├── __init__.py
│   ├── main.py              # CLI entry point
│   ├── config.py            # load and validate YAML
│   ├── s3_client.py         # download videos from S3
│   ├── frames.py            # extract first / last frame
│   ├── ocr.py               # crop, threshold, Tesseract, parse
│   └── csv_writer.py        # write CSV
│
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-04-28-store-timing-ocr-design.md
│
├── temp/                    # downloaded videos (git-ignored)
├── output/                  # CSV files (git-ignored)
└── logs/                    # per-run log files (git-ignored)
```

### Module contracts

Each module exposes one or two public functions, no shared state.

| Module | Public API | Returns |
|---|---|---|
| `config.py` | `load(path: str) -> Config` | a `Config` dataclass with all fields validated and defaults filled |
| `s3_client.py` | `download(bucket, client_id, store_id, date, kind, dest_dir) -> Path \| None` | local path to downloaded file, or `None` if S3 key does not exist or transient error after retries |
| `frames.py` | `first(video_path) -> ndarray`, `last(video_path) -> ndarray` | OpenCV BGR image arrays; raise on unreadable video |
| `ocr.py` | `read_timestamp(frame: ndarray) -> str \| None` | `"YYYY-MM-DD HH:MM:SS"` string, or `None` if OCR could not produce a parseable timestamp |
| `csv_writer.py` | `write(rows: list[Row], path: str) -> None` | writes the CSV file (creating parent dir if needed) |

### Data flow (executed by `main.py`)

1. Parse CLI args (`--config <path>`, default `config.yaml`).
2. `config.load(path)` → `Config` object.
3. Resolve effective date and effective output path.
4. Create `temp/`, `output/`, `logs/` if missing. Open the run's log file.
5. For each `store_id` in `config.stores`, in order:
   - For each kind in `("first_10sec", "last_10sec")`:
     - `s3_client.download(...)` → local path or `None`.
     - If `None` → record `failed` + `absent` for that side.
     - Else → `frames.first(...)` or `frames.last(...)`. On read error → `failed` + `absent`.
     - Then → `ocr.read_timestamp(frame)`. On `None` → `failed` + `no-ocr`.
     - On success → record the timestamp string.
   - Append the assembled row to the in-memory list.
6. `csv_writer.write(rows, output_path)`.
7. If `delete_after_ocr`: remove only the video files downloaded by *this* run (tracked in-memory). Files left over from previous runs are not touched.
8. Log a one-line summary.

### OCR detail (`ocr.py`)

1. Crop the top-left region. The timestamp is in roughly the top 8% of the frame height by 25% of the frame width. Crop is `[0:int(h*0.08), 0:int(w*0.25)]`. Crop ratios are module-level constants so they're easy to tune.
2. Convert to grayscale.
3. Otsu binary threshold (`cv2.threshold` with `THRESH_BINARY + THRESH_OTSU`) to make the white digits sharp.
4. Run `pytesseract.image_to_string` with `--psm 7` (single line) and a character whitelist of digits, colons, dashes, and spaces.
5. Parse with regex `(\d{2})-(\d{2})-(\d{4}).*?(\d{2}:\d{2}:\d{2})`. Reorder the date parts (`MM-DD-YYYY` → `YYYY-MM-DD`) and join with the time as `YYYY-MM-DD HH:MM:SS`.
6. No regex match → return `None`.

### Frame extraction detail (`frames.py`)

`first(video_path)`: open with `cv2.VideoCapture`, read one frame.

`last(video_path)`: read `CAP_PROP_FRAME_COUNT`, set position to `frame_count - 1`, read. If that read fails (some codecs report wrong frame counts), fall back to looping `read()` until `False`, returning the last successfully read frame. Raise if no frame can be read at all.

## Error handling

The only conditions that abort the run:

- Config file missing or malformed YAML → abort before any S3 call.
- Required config field missing → abort with which field is missing.
- AWS credentials not configured → abort on first S3 call with boto3's error.
- Cannot create or write to the output CSV path → abort.

Everything else degrades into a row with `failed` + `absent` or `failed` + `no-ocr`:

| Situation | Cell | Remark | Continue? |
|---|---|---|---|
| S3 key does not exist (404 / NoSuchKey) | `failed` | `absent` | yes |
| S3 transient error after 3 retries with backoff | `failed` | `absent` | yes |
| Video file corrupt / OpenCV cannot read | `failed` | `absent` | yes |
| OCR returns no recognizable timestamp | `failed` | `no-ocr` | yes |

S3 transient retry behavior: rely on boto3's built-in retry config (default exponential backoff, ~3 attempts).

## Logging

- A `logging` setup with two handlers: stdout and a file at `logs/run_<YYYY-MM-DD_HHMMSS>.log`.
- Same content goes to both. File messages are prefixed with timestamps; stdout is formatted for readability.
- Per-store progress lines describe download status, OCR result, and any fallback taken.
- The log distinguishes `s3-not-found`, `s3-transient-error`, and `read-error` even though the CSV collapses them all to `absent`.

Example console output:

```
[1/3] davaindia_CDLIOC0021
  ↓ first_10sec.mp4 ... downloaded (4.2 MB)
  ✓ open_time: 2026-04-26 09:30:12
  ↓ last_10sec.mp4 ... downloaded (4.1 MB)
  ✓ close_time: 2026-04-26 22:14:58
[2/3] davaindia_CGJBAR0022
  ↓ first_10sec.mp4 ... downloaded
  ✓ open_time: 2026-04-26 09:45:03
  ↓ last_10sec.mp4 ... not found in S3
  ✗ close_time: failed (absent)
[3/3] davaindia_CGJSUR0600
  ↓ first_10sec.mp4 ... not found in S3
  ✗ open_time: failed (absent)
  ↓ last_10sec.mp4 ... not found in S3
  ✗ close_time: failed (absent)
Wrote 3 rows to output/store_timings_2026-04-26.csv
```

## Dependencies and setup

**Python:** `>=3.10`.

**`pyproject.toml` (managed by uv):**

```toml
[project]
name = "store-opening-closing-checker"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "boto3>=1.34",
    "opencv-python>=4.9",
    "pytesseract>=0.3.10",
    "PyYAML>=6.0",
]
```

`uv.lock` and `.python-version` are committed.

**System dependency** (not pip — installed via `apt`):

- `tesseract-ocr` — the actual OCR engine. `pytesseract` is just a Python wrapper.
- Install on Ubuntu / Debian: `sudo apt install tesseract-ocr`.

**`.gitignore`:**

```
__pycache__/
*.pyc
.venv/

config.yaml
temp/
output/
logs/
.env
```

**Setup steps (in README):**

```bash
sudo apt install tesseract-ocr        # one-time
uv sync                                # creates .venv, installs deps from lockfile
cp config.example.yaml config.yaml    # then edit
uv run python -m src.main --config config.yaml
```

To add a dependency later: `uv add <package>`.

## Defaults summary

| Field | Default if omitted |
|---|---|
| `date` | today's date in local time |
| `output_path` | `output/store_timings_<date>.csv` |
| `delete_after_ocr` | `false` |

## Testing approach (to be detailed in the implementation plan)

Unit tests should be cheap to write thanks to the module split:

- `ocr.read_timestamp` is the highest-value test target. Save a few representative top-left crop PNGs as fixtures and assert the parsed timestamp string. Include a fixture with no recognizable text → expect `None`.
- `config.load` tested with valid and invalid YAML strings.
- `csv_writer.write` tested by writing to a temp path and reading back.
- `s3_client.download` and `frames.*` are I/O-heavy and can be smoke-tested manually rather than unit-tested.

## Open items for the implementation plan

- Exact retry / timeout configuration to pass to boto3's S3 client.
- Whether to write a small `Makefile` or `justfile` for common commands (`run`, `lint`, `test`).
- Whether to add a `--dry-run` flag that lists which S3 keys would be fetched without downloading. (Out of scope for v1 unless requested.)
