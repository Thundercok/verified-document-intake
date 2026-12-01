"""Optional local PaddleOCR PP-OCRv6 engine for Vietnamese text and document OCR."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class PaddleOCRV6Engine:
    """PP-OCRv6 wrapper that requires explicit local model paths (no model downloads)."""

    def __init__(
        self,
        detection_model_dir: str | Path,
        recognition_model_dir: str | Path,
        *,
        language: str = "vi",
        device: str = "cpu",
    ) -> None:
        detection_path = Path(detection_model_dir)
        recognition_path = Path(recognition_model_dir)
        if not detection_path.is_dir():
            raise FileNotFoundError(f"PP-OCRv6 detection model directory not found: {detection_path}")
        if not recognition_path.is_dir():
            raise FileNotFoundError(f"PP-OCRv6 recognition model directory not found: {recognition_path}")
        try:
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise RuntimeError(
                "PaddleOCR is optional; install the `ocr-paddle` extra and a compatible local Paddle inference engine"
            ) from exc

        self._engine = PaddleOCR(
            lang=language,
            ocr_version="PP-OCRv6",
            engine="paddle",
            device=device,
            text_detection_model_dir=str(detection_path),
            text_recognition_model_dir=str(recognition_path),
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def run_ocr(self, image_path: str | Path) -> dict[str, Any]:
        """Return page text, detected line boxes, and recognition scores."""
        path = Path(image_path)
        if not path.is_file():
            logger.warning("Image file not found: %s", path.name)
            return {"full_text": "", "lines": [], "tokens": []}

        results = self._engine.predict(str(path))
        lines: list[str] = []
        tokens: list[dict[str, Any]] = []
        for result in results:
            payload = result.json
            if not isinstance(payload, dict):
                continue
            data = payload.get("res", payload)
            texts = data.get("rec_texts")
            scores = data.get("rec_scores")
            polygons = data.get("rec_polys")
            texts = [] if texts is None else texts
            scores = [] if scores is None else scores
            polygons = [] if polygons is None else polygons
            for index, raw_text in enumerate(texts):
                text = str(raw_text).strip()
                if not text:
                    continue
                score = float(scores[index]) if index < len(scores) else 0.0
                if not math.isfinite(score):
                    score = 0.0
                bbox = None
                if index < len(polygons):
                    points = polygons[index]
                    xs = [float(point[0]) for point in points]
                    ys = [float(point[1]) for point in points]
                    if xs and ys:
                        bbox = [min(xs), min(ys), max(xs), max(ys)]
                lines.append(text)
                tokens.append({"text": text, "confidence": score, "bbox": bbox})
        return {"full_text": "\n".join(lines), "lines": lines, "tokens": tokens}
