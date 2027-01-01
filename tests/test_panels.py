from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from inkshift import panels
from inkshift.panels import Panel, add_missed, find_panels, reading_order


def test_reading_order() -> None:
    wide, tall, top, bottom = (0.0, 0.0, 1.0, 0.32), (0.0, 0.3, 0.5, 1.0), (0.48, 0.31, 1.0, 0.6), (0.5, 0.62, 1.0, 1.0)

    assert reading_order([bottom, top, tall, wide]) == [wide, tall, top, bottom]


def test_a_drawing_without_a_panel_is_added() -> None:
    drawn = np.ones((40, 40), dtype=np.bool_)
    drawn[:, 38:] = False  # a margin
    found: list[Panel] = [(0, 0, 1, 0.3), (0, 0.3, 1, 0.6)]

    assert add_missed(found, drawn) == [*found, (0, 0.6, 0.95, 1)]
    assert add_missed([(0.4, 0.4, 0.6, 0.6)], drawn) == []  # a figure of one large picture


def test_boxes_of_the_model_become_shares_of_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    class Session:
        def run(self, outputs: None, inputs: dict[str, np.ndarray]) -> list[np.ndarray]:
            assert inputs["images"].shape == (1, 3, 640, 640)
            finds = [(160, 480, 320, 320, 0.8), (160, 160, 320, 320, 0.9), (160, 165, 320, 320, 0.5), (50, 50, 60, 60, 0.1)]
            return [np.array(finds, dtype=np.float32).T[None]]

    monkeypatch.setattr(panels, "fetch_model", lambda *args: Path("model"))
    monkeypatch.setattr(panels, "_load", lambda model: Session())
    page = BytesIO()
    Image.new("RGB", (500, 1000)).save(page, "PNG")

    assert find_panels(page.getvalue()) == [(0, 0, 1, 0.5), (0, 0.5, 1, 1)]
