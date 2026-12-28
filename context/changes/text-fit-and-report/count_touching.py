"""One-off: count the bubbles whose Polish text touches the outline or artwork. Prints numbers only."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

from inkshift.bubbles import BubbleReader, drop_duplicates, reading_order
from inkshift.cbz import iter_pages
from inkshift.paint import _area, _find_letters


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Użycie: count_touching.py <oryginał>.cbz <wynik>.cbz")
    originals, results = (iter_pages(Path(name)) for name in sys.argv[1:])
    reader = BubbleReader()
    total = 0
    touching: list[str] = []
    for before, after in zip(originals, results, strict=True):
        if before.image is None or after.image is None or before.image.tobytes() == after.image.tobytes():
            continue
        # The same order as in the report, so the numbers match it.
        boxes = reading_order(drop_duplicates(reader._detect(before.image)))
        total += len(boxes)
        areas = [_area(before.image, box) for box in boxes]
        # Crops of neighbours overlap, so the page is first cleaned as paint_page does it. What differs from
        # the clean page is Polish text, and the English letters of a neighbour no longer look like an outline.
        clean = before.image.copy()
        for area in areas:
            old, new = (np.asarray(image.crop(area)) for image in (before.image, after.image))
            mask, _, background, _ = _find_letters(old)
            if (new != old)[mask].any():  # bubbles left in English were not painted over
                clean.paste(background, area, Image.fromarray(mask))
        for number, area in enumerate(areas, start=1):
            empty, new = (np.asarray(image.crop(area)) for image in (clean, after.image))
            _, outline, _, _ = _find_letters(empty)
            if (new != empty).any(axis=2)[outline].any():
                touching.append(f"strona {before.number}, dymek {number}")
    print(f"Dymki: {total}\nDymki ze stykiem: {len(touching)}")
    for place in touching:
        print(f"  - {place}")


if __name__ == "__main__":
    main()
