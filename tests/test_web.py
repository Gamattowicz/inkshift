import json
import os
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from threading import Thread
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest
from PIL import Image

from inkshift.web import ReaderServer, list_comics, page_views
from test_cbz import make_cbz, png

TALL, WIDE = (2, 3), (4, 3)


@pytest.fixture
def server(tmp_path: Path) -> Iterator[ReaderServer]:
    folder = tmp_path / "komiksy"
    folder.mkdir()
    with ReaderServer(folder, 0) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        yield server
        server.shutdown()
        thread.join()


def get(server: ReaderServer, path: str, /, host: str | None = None, **query: object) -> tuple[int, str, bytes]:
    url = f"http://127.0.0.1:{server.server_port}{path}?{urlencode(query)}"
    try:
        with urlopen(Request(url, headers={"Host": host} if host else {})) as response:
            return response.status, response.headers["Content-Type"], response.read()
    except HTTPError as error:
        with error:
            return error.code, error.headers["Content-Type"], error.read()


def get_json(server: ReaderServer, path: str, /, **query: object) -> Any:
    status, _, body = get(server, path, **query)
    assert status == 200
    return json.loads(body)


@pytest.mark.parametrize(
    ("sizes", "views"),
    [
        ([TALL], [[1]]),
        ([TALL] * 5, [[1], [2, 3], [4, 5]]),
        ([TALL] * 4, [[1], [2, 3], [4]]),
        ([TALL, TALL, TALL, WIDE, TALL, TALL], [[1], [2, 3], [4], [5, 6]]),
        ([TALL, TALL, WIDE, TALL, TALL], [[1], [2], [3], [4, 5]]),
        ([WIDE, TALL, TALL], [[1], [2, 3]]),
        ([TALL, None, TALL], [[1], [2, 3]]),
    ],
)
def test_pages_are_grouped_as_in_a_book(sizes: list[tuple[int, int] | None], views: list[list[int]]) -> None:
    assert page_views(sizes) == views


def test_original_is_joined_with_its_newest_polish_version(tmp_path: Path) -> None:
    (tmp_path / "seria").mkdir()
    (tmp_path / ".inkshift-x").mkdir()
    names = ["a 10.cbz", "a 2.cbz", "a 2-PL.cbz", "a 2-PL (2).cbz", "seria/a 2.CBZ", "seria/b-PL.cbz"]
    for age, name in enumerate([*names, ".inkshift-x/comic.cbz", "notatki.txt"]):
        (tmp_path / name).touch()
        os.utime(tmp_path / name, (1000 - age, 1000 - age))  # a 2-PL.cbz is newer than a 2-PL (2).cbz

    found = {
        comic.id: (comic.title, {language: path.name for language, path in comic.versions.items()})
        for comic in list_comics(tmp_path)
    }

    assert found == {
        "a 2.cbz": ("a 2", {"pl": "a 2-PL.cbz", "en": "a 2.cbz"}),
        "a 10.cbz": ("a 10", {"en": "a 10.cbz"}),
        "seria/a 2.CBZ": ("a 2", {"en": "a 2.CBZ"}),
        "seria/b-PL.cbz": ("b", {"pl": "b-PL.cbz"}),
    }
    assert list(found) == ["a 2.cbz", "a 10.cbz", "seria/a 2.CBZ", "seria/b-PL.cbz"]


def test_both_versions_of_a_page_are_served_unchanged(server: ReaderServer) -> None:
    english, polish = [png(), png(), png()], [png(), png(), png()]
    make_cbz(server.folder / "ą & b.cbz", {f"{n}.png": data for n, data in enumerate(english)})
    make_cbz(server.folder / "ą & b-PL.cbz", {f"{n}.png": data for n, data in enumerate(polish)})
    before = {path: path.read_bytes() for path in server.folder.iterdir()}

    [comic] = get_json(server, "/api/comics")
    assert comic == {"path": "ą & b.cbz", "title": "ą & b", "versions": ["pl", "en"]}
    assert get_json(server, "/api/comic", path=comic["path"]) == {
        "title": "ą & b",
        "pages": 3,
        "sizes": [[64, 64]] * 3,
        "views": [[1], [2, 3]],
        "versions": ["pl", "en"],
        "problem": "",
    }
    for language, pages in (("en", english), ("pl", polish)):
        for number, data in enumerate(pages, start=1):
            answer = get(server, "/page", path=comic["path"], lang=language, number=number)
            assert answer == (200, "image/png", data)
    assert {path: path.read_bytes() for path in server.folder.iterdir()} == before


def test_reader_page_and_its_font_are_served(server: ReaderServer) -> None:
    assert get(server, "/")[:2] == (200, "text/html; charset=utf-8")
    assert get(server, "/ComicNeue-Bold.ttf")[:2] == (200, "font/ttf")


def test_tiff_is_converted_for_the_browser(server: ReaderServer) -> None:
    buffer = BytesIO()
    Image.new("RGB", (5, 7), "red").save(buffer, "TIFF")
    make_cbz(server.folder / "a.cbz", {"1.tif": buffer.getvalue()})

    status, content_type, body = get(server, "/page", path="a.cbz", lang="en", number=1)

    assert (status, content_type) == (200, "image/webp")
    with Image.open(BytesIO(body)) as image:
        assert (image.size, image.convert("RGB").getpixel((0, 0))) == ((5, 7), (255, 0, 0))


def test_versions_that_do_not_match_cannot_be_switched(server: ReaderServer) -> None:
    make_cbz(server.folder / "a.cbz", {"1.png": png(), "2.png": png()})
    make_cbz(server.folder / "a-PL.cbz", {"1.png": png()})
    make_cbz(server.folder / "b.cbz", {"1.png": png()})
    (server.folder / "b-PL.cbz").write_bytes(b"not a zip")

    different = get_json(server, "/api/comic", path="a.cbz")
    broken = get_json(server, "/api/comic", path="b.cbz")

    assert (different["versions"], different["pages"]) == (["pl"], 1)
    assert "polska 1, angielska 2" in different["problem"]
    assert broken["versions"] == ["en"]
    assert "poprawny plik CBZ" in broken["problem"]


def test_files_outside_the_folder_are_not_served(server: ReaderServer) -> None:
    outside = make_cbz(server.folder.parent / "secret.cbz", {"1.png": png()})

    for path in ("../secret.cbz", str(outside), "nie-ma.cbz"):
        assert get(server, "/api/comic", path=path)[0] == 404
        assert get(server, "/page", path=path, lang="en", number=1)[0] == 404


def test_wrong_requests(server: ReaderServer) -> None:
    make_cbz(server.folder / "a.cbz", {"1.png": png()})
    page = {"path": "a.cbz", "lang": "en", "number": 1}

    assert get(server, "/", host="evil.example")[0] == 403
    assert get(server, "/page", host=f"evil.example:{server.server_port}", **page)[0] == 403
    assert get(server, "/", host="127.0.0.1.evil.example")[0] == 403
    assert get(server, "/", host=f"localhost:{server.server_port}")[0] == 200
    assert get(server, "/", host="127.0.0.1:1")[0] == 200  # a forwarded port
    assert get(server, "/nie-ma")[0] == 404
    assert get(server, "/page", **page | {"number": 2})[0] == 404
    assert get(server, "/page", **page | {"number": 0})[0] == 404
    assert get(server, "/page", **page | {"lang": "pl"})[0] == 404
    assert get(server, "/page", **page | {"number": "x"})[0] == 400
    assert get(server, "/page", path="a.cbz")[0] == 400
