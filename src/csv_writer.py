import csv
from dataclasses import dataclass
from pathlib import Path

FAILED = "failed"
ABSENT = "absent"
NO_OCR = "no-ocr"
NOT_CHECKED = "not-checked"


@dataclass
class Row:
    store_id: str
    open_time: str
    close_time: str
    open_remarks: str
    close_remarks: str


_HEADER = ["store_id", "open_time", "close_time", "open_remarks", "close_remarks"]


def write(rows: list[Row], path: str) -> None:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(_HEADER)
        for row in rows:
            writer.writerow([
                row.store_id,
                row.open_time,
                row.close_time,
                row.open_remarks,
                row.close_remarks,
            ])
