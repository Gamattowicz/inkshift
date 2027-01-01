import hashlib
import os
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import numpy as np
import onnxruntime
from PIL import Image
from rapidocr import RapidOCR
from rapidocr.utils.output import RapidOCROutput

MODEL_URL = (
    "https://huggingface.co/ogkalu/comic-text-and-bubble-detector/resolve/"
    "16e8a622f91fabc6b5b65c96d32d1183f8843546/detector.onnx"
)
MODEL_SHA256 = "065744e91c0594ad8663aa8b870ce3fb27222942eded5a3cc388ce23421bd195"

MODEL_SIZE = 640
TEXT_IN_BUBBLE = 1
MIN_DETECTION_SCORE = 0.5
MIN_CONFIDENCE = 0.9
MIN_LINE_SCORE = 0.5
CROP_MARGIN = 6
CROP_SCALE = 3

type Box = tuple[int, int, int, int]  # left, top, right, bottom in page pixels


class ModelError(Exception):
    """The detector is unavailable; the message is meant for the user."""


@dataclass(frozen=True)
class Bubble:
    box: Box
    text: str  # empty when nothing could be read
    confidence: float

    @property
    def uncertain(self) -> bool:
        return self.confidence < MIN_CONFIDENCE


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def ensure_model() -> Path:
    return fetch_model("detector.onnx", MODEL_URL, MODEL_SHA256, "dymków (ok. 170 MB, tylko raz)")


def fetch_model(name: str, url: str, sha256: str, finds: str) -> Path:
    """Return the verified detector, downloading it when it is missing or altered."""
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "inkshift"
    target = cache / name
    try:
        if target.is_file() and _sha256(target) == sha256:
            return target
        print(f"Pobieram model do wykrywania {finds}...", file=sys.stderr, flush=True)
        cache.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=cache) as folder:
            partial = Path(folder) / target.name
            with urlopen(url, timeout=60) as response, partial.open("wb") as file:
                shutil.copyfileobj(response, file)
            if _sha256(partial) != sha256:
                raise ModelError("Pobrany model jest niekompletny lub zmieniony. Spróbuj ponownie.")
            os.replace(partial, target)
    except (OSError, HTTPException) as error:
        raise ModelError(f"Nie udało się pobrać modelu do wykrywania {finds.split(' (')[0]}: {error}") from error
    return target


def drop_duplicates(boxes: Sequence[Box]) -> list[Box]:
    """Drop boxes that mostly overlap an earlier one; expects the best score first."""

    def same(a: Box, b: Box) -> bool:
        width = min(a[2], b[2]) - max(a[0], b[0])
        height = min(a[3], b[3]) - max(a[1], b[1])
        smaller = min((box[2] - box[0]) * (box[3] - box[1]) for box in (a, b))
        return width > 0 and height > 0 and width * height >= 0.7 * smaller

    kept: list[Box] = []
    for box in boxes:
        if not any(same(box, other) for other in kept):
            kept.append(box)
    return kept


def reading_order(boxes: Sequence[Box]) -> list[Box]:
    # ponytail: rows by height on the page, wrong for unusual panel layouts; detect panels if it matters
    rows: list[list[Box]] = []
    for box in sorted(boxes, key=lambda box: box[1]):
        if rows and box[1] < (rows[-1][0][1] + rows[-1][0][3]) / 2:
            rows[-1].append(box)
        else:
            rows.append([box])
    return [box for row in rows for box in sorted(row)]


def load_ocr() -> RapidOCR:
    return RapidOCR(
        params={
            # The default limit loses whole bubbles.
            "Det.limit_type": "max",
            "Det.limit_side_len": 2000,
            # By default weak lines vanish without a trace; read_box needs them to flag the bubble.
            "Global.text_score": 0.0,
            "Global.log_level": "critical",
        }
    )


def read_box(ocr: RapidOCR, image: Image.Image, box: Box) -> Bubble:
    left, top, right, bottom = box
    crop = image.crop(
        (
            max(left - CROP_MARGIN, 0),
            max(top - CROP_MARGIN, 0),
            min(right + CROP_MARGIN, image.width),
            min(bottom + CROP_MARGIN, image.height),
        )
    )
    crop = crop.resize((crop.width * CROP_SCALE, crop.height * CROP_SCALE), Image.Resampling.LANCZOS)
    result = ocr(np.asarray(crop)[:, :, ::-1])  # RapidOCR expects BGR
    if not isinstance(result, RapidOCROutput) or not result.txts or not result.scores:
        return Bubble(box, "", 0.0)
    # Weak lines are mostly bits of artwork: keep them out of the text, but let them lower the confidence.
    lines = [text for text, score in zip(result.txts, result.scores) if score >= MIN_LINE_SCORE]
    return Bubble(box, " ".join(lines), float(min(result.scores)))


class BubbleReader:
    def __init__(self) -> None:
        self._detector = onnxruntime.InferenceSession(ensure_model(), providers=["CPUExecutionProvider"])
        self._ocr = load_ocr()

    def read(self, image: Image.Image) -> list[Bubble]:
        """Read an RGB page; bubbles come in approximate reading order."""
        boxes = reading_order(drop_duplicates(self._detect(image)))
        return [read_box(self._ocr, image, box) for box in boxes]

    def _detect(self, image: Image.Image) -> list[Box]:
        resized = image.resize((MODEL_SIZE, MODEL_SIZE), Image.Resampling.BILINEAR)
        pixels = np.asarray(resized, dtype=np.float32).transpose(2, 0, 1)[None] / 255
        labels, boxes, scores = self._detector.run(
            ["labels", "boxes", "scores"],
            {"images": pixels, "orig_target_sizes": np.array([[image.width, image.height]], dtype=np.int64)},
        )
        found: list[Box] = []
        for index in np.argsort(-scores[0]):
            if labels[0][index] != TEXT_IN_BUBBLE or scores[0][index] <= MIN_DETECTION_SCORE:
                continue
            left, top, right, bottom = (round(float(value)) for value in boxes[0][index])
            box = (max(left, 0), max(top, 0), min(right, image.width), min(bottom, image.height))
            if box[0] < box[2] and box[1] < box[3]:
                found.append(box)
        return found
