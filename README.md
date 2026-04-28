# Store Opening/Closing Clip Downloader

Downloads `<date>_first_10sec.mp4` and/or `<date>_last_10sec.mp4` clips from S3 for each configured store, in the order they appear in the config, so they can be reviewed manually.

> **Note:** an earlier version of this tool also OCR'd the burned-in timestamp and wrote a CSV. That logic was removed because OCR accuracy on real surveillance frames was unreliable. See `docs/research/timestamp-ocr-research.md` for what was tried and what would be needed to bring it back.

## Prerequisites

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/) (install: `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- AWS credentials configured (e.g. via `aws configure` or env vars). The script uses boto3's default credential resolution chain.

## Setup

```bash
uv sync
cp config.example.yaml config.yaml
# Edit config.yaml: client_id, optional date, sides
# Either list stores inline in config.yaml under `stores:`,
# OR paste them one-per-line into stores.txt and reference it via `stores_file: stores.txt`.
```

## Run

```bash
uv run python -m src.main --config config.yaml
```

## What it does

For each store in `config.yaml`, downloads the requested side(s):
- `sides: both` — `first_10sec.mp4` and `last_10sec.mp4`
- `sides: open` — `first_10sec.mp4` only
- `sides: close` — `last_10sec.mp4` only

Files land in `temp/` named `<NN>_<store_id>__<date>_<kind>.mp4`, where `NN` is a 2-digit index matching the store's position in the config. Files therefore sort in config order in any file manager / `ls`.

If a clip is already cached in `temp/`, the script reuses it and skips the S3 download. If you reorder stores in `config.yaml` and re-run, cached files are renamed to the new index — no re-download.

A timestamped log of the run is written to `logs/run_<YYYY-MM-DD_HHMMSS>.log`.

## Tests

```bash
uv run pytest -v
```

## Project layout

```
src/
  main.py        CLI entry point + logging
  config.py      YAML config loader
  s3_client.py   S3 download with cache + index-aware filenames
tests/           unit tests
docs/            spec, plan, and OCR research notes
```

## Troubleshooting

- **AWS auth errors** — run `aws sts get-caller-identity` to confirm credentials work; the script uses the same chain.
- **Files keep re-downloading** — check that the date in the filename suffix matches the config date. Cache key is `<store_id>__<date>_<kind>.mp4`, regardless of index prefix.
