"""OpenCV preprocessing for OCR (§5 stage 4).

Steps: grayscale → crop to the document edge → deskew → denoise → adaptive
threshold. Each step can be switched off (so the benchmark can show whether it
helps). Geometry-changing steps record their transform, so word boxes found on
the processed image can be mapped back onto the original photo for the review
screen's crops.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray

Image = NDArray[Any]

MAX_OCR_EDGE = 3500

# Defaults chosen by the benchmark (eval/ocr, 2026-11-29): on synthetic phone photos the
# adaptive threshold turned watermark/glare into noise and dropped whole lines, and the median
# blur lowered digit confidence, so both are off by default but remain switchable.
DEFAULT_STEPS = {"crop": True, "deskew": True, "denoise": False, "threshold": False}


@dataclass
class Preprocessed:
    image: Image
    original_width: int
    original_height: int
    # processed (x, y) → original (x, y): first add crop offset (applied after
    # un-rotating), using the inverse rotation matrix.
    inverse_rotation: Image | None = None
    crop_offset: tuple[int, int] = (0, 0)
    scale: float = 1.0
    steps: dict[str, bool] = field(default_factory=dict)
    skew_degrees: float = 0.0

    def to_original(self, x: float, y: float) -> tuple[float, float]:
        if self.inverse_rotation is not None:
            vec = self.inverse_rotation @ np.array([x, y, 1.0])
            x, y = float(vec[0]), float(vec[1])
        x, y = x + self.crop_offset[0], y + self.crop_offset[1]
        return x / self.scale, y / self.scale


def decode_image(data: bytes) -> Image:
    buffer = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("image could not be decoded")
    return image


def preprocess(data: bytes, steps: dict[str, bool] | None = None) -> Preprocessed:
    enabled = {**DEFAULT_STEPS, **(steps or {})}
    color = decode_image(data)
    original_h, original_w = color.shape[:2]
    scale = 1.0
    long_edge = max(original_h, original_w)
    if long_edge > MAX_OCR_EDGE:
        scale = MAX_OCR_EDGE / long_edge
        color = cv2.resize(color, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(color, cv2.COLOR_BGR2GRAY)
    result = Preprocessed(gray, original_w, original_h, scale=scale, steps=enabled)

    if enabled["crop"]:
        x, y, w, h = _document_bounds(gray)
        if w * h > 0.5 * gray.shape[0] * gray.shape[1]:
            gray = gray[y : y + h, x : x + w]
            result.crop_offset = (x, y)

    if enabled["deskew"]:
        angle = _skew_angle(gray)
        if 0.3 < abs(angle) <= 15:
            h, w = gray.shape[:2]
            matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            gray = cv2.warpAffine(
                gray, matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )
            result.inverse_rotation = cv2.invertAffineTransform(matrix)
            result.skew_degrees = angle

    if enabled["denoise"]:
        gray = cv2.medianBlur(gray, 3)

    if enabled["threshold"]:
        gray = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15
        )

    result.image = gray
    return result


def _document_bounds(gray: Image) -> tuple[int, int, int, int]:
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150)
    edges = cv2.dilate(edges, np.ones((5, 5), np.uint8), iterations=2)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return 0, 0, gray.shape[1], gray.shape[0]
    largest = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(largest)
    return int(x), int(y), int(w), int(h)


def _skew_angle(gray: Image) -> float:
    """Estimate text skew in degrees from the dominant orientation of dark pixels."""
    inverted = cv2.bitwise_not(gray)
    _, binary = cv2.threshold(inverted, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    # Merge characters into text lines so the angle follows lines, not letters.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, gray.shape[1] // 40), 3))
    lines = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(lines, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    angles: list[float] = []
    for contour in contours:
        (_, _), (w, h), angle = cv2.minAreaRect(contour)
        if w < 3 * h and h < 3 * w:
            continue  # not line-shaped
        if w < h:
            angle = angle - 90
        if angle < -45:
            angle += 90
        elif angle > 45:
            angle -= 90
        angles.append(float(angle))
    if not angles:
        return 0.0
    return float(np.median(angles))
