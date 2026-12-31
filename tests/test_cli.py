from collections.abc import Sequence
from io import BytesIO
from pathlib import Path
from socket import create_server
from typing import Any
from zipfile import ZipFile

import pytest
from PIL import Image

import inkshift
from inkshift.bubbles import Bubble
from inkshift.cbz import REPORT_NAME, iter_pages
from inkshift.library import Folders, access_code
from inkshift.translate import TranslatorError
from test_cbz import fake_7z, make_archive, make_cbz, png

__all__ = ["fake_7z"]

POLISH = {"HELLO": "Cześć", "W0RLD": "świecie", "TINY": "bardzo długi tekst " * 30, "PETER": ""}


class FakeReader:
    texts = [("HELLO", 0.99)]

    def read(self, image: Image.Image) -> list[Bubble]:
        return [Bubble((2, 2 + 12 * i, 60, 12 + 12 * i), *text) for i, text in enumerate(self.texts)]


class FakeTranslator:
    def translate(self, texts: Sequence[str]) -> list[str]:
        assert all(texts)
        return [POLISH[text] for text in texts]


@pytest.fixture(autouse=True)
def fake_models(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("inkshift.comic.BubbleReader", FakeReader)
    monkeypatch.setattr("inkshift.comic.Translator", FakeTranslator)


def run(path: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr("sys.argv", ["inkshift", str(path)])
    return inkshift.main()


def test_makes_a_polish_comic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), "2.png": png()})
    before = comic.read_bytes()

    assert run(comic, monkeypatch) == 0

    result = tmp_path / "a-PL.cbz"
    assert [page.name for page in iter_pages(result)] == ["1.webp", "2.webp"]
    assert comic.read_bytes() == before
    out, err = capsys.readouterr()
    assert f"Strona 2/2\n\nGotowe: {result}\nLiczba dymków: 2\n" in out
    assert err == "Strona 1/2\nStrona 2/2\n"


def test_cbr_gives_a_polish_cbz(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_7z: list[Path]) -> None:
    comic = make_archive(tmp_path / "a.cbr", {"1.png": png(), "2.png": png()})
    before = comic.read_bytes()

    assert run(comic, monkeypatch) == 0

    assert [page.name for page in iter_pages(tmp_path / "a-PL.cbz")] == ["1.webp", "2.webp"]
    assert comic.read_bytes() == before and fake_7z == [comic]  # saving reuses the unpacked pages


def test_every_problem_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(FakeReader, "texts", [("", 0.0), ("PETER", 0.99), ("W0RLD", 0.5), ("TINY", 0.99)])

    # Tall enough for the legibility limit to be above the smallest possible font.
    page = Image.new("RGB", (64, 840), "white")
    page.paste("black", (0, 43, 64, 44))  # an outline through the last bubble
    buffer = BytesIO()
    page.save(buffer, "PNG")
    assert run(make_cbz(tmp_path / "a.cbz", {"1.png": buffer.getvalue()}), monkeypatch) == 0

    out = capsys.readouterr().out
    for title, place in (
        ("Nieodczytane", "strona 1, dymek 1"),
        ("Nieprzetłumaczone", "strona 1, dymek 2: PETER"),
        ("Niepewny odczyt", "strona 1, dymek 3: W0RLD -> świecie"),
        ("Bardzo mały tekst", "strona 1, dymek 4"),
        ("Tekst dotyka konturu", "strona 1, dymek 4"),
    ):
        assert out.split(title)[1].splitlines()[:2][-1].startswith(f"  - {place}")
        assert out.split(title)[1].splitlines()[0].endswith(": 1")


@pytest.mark.filterwarnings("ignore:Duplicate name")
def test_pages_sharing_a_name_are_copied_and_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    comic = tmp_path / "a.cbz"
    pages = [png(), png()]
    with ZipFile(comic, "w") as archive:
        for data in pages:
            archive.writestr("1.png", data)

    assert run(comic, monkeypatch) == 0

    with ZipFile(tmp_path / "a-PL.cbz") as result:
        assert [result.read(info) for info in result.infolist() if info.filename != REPORT_NAME] == pages
    assert "Powtórzona nazwa w archiwum, zostały po angielsku: 2\n  - strona 1 (1.png)\n  - strona 2 (1.png)" in (
        capsys.readouterr().out
    )


def test_page_without_translation_is_copied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeReader, "texts", [("PETER", 0.99)])

    assert run(make_cbz(tmp_path / "a.cbz", {"1.png": png()}), monkeypatch) == 0
    assert [page.name for page in iter_pages(tmp_path / "a-PL.cbz")] == ["1.png"]


def test_damaged_page_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), "2.png": png()[:200], "3.png": png()})

    assert run(comic, monkeypatch) == 1

    assert "Uszkodzone strony: 1\n  - strona 2 (2.png)\n" in capsys.readouterr().out
    assert [page.name for page in iter_pages(tmp_path / "a-PL.cbz")] == ["1.webp", "2.png", "3.webp"]


def test_nothing_is_saved_when_no_page_can_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": b"x"})

    assert run(comic, monkeypatch) == 2
    assert "Żadnej strony" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == [comic]


def test_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tmp_path / "nie-ma.cbz", monkeypatch) == 2
    assert "Nie znaleziono pliku" in capsys.readouterr().err


def test_translator_problem_saves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def unavailable() -> None:
        raise TranslatorError("ollama pull")

    monkeypatch.setattr("inkshift.comic.Translator", unavailable)
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png()})

    assert run(comic, monkeypatch) == 2
    out, err = capsys.readouterr()
    assert (out, err) == ("", "ollama pull\n")
    assert list(tmp_path.iterdir()) == [comic]


def test_reader_needs_a_folder_and_a_free_port(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["inkshift", "gui", str(tmp_path / "nie-ma")])
    assert inkshift.main() == 2
    assert "Nie znaleziono folderu" in capsys.readouterr().err

    with create_server(("127.0.0.1", 0)) as busy:
        monkeypatch.setattr(inkshift, "PORT", busy.getsockname()[1])
        monkeypatch.setattr("sys.argv", ["inkshift", "gui", str(tmp_path)])
        assert inkshift.main() == 2
    assert "port jest zajęty" in capsys.readouterr().err


def test_reader_stops_on_ctrl_c(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def interrupt(self: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("inkshift.ReaderServer.serve_forever", interrupt)
    monkeypatch.setattr(inkshift, "PORT", 0)
    monkeypatch.setattr("sys.argv", ["inkshift", "gui", str(tmp_path)])

    assert inkshift.main() == 0
    assert "http://127.0.0.1:" in capsys.readouterr().out
    assert Folders().paths() == [tmp_path.resolve()]

    monkeypatch.setattr("sys.argv", ["inkshift", "gui"])  # the saved folders
    assert inkshift.main() == 0
    assert Folders().paths() == [tmp_path.resolve()]
    assert "kod" not in capsys.readouterr().out

    monkeypatch.setattr("sys.argv", ["inkshift", "gui", "--wifi"])
    assert inkshift.main() == 0
    assert f"/?kod={access_code()}\n" in capsys.readouterr().out


def test_reader_refuses_a_folder_inside_a_saved_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "seria").mkdir()
    Folders().add(tmp_path)
    monkeypatch.setattr("sys.argv", ["inkshift", "gui", str(tmp_path / "seria")])

    assert inkshift.main() == 2
    assert "leży w folderze" in capsys.readouterr().err


@pytest.mark.parametrize("again", [False, True])  # the job ends on its own, or a second Ctrl+C ends the wait
def test_reader_stops_the_translation_on_ctrl_c(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], again: bool
) -> None:
    class FakeJob:
        active, state, saving, stopped = True, "running", False, False

        def stop(self) -> None:
            self.stopped = True

        def wait(self) -> None:
            if again:
                raise KeyboardInterrupt

    job = FakeJob()

    def interrupt(self: Any) -> None:
        self.job = job
        raise KeyboardInterrupt

    monkeypatch.setattr("inkshift.ReaderServer.serve_forever", interrupt)
    monkeypatch.setattr(inkshift, "PORT", 0)
    monkeypatch.setattr("sys.argv", ["inkshift", "gui", str(tmp_path)])

    assert inkshift.main() == 0
    assert job.stopped
    assert "Kończę bieżącą stronę tłumaczenia" in capsys.readouterr().out
