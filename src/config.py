from dataclasses import dataclass
from datetime import date as date_cls, datetime
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Config:
    bucket: str
    client_id: str
    date: date_cls
    stores: list[str]
    output_path: str
    delete_after_ocr: bool
    sides: str  # "both" | "open" | "close"


_REQUIRED = ("bucket", "client_id", "stores")
_VALID_SIDES = ("both", "open", "close")


def load(path: str) -> Config:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with p.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh) or {}

    for field in _REQUIRED:
        if field not in raw or raw[field] in (None, "", []):
            raise ValueError(f"Config field '{field}' is required and must be non-empty")

    bucket = str(raw["bucket"])
    client_id = str(raw["client_id"])

    stores_raw = raw["stores"]
    if not isinstance(stores_raw, list) or not all(isinstance(s, str) for s in stores_raw):
        raise ValueError("Config field 'stores' must be a list of strings")
    stores = list(stores_raw)

    date_raw = raw.get("date")
    if date_raw in (None, ""):
        run_date = date_cls.today()
    elif isinstance(date_raw, date_cls):
        # PyYAML auto-parses ISO dates into datetime.date
        run_date = date_raw
    else:
        try:
            run_date = datetime.strptime(str(date_raw), "%Y-%m-%d").date()
        except ValueError as e:
            raise ValueError(f"Config field 'date' must be YYYY-MM-DD: {date_raw!r}") from e

    output_path = str(raw.get("output_path") or f"output/store_timings_{run_date.isoformat()}.csv")
    delete_after_ocr = bool(raw.get("delete_after_ocr", False))

    sides = str(raw.get("sides") or "both").lower()
    if sides not in _VALID_SIDES:
        raise ValueError(
            f"Config field 'sides' must be one of {_VALID_SIDES}, got {sides!r}"
        )

    return Config(
        bucket=bucket,
        client_id=client_id,
        date=run_date,
        stores=stores,
        output_path=output_path,
        delete_after_ocr=delete_after_ocr,
        sides=sides,
    )
