"""Frame validation, optional resizing, and sample persistence."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from edgesight.core.logging import get_logger

logger = get_logger(__name__)


def is_valid_frame(image: np.ndarray | None) -> bool:
    """Return True when the array looks like a non-empty BGR/gray image."""
    if image is None:
        return False
    if not isinstance(image, np.ndarray) or image.size == 0:
        return False
    if image.ndim not in {2, 3}:
        return False
    height, width = image.shape[:2]
    return height > 0 and width > 0


def resize_frame(image: np.ndarray, max_width: int | None) -> np.ndarray:
    """Downscale a frame so its width does not exceed max_width."""
    if max_width is None:
        return image
    height, width = image.shape[:2]
    if width <= max_width:
        return image
    scale = max_width / float(width)
    new_size = (max_width, max(1, int(round(height * scale))))
    return cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)


def save_frame(image: np.ndarray, destination: Path) -> Path:
    """Write a JPEG sample frame, creating parent directories as needed."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(destination), image):
        raise OSError(f"Failed to write frame to {destination}")
    logger.info("Saved sample frame", extra={"edgesight": {"path": str(destination)}})
    return destination
