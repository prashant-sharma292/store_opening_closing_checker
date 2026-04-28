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
    sides: str  # "both" | "open" | "close"


_REQUIRED = ("bucket", "client_id")
_VALID_SIDES = ("both", "open", "close")


def _load_stores_file(path: str) -> list[str]:
    """Read store IDs from a plain text file, one per line.

    Blank lines and lines starting with '#' (after stripping) are skipped.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"stores_file not found: {path}")
    stores: list[str] = []
    with p.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            stores.append(stripped)
    return stores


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

    stores_raw = raw.get("stores")
    stores_file = raw.get("stores_file")
    if stores_raw and stores_file:
        raise ValueError(
            "Set either 'stores' (inline list) or 'stores_file' (path), not both"
        )
    if stores_file:
        stores = _load_stores_file(str(stores_file))
    elif stores_raw:
        if not isinstance(stores_raw, list) or not all(isinstance(s, str) for s in stores_raw):
            raise ValueError("Config field 'stores' must be a list of strings")
        stores = list(stores_raw)
    else:
        raise ValueError("Config requires either 'stores' (list) or 'stores_file' (path)")
    if not stores:
        raise ValueError("Resolved store list is empty — nothing to download")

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
        sides=sides,
    )
