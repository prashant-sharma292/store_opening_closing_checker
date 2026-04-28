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
sides: open
""")
    cfg = load(path)

    assert cfg.bucket == "proactai-videostorage"
    assert cfg.client_id == "davaindia"
    assert cfg.date == date_cls(2026, 4, 26)
    assert cfg.stores == ["davaindia_CDLIOC0021", "davaindia_CGJBAR0022"]
    assert cfg.sides == "open"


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


def test_stores_file_loads_one_per_line(tmp_path: Path) -> None:
    stores_path = tmp_path / "stores.txt"
    stores_path.write_text("a\nb\nc\n", encoding="utf-8")
    path = _write_yaml(tmp_path, f"""
bucket: b
client_id: c
stores_file: {stores_path}
""")
    cfg = load(path)
    assert cfg.stores == ["a", "b", "c"]


def test_stores_file_ignores_blank_lines_and_comments(tmp_path: Path) -> None:
    stores_path = tmp_path / "stores.txt"
    stores_path.write_text(
        "# header comment\n"
        "alpha\n"
        "\n"
        "  # indented comment\n"
        "beta\n"
        "  gamma  \n",
        encoding="utf-8",
    )
    path = _write_yaml(tmp_path, f"""
bucket: b
client_id: c
stores_file: {stores_path}
""")
    cfg = load(path)
    assert cfg.stores == ["alpha", "beta", "gamma"]


def test_stores_file_missing_raises(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, f"""
bucket: b
client_id: c
stores_file: {tmp_path}/nope.txt
""")
    with pytest.raises(FileNotFoundError, match="stores_file"):
        load(path)


def test_both_stores_and_stores_file_raises(tmp_path: Path) -> None:
    stores_path = tmp_path / "stores.txt"
    stores_path.write_text("x\n", encoding="utf-8")
    path = _write_yaml(tmp_path, f"""
bucket: b
client_id: c
stores:
  - inline
stores_file: {stores_path}
""")
    with pytest.raises(ValueError, match="not both"):
        load(path)


def test_neither_stores_nor_stores_file_raises(tmp_path: Path) -> None:
    path = _write_yaml(tmp_path, """
bucket: b
client_id: c
""")
    with pytest.raises(ValueError, match="stores"):
        load(path)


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
