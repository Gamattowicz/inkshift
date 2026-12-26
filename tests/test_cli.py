from pathlib import Path

import pytest
from PIL import Image

import inkshift
from inkshift.bubbles import Bubble
from test_cbz import make_cbz, png

BOX = (0, 0, 10, 10)


class FakeReader:
    def read(self, image: Image.Image) -> list[Bubble]:
        return [Bubble(BOX, "HELLO", 0.99), Bubble(BOX, "W0RLD", 0.5), Bubble(BOX, "", 0.0)]


@pytest.fixture(autouse=True)
def fake_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(inkshift, "BubbleReader", FakeReader)


def run(path: Path, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr("sys.argv", ["inkshift", str(path)])
    return inkshift.main()


def test_prints_bubbles_and_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), "2.png": png()})

    assert run(comic, monkeypatch) == 0

    out, err = capsys.readouterr()
    assert "Strona 2/2\n  1. HELLO\n  2. (?) W0RLD\n  3. [nieodczytany]\n" in out
    assert "Liczba dymków: 6\nNiepewne: 2\n  - strona 1, dymek 2\n  - strona 2, dymek 2\n" in out
    assert "Nieodczytane: 2\n  - strona 1, dymek 3\n" in out
    assert err == "Strona 1/2\nStrona 2/2\n"


def test_damaged_page_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), "2.png": png()[:200], "3.png": png()})

    assert run(comic, monkeypatch) == 1

    out = capsys.readouterr().out
    assert "Strona 3/3\n  1. HELLO" in out
    assert "Uszkodzone strony: 1\n  - strona 2 (2.png)\n" in out


def test_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(tmp_path / "nie-ma.cbz", monkeypatch) == 2
    assert "Nie znaleziono pliku" in capsys.readouterr().err
