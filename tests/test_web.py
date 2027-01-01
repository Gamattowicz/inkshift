import json
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPResponse
from io import BytesIO
from pathlib import Path
from threading import Event, Thread
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest
from PIL import Image

import inkshift.comic
import inkshift.web
from inkshift.bubbles import Bubble, ModelError
from inkshift.cbz import CbzError
from inkshift.translate import TranslatorError
from inkshift.library import Favorites, Folders, PickerError, access_code
from inkshift.web import MAX_BODY, Job, ReaderServer, page_views
from test_cbz import fake_7z, make_archive, make_cbz, png
from test_cli import POLISH, FakeReader, fake_models

__all__ = ["fake_7z", "fake_models"]  # an autouse fixture: no test here needs the real models

TALL, WIDE = (2, 3), (4, 3)


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    folder = tmp_path.resolve() / "komiksy"
    folder.mkdir()
    return folder


@pytest.fixture
def server(folder: Path) -> Iterator[ReaderServer]:
    folders = Folders()
    folders.add(folder)
    with ReaderServer(folders, 0) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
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


def test_both_versions_of_a_page_are_served_unchanged(server: ReaderServer, folder: Path) -> None:
    english, polish = [png(), png(), png()], [png(), png(), png()]
    make_cbz(folder / "ą & b.cbz", {f"{n}.png": data for n, data in enumerate(english)})
    make_cbz(folder / "ą & b-PL.cbz", {f"{n}.png": data for n, data in enumerate(polish)})
    before = {path: path.read_bytes() for path in folder.iterdir()}

    [group] = get_json(server, "/api/comics")["folders"]
    [comic] = group.pop("comics")
    assert group == {"path": str(folder), "name": "komiksy", "available": True}
    assert comic.pop("added") > 0
    assert comic == {"path": str(folder / "ą & b.cbz"), "title": "ą & b", "versions": ["pl", "en"], "subfolder": "", "progress": None, "reading": False, "findings": None, "unread": None, "changeable": False}
    described = get_json(server, "/api/comic", path=comic["path"])
    assert described.pop("stamps").keys() == {"pl", "en"}
    assert described == {
        "title": "ą & b",
        "pages": 3,
        "sizes": [[64, 64]] * 3,
        "views": [[1], [2, 3]],
        "versions": ["pl", "en"],
        "problem": "",
        "mismatched": False,
        "report": False,
        "page": 1,
        "next": None,
        "elsewhere": None,
        "issues": [{"path": comic["path"], "title": "ą & b", "progress": None, "reading": False}],
        "changeable": False,
    }
    for language, pages in (("en", english), ("pl", polish)):
        for number, data in enumerate(pages, start=1):
            answer = get(server, "/page", path=comic["path"], lang=language, number=number)
            assert answer == (200, "image/png", data)
    assert {path: path.read_bytes() for path in folder.iterdir()} == before


def test_reader_page_and_its_fonts_are_served(server: ReaderServer) -> None:
    assert get(server, "/")[:2] == (200, "text/html; charset=utf-8")
    for name in inkshift.web.FONTS:
        assert get(server, f"/fonts/{name}")[:2] == (200, "font/ttf")
    # Only the listed names: nothing else of the package can be asked for.
    assert get(server, "/fonts/Jost-OFL.txt")[0] == 404
    assert get(server, "/fonts/../web.py")[0] == 404


def test_tiff_is_converted_for_the_browser(server: ReaderServer, folder: Path) -> None:
    buffer = BytesIO()
    Image.new("RGB", (5, 7), "red").save(buffer, "TIFF")
    make_cbz(folder / "a.cbz", {"1.tif": buffer.getvalue()})

    status, content_type, body = get(server, "/page", path=str(folder / "a.cbz"), lang="en", number=1)

    assert (status, content_type) == (200, "image/webp")
    with Image.open(BytesIO(body)) as image:
        assert (image.size, image.convert("RGB").getpixel((0, 0))) == ((5, 7), (255, 0, 0))


def test_versions_that_do_not_match_cannot_be_switched(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png(), "2.png": png()})
    make_cbz(folder / "a-PL.cbz", {"1.png": png()})
    make_cbz(folder / "b.cbz", {"1.png": png()})
    (folder / "b-PL.cbz").write_bytes(b"not a zip")

    different = get_json(server, "/api/comic", path=str(folder / "a.cbz"))
    broken = get_json(server, "/api/comic", path=str(folder / "b.cbz"))

    assert (different["versions"], different["pages"]) == (["pl"], 1)
    assert "polska 1, angielska 2" in different["problem"] and different["mismatched"]
    assert broken["versions"] == ["en"]
    assert "poprawny plik CBZ" in broken["problem"]


def test_files_outside_the_folder_are_not_served(server: ReaderServer, folder: Path) -> None:
    outside = make_cbz(folder.parent / "secret.cbz", {"1.png": png()})

    for path in ("../secret.cbz", str(outside), "nie-ma.cbz"):
        assert get(server, "/api/comic", path=path)[0] == 404
        assert get(server, "/page", path=path, lang="en", number=1)[0] == 404


def test_wrong_requests(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    page = {"path": str(folder / "a.cbz"), "lang": "en", "number": 1}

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
    assert get(server, "/page", path=str(folder / "a.cbz"))[0] == 400


def test_a_phone_gets_in_with_the_code_only(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    server.code = access_code()
    assert access_code() == server.code  # a phone let in stays so after a restart

    def ask(method: str, path: str, cookie: str = "", body: str | None = None, host: str = "192.168.0.83:8765") -> tuple[HTTPResponse, bytes]:
        connection = HTTPConnection("127.0.0.1", server.server_port)
        connection.request(method, path, body, {"Host": host, "Cookie": cookie, "Content-Type": "application/json"})
        answer = connection.getresponse()
        content = answer.read()
        connection.close()
        return answer, content

    for path in ("/api/comics", "/api/dirs", "/page", "/icon.svg", f"/api/comics?kod={server.code}"):
        assert ask("GET", path)[0].status == 403
    for cookie in ("inkshift=", "inkshift=zly", f"inne={server.code}", f"inkshift={server.code}x", "inkshift=ż".encode().decode("latin-1")):
        assert ask("GET", "/api/comics", cookie)[0].status == 403
    assert ask("POST", "/api/stop", body='{"path": "x"}')[0].status == 403
    answer, content = ask("GET", "/")
    assert answer.status == 403 and b'name="kod"' in content and server.code.encode() not in content
    answer, content = ask("GET", "/?kod=<b>zly</b>")
    assert answer.status == 403 and "Ten kod się nie zgadza" in content.decode() and b"<b>" not in content
    assert answer.getheader("Set-Cookie") is None

    answer, _ = ask("GET", f"/?kod={server.code.upper()}")  # as a phone may write it
    assert (answer.status, answer.getheader("Location")) == (303, "/")
    cookie = (answer.getheader("Set-Cookie") or "").split(";")[0]
    assert ask("GET", "/", cookie)[0].status == 200
    answer, content = ask("GET", "/api/comics", f"a=b; {cookie}")
    assert json.loads(content)["local"] is False
    progress = json.dumps({"path": str(folder / "a.cbz"), "page": 1, "pages": 1, "finished": True})
    assert ask("POST", "/api/progress", cookie, progress)[0].status == 200
    # The disk is shown and the folders are changed only on the computer.
    assert ask("GET", "/api/dirs?path=/", cookie)[0].status == 403
    assert ask("POST", "/api/folders", cookie, json.dumps({"remove": str(folder)}))[0].status == 403
    assert Folders().paths() == [folder]

    assert get_json(server, "/api/comics")["local"] is True  # this computer needs no code


def test_favorites_are_kept(server: ReaderServer, folder: Path) -> None:
    comic, series = make_cbz(folder / "a.cbz", {"1.png": png()}), folder / "seria"
    series.mkdir()
    make_cbz(series / "b.cbz", {"1.png": png()})
    assert get_json(server, "/api/comics")["favorites"] == []

    for path in (comic, series, comic):
        assert post(server, "/api/favorite", {"path": str(path), "favorite": True}) == 200
    assert get_json(server, "/api/comics")["favorites"] == [str(series), str(comic)]
    assert post(server, "/api/favorite", {"path": str(folder.parent), "favorite": True}) == 404
    assert post(server, "/api/favorite", {"path": str(comic), "favorite": 1}) == 400

    series.rename(folder / "inna")  # a mark of what is gone can still be taken away
    assert post(server, "/api/favorite", {"path": str(series), "favorite": False}) == 200
    assert Favorites().marked == [str(comic)]


def test_another_device_cannot_pass_for_this_computer(server: ReaderServer, monkeypatch: pytest.MonkeyPatch) -> None:
    server.code = access_code()
    accept = ReaderServer.get_request
    monkeypatch.setattr(ReaderServer, "get_request", lambda self: (accept(self)[0], ("192.168.0.20", 50000)))

    assert get(server, "/api/comics", host="127.0.0.1")[0] == 403


def test_without_the_code_only_this_computer_is_heard(server: ReaderServer) -> None:
    assert server.server_address[0] == "127.0.0.1"
    with ReaderServer(Folders(), 0, "abcd2345") as open_to_others:
        assert open_to_others.server_address[0] == "0.0.0.0"


def post_json(
    server: ReaderServer, path: str, content: object, content_type: str = "application/json", host: str | None = None
) -> tuple[int, Any]:
    headers = {"Content-Type": content_type} | ({"Host": host} if host else {})
    data = content if isinstance(content, bytes) else json.dumps(content).encode()
    try:
        with urlopen(Request(f"http://127.0.0.1:{server.server_port}{path}", data, headers)) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        with error:
            return error.code, json.loads(error.read())


def post(
    server: ReaderServer, path: str, content: object, content_type: str = "application/json", host: str | None = None
) -> int:
    return post_json(server, path, content, content_type, host)[0]


def finished_job(server: ReaderServer) -> Any:
    assert server.job is not None
    server.job.wait()
    return get_json(server, "/api/job")


class Gate:
    """Holds the fake reader on a page until the test lets it go."""

    def __init__(self) -> None:
        self.entered, self.opened = Event(), Event()


@pytest.fixture
def gate(monkeypatch: pytest.MonkeyPatch) -> Iterator[Gate]:
    gate = Gate()

    class HeldReader(FakeReader):
        def read(self, image: Image.Image) -> list[Bubble]:
            gate.entered.set()
            assert gate.opened.wait(10)
            return super().read(image)

    monkeypatch.setattr("inkshift.comic.BubbleReader", HeldReader)
    yield gate
    gate.opened.set()


def test_translation_runs_in_the_background(
    server: ReaderServer, folder: Path, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(FakeReader, "texts", [("HELLO", 0.99), ("PETER", 0.99)])
    blank = BytesIO()  # on random noise the text sometimes touches a dark spot, which adds a finding
    Image.new("RGB", (64, 64), "white").save(blank, "PNG")
    comic = make_cbz(folder / "a.cbz", {"1.png": blank.getvalue(), "2.png": b"x"})
    other = make_cbz(folder / "b.cbz", {"1.png": png()})
    before = comic.read_bytes()
    assert get_json(server, "/api/job") == {"state": "idle"}

    assert post(server, "/api/translate", {"path": str(folder / "a.cbz")}) == 202
    assert gate.entered.wait(10)

    job = get_json(server, "/api/job")
    assert (job["state"], job["path"], job["title"], job["page"], job["pages"]) == ("running", str(folder / "a.cbz"), "a", 1, 2)
    assert post(server, "/api/translate", {"path": str(folder / "b.cbz")}) == 409
    assert get(server, "/page", path=str(folder / "b.cbz"), lang="en", number=1)[0] == 200
    gate.opened.set()
    job = finished_job(server)
    assert (job["state"], job["findings"], job["error"]) == ("done", 2, "")

    assert sorted(path.name for path in folder.iterdir()) == ["a-PL.cbz", "a.cbz", other.name]
    assert comic.read_bytes() == before
    assert get_json(server, "/api/comic", path=str(folder / "a.cbz"))["report"] is True
    findings = {item["title"]: item["findings"] for item in get_json(server, "/api/comics")["folders"][0]["comics"]}
    assert findings == {"a": 2, "b": None}
    report = get_json(server, "/api/report", path=str(folder / "a.cbz"))
    assert report["total"] == 2
    [[finding], [damaged]] = report["places"]  # in the order of the pages
    assert (damaged["title"], damaged["page"]) == ("Uszkodzone strony", 2)
    assert finding == {"title": "Nieprzetłumaczone", "kind": "untranslated", "page": 1, "bubble": 2, "box": [2, 14, 60, 24], "detail": "PETER"}
    assert get(server, "/api/report", path=str(folder / "b.cbz"))[0] == 404


def test_only_one_of_many_simultaneous_starts_wins(server: ReaderServer, folder: Path, gate: Gate) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})

    with ThreadPoolExecutor(10) as pool:
        statuses = list(pool.map(lambda _: post(server, "/api/translate", {"path": str(folder / "a.cbz")}), range(10)))
    gate.opened.set()
    finished_job(server)

    assert sorted(statuses) == [202] + [409] * 9
    assert sorted(path.name for path in folder.iterdir()) == ["a-PL.cbz", "a.cbz"]


@pytest.mark.parametrize("pages", [1, 2])  # stopped before saving, and before the next page
def test_stopped_translation_leaves_nothing(server: ReaderServer, folder: Path, gate: Gate, pages: int) -> None:
    comic = make_cbz(folder / "a.cbz", {f"{number}.png": png() for number in range(pages)})
    assert post(server, "/api/stop", {"path": str(folder / "a.cbz")}) == 202  # nothing to stop yet
    assert post(server, "/api/translate", {"path": str(folder / "a.cbz")}) == 202
    assert gate.entered.wait(10)

    assert post(server, "/api/stop", {"path": str(folder / "b.cbz")}) == 202  # a late stop meant for another comic
    assert get_json(server, "/api/job")["stopping"] is False
    assert post(server, "/api/stop", {"path": str(folder / "a.cbz")}) == 202
    assert get_json(server, "/api/job")["stopping"] is True
    gate.opened.set()

    job = finished_job(server)
    assert (job["state"], job["stopping"]) == ("stopped", False)
    assert list(folder.iterdir()) == [comic]
    assert post(server, "/api/translate", {"path": str(folder / "a.cbz")}) == 202
    assert finished_job(server)["state"] == "done"


def test_stop_is_not_offered_while_saving(server: ReaderServer, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    gate, save = Gate(), inkshift.comic.save_comic

    def held_save(*args: Any) -> Any:
        gate.entered.set()
        assert gate.opened.wait(10)
        return save(*args)

    monkeypatch.setattr("inkshift.comic.save_comic", held_save)
    assert post(server, "/api/translate", {"path": str(folder / "a.cbz")}) == 202
    assert gate.entered.wait(10)
    assert post(server, "/api/stop", {"path": str(folder / "a.cbz")}) == 202
    job = get_json(server, "/api/job")
    assert (job["saving"], job["stopping"]) == (True, False)
    assert post(server, "/api/dismiss", {}) == 200
    assert get_json(server, "/api/job")["saving"]  # a running one cannot be dismissed
    gate.opened.set()

    job = finished_job(server)
    assert (job["state"], job["saving"]) == ("done", False)  # the page must not say it is still saving
    assert sorted(path.name for path in folder.iterdir()) == ["a-PL.cbz", "a.cbz"]
    assert post(server, "/api/dismiss", {}) == 200
    assert get_json(server, "/api/job") == {"state": "idle"}


def test_a_polish_comic_is_recognised_before_it_is_translated(server: ReaderServer, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    text = "NIE WIEM, CO TO JEST. MOŻE JUŻ TYLKO TAK?"
    monkeypatch.setattr(FakeReader, "texts", [(text, 0.99)])
    monkeypatch.setitem(POLISH, text, "x")
    comic = {"path": str(folder / "a.cbz")}
    assert post(server, "/api/translate", comic) == 202
    job = finished_job(server)
    assert (job["state"], job["error"]) == ("polish", "")
    assert [path.name for path in folder.iterdir()] == ["a.cbz"]
    assert post(server, "/api/translate", comic | {"anyway": True}) == 202  # the user knows better
    assert finished_job(server)["state"] == "done"


def test_a_failed_save_gives_its_reason(server: ReaderServer, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})

    def full(*args: Any) -> Any:
        raise CbzError("Brak miejsca na dysku.")

    monkeypatch.setattr("inkshift.comic.save_comic", full)
    assert post(server, "/api/translate", {"path": str(folder / "a.cbz")}) == 202
    job = finished_job(server)
    assert (job["state"], job["saving"], job["error"]) == ("failed", False, "Brak miejsca na dysku.")


def test_a_comic_is_marked_unread_and_polish(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png(), "2.png": png()})
    make_cbz(folder / "b-PL.cbz", {"1.png": png()})
    comic = {"path": str(folder / "a.cbz")}
    assert post(server, "/api/progress", comic | {"page": 2, "pages": 2, "finished": True}) == 200
    listed = lambda: get_json(server, "/api/comics")["folders"][0]["comics"][0]
    before = listed()["progress"]
    assert post(server, "/api/marks", {"marks": {comic["path"]: None}}) == 200
    assert listed()["progress"] is None
    assert post(server, "/api/marks", {"marks": {comic["path"]: before, str(folder / "nie-ma.cbz"): None}}) == 404
    assert listed()["progress"] is None  # all or nothing
    assert post(server, "/api/marks", {"marks": {comic["path"]: before, str(folder / "b-PL.cbz"): before}}) == 200
    assert listed()["progress"] == before
    assert post(server, "/api/marks", {"marks": {comic["path"]: before | {"page": 3}}}) == 400

    assert post(server, "/api/language", comic | {"language": "pl"}) == 200
    assert listed()["versions"] == ["pl"] and listed()["changeable"]
    assert get_json(server, "/api/comic", **comic)["versions"] == ["pl"]
    assert post(server, "/api/translate", comic) == 404  # there is nothing English to translate
    assert post(server, "/api/language", comic | {"language": "de"}) == 400
    assert post(server, "/api/language", {"path": str(folder / "b-PL.cbz"), "language": "en"}) == 400  # our own translation
    assert post(server, "/api/language", comic | {"language": "en"}) == 200
    assert listed()["versions"] == ["en"]


@pytest.mark.parametrize(
    ("error", "message"), [(TranslatorError("ollama serve"), "ollama serve"), (RuntimeError("bum"), "Nieoczekiwany błąd")]
)
def test_failed_translation_does_not_block_the_next(
    server: ReaderServer, folder: Path, monkeypatch: pytest.MonkeyPatch, error: Exception, message: str
) -> None:
    def fail() -> None:
        raise error

    comic = make_cbz(folder / "a.cbz", {"1.png": png()})
    with monkeypatch.context() as patch:
        patch.setattr("inkshift.comic.Translator", fail)
        assert post(server, "/api/translate", {"path": str(folder / "a.cbz")}) == 202
        job = finished_job(server)
    assert job["state"] == "failed" and message in job["error"]
    assert list(folder.iterdir()) == [comic]

    assert post(server, "/api/translate", {"path": str(folder / "a.cbz")}) == 202
    assert finished_job(server)["state"] == "done"


def test_wrong_posts_start_nothing(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    make_cbz(folder / "b-PL.cbz", {"1.png": png()})
    content = {"path": str(folder / "a.cbz")}

    for content_type in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data"):
        assert post(server, "/api/translate", content, content_type) == 415
    assert post(server, "/api/translate", content, host="evil.example") == 403
    assert post(server, "/api/translate", {"path": "a.cbz"}) == 404  # not a full path
    assert post(server, "/api/translate", {"path": str(folder / "b-PL.cbz")}) == 404
    assert post(server, "/api/nie-ma", content) == 404
    for wrong in (b"", b"{", b"\xff", b"[" * 60_000, [], {}, {"path": 1}):
        assert post(server, "/api/translate", wrong) == 400
        assert post(server, "/api/stop", wrong) == 400
        assert post(server, "/api/marks", wrong) == 400
        assert post(server, "/api/language", wrong) == 400
    assert post(server, "/api/translate", b" " * (MAX_BODY + 1)) == 413
    assert server.job is None


def test_folders_are_added_and_removed(server: ReaderServer, folder: Path, tmp_path: Path) -> None:
    other = tmp_path.resolve() / "inne"
    (other / "seria").mkdir(parents=True)
    make_cbz(other / "seria" / "a.cbz", {"1.png": png()})

    status, library = post_json(server, "/api/folders", {"add": str(other)})
    assert status == 200
    assert [(group["name"], len(group["comics"])) for group in library["folders"]] == [("komiksy", 0), ("inne", 1)]
    [comic] = library["folders"][1]["comics"]
    assert (comic["path"], comic["subfolder"]) == (str(other / "seria" / "a.cbz"), "seria")
    assert get_json(server, "/api/comic", path=comic["path"])["pages"] == 1

    status, library = post_json(server, "/api/folders", {"remove": str(folder)})
    assert (status, [group["name"] for group in library["folders"]]) == (200, ["inne"])
    assert folder.is_dir()


def test_wrong_folders_change_nothing(server: ReaderServer, folder: Path) -> None:
    status, answer = post_json(server, "/api/folders", {"add": str(folder / "nie-ma")})
    assert status == 400 and "Nie znaleziono folderu" in answer["error"]
    status, answer = post_json(server, "/api/folders", {"add": str(folder.parent)})
    assert status == 400 and "zawiera folder" in answer["error"]
    for content_type in ("application/x-www-form-urlencoded", "multipart/form-data"):
        assert post(server, "/api/folders", {"remove": str(folder)}, content_type) == 415
    for wrong in ({}, {"add": ""}, {"add": 1}, []):
        assert post(server, "/api/folders", wrong) == 400
    assert server.folders.paths() == [folder]


def test_unavailable_folder_is_listed_without_comics(server: ReaderServer, folder: Path) -> None:
    folder.rename(folder.with_name("gdzie-indziej"))

    [group] = get_json(server, "/api/comics")["folders"]

    assert (group["available"], group["comics"]) == (False, [])


def test_dirs_are_browsed_without_hidden_ones(server: ReaderServer, folder: Path) -> None:
    for name in ("seria", ".ukryty"):
        (folder / name).mkdir()

    assert get_json(server, "/api/dirs", path=str(folder)) == {
        "path": str(folder),
        "parent": str(folder.parent),
        "dirs": ["seria"],
    }
    assert get_json(server, "/api/dirs")["path"] == str(Path.home().resolve())
    status, _, body = get(server, "/api/dirs", path=str(folder / "nie-ma"))
    assert status == 404 and "Nie można otworzyć" in json.loads(body)["error"]


def test_folder_is_picked_in_the_windows_dialog(
    server: ReaderServer, folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = tmp_path.resolve() / "inne"
    other.mkdir()
    answers: list[Path | None] = [None, other]

    def pick() -> Path | None:
        if not answers:
            raise PickerError("Nie udało się otworzyć okna wyboru folderu: brak")
        return answers.pop(0)

    monkeypatch.setattr("inkshift.web.pick_folder", pick)
    assert post(server, "/api/folders", {"pick": True}) == 200  # cancelled
    assert server.folders.paths() == [folder]
    status, library = post_json(server, "/api/folders", {"pick": True})
    assert status == 200 and [group["path"] for group in library["folders"]] == [str(folder), str(other)]
    status, answer = post_json(server, "/api/folders", {"pick": True})
    assert status == 502 and "okna wyboru" in answer["error"]
    assert post(server, "/api/folders", {"pick": True}, "text/plain") == 415


def test_cover_is_served(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png((640, 960))})
    make_cbz(folder / "b.cbz", {"1.png": b"x"})

    status, content_type, body = get(server, "/cover", path=str(folder / "a.cbz"))

    assert (status, content_type) == (200, "image/webp")
    with Image.open(BytesIO(body)) as image:
        assert image.size == (320, 480)
    status, _, body = get(server, "/cover", path=str(folder / "b.cbz"))  # a damaged first page
    assert status == 404 and "unreadable" not in json.loads(body)
    assert get(server, "/cover", path=str(folder.parent / "c.cbz"))[0] == 404


@pytest.mark.parametrize(
    ("name", "content", "format", "notice"),
    [
        ("a.cbr", b"Rar!\x1a\x07\x00 rest", "CBR", "Do plików CBR potrzebny jest 7-Zip."),  # 7-Zip is missing
        ("a.cbz", b"%PDF-1.7", "PDF", "To plik PDF. Czytnik jeszcze go nie otwiera."),
        ("a.cbz", b"not a zip", None, "Tego pliku nie da się otworzyć."),
    ],
)
def test_unreadable_file_is_named_on_its_cover(
    server: ReaderServer, folder: Path, name: str, content: bytes, format: str | None, notice: str
) -> None:
    (folder / name).write_bytes(content)

    status, _, body = get(server, "/cover", path=str(folder / name))

    answer = json.loads(body)
    assert (status, answer["unreadable"], answer["format"], answer["notice"]) == (404, True, format, notice)
    if format == "CBR":
        assert "7-zip.org" in answer["error"]  # the full message says where to get it


def test_rar_is_read_and_has_a_cover(server: ReaderServer, folder: Path, fake_7z: list[Path]) -> None:
    pages = [png((640, 960)), png()]
    comic = make_archive(folder / "a.cbz", {"1.png": pages[0], "2.png": pages[1]})

    assert get_json(server, "/api/comic", path=str(comic))["pages"] == 2
    assert get(server, "/page", path=str(comic), lang="en", number=2) == (200, "image/png", pages[1])
    assert get(server, "/cover", path=str(comic))[:2] == (200, "image/webp")
    assert fake_7z == [comic]  # the cover found it unpacked for reading


def test_a_page_with_the_version_of_its_file_may_be_kept(server: ReaderServer, folder: Path) -> None:
    comic = make_cbz(folder / "a.cbz", {"1.png": png()})
    stamp = get_json(server, "/api/comic", path=str(comic))["stamps"]["en"]

    def cache(**query: object) -> str:
        url = f"http://127.0.0.1:{server.server_port}/page?{urlencode({'path': str(comic), 'lang': 'en', 'number': 1} | query)}"
        with urlopen(url) as response:
            return str(response.headers["Cache-Control"])

    assert cache(v=stamp) == "private, max-age=31536000, immutable"
    assert cache() == "no-store"  # an old address may show another file
    make_cbz(comic, {"1.png": png(), "2.png": png()})
    assert get_json(server, "/api/comic", path=str(comic))["stamps"]["en"] != stamp


def test_small_pictures_of_pages_are_served(server: ReaderServer, folder: Path) -> None:
    comic = make_cbz(folder / "a.cbz", {"1.png": png((640, 960)), "2.png": b"broken"})
    stamp = get_json(server, "/api/comic", path=str(comic))["stamps"]["en"]
    url = f"http://127.0.0.1:{server.server_port}/thumb?{urlencode({'path': str(comic), 'lang': 'en', 'number': 1, 'v': stamp})}"

    with urlopen(url) as response:
        assert (response.headers["Content-Type"], response.headers["Cache-Control"]) == ("image/webp", "private, max-age=31536000, immutable")
        assert Image.open(BytesIO(response.read())).width == 320
    status, _, body = get(server, "/thumb", path=str(comic), lang="en", number=2)
    assert (status, json.loads(body)["error"]) == (404, "Strony 2 nie da się pokazać.")
    assert get(server, "/thumb", path=str(comic), lang="pl", number=1)[0] == 404  # no Polish version


def test_next_issue_is_the_next_comic_of_the_directory(server: ReaderServer, folder: Path) -> None:
    (folder / "inne").mkdir()
    for name in ("Seria 10.cbz", "Seria 2.cbz", "Seria 3-PL.cbz", "inne/Seria 11.cbz"):
        make_cbz(folder / name, {"1.png": png()})

    def following(name: str) -> object:
        return get_json(server, "/api/comic", path=str(folder / name))["next"]

    assert following("Seria 2.cbz") == {"path": str(folder / "Seria 3-PL.cbz"), "title": "Seria 3", "versions": ["pl"]}  # 2 before 10
    assert following("Seria 3-PL.cbz") == {"path": str(folder / "Seria 10.cbz"), "title": "Seria 10", "versions": ["en"]}
    assert following("Seria 10.cbz") is None  # not the one in another directory
    assert following("inne/Seria 11.cbz") is None


def test_the_time_left_comes_from_the_pages_done(server: ReaderServer, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    server.scan()
    job = Job(server.comics[str(folder / "a.cbz")])  # not started: its steps are called by hand
    now = [100.0]
    monkeypatch.setattr(inkshift.web.time, "monotonic", lambda: now[0])

    assert job.describe()["left"] is None  # preparing
    job._on_page(1, 4)
    now[0] = 130
    assert job.describe()["left"] is None  # no page done yet
    job._on_page(2, 4)
    assert job.describe()["left"] == 90  # 30 s a page, 3 pages to go
    now[0] = 150
    job._on_page(3, 4)
    assert job.describe()["left"] == 50  # 25 s a page now, 2 to go


def test_after_the_last_issue_comes_the_comic_being_read(server: ReaderServer, folder: Path) -> None:
    (folder / "inne").mkdir()
    for name in ("Seria 1.cbz", "Seria 2.cbz", "inne/a.cbz", "inne/b.cbz", "inne/c.cbz"):
        make_cbz(folder / name, {"1.png": png(), "2.png": png()})

    def elsewhere(name: str) -> object:
        return get_json(server, "/api/comic", path=str(folder / name))["elsewhere"]

    assert elsewhere("Seria 2.cbz") is None  # nothing is being read
    for name, finished in (("inne/a.cbz", False), ("inne/b.cbz", True), ("Seria 2.cbz", False)):
        assert post(server, "/api/progress", {"path": str(folder / name), "page": 1, "pages": 2, "finished": finished}) == 200
    assert elsewhere("Seria 2.cbz") == {"path": str(folder / "inne/a.cbz"), "title": "a"}  # not itself, not a finished one
    assert elsewhere("inne/c.cbz") == {"path": str(folder / "Seria 2.cbz"), "title": "Seria 2"}  # the latest
    assert elsewhere("Seria 1.cbz") is None  # it has a next issue
    assert post(server, "/api/progress", {"path": str(folder / "inne/b.cbz"), "page": 3, "pages": 9, "finished": False}) == 200
    assert elsewhere("inne/c.cbz") == {"path": str(folder / "inne/b.cbz"), "title": "b"}  # finished before, now read again


def test_reading_progress_is_kept_on_the_server(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {f"{number}.png": png() for number in range(3)})
    comic = str(folder / "a.cbz")

    assert post(server, "/api/progress", {"path": comic, "page": 3, "pages": 3, "finished": True}) == 200
    assert post(server, "/api/progress", {"path": comic, "page": 2, "pages": 3, "finished": False}) == 200

    [item] = get_json(server, "/api/comics")["folders"][0]["comics"]
    assert {key: item["progress"][key] for key in ("page", "pages", "finished")} == {"page": 2, "pages": 3, "finished": True}
    assert get_json(server, "/api/comic", path=comic)["page"] == 2
    with ReaderServer(server.folders, 0) as restarted:
        assert restarted.progress.get(comic) == server.progress.get(comic)


def test_wrong_progress_is_refused(server: ReaderServer, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    good = {"path": str(folder / "a.cbz"), "page": 1, "pages": 1, "finished": False}

    assert post(server, "/api/progress", good | {"path": str(folder / "b.cbz")}) == 404
    for wrong in ({"page": 0}, {"page": 2}, {"page": "1"}, {"pages": 1.0}, {"finished": 1}, {"path": 1}):
        assert post(server, "/api/progress", good | wrong) == 400
    assert post(server, "/api/progress", good, "application/x-www-form-urlencoded") == 415
    assert server.progress.get(str(folder / "a.cbz")) is None


def test_panels_and_a_missing_model(server: ReaderServer, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    comic = make_cbz(folder / "a.cbz", {"1.png": png()})
    monkeypatch.setattr("inkshift.web.find_panels", lambda data: [(0, 0, 1, 0.5)])
    assert get_json(server, "/api/panels", path=comic, number=1) == {"panels": [[0, 0, 1, 0.5]]}

    def missing(data: bytes) -> list[object]:
        raise ModelError("brak sieci")

    monkeypatch.setattr("inkshift.web.find_panels", missing)
    assert get(server, "/api/panels", path=comic, number=1)[0] == 503
