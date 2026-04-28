import re

import cv2
import numpy as np
import pytesseract


_TIMESTAMP_RE = re.compile(
    r"(?P<mm>\d{2})-(?P<dd>\d{2})-(?P<yyyy>\d{4})"
    r".*?"
    r"(?P<time>\d{2}:\d{2}:\d{2})",
    re.DOTALL,
)

# Crop the top-left region where the timestamp is burned in.
# Values are fractions of the frame's height and width.
CROP_HEIGHT_FRAC = 0.08
CROP_WIDTH_FRAC = 0.25

_TESS_CONFIG = "--psm 7 -c tessedit_char_whitelist=0123456789:- "


def parse_timestamp_string(raw: str) -> str | None:
    """Parse OCR'd timestamp text into 'YYYY-MM-DD HH:MM:SS', or None if no match."""
    if not raw:
        return None
    m = _TIMESTAMP_RE.search(raw)
    if not m:
        return None
    return f"{m['yyyy']}-{m['mm']}-{m['dd']} {m['time']}"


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
