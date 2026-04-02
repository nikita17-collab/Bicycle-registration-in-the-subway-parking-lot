from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import cv2
import numpy as np
import requests

from .config import (
    BIKE_CLASS_NAMES,
    DEFAULT_CONFIDENCE,
    DEFAULT_NMS,
    MODEL_CFG,
    MODEL_NAMES,
    MODEL_URLS,
    MODEL_WEIGHTS,
)


@dataclass
class Detection:
    class_name: str
    confidence: float
    box: Tuple[int, int, int, int]


@dataclass
class DetectionResult:
    detections: List[Detection]
    bicycle_count: int
    avg_confidence: float
    processing_time_sec: float
    annotated_image: np.ndarray


class BicycleDetector:
    def __init__(
        self,
        cfg_path: Path = MODEL_CFG,
        weights_path: Path = MODEL_WEIGHTS,
        names_path: Path = MODEL_NAMES,
        confidence_threshold: float = DEFAULT_CONFIDENCE,
        nms_threshold: float = DEFAULT_NMS,
        auto_download: bool = True,
    ) -> None:
        self.cfg_path = Path(cfg_path)
        self.weights_path = Path(weights_path)
        self.names_path = Path(names_path)
        self.confidence_threshold = confidence_threshold
        self.nms_threshold = nms_threshold
        if auto_download:
            self._ensure_model_files()
        self.class_names = self._load_class_names()
        self.net = cv2.dnn.readNetFromDarknet(str(self.cfg_path), str(self.weights_path))
        self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
        self.model = cv2.dnn_DetectionModel(self.net)
        self.model.setInputParams(size=(416, 416), scale=1 / 255.0, swapRB=True)

    def _ensure_model_files(self) -> None:
        self.cfg_path.parent.mkdir(parents=True, exist_ok=True)
        for path, url in [
            (self.cfg_path, MODEL_URLS['cfg']),
            (self.weights_path, MODEL_URLS['weights']),
            (self.names_path, MODEL_URLS['names']),
        ]:
            if not path.exists():
                self._download_file(url, path)

    @staticmethod
    def _download_file(url: str, path: Path) -> None:
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        path.write_bytes(response.content)

    def _load_class_names(self) -> List[str]:
        if not self.names_path.exists():
            raise FileNotFoundError(f'Файл классов не найден: {self.names_path}')
        return [line.strip() for line in self.names_path.read_text(encoding='utf-8').splitlines() if line.strip()]

    def detect_bicycles(self, image: np.ndarray) -> DetectionResult:
        if image is None or image.size == 0:
            raise ValueError('Пустое изображение передано в детектор.')

        started = time.perf_counter()
        class_ids, confidences, boxes = self.model.detect(
            image,
            confThreshold=self.confidence_threshold,
            nmsThreshold=self.nms_threshold,
        )
        detections: List[Detection] = []
        annotated = image.copy()

        if len(class_ids) > 0:
            for class_id, confidence, box in zip(class_ids.flatten(), confidences.flatten(), boxes):
                class_name = self.class_names[class_id] if class_id < len(self.class_names) else str(class_id)
                if class_name not in BIKE_CLASS_NAMES:
                    continue
                x, y, w, h = [int(v) for v in box]
                detections.append(Detection(class_name=class_name, confidence=float(confidence), box=(x, y, w, h)))
                cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 180, 0), 2)
                label = f'{class_name}: {confidence:.2f}'
                cv2.putText(annotated, label, (x, max(18, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 180, 0), 2)

        bicycle_count = len(detections)
        avg_confidence = float(np.mean([d.confidence for d in detections])) if detections else 0.0
        processing_time_sec = time.perf_counter() - started
        cv2.putText(
            annotated,
            f'Bicycles: {bicycle_count}',
            (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (10, 10, 255),
            2,
        )

        return DetectionResult(
            detections=detections,
            bicycle_count=bicycle_count,
            avg_confidence=avg_confidence,
            processing_time_sec=processing_time_sec,
            annotated_image=annotated,
        )

    def process_video(
        self,
        video_path: str | Path,
        output_path: str | Path,
        max_frames: int | None = None,
    ) -> Dict[str, float | int | str]:
        capture = cv2.VideoCapture(str(video_path))
        if not capture.isOpened():
            raise RuntimeError(f'Не удалось открыть видео: {video_path}')

        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280)
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720)
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

        frame_count = 0
        total_bikes = 0
        max_bikes = 0
        confs: List[float] = []
        total_time = 0.0

        while True:
            ok, frame = capture.read()
            if not ok:
                break
            result = self.detect_bicycles(frame)
            writer.write(result.annotated_image)
            frame_count += 1
            total_bikes += result.bicycle_count
            max_bikes = max(max_bikes, result.bicycle_count)
            total_time += result.processing_time_sec
            if result.avg_confidence > 0:
                confs.append(result.avg_confidence)
            if max_frames and frame_count >= max_frames:
                break

        capture.release()
        writer.release()
        avg_bikes = total_bikes / frame_count if frame_count else 0.0
        avg_conf = float(np.mean(confs)) if confs else 0.0
        return {
            'output_video': str(output_path),
            'frames_processed': frame_count,
            'bicycle_count': int(round(avg_bikes)),
            'max_bicycle_count': max_bikes,
            'avg_confidence': avg_conf,
            'processing_time_sec': total_time,
        }
