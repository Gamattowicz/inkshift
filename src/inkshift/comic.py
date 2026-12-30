import json
from collections import defaultdict
from collections.abc import Callable
from dataclasses import asdict, dataclass
from itertools import chain
from pathlib import Path
from typing import Any

from inkshift.bubbles import Box, BubbleReader
from inkshift.cbz import CbzError, check_writable, encode_page, iter_pages, save_comic
from inkshift.paint import paint_page
from inkshift.translate import LanguageCheck, Translator

# What the report can say, in the order it is shown.
KINDS = {
    # In the order of the report: what spoils the reading most comes first.
    "damaged": "Uszkodzone strony",
    "unread": "Nieodczytane, zostały po angielsku",
    "uncertain": "Niepewny odczyt, przetłumaczone, ale warto sprawdzić",
    "touching": "Tekst dotyka konturu",
    "small": "Bardzo mały tekst",
    "repeated": "Powtórzona nazwa w archiwum, zostały po angielsku",
    "untranslated": "Nieprzetłumaczone, zostały po angielsku (często to same nazwy)",
}


UNREAD = {"damaged", "unread"}  # the worst: not even tried; what stays "untranslated" is often just a name


@dataclass(frozen=True)
class Finding:
    """One line of the report: a bubble, or a whole page when there is no bubble."""

    kind: str  # a key of KINDS
    page: int
    bubble: int | None = None
    box: Box | None = None  # where the bubble's text is, in page pixels
    detail: str = ""  # the text of the bubble, or the file name of the page

    def __str__(self) -> str:
        if self.bubble is None:
            return f"strona {self.page} ({self.detail})"
        return f"strona {self.page}, dymek {self.bubble}" + (f": {self.detail}" if self.detail else "")


@dataclass(frozen=True)
class Report:
    total: int  # all bubbles found, also those without problems
    findings: list[Finding]

    def of_kind(self, kind: str) -> list[Finding]:
        return [finding for finding in self.findings if finding.kind == kind]

    def places(self) -> list[list[Finding]]:
        """Group the findings by what they are about, one bubble or one whole page, in the order of the comic."""
        places: defaultdict[tuple[int, int], list[Finding]] = defaultdict(list)
        for finding in sorted(self.findings, key=lambda finding: list(KINDS).index(finding.kind)):
            places[finding.page, finding.bubble or 0].append(finding)
        return [places[place] for place in sorted(places)]

    def to_json(self) -> bytes:
        return json.dumps(asdict(self), ensure_ascii=False).encode()

    @classmethod
    def from_json(cls, data: bytes) -> "Report | None":
        """Return None for anything but our own report: a comic from the internet may contain any file."""
        try:
            match json.loads(data):
                case {"total": int(total), "findings": [*findings]}:
                    return cls(total, [_finding(raw) for raw in findings])
        except (ValueError, RecursionError):
            pass
        return None


def _finding(raw: Any) -> Finding:
    match raw:
        case {"kind": str(kind), "page": int(page), "bubble": None, "box": None, "detail": str(detail)}:
            finding = Finding(kind, page, detail=detail)
        case {
            "kind": str(kind),
            "page": int(page),
            "bubble": int(bubble),
            "box": [int(left), int(top), int(right), int(bottom)],
            "detail": str(detail),
        }:
            finding = Finding(kind, page, bubble, (left, top, right, bottom), detail)
        case _:
            raise ValueError("not a finding")
    if finding.kind not in KINDS:
        raise ValueError(f"unknown kind: {finding.kind}")
    return finding


class AlreadyPolish(CbzError):
    """The bubbles are in Polish, though the name of the file does not say so."""


def translate_comic(
    path: Path, on_page: Callable[[int, int], None], on_save: Callable[[], None] = lambda: None, check_language: bool = True
) -> tuple[Path, Report]:
    """Save the Polish version next to the comic; return its path and the report, which is also saved inside.

    `on_page` gets the page number and the number of pages before each page; `on_save` is called before saving.
    An exception raised in either stops the work, and no file is created. The same happens, with AlreadyPolish,
    when the first pages turn out to be in Polish; `check_language=False` translates the comic all the same.
    """
    pages = iter_pages(path)
    first = next(pages)  # a wrong path is reported before anything else
    check_writable(path)
    translator = Translator()
    reader = BubbleReader()
    language = LanguageCheck()

    edited: dict[str, tuple[str, bytes]] = {}
    total = 0
    findings: list[Finding] = []
    numbers_by_name: defaultdict[str, list[int]] = defaultdict(list)

    for page in chain([first], pages):
        numbers_by_name[page.name].append(page.number)
        on_page(page.number, page.total)
        if page.image is None:
            findings.append(Finding("damaged", page.number, detail=page.name))
            continue

        bubbles = reader.read(page.image)
        total += len(bubbles)
        if check_language and language.is_polish(bubble.text for bubble in bubbles):
            raise AlreadyPolish("Dymki w tym komiksie są już po polsku, więc nie powstał nowy plik.")
        translations = iter(translator.translate([bubble.text for bubble in bubbles if bubble.text]))
        # Unread bubbles keep their place, so the numbers in the report match the page.
        texts = [(bubble, next(translations) if bubble.text else "") for bubble in bubbles]
        painted, too_small, too_close = paint_page(page.image, texts)
        if any(polish for _, polish in texts):
            edited[page.name] = encode_page(painted)

        for number, (bubble, polish) in enumerate(texts, start=1):
            if not bubble.text:
                findings.append(Finding("unread", page.number, number, bubble.box))
            elif not polish:
                findings.append(Finding("untranslated", page.number, number, bubble.box, bubble.text))
            elif bubble.uncertain:
                findings.append(Finding("uncertain", page.number, number, bubble.box, f"{bubble.text} -> {polish}"))
            if bubble in too_small:
                findings.append(Finding("small", page.number, number, bubble.box, polish))
            if bubble in too_close:
                findings.append(Finding("touching", page.number, number, bubble.box, polish))

    # Pages sharing one name in the archive cannot be told apart when saving, so they are copied as they were.
    for name, numbers in numbers_by_name.items():
        if len(numbers) > 1:
            edited.pop(name, None)
            findings += [Finding("repeated", number, detail=name) for number in numbers]
    report = Report(total, findings)
    if len(report.of_kind("damaged")) == first.total:
        raise CbzError(f"Żadnej strony nie dało się odczytać: {path}")
    on_save()
    return save_comic(path, edited, report.to_json()), report
