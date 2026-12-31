import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from inkshift.bubbles import Bubble
from inkshift.paint import FONT_PATH, MARGIN, paint_page

BOX = (60, 60, 240, 140)
AREA = (BOX[0] - MARGIN, BOX[1] - MARGIN, BOX[2] + MARGIN, BOX[3] + MARGIN)
BUBBLE = Bubble(BOX, "HELLO THERE", 0.99)


def draw_page(paper: str = "white", ink: str = "black") -> Image.Image:
    page = Image.effect_noise((400, 300), 80).convert("RGB")
    draw = ImageDraw.Draw(page)
    draw.rounded_rectangle((50, 50, 250, 150), radius=8, fill=paper, outline=ink, width=8)
    draw.multiline_text(
        (150, 100), "HELLO\nTHERE", fill=ink, font=ImageFont.truetype(FONT_PATH, 36), anchor="mm", align="center"
    )
    return page


def different(first: Image.Image, second: Image.Image) -> np.ndarray:
    return (np.asarray(first) != np.asarray(second)).any(axis=2)


def test_only_the_letters_change() -> None:
    page = draw_page()
    before = page.copy()

    painted, small, _ = paint_page(page, [(BUBBLE, ".")])

    assert small == []
    assert not different(page, before).any()
    changed = different(painted, before)
    changed[AREA[1] : AREA[3], AREA[0] : AREA[2]] = False
    assert not changed.any()
    # The outline reaches into the crop and must survive there too.
    assert painted.crop((50, 50, 58, 150)).tobytes() == before.crop((50, 50, 58, 150)).tobytes()
    ink = (np.asarray(painted.crop(BOX)) < 128).all(axis=2).sum()
    assert 0 < ink < 0.02 * (np.asarray(before.crop(BOX)) < 128).all(axis=2).sum() + 40


def test_white_letters_stay_white_on_black() -> None:
    painted, _, _ = paint_page(draw_page("black", "white"), [(BUBBLE, "Cześć, żółwiu")])

    colors = np.asarray(painted.crop(BOX))
    assert np.median(colors) == 0
    assert colors.max() == 255


def test_letters_go_from_a_background_that_changes_its_color() -> None:
    page = draw_page()
    pixels = np.asarray(page).copy()
    inside = pixels[58:142, 58:242]  # the outline is around it
    letters = (inside < 128).all(axis=2)
    yellow = np.linspace(-0.5, 1, len(inside)).clip(0)[:, None, None]  # white at the top, then more and more yellow
    paper = 255 - yellow * (5, 55, 175)
    inside[~letters] = np.broadcast_to(paper, inside.shape)[~letters]

    painted, _, touching = paint_page(Image.fromarray(pixels), [(BUBBLE, ".")])

    assert touching == []
    difference = np.abs(np.asarray(painted)[58:142, 58:242] - paper).max(axis=2)
    assert (difference[letters] < 40).mean() > 0.95  # all but the dot


def test_too_long_text_is_reported_and_still_inside() -> None:
    page = draw_page().resize((1600, 3000))
    bubble = Bubble((300, 800, 700, 900), "HELLO", 0.99)

    painted, small, _ = paint_page(page, [(bubble, "bardzo długi tekst " * 20), (BUBBLE, "Hej")])

    assert small == [bubble]
    changed = different(painted, page)
    assert changed[800:900, 300:700].any()
    changed[800 - MARGIN : 900 + MARGIN, 300 - MARGIN : 700 + MARGIN] = False
    changed[AREA[1] : AREA[3], AREA[0] : AREA[2]] = False
    assert not changed.any()


def test_empty_translation_leaves_the_bubble() -> None:
    page = draw_page()

    painted, small, _ = paint_page(page, [(BUBBLE, " ")])

    assert small == []
    assert not different(painted, page).any()


def test_short_translation_is_not_blown_up() -> None:
    page = Image.new("RGB", (400, 300), "white")
    long_english = Bubble(BOX, "THIS IS A RATHER LONG SENTENCE IN A SMALL BUBBLE", 0.99)

    def height(bubble: Bubble) -> int:
        rows = different(paint_page(page, [(bubble, "Nie")])[0], page).any(axis=1)
        return int(rows.sum())

    assert height(long_english) < height(Bubble(BOX, "NO", 0.99)) / 2


def test_text_keeps_away_from_a_round_outline() -> None:
    page = Image.new("RGB", (600, 2800), "gray")  # the legibility limit is 20 px
    oval = (100, 100, 500, 300)
    ImageDraw.Draw(page).ellipse(oval, fill="white", outline="black", width=4)
    bubble = Bubble(oval, "WHERE HAVE YOU BEEN ALL THIS TIME?", 0.99)

    painted, small, touching = paint_page(page, [(bubble, "Gdzie się podziewałeś przez cały ten długi czas?")])

    assert (small, touching) == ([], [])
    letters = different(painted, page)
    assert letters.any()
    around = cv2.dilate(letters.astype(np.uint8), np.ones((3, 3), np.uint8)) == 1
    assert (np.asarray(page)[around] == 255).all()


def test_text_that_must_touch_the_outline_is_reported() -> None:
    page = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(page).line((0, 100, 400, 100), fill="black", width=4)

    painted, small, touching = paint_page(page, [(BUBBLE, "Cześć")])

    assert (small, touching) == ([], [BUBBLE])
    assert different(painted, page).any()


@pytest.mark.parametrize("letter", "ĄĆĘŁŃÓŚŹŻ„”…–")
def test_font_has_polish_characters(letter: str) -> None:
    font = ImageFont.truetype(FONT_PATH, 40)

    assert bytes(font.getmask(letter)) != bytes(font.getmask("\U0010ffff"))
