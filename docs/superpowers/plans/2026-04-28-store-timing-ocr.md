# Store Opening/Closing Time OCR — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python CLI script that downloads daily store-opening/closing surveillance clips from S3, OCRs the burned-in timestamp, and writes the results to CSV.

**Architecture:** Single CLI entry point (`src/main.py`) orchestrates small single-purpose modules (`config`, `s3_client`, `frames`, `ocr`, `csv_writer`). Each module is independently testable. Failures degrade into per-row CSV remarks instead of crashing.

**Tech Stack:** Python 3.10+, `uv` (env + deps), `boto3` (S3), `opencv-python` (video frames), `pytesseract` + system `tesseract-ocr` (OCR), `PyYAML` (config), `pytest` (tests).

**Spec:** `docs/superpowers/specs/2026-04-28-store-timing-ocr-design.md`

---

## Conventions used in this plan

- All commands run from the repo root: `/home/prashants/workspace/opening_closing_checker`.
- All Python commands run via `uv run` so the managed venv is used automatically.
- Commit steps assume the user's CLAUDE.md rule: ask for confirmation before each commit. The commit command is given so the engineer knows what to propose.
- No `Co-Authored-By` trailer.
- Conventional Commits format: `<type>(<scope>): <description>`.

---

## Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `.gitignore`
- Create: `config.example.yaml`
- Create: `src/__init__.py`
- Create: `tests/__init__.py`
- Create empty dirs: `temp/`, `output/`, `logs/` (each with a `.gitkeep`-equivalent — but since the dirs themselves are git-ignored, just let them be created at runtime; do **not** check in placeholders)

- [ ] **Step 1.1: Initialize the project with `uv`**

Run:
```bash
uv init --name store-opening-closing-checker --python 3.10
```

Expected: creates `pyproject.toml`, `.python-version`, `README.md`, `main.py` (we'll delete `main.py` later — the real entry point lives in `src/`).

- [ ] **Step 1.2: Remove the auto-generated stub**

Delete the auto-generated `main.py` and `hello.py` (whichever uv creates) from the repo root. We will create the real `src/main.py` in Task 8.

```bash
rm -f main.py hello.py
```

- [ ] **Step 1.3: Add runtime dependencies**

Run:
```bash
uv add boto3 opencv-python pytesseract PyYAML
```

Expected: each line ends with "Installed N packages". `uv.lock` is created/updated.

- [ ] **Step 1.4: Add development dependencies**

Run:
```bash
uv add --dev pytest pillow
```

Pillow is used to generate a synthetic image for the OCR pipeline test in Task 5.

- [ ] **Step 1.5: Configure pytest**

Append to `pyproject.toml`:
```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

This lets tests do `from src.config import load`.

- [ ] **Step 1.6: Create `.gitignore`**

Write to `.gitignore`:
```
__pycache__/
*.pyc
.venv/

# Project-specific
config.yaml
temp/
output/
logs/
.env
```

- [ ] **Step 1.7: Create `config.example.yaml`**

Write to `config.example.yaml`:
```yaml
# AWS / S3
bucket: proactai-videostorage
client_id: davaindia

# Date to process. Optional. Format: YYYY-MM-DD.
# If omitted or null, today's date is used.
date: 2026-04-26

# Stores to process, in this order. Folder names exactly as in S3.
stores:
  - davaindia_CDLIOC0021
  - davaindia_CGJBAR0022

# CSV output path. Optional. Default: output/store_timings_<date>.csv
output_path: output/store_timings.csv

# Delete downloaded videos from temp/ after OCR? Default: false.
delete_after_ocr: false
```

- [ ] **Step 1.8: Create source / test package directories**

```bash
mkdir -p src tests
touch src/__init__.py tests/__init__.py
```

- [ ] **Step 1.9: Verify the venv works**

Run:
```bash
uv run python -c "import boto3, cv2, pytesseract, yaml, PIL; print('OK')"
```

Expected: prints `OK`. If `import cv2` fails with a missing libGL, install: `sudo apt install libgl1`. If `pytesseract` import succeeds but later fails to find Tesseract, install: `sudo apt install tesseract-ocr`.

- [ ] **Step 1.10: Verify pytest runs (with no tests yet)**

Run:
```bash
uv run pytest
```

Expected: "no tests ran" — this confirms pytest is wired up.

- [ ] **Step 1.11: Commit**

Propose:
```bash
git add pyproject.toml uv.lock .python-version .gitignore config.example.yaml src/__init__.py tests/__init__.py
git commit -m "chore: scaffold project with uv and core deps"
```

---

## Task 2: CSV writer (TDD)

**Files:**
- Create: `src/csv_writer.py`
- Create: `tests/test_csv_writer.py`

The CSV writer is the simplest module — pure function over a list of dataclasses. We do it first so later tasks have a concrete `Row` type to produce.

- [ ] **Step 2.1: Write the failing tests**

Write to `tests/test_csv_writer.py`:
```python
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
```

- [ ] **Step 2.2: Run tests, verify they fail**

Run:
```bash
uv run pytest tests/test_csv_writer.py -v
```

Expected: `ImportError` / `ModuleNotFoundError` for `src.csv_writer`. All four tests error.

- [ ] **Step 2.3: Implement the module**

Write to `src/csv_writer.py`:
```python
import csv
from dataclasses import dataclass
from pathlib import Path

FAILED = "failed"
ABSENT = "absent"
NO_OCR = "no-ocr"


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
```

- [ ] **Step 2.4: Run tests, verify they pass**

Run:
```bash
uv run pytest tests/test_csv_writer.py -v
```

Expected: 4 passed.

- [ ] **Step 2.5: Commit**

Propose:
```bash
git add src/csv_writer.py tests/test_csv_writer.py
git commit -m "feat(csv): add Row dataclass and CSV writer"
```

---

## Task 3: Config loader (TDD)

**Files:**
- Create: `src/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 3.1: Write the failing tests**

Write to `tests/test_config.py`:
```python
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
```

- [ ] **Step 3.2: Run tests, verify they fail**

Run:
```bash
uv run pytest tests/test_config.py -v
```

Expected: import error (`src.config` does not exist).

- [ ] **Step 3.3: Implement the module**

Write to `src/config.py`:
```python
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


_REQUIRED = ("bucket", "client_id", "stores")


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

    return Config(
        bucket=bucket,
        client_id=client_id,
        date=run_date,
        stores=stores,
        output_path=output_path,
        delete_after_ocr=delete_after_ocr,
    )
```

- [ ] **Step 3.4: Run tests, verify they pass**

Run:
```bash
uv run pytest tests/test_config.py -v
```

Expected: 9 passed.

- [ ] **Step 3.5: Commit**

Propose:
```bash
git add src/config.py tests/test_config.py
git commit -m "feat(config): add YAML config loader with validation"
```

---

## Task 4: OCR timestamp parser (TDD — pure function)

**Files:**
- Create: `src/ocr.py`
- Create: `tests/test_ocr_parser.py`

We split `ocr.py` into two functions:
- `parse_timestamp_string(raw: str) -> str | None` — pure regex parser, easy to unit test (this task).
- `read_timestamp(frame) -> str | None` — runs the full image pipeline, smoke-tested in Task 5.

- [ ] **Step 4.1: Write the failing tests**

Write to `tests/test_ocr_parser.py`:
```python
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
```

- [ ] **Step 4.2: Run tests, verify they fail**

Run:
```bash
uv run pytest tests/test_ocr_parser.py -v
```

Expected: import error.

- [ ] **Step 4.3: Implement the parser (image pipeline added in Task 5)**

Write to `src/ocr.py`:
```python
import re

_TIMESTAMP_RE = re.compile(
    r"(?P<mm>\d{2})-(?P<dd>\d{2})-(?P<yyyy>\d{4})"
    r".*?"
    r"(?P<time>\d{2}:\d{2}:\d{2})",
    re.DOTALL,
)


def parse_timestamp_string(raw: str) -> str | None:
    """Parse OCR'd timestamp text into 'YYYY-MM-DD HH:MM:SS', or None if no match."""
    if not raw:
        return None
    m = _TIMESTAMP_RE.search(raw)
    if not m:
        return None
    return f"{m['yyyy']}-{m['mm']}-{m['dd']} {m['time']}"
```

- [ ] **Step 4.4: Run tests, verify they pass**

Run:
```bash
uv run pytest tests/test_ocr_parser.py -v
```

Expected: 7 passed.

- [ ] **Step 4.5: Commit**

Propose:
```bash
git add src/ocr.py tests/test_ocr_parser.py
git commit -m "feat(ocr): add timestamp string parser"
```

---

## Task 5: OCR image pipeline (synthetic-image integration test)

**Files:**
- Modify: `src/ocr.py` (add `read_timestamp` function)
- Create: `tests/test_ocr_pipeline.py`

This task wires up the full OCR pipeline: crop top-left, threshold, run Tesseract, parse. We test it with a synthetic image generated in-test using Pillow — this validates that Tesseract is installed, the crop region works, and the regex parser is correctly chained.

**Prerequisite:** the system package `tesseract-ocr` must be installed:
```bash
sudo apt install tesseract-ocr
```

- [ ] **Step 5.1: Write the failing test**

Write to `tests/test_ocr_pipeline.py`:
```python
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from src.ocr import read_timestamp


_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _load_font(size: int) -> ImageFont.ImageFont:
    for path in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    pytest.skip("No DejaVu font available — install ttf-dejavu")


def _synth_frame(text: str = "04-26-2026 Sun 09:30:12") -> np.ndarray:
    """Build a 1763x944 BGR frame with the given timestamp drawn top-left in white on black."""
    img = Image.new("RGB", (1763, 944), color=(0, 0, 0))
    font = _load_font(36)
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), text, fill=(255, 255, 255), font=font)
    arr = np.array(img)  # RGB, HxWx3
    return arr[:, :, ::-1].copy()  # BGR for OpenCV-shaped input


def test_reads_synthetic_timestamp() -> None:
    frame = _synth_frame()
    result = read_timestamp(frame)
    assert result == "2026-04-26 09:30:12"


def test_returns_none_for_blank_frame() -> None:
    blank = np.zeros((944, 1763, 3), dtype=np.uint8)
    assert read_timestamp(blank) is None
```

- [ ] **Step 5.2: Run test, verify it fails**

Run:
```bash
uv run pytest tests/test_ocr_pipeline.py -v
```

Expected: `ImportError` for `read_timestamp` (not yet defined).

- [ ] **Step 5.3: Implement `read_timestamp`**

Edit `src/ocr.py` — append to the file:
```python
import cv2
import numpy as np
import pytesseract

# Crop the top-left region where the timestamp is burned in.
# Values are fractions of the frame's height and width.
CROP_HEIGHT_FRAC = 0.08
CROP_WIDTH_FRAC = 0.25

_TESS_CONFIG = "--psm 7 -c tessedit_char_whitelist=0123456789:- "


def read_timestamp(frame: np.ndarray) -> str | None:
    """Crop top-left, threshold, OCR, and parse. Returns 'YYYY-MM-DD HH:MM:SS' or None."""
    if frame is None or frame.size == 0:
        return None

    h, w = frame.shape[:2]
    crop = frame[0:int(h * CROP_HEIGHT_FRAC), 0:int(w * CROP_WIDTH_FRAC)]
    if crop.size == 0:
        return None

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    raw_text = pytesseract.image_to_string(thresh, config=_TESS_CONFIG)
    return parse_timestamp_string(raw_text)
```

Make sure the `import` for `cv2`, `numpy`, and `pytesseract` are at the top of the file alongside `re`.

- [ ] **Step 5.4: Run all OCR tests, verify they pass**

Run:
```bash
uv run pytest tests/test_ocr_parser.py tests/test_ocr_pipeline.py -v
```

Expected: 9 passed. If `test_reads_synthetic_timestamp` fails because Tesseract misreads the synthetic font (e.g., reads `0` as `O`), increase the font size in `_synth_frame` from 36 to 48, or adjust the crop fractions slightly upward (e.g., 0.10 / 0.30) — the test image is a well-controlled approximation, not the actual camera output.

- [ ] **Step 5.5: Commit**

Propose:
```bash
git add src/ocr.py tests/test_ocr_pipeline.py
git commit -m "feat(ocr): add image pipeline (crop + threshold + tesseract)"
```

---

## Task 6: Frames module (manual smoke test)

**Files:**
- Create: `src/frames.py`

Frame extraction is a thin wrapper over OpenCV. Unit-testing it requires shipping a small `.mp4` fixture in the repo, which adds repo bloat. Instead we implement it carefully and smoke-test against a real downloaded video at the end of Task 8.

- [ ] **Step 6.1: Implement the module**

Write to `src/frames.py`:
```python
from pathlib import Path

import cv2
import numpy as np


class FrameReadError(RuntimeError):
    """Raised when no frame can be extracted from a video."""


def first(video_path: str | Path) -> np.ndarray:
    """Return the first frame of the video as a BGR ndarray."""
    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            raise FrameReadError(f"Could not open video: {video_path}")
        ok, frame = cap.read()
        if not ok or frame is None:
            raise FrameReadError(f"Could not read first frame: {video_path}")
        return frame
    finally:
        cap.release()


def last(video_path: str | Path) -> np.ndarray:
    """Return the last frame of the video as a BGR ndarray.

    Tries seek-to-last via CAP_PROP_FRAME_COUNT first; falls back to looping
    read() until the stream ends if seek fails (some codecs lie about counts).
    """
    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            raise FrameReadError(f"Could not open video: {video_path}")

        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, total - 1)
            ok, frame = cap.read()
            if ok and frame is not None:
                return frame
            # Fall through to manual scan if seek failed.
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        last_frame: np.ndarray | None = None
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            last_frame = frame

        if last_frame is None:
            raise FrameReadError(f"Could not read any frame: {video_path}")
        return last_frame
    finally:
        cap.release()
```

- [ ] **Step 6.2: Smoke-test note**

We deliberately do not unit-test this module. It will be exercised by the end-to-end smoke test at the end of Task 8 (using a real downloaded video). If frame extraction misbehaves there, the failure points to this module.

- [ ] **Step 6.3: Commit**

Propose:
```bash
git add src/frames.py
git commit -m "feat(frames): add first/last frame extraction with fallback"
```

---

## Task 7: S3 client (key builder TDD + download wrapper)

**Files:**
- Create: `src/s3_client.py`
- Create: `tests/test_s3_client.py`

The S3 key builder is a pure string function and gets full TDD. The download wrapper is thin glue around boto3 — we implement it carefully and smoke-test in Task 8.

- [ ] **Step 7.1: Write the failing tests for the key builder**

Write to `tests/test_s3_client.py`:
```python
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
```

- [ ] **Step 7.2: Run tests, verify they fail**

Run:
```bash
uv run pytest tests/test_s3_client.py -v
```

Expected: import error.

- [ ] **Step 7.3: Implement the module**

Write to `src/s3_client.py`:
```python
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
```

Note: `Exception` catch is intentional — the contract is "transient or unexpected errors fold into None". The log line preserves the underlying error for debugging.

- [ ] **Step 7.4: Run tests, verify they pass**

Run:
```bash
uv run pytest tests/test_s3_client.py -v
```

Expected: 2 passed.

- [ ] **Step 7.5: Commit**

Propose:
```bash
git add src/s3_client.py tests/test_s3_client.py
git commit -m "feat(s3): add key builder and download wrapper"
```

---

## Task 8: Main entry point + logging

**Files:**
- Create: `src/main.py`

This module wires everything together: parse CLI args, set up logging, loop over stores, download → frame → OCR → row, write CSV, optionally clean up.

- [ ] **Step 8.1: Implement the entry point**

Write to `src/main.py`:
```python
import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from src import config as config_mod
from src import csv_writer, frames, ocr, s3_client
from src.csv_writer import ABSENT, FAILED, NO_OCR, Row

TEMP_DIR = Path("temp")
LOGS_DIR = Path("logs")


def _setup_logging() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    log_path = LOGS_DIR / f"run_{ts}.log"

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()

    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(fh)

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(logging.Formatter("%(message)s"))
    root.addHandler(sh)


def _process_side(
    cfg: config_mod.Config,
    store_id: str,
    kind: s3_client.VideoKind,
    downloaded: list[Path],
) -> tuple[str, str]:
    """Returns (time_value, remark) for one side (first_10sec or last_10sec)."""
    log = logging.getLogger("main")
    log.info("  ↓ %s.mp4 ...", kind)

    local = s3_client.download(
        cfg.bucket, cfg.client_id, store_id, cfg.date, kind, TEMP_DIR
    )
    if local is None:
        log.info("    not found in S3 (or s3 error)")
        return FAILED, ABSENT

    downloaded.append(local)
    log.info("    downloaded → %s", local.name)

    try:
        frame = frames.first(local) if kind == "first_10sec" else frames.last(local)
    except frames.FrameReadError as e:
        log.warning("    read-error: %s", e)
        return FAILED, ABSENT

    timestamp = ocr.read_timestamp(frame)
    if timestamp is None:
        log.info("    ✗ OCR could not read timestamp")
        return FAILED, NO_OCR

    log.info("    ✓ %s", timestamp)
    return timestamp, ""


def run(cfg: config_mod.Config) -> int:
    log = logging.getLogger("main")
    rows: list[Row] = []
    downloaded: list[Path] = []

    for i, store_id in enumerate(cfg.stores, start=1):
        log.info("[%d/%d] %s", i, len(cfg.stores), store_id)
        open_time, open_remark = _process_side(cfg, store_id, "first_10sec", downloaded)
        close_time, close_remark = _process_side(cfg, store_id, "last_10sec", downloaded)
        rows.append(Row(
            store_id=store_id,
            open_time=open_time,
            close_time=close_time,
            open_remarks=open_remark,
            close_remarks=close_remark,
        ))

    csv_writer.write(rows, cfg.output_path)
    log.info("Wrote %d rows to %s", len(rows), cfg.output_path)

    if cfg.delete_after_ocr:
        for f in downloaded:
            try:
                f.unlink()
            except OSError as e:
                log.warning("Could not delete %s: %s", f, e)
        log.info("Cleaned up %d downloaded files", len(downloaded))

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OCR store opening/closing timestamps from S3 videos.")
    parser.add_argument("--config", default="config.yaml", help="Path to YAML config (default: config.yaml)")
    args = parser.parse_args(argv)

    _setup_logging()
    log = logging.getLogger("main")

    try:
        cfg = config_mod.load(args.config)
    except (FileNotFoundError, ValueError) as e:
        log.error("Config error: %s", e)
        return 2

    log.info("Loaded config: %d stores for %s", len(cfg.stores), cfg.date.isoformat())
    return run(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 8.2: Verify it runs `--help`**

Run:
```bash
uv run python -m src.main --help
```

Expected: argparse usage text printed. No crash.

- [ ] **Step 8.3: Verify it errors gracefully on a missing config**

Run:
```bash
uv run python -m src.main --config does-not-exist.yaml
```

Expected: log message "Config error: Config file not found: does-not-exist.yaml" and exit code 2.

- [ ] **Step 8.4: End-to-end smoke test**

This step uses real AWS credentials and a real bucket. Skip if credentials are not available; in that case mark the step `[~]` (not applicable) and proceed.

1. Confirm AWS credentials work:
   ```bash
   aws s3 ls s3://proactai-videostorage/davaindia/recordings/store_timing_clips/ --max-items 5
   ```
   Expected: a few folders listed (e.g., `davaindia_CDLIOC0021/`).

2. Create a real `config.yaml` from the example:
   ```bash
   cp config.example.yaml config.yaml
   ```
   Then edit `config.yaml`:
   - set `date:` to a date you know has videos (e.g., `2026-04-26` if available, or check via `aws s3 ls .../<store>/`)
   - set `stores:` to one known store

3. Run:
   ```bash
   uv run python -m src.main --config config.yaml
   ```

4. Check:
   - The CSV at the configured `output_path` exists, has a header, and one data row.
   - The row has either both timestamps filled, or `failed` cells with appropriate remarks.
   - A log file appeared under `logs/run_<timestamp>.log`.
   - Two `.mp4` files appeared under `temp/` (since `delete_after_ocr` defaults to `false`).

5. (Optional) Re-run with `delete_after_ocr: true` and confirm the temp files vanish.

- [ ] **Step 8.5: Commit**

Propose:
```bash
git add src/main.py
git commit -m "feat: add CLI entry point with logging and orchestration"
```

---

## Task 9: README

**Files:**
- Modify: `README.md` (overwrite the auto-generated one from `uv init`)

- [ ] **Step 9.1: Write the README**

Overwrite `README.md` with:
```markdown
# Store Opening/Closing Time Checker

OCRs the timestamp burned into the top-left corner of `<date>_first_10sec.mp4` and `<date>_last_10sec.mp4` clips stored in S3, then writes the open/close times for each store to a CSV.

## Prerequisites

- Python 3.10+
- [`uv`](https://docs.astral.sh/uv/) (install: `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Tesseract OCR engine: `sudo apt install tesseract-ocr`
- AWS credentials configured (e.g., via `aws configure` or env vars). The script uses boto3's default credential resolution chain.

## Setup

```bash
uv sync
cp config.example.yaml config.yaml
# Edit config.yaml — set client_id, stores, optional date, etc.
```

## Run

```bash
uv run python -m src.main --config config.yaml
```

The CSV is written to `output/store_timings_<date>.csv` by default (or whatever `output_path` is set to in the config).

## Output

CSV columns:

| column | meaning |
|---|---|
| `store_id` | folder name in S3, exactly as listed in config |
| `open_time` | OCR'd timestamp of `first_10sec.mp4` first frame, formatted `YYYY-MM-DD HH:MM:SS`, or `failed` |
| `close_time` | OCR'd timestamp of `last_10sec.mp4` last frame, or `failed` |
| `open_remarks` / `close_remarks` | empty on success, `absent` if the video is missing/unreadable, `no-ocr` if the timestamp could not be parsed |

## Tests

```bash
uv run pytest -v
```

## Project layout

```
src/
  main.py          CLI entry point
  config.py        YAML config loading
  s3_client.py     S3 download + key construction
  frames.py        first/last frame extraction
  ocr.py           crop, threshold, Tesseract, regex parse
  csv_writer.py    Row dataclass + CSV writer
tests/             unit tests
docs/superpowers/  spec and plan
```

## Troubleshooting

- **`pytesseract.pytesseract.TesseractNotFoundError`** — install the system package: `sudo apt install tesseract-ocr`.
- **`ImportError: libGL.so.1`** — install: `sudo apt install libgl1`.
- **All `open_time`/`close_time` are `failed` with `no-ocr`** — open one of the temp/*.mp4 files and check if the timestamp is actually visible top-left. If the camera changed format, adjust `CROP_HEIGHT_FRAC` / `CROP_WIDTH_FRAC` in `src/ocr.py`.
- **AWS auth errors** — run `aws sts get-caller-identity` to confirm credentials work; the script uses the same chain.
```

- [ ] **Step 9.2: Run all tests one last time**

Run:
```bash
uv run pytest -v
```

Expected: all tests passing (CSV writer 4, config 9, ocr_parser 7, ocr_pipeline 2, s3_client 2 — total 24).

- [ ] **Step 9.3: Final commit**

Propose:
```bash
git add README.md
git commit -m "docs: add README with setup, usage, and troubleshooting"
```

---

## Done

The script is now implementable end-to-end by following these tasks in order. Each module has a clear, single responsibility and is independently testable. The OCR pipeline is unit-tested against a synthetic image, and the S3 + frames I/O is smoke-tested against a real bucket in Task 8.

**Out of scope** (deferred unless requested later):
- `--dry-run` flag.
- Date-range backfill in one invocation.
- Makefile / justfile.
- Real-video fixtures checked into the repo for OCR regression testing.
