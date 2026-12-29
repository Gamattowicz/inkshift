# Biblioteka komiksów (S-08) Implementation Plan

## Overview

Lista komiksów staje się biblioteką. Foldery z komiksami ustawia się w czytniku, w osobnej sekcji „Foldery”, a każdy folder jest na liście osobną grupą. Lista pokazuje okładki w siatce, postęp czytania, liczbę uwag z raportu i pasek „Czytasz teraz”, a pole szukania filtruje ją po tytule i nazwie folderu. Postęp czytania przenosi się z cookie do pliku na serwerze.

## Current State Analysis

- `inkshift gui [folder]` przyjmuje jeden folder, domyślnie bieżący (`src/inkshift/__init__.py:34`). `ReaderServer` trzyma jeden `self.folder` (`src/inkshift/web.py`).
- Identyfikator komiksu to ścieżka względem tego folderu (`web.py:57`). Służy tylko do wyszukania na liście (`_Handler._comic`), nigdy do otwarcia pliku.
- Lista grupuje komiksy po podfolderach (`src/inkshift/reader.html:439-467`). Każde `/api/comics` i każde `/api/comic` przegląda cały folder od nowa (`rglob`).
- Ostatnia strona i widok są w jednym cookie z limitem ok. 3,5 KB, czyli ok. 30 komiksów; najstarsze wypadają (`reader.html:134-152`). Cookie, a nie `localStorage`, bo port bywa inny przy każdym uruchomieniu (`context/archive/2026-12-28-web-reader/change.md:16`).
- `page` w czytniku to pierwsza strona widocznego widoku (`reader.html:213-233`, `:300`).
- Liczbę uwag daje `find_report`, które otwiera archiwum PL i parsuje cały raport (`web.py:77`).
- Jedyna pamięć podręczna na dysku to detektor w `$XDG_CACHE_HOME/inkshift/`, zapisywany do pliku tymczasowego w tym samym folderze (`src/inkshift/bubbles.py:57-64`).
- Testy nie mają `conftest.py`; fixture `server` tworzy `ReaderServer(folder, 0)` (`tests/test_web.py:28`).

## Desired End State

`inkshift gui` otwiera bibliotekę z zapisanych folderów. W sekcji „Foldery” można dodać folder, przeglądając dysk od katalogu domowego, albo usunąć go z listy; pliki zostają na miejscu. `inkshift gui <folder>` dopisuje folder do listy. Lista to siatka okładek pogrupowana po folderach i podfolderach; przy każdym komiksie jest postęp („str. 12 z 30” albo „Przeczytany”), znaczek „3 uwagi” z linkiem do raportu i przycisk tłumaczenia. Na górze pasek „Czytasz teraz” z ostatnio otwartymi, nieprzeczytanymi do końca. Szukanie „zolw” znajduje „Żółw”. Postęp przetrwa restart serwera, zmianę portu i inną przeglądarkę.

### Key Discoveries:

- Ostatnia strona w widoku dwóch stron może być drugą w parze, więc to przeglądarka zgłasza, że koniec jest widoczny; serwer sam tego nie wyliczy z `page`.
- Bez przekierowania katalogów XDG testy zapisywałyby w prawdziwym `~/.config` i `~/.local/share` użytkownika.
- Dyski Windows pod `/mnt/c` w WSL są bardzo wolne przy przeglądaniu folderów, a każde `/api/comic` skanuje dziś wszystko.
- Pillow już koduje WebP (`cbz.encode_page`), więc okładki nie potrzebują nowych zależności.

## What We're NOT Doing

- Usuwania plików lub folderów z dysku; „Usuń z listy” tylko zapomina folder.
- Obserwowania folderów w tle; lista odświeża się przy wejściu na nią.
- Czyszczenia starych okładek z pamięci podręcznej.
- Przenoszenia pozycji z cookie; postęp startuje od zera.
- Ręcznego oznaczania „przeczytany”, przełącznika sortowania, szukania w treści dymków i raportach.
- Synchronizacji postępu między komputerami.
- Miniatur stron, suwaka, powiększania (S-09), CBR i PDF (odłożone).
- Nowych zależności i budowania frontendu.

## Implementation Approach

Najpierw serwer i czytnik uczą się wielu folderów, bo zmiana identyfikatora dotyka wszystkiego innego. Potem postęp czytania, który od razu używa nowych identyfikatorów. Na końcu wygląd listy: okładki i siatka, potem znaczek uwag i szukanie. Nowa logika trafia do `library.py`; `web.py` zostaje warstwą HTTP.

## Critical Implementation Details

- **Testy i katalog domowy:** `tests/conftest.py` z autouse fixture ustawia `XDG_CONFIG_HOME`, `XDG_DATA_HOME` i `XDG_CACHE_HOME` na `tmp_path`, zanim powstanie pierwszy zapis. Inaczej `pytest` nadpisze listę folderów i postęp użytkownika.
- **Identyfikator to pełna ścieżka:** komiks ma identyfikator równy rozwiązanej, bezwzględnej ścieżce pliku oryginału (albo wersji PL, gdy oryginału nie ma). Nadal jest tylko kluczem do wyszukania na liście; adres z żądania nigdy nie otwiera pliku.
- **Zapisy z wielu wątków:** serwer obsługuje każde żądanie w osobnym wątku, a postęp zapisuje się przy każdej zmianie strony. Pliki `folders.json` i `progress.json` zapisuje się pod blokadą, przez plik tymczasowy w tym samym folderze i `os.replace`, żeby przerwany zapis nie zostawił uszkodzonego pliku.
- **Przeglądanie dysku:** `GET /api/dirs` pokazuje nazwy folderów z całego dysku. Nie zmienia stanu, a obca strona nie odczyta odpowiedzi (sprawdzanie `Host`, brak nagłówków CORS). Podaje tylko nazwy niewidocznych podfolderów, bez plików.
- **Okładki i trwające tłumaczenie:** siatka może poprosić o kilkadziesiąt okładek naraz, a dekodowanie strony 4-6 MB mocno obciąża procesor. Naraz generują się najwyżej 2 okładki; reszta czeka.

## Phase 1: Wiele folderów

### Overview

Foldery są zapisane i ustawiane w czytniku, a lista grupuje komiksy po folderach. Reszta czytnika działa jak dotąd.

### Changes Required:

#### 1. Biblioteka

**File**: `src/inkshift/library.py` (nowy)

**Intent**: Trzymać listę folderów i znajdować w nich komiksy.

**Contract**:
- Katalogi: `$XDG_CONFIG_HOME`, `$XDG_DATA_HOME`, `$XDG_CACHE_HOME` (domyślnie `~/.config`, `~/.local/share`, `~/.cache`) z podfolderem `inkshift`.
- `Folders`: lista bezwzględnych ścieżek w `folders.json`. `add(path)` rozwiązuje ścieżkę i wymaga istniejącego folderu; folder już zapisany niczego nie zmienia; folder w zapisanym albo zawierający zapisany daje `LibraryError` z komunikatem, który to folder. `remove(path)` tylko zapomina. Zły lub uszkodzony plik to pusta lista, nie wyjątek.
- `list_comics` przenosi się z `web.py` i przyjmuje wiele folderów. `Comic` dostaje `folder` (folder z listy) i `subfolder` (ścieżka względna katalogu); `id` to pełna ścieżka. Parowanie wersji PL, ukryte foldery i kolejność bez zmian. Niedostępny folder (np. odłączony dysk) nie przerywa listy.
- `list_dirs(path) -> (path, parent, names)`: niewidoczne podfoldery w naturalnej kolejności; brak dostępu to `LibraryError`.

#### 2. Serwer

**File**: `src/inkshift/web.py`

**Intent**: Podawać listę pogrupowaną po folderach i pozwolić ją zmieniać.

**Contract**:
- `ReaderServer(folders: Folders, port)`.
- `GET /api/comics`: `{"folders": [{"path", "name", "available", "comics": [{"path", "title", "versions", "subfolder"}]}]}` w kolejności dodania folderów.
- `GET /api/comic` odświeża tylko katalog otwieranego komiksu, nie wszystkie foldery.
- `GET /api/dirs?path=…` (domyślnie katalog domowy): `{"path", "parent", "dirs"}`; zła ścieżka to 404 z komunikatem.
- `POST /api/folders` z `{"add": …}` albo `{"remove": …}`: 200 z nową listą; `LibraryError` to 400 z komunikatem. Reguły POST (JSON, 64 KB, `Host`) jak dla innych adresów.
- Zadanie i raport działają z nowymi identyfikatorami bez innych zmian.

#### 3. Komenda

**File**: `src/inkshift/__init__.py`

**Intent**: Zachować `inkshift gui <folder>` jako szybki sposób dodania folderu.

**Contract**: Podany folder trafia do zapisanej listy; brak folderu i folder zagnieżdżony kończą się komunikatem i kodem 2. Bez argumentu czytnik pokazuje zapisane foldery. Ctrl+C bez zmian.

#### 4. Czytnik

**File**: `src/inkshift/reader.html`

**Intent**: Ustawiać foldery bez terminala i widzieć je jako grupy.

**Contract**:
- Przycisk „Foldery” nad listą otwiera sekcję: zapisane foldery z „Usuń z listy” (potwierdzenie mówi, że pliki zostają) i „Dodaj folder”.
- „Dodaj folder” pokazuje bieżący katalog, „W górę”, klikalne podfoldery, „Wybierz ten folder” i pole do wklejenia ścieżki. Błąd z serwera jest pokazany przy sekcji.
- Lista: nagłówek folderu (nazwa, pełna ścieżka w podpowiedzi), pod nim podfoldery jak dziś. Niedostępny folder ma komunikat zamiast komiksów. Pusta biblioteka zaprasza do dodania folderu.
- Klawiatura obsługuje sekcję w całości; Esc ją zamyka.

#### 5. Testy

**File**: `tests/conftest.py` (nowy), `tests/test_library.py` (nowy), `tests/test_web.py`, `tests/test_cli.py`

**Intent**: Sprawdzić foldery bez dotykania katalogu domowego.

**Contract**:
- `conftest.py` przekierowuje katalogi XDG do `tmp_path`.
- Dodanie, ponowne dodanie, zagnieżdżenie w obie strony, usunięcie, uszkodzony `folders.json`, lista przetrwa nowy obiekt `Folders`.
- Ten sam `a.cbz` w dwóch folderach daje dwa komiksy; niedostępny folder nie przerywa listy.
- `/api/folders`: dodanie, usunięcie, 400 z komunikatem, 415 dla formularza i nic się nie zmienia. `/api/dirs` pomija ukryte foldery.
- `gui <folder>` dopisuje folder; brak folderu to kod 2.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Po `uv run pytest` w `~/.config/inkshift` nie ma nowych plików

#### Manual Verification:

- Dodanie dwóch folderów z sekcji „Foldery” (w tym jednego z `/mnt/c`) pokazuje je jako osobne grupy; usunięcie z listy zostawia pliki
- Tłumaczenie i raport działają dla komiksu z drugiego folderu

**Implementation Note**: Po testach automatycznych zatrzymaj się i poczekaj na potwierdzenie użytkownika.

---

## Phase 2: Postęp czytania

### Overview

Postęp zapisuje się na serwerze; lista pokazuje go przy każdym komiksie i w pasku „Czytasz teraz”.

### Changes Required:

#### 1. Zapis postępu

**File**: `src/inkshift/library.py`

**Intent**: Pamiętać, gdzie skończył się każdy komiks, bez limitu.

**Contract**: `Progress` w `progress.json` (katalog danych): dla identyfikatora `page`, `pages`, `finished` i czas ostatniego otwarcia. `finished` raz ustawione zostaje. Zły plik to pusty postęp.

#### 2. Serwer

**File**: `src/inkshift/web.py`

**Intent**: Przyjmować postęp i podawać go liście i czytnikowi.

**Contract**:
- `POST /api/progress` z `{"path", "page", "pages", "finished"}`: komiks z listy, liczby w zakresie stron, inaczej 404 albo 400.
- `/api/comics` podaje przy komiksie `progress` albo `null`; `/api/comic` podaje zapisaną stronę.

#### 3. Czytnik

**File**: `src/inkshift/reader.html`

**Intent**: Wracać do lektury z listy.

**Contract**:
- Zmiana strony wysyła postęp; `finished` jest prawdą, gdy widoczna jest ostatnia strona. Czytnik otwiera się na zapisanej stronie. W cookie zostaje tylko widok.
- Lista: „str. 12 z 30” albo „Przeczytany”.
- „Czytasz teraz”: do 6 ostatnio otwartych, nieprzeczytanych do końca komiksów, które nadal są na liście; bez nich pasek znika.

#### 4. Testy

**File**: `tests/test_library.py`, `tests/test_web.py`

**Contract**: Postęp przetrwa nowy serwer; `finished` zostaje po powrocie na początek; nieznany komiks 404, złe liczby 400, formularz 415; lista i `/api/comic` podają zapisany postęp.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Po przeczytaniu kilku stron, restarcie serwera i otwarciu w innej przeglądarce komiks otwiera się na tej samej stronie
- Dojście do końca w widoku dwóch stron oznacza komiks jako przeczytany, a „Czytasz teraz” pokazuje właściwe komiksy

**Implementation Note**: Po testach automatycznych zatrzymaj się i poczekaj na potwierdzenie użytkownika.

---

## Phase 3: Okładki i siatka

### Overview

Lista jest siatką kafelków z okładkami.

### Changes Required:

#### 1. Okładki

**File**: `src/inkshift/library.py`

**Intent**: Szybko podawać małą okładkę każdego komiksu.

**Contract**: `cover(comic) -> bytes | None`: pierwsza strona oryginału (albo wersji PL), zmniejszona do 320 px szerokości, WebP, w `covers/` w katalogu pamięci podręcznej. Klucz to identyfikator, data modyfikacji i rozmiar pliku, więc zmieniony plik dostaje nową okładkę. Najwyżej 2 generują się naraz. Uszkodzona pierwsza strona daje `None`.

#### 2. Serwer

**File**: `src/inkshift/web.py`

**Contract**: `GET /cover?path=…`: `image/webp`; brak okładki to 404.

#### 3. Czytnik

**File**: `src/inkshift/reader.html`

**Intent**: Lista jak półka z komiksami.

**Contract**:
- Kafelek: okładka (wczytywana przy przewinięciu, z miejscem zarezerwowanym na proporcje 2:3; bez okładki tytuł na tle), tytuł, wersje, postęp, przycisk tłumaczenia. Stan zadania tłumaczenia jest w kafelku tłumaczonego komiksu.
- „Czytasz teraz” też w kafelkach. Klawiatura: okładka z tytułem to jeden link, przycisk osobno.
- Wąskie okno zmniejsza liczbę kolumn.

#### 4. Testy

**File**: `tests/test_library.py`, `tests/test_web.py`

**Contract**: Okładka ma najwyżej 320 px szerokości; drugie żądanie nie otwiera archiwum; zmiana pliku daje nową okładkę; uszkodzona pierwsza strona to 404.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Lista z folderem kilkudziesięciu komiksów wyświetla okładki płynnie, także podczas tłumaczenia
- Siatka jest czytelna w szerokim i wąskim oknie, a tłumaczenie z kafelka działa jak z listy

**Implementation Note**: Przed oddaniem sprawdź interfejs w Chrome na sztucznych komiksach. Stron prawdziwego komiksu nie otwieraj ani nie rób im zrzutów. Po testach zatrzymaj się i poczekaj na potwierdzenie użytkownika.

---

## Phase 4: Znaczek uwag, szukanie i dokumentacja

### Overview

Przy komiksie jest liczba uwag z raportu, a lista ma pole szukania.

### Changes Required:

#### 1. Liczba uwag

**File**: `src/inkshift/library.py`, `src/inkshift/web.py`

**Intent**: Pokazać, które tłumaczenia warto sprawdzić, bez otwierania każdego archiwum przy każdym wejściu na listę.

**Contract**: Liczba wszystkich pozycji raportu najnowszej wersji PL, w pamięci serwera z kluczem plik PL, data i rozmiar. `/api/comics` podaje `findings` albo `null` (brak raportu).

#### 2. Czytnik

**File**: `src/inkshift/reader.html`

**Contract**:
- Znaczek „1 uwaga”, „3 uwagi”, „5 uwag”; brak przy 0 i bez raportu. Kliknięcie otwiera czytnik z raportem (`#…&raport`).
- Pole szukania nad listą: na bieżąco, bez rozróżniania wielkości liter i polskich znaków (także „ł”); pasuje tytuł, nazwa folderu i podfolderu. Puste grupy i pusty pasek „Czytasz teraz” znikają; brak wyników ma komunikat. Esc czyści pole.

#### 3. Dokumentacja

**File**: `README.md`, `AGENTS.md`

**Contract**: README: foldery w czytniku i w `inkshift gui <folder>`, postęp na serwerze, okładki, szukanie; miejsca plików w katalogu użytkownika. AGENTS.md: `library.py`, pliki XDG i to, że testy przekierowują katalogi XDG.

#### 4. Testy

**File**: `tests/test_library.py`, `tests/test_web.py`

**Contract**: Lista podaje liczbę uwag; komiks bez raportu ma `null`; drugie wejście na listę nie parsuje raportu ponownie.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Znaczek zgadza się z raportem w czytniku i prowadzi do niego
- Szukanie „zolw” i nazwy folderu daje oczekiwane wyniki
- Obsługa biblioteki jest dla użytkownika wygodna

**Implementation Note**: Po testach automatycznych zatrzymaj się i poczekaj na potwierdzenie użytkownika.

---

## Testing Strategy

### Unit Tests:

- Foldery: dodanie, zagnieżdżenie, usunięcie, uszkodzony plik.
- Postęp: zapis, odczyt, `finished`, uszkodzony plik.
- Okładki: rozmiar, pamięć podręczna, uszkodzona strona.
- Liczba uwag: wartość i pamięć podręczna.

### Integration Tests:

- Serwer z dwoma folderami: lista, otwarcie, tłumaczenie z podmienionymi modelami, raport.
- Nowe adresy POST: JSON, 415, 413, 400.

### Manual Testing Steps:

1. `uv run inkshift gui` przy pustej liście, dodaj dwa foldery z sekcji „Foldery”.
2. Przeczytaj kilka stron dwóch komiksów, jeden do końca; zrestartuj serwer i sprawdź listę.
3. Przetłumacz komiks z drugiego folderu i sprawdź znaczek oraz raport.
4. Wyszukaj tytuł bez polskich znaków i nazwę folderu.

## Performance Considerations

Pierwsze wejście na listę czyta raporty wszystkich wersji PL; kolejne korzystają z pamięci serwera. Okładki powstają przy pierwszym wyświetleniu (ok. 20 KB każda) i zostają na dysku. Foldery na `/mnt/c` przegląda się wolno, dlatego `/api/comic` odświeża tylko katalog komiksu.

## Migration Notes

- Pozycje z cookie nie są przenoszone; postęp startuje od zera. Widok w cookie zostaje.
- Stare linki `#<ścieżka względna>` przestają działać i pokazują komunikat o nieznanym komiksie.
- Pierwsze `inkshift gui` bez argumentu pokazuje pustą bibliotekę; `inkshift gui <folder>` działa jak dotąd i zapamiętuje folder.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-08)
- Wymagania: `context/foundation/prd.md` (FR-007, rozstrzygnięcie 2026-12-28)
- Poprzednie etapy: `context/archive/2026-12-28-web-reader/plan.md`, `context/archive/2026-12-28-web-translate/plan.md`
- Kod: `src/inkshift/web.py` (`list_comics`, `ReaderServer`, `_Handler._comic`), `src/inkshift/reader.html` (`load`, `save`, `drawList`), `src/inkshift/bubbles.py:57` (wzór pamięci podręcznej)

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Wiele folderów

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — 0ba1e71
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 0ba1e71
- [x] 1.3 Po `uv run pytest` w `~/.config/inkshift` nie ma nowych plików — 0ba1e71

#### Manual

- [x] 1.4 Dodanie dwóch folderów z sekcji „Foldery” (w tym jednego z `/mnt/c`) pokazuje je jako osobne grupy; usunięcie z listy zostawia pliki — 0ba1e71
- [x] 1.5 Tłumaczenie i raport działają dla komiksu z drugiego folderu — 0ba1e71

### Phase 2: Postęp czytania

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — 381c91b
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 381c91b

#### Manual

- [x] 2.3 Po przeczytaniu kilku stron, restarcie serwera i otwarciu w innej przeglądarce komiks otwiera się na tej samej stronie — 381c91b
- [x] 2.4 Dojście do końca w widoku dwóch stron oznacza komiks jako przeczytany, a „Czytasz teraz” pokazuje właściwe komiksy — 381c91b

### Phase 3: Okładki i siatka

#### Automated

- [x] 3.1 Wszystkie testy przechodzą: `uv run pytest` — 4935928
- [x] 3.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 4935928

#### Manual

- [x] 3.3 Lista z folderem kilkudziesięciu komiksów wyświetla okładki płynnie, także podczas tłumaczenia — 4935928
- [x] 3.4 Siatka jest czytelna w szerokim i wąskim oknie, a tłumaczenie z kafelka działa jak z listy — 4935928

### Phase 4: Znaczek uwag, szukanie i dokumentacja

#### Automated

- [x] 4.1 Wszystkie testy przechodzą: `uv run pytest` — b7274ef
- [x] 4.2 Sprawdzanie typów przechodzi: `uv run mypy src` — b7274ef

#### Manual

- [x] 4.3 Znaczek zgadza się z raportem w czytniku i prowadzi do niego — b7274ef
- [x] 4.4 Szukanie „zolw” i nazwy folderu daje oczekiwane wyniki — b7274ef
- [x] 4.5 Obsługa biblioteki jest dla użytkownika wygodna — b7274ef
