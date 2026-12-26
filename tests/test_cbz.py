from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from PIL import Image

from inkshift.cbz import CbzError, iter_pages


def png() -> bytes:
    buffer = BytesIO()
    Image.effect_noise((64, 64), 50).save(buffer, "PNG")
    return buffer.getvalue()


def make_cbz(path: Path, files: dict[str, bytes]) -> Path:
    with ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return path


def test_natural_order_also_in_folders(tmp_path: Path) -> None:
    names = ["ch10/1.png", "ch2/10.png", "ch2/2.png", "ch2/Page 1.PNG"]
    comic = make_cbz(tmp_path / "a.cbz", {name: png() for name in names})

    pages = list(iter_pages(comic))

    assert [page.name for page in pages] == ["ch2/2.png", "ch2/10.png", "ch2/Page 1.PNG", "ch10/1.png"]
    assert [(page.number, page.total) for page in pages] == [(1, 4), (2, 4), (3, 4), (4, 4)]
    assert all(page.image is not None and page.image.mode == "RGB" for page in pages)


def test_skips_everything_but_pages(tmp_path: Path) -> None:
    files = {
        "ComicInfo.xml": b"<x/>",
        ".hidden.png": png(),
        "__MACOSX/._1.png": b"x",
        "__MACOSX\\1.png": b"x",
        "./1.png": png(),
    }
    comic = make_cbz(tmp_path / "a.cbz", files)

    assert [page.name for page in iter_pages(comic)] == ["./1.png"]


def test_damaged_page_does_not_stop_the_rest(tmp_path: Path) -> None:
    whole = png()
    files = {"1.png": whole, "2.png": whole[: len(whole) // 2], "3.png": whole}
    comic = make_cbz(tmp_path / "a.cbz", files)

    assert [page.image is None for page in iter_pages(comic)] == [False, True, False]


def test_original_is_untouched(tmp_path: Path) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png()})
    before = comic.read_bytes()

    list(iter_pages(comic))

    assert comic.read_bytes() == before
    assert list(tmp_path.iterdir()) == [comic]


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("missing.cbz", None, "Nie znaleziono"),
        ("broken.cbz", b"not a zip", "poprawny plik CBZ"),
        ("a.cbr", b"Rar!", "tylko pliki CBZ"),
        ("a.PDF", b"%PDF", "tylko pliki CBZ"),
    ],
)
def test_unusable_file(tmp_path: Path, name: str, content: bytes | None, message: str) -> None:
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)

    with pytest.raises(CbzError, match=message):
        next(iter_pages(path))


def test_archive_without_images(tmp_path: Path) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"readme.txt": b"x"})

    with pytest.raises(CbzError, match="żadnych obrazów"):
        next(iter_pages(comic))
