import subprocess
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from PIL import Image

from inkshift import cbz
from inkshift.cbz import _seven_zip as real_seven_zip  # before the autouse fixture hides it
from inkshift.cbz import (
    ArchiveError,
    CbzError,
    check_writable,
    encode_page,
    iter_pages,
    native_path,
    page_sizes,
    read_page,
    read_report,
    save_comic,
)

RAR, SEVEN_ZIP = b"Rar!\x1a\x07\x00", b"7z\xbc\xaf\x27\x1c"


def png(size: tuple[int, int] = (64, 64)) -> bytes:
    buffer = BytesIO()
    Image.effect_noise(size, 50).save(buffer, "PNG")
    return buffer.getvalue()


def make_cbz(path: Path, files: dict[str, bytes]) -> Path:
    with ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return path


def make_archive(path: Path, files: dict[str, bytes], header: bytes = RAR) -> Path:
    """A stand-in for a RAR or 7z archive: its first bytes, then a ZIP that fake_7z unpacks."""
    buffer = BytesIO()
    make_cbz(buffer, files)  # type: ignore[arg-type]
    path.write_bytes(header + buffer.getvalue())
    return path


@pytest.fixture
def fake_7z(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Stand in for 7-Zip; returns the archives it unpacked."""
    unpacked: list[Path] = []

    def unpack(archive: Path, folder: Path, format: str) -> None:
        unpacked.append(archive)
        with ZipFile(archive) as stand_in:  # ZipFile skips the header in front
            stand_in.extractall(folder)

    monkeypatch.setattr("inkshift.cbz._unpack", unpack)
    return unpacked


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
        ("renamed.cbz", b"Rar!\x1a\x07\x00 rest", "Do otwarcia pliku CBR potrzebny jest 7-Zip"),
        ("a.cbr", b"7z\xbc\xaf", "Do otwarcia pliku CB7 potrzebny jest 7-Zip"),
        ("a.PDF", b"%PDF", "plik PDF; ten format jeszcze nie działa"),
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


@pytest.mark.parametrize(("name", "header"), [("a.cbz", RAR), ("a.cbr", RAR), ("a.CBR", SEVEN_ZIP), ("a.cbz", SEVEN_ZIP)])
def test_rar_and_7z_are_read_whatever_the_extension(tmp_path: Path, fake_7z: list[Path], name: str, header: bytes) -> None:
    files = {"x/10.png": png((8, 4)), "x/2.png": png((3, 5)), "ComicInfo.xml": b"<x/>"}
    comic = make_archive(tmp_path / name, files, header)
    before = comic.read_bytes()

    assert [page.name for page in iter_pages(comic)] == ["x/2.png", "x/10.png"]
    assert page_sizes(comic) == [(3, 5), (8, 4)]
    assert read_page(comic, 2) == (".png", files["x/10.png"])
    assert fake_7z == [comic]  # unpacked once
    assert comic.read_bytes() == before and list(tmp_path.iterdir()) == [comic]


def test_few_unpacked_comics_are_kept(tmp_path: Path, fake_7z: list[Path]) -> None:
    a, b, c = (make_archive(tmp_path / f"{name}.cbr", {"1.png": png()}) for name in "abc")

    for comic in (a, b, a, c, b):  # c pushes out b, the one used longest ago
        read_page(comic, 1)
    assert fake_7z == [a, b, c, b]

    fake_7z.clear()
    for _ in range(2):
        read_page(c, 1, keep=False)  # c is still kept: a cover reads it from memory
        read_page(a, 1, keep=False)  # a is not, and a cover does not keep it
    assert fake_7z == [a, a]
    make_archive(b, {"1.png": png(), "2.png": png()})
    assert len(page_sizes(b)) == 2  # a changed file is unpacked again


def test_pages_asked_for_at_once_unpack_once(tmp_path: Path, fake_7z: list[Path]) -> None:
    comic = make_archive(tmp_path / "a.cbr", {f"{number}.png": png() for number in range(1, 9)})

    with ThreadPoolExecutor(8) as pool:
        pages = list(pool.map(lambda number: read_page(comic, number), range(1, 9)))

    assert len(pages) == 8 and fake_7z == [comic]


def test_polish_version_of_a_rar_is_a_cbz(tmp_path: Path, fake_7z: list[Path]) -> None:
    files = {"1.png": png(), "ComicInfo.xml": b"<x/>", "2.png": png()}
    comic = make_archive(tmp_path / "a.cbr", files)
    before = comic.read_bytes()

    result = save_comic(comic, {"2.png": encode_page(Image.new("RGB", (5, 5), "red"))}, b"{}")

    assert result == tmp_path / "a-PL.cbz"
    with ZipFile(result) as archive:
        assert archive.namelist() == ["1.png", "2.webp", "ComicInfo.xml", "inkshift-report.json"]
        assert archive.read("1.png") == files["1.png"]
    assert comic.read_bytes() == before and set(tmp_path.iterdir()) == {comic, result}


def stand_in_program(tmp_path: Path, script: str) -> str:
    program = tmp_path / "7z"
    program.write_text(f"#!/bin/sh\n{script}\n")
    program.chmod(0o755)
    return str(program)


@pytest.mark.parametrize(
    ("script", "message"),
    [
        ('echo "$@" > "$(dirname "$0")/args"; cat; exit 2', "może jest uszkodzony, zaszyfrowany"),
        ("exit 1", "żadnych obrazów"),  # a warning, but nothing unpacked
        ("sleep 5", "nie rozpakował pliku CBR w 0.2 s"),
    ],
)
def test_7zip_failure_is_explained(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str, message: str) -> None:
    program = stand_in_program(tmp_path, script)
    monkeypatch.setattr("inkshift.cbz._seven_zip", lambda: program)
    monkeypatch.setattr("inkshift.cbz.UNPACK_TIMEOUT", 0.2)
    comic = make_archive(tmp_path / "a.cbz", {"1.png": png()})

    with pytest.raises(ArchiveError, match=message) as raised:
        read_page(comic, 1)

    if "obrazów" not in message:
        assert raised.value.format == "CBR"
    if (tmp_path / "args").exists():  # no keyboard, and a made-up password instead of a question
        assert (tmp_path / "args").read_text().split()[:3] == ["x", "-y", "-pinkshift"]


def test_real_7zip_reads_and_saves(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    program = real_seven_zip()
    if program is None:
        pytest.skip("7-Zip is not installed")
    monkeypatch.setattr("inkshift.cbz._seven_zip", lambda: program)
    pages = tmp_path / "strony"
    pages.mkdir()
    files = {"strona ż 2.png": png(), "strona ż 10.png": png()}
    for name, data in files.items():
        (pages / name).write_bytes(data)
    comic = tmp_path / "a.cbz"
    subprocess.run([program, "a", "-t7z", "-bso0", native_path(program, comic), *files], cwd=pages, check=True)

    assert [read_page(comic, number)[1] for number in (1, 2)] == [files["strona ż 2.png"], files["strona ż 10.png"]]
    with ZipFile(save_comic(comic, {})) as result:
        assert sorted(result.namelist()) == sorted(files)
