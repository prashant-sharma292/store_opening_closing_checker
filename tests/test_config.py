from datetime import date as date_cls
from pathlib import Path

import pytest

from src.config import Config, load


def _write_yaml(tmp_path: Path, body: str) -> str:
    p = tmp_path / "config.yaml"
    p.write_text(body, encoding="utf-8")
    return str(p)


def test_loads_full_config(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: proactai-videostorage
client_id: davaindia
date: 2026-04-26
stores:
  - davaindia_CDLIOC0021
  - davaindia_CGJBAR0022
output_path: output/run.csv
delete_after_ocr: true
""")
    cfg = load(path)

    assert cfg.bucket == "proactai-videostorage"
    assert cfg.client_id == "davaindia"
    assert cfg.date == date_cls(2026, 4, 26)
    assert cfg.stores == ["davaindia_CDLIOC0021", "davaindia_CGJBAR0022"]
    assert cfg.output_path == "output/run.csv"
    assert cfg.delete_after_ocr is True


def test_date_defaults_to_today_when_missing(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
stores:
  - s1
""")
    cfg = load(path)
    assert cfg.date == date_cls.today()


def test_date_defaults_to_today_when_null(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
date: null
stores:
  - s1
""")
    cfg = load(path)
    assert cfg.date == date_cls.today()


def test_output_path_defaults_to_dated_name(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
date: 2026-04-26
stores:
  - s1
""")
    cfg = load(path)
    assert cfg.output_path == "output/store_timings_2026-04-26.csv"


def test_delete_after_ocr_defaults_to_false(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
stores:
  - s1
""")
    cfg = load(path)
    assert cfg.delete_after_ocr is False


def test_missing_required_field_raises(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
client_id: c
stores:
  - s1
""")
    with pytest.raises(ValueError, match="bucket"):
        load(path)


def test_empty_stores_list_raises(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
stores: []
""")
    with pytest.raises(ValueError, match="stores"):
        load(path)


def test_invalid_date_format_raises(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
date: 26-04-2026
stores:
  - s1
""")
    with pytest.raises(ValueError, match="date"):
        load(path)


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load(str(tmp_path / "nope.yaml"))


def test_sides_defaults_to_both(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
stores:
  - s1
""")
    cfg = load(path)
    assert cfg.sides == "both"


def test_sides_open(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
stores:
  - s1
sides: open
""")
    cfg = load(path)
    assert cfg.sides == "open"


def test_sides_invalid_value_raises(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
stores:
  - s1
sides: morning
""")
    with pytest.raises(ValueError, match="sides"):
        load(path)
