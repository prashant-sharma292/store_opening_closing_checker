import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from src import config as config_mod
from src import s3_client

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


def _download_one(
    cfg: config_mod.Config,
    store_id: str,
    kind: s3_client.VideoKind,
    index: int,
    index_width: int,
) -> None:
    log = logging.getLogger("main")
    log.info("  ↓ %s.mp4", kind)
    result = s3_client.download(
        cfg.bucket, cfg.client_id, store_id, cfg.date, kind, TEMP_DIR,
        index=index, index_width=index_width,
    )
    if result is None:
        log.info("    not found in S3 (or s3 error)")
        return
    local, was_cached = result
    log.info("    %s → %s", "cached" if was_cached else "downloaded", local.name)


def run(cfg: config_mod.Config) -> int:
    log = logging.getLogger("main")
    do_open = cfg.sides in ("both", "open")
    do_close = cfg.sides in ("both", "close")

    n = len(cfg.stores)
    index_width = max(2, len(str(n)))

    log.info(
        "Downloading %s for %s — %d stores, sides=%s",
        ", ".join([s for s, on in [("first_10sec", do_open), ("last_10sec", do_close)] if on]),
        cfg.date.isoformat(),
        n,
        cfg.sides,
    )

    for i, store_id in enumerate(cfg.stores, start=1):
        log.info("[%d/%d] %s", i, n, store_id)
        if do_open:
            _download_one(cfg, store_id, "first_10sec", i, index_width)
        if do_close:
            _download_one(cfg, store_id, "last_10sec", i, index_width)

    log.info("Done. Files in %s/", TEMP_DIR)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download store opening/closing video clips from S3 for manual review.",
    )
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

    return run(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
