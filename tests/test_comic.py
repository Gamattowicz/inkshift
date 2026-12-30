import json
from pathlib import Path
from typing import Any

import pytest

from inkshift.cbz import read_report
from inkshift.comic import AlreadyPolish, Finding, Report, translate_comic
from inkshift.translate import LanguageCheck
from test_cbz import make_cbz, png
from test_cli import POLISH, FakeReader, fake_models

__all__ = ["fake_models"]  # an autouse fixture: no test here needs the real models

FINDING = {"kind": "small", "page": 7, "bubble": 3, "box": [1, 2, 3, 4], "detail": ""}


def test_report_is_returned_and_saved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeReader, "texts", [("", 0.0), ("HELLO", 0.99), ("W0RLD", 0.5)])
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), "2.png": b"x"})
    seen: list[tuple[int, int]] = []

    result, report = translate_comic(comic, lambda number, total: seen.append((number, total)))

    assert seen == [(1, 2), (2, 2)]
    assert report.total == 3
    assert report.findings[0] == Finding("unread", 1, 1, (2, 2, 60, 12))
    assert Finding("uncertain", 1, 3, (2, 26, 60, 36), "W0RLD -> świecie") in report.findings
    assert report.findings[-1] == Finding("damaged", 2, detail="2.png")
    assert Report.from_json(read_report(result) or b"") == report


def test_a_comic_already_in_polish_is_not_translated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    text = "NIE WIEM, CO TO JEST. MOZE JUZ TYLKO TAK?"  # accents lost by the reading
    monkeypatch.setattr(FakeReader, "texts", [(text, 0.99)])
    monkeypatch.setitem(POLISH, text, "x")
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), "2.png": png()})

    with pytest.raises(AlreadyPolish):
        translate_comic(comic, lambda number, total: None)
    assert list(tmp_path.iterdir()) == [comic]
    assert translate_comic(comic, lambda number, total: None, check_language=False)[0].exists()


def test_the_language_is_told_from_the_bubbles() -> None:
    english = LanguageCheck()
    assert not any(english.is_polish(["WHAT ARE YOU DOING WITH THAT?", "CO. OF THE X-MEN, IT IS NOT FOR YOU."]) for _ in range(20))
    polish = LanguageCheck()
    assert not polish.is_polish(["Nie! Tak!", ""])  # too little to be sure
    assert polish.is_polish(["Już wiem, kto to jest.", "Czy ty mnie słyszysz? Nie może być!", "THE AVENGERS"])


def test_stopping_saves_nothing(tmp_path: Path) -> None:
    comic = make_cbz(tmp_path / "a.cbz", {"1.png": png(), "2.png": png()})

    def stop_saving() -> None:
        raise InterruptedError

    def stop(number: int, total: int) -> None:
        if number == 2:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        translate_comic(comic, stop)
    with pytest.raises(InterruptedError):
        translate_comic(comic, lambda number, total: None, stop_saving)
    assert list(tmp_path.iterdir()) == [comic]


@pytest.mark.parametrize(
    "content",
    [
        [],
        {"total": 1},
        {"total": "1", "findings": []},
        {"total": 1, "findings": [None]},
        {"total": 1, "findings": [FINDING | {"kind": "other"}]},
        {"total": 1, "findings": [FINDING | {"box": [1, 2, 3]}]},
        {"total": 1, "findings": [FINDING | {"box": None}]},
        {"total": 1, "findings": [FINDING | {"page": "7"}]},
        {"total": 1, "findings": [FINDING | {"detail": 5}]},
    ],
)
def test_foreign_report_is_ignored(content: Any) -> None:
    assert Report.from_json(json.dumps(content).encode()) is None


def test_only_json_is_a_report() -> None:
    assert Report.from_json(json.dumps({"total": 1, "findings": [FINDING]}).encode()) is not None
    for data in (b"", b"\xff", b"[" * 100_000):
        assert Report.from_json(data) is None


def test_findings_about_one_bubble_lie_together_in_the_order_of_the_comic() -> None:
    small, uncertain = Finding("small", 2, 3, (1, 2, 3, 4), "cześć"), Finding("uncertain", 2, 3, (1, 2, 3, 4), "HELL0 -> cześć")
    first, page = Finding("untranslated", 2, 1, (1, 2, 3, 4), "PETER"), Finding("damaged", 1, detail="1.png")
    assert Report(9, [small, uncertain, first, page]).places() == [[page], [first], [uncertain, small]]
