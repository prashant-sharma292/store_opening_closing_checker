from datetime import date

from src.s3_client import build_s3_key


def test_build_first_10sec_key() -> None:
    key = build_s3_key(
        client_id="davaindia",
        store_id="davaindia_CDLIOC0021",
        run_date=date(2026, 4, 26),
        kind="first_10sec",
    )
    assert key == "davaindia/recordings/store_timing_clips/davaindia_CDLIOC0021/2026-04-26_first_10sec.mp4"


def test_build_last_10sec_key() -> None:
    key = build_s3_key(
        client_id="davaindia",
        store_id="davaindia_CGJBAR0022",
        run_date=date(2026, 4, 26),
        kind="last_10sec",
    )
    assert key == "davaindia/recordings/store_timing_clips/davaindia_CGJBAR0022/2026-04-26_last_10sec.mp4"
