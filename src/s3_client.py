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


def download(
    bucket: str,
    client_id: str,
    store_id: str,
    run_date: date,
    kind: VideoKind,
    dest_dir: Path,
) -> Path | None:
    """Download an expected video from S3.

    Returns the local path on success, or None if the key does not exist or
    a transient error persists after boto3's retries.
    """
    key = build_s3_key(client_id, store_id, run_date, kind)
    dest_dir.mkdir(parents=True, exist_ok=True)
    local = dest_dir / f"{store_id}__{run_date.isoformat()}_{kind}.mp4"

    client = _make_client()
    try:
        client.download_file(bucket, key, str(local))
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

    return local
