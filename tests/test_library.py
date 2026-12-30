import hashlib
import os
import subprocess
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

import inkshift.cbz
from inkshift.cbz import REPORT_NAME, ArchiveError
from inkshift.library import (
    Folders,
    Languages,
    LibraryError,
    PickerError,
    Progress,
    cache_dir,
    count_findings,
    cover,
    display_title,
    list_comics,
    list_dirs,
    pick_folder,
    thumbnail,
)
from test_cbz import fake_7z, make_archive, make_cbz, png

__all__ = ["fake_7z"]


def test_original_is_joined_with_its_newest_polish_version(tmp_path: Path) -> None:
    (tmp_path / "seria").mkdir()
    (tmp_path / ".inkshift-x").mkdir()
    names = [
        *["a 10.cbz", "a 2.cbz", "a 2-PL.cbz", "a 2-PL (2).cbz", "seria/a 2.CBZ", "seria/b-PL.cbz"],
        *["seria/c.03.TRANSL.POLiSH.Comic.cbz", "seria/Polishing.cbz"],
    ]
    for age, name in enumerate([*names, ".inkshift-x/comic.cbz", "notatki.txt"]):
        (tmp_path / name).touch()
        os.utime(tmp_path / name, (1000 - age, 1000 - age))  # a 2-PL.cbz is newer than a 2-PL (2).cbz

    found = {
        Path(comic.id).relative_to(tmp_path).as_posix(): (
            comic.title,
            {language: path.name for language, path in comic.versions.items()},
            comic.subfolder,
        )
        for comic in list_comics([tmp_path])
    }

    assert found == {
        "a 2.cbz": ("a 2", {"pl": "a 2-PL.cbz", "en": "a 2.cbz"}, ""),
        "a 10.cbz": ("a 10", {"en": "a 10.cbz"}, ""),
        "seria/a 2.CBZ": ("a 2", {"en": "a 2.CBZ"}, "seria"),
        "seria/b-PL.cbz": ("b", {"pl": "b-PL.cbz"}, "seria"),
        "seria/c.03.TRANSL.POLiSH.Comic.cbz": ("c 03", {"pl": "c.03.TRANSL.POLiSH.Comic.cbz"}, "seria"),
        "seria/Polishing.cbz": ("Polishing", {"en": "Polishing.cbz"}, "seria"),
    }
    assert list(found) == [
        "a 2.cbz",
        "a 10.cbz",
        "seria/a 2.CBZ",
        "seria/b-PL.cbz",
        "seria/c.03.TRANSL.POLiSH.Comic.cbz",
        "seria/Polishing.cbz",
    ]


@pytest.mark.parametrize(
    ("stem", "title"),
    [
        ("Amazing Spider-Man 1006 (2027) (Digital) (Shan-Empire)", "Amazing Spider-Man 1006 (2027)"),
        ("Dark.Avengers.03.TRANSL.POLiSH.Comic.eBook-OokamiReunion", "Dark Avengers 03"),
        ("Avengers The Initiative #03 [OokamiTranslations][05v2](PL) (1)", "Avengers The Initiative #03 (1)"),
        ("X-Men.Original.Sin.(02z06).TRANSL.POLiSH.Comic.eBook-911Comics©(030)", "X-Men Original Sin (02z06)"),
        ("Scarlet.Spider.v2.12.1.Transl.Polish.Comic.eBook", "Scarlet Spider v2 12.1"),
        ("Miles.Morales-Spider-Man.#01.PL.TranslacjeTKT", "Miles Morales-Spider-Man #01"),
        ("Ultimate Thor 3 pl ( Recwind&Pogan)", "Ultimate Thor 3"),
        ("S.H.I.E.L.D. 001 (2015)", "S.H.I.E.L.D. 001 (2015)"),
        ("1 Ultimates v3 #1-MStranslations", "1 Ultimates v3 #1"),
        ("[911Comics]", "[911Comics]"),  # nothing else is left
    ],
)
def test_title_leaves_out_the_tags_of_the_release(stem: str, title: str) -> None:
    assert display_title(stem) == title


def test_language_comes_from_the_name_or_is_set_by_hand(tmp_path: Path) -> None:
    for name in ("a (PL).cbr", "b [Grupa].cbr", "c.cb7", "g [911Comics ©](067).cbr", "h #1-MStranslations.cbr", "Plan 9.cbz", "d-PL.cbz", "e.Polish.cbz", "f.cbz", "f-PL.cbz"):
        (tmp_path / name).touch()
    languages = Languages()
    found = lambda: {Path(comic.id).name: comic for comic in list_comics([tmp_path], Languages().marked)}
    shown = lambda: {name: "".join(comic.versions) for name, comic in found().items()}
    names = {"a (PL).cbr": "pl", "b [Grupa].cbr": "en", "c.cb7": "en", "g [911Comics ©](067).cbr": "pl", "h #1-MStranslations.cbr": "pl", "Plan 9.cbz": "en", "d-PL.cbz": "pl", "e.Polish.cbz": "pl", "f.cbz": "plen"}
    assert shown() == names
    # Not our own translation, a certain name or a pair.
    assert [name for name, comic in found().items() if not languages.changeable(comic)] == ["d-PL.cbz", "e.Polish.cbz", "f.cbz"]

    languages.set(str(tmp_path / "b [Grupa].cbr"), "pl")
    languages.set(str(tmp_path / "a (PL).cbr"), "en")
    assert shown() == names | {"b [Grupa].cbr": "pl", "a (PL).cbr": "en"}  # kept on the disk
    assert languages.changeable(found()["b [Grupa].cbr"])
    languages.set(str(tmp_path / "b [Grupa].cbr"), "en")
    languages.set(str(tmp_path / "a (PL).cbr"), "pl")
    assert shown() == names and Languages().marked == {}  # as the names say, so there is nothing to keep


def test_comics_lie_in_the_order_of_their_numbers(tmp_path: Path) -> None:
    for name in ("a #03 (1).cbz", "a #03.cbz", "a 679.1.cbz", "a 679.cbr", "a 680.cbz"):
        (tmp_path / name).touch()
    assert [Path(comic.id).name for comic in list_comics([tmp_path])] == ["a #03.cbz", "a #03 (1).cbz", "a 679.cbr", "a 679.1.cbz", "a 680.cbz"]


def test_the_order_does_not_depend_on_how_the_name_is_written(tmp_path: Path) -> None:
    names = ["02-Hulk 106", "03-Hulk 11", "Punisher.v7.10.Transl.Polish.Comic.eBook-CFC", "Punisher.v.7#11.TRANSL.POLiSH.Comic.eBook", "Punisher vol 7 #12", "Punisher.v7.13", "Thor 1 pl", "Thor 2 pl", "Thor  3 pl"]
    for name in reversed(names):
        (tmp_path / f"{name}.cbr").touch()
    assert [Path(comic.id).stem for comic in list_comics([tmp_path])] == names


def test_same_file_name_in_two_folders_gives_two_comics(tmp_path: Path) -> None:
    first, second = tmp_path / "1", tmp_path / "2"
    for folder in (first, second):
        folder.mkdir()
        (folder / "a.cbz").touch()

    comics = list_comics([first, tmp_path / "odlaczony", second])

    assert [(comic.id, comic.folder) for comic in comics] == [
        (str(first / "a.cbz"), first),
        (str(second / "a.cbz"), second),
    ]


def test_folders_are_saved_in_order(tmp_path: Path) -> None:
    first, second = tmp_path / "1", tmp_path / "2"
    first.mkdir()
    second.mkdir()
    folders = Folders()

    folders.add(second)
    folders.add(first)
    folders.add(first / ".." / "1")  # the same folder again

    assert folders.paths() == Folders().paths() == [second.resolve(), first.resolve()]
    folders.remove(second.resolve())
    assert Folders().paths() == [first.resolve()]
    assert second.is_dir()  # only forgotten


def test_nested_or_missing_folders_are_refused(tmp_path: Path) -> None:
    (tmp_path / "seria" / "tom").mkdir(parents=True)
    folders = Folders()
    folders.add(tmp_path / "seria")

    with pytest.raises(LibraryError, match="leży w folderze"):
        folders.add(tmp_path / "seria" / "tom")
    with pytest.raises(LibraryError, match="zawiera folder"):
        folders.add(tmp_path)
    with pytest.raises(LibraryError, match="Nie znaleziono folderu"):
        folders.add(tmp_path / "nie-ma")
    assert folders.paths() == [(tmp_path / "seria").resolve()]


@pytest.mark.parametrize("content", ["{", '{"a": 1}', "[1, null]", ""])
def test_damaged_list_of_folders_is_empty(content: str) -> None:
    folders = Folders()
    folders.file.parent.mkdir(parents=True)
    folders.file.write_text(content)

    assert folders.paths() == []


def test_dirs_are_listed_without_hidden_ones_and_files(tmp_path: Path) -> None:
    for name in ("seria 10", "seria 2", ".ukryty"):
        (tmp_path / name).mkdir()
    (tmp_path / "a.cbz").touch()

    assert list_dirs(tmp_path) == (tmp_path.resolve(), tmp_path.resolve().parent, ["seria 2", "seria 10"])
    assert list_dirs(Path("/"))[1] is None
    with pytest.raises(LibraryError, match="Nie można otworzyć"):
        list_dirs(tmp_path / "nie-ma")


def test_windows_path_of_the_picked_folder_is_converted(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    outputs = {"powershell.exe": "C:\\Komiksy\\Żółw\r\n", "wslpath": "/mnt/c/Komiksy/Żółw\n"}

    def run(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, outputs[command[0]], "")

    monkeypatch.setattr("subprocess.run", run)
    assert pick_folder() == Path("/mnt/c/Komiksy/Żółw")
    assert calls[1] == ["wslpath", "-u", "C:\\Komiksy\\Żółw"]

    outputs["powershell.exe"] = "\r\n"  # cancelled
    assert pick_folder() is None


def test_missing_windows_dialog_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(command: list[str], **options: Any) -> None:
        raise FileNotFoundError(command[0])

    monkeypatch.setattr("subprocess.run", run)
    with pytest.raises(PickerError, match="okna wyboru folderu"):
        pick_folder()


def test_progress_is_kept_and_a_read_comic_stays_read() -> None:
    progress = Progress()
    progress.save("/a.cbz", 30, 30, True)
    progress.save("/a.cbz", 1, 30, False)  # back to the cover

    saved = Progress().get("/a.cbz")
    assert saved is not None
    assert (saved["page"], saved["pages"], saved["finished"]) == (1, 30, True)
    assert Progress().get("/b.cbz") is None

    progress.replace({"/a.cbz": None, "/b.cbz": saved | {"other": 1}, "/c.cbz": None})
    assert Progress().items() == [("/b.cbz", saved)]  # as it was, with its time


@pytest.mark.parametrize("content", ["{", "[]", '{"/a.cbz": {"page": "1"}}'])
def test_damaged_progress_is_empty(content: str) -> None:
    progress = Progress()
    progress.file.parent.mkdir(parents=True)
    progress.file.write_text(content)

    assert Progress().get("/a.cbz") is None


def test_cover_is_small_and_kept(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_cbz(tmp_path / "a.cbz", {"1.png": png((1000, 1500)), "2.png": png()})
    [comic] = list_comics([tmp_path])

    first = cover(comic)
    assert first is not None
    with Image.open(BytesIO(first)) as image:
        assert (image.format, image.size) == ("WEBP", (320, 480))

    with monkeypatch.context() as patch:
        patch.setattr("inkshift.library.read_page", None)  # the archive is not opened again
        assert cover(comic) == first

    make_cbz(tmp_path / "a.cbz", {"1.png": png((200, 300))})
    changed = cover(comic)
    assert changed is not None
    with Image.open(BytesIO(changed)) as image:
        assert image.size == (200, 300)  # a small page is not enlarged


def test_a_card_before_the_cover_is_skipped(tmp_path: Path) -> None:
    for name, first, second, width, height in (
        ("karta", (640, 590), (640, 960), 320, 480),
        ("kwadratowy", (640, 640), (640, 640), 320, 320),
        ("rozkladowka", (900, 640), (640, 960), 320, 228),
        ("jedna strona", (640, 640), None, 320, 320),
    ):
        make_cbz(tmp_path / f"{name}.cbz", {"1.png": png(first)} | ({"2.png": png(second)} if second else {}))
        [comic] = [comic for comic in list_comics([tmp_path]) if comic.title == name]
        data = cover(comic)
        assert data is not None
        with Image.open(BytesIO(data)) as image:
            assert image.size == (width, height), name


def test_damaged_first_page_has_no_cover(tmp_path: Path) -> None:
    make_cbz(tmp_path / "a.cbz", {"1.png": b"x", "2.png": png()})
    make_cbz(tmp_path / "b-PL.cbz", {"1.png": png()})
    (tmp_path / "c.cbz").write_bytes(b"Rar!\x1a\x07\x00 rest")
    comics = {comic.title: comic for comic in list_comics([tmp_path])}

    assert cover(comics["a"]) is None
    assert cover(comics["b"]) is not None  # from the Polish version when there is no original
    with pytest.raises(ArchiveError) as raised:  # cannot be opened at all
        cover(comics["c"])
    assert raised.value.format == "CBR"


def test_findings_are_counted_once_per_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    report = b'{"total": 5, "findings": [' + b", ".join(b'{"kind": "%s", "page": %d, "bubble": 1, "box": [1, 2, 3, 4], "detail": ""}' % about for about in ((b"unread", 1), (b"small", 2), (b"touching", 2))) + b"]}"
    make_cbz(tmp_path / "a.cbz", {"1.png": png()})
    make_cbz(tmp_path / "a-PL.cbz", {"1.png": png(), REPORT_NAME: report})
    make_cbz(tmp_path / "b.cbz", {"1.png": png()})
    make_cbz(tmp_path / "b-PL.cbz", {"1.png": png()})  # translated by an older inkshift
    comics = {comic.title: comic for comic in list_comics([tmp_path])}

    assert (count_findings(comics["a"]), count_findings(comics["b"])) == ((2, 1), None)  # one bubble with two problems counts once
    with monkeypatch.context() as patch:
        patch.setattr("inkshift.library.read_report", None)  # the archive is not opened again
        assert count_findings(comics["a"]) == (2, 1)

    make_cbz(tmp_path / "a-PL.cbz", {"1.png": png(), REPORT_NAME: b'{"total": 5, "findings": []}'})
    assert count_findings(comics["a"]) == (0, 0)  # a new translation


def test_cover_of_a_rar_is_not_kept_unpacked(tmp_path: Path, fake_7z: list[Path]) -> None:
    make_archive(tmp_path / "a.cbz", {"1.png": png((640, 960))})
    [comic] = list_comics([tmp_path])

    assert cover(comic) is not None
    assert not inkshift.cbz._unpacked  # the comic being read keeps its place


def test_cbr_is_listed_and_joined_with_its_polish_version(tmp_path: Path) -> None:
    for name in ("a.cbr", "a-PL.cbz", "B.CBR", "c.TRANSL.POLiSH.cbr", "notatki.rar"):
        (tmp_path / name).touch()

    found = {comic.title: sorted(comic.versions) for comic in list_comics([tmp_path])}

    assert found == {"a": ["en", "pl"], "B": ["en"], "c": ["pl"]}


def test_pages_get_small_pictures_kept_on_the_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_cbz(tmp_path / "a.cbz", {"1.png": png((640, 960)), "2.png": png((960, 640))})
    make_cbz(tmp_path / "a-PL.cbz", {"1.png": png((640, 960)), "2.png": png((640, 960))})
    [comic] = list_comics([tmp_path])

    sizes = {language: Image.open(BytesIO(thumbnail(comic, language, 2) or b"")).size for language in ("en", "pl")}
    assert sizes == {"en": (320, 213), "pl": (320, 480)}
    with monkeypatch.context() as patch:
        patch.setattr("inkshift.library.read_page", None)  # read from the disk
        assert thumbnail(comic, "en", 2)
    make_cbz(tmp_path / "a.cbz", {"1.png": png((640, 960)), "2.png": png((640, 960))})
    assert Image.open(BytesIO(thumbnail(comic, "en", 2) or b"")).size == (320, 480)  # a changed file


def test_cover_keeps_the_name_it_had(tmp_path: Path) -> None:
    original = make_cbz(tmp_path / "a.cbz", {"1.png": png()})
    [comic] = list_comics([tmp_path])
    stat = original.stat()

    assert cover(comic) == thumbnail(comic, "en", 1)
    key = hashlib.sha256(f"{comic.id}\0{stat.st_mtime_ns}\0{stat.st_size}".encode()).hexdigest()
    assert (cache_dir() / "covers" / f"{key}.webp").is_file()  # covers made before thumbnails are still used
