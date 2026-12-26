import hashlib
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image, ImageDraw, ImageFont
from rapidocr.utils.output import RapidOCROutput

from inkshift import bubbles
from inkshift.bubbles import ModelError, drop_duplicates, ensure_model, load_ocr, read_box, reading_order

WHOLE = (0, 0, 100, 200)
UPPER = (5, 5, 95, 95)
LOWER = (5, 105, 95, 195)


def test_joined_bubbles_are_kept_once() -> None:
    assert drop_duplicates([WHOLE, UPPER, LOWER]) == [WHOLE]
    assert drop_duplicates([UPPER, WHOLE, LOWER]) == [UPPER, LOWER]
    assert drop_duplicates([UPPER, (90, 5, 180, 95)]) == [UPPER, (90, 5, 180, 95)]


def test_reading_order_goes_row_by_row() -> None:
    right, left, below = (300, 0, 400, 100), (0, 40, 100, 140), (0, 200, 100, 300)

    assert reading_order([below, right, left]) == [left, right, below]


@pytest.fixture
def model_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    source = tmp_path / "source.onnx"
    source.write_bytes(b"model")
    monkeypatch.setattr(bubbles, "MODEL_URL", source.as_uri())
    monkeypatch.setattr(bubbles, "MODEL_SHA256", hashlib.sha256(b"model").hexdigest())
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return tmp_path / "cache" / "inkshift" / "detector.onnx"


def test_model_is_downloaded_and_repaired(model_path: Path) -> None:
    assert ensure_model() == model_path
    model_path.write_bytes(b"altered")

    assert ensure_model().read_bytes() == b"model"
    assert list(model_path.parent.iterdir()) == [model_path]


def test_bad_checksum_leaves_no_file(model_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bubbles, "MODEL_SHA256", "0" * 64)

    with pytest.raises(ModelError):
        ensure_model()
    assert list(model_path.parent.iterdir()) == []


def test_failed_download_is_reported(model_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bubbles, "MODEL_URL", "file:///nie-ma")

    with pytest.raises(ModelError):
        ensure_model()
    assert not model_path.exists()


def test_weak_line_is_left_out_but_flags_the_bubble() -> None:
    ocr = Mock(return_value=RapidOCROutput(txts=("HELLO", "1A"), scores=(0.99, 0.3)))  # type: ignore[arg-type]

    bubble = read_box(ocr, Image.new("RGB", (50, 50)), (0, 0, 50, 50))

    assert (bubble.text, bubble.uncertain) == ("HELLO", True)


def test_reads_drawn_text_and_flags_empty_box() -> None:
    page = Image.new("RGB", (500, 400), "white")
    ImageDraw.Draw(page).multiline_text(
        (60, 50), "WHERE IS\nTHE CAPTAIN?", fill="black", font=ImageFont.load_default(size=36), align="center"
    )
    ocr = load_ocr()

    bubble = read_box(ocr, page, (50, 40, 330, 150))
    empty = read_box(ocr, page, (50, 250, 330, 380))

    assert (bubble.text, bubble.uncertain) == ("WHERE IS THE CAPTAIN?", False)
    assert (empty.text, empty.uncertain) == ("", True)
