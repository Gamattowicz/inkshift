import argparse
import errno
import sys
from collections.abc import Sequence
from pathlib import Path
from socket import AF_INET, SOCK_DGRAM, socket

from inkshift.bubbles import ModelError
from inkshift.cbz import CbzError
from inkshift.comic import KINDS, AlreadyPolish, translate_comic
from inkshift.library import Folders, LibraryError, access_code
from inkshift.translate import TranslatorError
from inkshift.web import PORT, ReaderServer


def _show_page(number: int, total: int) -> None:
    header = f"Strona {number}/{total}"
    print(header, flush=True)
    if not sys.stdout.isatty():
        print(header, file=sys.stderr, flush=True)


def _translate(path: Path, check_language: bool) -> int:
    result, report = translate_comic(path, _show_page, check_language=check_language)
    print(f"\nGotowe: {result}\nLiczba dymków: {report.total}")
    for kind, title in KINDS.items():
        findings = report.of_kind(kind)
        print(f"{title}: {len(findings)}")
        for finding in findings:
            print(f"  - {finding}")
    return 1 if report.of_kind("damaged") else 0


def _network_address() -> str:
    """Return the address of this computer in the local network."""
    with socket(AF_INET, SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))  # an address for examples; choosing the way there sends nothing
        except OSError:
            return "adres-tego-komputera"
        return str(probe.getsockname()[0])


def _run_reader(arguments: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="inkshift gui", description="Uruchamia czytnik komiksów w przeglądarce.")
    parser.add_argument("folder", type=Path, nargs="?", help="folder z komiksami, dopisywany do biblioteki")
    parser.add_argument("--wifi", action="store_true", help="wpuszcza też telefon z tej samej sieci, po podaniu kodu")
    options = parser.parse_args(arguments)
    folder: Path | None = options.folder
    folders = Folders()
    if folder is not None:
        try:
            folders.add(folder)
        except LibraryError as error:
            print(error, file=sys.stderr)
            return 2
    code = access_code() if options.wifi else None
    try:
        server = ReaderServer(folders, PORT, code)
    except OSError as error:
        reason = "port jest zajęty, może czytnik już działa" if error.errno == errno.EADDRINUSE else error.strerror
        print(f"Nie można uruchomić czytnika na porcie {PORT}: {reason}", file=sys.stderr)
        return 2
    with server:
        print(f"Czytnik działa: http://127.0.0.1:{PORT}")
        if code:
            print(f"Na telefonie w tej samej sieci: http://{_network_address()}:{PORT}/?kod={code}")
        print("Ctrl+C kończy pracę.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            if server.job and server.job.active:
                # Ending during the save would leave a hidden folder with the unfinished file; pages are kept in memory until then.
                step = (
                    "przygotowanie modeli" if server.job.state == "preparing"
                    else "zapisywanie polskiego pliku" if server.job.saving
                    else "bieżącą stronę tłumaczenia"
                )
                print(f"\nKończę {step}. Ctrl+C jeszcze raz kończy od razu.", flush=True)
                server.job.stop()
                try:
                    server.job.wait()
                except KeyboardInterrupt:
                    pass
    return 0


def main() -> int:
    if sys.argv[1:2] == ["gui"]:
        return _run_reader(sys.argv[2:])
    parser = argparse.ArgumentParser(
        prog="inkshift",
        description="Tłumaczy dymki angielskiego komiksu (CBZ, CBR albo CB7) i zapisuje obok polską wersję w CBZ.",
        epilog="Biblioteka komiksów w przeglądarce: inkshift gui [folder]",
    )
    parser.add_argument("plik", type=Path, help="ścieżka do komiksu w formacie CBZ, CBR albo CB7")
    parser.add_argument("--mimo-to", action="store_true", help="tłumaczy także komiks rozpoznany jako polski")
    arguments = parser.parse_args()
    try:
        return _translate(arguments.plik, not arguments.mimo_to)
    except AlreadyPolish as error:
        print(f"{error} Jeśli to pomyłka, dodaj --mimo-to.", file=sys.stderr)
        return 2
    except (CbzError, ModelError, TranslatorError) as error:
        print(error, file=sys.stderr)
        return 2
