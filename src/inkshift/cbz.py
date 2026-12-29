import os
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from itertools import count
from pathlib import Path, PurePosixPath
from posixpath import splitext
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from PIL import Image, ImageCms

# .jxl is not decodable by Pillow, but listing it gets the page reported instead of silently lost.
IMAGE_SUFFIXES = {
    ".avif", ".bmp", ".gif", ".jfif", ".jpeg", ".jpg", ".jxl", ".png", ".tif", ".tiff", ".webp",
}  # fmt: skip
MAX_WEBP_SIDE = 16383
REPORT_NAME = "inkshift-report.json"  # not an image, so comic readers skip it
MAX_REPORT_SIZE = 5_000_000  # a real one has some tens of kilobytes


class CbzError(Exception):
    """The comic cannot be read or saved; the message is meant for the user."""


class ArchiveError(CbzError):
    """The file is no comic archive that can be read: not a ZIP, or without images."""

    def __init__(self, message: str, format: str | None = None) -> None:
        super().__init__(message)
        self.format = format  # e.g. "CBR" for a RAR archive renamed to .cbz


FORMATS = {b"Rar!": "CBR", b"7z\xbc\xaf": "CB7", b"%PDF": "PDF"}  # by the first bytes of the file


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


def natural_key(name: str) -> list[list[str | int]]:
    # The capturing split alternates text and digits, so str is never compared with int.
    return [
        [int(piece) if piece.isdecimal() else piece for piece in re.split(r"(\d+)", part.casefold())]
        for part in _parts(name)
    ]


@contextmanager
def _open_pages(path: Path) -> Iterator[tuple[ZipFile, list[ZipInfo]]]:
    """Open the comic and list its pages in reading order; the only place that decides that order."""
    if not path.is_file():
        raise CbzError(f"Nie znaleziono pliku: {path}")
    if path.suffix.lower() in {".cbr", ".pdf"}:
        raise CbzError(f"Na razie działają tylko pliki CBZ, a to jest {path.suffix[1:].upper()}: {path}")
    try:
        archive = ZipFile(path, "r")
    except BadZipFile as error:
        # Collections hold CBR files renamed to .cbz.
        with open(path, "rb") as file:
            format = FORMATS.get(file.read(4))
        if format:
            raise ArchiveError(f"To jest plik {format} z rozszerzeniem .cbz; ten format jeszcze nie działa: {path}", format) from error
        raise ArchiveError(f"To nie jest poprawny plik CBZ: {path}") from error
    except OSError as error:
        raise CbzError(f"Nie można otworzyć pliku: {path} ({error.strerror})") from error

    with archive:
        entries = sorted(
            (info for info in archive.infolist() if not info.is_dir() and _is_page(info.filename)),
            key=lambda info: natural_key(info.filename),
        )
        if not entries:
            raise ArchiveError(f"W pliku nie ma żadnych obrazów: {path}")
        yield archive, entries


def iter_pages(path: Path) -> Iterator[Page]:
    """Yield pages in reading order. CbzError is raised on the first iteration, not on the call."""
    with _open_pages(path) as (archive, entries):
        for number, info in enumerate(entries, start=1):
            image: Image.Image | None
            try:
                # Reading the whole entry first checks its checksum, exactly as save_comic does.
                with Image.open(BytesIO(archive.read(info))) as source:
                    image = _to_rgb(source)  # decodes the pixels, so damage surfaces here
            except Exception:  # zip and image decoders raise many types; the caller reports the page
                image = None
            yield Page(number, len(entries), info.filename, image)


def page_sizes(path: Path) -> list[tuple[int, int] | None]:
    """Return the width and height of every page, read from the image headers only; None means a damaged page."""
    sizes: list[tuple[int, int] | None] = []
    with _open_pages(path) as (archive, entries):
        for info in entries:
            try:
                with archive.open(info) as file, Image.open(file) as image:
                    sizes.append(image.size)
            except Exception:  # as in iter_pages
                sizes.append(None)
    return sizes


def read_page(path: Path, number: int) -> tuple[str, bytes]:
    """Return the file extension and the unchanged bytes of one page, counted from 1."""
    with _open_pages(path) as (archive, entries):
        if not 1 <= number <= len(entries):
            raise CbzError(f"Nie ma strony {number}: {path}")
        info = entries[number - 1]
        suffix = splitext(info.filename)[1].lower()
        try:
            data = archive.read(info)
            if suffix in {".tif", ".tiff"}:  # most browsers cannot show it
                with Image.open(BytesIO(data)) as source:
                    return encode_page(_to_rgb(source))
        except Exception as error:  # as in iter_pages
            raise CbzError(f"Nie da się odczytać strony {number}: {path}") from error
        return suffix, data


def read_report(path: Path) -> bytes | None:
    """Return the report saved by save_comic, or None when there is none."""
    try:
        with ZipFile(path) as archive:
            info = archive.getinfo(REPORT_NAME)
            return archive.read(info) if info.file_size <= MAX_REPORT_SIZE else None
    except Exception:  # as in iter_pages; a comic without a readable report is still a comic
        return None


def _to_rgb(source: Image.Image) -> Image.Image:
    """Convert CMYK through its own colour profile, so an edited page keeps its colours outside the bubbles."""
    profile = source.info.get("icc_profile")
    if source.mode == "CMYK" and profile:
        try:
            converted = ImageCms.profileToProfile(
                source, ImageCms.ImageCmsProfile(BytesIO(profile)), ImageCms.createProfile("sRGB"), outputMode="RGB"
            )
        except (OSError, ImageCms.PyCMSError):  # a broken profile must not make the page count as damaged
            pass
        else:
            if converted is not None:
                return converted
    return source.convert("RGB")


def check_writable(source: Path) -> None:
    """Raise CbzError when no new file can be created next to the comic."""
    try:
        with TemporaryDirectory(dir=source.parent):
            pass
    except OSError as error:
        raise CbzError(f"Nie można zapisać pliku w folderze: {source.parent} ({error.strerror})") from error


def encode_page(image: Image.Image) -> tuple[str, bytes]:
    """Return the file extension and the losslessly compressed RGB page."""
    profile = image.info.get("icc_profile") or b""
    metadata = {
        "exif": image.info.get("exif") or b"",
        "icc_profile": profile if profile[16:20] == b"RGB " else b"",  # e.g. CMYK no longer fits the pixels
    }
    buffer = BytesIO()
    if max(image.size) > MAX_WEBP_SIDE:
        image.save(buffer, "PNG", **metadata)
        return ".png", buffer.getvalue()
    image.save(buffer, "WEBP", lossless=True, quality=50, method=2, **metadata)
    return ".webp", buffer.getvalue()


def _write_entries(original: ZipFile, result: ZipFile, edited: Mapping[str, tuple[str, bytes]]) -> None:
    entries = [info for info in original.infolist() if info.filename != REPORT_NAME]  # it describes another file
    stems = Counter(splitext(info.filename)[0].casefold() for info in entries)
    for info in entries:
        name = info.filename
        page = edited.get(name)
        if page is None:
            try:
                data = original.read(info)
            except OSError:  # the disk failed, not the page
                raise
            except Exception:  # damaged, encrypted or in an unknown compression
                if not _is_page(name):
                    continue
                page = encode_page(Image.new("RGB", (1000, 1500), "white"))
        if page is None:
            entry = ZipInfo(name, info.date_time)
            entry.compress_type = info.compress_type
            entry.external_attr = info.external_attr
        else:
            suffix, data = page
            stem = splitext(name)[0]
            # With 1.jpg next to 1.png, 1.jpg.webp avoids a clash and keeps the page order.
            entry = ZipInfo((stem if stems[stem.casefold()] == 1 else name) + suffix, info.date_time)
            entry.compress_type = ZIP_STORED
        result.writestr(entry, data)


def save_comic(source: Path, edited: Mapping[str, tuple[str, bytes]], report: bytes | None = None) -> Path:
    """Write <title>-PL.cbz next to the comic and return its path; no existing file is ever overwritten.

    `edited` maps Page.name to the result of encode_page; every other entry is copied unchanged.
    `report` is added to the archive, where read_report finds it.
    """
    # ponytail: edited pages wait in memory, about 150 MB per issue; write them as they come if that is too much
    try:
        # Hidden, so the reader never lists the unfinished comic.
        with TemporaryDirectory(dir=source.parent, prefix=".inkshift-") as folder:
            partial = Path(folder) / "comic.cbz"
            with ZipFile(source) as original, ZipFile(partial, "w") as result:
                result.comment = original.comment  # ComicBookInfo metadata lives here
                _write_entries(original, result, edited)
                if report is not None:
                    result.writestr(REPORT_NAME, report, ZIP_DEFLATED)
            for number in count(1):
                suffix = "-PL.cbz" if number == 1 else f"-PL ({number}).cbz"
                target = source.with_name(source.stem + suffix)
                try:
                    target.touch(exist_ok=False)  # claims the name, so the replace below hits only our file
                except FileExistsError:
                    continue
                break
            try:
                os.replace(partial, target)
            except BaseException:
                target.unlink()
                raise
            return target
    except (OSError, BadZipFile) as error:
        raise CbzError(f"Nie udało się zapisać polskiej wersji komiksu: {error}") from error
