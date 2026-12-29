from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from PIL import Image

from inkshift import cbz
from inkshift.cbz import CbzError, check_writable, encode_page, iter_pages, page_sizes, read_page, read_report, save_comic


def png(size: tuple[int, int] = (64, 64)) -> bytes:
    buffer = BytesIO()
    Image.effect_noise(size, 50).save(buffer, "PNG")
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


def test_cmyk_page_with_broken_profile_is_still_read(tmp_path: Path) -> None:
    buffer = BytesIO()
    Image.new("CMYK", (32, 32), (0, 255, 0, 0)).save(buffer, "JPEG", icc_profile=b"not a profile")
    comic = make_cbz(tmp_path / "a.cbz", {"1.jpg": buffer.getvalue()})

    [page] = iter_pages(comic)

    assert page.image is not None and page.image.mode == "RGB"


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


def test_sizes_and_bytes_follow_the_page_order(tmp_path: Path) -> None:
    files = {"10.png": png((8, 4)), "2.PNG": png((3, 5)), "3.png": b"x"}
    comic = make_cbz(tmp_path / "a.cbz", files)

    assert page_sizes(comic) == [(3, 5), None, (8, 4)]
    assert [read_page(comic, number) for number in (1, 2, 3)] == [
        (".png", files["2.PNG"]),
        (".png", b"x"),
        (".png", files["10.png"]),
    ]
    for number in (0, 4):
        with pytest.raises(CbzError, match="Nie ma strony"):
            read_page(comic, number)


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
        ("renamed.cbz", b"Rar!\x1a\x07\x00 rest", "To jest plik CBR z rozszerzeniem .cbz"),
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


def test_saves_every_page_in_order(tmp_path: Path) -> None:
    files = {"b/2.png": png(), "ComicInfo.xml": b"<x/>", "b/10.jpg": png(), "b/1.png": png()[:200]}
    comic = make_cbz(tmp_path / "a.cbz", files)
    with ZipFile(comic, "a") as archive:
        archive.writestr("b/3.png", files["b/2.png"], ZIP_DEFLATED)
    before = comic.read_bytes()
    page = Image.effect_noise((50, 70), 90).convert("RGB")

    result = save_comic(comic, {"b/10.jpg": encode_page(page)})

    assert result == tmp_path / "a-PL.cbz"
    assert comic.read_bytes() == before
    assert sorted(tmp_path.iterdir()) == [result, comic]
    with ZipFile(result) as archive:
        assert archive.namelist() == ["b/2.png", "ComicInfo.xml", "b/10.webp", "b/1.png", "b/3.png"]
        assert archive.read("ComicInfo.xml") == b"<x/>"
        assert archive.read("b/1.png") == files["b/1.png"]
        assert archive.read("b/2.png") == archive.read("b/3.png") == files["b/2.png"]
    saved = {page.name: page.image for page in iter_pages(result)}
    image = saved["b/10.webp"]
    assert image is not None and image.tobytes() == page.tobytes()


def test_report_travels_with_the_comic(tmp_path: Path) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), cbz.REPORT_NAME: b"someone else's"})

    with_report, without = save_comic(comic, {}, b"ours"), save_comic(comic, {})

    assert (read_report(with_report), read_report(without)) == (b"ours", None)
    assert [page.name for page in iter_pages(with_report)] == ["1.png"]
    assert read_report(tmp_path / "nie-ma.cbz") is None


def test_oversized_report_is_ignored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cbz, "MAX_REPORT_SIZE", 3)

    assert read_report(make_cbz(tmp_path / "a.cbz", {cbz.REPORT_NAME: b"1234"})) is None


def test_archive_comment_is_kept(tmp_path: Path) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png()})
    with ZipFile(comic, "a") as archive:
        archive.comment = b'{"ComicBookInfo/1.0": {}}'

    with ZipFile(save_comic(comic, {})) as result:
        assert result.comment == b'{"ComicBookInfo/1.0": {}}'


def test_clashing_names_keep_all_pages_in_order(tmp_path: Path) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.jpg": png(), "1.png": png(), "1.WEBP": png(), "2.webp": png()})
    page = encode_page(Image.new("RGB", (5, 5)))

    result = save_comic(comic, {"1.jpg": page, "1.png": page, "2.webp": page})

    assert [page.name for page in iter_pages(result)] == ["1.jpg.webp", "1.png.webp", "1.WEBP", "2.webp"]


def test_page_unreadable_in_the_archive_becomes_blank(tmp_path: Path) -> None:
    data = png()
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": data, "2.png": png()})
    comic.write_bytes(comic.read_bytes().replace(data, data[:-1] + b"x"))  # the checksum no longer matches

    assert [page.image is None for page in iter_pages(comic)] == [True, False]
    pages = list(iter_pages(save_comic(comic, {})))

    assert [page.name for page in pages] == ["1.webp", "2.png"]
    assert pages[0].image is not None and pages[0].image.getcolors() == [(1_500_000, (255, 255, 255))]


def test_existing_result_is_never_overwritten(tmp_path: Path) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png()})
    (tmp_path / "a-PL.cbz").write_bytes(b"mine")

    assert save_comic(comic, {}).name == "a-PL (2).cbz"
    assert save_comic(comic, {}).name == "a-PL (3).cbz"
    assert (tmp_path / "a-PL.cbz").read_bytes() == b"mine"


@pytest.mark.parametrize("broken", ["ZipFile.writestr", "os.replace"])
def test_failed_save_leaves_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: str) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png()})

    def fail(*args: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(f"inkshift.cbz.{broken}", fail)

    with pytest.raises(CbzError, match="disk full"):
        save_comic(comic, {})
    assert list(tmp_path.iterdir()) == [comic]


def test_folder_without_write_access(tmp_path: Path) -> None:
    check_writable(tmp_path / "a.cbz")
    assert list(tmp_path.iterdir()) == []

    with pytest.raises(CbzError, match="Nie można zapisać"):
        check_writable(tmp_path / "nie-ma" / "a.cbz")


def test_metadata_and_very_long_pages() -> None:
    page = Image.new("RGB", (4, 4))
    rgb, cmyk = b"\0" * 16 + b"RGB " + b"\0" * 108, b"\0" * 16 + b"CMYK" + b"\0" * 108
    page.info = {"exif": b"Exif\0\0II*\0\x08\0\0\0\0\0\0\0\0\0", "icc_profile": rgb}

    with Image.open(BytesIO(encode_page(page)[1])) as saved:
        assert saved.info["icc_profile"] == rgb
        assert "exif" in saved.info
    page.info["icc_profile"] = cmyk
    with Image.open(BytesIO(encode_page(page)[1])) as saved:
        assert "icc_profile" not in saved.info
    assert encode_page(Image.new("RGB", (1, cbz.MAX_WEBP_SIDE + 1)))[0] == ".png"
