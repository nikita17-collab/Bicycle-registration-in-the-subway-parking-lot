from __future__ import annotations

from pathlib import Path
from typing import Tuple

import cv2
import numpy as np


def bytes_to_cv_image(file_bytes: bytes) -> np.ndarray:
    arr = np.frombuffer(file_bytes, np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError('Не удалось декодировать изображение.')
    return image


def save_cv_image(image: np.ndarray, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), image):
        raise RuntimeError(f'Не удалось сохранить изображение в {path}')
    return path


def temp_output_path(source_name: str, suffix: str, base_dir: str | Path) -> Path:
    base = Path(base_dir)
    base.mkdir(parents=True, exist_ok=True)
    safe_name = ''.join(ch if ch.isalnum() or ch in '._-' else '_' for ch in source_name)
    return base / f'{Path(safe_name).stem}_processed{suffix}'
