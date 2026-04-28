# Usage Guide

Practical recipes for the day-to-day use of this tool. For a quick overview, see [`README.md`](../README.md).

---

## Concepts in 30 seconds

The tool reads a YAML config and downloads two kinds of clip per store from S3:
- `<date>_first_10sec.mp4` — the first 10 seconds of footage on that day (when the store opens).
- `<date>_last_10sec.mp4` — the last 10 seconds of footage on that day (when the store closes).

Files land in `temp/` with a numeric prefix matching the order of the store in the config, so file managers and `ls` show them in the order you care about.

You then **review the videos by hand** to read the burned-in timestamp at the top-left of each frame.

---

## First-time setup

```bash
# 1. Install deps into a managed venv
uv sync

# 2. Set up your config and store list
cp config.example.yaml config.yaml
# Edit config.yaml — set bucket, client_id, date, sides
# Then either:
#   - put store IDs inline under `stores:` in config.yaml, OR
#   - paste them one-per-line into stores.txt and reference it via `stores_file: stores.txt`

# 3. Confirm AWS credentials work
aws sts get-caller-identity
```

`config.yaml` and `stores.txt` are git-ignored — they hold client-specific data.

---

## Daily run

```bash
uv run python -m src.main --config config.yaml
```

What happens:
1. The script reads `config.yaml`.
2. For each store (in config order), it downloads the requested side(s) from S3 to `temp/`.
3. If the file is already cached at any path matching `*<store>__<date>_<kind>.mp4`, it's reused — no re-download.
4. A timestamped log of the run is written to `logs/run_<YYYY-MM-DD_HHMMSS>.log` in addition to stdout.

Then open `temp/` in your file manager (or `ls temp/` in a terminal) — files appear in config order. Review the videos to read the timestamps.

---

## Workflows

### Run for today, review opens, then re-run later for closes

Today is 2026-04-28. Stores have opened in the morning but haven't closed yet.

```yaml
# config.yaml
date: 2026-04-28
sides: open
```

```bash
uv run python -m src.main --config config.yaml
```

Reviews 51 open clips. Later, after stores have closed:

```yaml
sides: close
```

```bash
uv run python -m src.main --config config.yaml
```

The earlier `first_10sec` files stay cached; only `last_10sec` files are downloaded.

### Run for a past date

```yaml
date: 2026-04-26
sides: both
```

Downloads both sides for that date in one run.

### Add or remove stores

If you're using `stores_file: stores.txt`:

```bash
# Open stores.txt in any editor, paste your new list, save.
# Blank lines and lines starting with # are ignored.
$EDITOR stores.txt
uv run python -m src.main --config config.yaml
```

Existing cached files for stores that survive the edit get **renamed** to their new index — they aren't re-downloaded. Files for stores you removed stay in `temp/` until you delete them manually (they don't sort with the indexed files because they keep their old prefix; safe to `rm temp/<old_index>_<old_store>__*.mp4`).

If you're using inline `stores:` in `config.yaml`, just edit the YAML list directly. Same rename-not-redownload behavior.

### Process a different client / bucket

```yaml
bucket: someothervideostorage
client_id: other_client
stores_file: stores_other_client.txt
```

You can keep multiple config files (e.g. `config-davaindia.yaml`, `config-other.yaml`) and run with `--config` pointing at whichever you want.

---

## Output layout

After a successful run with `sides: open` and 51 stores, `temp/` contains:

```
01_<store_id_1>__<date>_first_10sec.mp4
02_<store_id_2>__<date>_first_10sec.mp4
...
51_<store_id_51>__<date>_first_10sec.mp4
```

With `sides: both` you'd see two files per store. With `sides: close`, only `last_10sec.mp4` files.

The 2-digit prefix is automatic — it widens to 3 digits if you have more than 99 stores.

---

## Reading the log

Console output looks like:
```
Downloading first_10sec for 2026-04-28 — 51 stores, sides=open
[1/51] davaindia_CDLIOC0021
  ↓ first_10sec.mp4
    cached → 01_davaindia_CDLIOC0021__2026-04-28_first_10sec.mp4
[2/51] davaindia_CGJBAR0022
  ↓ first_10sec.mp4
    downloaded → 02_davaindia_CGJBAR0022__2026-04-28_first_10sec.mp4
...
```

- `cached → <name>` — the file was already in `temp/`; no S3 round trip.
- `downloaded → <name>` — fetched fresh from S3.
- `not found in S3 (or s3 error)` — either the key doesn't exist (e.g. running for today and `last_10sec` doesn't exist yet) or there was a transient error.

The same content is written to `logs/run_<timestamp>.log` with stricter formatting (timestamps and log levels) for archival.

---

## Configuration reference

| Field | Required? | Default | Notes |
|---|---|---|---|
| `bucket` | yes | — | Top-level S3 bucket name |
| `client_id` | yes | — | First path segment under the bucket |
| `date` | no | today (local) | `YYYY-MM-DD`. Set to a past date for backfill |
| `stores` | one of these | — | Inline list of store-folder names |
| `stores_file` | one of these | — | Path to a text file with one store per line. Supports `#` comments and blank lines |
| `sides` | no | `both` | `both` / `open` / `close` |

The script refuses to start if both `stores` and `stores_file` are set.

---

## Troubleshooting

**`Config error: Config file not found: config.yaml`**
You're running from a directory that doesn't contain `config.yaml`. Either `cd` into the project root or pass `--config /full/path/to/config.yaml`.

**`Config error: stores_file not found: stores.txt`**
The path in `stores_file:` is wrong, or `stores.txt` was deleted. Recreate it.

**`Config error: 'stores_file' must be one of (...) `**
You set both `stores:` and `stores_file:` in the same config. Pick one.

**`s3-not-found: s3://...` for many stores**
Check that the date in config exists in S3. `aws s3 ls s3://<bucket>/<client_id>/recordings/store_timing_clips/<store>/ | grep <date>` to verify.

**Files keep re-downloading every run**
Cache uses a `<store>__<date>_<kind>.mp4` suffix match. If your store names contain unusual characters, the suffix match might be fooled. Run with verbose logging on and inspect `temp/`.

**AWS auth errors**
`aws sts get-caller-identity` to confirm credentials work; this script uses boto3's standard credential chain.

---

## Cleaning up

The `temp/` directory accumulates videos over time. Per-run cleanup options:

- `rm temp/*` — wipe all cached clips before next run.
- `rm temp/*_<date>_*.mp4` — remove only one date's clips (e.g. when you're done reviewing them).
- `rm temp/<old_index>_<removed_store>__*.mp4` — clean up an orphan from a removed store.

`logs/` similarly grows by one file per run. Delete old ones at your discretion (they're small).
