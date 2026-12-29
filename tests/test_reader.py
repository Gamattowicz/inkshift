"""The reader in a real browser: the Chrome of the system, without a download; skipped when there is none."""

import json
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from urllib.parse import quote

import pytest
from playwright.sync_api import Browser, Page, Route, expect, sync_playwright

import inkshift.web
from inkshift.web import ReaderServer
from test_cbz import make_cbz, png
from test_web import folder, server

__all__ = ["folder", "server"]

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    if CHROME is None:
        pytest.skip("Chrome is not installed")
    try:
        playwright = sync_playwright().start()
    except Exception as error:  # its Node.js may lack a system library, e.g. libatomic1
        pytest.skip(f"the Playwright driver does not start: {error}")
    try:
        browser = playwright.chromium.launch(executable_path=CHROME)
        yield browser
        browser.close()
    finally:
        playwright.stop()


@pytest.fixture
def page(browser: Browser, server: ReaderServer) -> Iterator[Page]:
    context = browser.new_context(base_url=f"http://127.0.0.1:{server.server_port}")
    page = context.new_page()
    yield page
    context.close()


def open_comic(page: Page, comic: Path) -> None:
    page.goto("/#" + quote(str(comic), safe=""))
    expect(page.locator("#reader")).to_be_visible()


def wait_until(page: Page, condition: Callable[[], bool]) -> None:
    for _ in range(100):
        if condition():
            return
        page.wait_for_timeout(50)
    raise AssertionError("the condition was never met")


def test_pages_ahead_are_fetched_before_they_are_turned_to(page: Page, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    comic = make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 8)})
    read: list[int] = []
    original = inkshift.web.read_page

    def counting(path: Path, number: int, keep: bool = True) -> tuple[str, bytes]:
        read.append(number)
        return original(path, number, keep)

    monkeypatch.setattr(inkshift.web, "read_page", counting)
    open_comic(page, comic)  # two pages side by side: [1], [2, 3], [4, 5], [6, 7]

    wait_until(page, lambda: sorted(set(read)) == list(range(1, 8)))  # views 1 and 2 are shown, 3 and 4 fetched ahead
    fetched = len(read)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    expect(page.locator("#position")).to_have_text("4–5 / 7")
    page.wait_for_function("[...document.querySelectorAll('.view.current img')].every((image) => image.complete && image.naturalWidth)")
    page.wait_for_timeout(300)
    assert len(read) == fetched  # the browser kept them


def test_tab_title_shows_the_translation(page: Page, folder: Path) -> None:
    comic = make_cbz(folder / "a.cbz", {"1.png": png()})
    state: dict[str, object] = {"state": "running", "path": "x", "title": "b", "page": 3, "pages": 10}

    def job(route: Route) -> None:
        route.fulfill(status=200, content_type="application/json", body=json.dumps(state))

    page.route("**/api/job", job)
    page.goto("/")
    expect(page).to_have_title("Tłumaczę 3/10 · inkshift")

    open_comic(page, comic)
    expect(page).to_have_title("Tłumaczę 3/10 · a")  # also while reading
    state.update(page=4)
    expect(page).to_have_title("Tłumaczę 4/10 · a", timeout=5000)
    state.update(state="done", findings=0)
    expect(page).to_have_title("Przetłumaczone · a", timeout=5000)

    page.evaluate("location.hash = ''")
    expect(page).to_have_title("inkshift")  # seen, so it is gone
