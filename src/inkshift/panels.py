from collections.abc import Sequence
from functools import cache
from io import BytesIO
from pathlib import Path
from threading import Lock

import numpy as np
import onnxruntime
from numpy.typing import NDArray
from PIL import Image

from inkshift.bubbles import fetch_model

# The detector of https://huggingface.co/cedarrapidsboy/inkwell-panel-models, trained on American comics too; AGPL-3.0.
MODEL_URL = (
    "https://huggingface.co/cedarrapidsboy/inkwell-panel-models/resolve/"
    "fa7afba52ba7dc7b0840c7702b767972b5e17a9b/best.onnx"
)
MODEL_SHA256 = "f240e1296efd048126b26ea4ffeddc97d7c3aa667a37e3127c2afc6d5e9b9578"

MODEL_SIZE = 640
MIN_SCORE = 0.3
MAX_OVERLAP = 0.5  # two finds sharing more of their area are one panel
MIN_COVERED = 0.5  # with less of the page in panels, the finds are figures of one large picture
CELLS = 40  # the page is searched for places without a panel on a grid of this many rows and columns
FLAT = 6  # the deviation of brightness in a cell of plain margin
CROSSING = 0.25  # how much of a panel may stick out of its row or column

type Panel = tuple[float, float, float, float]  # left, top, right, bottom as shares of the page

_loading = Lock()


@cache
def _load(model: Path) -> onnxruntime.InferenceSession:
    return onnxruntime.InferenceSession(model, providers=["CPUExecutionProvider"])


def find_panels(data: bytes) -> list[Panel]:
    """Return the panels of a page in reading order; none when the page is one picture. Raises ModelError."""
    with _loading:  # the next pages are asked for at the same time
        session = _load(fetch_model("panels.onnx", MODEL_URL, MODEL_SHA256, "paneli (ok. 12 MB, tylko raz)"))
    with Image.open(BytesIO(data)) as source:
        source.draft("RGB", (2 * MODEL_SIZE, 2 * MODEL_SIZE))  # a large JPEG is decoded smaller, several times faster
        image = source.convert("RGB")
    scale = MODEL_SIZE / max(image.size)
    width, height = round(image.width * scale), round(image.height * scale)
    square = Image.new("RGB", (MODEL_SIZE, MODEL_SIZE), (114, 114, 114))
    square.paste(image.resize((width, height), Image.Resampling.BILINEAR))
    pixels = np.asarray(square, dtype=np.float32).transpose(2, 0, 1)[None] / 255
    [output] = session.run(None, {"images": pixels})
    panels: list[Panel] = []
    for x, y, w, h, score in sorted(output[0].T.tolist(), key=lambda find: -find[4]):
        if score < MIN_SCORE:
            break
        left, right = (min(max(value / width, 0), 1) for value in (x - w / 2, x + w / 2))
        top, bottom = (min(max(value / height, 0), 1) for value in (y - h / 2, y + h / 2))
        panel = (left, top, right, bottom)
        if _area(panel) > 0 and all(_overlap(panel, other) < MAX_OVERLAP for other in panels):
            panels.append(panel)
    cells = np.asarray(image.convert("L").resize((CELLS * 8, CELLS * 8)), dtype=np.float32)
    drawn = cells.reshape(CELLS, 8, CELLS, 8).std(axis=(1, 3)) > FLAT
    return reading_order(add_missed(panels, drawn))


def _area(panel: Panel) -> float:
    return max(panel[2] - panel[0], 0) * max(panel[3] - panel[1], 0)


def _overlap(a: Panel, b: Panel) -> float:
    shared = _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
    return shared / (_area(a) + _area(b) - shared)


def add_missed(panels: Sequence[Panel], drawn: NDArray[np.bool_]) -> list[Panel]:
    """Add the large places with a drawing that no panel covers, so that nothing is passed over; `drawn` is a grid."""
    size = len(drawn)
    free = np.ones_like(drawn)
    for left, top, right, bottom in panels:
        free[round(top * size) : round(bottom * size), round(left * size) : round(right * size)] = False
    if 1 - free.mean() < MIN_COVERED:
        return []
    free &= drawn
    found = list(panels)
    while (place := _largest_place(free)) is not None:
        left, top, right, bottom = place
        free[top:bottom, left:right] = False
        found.append((left / size, top / size, right / size, bottom / size))
    return found


def _largest_place(free: NDArray[np.bool_]) -> tuple[int, int, int, int] | None:
    """Return the largest free rectangle of the grid, if a panel could be there."""
    size = len(free)
    best, place = size * size * 0.05, None
    heights = [0] * size
    for row in range(size):
        heights = [height + 1 if cell else 0 for height, cell in zip(heights, free[row])]
        for left in range(size):
            height = size
            for right in range(left, size):
                height = min(height, heights[right])
                if height < size * 0.1:
                    break
                wide = right + 1 - left
                if wide >= size * 0.2 and wide * height > best:
                    best, place = wide * height, (left, row + 1 - height, right + 1, row + 1)
    return place


def reading_order(panels: Sequence[Panel]) -> list[Panel]:
    """Cut the page into rows, and these into columns, again and again; the panels may overlap a little."""
    for start, end in ((1, 3), (0, 2)):
        cuts = []
        for cut in {panel[side] for panel in panels for side in (start, end)}:
            before = [panel for panel in panels if (panel[start] + panel[end]) / 2 < cut]
            after = [panel for panel in panels if (panel[start] + panel[end]) / 2 >= cut]
            if before and after:
                crossing = [(panel[end] - cut) / (panel[end] - panel[start]) for panel in before]
                crossing += [(cut - panel[start]) / (panel[end] - panel[start]) for panel in after]
                cuts.append((max(crossing), cut, before, after))
        if cuts:
            crossed, _, before, after = min(cuts)
            if crossed <= CROSSING:
                return reading_order(before) + reading_order(after)
    return sorted(panels, key=lambda panel: panel[1] + panel[0] / 2)
