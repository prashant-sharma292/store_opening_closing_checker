from src.ocr import parse_timestamp_string


def test_parses_clean_timestamp() -> None:
    raw = "04-26-2026 Sun 09:30:12"
    assert parse_timestamp_string(raw) == "2026-04-26 09:30:12"


def test_parses_with_extra_whitespace_and_noise() -> None:
    raw = "  04-26-2026   Sun  09:30:12 \n"
    assert parse_timestamp_string(raw) == "2026-04-26 09:30:12"


def test_parses_when_day_of_week_missing() -> None:
    raw = "04-26-2026 09:30:12"
    assert parse_timestamp_string(raw) == "2026-04-26 09:30:12"


def test_returns_none_for_garbage() -> None:
    assert parse_timestamp_string("@@@ no digits here @@@") is None


def test_returns_none_for_empty_string() -> None:
    assert parse_timestamp_string("") is None


def test_returns_none_when_only_date_no_time() -> None:
    assert parse_timestamp_string("04-26-2026 Sun") is None


def test_returns_none_when_only_time_no_date() -> None:
    assert parse_timestamp_string("09:30:12") is None
