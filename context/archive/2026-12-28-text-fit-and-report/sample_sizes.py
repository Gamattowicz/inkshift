"""One-off: a sample page with Polish text in several sizes, to pick MIN_FONT_SHARE in the user's own reader."""

import sys
from math import ceil
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw

from inkshift.cbz import encode_page, iter_pages
from inkshift.paint import _area, _draw, _font, _wrap

SHARES = (200, 180, 160, 140, 120, 100)
TEXT = (
    "Wróć tu, słyszysz?! Oni są wszędzie, a ja już dłużej nie będę mógł ich zatrzymać. "
    "Ktoś musi mi pomóc, zanim skończy się dzień. Źle to wygląda!"
).upper()
BLACK = (0, 0, 0)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Użycie: sample_sizes.py <komiks>.cbz <wyjście>.cbz")
    source, target = map(Path, sys.argv[1:])
    if target.exists():
        sys.exit(f"Plik już istnieje: {target}")
    width, height = next(page.image.size for page in iter_pages(source) if page.image is not None)

    page = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(page)
    row = height // len(SHARES)
    label = _font(height // 45)
    for index, share in enumerate(SHARES):
        size = ceil(height / share)  # the smallest whole size that is not reported at this limit
        middle = index * row + row // 2
        draw.text((width // 20, middle), f"1/{share}\n{size} px", fill=BLACK, font=label, anchor="lm")
        text_width = size * 16
        lines = _wrap(TEXT, size, text_width) or []
        text_height = len(lines) * size
        left, top = width * 6 // 10 - text_width // 2, middle - text_height // 2
        box = (left, top, left + text_width, top + text_height)
        pad = size * 2
        outline = (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)
        draw.rounded_rectangle(outline, radius=pad * 2, outline=BLACK, width=max(height // 750, 1))
        area = _area(page, box)
        page.paste(BLACK, area, _draw(lines, size, box, area))
        print(f"1/{share}: {size} px, dymek {outline}")

    suffix, data = encode_page(page)
    with ZipFile(target, "x") as archive:
        archive.writestr(f"1{suffix}", data)
    print(f"Strona {width}x{height}: {target}")


if __name__ == "__main__":
    main()
