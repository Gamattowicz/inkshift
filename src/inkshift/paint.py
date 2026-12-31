from bisect import bisect_left
from collections.abc import Sequence
from functools import lru_cache
from math import ceil
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFont

from inkshift.bubbles import Box, Bubble

FONT_PATH = Path(__file__).with_name("ComicNeue-Bold.ttf")
MARGIN = 6  # the detector's box can cut the outer edges of letters
MIN_DIFFERENCE = 40  # in any channel; smaller differences count as background
FITTING_STEPS = 12
MIN_GAIN = 1.3  # of 808 real bubbles, those with a change of color gain at least 1.58 and the others at most 1.15
# Of the page height: the smallest size the user reads comfortably with the whole page fitted to the screen,
# picked on a sample page on 2026-12-28 (22 px on a 3056 px page).
MIN_FONT_SHARE = 1 / 140
WRAP_WIDTHS = (100, 90, 80, 70, 60)  # percent of the box; narrower lines keep away from the corners of round bubbles

type Color = tuple[int, ...]
type Pixels = NDArray[Any]


@lru_cache
def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size)


def _area(image: Image.Image, box: Box) -> Box:
    left, top, right, bottom = box
    return (
        max(left - MARGIN, 0),
        max(top - MARGIN, 0),
        min(right + MARGIN, image.width),
        min(bottom + MARGIN, image.height),
    )


def _find_background(pixels: Pixels) -> Pixels:
    """Return the crop without letters and artwork: its most common color, or a smooth change of color
    when that explains clearly more of the crop, as in a caption that goes from white to yellow.
    """
    codes = (pixels // 16).astype(np.int32) @ np.array([256, 16, 1])
    flat = np.median(pixels[codes == np.bincount(codes.ravel()).argmax()], axis=0)
    height, width = pixels.shape[:2]
    background = np.broadcast_to(flat, pixels.shape)
    near = near_flat = np.abs(pixels - flat).max(axis=2) <= MIN_DIFFERENCE

    # A quadratic surface in each channel, fitted to the pixels near it, reaches further with every step.
    # ponytail: starts from the most common color, which is the ink when heavy letters lie on a background without
    # any flat part; none of 808 real bubbles was like that, start from the second color too if one turns up
    y, x = np.mgrid[-1 : 1 : height * 1j, -1 : 1 : width * 1j]
    terms = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=2)
    for _ in range(FITTING_STEPS):
        chosen = terms[near]
        surface = terms @ np.linalg.lstsq(chosen.T @ chosen, chosen.T @ pixels[near].astype(float), rcond=None)[0]
        near = np.abs(pixels - surface).max(axis=2) <= MIN_DIFFERENCE
    if near.sum() > MIN_GAIN * near_flat.sum():
        background = surface.clip(0, 255)
    return background.astype(np.uint8)


def _find_letters(pixels: Pixels) -> tuple[Pixels, Pixels, Pixels, Color]:
    """Return two masks of one crop, its background and the color of the letters. The masks say what to paint over
    and where a letter would touch the outline or artwork.
    """
    background = _find_background(pixels)
    difference = np.abs(pixels.astype(np.int16) - background).max(axis=2)
    marks = (difference > MIN_DIFFERENCE).astype(np.uint8)

    # Whatever touches the edge of the crop is the bubble's outline or artwork, not a letter.
    _, labels, stats, _ = cv2.connectedComponentsWithStats(marks)
    left, top, width, height = stats[:, :4].T
    inside = (left > 0) & (top > 0) & (left + width < marks.shape[1]) & (top + height < marks.shape[0])
    inside[0] = False  # label 0 is the background
    letters = inside[labels]
    kept = ((marks == 1) & ~letters).astype(np.uint8)
    grown = cv2.dilate(letters.astype(np.uint8), np.ones((7, 7), np.uint8))
    outline = cv2.dilate(kept, np.ones((3, 3), np.uint8)) == 1  # with the pixels right next to it
    mask = (grown == 1) & ~outline

    if letters.any():
        strongest = letters & (difference >= np.quantile(difference[letters], 0.75))
        ink = np.median(pixels[strongest], axis=0)
    else:
        ink = np.full(3, 0 if background.mean() > 127 else 255)
    return mask, outline, background, tuple(map(int, ink))


def _wrap(text: str, size: int, width: int) -> list[str] | None:
    """Break the text into lines, or return None when a single word is too wide."""
    font = _font(size)
    lines: list[str] = []
    for word in text.split():
        if font.getlength(word) > width:
            return None
        if lines and font.getlength(f"{lines[-1]} {word}") <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


def _largest_size(text: str, box: Box) -> int:
    width, height = box[2] - box[0], box[3] - box[1]

    def too_big(size: int) -> bool:
        lines = _wrap(text, size, width)
        return lines is None or len(lines) * size > height

    return max(bisect_left(range(1, height + 1), True, key=too_big), 1)


def _draw(lines: Sequence[str], size: int, box: Box, area: Box) -> Image.Image:
    """Return a mask of the crop with the lines centred in the box; it cannot spill onto the artwork around."""
    letters = Image.new("L", (area[2] - area[0], area[3] - area[1]))
    draw = ImageDraw.Draw(letters)
    font = _font(size)
    center = (box[0] + box[2]) / 2 - area[0]
    middle = (box[1] + box[3]) / 2 - area[1]
    baseline = middle - (len(lines) - 1) * size / 2 - font.getbbox("H", anchor="ls")[1] / 2
    for number, line in enumerate(lines):
        draw.text((center, baseline + number * size), line, fill=255, font=font, anchor="ms")
    return letters


def _fit(
    text: str, box: Box, area: Box, outline: Pixels, largest: int, smallest: int
) -> tuple[int, Image.Image, bool]:
    """Return the font size, the drawn letters and whether they touch the outline.

    Lines get narrower before the font gets smaller. When no legible size avoids the outline,
    the text stays at the largest size.
    """
    width, height = box[2] - box[0], box[3] - box[1]
    for size in range(largest, smallest - 1, -1):
        for percent in WRAP_WIDTHS:
            lines = _wrap(text, size, width * percent // 100)
            if lines is None or len(lines) * size > height:
                break  # narrower lines would only take more room
            letters = _draw(lines, size, box, area)
            if not np.asarray(letters)[outline].any():
                return size, letters, False
    letters = _draw(_wrap(text, largest, width) or [text], largest, box, area)
    return largest, letters, bool(np.asarray(letters)[outline].any())


def paint_page(
    image: Image.Image, texts: Sequence[tuple[Bubble, str]]
) -> tuple[Image.Image, list[Bubble], list[Bubble]]:
    """Return a copy of an RGB page with Polish text, the bubbles whose font is below the legible size,
    and the bubbles whose text touches the outline or artwork.

    A bubble with an empty translation stays in English.
    """
    page = image.copy()
    smallest = ceil(image.height * MIN_FONT_SHARE)
    texts = [(bubble, polish.upper()) for bubble, polish in texts if polish.strip()]

    # Crops of neighbours can overlap, so all letters go before any Polish text is written.
    # The outlines come from the original too: on the page being painted, a neighbour's text would count as one.
    crops: list[tuple[Box, Pixels, Color]] = []
    for bubble, _ in texts:
        area = _area(image, bubble.box)
        mask, outline, background, ink = _find_letters(np.asarray(image.crop(area)))
        page.paste(Image.fromarray(background), area, Image.fromarray(mask))
        crops.append((area, outline, ink))

    small: list[Bubble] = []
    touching: list[Bubble] = []
    for (bubble, polish), (area, outline, ink) in zip(texts, crops):
        # Matching the English size keeps short translations from being blown up.
        limit = max(_largest_size(bubble.text.upper(), bubble.box), smallest)
        largest = min(_largest_size(polish, bubble.box), limit)
        size, letters, touches = _fit(polish, bubble.box, area, outline, largest, smallest)
        page.paste(ink, area, letters)
        if size < smallest:
            small.append(bubble)
        if touches:
            touching.append(bubble)
    return page, small, touching
