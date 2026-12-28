import argparse
import errno
import sys
from collections import defaultdict
from collections.abc import Sequence
from itertools import chain
from pathlib import Path

from inkshift.bubbles import BubbleReader, ModelError
from inkshift.cbz import CbzError, check_writable, encode_page, iter_pages, save_comic
from inkshift.paint import paint_page
from inkshift.translate import Translator, TranslatorError
from inkshift.web import PORT, ReaderServer


def _translate_comic(path: Path) -> int:
    pages = iter_pages(path)
    first = next(pages)  # a wrong path is reported before anything else
    check_writable(path)
    translator = Translator()
    reader = BubbleReader()

    edited: dict[str, tuple[str, bytes]] = {}
    total = 0
    unread: list[str] = []
    untranslated: list[str] = []
    uncertain: list[str] = []
    small: list[str] = []
    touching: list[str] = []
    damaged: list[str] = []
    numbers_by_name: defaultdict[str, list[int]] = defaultdict(list)

    for page in chain([first], pages):
        numbers_by_name[page.name].append(page.number)
        header = f"Strona {page.number}/{page.total}"
        print(header, flush=True)
        if not sys.stdout.isatty():
            print(header, file=sys.stderr, flush=True)
        if page.image is None:
            damaged.append(f"strona {page.number} ({page.name})")
            continue

        bubbles = reader.read(page.image)
        total += len(bubbles)
        translations = iter(translator.translate([bubble.text for bubble in bubbles if bubble.text]))
        # Unread bubbles keep their place, so the numbers in the report match the page.
        texts = [(bubble, next(translations) if bubble.text else "") for bubble in bubbles]
        painted, too_small, too_close = paint_page(page.image, texts)
        if any(polish for _, polish in texts):
            edited[page.name] = encode_page(painted)

        for number, (bubble, polish) in enumerate(texts, start=1):
            place = f"strona {page.number}, dymek {number}"
            if not bubble.text:
                unread.append(place)
            elif not polish:
                untranslated.append(f"{place}: {bubble.text}")
            elif bubble.uncertain:
                uncertain.append(f"{place}: {bubble.text} -> {polish}")
            if bubble in too_small:
                small.append(place)
            if bubble in too_close:
                touching.append(place)

    if len(damaged) == first.total:
        raise CbzError(f"Żadnej strony nie dało się odczytać: {path}")
    # Pages sharing one name in the archive cannot be told apart when saving, so they are copied as they were.
    repeated: list[str] = []
    for name, numbers in numbers_by_name.items():
        if len(numbers) > 1:
            edited.pop(name, None)
            repeated += [f"strona {number} ({name})" for number in numbers]
    result = save_comic(path, edited)

    print(f"\nGotowe: {result}\nLiczba dymków: {total}")
    for title, places in (
        ("Nieodczytane, zostały po angielsku", unread),
        ("Nieprzetłumaczone, zostały po angielsku (często to same nazwy)", untranslated),
        ("Niepewny odczyt, przetłumaczone, ale warto sprawdzić", uncertain),
        ("Bardzo mały tekst", small),
        ("Tekst dotyka konturu", touching),
        ("Uszkodzone strony", damaged),
        ("Powtórzona nazwa w archiwum, zostały po angielsku", repeated),
    ):
        print(f"{title}: {len(places)}")
        for place in places:
            print(f"  - {place}")
    return 1 if damaged else 0


def _run_reader(arguments: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="inkshift gui", description="Uruchamia czytnik komiksów w przeglądarce.")
    parser.add_argument("folder", type=Path, nargs="?", default=Path(), help="folder z komiksami (domyślnie bieżący)")
    folder: Path = parser.parse_args(arguments).folder
    if not folder.is_dir():
        print(f"Nie znaleziono folderu: {folder}", file=sys.stderr)
        return 2
    try:
        server = ReaderServer(folder, PORT)
    except OSError as error:
        reason = "port jest zajęty, może czytnik już działa" if error.errno == errno.EADDRINUSE else error.strerror
        print(f"Nie można uruchomić czytnika na porcie {PORT}: {reason}", file=sys.stderr)
        return 2
    with server:
        print(f"Czytnik działa: http://127.0.0.1:{PORT}\nCtrl+C kończy pracę.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def main() -> int:
    if sys.argv[1:2] == ["gui"]:
        return _run_reader(sys.argv[2:])
    parser = argparse.ArgumentParser(
        prog="inkshift",
        description="Tłumaczy dymki angielskiego komiksu i zapisuje obok polską wersję w CBZ.",
        epilog="Czytnik gotowych komiksów w przeglądarce: inkshift gui [folder]",
    )
    parser.add_argument("plik", type=Path, help="ścieżka do komiksu w formacie CBZ")
    path: Path = parser.parse_args().plik
    try:
        return _translate_comic(path)
    except (CbzError, ModelError, TranslatorError) as error:
        print(error, file=sys.stderr)
        return 2
