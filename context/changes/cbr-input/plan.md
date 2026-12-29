# Komiksy CBR i CB7 (S-03) Implementation Plan

## Overview

Komiksy w archiwach RAR (CBR) i 7z (CB7) otwierają się w czytniku i tłumaczą tak samo jak CBZ. Format jest rozpoznawany po zawartości pliku, nie po rozszerzeniu. Archiwum rozpakowuje 7-Zip (linuksowy albo ten z Windows przez WSL) raz, do nieskompresowanego ZIP-a w pamięci; reszta kodu działa na nim bez zmian. Wynik to zawsze `<tytuł>-PL.cbz`.

## Current State Analysis

- `_open_pages` (`src/inkshift/cbz.py:71`) odrzuca `.cbr` i `.pdf` po rozszerzeniu, a resztę otwiera jako `ZipFile`. Dla nie-ZIP-a rozpoznaje format po pierwszych bajtach (`FORMATS`, `cbz.py:37`) i rzuca `ArchiveError` z `format`.
- `save_comic` (`cbz.py:221`) otwiera źródło jako `ZipFile` (`cbz.py:232`) i kopiuje jego wpisy przez `_write_entries`.
- `iter_pages`, `page_sizes`, `read_page` przechodzą przez `_open_pages`; `read_report` (`cbz.py:143`) otwiera `ZipFile` sam i przy błędzie zwraca `None`.
- Lista pokazuje tylko `.cbz` (`_visible_cbz`, `src/inkshift/library.py:150`). Okładka idzie przez `read_page(path, 1)` (`library.py:233`).
- Kafelek pliku nie do otwarcia buduje tekst w przeglądarce: „To plik CBR, nie CBZ. Czytnik jeszcze go nie otwiera.” (`src/inkshift/reader.html:584`) z odpowiedzi `/cover` (`src/inkshift/web.py:290`).
- CLI opisuje wejście jako CBZ (`src/inkshift/__init__.py:76`, `:79`); `AGENTS.md:3` i `README.md:37` mówią, że CBR nie działa.
- Kolekcja użytkownika (`/mnt/d/Comics`, sprawdzone 2026-12-29 po nagłówkach): 364 `.cbr` (329 RAR4, 35 ZIP) i 570 `.cbz` (497 ZIP, 62 RAR4, 2 RAR5, 9 7z). Wszystkie RAR4 są nie-solid, bez szyfrowania, prawie wszystkie wpisy skompresowane, więc potrzebny jest program do rozpakowania.
- W WSL nie ma `unrar`, `7z`, `bsdtar` ani `libarchive`. Jest `/mnt/c/Program Files/7-Zip/7z.exe` (7-Zip 26.00).

## Desired End State

Na liście są wszystkie `.cbz` i `.cbr` z folderów biblioteki. RAR i 7z (także z „cudzym” rozszerzeniem) mają okładki, otwierają się w czytniku i dają się przetłumaczyć z listy i poleceniem `inkshift <plik>`; wynik to `<tytuł>-PL.cbz` obok oryginału, który zostaje nietknięty. Pierwsze otwarcie takiego komiksu trwa ok. 1 s, kolejne strony są natychmiastowe. Bez 7-Zip kafelek, czytnik i CLI mówią, czego brakuje i skąd to wziąć. PDF nadal ma komunikat na okładce.

### Key Discoveries:

- 7z.exe przez interop WSL startuje w 80-150 ms; `7z t` całego komiksu: RAR4 0,15 s, RAR5 0,33 s, 7z 0,45 s; rozpakowanie 32 MB do folderu WSL (`wslpath -w` daje ścieżkę `\\wsl.localhost\...`) 0,8 s, polskie znaki w nazwach zostają.
- 7-Zip nie tworzy archiwów RAR, więc test z prawdziwym programem może zbudować tylko 7z; RAR sprawdza atrapa.
- Archiwa 7z w kolekcji są solid (LZMA2), więc wyjęcie jednej strony oznacza rozpakowanie wszystkich przed nią; stąd rozpakowanie całości raz.
- `page_sizes` czyta nagłówek każdej strony, więc wyjmowanie stron pojedynczo (osobne wywołanie 7-Zip na stronę) dawałoby 4-11 s przy otwarciu komiksu.

## What We're NOT Doing

- PDF (S-05) i inne rozszerzenia (`.cb7`, `.cbt`, `.pdf`) na liście; w kolekcji ich nie ma.
- Archiwów zaszyfrowanych i wieloczęściowych (w kolekcji ich nie ma); dostają komunikat, nie obsługę.
- Pamięci podręcznej rozpakowanych komiksów na dysku i jej sprzątania.
- Przepakowywania ani zmieniania plików użytkownika; konwersji CBR do CBZ poza tłumaczeniem.
- Bibliotek Pythona do RAR/7z (`rarfile`, `py7zr`) i nowych zależności w `pyproject.toml`.
- Rozróżniania `x.cbr` i `x.cbz` o tej samej nazwie w jednym folderze (w kolekcji nie występuje); oba pokażą się jako osobne komiksy z tą samą polską wersją.

## Implementation Approach

Jedno miejsce decyduje, czym jest plik: dla ZIP-a (po zawartości) zwraca jego ścieżkę, dla RAR i 7z nieskompresowany ZIP w pamięci, zrobiony z rozpakowania przez 7-Zip do folderu tymczasowego. `_open_pages` i `save_comic` otwierają `ZipFile` na tym, co dostaną, więc czytanie stron, rozmiary, okładki, tłumaczenie i zapis działają bez dalszych zmian. Najpierw czytanie i zapis (faza 1), potem lista, komunikaty i dokumentacja (faza 2).

## Critical Implementation Details

- **7-Zip nie może czekać na klawiaturę:** wywołanie dostaje `stdin` z `/dev/null`, `-y` i sztuczne hasło (`-p` z dowolną wartością), żeby zaszyfrowane archiwum dało błąd zamiast pytania o hasło, oraz limit czasu. Windowsowy `7z.exe` dostaje ścieżki przez `wslpath -w`; linuksowy `7z`/`7zz` zwykłe.
- **Równoległe żądania:** otwarcie komiksu w czytniku wysyła naraz kilka żądań stron; ten sam plik rozpakowuje się raz (blokada na plik), a pozostałe żądania czekają na wynik.
- **Okładki nie wypierają czytanego komiksu:** generowanie okładek kilkuset CBR nie może zajmować dwóch miejsc w pamięci, bo czytany komiks rozpakowywałby się przy każdej stronie od nowa. Okładka rozpakowuje archiwum bez zapisywania go w pamięci podręcznej.

## Phase 1: Czytanie RAR i 7z

### Overview

Komiksy RAR i 7z otwierają się, mają okładki i tłumaczą się, także te z rozszerzeniem `.cbz` i ze ścieżki w CLI.

### Changes Required:

#### 1. Rozpoznanie i rozpakowanie

**File**: `src/inkshift/cbz.py`

**Intent**: Otwierać archiwum po zawartości: ZIP bezpośrednio, RAR i 7z przez 7-Zip do ZIP-a w pamięci, z pamięcią dwóch ostatnich komiksów.

**Contract**:
- Format po pierwszych bajtach: `PK` to ZIP, `Rar!` to RAR (CBR), `7z\xbc\xaf` to 7z (CB7), `%PDF` to PDF (nadal `ArchiveError` z `format="PDF"`); reszta to dotychczasowy błąd „To nie jest poprawny plik CBZ”. Rozszerzenie przestaje mieć znaczenie, także `.cbr` i `.pdf` w `_open_pages`.
- Szukanie 7-Zip: `7z`, `7zz` w `PATH`, potem `7z.exe` w `C:\Program Files\7-Zip\` i `C:\Program Files (x86)\7-Zip\` (przez `/mnt/c/...`); wynik raz na proces.
- Brak 7-Zip to `ArchiveError` z `format` i komunikatem, który mówi, czego brakuje i jak to zainstalować (7-Zip w Windows albo `sudo apt install 7zip 7zip-rar`). Uszkodzone, zaszyfrowane albo przekraczające limit czasu archiwum to `ArchiveError` z komunikatem dla użytkownika.
- Rozpakowany komiks: ZIP bez kompresji w pamięci, z wpisami o ścieżkach względnych jak w archiwum; klucz pamięci podręcznej to ścieżka, data modyfikacji i rozmiar pliku; najwyżej 2 komiksy, najdawniej użyty wypada. Folder tymczasowy znika po spakowaniu.
- `_open_pages` i `save_comic` otwierają `ZipFile` na wyniku tego rozpoznania; `save_comic` dla RAR/7z kopiuje strony z ZIP-a w pamięci, a wynik nadal nazywa się `<tytuł>-PL.cbz` (`x.cbr` daje `x-PL.cbz`).
- Możliwość pominięcia pamięci podręcznej dla pojedynczego odczytu (dla okładek, zob. Critical Implementation Details).

#### 2. Okładki

**File**: `src/inkshift/library.py`

**Intent**: Okładka RAR/7z powstaje bez wypierania komiksu czytanego w czytniku.

**Contract**: `cover()` czyta pierwszą stronę z pominięciem pamięci podręcznej rozpakowanych komiksów. `ArchiveError` (np. brak 7-Zip) nadal przechodzi do serwera.

#### 3. Komenda

**File**: `src/inkshift/__init__.py`

**Intent**: Opis polecenia mówi o CBZ i CBR.

**Contract**: Tekst `description` i pomoc argumentu `plik` wymieniają CBZ, CBR i CB7; działanie bez zmian.

#### 4. Testy

**File**: `tests/test_cbz.py`, `tests/test_library.py`, `tests/test_web.py`, `tests/test_cli.py`

**Intent**: Sprawdzić RAR i 7z bez prawdziwego 7-Zip, a z nim tylko wtedy, gdy jest.

**Contract**:
- Atrapa 7-Zip (podmieniona funkcja wywołująca program) „rozpakowuje” do folderu zawartość ZIP-a zapisanego jako fikstura z nagłówkiem RAR albo 7z; testy nie potrzebują sieci, Ollamy, modeli ani 7-Zip.
- RAR z rozszerzeniem `.cbz` i `.cbr` oraz 7z: kolejność stron, `page_sizes`, `read_page`, okładka, tłumaczenie z `translate_comic` daje `<tytuł>-PL.cbz` będący ZIP-em z kompletem stron; oryginał bez zmian.
- Ten sam komiks czytany kilka razy rozpakowuje się raz; trzeci komiks wypiera najdawniej użyty; zmiana pliku rozpakowuje go od nowa; okładka nie zajmuje miejsca w pamięci podręcznej.
- Brak 7-Zip, uszkodzone archiwum i błąd programu dają `ArchiveError` z komunikatem; PDF nadal `format="PDF"`.
- Jeden test z prawdziwym 7-Zip: buduje archiwum 7z z dwóch stron, czyta je i zapisuje polską wersję; pominięty, gdy 7-Zip nie ma.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Test z prawdziwym 7-Zip jest uruchomiony, nie pominięty, na komputerze użytkownika: `uv run pytest -rs` nie zgłasza go jako skipped

#### Manual Verification:

- W czytniku otwierają się Dark Avengers 03-05 (RAR z rozszerzeniem `.cbz`), komiks RAR5 i komiks 7z z kolekcji; mają okładki, a przewracanie stron jest płynne po pierwszym otwarciu
- `uv run inkshift <angielski plik>.cbr` tworzy obok `<tytuł>-PL.cbz`, który otwiera się w czytniku, a oryginał jest nietknięty

**Implementation Note**: Po testach automatycznych zatrzymaj się i poczekaj na potwierdzenie użytkownika. Stron prawdziwego komiksu nie otwieraj ani nie rób im zrzutów.

---

## Phase 2: CBR na liście i dokumentacja

### Overview

Lista pokazuje też pliki `.cbr`, a brak 7-Zip jest wyjaśniony w kafelku. Dokumentacja opisuje nowe formaty.

### Changes Required:

#### 1. Lista

**File**: `src/inkshift/library.py`

**Intent**: Pokazać 364 komiksy `.cbr`, które dziś są niewidoczne.

**Contract**: `_visible_cbz` (i jej nazwa) obejmuje `.cbz` i `.cbr` bez względu na wielkość liter. Parowanie z wersją PL bez zmian: `x.cbr` paruje się z `x-PL.cbz`; wydanie z „Polish” w nazwie jest polskie także jako `.cbr`.

#### 2. Komunikat w kafelku

**File**: `src/inkshift/web.py`, `src/inkshift/reader.html`

**Intent**: Kafelek mówi prawdę: „brak 7-Zip” zamiast „jeszcze nie działa” dla RAR i 7z, a „jeszcze nie działa” tylko dla PDF.

**Contract**: Odpowiedź 404 `/cover` dla `ArchiveError` niesie krótki tekst do kafelka (obok pełnego komunikatu), ustalany na serwerze; kafelek pokazuje go zamiast składać tekst z `format`. Tekst dla braku 7-Zip mówi, czego brakuje, w jednym zdaniu; pełny komunikat z instrukcją jest w podpowiedzi i w czytniku po kliknięciu.

#### 3. Dokumentacja

**File**: `README.md`, `AGENTS.md`

**Contract**: README: wejście CBZ, CBR i CB7 rozpoznawane po zawartości, potrzebny 7-Zip (Windows albo `sudo apt install 7zip 7zip-rar`), pierwsze otwarcie RAR/7z trwa chwilę; PDF jeszcze nie działa. AGENTS.md: zdanie o wejściu (`:3`) i zasada, że testy RAR/7z używają atrapy 7-Zip, a test z prawdziwym programem jest pomijany bez niego.

#### 4. Testy

**File**: `tests/test_library.py`, `tests/test_web.py`

**Contract**: `.cbr` jest na liście i paruje się z `-PL.cbz`; `/cover` dla RAR bez 7-Zip daje 404 z krótkim tekstem o 7-Zip; PDF daje krótki tekst „jeszcze nie działa”.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Lista pokazuje komiksy `.cbr` z kolekcji z okładkami; pierwsze wejście na folder z wieloma CBR nie blokuje otwarcia komiksu ani tłumaczenia
- Tłumaczenie komiksu `.cbr` z kafelka daje `-PL.cbz`, który pojawia się w tym samym kafelku jako polska wersja

**Implementation Note**: Przed oddaniem sprawdź interfejs w Chrome na sztucznych komiksach. Stron prawdziwego komiksu nie otwieraj ani nie rób im zrzutów. Po testach zatrzymaj się i poczekaj na potwierdzenie użytkownika.

---

## Testing Strategy

### Unit Tests:

- Rozpoznanie formatu po zawartości dla każdego rodzaju i rozszerzenia.
- Pamięć podręczna: jedno rozpakowanie, wypieranie, zmiana pliku, pominięcie dla okładek, równoległe odczyty.
- Błędy: brak 7-Zip, kod błędu programu, limit czasu, PDF.

### Integration Tests:

- Tłumaczenie RAR i 7z (atrapa 7-Zip, atrapy modeli z `test_cli.py`) do `-PL.cbz`.
- Serwer: lista z `.cbr`, okładka, strona, komunikat bez 7-Zip.
- Prawdziwy 7-Zip na zbudowanym archiwum 7z, gdy jest.

### Manual Testing Steps:

1. Otwórz w czytniku Dark Avengers 03 i komiks 7z z „District X”; przewróć kilka stron.
2. Wejdź na folder z wieloma `.cbr` i od razu otwórz inny komiks; sprawdź, że nie czeka na okładki.
3. Przetłumacz angielski `.cbr` z kafelka i poleceniem w terminalu.

## Performance Considerations

Pierwsze otwarcie RAR/7z kosztuje ok. 1 s (rozpakowanie do folderu w WSL i spakowanie do pamięci), potem strony są czytane z pamięci. Dwa komiksy w pamięci to do ok. 120 MB. Okładki kilkuset CBR przy pierwszym wejściu na listę powstają po ok. 1 s każda, najwyżej 2 naraz (semafor z S-08); kolejne wejścia biorą je z `~/.cache/inkshift/covers/`.

## Migration Notes

- Okładki RAR/7z, dziś zastąpione komunikatem, powstaną przy pierwszym wyświetleniu; stare okładki nie wymagają zmian.
- Nie ma nowych plików użytkownika ani zależności w `pyproject.toml`.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-03)
- Wymagania: `context/foundation/prd.md` (FR-001)
- Poprzedni etap: `context/archive/2026-12-28-library/plan.md` (okładki, komunikat na okładce)
- Kod: `src/inkshift/cbz.py` (`_open_pages`, `save_comic`, `FORMATS`, `ArchiveError`), `src/inkshift/library.py` (`_visible_cbz`, `cover`), `src/inkshift/web.py` (`/cover`), `src/inkshift/reader.html` (`unreadable`)

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Czytanie RAR i 7z

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — 79e3235
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 79e3235
- [x] 1.3 Test z prawdziwym 7-Zip jest uruchomiony, nie pominięty, na komputerze użytkownika: `uv run pytest -rs` nie zgłasza go jako skipped — 79e3235

#### Manual

- [x] 1.4 W czytniku otwierają się Dark Avengers 03-05 (RAR z rozszerzeniem `.cbz`), komiks RAR5 i komiks 7z z kolekcji; mają okładki, a przewracanie stron jest płynne po pierwszym otwarciu — 79e3235
- [x] 1.5 `uv run inkshift <angielski plik>.cbr` tworzy obok `<tytuł>-PL.cbz`, który otwiera się w czytniku, a oryginał jest nietknięty — 79e3235

### Phase 2: CBR na liście i dokumentacja

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — f81d841
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — f81d841

#### Manual

- [x] 2.3 Lista pokazuje komiksy `.cbr` z kolekcji z okładkami; pierwsze wejście na folder z wieloma CBR nie blokuje otwarcia komiksu ani tłumaczenia — f81d841
- [x] 2.4 Tłumaczenie komiksu `.cbr` z kafelka daje `-PL.cbz`, który pojawia się w tym samym kafelku jako polska wersja — f81d841
