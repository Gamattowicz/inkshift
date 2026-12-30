import json
import sys
import time
import traceback
from collections.abc import Callable, Sequence
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from inkshift.bubbles import ModelError
from inkshift.cbz import ArchiveError, CbzError, page_sizes, read_page, read_report
from inkshift.comic import KINDS, AlreadyPolish, Report, translate_comic
from inkshift.library import (
    Comic,
    Folders,
    Languages,
    LibraryError,
    PickerError,
    Progress,
    being_read,
    can_pick,
    count_findings,
    cover,
    thumbnail,
    list_comics,
    list_directory,
    list_dirs,
    pick_folder,
)
from inkshift.translate import TranslatorError

PORT = 8765  # fixed: the browser remembers the last page per address, and the port is part of it
MAX_BODY = 64 * 1024  # bytes; a request holds one path
KEPT = "private, max-age=31536000, immutable"  # for an address with the version of the file in it
FONTS = ("Jost.ttf", "Caveat.ttf", "CourierPrime-Bold.ttf")  # the fonts of the reader, in fonts/


def stamp(path: Path) -> str:
    """Name the version of a file; a changed file gets a new one, so the browser may keep what it got under the old."""
    try:
        stat = path.stat()
    except OSError:
        return ""
    return f"{stat.st_mtime_ns}-{stat.st_size}"


def page_views(sizes: Sequence[tuple[int, int] | None]) -> list[list[int]]:
    """Group page numbers as in an open book: the cover alone, then pairs; a wide page is already a spread."""

    def wide(number: int) -> bool:
        size = sizes[number - 1]
        return size is not None and size[0] > size[1]

    views: list[list[int]] = []
    number = 1
    while number <= len(sizes):
        paired = 1 < number < len(sizes) and not wide(number) and not wide(number + 1)
        views.append([number, number + 1] if paired else [number])
        number = views[-1][-1] + 1
    return views


def find_report(comic: Comic) -> Report | None:
    data = read_report(comic.versions["pl"]) if "pl" in comic.versions else None
    return Report.from_json(data) if data is not None else None


def describe(comic: Comic) -> dict[str, Any]:
    """Return what the reader needs to open the comic; `problem` says why one of two versions cannot be shown."""
    sizes: dict[str, list[tuple[int, int] | None]] = {}
    problem = ""
    mismatched = False
    for language, path in comic.versions.items():
        try:
            sizes[language] = page_sizes(path)
        except CbzError as error:
            problem = str(error)
    if not sizes:
        raise CbzError(problem)
    if len({len(pages) for pages in sizes.values()}) > 1:
        problem = (
            "Oryginału nie da się tu pokazać, bo wersje mają różną liczbę stron: "
            f"polska {len(sizes['pl'])}, angielska {len(sizes['en'])}. Pomoże ponowne przetłumaczenie."
        )
        mismatched = True
        del sizes["en"]
    shown = next(iter(sizes.values()))
    return {
        "title": comic.title,
        "pages": len(shown),
        "sizes": shown,
        "views": page_views(shown),
        "versions": list(sizes),
        "stamps": {language: stamp(comic.versions[language]) for language in sizes},
        "problem": problem,
        "mismatched": mismatched,
        "report": find_report(comic) is not None,
    }


class _Stopped(Exception):
    """The user stopped the translation."""


class Job:
    """One translation in the background. Its state outlives the browser tab that started it."""

    def __init__(self, comic: Comic, check_language: bool = True) -> None:
        self.comic = comic
        self.check_language = check_language
        self.state = "preparing"  # then "running", and at the end "done", "stopped", "failed" or "polish": nothing to translate
        self.page = self.pages = 0
        self.findings = 0
        self.error = ""
        self.saving = False
        self._began: float | None = None  # when the first page was begun; preparing the models takes its own time
        self._stop = Event()
        # A daemon, so that a second Ctrl+C can end the program without waiting for the page.
        self._thread = Thread(target=self._run, daemon=True)

    @property
    def active(self) -> bool:
        return self.state in {"preparing", "running"}

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """Ask the job to end after the page it is working on."""
        self._stop.set()

    def wait(self) -> None:
        self._thread.join()

    def describe(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "stopping": self.active and self._stop.is_set() and not self.saving,
            "saving": self.active and self.saving,
            "path": self.comic.id,
            "title": self.comic.title,
            "page": self.page,
            "pages": self.pages,
            "findings": self.findings,
            "error": self.error,
            "left": self._left(),
        }

    def _left(self) -> int | None:
        """Seconds until the end, from the pages done so far; None before the first is done."""
        if self.state != "running" or self._began is None or self.page < 2:
            return None
        each = (time.monotonic() - self._began) / (self.page - 1)
        return round(each * (self.pages - self.page + 1))

    def _run(self) -> None:
        # Every exception must end the job: one left active would block all later translations.
        try:
            _, report = translate_comic(self.comic.versions["en"], self._on_page, self._on_save, self.check_language)
            self.findings = len(report.places())
            self.state = "done"
        except _Stopped:
            self.state = "stopped"
        except AlreadyPolish:
            self.state = "polish"
        except (CbzError, ModelError, TranslatorError) as error:
            self.error = str(error)
            self.state = "failed"
        except Exception as error:
            traceback.print_exc()
            self.error = f"Nieoczekiwany błąd, szczegóły są w terminalu: {error!r}"
            self.state = "failed"

    def _on_page(self, number: int, total: int) -> None:
        self._check()
        if self._began is None:
            self._began = time.monotonic()
        self.page, self.pages = number, total
        self.state = "running"

    def _on_save(self) -> None:
        self._check()
        self.saving = True  # from here on a stop would come too late, so it is no longer offered

    def _check(self) -> None:
        if self._stop.is_set():
            raise _Stopped


class ReaderServer(ThreadingHTTPServer):
    """The comics in the library folders, for browsers on this computer: reading them and translating one at a time."""

    def __init__(self, folders: Folders, port: int = PORT) -> None:
        super().__init__(("127.0.0.1", port), _Handler)
        self.folders = folders
        self.progress = Progress()
        self.languages = Languages()
        self.picker = can_pick()  # once: under WSL the search goes through slow Windows folders
        self.comics: dict[str, Comic] = {}
        self.job: Job | None = None
        self._job_lock = Lock()

    def translate(self, comic: Comic, check_language: bool = True) -> bool:
        """Start translating the comic; return False when another translation is still running."""
        with self._job_lock:
            if self.job and self.job.active:
                return False
            self.job = Job(comic, check_language)
            self.job.start()
            return True

    def dismiss(self) -> None:
        """Forget a translation that ended; a running one stays."""
        with self._job_lock:
            if self.job and not self.job.active:
                self.job = None

    def scan(self) -> dict[str, Any]:
        """Look through all folders and describe the library for the list."""
        folders = self.folders.paths()
        comics = list_comics(folders, self.languages.marked)
        self.comics = {comic.id: comic for comic in comics}

        def describe_item(comic: Comic) -> dict[str, Any]:
            progress, counts = self.progress.get(comic.id), count_findings(comic)
            return {
                "path": comic.id,
                "title": comic.title,
                "versions": list(comic.versions),
                "subfolder": comic.subfolder,
                "progress": progress,
                "reading": progress is not None and being_read(progress),
                "findings": counts and counts[0],
                "unread": counts and counts[1],
                "changeable": self.languages.changeable(comic),
            }

        return {
            "folders": [
                {
                    "path": str(folder),
                    "name": folder.name or str(folder),
                    "available": folder.is_dir(),
                    "comics": [describe_item(comic) for comic in comics if comic.folder == folder],
                }
                for folder in folders
            ],
            "picker": self.picker,
        }

    def refresh(self, comic: Comic) -> Comic:
        """Look again only in the directory of the comic; a folder on a Windows drive is slow to go through whole."""
        found = list_directory(comic.folder, comic.subfolder, self.languages.marked)
        self.comics = {
            id: other
            for id, other in self.comics.items()
            if (other.folder, other.subfolder) != (comic.folder, comic.subfolder)
        } | {other.id: other for other in found}
        if comic.id not in self.comics:
            raise CbzError(f"Nie ma już tego komiksu: {comic.id}")
        return self.comics[comic.id]

    def handle_error(self, request: Any, client_address: Any) -> None:
        # The browser drops connections whenever the reader leaves a page that is still loading.
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)


class _Handler(BaseHTTPRequestHandler):
    server: ReaderServer

    def do_GET(self) -> None:
        self._answer(self._get)

    def do_POST(self) -> None:
        # Read before any answer: closing a connection with unread data can lose the answer on its way.
        length = self.headers.get("Content-Length", "")
        body = self.rfile.read(min(int(length), MAX_BODY + 1)) if length.isdecimal() else b""
        self._answer(lambda: self._post(body))

    def _answer(self, action: Callable[[], None]) -> None:
        # Without this check a foreign website could point its own domain at this server and read the comics.
        # The port may differ from ours: editors such as VS Code forward it from WSL under another number.
        if self.headers.get("Host", "").split(":")[0] not in {"127.0.0.1", "localhost"}:
            self._send_error(403, "Czytnik działa tylko pod adresem 127.0.0.1.")
            return
        try:
            action()
        except CbzError as error:
            self._send_error(404, str(error))
        except LibraryError as error:
            self._send_error(400, str(error))
        except (KeyError, ValueError, RecursionError):
            self._send_error(400, "Niepoprawne żądanie.")

    def _get(self) -> None:
        url = urlsplit(self.path)
        query = dict(parse_qsl(url.query))
        if url.path == "/":
            self._send(200, "text/html; charset=utf-8", Path(__file__).with_name("reader.html").read_bytes())
        elif url.path.startswith("/fonts/") and url.path.removeprefix("/fonts/") in FONTS:
            self._send(200, "font/ttf", (Path(__file__).parent / url.path[1:]).read_bytes(), "private, max-age=604800")
        elif url.path == "/icon.svg":
            self._send(200, "image/svg+xml", Path(__file__).with_name("icon.svg").read_bytes(), "private, max-age=604800")
        elif url.path == "/api/comics":
            self._send_json(200, self.server.scan())
        elif url.path == "/api/comic":
            # A translation may have been added since the list was shown.
            comic = self.server.refresh(self._comic(query["path"]))
            saved = self.server.progress.get(comic.id)
            # The next issue is the next comic of the same directory, in the order of the list.
            here = [other for other in self.server.comics.values() if (other.folder, other.subfolder) == (comic.folder, comic.subfolder)]
            after = here[here.index(comic) + 1] if here.index(comic) + 1 < len(here) else None
            following = {"path": after.id, "title": after.title, "versions": list(after.versions)} if after else None
            # After the last issue of a directory: the other comic read most recently.
            elsewhere = None
            if after is None:
                reading = [
                    (entry["opened"], id)
                    for id, entry in self.server.progress.items()
                    if being_read(entry) and id != comic.id and id in self.server.comics
                ]
                if reading:
                    other = self.server.comics[max(reading)[1]]
                    elsewhere = {"path": other.id, "title": other.title}
            place = {"page": saved["page"] if saved else 1, "next": following, "elsewhere": elsewhere}
            self._send_json(200, describe(comic) | place | {"changeable": self.server.languages.changeable(comic)})
        elif url.path == "/api/dirs":
            try:
                folder, parent, names = list_dirs(Path(query.get("path") or Path.home()))
            except LibraryError as error:
                self._send_error(404, str(error))
                return
            self._send_json(200, {"path": str(folder), "parent": str(parent) if parent else None, "dirs": names})
        elif url.path == "/api/report":
            report = find_report(self._comic(query["path"]))
            if report is None:
                raise CbzError("Ten komiks nie ma raportu.")
            places = [
                [asdict(finding) | {"title": KINDS[finding.kind].split(",")[0]} for finding in place]
                for place in report.places()
            ]
            self._send_json(200, {"total": report.total, "places": places})
        elif url.path == "/api/job":
            job = self.server.job
            self._send_json(200, job.describe() if job else {"state": "idle"})
        elif url.path == "/cover":
            try:
                data = cover(self._comic(query["path"]))
            except ArchiveError as error:
                # The list says so on the tile; only this way the reader learns why there is no cover.
                self._send_json(404, {"error": str(error), "unreadable": True, "format": error.format, "notice": error.notice})
                return
            if data is None:
                raise CbzError("Ten komiks nie ma okładki.")
            self._send(200, "image/webp", data)
        elif url.path == "/thumb":
            comic, language, number = self._comic(query["path"]), query["lang"], int(query["number"])
            if language not in comic.versions:
                raise CbzError(f"Nie ma tej wersji komiksu: {language}")
            data = thumbnail(comic, language, number)
            if data is None:
                raise CbzError(f"Strony {number} nie da się pokazać.")
            self._send(200, "image/webp", data, KEPT if query.get("v") else "no-store")
        elif url.path == "/page":
            comic, language, number = self._comic(query["path"]), query["lang"], int(query["number"])
            if language not in comic.versions:
                raise CbzError(f"Nie ma tej wersji komiksu: {language}")
            suffix, data = read_page(comic.versions[language], number)
            kept = KEPT if query.get("v") else "no-store"
            self._send(200, guess_type("page" + suffix)[0] or "application/octet-stream", data, kept)
        else:
            self._send_error(404, "Nie ma takiej strony.")

    def _post(self, body: bytes) -> None:
        if len(body) > MAX_BODY:
            self._send_error(413, "Za duże żądanie.")
            return
        # A foreign website can send a form here, but for JSON its browser asks this server first, and gets no consent.
        if self.headers.get_content_type() != "application/json":
            self._send_error(415, "Żądanie musi mieć typ application/json.")
            return
        content = json.loads(body)
        if self.path == "/api/translate":
            if not isinstance(content, dict) or not isinstance(content.get("path"), str):
                raise ValueError("no path")
            comic = self._comic(content["path"])
            if "en" not in comic.versions:
                raise CbzError("Ten komiks nie ma angielskiej wersji.")
            if self.server.translate(comic, content.get("anyway") is not True and "pl" not in comic.versions):
                self._send_json(202, {})
            else:
                self._send_error(409, "Trwa już inne tłumaczenie.")
        elif self.path == "/api/stop":
            if not isinstance(content, dict) or not isinstance(content.get("path"), str):
                raise ValueError("no path")
            # A late stop from one tab must not end a translation another tab has just started.
            if self.server.job and self.server.job.comic.id == content["path"]:
                self.server.job.stop()
            self._send_json(202, {})
        elif self.path == "/api/dismiss":
            self.server.dismiss()
            self._send_json(200, {})
        elif self.path == "/api/unread":
            if not isinstance(content, dict) or not isinstance(content.get("path"), str):
                raise ValueError("no path")
            self.server.progress.forget(self._comic(content["path"]).id)
            self._send_json(200, {})
        elif self.path == "/api/read":
            if not isinstance(content, dict) or not isinstance(content.get("path"), str):
                raise ValueError("no path")
            comic = self._comic(content["path"])
            count = len(page_sizes(next(iter(comic.versions.values()))))
            self.server.progress.save(comic.id, count, count, True)
            self._send_json(200, {})
        elif self.path == "/api/language" and isinstance(content, dict) and "folder" in content:
            # A whole directory at once, to Polish only: back to English goes one comic at a time.
            folder, subfolder = content["folder"], content.get("subfolder")
            if not isinstance(folder, str) or not isinstance(subfolder, str) or content.get("language") != "pl":
                raise ValueError("no folder or language")
            for comic in list(self.server.comics.values()):
                if (str(comic.folder), comic.subfolder) == (folder, subfolder) and list(comic.versions) == ["en"]:
                    self.server.languages.set(comic.id, "pl")
            self._send_json(200, {})
        elif self.path == "/api/language":
            if not isinstance(content, dict) or not isinstance(content.get("path"), str) or content.get("language") not in ("pl", "en"):
                raise ValueError("no path or language")
            comic = self._comic(content["path"])
            if not self.server.languages.changeable(comic):
                raise LibraryError("Języka tego komiksu nie można zmienić.")
            self.server.languages.set(comic.id, content["language"])
            self.server.refresh(comic)
            self._send_json(200, {})
        elif self.path == "/api/progress":
            if not isinstance(content, dict) or not isinstance(content.get("path"), str):
                raise ValueError("no path")
            comic = self._comic(content["path"])
            page, pages, finished = content.get("page"), content.get("pages"), content.get("finished")
            if type(page) is not int or type(pages) is not int or type(finished) is not bool or not 1 <= page <= pages:
                raise ValueError("wrong page")
            opened = content.get("opened")  # only when an entry is put back
            if opened is not None and type(opened) not in (int, float):
                raise ValueError("wrong time")
            self.server.progress.save(comic.id, page, pages, finished, opened)
            self._send_json(200, {})
        elif self.path == "/api/folders":
            if not isinstance(content, dict):
                raise ValueError("no folder")
            if content.get("pick") is True:
                # The request waits until the user closes the dialog on the Windows desktop.
                try:
                    picked = pick_folder()
                except PickerError as error:
                    self._send_error(502, str(error))
                    return
                if picked is not None:
                    self.server.folders.add(picked)
            elif isinstance(content.get("add"), str) and content["add"]:
                self.server.folders.add(Path(content["add"]))
            elif isinstance(content.get("remove"), str):
                self.server.folders.remove(Path(content["remove"]))
            else:
                raise ValueError("no folder")
            self._send_json(200, self.server.scan())
        else:
            self._send_error(404, "Nie ma takiej strony.")

    def _comic(self, path: str) -> Comic:
        """Look the path up among the listed comics; it is never used to open a file."""
        if path not in self.server.comics:
            self.server.scan()
        comic = self.server.comics.get(path)
        if comic is None:
            raise CbzError(f"Nie ma takiego komiksu: {path}")
        return comic

    def _send_error(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def _send_json(self, status: int, content: object) -> None:
        self._send(status, "application/json; charset=utf-8", json.dumps(content).encode())

    def _send(self, status: int, content_type: str, body: bytes, cache: str = "no-store") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        # The page may load nothing from the internet.
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the terminal quiet; problems are shown in the browser."""
