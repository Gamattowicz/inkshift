import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from io import BytesIO
from threading import Lock, Semaphore
from typing import Any

from PIL import Image

from inkshift.cbz import ArchiveError, natural_key, read_page, read_report
from inkshift.comic import UNREAD, Report

POLISH_NAME = re.compile(r"(.+)-PL(?: \(\d+\))?")  # the names given by save_comic
COVER_WIDTH = 320  # px; twice the width of a tile, for sharp covers on high-density screens
POLISH_EDITION = re.compile(r"(?<![a-z])(?:polish|pl|911comics|mstranslations)(?![a-z])", re.IGNORECASE)  # a comic already in Polish: "TRANSL.POLiSH", "(PL)", a Polish group
# What a file name says about the release, not about the comic; a year, "(2)" of a copy and "(02z06)" stay.
RELEASE_TAIL = re.compile(r"[\s._-]*(?<![a-z])(?:transl\W+polish|polish\W+comic|pl\W+translacj|comic\W+ebook|mstranslations).*", re.IGNORECASE)
VOLUME = re.compile(r"\bv(?:ol)? ?(?=\d)", re.IGNORECASE)  # "v5", "v 5" and "vol 5" are the same
RELEASE_TAGS = re.compile(r"\[[^\]]*\]|\((?!(?:19|20)\d\d\)|\d\)|\d+ ?(?:z|of) ?\d+\))[^()]*\)", re.IGNORECASE)


class LibraryError(Exception):
    """A folder cannot be added, saved or shown; the message is for the user."""


class PickerError(LibraryError):
    """The Windows folder dialog could not be opened."""


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "inkshift"


def data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "inkshift"


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "inkshift"


def replace_file(file: Path, data: bytes) -> None:
    """Replace the file whole, so that a write cut short leaves the previous version."""
    file.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=file.parent, suffix=".tmp", delete=False) as temporary:
        temporary.write(data)
    os.replace(temporary.name, file)


def write_json(file: Path, content: object) -> None:
    replace_file(file, json.dumps(content, ensure_ascii=False, indent=1).encode())


def access_code() -> str:
    """Return the code that lets a phone in; it is made once, so a phone let in stays so."""
    file = config_dir() / "wifi-code.txt"
    try:
        saved = file.read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        saved = ""
    if re.fullmatch("[a-z0-9]{8,}", saved):
        return saved
    # Without letters and digits that look alike: it is typed on a phone. Too many to guess: 31 ** 8.
    code = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(8))
    replace_file(file, code.encode())  # only the owner can read it
    return code


class Folders:
    """The folders of the library, in the order they were added."""

    def __init__(self) -> None:
        self.file = config_dir() / "folders.json"
        self._lock = Lock()  # the server answers each request in its own thread

    def paths(self) -> list[Path]:
        try:
            saved = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [Path(path) for path in saved if isinstance(path, str)] if isinstance(saved, list) else []

    def add(self, path: Path) -> None:
        folder = path.expanduser().resolve()
        if not folder.is_dir():
            raise LibraryError(f"Nie znaleziono folderu: {path}")
        with self._lock:
            folders = self.paths()
            if folder in folders:
                return
            # Otherwise the comics of the inner folder would be listed twice.
            for saved in folders:
                if folder.is_relative_to(saved):
                    raise LibraryError(f"Folder {folder} leży w folderze {saved}, który już jest na liście.")
                if saved.is_relative_to(folder):
                    raise LibraryError(f"Folder {folder} zawiera folder {saved}, który już jest na liście.")
            self._save([*folders, folder])

    def remove(self, path: Path) -> None:
        """Forget the folder; its files stay where they are."""
        with self._lock:
            self._save([folder for folder in self.paths() if folder != path])

    def _save(self, folders: list[Path]) -> None:
        try:
            write_json(self.file, [str(folder) for folder in folders])
        except OSError as error:
            raise LibraryError(f"Nie udało się zapisać listy folderów: {error}") from error


class Progress:
    """Where the reading of each comic stopped, by its identifier, with no limit on the number of comics."""

    def __init__(self) -> None:
        self.file = data_dir() / "progress.json"
        self._lock = Lock()  # a page turn in one tab may come with one in another
        try:
            saved = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        self._saved: dict[str, dict[str, Any]] = {
            id: entry for id, entry in (saved.items() if isinstance(saved, dict) else []) if is_progress(entry)
        }

    def get(self, id: str) -> dict[str, Any] | None:
        return self._saved.get(id)

    def items(self) -> list[tuple[str, dict[str, Any]]]:
        with self._lock:
            return list(self._saved.items())

    def save(self, id: str, page: int, pages: int, finished: bool) -> None:
        """Remember the page; a comic once read to the end stays read when the reader goes back."""
        with self._lock:
            finished = finished or bool(self._saved.get(id, {}).get("finished"))
            self._saved[id] = {"page": page, "pages": pages, "finished": finished, "opened": time.time()}
            self._write()

    def replace(self, entries: Mapping[str, dict[str, Any] | None]) -> None:
        """Set the entries of many comics at once, as marking a series and taking it back do; None makes a comic unread."""
        with self._lock:
            for id, entry in entries.items():
                self._saved.pop(id, None)
                if entry is not None:
                    self._saved[id] = {key: entry[key] for key in ("page", "pages", "finished", "opened")}
            self._write()

    def _write(self) -> None:
        try:
            write_json(self.file, self._saved)
        except OSError as error:
            raise LibraryError(f"Nie udało się zapisać postępu czytania: {error}") from error


def being_read(entry: dict[str, Any]) -> bool:
    """Whether the comic is somewhere in the middle, also when it is read again after its end was once reached."""
    # The last two pages may lie side by side, and then the first of them is saved.
    return not entry["finished"] or entry["page"] < entry["pages"] - 1


class Languages:
    """The languages set by hand for comics whose names say nothing or mislead, by the identifier of the comic."""

    def __init__(self) -> None:
        self.file = data_dir() / "languages.json"
        self._lock = Lock()
        try:
            saved = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        self.marked: dict[str, str] = {
            id: language for id, language in (saved.items() if isinstance(saved, dict) else []) if language in ("pl", "en")
        }

    def changeable(self, comic: "Comic") -> bool:
        """Whether the language may be set: not for a pair, our own translation or a name that says "Polish"."""
        [path, *others] = comic.versions.values()
        if others or POLISH_NAME.fullmatch(path.stem):
            return False
        return "en" in comic.versions or comic.id in self.marked or "polish" not in path.stem.lower()

    def set(self, id: str, language: str) -> None:
        with self._lock:
            # A new dictionary: another thread may be going through the old one.
            self.marked = {other: kept for other, kept in self.marked.items() if other != id}
            if language != _named_language(Path(id)):
                self.marked[id] = language
            try:
                write_json(self.file, self.marked)
            except OSError as error:
                raise LibraryError(f"Nie udało się zapisać języka komiksu: {error}") from error


class Favorites:
    """The favourite comics, by their identifiers, and series, by their directories."""

    def __init__(self) -> None:
        self.file = data_dir() / "favorites.json"
        self._lock = Lock()
        try:
            saved = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = []
        self.marked = [id for id in (saved if isinstance(saved, list) else []) if isinstance(id, str)]

    def set(self, id: str, favorite: bool) -> None:
        with self._lock:
            marked = [other for other in self.marked if other != id] + [id] * favorite
            try:
                write_json(self.file, marked)
            except OSError as error:
                raise LibraryError(f"Nie udało się zapisać ulubionych: {error}") from error
            self.marked = marked


def _named_language(path: Path) -> str:
    return "pl" if POLISH_EDITION.search(path.stem) else "en"


def is_progress(entry: object) -> bool:
    return (
        isinstance(entry, dict)
        and type(entry.get("page")) is int
        and type(entry.get("pages")) is int
        and 1 <= entry["page"] <= entry["pages"]
        and type(entry.get("finished")) is bool
        and type(entry.get("opened")) in (int, float)
    )


@dataclass(frozen=True)
class Comic:
    id: str  # the full path of the original, or of the Polish version without one; only a key of the list
    title: str  # for the eye: the name of the file without the tags of its release
    versions: dict[str, Path]  # "pl", "en" or both
    folder: Path  # the folder of the library
    subfolder: str  # the directory of the files, relative to the folder; "" for the folder itself


def _comic_name(name: str) -> bool:
    return not name.startswith(".") and name.lower().endswith((".cbz", ".cbr", ".cb7"))  # the format is told by the content


def display_title(stem: str) -> str:
    """Return the title in a file name: "Dark.Avengers.03.TRANSL.POLiSH.Comic.eBook-CFC" is "Dark Avengers 03"."""
    title = RELEASE_TAGS.sub(" ", RELEASE_TAIL.sub("", stem)).replace("_", " ")
    if title.count(".") > title.strip().count(" ") and not re.search(r"\b(?:[A-Z]\.){2}", title):
        title = re.sub(r"(?<!\d)\.|\.(?!\d\W*$)", " ", title)  # the dot of an issue "679.1" stays
    title = re.sub(r"\s+pl$", "", " ".join(title.split()), flags=re.IGNORECASE).strip(" -.")
    return title or stem


def _comic_files(folder: Path) -> list[Path]:
    """Find the comics in the folder and below; the walk tells files from directories without asking for each one."""
    files: list[Path] = []
    for directory, subdirectories, names in folder.walk():  # an unreadable directory is skipped
        subdirectories[:] = [name for name in subdirectories if not name.startswith(".")]  # hidden, e.g. .venv
        files += [directory / name for name in names if _comic_name(name)]
    return files


def _join(folder: Path, files: Iterable[Path], languages: Mapping[str, str]) -> list[Comic]:
    """Join each original with its newest Polish version; a comic Polish by its name or set by hand has no original."""
    originals: list[Path] = []
    editions: list[Path] = []
    polish: defaultdict[tuple[Path, str], list[Path]] = defaultdict(list)
    for path in files:
        if match := POLISH_NAME.fullmatch(path.stem):
            polish[path.parent, match[1]].append(path)
        elif languages.get(str(path), _named_language(path)) == "pl":
            editions.append(path)
        else:
            originals.append(path)
    newest = {key: max(paths, key=lambda path: path.stat().st_mtime) for key, paths in polish.items()}

    found: list[tuple[Path, str, dict[str, Path]]] = []
    for path in originals:
        translated = newest.get((path.parent, path.stem))
        found.append((path, path.stem, ({"pl": translated} if translated else {}) | {"en": path}))
    known = {(path.parent, path.stem) for path in originals}
    found += [(path, key[1], {"pl": path}) for key, path in newest.items() if key not in known]
    found += [(path, path.stem, {"pl": path}) for path in editions]

    def order(item: tuple[Path, str, dict[str, Path]]) -> tuple[list[list[str | int]], ...]:
        # By the title, so that the way a name is written does not matter: "Punisher.v.7#11" comes before "Punisher.v7.13".
        path = item[0].relative_to(folder)
        title = VOLUME.sub("v", re.sub(r"[\W_]+", " ", display_title(item[1])))
        # Without the extension, or "#03 (1).cbz" would come before "#03.cbz".
        return natural_key(path.parent.as_posix()), natural_key(title), natural_key(path.with_suffix("").name)

    found.sort(key=order)
    return [
        Comic(str(path), display_title(title), versions, folder, path.parent.relative_to(folder).as_posix().removeprefix("."))
        for path, title, versions in found
    ]


def list_comics(folders: Iterable[Path], languages: Mapping[str, str] = {}) -> list[Comic]:
    """Find the comics in each folder and below; a folder that cannot be read has none."""
    comics: list[Comic] = []
    for folder in folders:
        try:
            comics += _join(folder, _comic_files(folder), languages)
        except OSError:
            pass  # a disconnected drive, for example; the list says the folder is unavailable
    return comics


def list_directory(folder: Path, subfolder: str, languages: Mapping[str, str] = {}) -> list[Comic]:
    """Find the comics in one directory of the folder, without those below it."""
    directory = folder / subfolder
    try:
        with os.scandir(directory) as entries:
            files = [Path(entry.path) for entry in entries if entry.is_file() and _comic_name(entry.name)]
        return _join(folder, files, languages)
    except OSError:
        return []


_covering = Semaphore(2)  # decoding a 4-6 MB page is heavy; the list asks for dozens of covers at once


def cover(comic: Comic) -> bytes | None:
    """Return the first page of the original, or of the Polish version without one; see thumbnail.

    An almost square first page is a card of those who made the file, and the cover comes after it.
    """
    language = "en" if "en" in comic.versions else "pl"
    first = thumbnail(comic, language, 1, keep=False)  # not kept: it would push out the comic being read
    if first is None or not 0.8 < _ratio(first) < 1.2:
        return first
    second = thumbnail(comic, language, 2, keep=False)
    return second if second is not None and _ratio(second) < 0.8 else first


def _ratio(picture: bytes) -> float:
    with Image.open(BytesIO(picture)) as image:
        return image.width / image.height


def thumbnail(comic: Comic, language: str, number: int, keep: bool = True) -> bytes | None:
    """Return a page, 320 px wide, as WebP, kept on the disk; None when the page cannot be read.

    ArchiveError means that the comic cannot be opened at all.
    """
    path = comic.versions[language]
    try:
        stat = path.stat()
    except OSError:
        return None
    # A changed file gets a new picture. A cover keeps the key it had before there were other pages.
    cover = number == 1 and path == (comic.versions.get("en") or comic.versions["pl"])
    name = comic.id if cover else f"{comic.id}\0{language}\0{number}"
    key = hashlib.sha256(f"{name}\0{stat.st_mtime_ns}\0{stat.st_size}".encode()).hexdigest()
    file = cache_dir() / "covers" / f"{key}.webp"
    try:
        return file.read_bytes()
    except OSError:
        pass
    with _covering:
        try:
            return file.read_bytes()  # made by another request while this one waited
        except OSError:
            pass
        try:
            with Image.open(BytesIO(read_page(path, number, keep=keep)[1])) as image:
                image.thumbnail((COVER_WIDTH, COVER_WIDTH * 10))  # also tells the JPEG decoder to decode it smaller
                buffer = BytesIO()
                image.convert("RGB").save(buffer, "WEBP", quality=80)
        except ArchiveError:
            raise
        except Exception:  # as in cbz.iter_pages: zip and image decoders raise many types
            return None
        try:
            replace_file(file, buffer.getvalue())
        except OSError:
            pass  # shown anyway, and made again next time
        return buffer.getvalue()


def count_findings(comic: Comic) -> tuple[int, int] | None:
    """Count the bubbles and pages in the report of the newest Polish version, and those of them that were not read.

    None when it has no report.
    """
    path = comic.versions.get("pl")
    if path is None or not POLISH_NAME.fullmatch(path.stem):
        return None  # only the files of inkshift have a report; a stat per Polish edition is slow on Windows drives
    try:
        stat = path.stat()
    except OSError:
        return None
    return _count_findings(path, stat.st_mtime_ns, stat.st_size)


@cache  # by file, date and size: opening every archive at each visit to the list is slow on Windows drives
def _count_findings(path: Path, modified: int, size: int) -> tuple[int, int] | None:
    data = read_report(path)
    report = Report.from_json(data) if data is not None else None
    if report is None:
        return None
    places = report.places()
    return len(places), sum(any(finding.kind in UNREAD for finding in place) for place in places)


def list_dirs(path: Path) -> tuple[Path, Path | None, list[str]]:
    """Return the folder, its parent (None at the top) and the names of its visible subfolders."""
    folder = path.expanduser().resolve()
    try:
        with os.scandir(folder) as entries:
            names = [entry.name for entry in entries if not entry.name.startswith(".") and entry.is_dir()]
    except OSError as error:
        raise LibraryError(f"Nie można otworzyć folderu {folder}: {error.strerror or error}") from error
    return folder, folder.parent if folder.parent != folder else None, sorted(names, key=natural_key)


def can_pick() -> bool:
    """Whether the Windows folder dialog is at hand, which is so under WSL."""
    return shutil.which("powershell.exe") is not None and shutil.which("wslpath") is not None


def pick_folder() -> Path | None:
    """Ask for a folder in the Windows dialog; None when the user cancels it."""
    script = Path(__file__).with_name("pick-folder.ps1").read_text(encoding="utf-8")
    command = base64.b64encode(script.encode("utf-16-le")).decode()
    try:
        shown = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Sta", "-EncodedCommand", command],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        chosen = shown.stdout.strip()
        if not chosen:
            return None
        converted = subprocess.run(["wslpath", "-u", chosen], capture_output=True, encoding="utf-8", check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", "") or error
        raise PickerError(f"Nie udało się otworzyć okna wyboru folderu: {detail}") from error
    return Path(converted.stdout.strip())
