import argparse
import sys
from pathlib import Path

from inkshift.bubbles import BubbleReader, ModelError
from inkshift.cbz import CbzError, iter_pages


def _read_comic(path: Path) -> int:
    reader: BubbleReader | None = None
    total = 0
    uncertain: list[str] = []
    unread: list[str] = []
    damaged: list[str] = []

    for page in iter_pages(path):
        header = f"Strona {page.number}/{page.total}"
        print(header, flush=True)
        if not sys.stdout.isatty():
            print(header, file=sys.stderr, flush=True)
        if page.image is None:
            print("  [strona uszkodzona, pominięta]")
            damaged.append(f"strona {page.number} ({page.name})")
            continue

        reader = reader or BubbleReader()
        for number, bubble in enumerate(reader.read(page.image), start=1):
            total += 1
            place = f"strona {page.number}, dymek {number}"
            if not bubble.text:
                unread.append(place)
                print(f"  {number}. [nieodczytany]")
            elif bubble.uncertain:
                uncertain.append(place)
                print(f"  {number}. (?) {bubble.text}")
            else:
                print(f"  {number}. {bubble.text}")

    print(f"\nPodsumowanie\nLiczba dymków: {total}")
    for title, places in (
        ("Niepewne", uncertain),
        ("Nieodczytane", unread),
        ("Uszkodzone strony", damaged),
    ):
        print(f"{title}: {len(places)}")
        for place in places:
            print(f"  - {place}")
    return 1 if damaged else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="inkshift", description="Wypisuje angielski tekst z dymków komiksu, strona po stronie."
    )
    parser.add_argument("plik", type=Path, help="ścieżka do komiksu w formacie CBZ")
    path: Path = parser.parse_args().plik
    try:
        return _read_comic(path)
    except (CbzError, ModelError) as error:
        print(error, file=sys.stderr)
        return 2
