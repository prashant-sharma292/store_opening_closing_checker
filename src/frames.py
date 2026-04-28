from pathlib import Path
from typing import Iterator, Literal

import cv2
import numpy as np


class FrameReadError(RuntimeError):
    """Raised when no frame can be extracted from a video."""


def sample(
    video_path: str | Path,
    kind: Literal["first", "last"],
    n: int = 6,
) -> Iterator[np.ndarray]:
    """Yield up to ``n`` evenly-spaced frames from the video.

    For kind="first" the priority order is: frame 0 first, then frames at
    1/n, 2/n, ... of the video. For kind="last" the priority order is reversed
    (last frame first). Useful when the very first/last frame is unreadable
    by OCR but a frame a fraction of a second later is.
    """
    cap = cv2.VideoCapture(str(video_path))
    try:
        if not cap.isOpened():
            raise FrameReadError(f"Could not open video: {video_path}")

        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total <= 0:
            # Fall back to streaming the whole video and taking what we can.
            total = 0

        if total == 0:
            # No accurate count — just yield the first read frame.
            ok, frame = cap.read()
            if ok and frame is not None:
                yield frame
            return

        # Build the priority order of frame indices to attempt.
        if n <= 0:
            return
        step = max(1, total // max(1, n))
        if kind == "first":
            indices = [min(total - 1, i * step) for i in range(n)]
        else:  # "last"
            indices = [max(0, total - 1 - i * step) for i in range(n)]
        # De-duplicate while preserving order.
        seen: set[int] = set()
        unique = []
        for idx in indices:
            if idx not in seen:
                seen.add(idx)
                unique.append(idx)

        for idx in unique:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if ok and frame is not None:
                yield frame
    finally:
        cap.release()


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
