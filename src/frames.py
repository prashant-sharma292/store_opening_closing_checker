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
