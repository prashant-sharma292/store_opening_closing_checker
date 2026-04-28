import re

import numpy as np
import pytesseract


_TIMESTAMP_RE = re.compile(
    r"(?P<mm>\d{2})-(?P<dd>\d{2})-(?P<yyyy>\d{4})"
    r".*?"
    r"(?P<time>\d{2}:\d{2}:\d{2})",
    re.DOTALL,
)

# Crop the top-left region where the burned-in timestamp lives.
# The overlay is a roughly fixed-pixel-size element (~30-40px tall, ~400-500px wide)
# regardless of camera resolution. To handle frames of any size or aspect ratio,
# take the LARGER of a generous percentage and a fixed pixel floor, capped at the
# actual frame dimensions.
CROP_HEIGHT_FRAC = 0.15
CROP_WIDTH_FRAC = 0.45
MIN_CROP_HEIGHT_PX = 150
MIN_CROP_WIDTH_PX = 500

# psm=6 (assume a uniform block of text) is robust on the raw color crop.
# Avoid a character whitelist — it caused Tesseract to drop digits whenever
# they sat next to letters like "Sun" in the timestamp string.
_TESS_CONFIG = "--psm 6"


def parse_timestamp_string(raw: str) -> str | None:
    """Parse OCR'd timestamp text into 'YYYY-MM-DD HH:MM:SS', or None if no match."""
    if not raw:
        return None
    m = _TIMESTAMP_RE.search(raw)
    if not m:
        return None
    return f"{m['yyyy']}-{m['mm']}-{m['dd']} {m['time']}"


def read_timestamp(frame: np.ndarray) -> str | None:
    """Crop top-left, OCR, parse. Returns 'YYYY-MM-DD HH:MM:SS' or None."""
    if frame is None or frame.size == 0:
        return None

    h, w = frame.shape[:2]
    crop_h = min(h, max(MIN_CROP_HEIGHT_PX, int(h * CROP_HEIGHT_FRAC)))
    crop_w = min(w, max(MIN_CROP_WIDTH_PX, int(w * CROP_WIDTH_FRAC)))
    crop = frame[0:crop_h, 0:crop_w]
    if crop.size == 0:
        return None

    raw_text = pytesseract.image_to_string(crop, config=_TESS_CONFIG)
    return parse_timestamp_string(raw_text)
