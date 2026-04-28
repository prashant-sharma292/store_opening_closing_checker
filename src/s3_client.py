import logging
from datetime import date
from pathlib import Path
from typing import Literal

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

VideoKind = Literal["first_10sec", "last_10sec"]


def build_s3_key(client_id: str, store_id: str, run_date: date, kind: VideoKind) -> str:
    return (
        f"{client_id}/recordings/store_timing_clips/"
        f"{store_id}/{run_date.isoformat()}_{kind}.mp4"
    )


def _make_client():
    cfg = BotoConfig(retries={"max_attempts": 3, "mode": "standard"})
    return boto3.client("s3", config=cfg)


def _suffix(store_id: str, run_date: date, kind: VideoKind) -> str:
    """The store/date/kind tail that uniquely identifies a cached video,
    independent of the index prefix."""
    return f"{store_id}__{run_date.isoformat()}_{kind}.mp4"


def download(
    bucket: str,
    client_id: str,
    store_id: str,
    run_date: date,
    kind: VideoKind,
    dest_dir: Path,
    index: int,
    index_width: int = 2,
) -> tuple[Path, bool] | None:
    """Download an expected video from S3, or reuse a cached copy if present.

    Files are saved as ``<NN>_<store_id>__<date>_<kind>.mp4`` so they sort
    in the order the stores appear in the config. If a previously-cached file
    for the same (store, date, kind) exists under a different index prefix,
    it gets renamed to the current index — that way a config reorder does
    not trigger a re-download.

    Returns ``(local_path, was_cached)`` on success, or ``None`` if the key
    does not exist in S3 or a transient error persists after boto3's retries.
    """
    key = build_s3_key(client_id, store_id, run_date, kind)
    dest_dir.mkdir(parents=True, exist_ok=True)

    suffix = _suffix(store_id, run_date, kind)
    expected = dest_dir / f"{index:0{index_width}d}_{suffix}"

    # Look for any cached file matching this (store, date, kind), regardless
    # of index prefix. If found at a different path, rename it to `expected`
    # so the on-disk order matches the current config.
    for cached in dest_dir.iterdir():
        if not cached.is_file():
            continue
        if not cached.name.endswith(suffix):
            continue
        if cached.stat().st_size <= 0:
            continue
        if cached != expected:
            cached.rename(expected)
        return expected, True

    client = _make_client()
    try:
        client.download_file(bucket, key, str(expected))
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code", "")
        if code in ("404", "NoSuchKey"):
            logger.info("s3-not-found: s3://%s/%s", bucket, key)
            return None
        logger.warning("s3-error: s3://%s/%s code=%s", bucket, key, code)
        return None
    except Exception as e:  # network errors, etc.
        logger.warning("s3-transient-error: s3://%s/%s err=%r", bucket, key, e)
        return None

    return expected, False
