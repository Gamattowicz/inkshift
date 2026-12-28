import json
import re
import sys
import traceback
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from inkshift.bubbles import ModelError
from inkshift.cbz import CbzError, natural_key, page_sizes, read_page, read_report
from inkshift.comic import KINDS, Report, translate_comic
from inkshift.translate import TranslatorError

PORT = 8765  # fixed: the browser remembers the last page per address, and the port is part of it
MAX_BODY = 64 * 1024  # bytes; a request holds one path
POLISH_NAME = re.compile(r"(.+)-PL(?: \(\d+\))?")  # the names given by save_comic


@dataclass(frozen=True)
class Comic:
    id: str  # path relative to the folder
    title: str
    versions: dict[str, Path]  # "pl", "en" or both


def list_comics(folder: Path) -> list[Comic]:
    """Find the comics in the folder and below, each original joined with its newest Polish version."""
    files = [
        path
        for path in folder.rglob("*")
        if path.suffix.lower() == ".cbz"
        and not any(part.startswith(".") for part in path.relative_to(folder).parts)
        and path.is_file()
    ]
    originals: list[Path] = []
    polish: defaultdict[tuple[Path, str], list[Path]] = defaultdict(list)
    for path in files:
        if match := POLISH_NAME.fullmatch(path.stem):
            polish[path.parent, match[1]].append(path)
        else:
            originals.append(path)
    newest = {key: max(paths, key=lambda path: path.stat().st_mtime) for key, paths in polish.items()}

    found: list[tuple[Path, str, dict[str, Path]]] = []
    for path in originals:
        translated = newest.get((path.parent, path.stem))
        found.append((path, path.stem, ({"pl": translated} if translated else {}) | {"en": path}))
    known = {(path.parent, path.stem) for path in originals}
    found += [(path, key[1], {"pl": path}) for key, path in newest.items() if key not in known]

    comics = [Comic(path.relative_to(folder).as_posix(), title, versions) for path, title, versions in found]
    return sorted(comics, key=lambda comic: natural_key(comic.id))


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
    for language, path in comic.versions.items():
        try:
            sizes[language] = page_sizes(path)
        except CbzError as error:
            problem = str(error)
    if not sizes:
        raise CbzError(problem)
    if len({len(pages) for pages in sizes.values()}) > 1:
        problem = f"Wersje mają różną liczbę stron: polska {len(sizes['pl'])}, angielska {len(sizes['en'])}."
        del sizes["en"]
    shown = next(iter(sizes.values()))
    return {
        "title": comic.title,
        "pages": len(shown),
        "sizes": shown,
        "views": page_views(shown),
        "versions": list(sizes),
        "problem": problem,
        "report": find_report(comic) is not None,
    }


class _Stopped(Exception):
    """The user stopped the translation."""


class Job:
    """One translation in the background. Its state outlives the browser tab that started it."""

    def __init__(self, comic: Comic) -> None:
        self.comic = comic
        self.state = "preparing"  # then "running", and at the end "done", "stopped" or "failed"
        self.page = self.pages = 0
        self.findings = 0
        self.error = ""
        self.saving = False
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
            "saving": self.saving,
            "path": self.comic.id,
            "title": self.comic.title,
            "page": self.page,
            "pages": self.pages,
            "findings": self.findings,
            "error": self.error,
        }

    def _run(self) -> None:
        # Every exception must end the job: one left active would block all later translations.
        try:
            _, report = translate_comic(self.comic.versions["en"], self._on_page, self._on_save)
            self.findings = len(report.findings)
            self.state = "done"
        except _Stopped:
            self.state = "stopped"
        except (CbzError, ModelError, TranslatorError) as error:
            self.error = str(error)
            self.state = "failed"
        except Exception as error:
            traceback.print_exc()
            self.error = f"Nieoczekiwany błąd, szczegóły są w terminalu: {error!r}"
            self.state = "failed"

    def _on_page(self, number: int, total: int) -> None:
        self._check()
        self.page, self.pages = number, total
        self.state = "running"

    def _on_save(self) -> None:
        self._check()
        self.saving = True  # from here on a stop would come too late, so it is no longer offered

    def _check(self) -> None:
        if self._stop.is_set():
            raise _Stopped


class ReaderServer(ThreadingHTTPServer):
    """The comics in one folder, for browsers on this computer: reading them and translating one at a time."""

    def __init__(self, folder: Path, port: int = PORT) -> None:
        super().__init__(("127.0.0.1", port), _Handler)
        self.folder = folder
        self.comics: dict[str, Comic] = {}
        self.job: Job | None = None
        self._job_lock = Lock()

    def translate(self, comic: Comic) -> bool:
        """Start translating the comic; return False when another translation is still running."""
        with self._job_lock:
            if self.job and self.job.active:
                return False
            self.job = Job(comic)
            self.job.start()
            return True

    def scan(self) -> list[Comic]:
        comics = list_comics(self.folder)
        self.comics = {comic.id: comic for comic in comics}
        return comics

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
        except (KeyError, ValueError, RecursionError):
            self._send_error(400, "Niepoprawne żądanie.")

    def _get(self) -> None:
        url = urlsplit(self.path)
        query = dict(parse_qsl(url.query))
        if url.path == "/":
            self._send(200, "text/html; charset=utf-8", Path(__file__).with_name("reader.html").read_bytes())
        elif url.path == "/ComicNeue-Bold.ttf":
            self._send(200, "font/ttf", Path(__file__).with_name("ComicNeue-Bold.ttf").read_bytes())
        elif url.path == "/api/comics":
            comics = [
                {"path": comic.id, "title": comic.title, "versions": list(comic.versions)}
                for comic in self.server.scan()
            ]
            self._send_json(200, comics)
        elif url.path == "/api/comic":
            self.server.scan()  # a translation may have been added since the list was shown
            self._send_json(200, describe(self._comic(query["path"])))
        elif url.path == "/api/report":
            report = find_report(self._comic(query["path"]))
            if report is None:
                raise CbzError("Ten komiks nie ma raportu.")
            groups = [
                {"title": title, "findings": [asdict(finding) for finding in report.of_kind(kind)]}
                for kind, title in KINDS.items()
                if report.of_kind(kind)
            ]
            self._send_json(200, {"total": report.total, "groups": groups})
        elif url.path == "/api/job":
            job = self.server.job
            self._send_json(200, job.describe() if job else {"state": "idle"})
        elif url.path == "/page":
            comic, language, number = self._comic(query["path"]), query["lang"], int(query["number"])
            if language not in comic.versions:
                raise CbzError(f"Nie ma tej wersji komiksu: {language}")
            suffix, data = read_page(comic.versions[language], number)
            self._send(200, guess_type("page" + suffix)[0] or "application/octet-stream", data)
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
            if self.server.translate(comic):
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

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        # The page may load nothing from the internet.
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the terminal quiet; problems are shown in the browser."""
