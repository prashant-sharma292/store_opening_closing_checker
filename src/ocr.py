import re
from threading import Lock

import numpy as np

# Crop the top-left region where the burned-in timestamp lives.
# The overlay is a roughly fixed-pixel-size element (~30-40px tall, ~400-500px wide)
# regardless of camera resolution. Take the larger of a generous percentage
# and a fixed pixel floor, capped at the actual frame dimensions.
CROP_HEIGHT_FRAC = 0.15
CROP_WIDTH_FRAC = 0.45
MIN_CROP_HEIGHT_PX = 150
MIN_CROP_WIDTH_PX = 500

# OCR character substitutions. Real surveillance OCR confuses these letter/digit
# pairs frequently, so we apply this fix before regex parsing.
_DIGIT_FIX = str.maketrans({
    "O": "0", "o": "0", "Q": "0", "D": "0",
    "I": "1", "l": "1",
    "Z": "2", "S": "5", "B": "8",
    "b": "6", "G": "6",
})

# Date pattern: MM[sep]DD[sep]?YYYY where sep is up to 3 non-digit chars and
# we tolerate one stray digit between DD and YYYY (the OCR sometimes reads the
# dash as a 2 or other digit).
_DATE_RE = re.compile(r"(\d{2})\D{0,3}(\d{2})\D{0,3}\d?(\d{4})")
# Time pattern: HH:MM:SS where the separators can be any non-digit chars.
_TIME_RE = re.compile(r"(\d{2})\D{1,3}(\d{2})\D{1,3}(\d{2})")

_reader = None
_reader_lock = Lock()


def _get_reader():
    """Lazy-load the EasyOCR reader. The first call downloads ~64 MB of models
    and takes a few seconds; subsequent calls are fast."""
    global _reader
    if _reader is None:
        with _reader_lock:
            if _reader is None:
                import easyocr
                _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _reader


def _is_valid_timestamp(yyyy: str, mm: str, dd: str, hh: str, mi: str, ss: str) -> bool:
    """Sanity-check parsed timestamp components against real calendar/clock ranges.

    Rejects cases where OCR matched the digit pattern but produced impossible
    values (e.g. seconds = 70, month = 28, hours = 98). Year tolerated within
    1900-2100 — narrower checks would require the config date and the spec
    explicitly says we use the OCR'd date as-is.
    """
    try:
        y, m, d, h, mi_, s = int(yyyy), int(mm), int(dd), int(hh), int(mi), int(ss)
    except ValueError:
        return False
    return (
        1900 <= y <= 2100
        and 1 <= m <= 12
        and 1 <= d <= 31
        and 0 <= h <= 23
        and 0 <= mi_ <= 59
        and 0 <= s <= 59
    )


def parse_timestamp_string(raw: str) -> str | None:
    """Parse OCR'd timestamp text into 'YYYY-MM-DD HH:MM:SS', or None.

    Tolerates common OCR confusions (O→0, I→1, etc.) and varied separators
    (':', ';', '.', '*', whitespace, etc.) between digits. Returns None if
    the parsed values are not a valid calendar date / wall-clock time, so
    callers can keep trying other frames.
    """
    if not raw:
        return None
    s = raw.translate(_DIGIT_FIX)
    d = _DATE_RE.search(s)
    if not d:
        return None
    # Time must come after the date — searching anywhere in the string would
    # let the parser match the date's own digits as a time pattern.
    t = _TIME_RE.search(s, d.end())
    if not t:
        return None
    yyyy, mm, dd = d.group(3), d.group(1), d.group(2)
    hh, mi, ss = t.group(1), t.group(2), t.group(3)
    if not _is_valid_timestamp(yyyy, mm, dd, hh, mi, ss):
        return None
    return f"{yyyy}-{mm}-{dd} {hh}:{mi}:{ss}"


def read_timestamp(frame: np.ndarray) -> str | None:
    """Crop top-left, run EasyOCR, parse the timestamp. Returns
    'YYYY-MM-DD HH:MM:SS' or None.
    """
    if frame is None or frame.size == 0:
        return None

    h, w = frame.shape[:2]
    crop_h = min(h, max(MIN_CROP_HEIGHT_PX, int(h * CROP_HEIGHT_FRAC)))
    crop_w = min(w, max(MIN_CROP_WIDTH_PX, int(w * CROP_WIDTH_FRAC)))
    crop = frame[0:crop_h, 0:crop_w]
    if crop.size == 0:
        return None

    reader = _get_reader()
    results = reader.readtext(crop)
    texts = [text for _bbox, text, conf in results if conf > 0.1]
    return parse_timestamp_string(" ".join(texts))
