import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

from PIL import Image

# .jxl is not decodable by Pillow, but listing it gets the page reported instead of silently lost.
IMAGE_SUFFIXES = {
    ".avif", ".bmp", ".gif", ".jfif", ".jpeg", ".jpg", ".jxl", ".png", ".tif", ".tiff", ".webp",
}  # fmt: skip


class CbzError(Exception):
    """The file cannot be read as a comic; the message is meant for the user."""


@dataclass(frozen=True)
class Page:
    number: int
    total: int
    name: str
    image: Image.Image | None  # RGB; None means the page is damaged


def _parts(name: str) -> tuple[str, ...]:
    # Some Windows tools store backslashes as separators.
    return PurePosixPath(name.replace("\\", "/")).parts


def _is_page(name: str) -> bool:
    parts = _parts(name)
    return (
        bool(parts)
        and not any(part.startswith(".") or part == "__MACOSX" for part in parts)
        and PurePosixPath(parts[-1]).suffix.lower() in IMAGE_SUFFIXES
    )


def _natural_key(name: str) -> list[list[str | int]]:
    # The capturing split alternates text and digits, so str is never compared with int.
    return [
        [int(piece) if piece.isdecimal() else piece for piece in re.split(r"(\d+)", part.casefold())]
        for part in _parts(name)
    ]


def iter_pages(path: Path) -> Iterator[Page]:
    """Yield pages in reading order. CbzError is raised on the first iteration, not on the call."""
    if not path.is_file():
        raise CbzError(f"Nie znaleziono pliku: {path}")
    if path.suffix.lower() in {".cbr", ".pdf"}:
        raise CbzError(f"Na razie działają tylko pliki CBZ, a to jest {path.suffix[1:].upper()}: {path}")
    try:
        archive = ZipFile(path, "r")
    except BadZipFile as error:
        raise CbzError(f"To nie jest poprawny plik CBZ: {path}") from error
    except OSError as error:
        raise CbzError(f"Nie można otworzyć pliku: {path} ({error.strerror})") from error

    with archive:
        entries = sorted(
            (info for info in archive.infolist() if not info.is_dir() and _is_page(info.filename)),
            key=lambda info: _natural_key(info.filename),
        )
        if not entries:
            raise CbzError(f"W pliku nie ma żadnych obrazów: {path}")
        for number, info in enumerate(entries, start=1):
            image: Image.Image | None
            try:
                with archive.open(info) as data, Image.open(data) as source:
                    image = source.convert("RGB")  # decodes the pixels, so damage surfaces here
            except Exception:  # zip and image decoders raise many types; the caller reports the page
                image = None
            yield Page(number, len(entries), info.filename, image)
