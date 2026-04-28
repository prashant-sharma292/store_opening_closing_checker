import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from src import config as config_mod
from src import csv_writer, frames, ocr, s3_client
from src.csv_writer import ABSENT, FAILED, NO_OCR, NOT_CHECKED, Row

TEMP_DIR = Path("temp")
LOGS_DIR = Path("logs")


def _setup_logging() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    log_path = LOGS_DIR / f"run_{ts}.log"

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()

    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(fh)

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(logging.Formatter("%(message)s"))
    root.addHandler(sh)


def _process_side(
    cfg: config_mod.Config,
    store_id: str,
    kind: s3_client.VideoKind,
    downloaded: list[Path],
) -> tuple[str, str]:
    """Returns (time_value, remark) for one side (first_10sec or last_10sec)."""
    log = logging.getLogger("main")
    log.info("  ↓ %s.mp4 ...", kind)

    result = s3_client.download(
        cfg.bucket, cfg.client_id, store_id, cfg.date, kind, TEMP_DIR
    )
    if result is None:
        log.info("    not found in S3 (or s3 error)")
        return FAILED, ABSENT
    local, was_cached = result

    downloaded.append(local)
    log.info("    %s → %s", "cached" if was_cached else "downloaded", local.name)

    sample_kind = "first" if kind == "first_10sec" else "last"
    attempts = 0
    try:
        for frame in frames.sample(local, kind=sample_kind, n=10):
            attempts += 1
            timestamp = ocr.read_timestamp(frame)
            if timestamp is not None:
                log.info("    ✓ %s (frame attempt %d)", timestamp, attempts)
                return timestamp, ""
    except frames.FrameReadError as e:
        log.warning("    read-error: %s", e)
        return FAILED, ABSENT

    log.info("    ✗ OCR could not read timestamp (tried %d frames)", attempts)
    return FAILED, NO_OCR


def run(cfg: config_mod.Config) -> int:
    log = logging.getLogger("main")
    rows: list[Row] = []
    downloaded: list[Path] = []

    do_open = cfg.sides in ("both", "open")
    do_close = cfg.sides in ("both", "close")

    for i, store_id in enumerate(cfg.stores, start=1):
        log.info("[%d/%d] %s", i, len(cfg.stores), store_id)
        if do_open:
            open_time, open_remark = _process_side(cfg, store_id, "first_10sec", downloaded)
        else:
            open_time, open_remark = "", NOT_CHECKED
        if do_close:
            close_time, close_remark = _process_side(cfg, store_id, "last_10sec", downloaded)
        else:
            close_time, close_remark = "", NOT_CHECKED
        rows.append(Row(
            store_id=store_id,
            open_time=open_time,
            close_time=close_time,
            open_remarks=open_remark,
            close_remarks=close_remark,
        ))

    csv_writer.write(rows, cfg.output_path)
    log.info("Wrote %d rows to %s", len(rows), cfg.output_path)

    if cfg.delete_after_ocr:
        for f in downloaded:
            try:
                f.unlink()
            except OSError as e:
                log.warning("Could not delete %s: %s", f, e)
        log.info("Cleaned up %d downloaded files", len(downloaded))

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OCR store opening/closing timestamps from S3 videos.")
    parser.add_argument("--config", default="config.yaml", help="Path to YAML config (default: config.yaml)")
    args = parser.parse_args(argv)

    try:
        _setup_logging()
    except OSError as e:
        print(f"Could not initialise logging: {e}", file=sys.stderr)
        return 2
    log = logging.getLogger("main")

    try:
        cfg = config_mod.load(args.config)
    except (FileNotFoundError, ValueError) as e:
        log.error("Config error: %s", e)
        return 2

    log.info("Loaded config: %d stores for %s", len(cfg.stores), cfg.date.isoformat())
    return run(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
