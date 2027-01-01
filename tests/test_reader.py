"""The reader in a real browser: the Chrome of the system, without a download; skipped when there is none."""

import json
import re
import shutil
import time
from collections.abc import Callable, Iterator
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import pytest
from PIL import Image
from playwright.sync_api import Browser, Locator, Page, Route, expect, sync_playwright

import inkshift.web
from inkshift.web import ReaderServer
from inkshift.cbz import REPORT_NAME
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
    # Without motion, so nothing is clicked or measured half way; the tests of the motion turn it on.
    context = browser.new_context(base_url=f"http://127.0.0.1:{server.server_port}", reduced_motion="reduce")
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


def test_the_fonts_of_the_reader_load(page: Page) -> None:
    page.goto("/")
    faces = page.evaluate("""() => Promise.all(
        ["Jost", "Caveat", "Courier Prime"].map((family) => document.fonts.load(`700 1rem "${family}"`).then((found) => found.length)))""")
    assert faces == [1, 1, 1]  # a font that cannot be fetched would reject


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


def scale(page: Page) -> float:
    return float(page.evaluate("new DOMMatrix(getComputedStyle(document.querySelector('.view.current')).transform).a"))


def test_page_is_zoomed_not_the_browser(page: Page, folder: Path) -> None:
    finding = b'{"kind": "unread", "page": 1, "bubble": 1, "box": [20, 30, 100, 80], "detail": ""}'
    make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 4)})
    make_cbz(folder / "a-PL.cbz", {**{f"{number}.png": png((200, 300)) for number in range(1, 4)}, REPORT_NAME: b'{"total": 1, "findings": [' + finding + b"]}"})
    page.goto("/#" + quote(str(folder / "a.cbz"), safe="") + "&raport")
    page.locator("#report li button").click()
    frame = page.locator(".frame")
    before = frame.bounding_box()
    assert before

    page.mouse.move(640, 300)
    page.keyboard.down("Control")
    page.mouse.wheel(0, -400)
    page.keyboard.up("Control")
    page.wait_for_timeout(100)
    assert scale(page) > 1.5
    assert page.evaluate("visualViewport.scale * devicePixelRatio") == 1  # the browser page stays as it was
    after = frame.bounding_box()
    assert after and after["width"] > before["width"] * 1.5  # the frame is on its bubble, zoomed with the page

    page.keyboard.press("0")
    assert scale(page) == 1
    expect(page.locator("#zoom-level")).to_be_hidden()
    page.keyboard.press("+")
    page.keyboard.press("+")
    assert scale(page) > 1
    expect(page.locator("#zoom-level")).to_have_text("156% · 0 przywraca")  # how much, and the way back
    page.locator("#next").click()
    expect(page.locator("#position")).to_have_text("2–3 / 3")
    assert scale(page) == 1  # turning the page sets it back
    page.locator("#stage").dblclick(position={"x": 300, "y": 200})
    assert scale(page) == 2.5


def test_space_held_only_peeks_at_the_original(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    make_cbz(folder / "a-PL.cbz", {"1.png": png()})
    open_comic(page, folder / "a.cbz")
    language = page.locator("#stage")
    expect(language).to_have_attribute("data-lang", "pl")

    page.keyboard.press(" ")
    expect(language).to_have_attribute("data-lang", "en")  # a short press switches
    page.keyboard.press(" ")
    expect(language).to_have_attribute("data-lang", "pl")

    page.keyboard.down(" ")
    expect(language).to_have_attribute("data-lang", "en")
    page.wait_for_timeout(400)
    page.keyboard.up(" ")
    expect(language).to_have_attribute("data-lang", "pl")  # held: back to Polish


def test_grid_and_slider_jump_to_a_page(page: Page, folder: Path) -> None:
    comic = make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 8)})
    open_comic(page, comic)

    page.keyboard.press("g")
    pictures = page.locator("#grid img")
    expect(pictures).to_have_count(7)
    page.locator("#grid button", has_text="5").click()
    expect(page.locator("#grid")).to_be_hidden()
    expect(page.locator("#position")).to_have_text("4–5 / 7")
    page.keyboard.press("g")
    expect(page.locator('#grid [aria-current="true"]')).to_have_count(2)  # both pages on the screen
    expect(page.locator("#grid-title")).to_have_text("Strony · 7")
    expect(page.locator("#grid-switch")).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Escape")
    expect(page.locator("#grid")).to_be_hidden()
    page.locator("#grid-switch").click()
    page.get_by_role("button", name="Zamknij siatkę").click()
    expect(page.locator("#grid")).to_be_hidden()

    slider = page.locator("#slider")
    expect(slider).to_have_value("4")  # follows the pages
    slider.focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#position")).to_have_text("6–7 / 7")  # a view at a time, as anywhere else in the reader
    expect(slider).to_have_value("6")
    box = slider.bounding_box()
    assert box
    page.mouse.move(box["x"] + 2, box["y"] + box["height"] / 2)
    expect(page.locator("#glimpse")).to_be_visible()
    expect(page.locator("#glimpse span")).to_have_text("1")


def test_the_slider_has_a_segment_for_a_page_and_marks_the_findings(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 8)})
    finding = {"page": 6, "bubble": 1, "kind": "untranslated", "detail": "HEY", "box": [1, 1, 5, 5]}
    report = json.dumps({"total": 1, "findings": [finding]}).encode()
    make_cbz(folder / "a-PL.cbz", {**{f"{number}.png": png((200, 300)) for number in range(1, 8)}, REPORT_NAME: report})
    open_comic(page, folder / "a.cbz")

    segments = page.locator("#segments i")
    expect(segments).to_have_count(7)
    expect(page.locator("#segments i.finding")).to_have_count(1)
    expect(segments.nth(5)).to_have_class("finding")
    expect(segments.first).to_have_class("read current")
    expect(page.locator("#segments i.read")).to_have_count(1)

    track = page.locator("#slider").bounding_box()
    assert track
    page.mouse.click(track["x"] + track["width"] * 4.5 / 7, track["y"] + track["height"] / 2)  # the fifth segment
    expect(page.locator("#position")).to_have_text("4–5 / 7")
    expect(page.locator("#segments i.read")).to_have_count(5)
    expect(page.locator("#segments i.current")).to_have_count(2)  # both pages on the screen stand out
    page.mouse.move(track["x"] + track["width"] * 0.9 / 7, track["y"] + track["height"] / 2)  # still the first segment
    expect(page.locator("#glimpse span")).to_have_text("1")
    page.mouse.down()
    page.mouse.up()
    expect(page.locator("#position")).to_have_text("1 / 7")


def test_motion_only_where_it_helps(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 12)})
    page.add_init_script("""window.slides = 0; const animate = Element.prototype.animate;
        Element.prototype.animate = function (...args) { if (this.classList.contains("view")) window.slides++; return animate.apply(this, args); };""")
    page.emulate_media(reduced_motion="no-preference")
    slides = lambda: page.evaluate("window.slides")
    position = page.locator("#position")
    page.goto("/")
    page.locator(".tile > a").first.click()  # from the list to the reader and back, through a view transition
    expect(position).to_have_text("1 / 11")
    page.locator("#back").click()
    expect(page.locator("#list")).to_be_visible()
    page.locator(".tile > a:visible").first.click()
    expect(page.locator("#reader")).to_be_visible()

    page.keyboard.press("ArrowRight")
    assert slides() == 1
    page.keyboard.press("ArrowRight")  # at once after the last turn
    assert slides() == 1
    page.wait_for_timeout(300)
    page.keyboard.down("ArrowRight")
    page.wait_for_timeout(300)
    page.keyboard.down("ArrowRight")  # held, so it repeats
    page.keyboard.up("ArrowRight")
    assert slides() == 2
    expect(position).to_have_text("8–9 / 11")

    page.wait_for_timeout(300)
    page.keyboard.press("+")
    page.locator("#next").click()  # a zoomed page is left at once
    assert slides() == 2

    page.emulate_media(reduced_motion="reduce")
    page.wait_for_timeout(300)
    page.keyboard.press("ArrowLeft")
    expect(position).to_have_text("8–9 / 11")
    assert slides() == 2


def test_a_key_during_the_fade_keeps_the_progress_of_each_comic(page: Page, folder: Path, server: ReaderServer) -> None:
    for name, count in (("a.cbz", 12), ("b.cbz", 5)):
        make_cbz(folder / name, {f"{number}.png": png((200, 300)) for number in range(count)})
    server.scan()
    server.progress.save(str(folder / "a.cbz"), 8, 12, False)
    # A slow transition: the old view stays for a while before the new one is put in.
    page.add_init_script("""Document.prototype.startViewTransition = (change) => ({ ready: Promise.resolve(),
        updateCallbackDone: new Promise((done) => setTimeout(() => done(change()), 400)) });""")
    page.emulate_media(reduced_motion="no-preference")
    page.goto("/")
    page.get_by_role("link", name="Czytaj dalej").click()
    expect(page.locator("#position")).to_have_text("8–9 / 12")
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    assert page.locator("#stage .page").count()  # the page fades out, not an empty reader
    expect(page.locator("#list")).to_be_visible()

    page.evaluate("path => { location.hash = encodeURIComponent(path); }", str(folder / "b.cbz"))
    for _ in range(8):  # some of them land between the answer and the change
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(50)
    expect(page.locator("#reader")).to_be_visible()
    expect(page.locator("#position")).to_contain_text("/ 5")
    page.wait_for_timeout(300)
    saved = server.progress.get(str(folder / "a.cbz"))
    assert saved and (saved["page"], saved["pages"]) == (8, 12)


def test_end_of_an_issue_offers_the_next(page: Page, folder: Path) -> None:
    make_cbz(folder / "Seria 1.cbz", {"1.png": png(), "2.png": png()})
    make_cbz(folder / "Seria 2.cbz", {"1.png": png()})
    open_comic(page, folder / "Seria 1.cbz")

    page.keyboard.press("ArrowRight")
    expect(page.locator("#position")).to_have_text("2 / 2")
    page.keyboard.press("ArrowRight")
    card = page.locator("#end")
    expect(card).to_contain_text("Seria 2")
    expect(page.locator("#position")).to_have_text("Koniec")
    page.mouse.wheel(0, 500)
    page.wait_for_timeout(300)
    expect(card).to_be_visible()  # spinning the wheel does not open the next issue
    page.keyboard.press("ArrowLeft")
    expect(card).to_be_hidden()
    page.keyboard.press("ArrowRight")
    expect(page.get_by_role("button", name="Czytaj oryginał")).to_be_focused()  # the next one has no Polish version
    page.keyboard.press("Enter")
    expect(page.locator("#title")).to_have_text("Seria 2")

    page.keyboard.press("ArrowRight")
    expect(card).to_contain_text("To ostatni zeszyt w tym folderze.")
    expect(card.locator("> div button")).to_have_text(["Wróć do biblioteki"])
    page.keyboard.press("Escape")
    expect(page.locator("#list")).to_be_visible()


def test_shortcuts_are_listed_under_question_mark(page: Page, folder: Path) -> None:
    open_comic(page, make_cbz(folder / "a.cbz", {"1.png": png()}))

    page.keyboard.press("?")
    sheet = page.locator("#keys")
    expect(sheet).to_be_visible()
    expect(sheet).to_contain_text("Spacja")
    page.keyboard.press("Escape")
    expect(sheet).to_be_hidden()
    page.locator("#keys-switch").click()
    expect(sheet).to_be_visible()
    page.keyboard.press("?")
    expect(sheet).to_be_hidden()


def opacity(page: Page, selector: str) -> float:
    return float(page.evaluate("(selector) => getComputedStyle(document.querySelector(selector)).opacity", selector))


def test_bar_goes_away_while_the_mouse_rests(page: Page, folder: Path) -> None:
    page.emulate_media(reduced_motion="reduce")
    page.clock.install()
    open_comic(page, make_cbz(folder / "a.cbz", {"1.png": png(), "2.png": png()}))
    assert opacity(page, "#bar") == 1  # seen at first
    expect(page.locator("#marker")).to_be_hidden()

    page.clock.run_for(2500)
    wait_until(page, lambda: opacity(page, "#bar") == 0)
    expect(page.locator("#marker")).to_be_visible()  # the title and the page are in the corner instead
    page.keyboard.press("ArrowRight")
    expect(page.locator("#position")).to_have_text("2 / 2")
    assert opacity(page, "#bar") == 0  # turning pages with the keys does not bring it back

    page.mouse.move(300, 200)
    wait_until(page, lambda: opacity(page, "#bar") == 1)
    expect(page.locator("#marker")).to_be_hidden()
    page.clock.run_for(2500)
    wait_until(page, lambda: opacity(page, "#bar") == 0)

    page.keyboard.press("Tab")  # into the bar
    wait_until(page, lambda: opacity(page, "#bar") == 1)
    page.clock.run_for(2500)
    assert opacity(page, "#bar") == 1  # it stays while it has the focus


def test_the_views_are_switched_by_their_buttons_and_a_key(page: Page, folder: Path) -> None:
    open_comic(page, make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 4)}))
    stage, chosen = page.locator("#stage"), page.locator('#modes [aria-pressed="true"]')  # in a closed dialog, so only its text is known
    expect(stage).to_have_attribute("data-mode", "two")
    expect(chosen).to_have_text("Dwie strony")

    choose_view(page, "Jedna strona")
    expect(stage).to_have_attribute("data-mode", "one")
    expect(chosen).to_have_text("Jedna strona")
    page.keyboard.press("v")
    expect(stage).to_have_attribute("data-mode", "width")
    expect(chosen).to_have_text("Szerokość okna")
    page.keyboard.press("v")
    expect(stage).to_have_attribute("data-mode", "scroll")
    expect(chosen).to_have_text("Przewijanie")
    page.keyboard.press("v")
    expect(stage).to_have_attribute("data-mode", "parts")
    expect(chosen).to_have_text("Panel po panelu")
    page.keyboard.press("v")
    expect(stage).to_have_attribute("data-mode", "two")


def test_panel_by_panel_on_a_computer(page: Page, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    boxes = [(0.1, 0.05, 0.9, 0.3), (0.05, 0.35, 0.5, 0.95), (0.5, 0.35, 0.95, 0.95)]
    monkeypatch.setattr("inkshift.web.find_panels", lambda data: boxes)
    open_comic(page, make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in (1, 2)}))
    position, window = page.locator("#position"), page.viewport_size
    assert window
    choose_view(page, "Panel po panelu")

    def is_lit(index: int, text: str) -> None:
        """The panel is in the middle of the window, and it is the one that is not dimmed."""
        expect(position).to_have_text(text)
        wait_until(page, lambda: page.evaluate("at") == index + 1 and page.locator(".current .light").count() == 1)
        light, sheet = page.locator(".current .light").bounding_box(), page.locator(".current .page").bounding_box()
        assert light and sheet
        left, top, right, bottom = boxes[index]
        middle = light["x"] + light["width"] / 2, light["y"] + light["height"] / 2
        assert middle == pytest.approx((window["width"] / 2, window["height"] / 2), abs=1)
        assert middle == pytest.approx((sheet["x"] + (left + right) / 2 * sheet["width"], sheet["y"] + (top + bottom) / 2 * sheet["height"]), abs=1)

    expect(page.locator(".current .light")).to_have_count(0)  # the whole page first
    page.keyboard.press("ArrowRight")
    is_lit(0, "1 / 2")
    page.keyboard.press("ArrowRight")
    is_lit(1, "1 / 2")
    page.mouse.move(700, 300)
    page.mouse.wheel(0, 100)
    is_lit(2, "1 / 2")
    page.mouse.click(window["width"] - 100, 300)
    expect(position).to_have_text("2 / 2")
    assert page.evaluate("[at, zoom.scale]") == [0, 1]
    first = page.locator(".view:not(.current) .page").bounding_box()  # the page before lies beside
    second = page.locator(".current .page").bounding_box()
    assert first and second and first["x"] + first["width"] < second["x"]
    page.mouse.click(100, 300)
    is_lit(2, "1 / 2")

    page.mouse.move(window["width"] - 100, 300)  # a move of the page is not a click
    page.mouse.down()
    page.mouse.move(window["width"] - 200, 340)
    page.mouse.up()
    expect(position).to_have_text("1 / 2")
    assert page.evaluate("at") == 3
    page.keyboard.press("0")
    is_lit(2, "1 / 2")
    page.mouse.dblclick(window["width"] * 0.45, 300)  # the whole page, and back
    wait_until(page, lambda: page.evaluate("zoom.scale") == 1)
    page.mouse.dblclick(window["width"] * 0.45, 300)
    is_lit(2, "1 / 2")

    def press_whole(before: bool) -> None:
        page.get_by_role("button", name="Widok", exact=True).click()
        whole = page.get_by_role("switch", name="Całość na początku")
        expect(whole).to_be_checked(checked=before)
        whole.click()
        expect(whole).to_be_checked(checked=not before)
        page.keyboard.press("Escape")
        expect(whole).to_be_hidden()

    press_whole(True)
    assert page.evaluate("at") == 2  # the same panel, now the third of three
    page.keyboard.press("ArrowRight")
    expect(position).to_have_text("2 / 2")
    expect(page.locator(".current .light")).to_have_count(1)  # at once the first panel
    page.reload()
    expect(page.locator(".current .light")).to_have_count(1)
    page.keyboard.press("Home")
    press_whole(False)
    assert page.evaluate("at") == 1
    page.keyboard.press("Escape")
    expect(page.locator("#reader")).to_be_hidden()


def test_all_pages_scroll_one_under_another(page: Page, folder: Path, server: ReaderServer) -> None:
    comic = make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 6)})
    open_comic(page, comic)
    position, stage = page.locator("#position"), page.locator("#stage")
    choose_view(page, "Przewijanie")
    expect(page.locator(".page")).to_have_count(5)
    tops = page.locator(".view").evaluate_all("views => views.map((view) => view.offsetTop)")
    assert tops == sorted(tops) and tops[1] > 1000
    top = lambda: stage.evaluate("stage => stage.scrollTop")

    page.mouse.move(700, 300)
    page.mouse.wheel(0, tops[1])
    expect(position).to_have_text("2 / 5")
    saved = lambda: server.progress.get(str(comic)) or {"page": 0, "finished": False}
    wait_until(page, lambda: saved()["page"] == 2)
    page.keyboard.press("ArrowRight")
    expect(position).to_have_text("3 / 5")
    assert top() == tops[2]
    page.keyboard.press("PageDown")
    wait_until(page, lambda: top() > tops[2] + 100)
    page.reload()  # opens on the page being read, with all the others around it
    expect(position).to_have_text("3 / 5")
    wait_until(page, lambda: top() == tops[2])

    page.keyboard.press("End")
    expect(position).to_have_text("5 / 5")
    page.get_by_role("button", name="Wróć na stronę 3").click()
    wait_until(page, lambda: top() == tops[2])
    for number in (4, 5):
        page.keyboard.press("ArrowRight")
        expect(position).to_have_text(f"{number} / 5")
    page.mouse.wheel(0, 9000)
    page.wait_for_timeout(300)
    expect(page.locator("#end")).to_be_hidden()  # only a new move below the last page opens it
    page.mouse.wheel(0, 100)
    expect(page.locator("#end")).to_be_visible()
    wait_until(page, lambda: saved()["finished"])
    page.keyboard.press("ArrowLeft")
    expect(position).to_have_text("5 / 5")


def test_switch_shows_both_versions(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    make_cbz(folder / "a-PL.cbz", {"1.png": png()})
    open_comic(page, folder / "a.cbz")
    polish, original = page.get_by_role("button", name="Po polsku"), page.get_by_role("button", name="Oryginał")
    expect(polish).to_have_attribute("aria-pressed", "true")
    expect(original).to_have_attribute("aria-pressed", "false")
    expect(page.locator(".view.current img.en")).to_have_attribute("aria-hidden", "true")  # one page for a screen reader

    original.click()
    expect(page.locator("#stage")).to_have_attribute("data-lang", "en")
    expect(original).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".view.current img.pl")).to_have_attribute("aria-hidden", "true")
    expect(page.locator("#hint")).to_be_visible()  # the peek is explained the first time
    polish.click()
    expect(page.locator("#stage")).to_have_attribute("data-lang", "pl")

    page.reload()
    expect(page.locator("#reader")).to_be_visible()
    page.keyboard.press(" ")
    expect(page.locator("#stage")).to_have_attribute("data-lang", "en")
    expect(page.locator("#hint")).to_be_hidden()  # and only once

    open_comic(page, make_cbz(folder / "b.cbz", {"1.png": png()}))
    expect(page.locator("#switch")).to_be_hidden()
    expect(page.locator("#only")).to_have_text("Tylko po angielsku")  # said, not offered


def test_a_comic_read_to_the_end_opens_from_the_start(page: Page, folder: Path, server: ReaderServer) -> None:
    comic = make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 6)})  # [1], [2, 3], [4, 5]
    server.progress.save(str(comic), 4, 5, True)
    open_comic(page, comic)
    expect(page.locator("#position")).to_have_text("1 / 5")

    server.progress.save(str(comic), 2, 5, True)  # read again, up to the middle
    page.reload()
    expect(page.locator("#position")).to_have_text("2–3 / 5")
    page.keyboard.press("End")
    expect(page.locator("#position")).to_have_text("4–5 / 5")
    page.keyboard.press("Home")
    expect(page.locator("#position")).to_have_text("1 / 5")


def test_escape_closes_the_report_and_then_the_reader(page: Page, folder: Path) -> None:
    finding = '{"kind": "uncertain", "page": 1, "bubble": 1, "box": [20, 30, 100, 80], "detail": "HELL0 -> cześć"}'
    make_cbz(folder / "a.cbz", {"1.png": png()})
    make_cbz(folder / "a-PL.cbz", {"1.png": png(), REPORT_NAME: ('{"total": 1, "findings": [' + finding + "]}").encode()})
    page.goto("/#" + quote(str(folder / "a.cbz"), safe="") + "&raport")
    report = page.locator("#report")
    expect(report.locator("header h2")).to_have_text("Raport · 1 uwaga na 1 dymek")
    expect(report.locator("h3")).to_have_text(["Strona 1"])
    expect(report.locator("li small")).to_have_text(["Niepewny odczyt", "ENHELL0", "PLcześć"])  # what was read and what it became
    report.get_by_role("button", name="Zamknij raport").click()
    expect(report).to_be_hidden()

    page.locator("#report-switch").click()
    expect(report).to_be_visible()
    page.keyboard.press("Escape")
    expect(report).to_be_hidden()
    expect(page.locator("#reader")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#list")).to_be_visible()


def test_the_report_is_walked_and_compared_with_the_keys(page: Page, folder: Path) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 8)}
    findings = [{"page": 1 + number // 6, "bubble": number, "kind": "small", "detail": "cześć", "box": [20, 30, 100, 80]} for number in range(42)]
    make_cbz(folder / "a.cbz", pages)
    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: json.dumps({"total": 42, "findings": findings}).encode()})
    open_comic(page, folder / "a.cbz")
    page.locator("#report-switch").click()
    buttons = page.locator("#report li button")
    expect(buttons).to_have_count(42)
    assert page.evaluate("document.documentElement.scrollHeight <= innerHeight")  # or the wheel would push the reader away

    buttons.nth(5).click()
    chosen = page.locator('#report [aria-current="true"]')
    colour = "element => getComputedStyle(element).color"
    assert chosen.locator(".text.pl").evaluate(colour) == chosen.evaluate(colour)  # cream on amber could not be read
    page.keyboard.press("n")
    expect(buttons.nth(6)).to_have_attribute("aria-current", "true")
    expect(buttons.nth(6)).to_be_focused()
    expect(page.locator("#position")).to_have_text("2–3 / 7")
    page.keyboard.press(" ")
    expect(page.locator("#stage")).to_have_attribute("data-lang", "en")
    expect(page.locator("#position")).to_have_text("2–3 / 7")  # not back at the finding that was clicked


def test_a_button_of_the_bar_clicked_does_not_take_the_keys(page: Page, folder: Path) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 10)}
    make_cbz(folder / "a.cbz", pages)
    make_cbz(folder / "a-PL.cbz", pages)
    open_comic(page, folder / "a.cbz")
    stage, grid = page.locator("#stage"), page.locator("#grid")
    page.locator("#grid-switch").click()
    expect(page.get_by_role("button", name="Strona 1", exact=True)).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(page.get_by_role("button", name="Strona 2", exact=True)).to_be_focused()
    page.get_by_role("button", name="Strona 5", exact=True).click()
    page.keyboard.press("ArrowRight")
    page.keyboard.press(" ")
    expect(stage).to_have_attribute("data-lang", "en")
    expect(grid).to_be_hidden()

    page.locator("#keys-switch").click()
    page.keyboard.press("Escape")
    page.keyboard.press("ArrowRight")
    page.keyboard.press(" ")
    expect(stage).to_have_attribute("data-lang", "pl")
    expect(page.locator("#keys")).to_be_hidden()


def test_the_grid_and_the_report_over_the_end_card_have_the_keys(page: Page, folder: Path) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 4)}
    make_cbz(folder / "a.cbz", pages)
    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: report_of(1)})
    make_cbz(folder / "b.cbz", pages)
    open_comic(page, folder / "a.cbz")
    page.keyboard.press("End")
    page.keyboard.press("ArrowRight")
    card, grid, report = page.locator("#end"), page.locator("#grid"), page.locator("#report")
    expect(card).to_be_visible()
    page.locator("#grid-switch").click()
    page.wait_for_timeout(600)  # the card stops arrows that follow quickly
    page.keyboard.press("ArrowRight")
    expect(grid).to_be_visible()
    expect(page.locator("#title")).to_have_text("a")
    page.keyboard.press("Escape")
    expect(grid).to_be_hidden()
    expect(card).to_be_visible()
    page.locator("#report-switch").click()
    expect(report).to_be_visible()
    page.keyboard.press("Escape")
    expect(report).to_be_hidden()
    expect(page.locator("#reader")).to_be_visible()


def test_page_down_goes_through_the_comic(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 4)})
    make_cbz(folder / "b.cbz", {"1.png": png()})
    open_comic(page, folder / "a.cbz")
    position, card = page.locator("#position"), page.locator("#end")
    page.keyboard.press("PageDown")
    expect(position).to_have_text("2–3 / 3")
    page.keyboard.press("PageDown")
    expect(card).to_be_visible()
    page.keyboard.press("PageDown")
    expect(page.locator("#title")).to_have_text("a")  # it never opens the next issue
    page.keyboard.press("PageUp")
    expect(card).to_be_hidden()
    page.keyboard.press("PageUp")
    expect(position).to_have_text("1 / 3")

    choose_view(page, "Szerokość okna")
    top = lambda: page.locator("#stage").evaluate("stage => stage.scrollTop")
    page.keyboard.press("PageDown")
    expect(position).to_have_text("1 / 3")
    assert top() > 0  # the page scrolls first
    for _ in range(5):
        if position.inner_text() == "1 / 3":
            page.keyboard.press("PageDown")
    expect(position).to_have_text("2 / 3")
    assert top() == 0
    page.keyboard.press("PageUp")
    expect(position).to_have_text("1 / 3")
    assert top() > 0  # going back continues from the bottom


def test_after_the_last_issue_the_comic_being_read_is_offered(page: Page, folder: Path, server: ReaderServer) -> None:
    (folder / "inne").mkdir()
    make_cbz(folder / "Seria 1.cbz", {"1.png": png()})
    other = make_cbz(folder / "inne" / "b.cbz", {"1.png": png(), "2.png": png()})
    server.scan()
    server.progress.save(str(other), 1, 2, False)
    open_comic(page, folder / "Seria 1.cbz")

    page.keyboard.press("ArrowRight")
    card = page.locator("#end")
    expect(card).to_contain_text("To ostatni zeszyt w tym folderze. Czytasz też:")
    expect(card.locator("h2")).to_have_text("b")
    card.get_by_role("button", name="Czytaj", exact=True).click()
    expect(page.locator("#title")).to_have_text("b")


def job_stub(page: Page, state: dict[str, object]) -> None:
    """The translation the page sees; the real one needs Ollama."""
    base = {"state": "idle", "path": "", "title": "", "page": 0, "pages": 0, "findings": 0, "error": "", "saving": False, "stopping": False, "left": None}
    page.route("**/api/job", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(base | state)))


def test_the_translation_stays_above_the_list(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    make_cbz(folder / "b.cbz", {"1.png": png()})
    state: dict[str, object] = {"state": "running", "path": str(folder / "a.cbz"), "title": "a", "page": 2, "pages": 4, "left": 300}
    job_stub(page, state)
    stops: list[str] = []
    page.on("request", lambda request: stops.append(request.url) if "/api/stop" in request.url else None)
    page.goto("/")
    box = page.locator("#job")
    expect(box).to_contain_text("Strona 2 z 4 · ok. 5 min")
    expect(page.locator('.tile[data-search^="a "]').locator(".job-mark")).to_have_text(["Tłumaczę 2/4"])

    page.locator("#search").fill("b")
    expect(page.locator('.tile[data-search^="a "]')).to_be_hidden()
    expect(box).to_be_visible()  # the search does not hide it

    box.get_by_role("button", name="Przerwij").click()
    question = page.locator("#ask")
    expect(question).to_contain_text("Przerwać tłumaczenie „a”? Gotowe strony (1 z 4) przepadną, a polski plik nie powstanie.")
    expect(question.get_by_role("button", name="Anuluj")).to_be_focused()
    page.keyboard.press("Escape")
    expect(question).to_be_hidden()
    page.wait_for_timeout(200)
    assert stops == []  # asked first, and refused
    box.get_by_role("button", name="Przerwij").click()
    with page.expect_request("**/api/stop"):
        question.get_by_role("button", name="Przerwij").click()

    state.update(state="failed", error="Ollama nie odpowiada.")
    page.reload()
    expect(box).to_contain_text("Ollama nie odpowiada.")
    expect(box).to_have_class("failed")
    with page.expect_request("**/api/translate") as request:
        box.get_by_role("button", name="Spróbuj ponownie").click()
    assert request.value.post_data_json == {"path": str(folder / "a.cbz")}

    state.update(state="stopped", error="")
    page.reload()
    expect(box).to_contain_text("Polski plik nie powstał.")
    expect(box.get_by_role("button", name="Przetłumacz od nowa")).to_be_visible()  # the user stopped it, nothing failed
    with page.expect_request("**/api/dismiss"):
        box.get_by_role("button", name="Zamknij").click()


def test_a_comic_already_in_polish_is_marked_after_the_check(page: Page, folder: Path, server: ReaderServer) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    state: dict[str, object] = {"state": "polish", "path": str(folder / "a.cbz"), "title": "a", "page": 1, "pages": 1}
    job_stub(page, state)
    page.route("**/api/translate", lambda route: route.fulfill(status=202, content_type="application/json", body="{}"))
    page.goto("/")
    box = page.locator("#job")
    expect(box).to_contain_text("Dymki są już po polsku, więc nowy plik nie powstał.")
    with page.expect_request("**/api/translate") as request:
        box.get_by_role("button", name="Przetłumacz mimo to").click()
    assert request.value.post_data_json == {"path": str(folder / "a.cbz"), "anyway": True}

    page.route("**/api/dismiss", lambda route: (state.update(state="idle"), route.fulfill(status=200, content_type="application/json", body="{}")))
    box.get_by_role("button", name="Oznacz jako polski").click()
    expect(page.locator("#comics .tile[data-pl]")).to_have_count(1)
    expect(box).to_have_count(0)
    page.locator("#toast").get_by_role("button", name="Cofnij").click()
    expect(page.locator("#comics .tile[data-pl]")).to_have_count(0)


def test_the_translation_is_seen_while_reading(page: Page, folder: Path) -> None:
    make_cbz(folder / "b.cbz", {"1.png": png()})
    state: dict[str, object] = {"state": "running", "path": "x", "title": "a", "page": 2, "pages": 4}
    job_stub(page, state)
    open_comic(page, folder / "b.cbz")
    expect(page.locator("#job-status")).to_have_text("Tłumaczę 2/4")  # never cut short: "2/4…" would look like the end
    expect(page.locator("#job-status")).to_have_attribute("title", "a")
    expect(page.locator("#translate")).to_be_hidden()  # one at a time
    page.locator("#job-stop").click()
    with page.expect_request("**/api/stop"):
        page.locator("#ask").get_by_role("button", name="Przerwij").click()

    state.update(state="done", findings=2)
    toast = page.locator("#toast")
    expect(toast).to_contain_text("Gotowe: a, 2 uwagi", timeout=5000)
    expect(page.locator("#job-status")).to_be_hidden()
    toast.get_by_role("button", name="Zamknij").click()
    expect(toast).to_be_hidden()

    state.update(state="running")
    page.reload()
    expect(page.locator("#job-status")).to_be_visible()
    state.update(state="failed", error="Brak miejsca na dysku.")
    expect(toast).to_contain_text("Błąd tłumaczenia: a. Brak miejsca na dysku.", timeout=5000)
    with page.expect_request("**/api/translate"):
        toast.get_by_role("button", name="Spróbuj ponownie").click()


def test_the_next_issue_can_be_translated_from_the_end(page: Page, folder: Path) -> None:
    make_cbz(folder / "Seria 1.cbz", {"1.png": png()})
    make_cbz(folder / "Seria 2.cbz", {"1.png": png()})
    page.route("**/api/translate", lambda route: route.fulfill(status=200, content_type="application/json", body="{}"))
    open_comic(page, folder / "Seria 1.cbz")
    page.keyboard.press("ArrowRight")
    card = page.locator("#end")
    expect(card).to_contain_text("Tylko po angielsku")
    expect(card.locator("> div button")).to_have_text(["Przetłumacz", "Czytaj oryginał", "Wróć do biblioteki"])
    expect(card.get_by_role("button", name="Czytaj oryginał")).to_be_focused()  # Enter never starts a translation
    with page.expect_request("**/api/translate") as request:
        card.get_by_role("button", name="Przetłumacz").click()
    assert request.value.post_data_json == {"path": str(folder / "Seria 2.cbz")}


def test_a_file_that_cannot_be_opened_is_not_offered_for_translation(page: Page, folder: Path) -> None:
    (folder / "x.cbz").write_bytes(b"%PDF-1.7 not a comic")
    page.goto("/")
    button = page.locator(".tile .action")
    expect(button).to_have_attribute("aria-disabled", "true")
    expect(button).to_have_attribute("title", re.compile("PDF"))
    expect(button).to_be_hidden()  # the notice on the cover says it instead


def test_the_list_shows_the_polish_version_and_the_progress(page: Page, folder: Path, server: ReaderServer) -> None:
    for name in ("a.cbz", "a-PL.cbz", "b.cbz", "c-PL.cbz"):
        make_cbz(folder / name, {f"{number}.png": png() for number in range(12)})
    server.scan()
    server.progress.save(str(folder / "b.cbz"), 6, 12, False)
    page.goto("/")
    tile = lambda title: page.locator(f'#comics .tile[data-search^="{title} "]')
    expect(tile("a").locator(".lang")).to_have_text(["PL", "EN"])
    expect(tile("c").locator(".lang")).to_have_count(0)  # as most of them, so it is not said
    expect(tile("b").locator(".lang")).to_have_count(0)  # its button says it
    expect(tile("b").locator(".count")).to_have_text("6/12")
    expect(tile("b").get_by_role("link")).to_contain_text("Tylko po angielsku")  # said in words to a screen reader

    expect(tile("b").get_by_role("button", name="Przetłumacz: b")).to_be_visible()  # the one thing to do with it
    button = tile("a").get_by_role("button", name="Przetłumacz ponownie: a")
    expect(button).to_have_css("opacity", "0")
    tile("a").hover()
    expect(button).to_be_visible()
    page.mouse.move(0, 0)
    expect(button).to_have_css("opacity", "0")
    tile("a").get_by_role("link").focus()
    page.keyboard.press("Tab")  # "Więcej"
    page.keyboard.press("Tab")
    expect(button).to_be_focused()
    expect(button).to_have_css("outline-color", "rgb(244, 241, 232)")  # the button itself is navy


def test_the_findings_on_a_cover_can_be_read(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    finding = {"page": 1, "bubble": 1, "kind": "untranslated", "detail": "HEY", "box": [1, 1, 5, 5]}
    make_cbz(folder / "a-PL.cbz", {"1.png": png(), REPORT_NAME: json.dumps({"total": 1, "findings": [finding]}).encode()})
    page.goto("/")
    badge, cover = page.locator(".badge"), page.locator(".cover").bounding_box()
    expect(badge).to_have_text("1 uwaga")
    expect(badge).to_have_css("color", "rgb(154, 160, 184)")  # quiet: every bubble was read
    place = badge.bounding_box()
    assert place and cover and place["y"] >= cover["y"] + cover["height"]  # it hides nothing of the cover
    page.locator(".tile > a").first.focus()
    for _ in range(3):
        page.keyboard.press("Tab")  # "Więcej", "Przetłumacz ponownie"
    expect(badge).to_be_focused()

    page.locator(".tile > a").first.hover()
    expect(page.locator(".cover").first).to_have_css("translate", "none")  # motion is off, so the cover stays


def test_the_comic_read_last_is_large_at_the_top(page: Page, folder: Path, server: ReaderServer) -> None:
    for name in ("a.cbz", "b.cbz", "c.cbz"):
        make_cbz(folder / name, {f"{number}.png": png() for number in range(12)})
    server.scan()
    server.progress.save(str(folder / "b.cbz"), 2, 12, False)
    server.progress.save(str(folder / "c.cbz"), 6, 12, False)
    page.goto("/")
    now = page.locator("#now")
    expect(page.locator("#totals")).to_have_text("3 zeszyty · 0 po polsku")
    expect(now.locator("h2")).to_have_text("c")
    expect(now).to_contain_text("czytasz teraz · strona 6 z 12")
    shelf = page.locator("#reading .tile .name")
    expect(shelf).to_have_text(["b"])  # the one at the top is not shown twice

    page.locator("#search").fill("c")
    expect(now).to_be_visible()  # the search field stays where it is being typed in
    expect(page.locator("#comics .tile:visible .name")).to_have_text(["c"])
    expect(page.locator("#found")).to_have_text("1 z 3")  # beside the search, which stays on the screen
    expect(page.locator("#totals")).to_have_text("3 zeszyty · 0 po polsku")
    expect(page.locator("#comics h2")).to_be_hidden()  # matches lie together, each with the name of its folder
    expect(page.locator("#comics .where:visible")).to_have_text(["komiksy"])
    page.locator("#search").fill("")

    now.get_by_role("link", name="Czytaj dalej").click()
    expect(page.locator("#position")).to_have_text("6–7 / 12")


def test_the_translation_makes_waves_one_line_for_a_page(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    state: dict[str, object] = {"state": "running", "path": str(folder / "a.cbz"), "title": "a", "page": 3, "pages": 4}
    job_stub(page, state)
    lines, waving = page.locator("#job .waves path"), page.locator("#job .waves path.on")
    page.emulate_media(reduced_motion="no-preference")
    page.goto("/")
    expect(lines).to_have_count(4)
    expect(waving).to_have_count(2)
    expect(page.locator("#job .waves path.now")).to_have_count(1)  # the page being translated
    shape = lines.first.get_attribute("d")
    wait_until(page, lambda: lines.first.get_attribute("d") != shape)  # they never rest

    page.emulate_media(reduced_motion="reduce")
    page.reload()
    expect(lines).to_have_count(4)
    shape = lines.first.get_attribute("d")
    assert shape  # drawn at once, not with the next answer
    page.wait_for_timeout(300)
    assert lines.first.get_attribute("d") == shape  # unless the system asks for no motion
    page.emulate_media(reduced_motion="no-preference")
    page.reload()

    state.update(page=26, pages=50)
    expect(lines).to_have_count(32)
    expect(waving).to_have_count(16)
    state.update(page=100, pages=100)
    expect(waving).to_have_count(31)
    expect(page.locator("#job .waves path.now")).to_have_count(1)  # the last page is not ready yet

    state.update(state="done", findings=0)
    expect(page.locator("#job .waves")).to_be_hidden()
    expect(page.locator("#job")).to_contain_text("Bez uwag.")


def test_the_strip_takes_the_main_colour_of_its_cover(page: Page, folder: Path) -> None:
    # Two close reds, one on each end of the colour circle, cover more than the blue, though less each.
    cover = Image.new("RGB", (60, 90), (30, 60, 200))
    cover.paste((200, 30, 60), (0, 0, 60, 28))
    cover.paste((200, 60, 30), (0, 28, 60, 56))
    red = BytesIO()
    cover.save(red, "PNG")
    make_cbz(folder / "a.cbz", {"1.png": red.getvalue()})
    make_cbz(folder / "b.cbz", {"1.png": png()})
    page.goto("/")
    colour = lambda title: page.locator(f'.tile[data-search^="{title} "]').evaluate("tile => tile.style.getPropertyValue('--cover')")
    wait_until(page, lambda: colour("a") != "")
    red_part, green, blue = (int(value) for value in re.findall(r"\d+", colour("a")))
    assert red_part > 180 and green < 110 and blue < 110
    page.wait_for_function("[...document.querySelectorAll('.cover img')].every((image) => image.complete)")
    assert colour("b") == ""  # a grey cover leaves cream


def test_the_list_is_filtered(page: Page, folder: Path, server: ReaderServer) -> None:
    (folder / "seria").mkdir()
    for name in ("a.cbz", "a-PL.cbz", "b.cbz", "seria/c.cbz", "seria/d-PL.cbz"):
        make_cbz(folder / name, {"1.png": png(), "2.png": png()})
    server.scan()
    server.progress.save(str(folder / "b.cbz"), 2, 2, True)
    page.goto("/")
    series, issues = page.locator("#shelf .tile:visible"), page.locator("#comics .tile:visible .name")
    expect(series.locator(".name")).to_have_text(["komiksy: luźne zeszyty", "seria"])
    expect(series.locator(".issues")).to_have_text(["2 zeszyty", "2 zeszyty"])
    expect(series.locator(".count")).to_have_text(["1/2"])  # b is read
    expect(issues).to_have_count(0)

    page.locator("#search").fill("d")
    expect(issues).to_have_text(["d"])  # a search goes through all series
    expect(series).to_have_count(0)
    page.locator("#search").fill("seria")
    expect(series.locator(".name")).to_have_text(["seria"])  # and finds a series by its name
    expect(issues).to_have_text(["c", "d"])
    page.locator("#search").fill("")
    expect(issues).to_have_count(0)

    page.get_by_role("button", name="Do przetłumaczenia").click()
    expect(series.locator(".issues")).to_have_text(["1 z 2 zeszytów", "1 z 2 zeszytów"])
    expect(page.locator("#found")).to_have_text("2 z 4")
    page.get_by_role("button", name="Do przetłumaczenia").click()
    page.get_by_role("button", name="Zaczęte").click()
    expect(series.locator(".name")).to_have_text(["komiksy: luźne zeszyty"])
    series.first.locator("a").click()
    expect(issues).to_have_text(["a"])  # not b, read to the end; the filter works in a series too
    expect(page.locator("#found")).to_have_text("1 z 2")
    page.locator("#search").fill("b")
    expect(page.locator("#no-results p")).to_have_text("Żaden zeszyt ani folder nie pasuje do „b” z włączonym „Zaczęte”.")
    page.reload()
    expect(page.locator("#no-results")).to_be_visible()  # the search and the filters outlive a reload
    page.get_by_role("button", name="Bez filtrów: 1 zeszyt").click()
    expect(issues).to_have_text(["b"])  # the typed words stay
    page.get_by_role("button", name="Zaczęte").click()
    page.get_by_role("button", name="Wyczyść").click()
    expect(page.locator("#search")).to_be_focused()
    expect(issues).to_have_text(["a", "b"])  # back in the series
    page.reload()
    expect(issues).to_have_text(["a", "b"])


def test_a_series_opens_from_the_shelf_and_the_way_back_is_kept(page: Page, folder: Path) -> None:
    for number in range(60):
        (folder / f"s{number:02}").mkdir()
        make_cbz(folder / f"s{number:02}" / f"zeszyt {number:02}.cbz", {"1.png": png(), "2.png": png()})
    page.goto("/")
    link = page.locator("#shelf .tile > a", has_text="s50")
    link.scroll_into_view_if_needed()
    place = page.evaluate("scrollY")
    assert place > 500
    issues, title = page.locator("#comics .tile:visible .name"), page.locator("#comics h2:visible")

    link.click()
    expect(title).to_have_text("s50")
    expect(issues).to_have_text(["zeszyt 50"])
    expect(page.locator("#comics .tile:visible > a")).to_be_focused()
    page.locator("#comics .tile:visible > a").click()
    expect(page.locator("#reader")).to_be_visible()
    page.keyboard.press("Escape")
    expect(title).to_have_text("s50")  # from the comic to its series
    page.keyboard.press("Escape")
    expect(link).to_be_focused()  # and from the series to the same place of the shelf
    assert page.evaluate("scrollY") == place

    link.click()
    expect(title).to_have_text("s50")
    page.reload()
    expect(title).to_have_text("s50")
    page.get_by_role("link", name="Wszystkie serie").click()  # a step back, also after a reload
    expect(link).to_be_focused()
    assert page.evaluate("scrollY") == place
    page.go_forward()
    expect(title).to_have_text("s50")

    page.goto("/")
    page.locator("#search").fill("s4")
    page.locator("#shelf .tile:visible > a", has_text="s49").click()
    expect(page).to_have_title("s49 · inkshift")
    page.get_by_role("link", name="Wyniki szukania").click()
    expect(page.locator("#shelf .tile:visible")).to_have_count(10)
    expect(page.locator("#search")).to_have_value("s4")

    page.goto("/?seria=" + quote(str(folder / "s50"), safe=""))
    expect(title).to_have_text("s50")
    page.keyboard.press("Escape")  # there is nothing to come back to, but the series is seen
    expect(link).to_be_focused()
    expect(link).to_be_in_viewport()
    page.goto("/?seria=nie-ma")
    expect(page.locator("#toast")).to_contain_text("W bibliotece nie ma teraz serii „nie-ma”.")
    assert page.evaluate("location.search") == ""


def test_a_series_shows_what_is_read_and_is_marked_whole(page: Page, folder: Path, server: ReaderServer) -> None:
    (folder / "x").mkdir()
    make_cbz(folder / "y #1.cbz", {"1.png": png()})
    paths = [make_cbz(folder / "x" / f"x #0{number}.cbz", {"1.png": png(), "2.png": png(), "3.png": png()}) for number in (1, 2, 3)]
    server.scan()
    server.progress.save(str(paths[0]), 3, 3, True)
    server.progress.save(str(paths[1]), 1, 3, False)
    before = [server.progress.get(str(path)) for path in paths]
    page.goto("/")
    tile = page.locator("#shelf .tile", has_text="x")
    expect(tile.locator(".mark")).to_have_attribute("data-tip", "Przeczytane 1 z 3 zeszytów, zaczęte: 1")
    tile.locator("a").click()
    expect(page.locator("#comics h2:visible")).to_have_attribute("data-count", "przeczytane 1 z 3")
    expect(page.locator("#comics .next:visible")).to_have_text("Czytaj dalej: #02")
    expect(page.locator("#comics .tile:visible > a").nth(1)).to_be_focused()  # the one being read

    expect(page.locator("#comics .here:visible")).to_have_text("Czytasz")

    more = page.get_by_role("button", name="Więcej: x", exact=True)
    more.click()
    page.get_by_role("menuitem", name="Oznacz całą serię jako przeczytaną").click()
    expect(page.locator("#toast")).to_contain_text("Przeczytana seria: x, 2 zeszyty")
    expect(page.locator("#comics .tile:visible .tick")).to_have_count(3)
    expect(more).to_be_focused()
    page.keyboard.press("Control+z")
    expect(page.locator("#comics .tile:visible .tick")).to_have_count(1)
    wait_until(page, lambda: [server.progress.get(str(path)) for path in paths] == before)  # all at once

    more.click()
    page.get_by_role("menuitem", name="Oznacz całą serię jako nieprzeczytaną").click()
    expect(page.locator("#question")).to_have_text("Oznaczyć serię „x” jako nieprzeczytaną? Przepadnie postęp czytania: 2 zeszyty.")
    page.locator("#ask").get_by_role("button", name="Anuluj").click()
    assert [server.progress.get(str(path)) for path in paths] == before


def test_a_series_read_from_its_middle_goes_on_from_there(page: Page, folder: Path, server: ReaderServer) -> None:
    (folder / "x v2").mkdir()
    make_cbz(folder / "y #1.cbz", {"1.png": png()})
    paths = [make_cbz(folder / "x v2" / f"{name}.cbz", {"1.png": png(), "2.png": png()}) for name in ("Inna #9", "x v2 #1", "x v2 #2", "x v2 #3")]
    server.scan()
    page.goto("/")
    tile = page.locator("#shelf .tile", has_text="x v2")
    assert "x+v2+%231.cbz" in (tile.locator("img").get_attribute("src") or "")  # not the cover of another series
    tile.locator("a").click()
    start = page.locator("#comics .next:visible")
    expect(start).to_have_text("Zacznij")  # a name unlike that of the series would be too long for a button
    expect(start).to_have_attribute("title", "Inna #9")
    expect(page.locator("#comics .here")).to_have_count(0)

    page.locator("#comics .tile:visible").nth(2).hover()
    page.get_by_role("button", name="Więcej: x v2 #2").click()
    page.get_by_role("menuitem", name="Oznacz jako przeczytany").click()
    expect(start).to_have_text("Czytaj dalej: #3")
    expect(page.locator("#comics .tile:visible", has=page.locator(".here")).locator(".name")).to_have_text("x v2 #3")
    server.progress.save(str(paths[3]), 2, 2, True)
    page.reload()
    expect(start).to_have_attribute("title", "Inna #9")  # nothing after it: from the start


def test_the_tools_and_the_index_keep_the_place_of_the_list(page: Page, folder: Path) -> None:
    (folder / "x").mkdir()
    make_cbz(folder / "y #1.cbz", {"1.png": png()})
    for number in range(60):
        make_cbz(folder / "x" / f"x #{number:02}.cbz", {"1.png": png()})
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto("/")
    page.locator("#shelf .tile > a", has_text="x").click()
    page.evaluate("scrollTo(0, 1200)")
    page.keyboard.press("/")
    for _ in range(4):  # the filters, the folders and the help
        page.keyboard.press("Tab")
        assert page.evaluate("scrollY") == 1200
    expect(page.get_by_role("button", name="Pomoc")).to_be_focused()
    page.locator("#index-switch").evaluate("button => button.click()")
    expect(page.locator("#index")).to_be_visible()
    page.locator("#index-switch").evaluate("button => button.click()")
    assert page.evaluate("scrollY") == 1200  # though the covers changed their columns twice


def test_slash_and_escape_go_back_to_the_search(page: Page, folder: Path) -> None:
    for name in ("spider 1.cbz", "spider 2.cbz", "magneto 1.cbz"):
        make_cbz(folder / name, {"1.png": png()})
    page.goto("/")
    names, search = page.locator("#comics .tile:visible .name"), page.locator("#search")
    expect(search).to_be_visible()
    page.keyboard.press("/")
    page.keyboard.type("spider")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("/")
    page.keyboard.type("magneto")  # in place of the old words
    expect(names).to_have_text(["magneto 1"])
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Escape")
    expect(search).to_be_focused()
    expect(search).to_have_value("magneto")
    page.keyboard.press("Escape")
    expect(search).to_have_value("")


def test_the_search_leads_to_its_results(page: Page, folder: Path) -> None:
    for number in (5, 50, 75):
        make_cbz(folder / f"Wolverine {number:03}.cbz", {"1.png": png(), "2.png": png()})
    page.goto("/")
    names, search = page.locator("#comics .tile:visible .name"), page.locator("#search")
    search.fill("wolverine")
    search.press("ArrowDown")
    expect(page.locator("#comics .tile:visible > a").first).to_be_focused()
    page.keyboard.press("End")
    expect(page.locator("#comics .tile:visible > a").last).to_be_focused()

    search.fill("")
    page.get_by_role("button", name="Do przetłumaczenia").click()
    page.locator("#comics .tile").first.hover()
    page.get_by_role("button", name="Więcej: Wolverine 005").click()
    page.get_by_role("menuitem", name="Oznacz jako polski").click()
    expect(names).to_have_text(["Wolverine 050", "Wolverine 075"])
    expect(page.locator("#comics .tile:visible > a").first).to_be_focused()  # the neighbour of the one that went away

    page.get_by_role("button", name="Do przetłumaczenia").click()
    search.fill("wolverine 5")
    expect(names).to_have_text(["Wolverine 005"])  # not 50 and 75
    search.press("Enter")
    expect(page.locator("#title")).to_have_text("Wolverine 005")


def test_the_end_of_a_translation_does_not_push_the_list(page: Page, folder: Path) -> None:
    (folder / "x").mkdir()
    for name in ("y #1", *(f"x/x #{number:02}" for number in range(40))):
        make_cbz(folder / f"{name}.cbz", {"1.png": png()})
    state: dict[str, object] = {"state": "running", "path": str(folder / "y #1.cbz"), "title": "y #1", "page": 1, "pages": 2}
    job_stub(page, state)
    page.set_viewport_size({"width": 1000, "height": 800})
    page.goto("/")
    page.locator("#shelf .tile > a", has_text="x").click()
    expect(page.locator("#mini")).to_be_visible()  # the only trace of it in a narrow window
    expect(page.locator("#job")).to_be_hidden()
    page.evaluate("scrollBy(0, 300)")
    place = "document.getElementById('library').getBoundingClientRect().top"
    before = page.evaluate(place)
    state.update(state="done", findings=0)
    expect(page.locator("#toast")).to_contain_text("Gotowe: y #1")
    assert abs(page.evaluate(place) - before) < 1

    page.locator("#comics .tile:visible > a").nth(20).click()
    expect(page.locator("#reader")).to_be_visible()
    expect(page.locator("#toast")).to_be_hidden()  # it would lie on the page


@pytest.fixture
def phone(browser: Browser, server: ReaderServer) -> Iterator[Page]:
    context = browser.new_context(
        base_url=f"http://127.0.0.1:{server.server_port}", reduced_motion="reduce",
        viewport={"width": 384, "height": 700}, is_mobile=True, has_touch=True,
    )
    yield context.new_page()
    context.close()


def choose_view(page: Page, name: str) -> None:
    for button in (page.get_by_role("button", name="Widok", exact=True), page.get_by_role("dialog").get_by_role("button", name=name)):
        button.tap() if page.evaluate("phone.matches") else button.click()
    expect(page.get_by_role("dialog")).to_have_count(0)


def fingers(phone: Page, *paths: tuple[tuple[int, int], tuple[int, int]]) -> None:
    """Move fingers over the screen, each from its first point to its second."""
    session = phone.context.new_cdp_session(phone)
    for step in range(6):
        points = [{"x": a[0] + (b[0] - a[0]) * step / 5, "y": a[1] + (b[1] - a[1]) * step / 5, "id": id} for id, (a, b) in enumerate(paths)]
        session.send("Input.dispatchTouchEvent", {"type": "touchMove" if step else "touchStart", "touchPoints": points})
    session.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    session.detach()


def test_a_phone_shows_a_page_part_by_part(phone: Page, folder: Path) -> None:
    comic = make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in (1, 2, 3)})
    open_comic(phone, comic)
    position, bar, stage = phone.locator("#position"), phone.locator("#bar"), phone.locator("#stage")

    def corner() -> tuple[int, int]:
        box = phone.locator(".view.current .page").bounding_box()
        assert box and abs(box["height"] - size) < 2
        return round(box["x"]), round(box["y"])

    size, seen = 576, []
    phone.touchscreen.tap(190, 300)  # hides the bar shown after the opening
    assert corner() == (0, 62)  # the whole page first
    phone.touchscreen.tap(350, 400)
    size = 1000
    for _ in range(4):
        seen.append(corner())
        expect(position).to_have_text("1 / 3")
        phone.touchscreen.tap(350, 600)  # also where the hidden bar lies
    right, bottom = 384 - round(size * 2 / 3), 700 - size
    assert seen == [(0, 0), (right, 0), (0, bottom), (right, bottom)]
    expect(position).to_have_text("2 / 3")
    phone.touchscreen.tap(20, 300)  # back to the last part
    expect(position).to_have_text("1 / 3")
    assert corner() == (right, bottom)

    fingers(phone, ((60, 400), (340, 410)))  # moves the page
    assert corner()[0] > right
    fingers(phone, ((340, 400), (40, 410)))
    fingers(phone, ((340, 400), (40, 410)))  # nothing more on this side: goes on
    expect(position).to_have_text("2 / 3")
    phone.touchscreen.tap(350, 400)  # from the whole page to its first part; Chrome sends no click after a swipe
    assert phone.evaluate("at") == 1

    fingers(phone, ((150, 300), (110, 300)), ((230, 300), (270, 300)))  # the new size stays for the next pages, also after a reload
    size = phone.evaluate("partSize")
    assert size > 1500
    phone.reload()
    expect(position).to_have_text("2 / 3")
    phone.touchscreen.tap(350, 400)
    corner()
    expect(stage).to_have_attribute("data-mode", "parts")

    expect(bar).to_have_css("opacity", "0")  # it went away with the first step
    phone.touchscreen.tap(350, 690)  # the bottom edge brings it back, and stays on the same part
    expect(bar).to_have_css("opacity", "1")
    assert phone.evaluate("at") == 1
    phone.touchscreen.tap(190, 200)
    expect(bar).to_have_css("opacity", "0")
    phone.wait_for_timeout(600)  # not a double tap
    phone.touchscreen.tap(190, 200)
    expect(bar).to_have_css("opacity", "1")
    choose_view(phone, "Jedna strona")
    expect(stage).to_have_attribute("data-mode", "one")
    fingers(phone, ((340, 200), (40, 210)))
    expect(position).to_have_text("3 / 3")
    phone.touchscreen.tap(190, 690)  # the swipe took the bar away
    expect(bar).to_have_css("opacity", "1")
    choose_view(phone, "Panel po panelu")
    expect(stage).to_have_attribute("data-mode", "parts")


def test_a_phone_goes_from_panel_to_panel(phone: Page, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    boxes = [(0.0, 0.0, 1.0, 0.3), (0.0, 0.3, 0.4, 1.0), (0.4, 0.3, 1.0, 0.6), (0.4, 0.6, 1.0, 1.0)]
    monkeypatch.setattr("inkshift.web.find_panels", lambda data: boxes)
    open_comic(phone, make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in (1, 2)}))
    position = phone.locator("#position")
    phone.touchscreen.tap(190, 300)  # hides the bar shown after the opening
    phone.wait_for_function("panels.get(1)?.length === 4 && panels.get(2)?.length === 4")

    expect(phone.locator(".current .light")).to_have_count(0)  # the whole page first
    phone.touchscreen.tap(350, 400)
    seen = set()
    for _ in range(20):
        if position.text_content() != "1 / 2":
            break
        page = phone.locator(".view.current .page").bounding_box()
        assert page
        light = phone.locator(".current .light").bounding_box()
        assert light and light["x"] < 192 < light["x"] + light["width"] and light["y"] < 350 < light["y"] + light["height"]
        for index, (left, top, right, bottom) in enumerate(boxes):
            x, y = page["x"] + (left + right) / 2 * page["width"], page["y"] + (top + bottom) / 2 * page["height"]
            if 0 <= x <= 384 and 0 <= y <= 700:
                seen.add(index)
        phone.touchscreen.tap(350, 400)
    assert seen == {0, 1, 2, 3}
    expect(position).to_have_text("2 / 2")
    phone.touchscreen.tap(20, 400)  # back to the last panel
    expect(position).to_have_text("1 / 2")
    assert phone.evaluate("at === parts().length - 1")


def test_the_settings_are_kept_beside_the_code_of_a_phone(phone: Page, server: ReaderServer, folder: Path) -> None:
    phone.context.add_cookies([{"name": "inkshift", "value": "kod", "url": f"http://127.0.0.1:{server.server_port}", "httpOnly": True}])
    open_comic(phone, make_cbz(folder / "a.cbz", {"1.png": png((200, 300))}))
    choose_view(phone, "Jedna strona")
    phone.reload()
    expect(phone.locator("#stage")).to_have_attribute("data-mode", "one")


def test_a_phone_scrolls_all_pages(phone: Page, folder: Path) -> None:
    open_comic(phone, make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 21)}))
    position, bar = phone.locator("#position"), phone.locator("#bar")
    choose_view(phone, "Przewijanie")
    fingers(phone, ((190, 500), (190, 50)))  # above the bar
    expect(position).not_to_have_text("1 / 20")
    expect(bar).to_have_css("opacity", "0")
    phone.wait_for_timeout(600)  # the scroll comes to rest
    phone.touchscreen.tap(190, 690)
    expect(bar).to_have_css("opacity", "1")
    phone.touchscreen.tap(190, 200)
    before = phone.evaluate("stage.scrollTop")
    phone.touchscreen.tap(350, 300)  # a screen further
    wait_until(phone, lambda: phone.evaluate("stage.scrollTop") > before + 500)


def test_shelves_on_a_phone_are_rows(phone: Page, folder: Path) -> None:
    for name in ("A", "B", "C", "D", "E", "Ultimate/F", "Ultimate/G"):
        (folder / name).mkdir(parents=True)
        for number in (1, 2):
            make_cbz(folder / name / f"{name[-1]} {number}.cbz", {"1.png": png()})
    phone.goto("/")
    parts = phone.locator("#shelf .part")
    tiles = parts.first.locator(".tile")
    tops = lambda: {round(box["y"]) for tile in tiles.all() if (box := tile.bounding_box())}
    expect(tiles).to_have_count(5)
    assert len(tops()) == 1  # one row
    assert phone.evaluate("document.documentElement.scrollWidth") == 384  # only the row moves aside
    expect(parts.last.locator(".all-switch")).to_be_hidden()  # two series fit
    parts.first.locator(".shelf").evaluate("shelf => (shelf.scrollLeft = 200)")

    tiles.nth(2).locator("a").tap()
    expect(phone.locator("#comics .tile:visible")).to_have_count(2)
    phone.get_by_role("link", name="Wszystkie serie").first.tap()
    wait_until(phone, lambda: parts.first.locator(".shelf").evaluate("shelf => shelf.scrollLeft") > 100)  # where it was left
    phone.get_by_role("button", name="Pokaż wszystkie: Osobne serie").tap()
    assert len(tops()) == 3
    phone.get_by_role("button", name="Zwiń: Osobne serie").tap()
    assert len(tops()) == 1


def test_an_issue_has_its_number_on_the_cover(page: Page, folder: Path) -> None:
    for series, names in {"Punisher": ("Punisher vol 2 001", "Punisher v 7#11", "Punisher Annual", "Punisher 2009"), "Zorro": ("Zorro 1",)}.items():
        (folder / series).mkdir()
        for name in names:
            make_cbz(folder / series / f"{name}.cbz", {"1.png": png()})
    page.goto("/")
    page.locator("#shelf .tile", has_text="Punisher").locator("a").click()
    numbers = {tile.locator(".name").inner_text(): tile.locator(".issue").all_inner_texts() for tile in page.locator("#comics .tile:visible").all()}
    assert numbers == {"Punisher vol 2 001": ["#1"], "Punisher v 7#11": ["#11"], "Punisher Annual": [], "Punisher 2009": []}

    face, tile = page.locator("#comics .face:visible"), page.locator("#comics .tile:visible").first
    cover, issue = face.locator("img").bounding_box(), tile.bounding_box()
    assert cover and issue and cover["x"] + cover["width"] < issue["x"]  # beside the issues
    page.set_viewport_size({"width": 500, "height": 800})
    cover, issue = face.locator("img").bounding_box(), tile.bounding_box()
    assert cover and issue and cover["y"] + cover["height"] < issue["y"]  # above them


def test_a_finding_on_a_phone_is_in_the_middle(phone: Page, folder: Path) -> None:
    finding = {"kind": "small", "title": "Bardzo mały tekst", "page": 2, "bubble": 1, "box": [150, 220, 180, 240], "detail": "Tak"}
    report = json.dumps({"total": 1, "findings": [finding]}).encode()
    open_comic(phone, make_cbz(folder / "a-PL.cbz", {"1.png": png((200, 300)), "2.png": png((200, 300)), REPORT_NAME: report}))
    phone.locator("#report-switch").tap()
    phone.locator("#report li button").first.tap()
    expect(phone.locator("#report")).to_be_hidden()
    box = phone.locator(".frame").bounding_box()
    assert box and box["x"] > -20 and box["x"] + box["width"] < 404 and 0 < box["y"] and box["y"] + box["height"] < 700


def test_favorites(page: Page, folder: Path) -> None:
    for name in ("x", "y"):
        (folder / name).mkdir()
        for number in (1, 2):
            make_cbz(folder / name / f"{name} {number}.cbz", {"1.png": png()})
    page.goto("/")
    shelf, only = page.locator("#shelf .tile:visible .name"), page.locator("#favorite")
    expect(shelf).to_have_text(["x", "y"])
    expect(only).to_be_hidden()  # there are none yet

    page.locator("#shelf .tile", has_text="x").hover()
    page.get_by_role("button", name="Więcej: x").click()
    page.get_by_role("menuitem", name="Dodaj do ulubionych").click()
    expect(page.locator("#shelf .favorite")).to_have_count(1)
    page.locator('#shelf a[data-dir$="/y"]').click()
    page.locator("#comics .tile:visible", has_text="y 2").hover()
    page.get_by_role("button", name="Więcej: y 2").click()
    page.get_by_role("menuitem", name="Dodaj do ulubionych").click()
    expect(only).to_be_visible()
    only.click()
    expect(page.locator("#comics .tile:visible .name")).to_have_text(["y 2"])
    page.get_by_role("link", name="Wszystkie serie").first.click()
    expect(shelf).to_have_text(["x", "y"])
    expect(page.locator("#found")).to_have_text("3 z 4")  # the whole series and one issue

    page.locator("#shelf .tile", has_text="x").hover()
    page.get_by_role("button", name="Więcej: x").click()
    page.get_by_role("menuitem", name="Usuń z ulubionych").click()
    expect(shelf).to_have_text(["y"])
    page.keyboard.press("Control+z")
    expect(shelf).to_have_text(["x", "y"])


def test_a_phone_does_not_choose_the_folders(page: Page) -> None:
    page.route("**/api/comics", lambda route: route.fulfill(json={"folders": [], "picker": False, "local": False}))
    page.goto("/")
    expect(page.locator("#notes")).to_contain_text("Dodaj na komputerze folder")
    expect(page.locator("#folders-switch")).to_be_hidden()
    expect(page.get_by_role("button", name="Dodaj folder")).to_have_count(0)


def test_the_index_of_series_is_closed_until_asked_for(page: Page, folder: Path) -> None:
    for name in ("Ultimate/X", "Ultimate/Y", "Wolverine"):
        (folder / name).mkdir(parents=True)
        make_cbz(folder / name / "1.cbz", {"1.png": png()})
        make_cbz(folder / name / "2.cbz", {"1.png": png()})
    for name in ("X", "Y"):
        make_cbz(folder / "Ultimate" / name / "1-PL.cbz", {"1.png": png()})
        make_cbz(folder / "Ultimate" / name / "2-PL.cbz", {"1.png": png()})
    page.goto("/")
    index, switch = page.locator("#index"), page.get_by_role("button", name="Spis serii")
    expect(page.locator("#shelf h2")).to_have_text(["Osobne serie", "Ultimate"])
    expect(index).to_be_hidden()
    switch.click()
    expect(switch).to_have_attribute("aria-expanded", "true")
    expect(index.locator(".label:visible")).to_have_text(["Wszystkie serie", "Ultimate", "Wolverine"])
    expect(index.locator(".number:visible")).to_have_text(["6 zeszytów", "4", "2"])  # issues everywhere
    page.reload()
    expect(index).to_be_visible()  # kept

    index.get_by_text("Ultimate").click()
    index.get_by_text("Y", exact=True).click()
    expect(page.locator("#comics h2:visible")).to_have_text("Y")
    expect(index.locator('[aria-current="page"] .label')).to_have_text("Y")
    page.keyboard.press("ArrowDown")
    expect(index.get_by_role("link", name="Wolverine")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#comics h2:visible")).to_have_text("Wolverine")
    expect(index.get_by_role("link", name="Wolverine")).to_be_focused()  # the next series is an arrow away
    page.get_by_role("button", name="Do przetłumaczenia").click()
    expect(index.locator(".label:visible")).to_have_text(["Wszystkie serie", "Wolverine"])
    page.get_by_role("button", name="Do przetłumaczenia").click()

    page.set_viewport_size({"width": 700, "height": 800})
    index.get_by_text("X", exact=True).click()
    expect(index).to_be_hidden()  # in a narrow window it would cover the comics
    expect(page.locator("#comics h2:visible")).to_have_text("X")
    for width in (1920, 1280, 1000, 700, 360):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


def test_the_index_shows_folders_in_folders(page: Page, folder: Path) -> None:
    for name in ("Marvel/Magneto", "Marvel/Spider/Amazing", "Marvel/Spider/Amazing/Special", "Marvel/Spider/Scarlet", "Zorro"):
        (folder / name).mkdir(parents=True, exist_ok=True)
        for number in (1, 2):
            make_cbz(folder / name / f"{number}.cbz", {"1.png": png()})
    make_cbz(folder / "Marvel" / "Spider" / "Scarlet" / "1-PL.cbz", {"1.png": png()})
    make_cbz(folder / "Marvel" / "Spider" / "Scarlet" / "2-PL.cbz", {"1.png": png()})
    page.goto("/")
    page.get_by_role("button", name="Spis serii").click()
    index = page.locator("#index")
    labels, folders = index.locator(".label:visible"), index.locator("summary")
    expect(labels).to_have_text(["Wszystkie serie", "Marvel", "Zorro"])
    folders.filter(has_text="Marvel").click()
    expect(labels).to_have_text(["Wszystkie serie", "Marvel", "Magneto", "Spider", "Zorro"])
    folders.filter(has_text="Spider").click()
    expect(labels).to_have_text(["Wszystkie serie", "Marvel", "Magneto", "Spider", "Amazing", "Scarlet", "Zorro"])
    folders.filter(has_text="Amazing").click()
    expect(labels).to_have_text(["Wszystkie serie", "Marvel", "Magneto", "Spider", "Amazing", "Amazing", "Special", "Scarlet", "Zorro"])
    expect(index.locator(".number:visible")).to_have_text(["10 zeszytów", "8", "2", "6", "4", "2", "2", "2", "2"])  # a folder counts all below it
    left = [label.bounding_box() for label in labels.all()]
    assert all(box for box in left)
    marvel, magneto, spider, amazing, own = (box["x"] for box in left[1:6] if box)
    assert marvel < magneto == spider < amazing < own

    page.get_by_role("button", name="Do przetłumaczenia").click()  # Scarlet is in Polish
    expect(labels.filter(has_text="Scarlet")).to_have_count(0)
    page.get_by_role("button", name="Do przetłumaczenia").click()
    index.get_by_text("Special").click()
    page.reload()
    expect(index.locator('[aria-current="page"] .label')).to_have_text("Special")  # its folders are open
    expect(index.locator('[aria-current="page"]')).to_be_visible()


def report_of(*pages: int) -> bytes:
    findings = [{"page": page, "bubble": 1, "kind": "small", "detail": "", "box": [20, 30, 100, 80]} for page in pages]
    return json.dumps({"total": 9, "findings": findings}).encode()


def test_the_list_comes_back_where_it_was(page: Page, folder: Path) -> None:
    for number in range(60):
        make_cbz(folder / f"{number:02}.cbz", {f"{page}.png": png((200, 300)) for page in range(1, 6)})
    page.goto("/")
    link = page.locator('.tile[data-search^="40 "] > a')
    link.scroll_into_view_if_needed()
    place = page.evaluate("scrollY")
    assert place > 500
    top = lambda: link.evaluate("link => Math.round(link.getBoundingClientRect().top)")
    before = top()
    link.click()
    expect(page.locator("#reader")).to_be_visible()
    page.keyboard.press("ArrowRight")  # it comes to the top of the list, which pushes the folders down
    page.keyboard.press("Escape")
    expect(link).to_be_focused()
    expect(page.locator("#now h2")).to_have_text("40")
    wait_until(page, lambda: abs(top() - before) <= 1)

    link.click()
    expect(page.locator("#reader")).to_be_visible()
    page.go_back()
    expect(link).to_be_focused()
    wait_until(page, lambda: abs(top() - before) <= 1)


def test_looking_at_findings_leaves_the_place_in_the_comic(page: Page, folder: Path, server: ReaderServer) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 10)}  # [1], [2, 3], [4, 5], [6, 7], [8, 9]
    comic = make_cbz(folder / "a.cbz", pages)
    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: report_of(8, 6)})
    saved = lambda: server.progress.get(str(comic))
    open_comic(page, comic)
    page.wait_for_timeout(200)
    assert saved() is None  # only opened, so it does not become the comic being read
    page.keyboard.press("ArrowRight")
    wait_until(page, lambda: (saved() or {}).get("page") == 2)

    position = page.locator("#position")
    page.locator("#report-switch").click()
    page.locator("#report li button").last.click()  # in the order of the pages
    expect(position).to_have_text("8–9 / 9")
    page.keyboard.press("p")
    expect(position).to_have_text("6–7 / 9")
    page.keyboard.press("n")
    page.keyboard.press("n")
    expect(position).to_have_text("8–9 / 9")
    expect(page.locator("#toast")).to_contain_text("Dalej nie ma już uwag.")
    expect(page.locator("#segments i.read")).to_have_count(3)  # the slider keeps the place too
    page.wait_for_timeout(200)
    assert saved()["page"] == 2 and not saved()["finished"]

    page.keyboard.press("Escape")  # in the report the End key scrolls it
    page.keyboard.press("End")
    expect(position).to_have_text("8–9 / 9")
    page.keyboard.press("ArrowRight")
    card = page.locator("#end")
    expect(card).to_contain_text("Koniec: a")
    page.wait_for_timeout(200)
    assert saved()["page"] == 2 and not saved()["finished"]  # a jump is not reading, also past the last page
    card.get_by_role("button", name="Wróć na stronę 2").click()
    expect(position).to_have_text("2–3 / 9")
    page.keyboard.press("Home")
    for _ in range(4):
        page.keyboard.press("ArrowRight")
    wait_until(page, lambda: saved()["finished"])
    page.keyboard.press("ArrowRight")
    expect(card).to_contain_text("Przeczytane: a")
    for _ in range(3):
        page.keyboard.press("ArrowLeft")
    expect(position).to_have_text("4–5 / 9")
    page.wait_for_timeout(200)
    assert saved()["page"] == 8  # looking back does not begin the comic again


def test_a_comic_is_marked_by_hand_from_its_cover(page: Page, folder: Path, server: ReaderServer) -> None:
    comic = make_cbz(folder / "a.cbz", {"1.png": png(), "2.png": png()})
    server.progress.save(str(comic), 2, 2, True)
    page.goto("/")
    more = page.get_by_role("button", name="Więcej: a")
    page.locator(".tile > a").focus()
    page.keyboard.press("Tab")
    expect(more).to_be_focused()
    page.keyboard.press("Enter")
    before = server.progress.get(str(comic))
    page.get_by_role("menuitem", name="Oznacz jako nieprzeczytany").click()
    expect(page.locator(".tick")).to_have_count(0)
    assert server.progress.get(str(comic)) is None
    expect(page.locator("#toast")).to_be_visible()
    page.keyboard.press("Control+z")  # the button is far away for the keyboard
    expect(page.locator(".tick")).to_have_count(1)
    assert server.progress.get(str(comic)) == before  # with its time, so it does not become the comic read last
    page.locator(".tile").hover()
    more.click()
    page.get_by_role("menuitem", name="Oznacz jako polski").click()
    expect(page.locator(".tile .action")).to_have_count(0)
    page.locator(".tile").hover()
    more.click()
    page.get_by_role("menuitem", name="Oznacz jako angielski").click()
    expect(page.locator(".tile .action")).to_have_count(1)

    open_comic(page, comic)
    with page.expect_request("**/api/translate") as request:
        page.route("**/api/translate", lambda route: route.fulfill(status=409, content_type="application/json", body='{"error": "Trwa już inne tłumaczenie."}'))
        page.locator("#bar").get_by_role("button", name="Przetłumacz").click()
    assert request.value.post_data_json == {"path": str(comic)}
    expect(page.locator("#toast")).to_contain_text("Trwa już inne tłumaczenie.")
    page.get_by_role("button", name="Oznacz jako polski").click()
    expect(page.locator("#only")).to_have_text("Tylko po polsku")
    page.locator("#toast").get_by_role("button", name="Cofnij").click()
    expect(page.locator("#only")).to_have_text("Tylko po angielsku")


def test_an_error_is_said_where_the_reader_looks(page: Page, folder: Path) -> None:
    for number in range(40):
        make_cbz(folder / f"{number:02}.cbz", {"1.png": png()})
    page.route("**/api/translate", lambda route: route.fulfill(status=409, content_type="application/json", body='{"error": "Trwa już inne tłumaczenie."}'))
    page.goto("/")
    page.get_by_role("button", name="Przetłumacz: 39").click()
    toast = page.locator("#toast")
    expect(toast).to_be_in_viewport()
    expect(toast).to_contain_text("Trwa już inne tłumaczenie.")

    page.unroute("**/api/translate")
    state: dict[str, object] = {"state": "running", "path": str(folder / "39.cbz"), "title": "39", "page": 2, "pages": 4}
    job_stub(page, state)
    page.route("**/api/translate", lambda route: route.fulfill(status=202, content_type="application/json", body="{}"))
    toast.get_by_role("button", name="Spróbuj ponownie").click()
    expect(toast).to_be_hidden()
    mini = page.locator("#mini")
    expect(mini.locator("span")).to_have_text("Tłumaczę 2/4: 39")  # the waves are far above
    expect(mini).to_be_in_viewport()
    page.get_by_role("button", name="Przetłumacz: 38").click(force=True)  # looks disabled, and says why
    expect(toast).to_contain_text("Naraz tłumaczy się jeden zeszyt, teraz: 39")
    with page.expect_request("**/api/stop"):
        mini.get_by_role("button", name="Przerwij").click()
        page.locator("#ask").get_by_role("button", name="Przerwij").click()


def test_keys_go_to_what_has_the_focus(page: Page, folder: Path) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 8)}
    make_cbz(folder / "a.cbz", pages)
    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: report_of(*range(1, 8), *range(1, 8), *range(1, 8), *range(1, 8))})
    open_comic(page, folder / "a.cbz")
    stage, position = page.locator("#stage"), page.locator("#position")
    page.locator("#grid-switch").focus()
    page.keyboard.press("Shift+Tab")  # to "next", so with the keyboard
    page.keyboard.press(" ")
    expect(position).to_have_text("2–3 / 7")
    expect(stage).to_have_attribute("data-lang", "pl")  # space pressed the button, not the switch

    page.locator("#fullscreen").focus()
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Enter")
    expect(page.locator("#report h2")).to_be_focused()
    page.keyboard.press("PageDown")
    wait_until(page, lambda: page.locator("#report").evaluate("report => report.scrollTop") > 0)  # it scrolls the report
    expect(page.locator("#report header")).to_be_in_viewport()
    page.keyboard.press("Escape")
    expect(page.locator("#report-switch")).to_be_focused()

    page.keyboard.press("g")
    for _ in range(12):
        page.keyboard.press("Tab")
        assert page.evaluate("!document.activeElement.closest('#bar, #report, #stage')")  # the grid keeps the focus
    page.keyboard.press("Escape")

    page.mouse.click(20, 300)  # the margin beside the pages
    expect(position).to_have_text("1 / 7")
    page.mouse.click(1260, 300)
    expect(position).to_have_text("2–3 / 7")


def test_the_list_answers_to_the_keyboard(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    page.goto("/")
    expect(page.locator("#list")).to_be_visible()
    page.keyboard.press("?")
    expect(page.locator("#keys")).to_be_visible()
    assert page.locator("#keys").evaluate("sheet => sheet.scrollTop") == 0
    page.keyboard.press("Escape")
    page.keyboard.press("/")
    expect(page.locator("#search")).to_be_focused()
    page.keyboard.type("?/")
    expect(page.locator("#search")).to_have_value("?/")


def test_a_silent_server_is_asked_again(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png()})
    page.route("**/api/comics", lambda route: route.abort())
    page.goto("/")
    expect(page.locator("#error")).to_contain_text("Serwer nie odpowiada.")
    page.unroute("**/api/comics")
    expect(page.locator(".tile .name")).to_have_text(["a"], timeout=8000)
    expect(page.locator("#error")).to_be_hidden()


def test_a_silent_server_is_not_a_broken_page(page: Page, folder: Path, server: ReaderServer) -> None:
    comic = make_cbz(folder / "a.cbz", {f"{number:02}.png": png((200, 300)) for number in range(1, 31)})
    open_comic(page, comic)
    page.keyboard.press("ArrowRight")
    wait_until(page, lambda: (server.progress.get(str(comic)) or {}).get("page") == 2)
    page.route("**/*", lambda route: route.abort())
    for _ in range(6):
        page.keyboard.press("ArrowRight")
    expect(page.locator("#position")).to_have_text("14–15 / 30")
    expect(page.locator(".view.current p")).to_have_text(["Strona 14 czeka na serwer.", "Strona 15 czeka na serwer."])
    expect(page.locator("#error")).to_contain_text("Serwer nie odpowiada.")
    page.unroute("**/*")
    expect(page.locator(".view.current img")).to_have_count(2, timeout=8000)
    expect(page.locator("#error")).to_be_hidden()
    wait_until(page, lambda: (server.progress.get(str(comic)) or {}).get("page") == 14)  # the place was not lost


def test_a_comic_read_again_is_back_on_the_shelf(page: Page, folder: Path, server: ReaderServer) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 10)}
    for name in ("a.cbz", "b.cbz", "c.cbz"):
        make_cbz(folder / name, pages)
    server.scan()
    server.progress.save(str(folder / "a.cbz"), 8, 9, True)
    server.progress.save(str(folder / "b.cbz"), 4, 9, True)
    page.goto("/")
    expect(page.locator("#now h2")).to_have_text("b")
    expect(page.locator("#reading")).to_be_hidden()
    tile = page.locator('#comics .tile[data-search^="b "]')
    expect(tile.locator(".count")).to_have_text("4/9")
    expect(tile.locator(".tick")).to_have_count(1)


def test_the_tooltip_of_the_progress_gives_the_shelf_no_scrollbar(page: Page, folder: Path, server: ReaderServer) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 10)}
    for name in ("a.cbz", "b.cbz"):
        make_cbz(folder / name, pages)
    server.scan()
    for name in ("a.cbz", "b.cbz"):
        server.progress.save(str(folder / name), 8, 9, True)
        server.progress.save(str(folder / name), 4, 9, True)
    page.goto("/")

    def tooltip_under(mark: Locator) -> bool:
        """Whether the light card of the tooltip starts right below the bar."""
        box = mark.bounding_box()
        assert box
        spot = page.screenshot(clip={"x": box["x"] + 3, "y": box["y"] + box["height"] + 8, "width": 1, "height": 1})
        return min(Image.open(BytesIO(spot)).convert("L").tobytes()) > 200

    shelf, listed = page.locator("#reading .shelf"), page.locator("#comics .mark").last
    assert not tooltip_under(shelf.locator(".mark"))
    shelf.locator(".progress").hover()
    wait_until(page, lambda: tooltip_under(shelf.locator(".mark")))
    assert shelf.evaluate("node => [node.scrollWidth - node.clientWidth, node.scrollHeight - node.clientHeight]") == [0, 0]
    page.evaluate("document.body.style.minHeight = '300vh'")
    page.mouse.wheel(0, 200)
    wait_until(page, lambda: page.evaluate("scrollY") > 100)
    listed.locator(".progress").hover()
    wait_until(page, lambda: tooltip_under(listed))


def test_versions_of_different_length_offer_a_new_translation(page: Page, folder: Path) -> None:
    make_cbz(folder / "a.cbz", {"1.png": png(), "2.png": png()})
    make_cbz(folder / "a-PL.cbz", {"1.png": png()})
    open_comic(page, folder / "a.cbz")
    toast = page.locator("#toast")
    expect(toast).to_contain_text("polska 1, angielska 2")
    toast.get_by_role("button", name="Przetłumacz ponownie").click()
    expect(page.locator("#ask")).to_contain_text("„a” ma już polską wersję.")
    page.keyboard.press("Escape")
    toast.get_by_role("button", name="Zamknij").click()
    expect(toast).to_be_hidden()


def test_the_bar_and_the_help_fit_the_window(page: Page, folder: Path) -> None:
    pages = {"1.png": png(), "2.png": png()}
    make_cbz(folder / "Długi tytuł pierwszego zeszytu.cbz", pages)
    make_cbz(folder / "b.cbz", pages)
    make_cbz(folder / "b-PL.cbz", {**pages, REPORT_NAME: report_of(1)})
    state: dict[str, object] = {"state": "running", "path": "x", "title": "x", "page": 12, "pages": 29}
    job_stub(page, state)
    for name in ("Długi tytuł pierwszego zeszytu.cbz", "b.cbz"):
        for running in ("running", "idle"):
            state.update(state=running)
            page.goto("about:blank")
            open_comic(page, folder / name)
            page.wait_for_timeout(200)
            for width in (1920, 1700, 1641, 1500, 1401, 1366, 1280, 1210, 1100, 1001, 900, 700, 390, 360):
                page.set_viewport_size({"width": width, "height": 800})
                out = page.evaluate("[...document.querySelectorAll('#bar button, #bar span')].filter((part) => part.checkVisibility()).map((part) => part.getBoundingClientRect()).filter((box) => box.left < 0 || box.right > innerWidth).length")
                assert out == 0, (name, running, width)

    page.keyboard.press("?")
    for size in ((1280, 600), (1366, 650), (700, 900)):
        page.set_viewport_size({"width": size[0], "height": size[1]})
        assert page.evaluate("document.querySelector('#keys').scrollWidth <= document.querySelector('#keys').clientWidth"), size


def test_beside_the_report_a_narrow_window_shows_one_page(page: Page, folder: Path) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 6)}
    make_cbz(folder / "a.cbz", pages)
    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: report_of(3)})
    page.set_viewport_size({"width": 900, "height": 800})
    open_comic(page, folder / "a.cbz")
    page.keyboard.press("ArrowRight")
    position = page.locator("#position")
    expect(position).to_have_text("2–3 / 5")
    page.locator("#report-switch").click()
    expect(position).to_have_text("2 / 5")
    page.keyboard.press("Escape")
    expect(position).to_have_text("2–3 / 5")


def test_a_finished_translation_of_the_open_comic_is_shown_at_once(page: Page, folder: Path) -> None:
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 8)}
    comic = make_cbz(folder / "a.cbz", pages)
    state: dict[str, object] = {"state": "running", "path": str(comic), "title": "a", "page": 2, "pages": 7}
    job_stub(page, state)
    open_comic(page, comic)
    page.keyboard.press("ArrowRight")
    expect(page.locator("#only")).to_have_text("Tylko po angielsku")

    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: report_of(3)})
    state.update(state="done", findings=1)
    expect(page.locator("#switch")).to_be_visible(timeout=5000)
    expect(page.locator("#translate")).to_be_hidden()  # a click would start it all over again
    expect(page.locator("#report-switch")).to_be_visible()
    expect(page.locator("#stage")).to_have_attribute("data-lang", "en")  # the page being read does not change by itself
    expect(page.locator("#position")).to_have_text("2–3 / 7")
    page.locator("#toast").get_by_role("button", name="Czytaj po polsku").click()
    expect(page.locator("#stage")).to_have_attribute("data-lang", "pl")


def test_a_search_deep_in_the_list_shows_the_first_match(page: Page, folder: Path) -> None:
    for number in range(80):
        make_cbz(folder / f"Spider-Man {number:02}.cbz", {"1.png": png()})
    page.goto("/")
    page.locator('.tile[data-search^="spider man 60 "] > a').scroll_into_view_if_needed()
    place = page.evaluate("scrollY")
    assert place > 500
    page.keyboard.press("/")
    page.keyboard.type("spiderman")  # written together
    expect(page.locator(".tile:visible")).to_have_count(80)
    expect(page.locator('.tile[data-search^="spider man 00 "]')).to_be_in_viewport()
    page.keyboard.press("Escape")
    wait_until(page, lambda: page.evaluate("scrollY") == place)
    page.reload()
    expect(page.locator(".tile").first).to_be_attached()
    wait_until(page, lambda: page.evaluate("scrollY") == place)


def test_after_a_jump_there_is_a_way_back(page: Page, folder: Path, server: ReaderServer) -> None:
    pages = {f"{number:02}.png": png((200, 300)) for number in range(1, 16)}
    comic = make_cbz(folder / "a.cbz", pages)
    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: report_of(8)})
    saved = lambda: (server.progress.get(str(comic)) or {}).get("page")
    open_comic(page, comic)
    page.keyboard.press("ArrowRight")
    wait_until(page, lambda: saved() == 2)
    back, position = page.locator("#return"), page.locator("#position")

    page.keyboard.press("n")
    expect(position).to_have_text("8–9 / 15")
    expect(page.locator(".frame p")).to_have_text("Bardzo mały tekst")  # said on the page, as the report is closed
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(200)
    assert saved() == 2  # one page further is still looking around
    expect(back).to_have_text("Wróć na stronę 2")
    page.keyboard.press("Backspace")
    expect(position).to_have_text("2–3 / 15")
    expect(back).to_be_hidden()

    page.keyboard.press("n")
    for _ in range(3):
        page.keyboard.press("ArrowRight")
    wait_until(page, lambda: saved() == 14)  # reading goes on there
    expect(back).to_be_hidden()

    page.keyboard.press("+")
    page.keyboard.press("Escape")
    expect(page.locator("#reader")).to_be_visible()  # it only sets the size back
    expect(page.locator("#zoom-level")).to_be_hidden()


def test_leaving_a_comic_is_a_step_back(page: Page, folder: Path) -> None:
    for name in ("a.cbz", "b.cbz"):
        make_cbz(folder / name, {"1.png": png()})
    page.goto("/")
    entries = page.evaluate("history.length")
    page.locator(".tile > a").first.click()
    expect(page.locator("#title")).to_have_text("a")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    expect(page.locator("#title")).to_have_text("b")  # it takes the place of the one before
    page.keyboard.press("Escape")
    expect(page.locator("#list")).to_be_visible()
    assert page.evaluate("history.length") == entries + 1
    assert page.evaluate("history.state") is None


def test_pages_turned_quickly_stop_at_the_end_card(page: Page, folder: Path) -> None:
    for name in ("a.cbz", "b.cbz"):
        make_cbz(folder / name, {"1.png": png(), "2.png": png()})
    open_comic(page, folder / "a.cbz")
    for _ in range(5):
        page.keyboard.press("ArrowRight")
    expect(page.locator("#end")).to_be_visible()
    page.wait_for_timeout(600)
    page.keyboard.press("ArrowRight")
    expect(page.locator("#title")).to_have_text("b")


def test_comics_to_translate_are_filtered_and_a_folder_is_marked_polish(page: Page, folder: Path, server: ReaderServer) -> None:
    (folder / "seria").mkdir()
    for name in ("a.cbz", "a-PL.cbz", "seria/b.cbz", "seria/c.cbz"):
        make_cbz(folder / name, {"1.png": png(), "2.png": png()})
    page.goto("/")
    names = page.locator("#comics .tile:visible .name")
    page.get_by_role("button", name="Do przetłumaczenia").click()
    expect(page.locator("#shelf .tile:visible .name")).to_have_text(["seria"])
    page.locator("#shelf .tile:visible > a").click()
    expect(names).to_have_text(["b", "c"])

    page.get_by_role("button", name="Więcej: seria").click()
    page.get_by_role("menuitem", name="Oznacz całą serię jako polską").click()
    expect(page.locator("#ask")).to_contain_text("Oznaczyć serię „seria” jako polską? Zeszyty bez polskiej wersji: 2. Znikną z „Do przetłumaczenia”.")
    page.locator("#ask").get_by_role("button", name="Oznacz").click()
    expect(names).to_have_count(0)
    page.locator("#toast").get_by_role("button", name="Cofnij").click()
    expect(names).to_have_text(["b", "c"])
    page.get_by_role("button", name="Więcej: seria").click()
    page.get_by_role("menuitem", name="Oznacz całą serię jako polską").click()
    page.locator("#ask").get_by_role("button", name="Oznacz").click()
    expect(names).to_have_count(0)
    page.get_by_role("button", name="Wyłącz filtr").click()
    expect(page.locator("#comics .lang")).to_have_text(["PL", "EN"])
    expect(page.locator("#comics .tile[data-pl]")).to_have_count(3)

    page.get_by_role("link", name="Wszystkie serie").click()
    page.locator("#shelf .tile > a", has_text="luźne zeszyty").click()
    page.locator("#comics .tile:visible").first.hover()
    page.get_by_role("button", name="Więcej: a").click()
    page.get_by_role("menuitem", name="Oznacz jako przeczytany").click()
    expect(page.locator("#comics .tick")).to_have_count(1)
    page.locator("#toast").get_by_role("button", name="Cofnij").click()
    expect(page.locator("#comics .tick")).to_have_count(0)
    assert server.progress.get(str(folder / "a.cbz")) is None


def test_the_shelves_and_the_grid_are_walked_with_the_arrows(page: Page, folder: Path) -> None:
    (folder / "seria").mkdir()
    pages = {f"{number}.png": png((200, 300)) for number in range(1, 13)}
    for name in ("a", "b", "c", "seria/d", "seria/e"):
        make_cbz(folder / f"{name}.cbz", pages)
    make_cbz(folder / "a-PL.cbz", {**pages, REPORT_NAME: report_of(3)})
    page.goto("/")
    page.locator("#shelf .tile > a").first.focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#shelf .tile > a").last).to_be_focused()
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("Enter")
    link = lambda title: page.locator(f'.tile[data-search^="{title} "] > a').first
    expect(link("a")).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(link("b")).to_be_focused()
    page.locator("#search").fill("e")  # the series "seria" and its comics, on two shelves
    page.locator("#shelf .tile:visible > a").focus()
    page.keyboard.press("ArrowDown")
    expect(link("d")).to_be_focused()  # the shelf below, in the same column
    page.keyboard.press("ArrowUp")
    expect(page.locator("#shelf .tile:visible > a")).to_be_focused()
    page.locator("#search").fill("")

    more = page.get_by_role("button", name="Więcej: a")
    more.focus()
    page.keyboard.press("Enter")
    items = page.locator("#menu button")
    expect(items.first).to_be_focused()
    page.keyboard.press("ArrowUp")
    expect(items.last).to_be_focused()
    page.keyboard.press("Escape")
    expect(more).to_be_focused()
    page.keyboard.press("Enter")
    page.keyboard.press("Tab")
    expect(page.locator("#menu")).to_be_hidden()
    again = page.get_by_role("button", name="Przetłumacz ponownie: a")
    expect(again).to_be_focused()
    page.keyboard.press("Enter")
    page.keyboard.press("Escape")
    expect(again).to_be_focused()

    open_comic(page, folder / "a.cbz")
    expect(page.get_by_role("heading", level=1, name="a", exact=True)).to_be_visible()
    page.keyboard.press("g")
    expect(page.get_by_role("button", name="Strona 1", exact=True)).to_be_focused()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    expect(page.get_by_role("button", name="Strona 3, 1 uwaga")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#position")).to_have_text("2–3 / 12")


def test_a_click_at_the_edge_of_a_page_turns_it(page: Page, folder: Path) -> None:
    open_comic(page, make_cbz(folder / "a.cbz", {f"{number}.png": png((200, 300)) for number in range(1, 8)}))
    page.keyboard.press("ArrowRight")
    position, spread = page.locator("#position"), page.locator(".view.current .page")
    expect(position).to_have_text("2–3 / 7")
    first, last = spread.first.bounding_box(), spread.last.bounding_box()
    assert first and last
    page.mouse.click(last["x"] + last["width"] - 20, 300)
    expect(position).to_have_text("4–5 / 7")
    page.mouse.click(first["x"] + 20, 300)
    expect(position).to_have_text("2–3 / 7")
    page.mouse.click(last["x"] + 20, 300)  # the middle only zooms, with a double click
    expect(position).to_have_text("2–3 / 7")
    page.mouse.dblclick(last["x"] + 20, 300)
    expect(page.locator("#zoom-level")).to_be_visible()


def test_the_menu_stays_open_after_the_scroll_that_led_to_it(page: Page, folder: Path) -> None:
    for number in range(40):
        make_cbz(folder / f"{number:02}.cbz", {"1.png": png()})
    page.goto("/")
    expect(page.locator(".tile")).to_have_count(40)
    page.evaluate("() => { scrollTo(0, 400); document.querySelectorAll('.tile .more')[8].click(); }")
    page.wait_for_timeout(200)
    expect(page.locator("#menu")).to_be_visible()
    page.evaluate("scrollBy(0, 100)")
    expect(page.locator("#menu")).to_be_hidden()


def test_the_bar_leads_to_another_issue(page: Page, folder: Path, server: ReaderServer) -> None:
    paths = [make_cbz(folder / f"x #{number:02}.cbz", {"1.png": png(), "2.png": png(), "3.png": png()}) for number in range(1, 31)]
    server.progress.save(str(paths[15]), 2, 3, False)
    open_comic(page, paths[14])
    page.get_by_role("button", name="Zeszyty", exact=True).click()
    row = page.get_by_role("dialog", name="Zeszyty · 30").get_by_role("listitem")
    expect(row).to_have_count(30)
    expect(row.nth(14).locator("button")).to_be_focused()  # the open one, in sight
    expect(row.nth(14)).to_be_in_viewport()
    expect(row.nth(14)).to_contain_text("Czytasz")
    expect(row.nth(15)).to_contain_text("2/3")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    expect(page.locator("#title")).to_have_text("x #16")
    expect(page.get_by_role("dialog")).to_have_count(0)

    page.keyboard.press("End")
    page.keyboard.press("ArrowRight")
    last = page.locator("#end .issues li")
    expect(last.nth(15)).to_be_in_viewport()
    last.nth(13).locator("button").click()
    expect(page.locator("#title")).to_have_text("x #14")


def test_a_lone_comic_has_no_row_of_issues(page: Page, folder: Path) -> None:
    open_comic(page, make_cbz(folder / "a.cbz", {"1.png": png()}))
    expect(page.locator("#issues-switch")).to_be_hidden()


def test_a_page_is_seen_whole_also_after_its_panels(page: Page, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("inkshift.web.find_panels", lambda data: [(0.1, 0.05, 0.4, 0.3), (0.6, 0.05, 0.9, 0.3)])
    open_comic(page, make_cbz(folder / "a.cbz", {f"{number}.png": png((1000, 1500)) for number in (1, 2)}))
    choose_view(page, "Panel po panelu")
    wait_until(page, lambda: page.evaluate("panels.get(1)?.length === 2 && panels.get(2)?.length === 2"))

    def see(number: int, lit: int) -> None:
        expect(page.locator("#position")).to_have_text(f"{number} / 2")
        wait_until(page, lambda: page.evaluate("[...document.querySelectorAll('.current .light')].filter((light) => light.style.opacity !== '0').length") == lit)

    page.get_by_role("button", name="Widok", exact=True).click()
    page.get_by_role("switch", name="Całość na końcu").click()
    page.keyboard.press("Escape")
    for lit in (0, 1, 1, 0):  # whole, both panels, whole
        see(1, lit)
        page.keyboard.press("ArrowRight")
    see(2, 0)
    page.keyboard.press("ArrowLeft")
    see(1, 0)  # back to the end of the page
    page.set_viewport_size({"width": 900, "height": 700})
    page.wait_for_timeout(200)
    see(1, 0)
    page.keyboard.press("ArrowLeft")
    see(1, 1)
    page.reload()
    page.get_by_role("button", name="Widok", exact=True).click()
    expect(page.get_by_role("switch", name="Całość na końcu")).to_be_checked()


def test_new_comics_have_their_shelf(page: Page, folder: Path, server: ReaderServer, monkeypatch: pytest.MonkeyPatch) -> None:
    now, day = time.time(), 86400
    ages = {"x/x #1": 90, "x/x #2": 5, "y/y #1": 89.5, "y/y #2": 2, "y/y #3": 2, "y/y #4": 40}
    for name in ages:
        (folder / name).parent.mkdir(exist_ok=True)
        make_cbz(folder / f"{name}.cbz", {"1.png": png(), "2.png": png(), "3.png": png()})
    monkeypatch.setattr("inkshift.web.added", lambda comic: now - ages[f"{comic.subfolder}/{comic.title}"] * day)
    page.goto("/")
    shelf = page.locator("#new")
    expect(shelf.locator("h2")).to_have_text("Ostatnio dodane · 3")
    expect(shelf.locator(".name")).to_have_text(["y #2", "y #3", "x #2"])
    page.get_by_role("button", name="Do przetłumaczenia").click()
    expect(shelf).to_be_hidden()
    page.get_by_role("button", name="Do przetłumaczenia").click()

    page.locator("#shelf .tile").nth(1).locator("a").click()
    expect(shelf).to_be_hidden()
    expect(page.locator("#comics .new:visible")).to_have_count(2)
    page.keyboard.press("Escape")
    server.progress.save(str(folder / "y" / "y #2.cbz"), 2, 3, False)
    page.reload()
    expect(shelf.locator(".name")).to_have_text(["y #3", "x #2"])  # a begun one is no longer new


def test_the_issues_of_a_series_as_a_list_from_the_last(page: Page, folder: Path) -> None:
    for name in ("x/x #1", "x/x #2", "x/x #3", "y/y #1"):
        (folder / name).parent.mkdir(exist_ok=True)
        make_cbz(folder / f"{name}.cbz", {"1.png": png()})
    page.goto("/")
    page.locator("#shelf .tile", has_text="x").locator("a").click()
    tiles = page.locator("#comics .tile:visible")
    large = tiles.first.locator(".cover").bounding_box()
    page.get_by_role("button", name="Lista", exact=True).click()
    page.get_by_role("button", name="Od najnowszych").click()
    small = tiles.first.locator(".cover").bounding_box()
    assert large and small and small["width"] < large["width"] / 2
    expect(tiles.locator(".name")).to_have_text(["x #3", "x #2", "x #1"])
    expect(tiles.first.get_by_role("button", name="Przetłumacz: x #3")).to_be_visible()
    page.reload()
    expect(tiles.locator(".name")).to_have_text(["x #3", "x #2", "x #1"])
    expect(page.get_by_role("button", name="Lista", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#comics .next:visible")).to_have_text("Zacznij: #1")  # the order of reading stays
