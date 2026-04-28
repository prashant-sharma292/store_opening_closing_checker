import shutil

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from src.ocr import read_timestamp

pytestmark = pytest.mark.skipif(
    shutil.which("tesseract") is None,
    reason="Tesseract OCR engine not installed (run: sudo apt install tesseract-ocr)",
)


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
