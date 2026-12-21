from pathlib import Path

import numpy as np

from edgesight.camera.frames import is_valid_frame, resize_frame, save_frame


def test_rejects_empty_and_invalid_frames() -> None:
    assert is_valid_frame(None) is False
    assert is_valid_frame(np.array([])) is False
    assert is_valid_frame(np.zeros((0, 10, 3), dtype=np.uint8)) is False
    assert is_valid_frame(np.zeros((10, 12, 3), dtype=np.uint8)) is True


def test_resize_downscales_wide_frames() -> None:
    image = np.zeros((100, 400, 3), dtype=np.uint8)
    resized = resize_frame(image, 200)
    assert resized.shape[1] == 200
    assert resized.shape[0] == 50


def test_save_frame_writes_jpeg(tmp_path: Path, sample_frame: np.ndarray) -> None:
    destination = tmp_path / "samples" / "camera_01.jpg"
    save_frame(sample_frame, destination)
    assert destination.is_file()
    assert destination.stat().st_size > 0
