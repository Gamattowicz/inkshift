import json
import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from mimetypes import guess_type
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from inkshift.cbz import CbzError, natural_key, page_sizes, read_page

PORT = 8765  # fixed: the browser remembers the last page per address, and the port is part of it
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
    }


class ReaderServer(ThreadingHTTPServer):
    """Read-only access to the comics in one folder, for browsers on this computer."""

    def __init__(self, folder: Path, port: int = PORT) -> None:
        super().__init__(("127.0.0.1", port), _Handler)
        self.folder = folder
        self.comics: dict[str, Comic] = {}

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
        # Without this check a foreign website could point its own domain at this server and read the comics.
        # The port may differ from ours: editors such as VS Code forward it from WSL under another number.
        if self.headers.get("Host", "").split(":")[0] not in {"127.0.0.1", "localhost"}:
            self._send_error(403, "Czytnik działa tylko pod adresem 127.0.0.1.")
            return
        url = urlsplit(self.path)
        query = dict(parse_qsl(url.query))
        try:
            if url.path == "/":
                self._send(200, "text/html; charset=utf-8", Path(__file__).with_name("reader.html").read_bytes())
            elif url.path == "/ComicNeue-Bold.ttf":
                self._send(200, "font/ttf", Path(__file__).with_name("ComicNeue-Bold.ttf").read_bytes())
            elif url.path == "/api/comics":
                self._send_json(
                    200,
                    [
                        {"path": comic.id, "title": comic.title, "versions": list(comic.versions)}
                        for comic in self.server.scan()
                    ],
                )
            elif url.path == "/api/comic":
                self.server.scan()  # a translation may have been added since the list was shown
                self._send_json(200, describe(self._comic(query["path"])))
            elif url.path == "/page":
                comic, language, number = self._comic(query["path"]), query["lang"], int(query["number"])
                if language not in comic.versions:
                    raise CbzError(f"Nie ma tej wersji komiksu: {language}")
                suffix, data = read_page(comic.versions[language], number)
                self._send(200, guess_type("page" + suffix)[0] or "application/octet-stream", data)
            else:
                self._send_error(404, "Nie ma takiej strony.")
        except CbzError as error:
            self._send_error(404, str(error))
        except (KeyError, ValueError):
            self._send_error(400, "Niepoprawny adres.")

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
