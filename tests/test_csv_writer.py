from pathlib import Path

from src.csv_writer import Row, write, FAILED, ABSENT, NO_OCR


def test_writes_header_and_rows(tmp_path: Path) -> None:
    out = tmp_path / "out.csv"
    rows = [
        Row(
            store_id="davaindia_CDLIOC0021",
            open_time="2026-04-26 09:30:12",
            close_time="2026-04-26 22:14:58",
            open_remarks="",
            close_remarks="",
        ),
    ]
    write(rows, str(out))

    text = out.read_text(encoding="utf-8")
    lines = text.strip().splitlines()
    assert lines[0] == "store_id,open_time,close_time,open_remarks,close_remarks"
    assert lines[1] == "davaindia_CDLIOC0021,2026-04-26 09:30:12,2026-04-26 22:14:58,,"


def test_writes_failed_row_with_remarks(tmp_path: Path) -> None:
    out = tmp_path / "out.csv"
    rows = [
        Row(
            store_id="davaindia_CGJBAR0022",
            open_time="2026-04-26 09:45:03",
            close_time=FAILED,
            open_remarks="",
            close_remarks=NO_OCR,
        ),
        Row(
            store_id="davaindia_CGJSUR0600",
            open_time=FAILED,
            close_time=FAILED,
            open_remarks=ABSENT,
            close_remarks=ABSENT,
        ),
    ]
    write(rows, str(out))

    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert lines[1] == "davaindia_CGJBAR0022,2026-04-26 09:45:03,failed,,no-ocr"
    assert lines[2] == "davaindia_CGJSUR0600,failed,failed,absent,absent"


def test_overwrites_existing_file(tmp_path: Path) -> None:
    out = tmp_path / "out.csv"
    out.write_text("stale,data,that,should,vanish\n", encoding="utf-8")

    write([], str(out))

    text = out.read_text(encoding="utf-8")
    # Header only
    assert text.strip() == "store_id,open_time,close_time,open_remarks,close_remarks"


def test_creates_parent_directory(tmp_path: Path) -> None:
    out = tmp_path / "nested" / "deep" / "out.csv"
    write([], str(out))
    assert out.exists()
