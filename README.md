# Store Opening/Closing Time Checker

OCRs the timestamp burned into the top-left corner of `<date>_first_10sec.mp4` and `<date>_last_10sec.mp4` clips stored in S3, then writes the open/close times for each store to a CSV.

## Prerequisites

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/) (install: `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Tesseract OCR engine: `sudo apt install tesseract-ocr`
- AWS credentials configured (e.g., via `aws configure` or env vars). The script uses boto3's default credential resolution chain.

## Setup

```bash
uv sync
cp config.example.yaml config.yaml
# Edit config.yaml — set client_id, stores, optional date, etc.
```

## Run

```bash
uv run python -m src.main --config config.yaml
```

The CSV is written to `output/store_timings_<date>.csv` by default (or whatever `output_path` is set to in the config).

## Output

CSV columns:

| column | meaning |
|---|---|
| `store_id` | folder name in S3, exactly as listed in config |
| `open_time` | OCR'd timestamp of `first_10sec.mp4` first frame, formatted `YYYY-MM-DD HH:MM:SS`, or `failed` |
| `close_time` | OCR'd timestamp of `last_10sec.mp4` last frame, or `failed` |
| `open_remarks` / `close_remarks` | empty on success, `absent` if the video is missing/unreadable, `no-ocr` if the timestamp could not be parsed |

## Tests

```bash
uv run pytest -v
```

## Project layout

```
src/
  main.py          CLI entry point
  config.py        YAML config loading
  s3_client.py     S3 download + key construction
  frames.py        first/last frame extraction
  ocr.py           crop, threshold, Tesseract, regex parse
  csv_writer.py    Row dataclass + CSV writer
tests/             unit tests
docs/superpowers/  spec and plan
```

## Troubleshooting

- **`pytesseract.pytesseract.TesseractNotFoundError`** — install the system package: `sudo apt install tesseract-ocr`.
- **`ImportError: libGL.so.1`** — install: `sudo apt install libgl1`.
- **All `open_time`/`close_time` are `failed` with `no-ocr`** — open one of the temp/*.mp4 files and check if the timestamp is actually visible top-left. If the camera changed format, adjust `CROP_HEIGHT_FRAC` / `CROP_WIDTH_FRAC` in `src/ocr.py`.
- **AWS auth errors** — run `aws sts get-caller-identity` to confirm credentials work; the script uses the same chain.
