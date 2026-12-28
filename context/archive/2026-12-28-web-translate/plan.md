# Tłumaczenie z przeglądarki (S-07) Implementation Plan

## Overview

Na liście komiksów pojawia się przycisk „Przetłumacz”. Serwer tłumaczy jeden komiks w tle, a przeglądarka pokazuje postęp i pozwala przerwać. Raport jest zapisany w pliku `-PL.cbz`; kliknięcie pozycji otwiera stronę i zaznacza dymek ramką. Komenda `inkshift <plik>.cbz` działa jak dotąd.

## Current State Analysis

- `_translate_comic` (`src/inkshift/__init__.py`) robi wszystko naraz: tłumaczy, wypisuje postęp, zbiera raport jako gotowe napisy i drukuje go. Serwer nie może jej użyć.
- Raport istnieje tylko jako tekst w terminalu. Położenie dymków (`Bubble.box`) jest znane w trakcie pracy, a potem ginie.
- `save_comic` (`src/inkshift/cbz.py`) kopiuje wpisy spoza stron bez zmian i nie umie dodać własnego.
- `ReaderServer` (`src/inkshift/web.py`) obsługuje tylko GET, każde żądanie w osobnym wątku.
- Zeszyt z prób (30 stron) tłumaczy się 6 min 11 s. Pierwsze ładowanie modelu trwa do ok. 2 minut.

## Desired End State

W czytniku można wybrać komiks z angielską wersją i nacisnąć „Przetłumacz”. Lista pokazuje „Strona 12 z 30” i przycisk „Przerwij”, a w tym czasie można czytać inne komiksy. Zamknięcie karty nie przerywa pracy. Po zakończeniu na liście jest link do raportu. W czytniku raport otwiera się obok stron, a kliknięcie „strona 7, dymek 3” pokazuje tę stronę z ramką wokół dymku. Raport działa też później i dla komiksów przetłumaczonych z terminala.

### Key Discoveries:

- `_is_page` rozpoznaje strony po rozszerzeniu obrazu, więc plik JSON w archiwum nie zmienia liczby ani kolejności stron.
- `web.py` nie może importować z `__init__.py`, bo `__init__.py` importuje `web.py`. Wspólna część musi trafić do osobnego modułu.
- Testy komendy podmieniają `inkshift.BubbleReader` i `inkshift.Translator`; po przeniesieniu zmieni się tylko miejsce podmiany.
- Nieudane zapytanie do Ollamy w trakcie pracy nie kończy jej: dymki trafiają do raportu jako nieprzetłumaczone. Kończy ją tylko sprawdzenie na starcie.
- Sprawdzanie nagłówka `Host` nie chroni przed POST: obca strona może wysłać zwykły formularz prosto na `127.0.0.1`.

## What We're NOT Doing

- Kolejki i tłumaczenia wielu komiksów naraz (PRD §Non-Goals).
- Edycji tłumaczeń i ponownego tłumaczenia pojedynczej strony lub dymku.
- Usuwania starych plików `-PL`.
- Raportu dla plików przetłumaczonych przed tą zmianą.
- Wznawiania przerwanej pracy; po przerwaniu zaczyna się od początku.
- Szacowania pozostałego czasu, powiadomień systemowych.
- Zmian w odczycie, tłumaczeniu i wpisywaniu tekstu.
- Nowych zależności.

## Implementation Approach

Najpierw logika tłumaczenia trafia do osobnego modułu, który zwraca raport jako dane, a komenda tylko go drukuje. Potem serwer dostaje jedno zadanie w tle i adresy do jego obsługi. Na końcu powstaje interfejs. Przeglądarka pyta o postęp co sekundę; stałe połączenie nic by tu nie dało, bo strona zajmuje kilkanaście sekund.

## Critical Implementation Details

- **Żądania zmieniające stan:** POST wymaga `Content-Type: application/json`. Przeglądarka przed takim żądaniem z obcej strony pyta serwer o zgodę, a serwer jej nie daje. Sprawdzanie `Host` zostaje.
- **Raport z pliku to obce dane:** komiks z internetu może mieć własny `inkshift-report.json`. Raport o złej budowie jest traktowany jak brak raportu, a teksty trafiają na stronę przez `textContent`.
- **Ctrl+C w trakcie tłumaczenia:** serwer prosi zadanie o przerwanie i czeka na koniec bieżącej strony, żeby nie zostawić ukrytego folderu tymczasowego (do ok. 150 MB). Drugie Ctrl+C kończy od razu.
- **Zadanie nie może utknąć:** każdy wyjątek, także nieprzewidziany, kończy je stanem błędu. Inaczej do restartu nie dałoby się zacząć następnego.

## Phase 1: Wspólne tłumaczenie i raport w pliku

### Overview

Tłumaczenie jest osobnym modułem, a każdy nowy `-PL.cbz` zawiera raport. Wynik komendy w terminalu się nie zmienia.

### Changes Required:

#### 1. Moduł tłumaczenia komiksu

**File**: `src/inkshift/comic.py` (nowy)

**Intent**: Dać komendzie i serwerowi jedną funkcję, która tłumaczy komiks i zwraca raport jako dane.

**Contract**:
- `translate_comic(path: Path, on_page: Callable[[int, int], None]) -> tuple[Path, Report]`. Kolejność kontroli i błędy jak w dzisiejszym `_translate_comic`. `on_page(numer, liczba)` jest wywoływane przed każdą stroną, a wyjątek z niego przerywa pracę bez zapisu pliku.
- `Finding`: rodzaj, numer strony, numer dymku i jego położenie (brak przy uszkodzonej lub powtórzonej stronie), szczegół (tekst dymku, „angielski -> polski” albo nazwa pliku).
- `Report`: liczba dymków i lista `Finding`. Rodzaje i ich polskie tytuły są w jednym miejscu, w dzisiejszej kolejności.
- `Report` zapisuje się do JSON i z niego wraca; zła budowa daje brak raportu, nie wyjątek.

#### 2. Raport w archiwum

**File**: `src/inkshift/cbz.py`

**Intent**: Zachować raport razem z komiksem.

**Contract**: `save_comic` przyjmuje treść raportu i dopisuje wpis `inkshift-report.json`. Wpis o tej nazwie w oryginale nie jest kopiowany. `read_report(path: Path) -> bytes | None` zwraca treść albo `None`. Strony, ich kolejność i pozostałe wpisy są jak dotąd.

#### 3. Komenda

**File**: `src/inkshift/__init__.py`

**Intent**: Zostawić w komendzie tylko argumenty, wypisywanie i kody wyjścia.

**Contract**: Napisy, ich kolejność, stdout i stderr oraz kody 0, 1 i 2 bez zmian.

#### 4. Testy

**File**: `tests/test_comic.py` (nowy), `tests/test_cbz.py`, `tests/test_cli.py`

**Intent**: Udowodnić, że komenda działa tak samo, a raport wraca z pliku.

**Contract**:
- W `test_cli.py` zmienia się tylko miejsce podmiany modeli; asercje zostają.
- Raport odczytany z zapisanego pliku równa się zwróconemu, razem z położeniem dymków.
- Wyjątek z `on_page` nie zostawia żadnego pliku.
- Uszkodzony raport, raport o złej budowie i brak raportu dają `None`.
- Raport z oryginału nie przechodzi do wyniku.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Brak pliku nadal kończy się kodem 2: `uv run inkshift nie-ma.cbz`

#### Manual Verification:

- `uv run inkshift <komiks>.cbz` na komiksie z prób pokazuje postęp i raport jak dotąd, a nowy plik otwiera się w czytniku

**Implementation Note**: Po testach automatycznych zatrzymaj się i poczekaj na potwierdzenie użytkownika.

---

## Phase 2: Zadanie na serwerze

### Overview

Serwer tłumaczy jeden komiks w tle i podaje stan oraz raport.

### Changes Required:

#### 1. Zadanie

**File**: `src/inkshift/web.py`

**Intent**: Prowadzić jedno tłumaczenie niezależnie od otwartych kart.

**Contract**:
- Stany: `preparing` (modele się ładują), `running` ze stroną i liczbą stron, `done`, `stopped`, `failed` z komunikatem. Stan ostatniego zadania zostaje do następnego lub do końca serwera.
- Równoczesne próby startu uruchamiają najwyżej jedno zadanie.
- Przerwanie działa przed następną stroną i przed zapisem pliku.
- `CbzError`, `ModelError` i `TranslatorError` dają swój komunikat. Inny wyjątek daje ogólny komunikat, a ślad trafia do terminala.

#### 2. Adresy

**File**: `src/inkshift/web.py`

**Intent**: Udostępnić zadanie i raport przeglądarce.

**Contract**:
- `POST /api/translate` z `{"path": …}`: 202; 409, gdy trwa inne zadanie; 404 dla nieznanego komiksu i dla komiksu bez oryginału.
- `POST /api/stop`: 202, także gdy nic nie trwa.
- `GET /api/job`: stan, ścieżka i tytuł komiksu, strona i liczba stron, komunikat błędu, a po zakończeniu liczba pozycji raportu. Bez zadania: stan `idle`.
- `GET /api/report?path=…`: grupy z tytułem i pozycjami dla najnowszej wersji PL, bez pustych grup. Brak raportu to 404.
- `/api/comic` podaje dodatkowo, czy komiks ma raport.
- POST bez `application/json` to 415, treść większa niż 64 KB to 413, zły JSON to 400, zły `Host` to 403.

#### 3. Zamykanie

**File**: `src/inkshift/__init__.py`

**Intent**: Nie zostawiać śmieci po Ctrl+C.

**Contract**: Pierwsze Ctrl+C przerywa zadanie, wypisuje, że serwer czeka na koniec bieżącej strony, i kończy kodem 0. Drugie kończy od razu. Bez zadania działa jak dotąd.

#### 4. Testy

**File**: `tests/test_web.py`, `tests/test_cli.py`

**Intent**: Sprawdzić przebieg zadania z podmienionymi modelami, bez Ollamy.

**Contract**:
- Tłumaczenie od startu do `done`: nowy plik, oryginał bez zmian, raport pod `/api/report`.
- Drugi start w trakcie to 409. Dziesięć równoczesnych startów daje jedno zadanie.
- Przerwanie nie zostawia pliku ani folderu, a potem można zacząć następne zadanie.
- Brak Ollamy i nieprzewidziany wyjątek dają `failed` i nie blokują następnego startu.
- POST z typem formularza to 415 i nic się nie uruchamia.
- W trakcie zadania strony innych komiksów są podawane.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

**Implementation Note**: Ta faza nie ma ręcznych kroków; przepływ sprawdza użytkownik w fazie 3.

---

## Phase 3: Interfejs

### Overview

Przycisk, postęp i przerwanie na liście oraz raport z ramką wokół dymku w czytniku.

### Changes Required:

#### 1. Lista

**File**: `src/inkshift/reader.html`

**Intent**: Uruchamiać tłumaczenie i widzieć jego stan bez terminala.

**Contract**:
- **Przycisk:** „Przetłumacz” przy komiksie, który ma tylko angielską wersję; „Przetłumacz ponownie” przy komiksie z obiema. To drugie prosi o potwierdzenie i mówi, że powstanie kolejny plik, a stary zostanie.
- **W trakcie:** przy tłumaczonym komiksie „Przygotowuję modele…”, potem „Strona 12 z 30” z paskiem postępu i „Przerwij”, a po jego naciśnięciu „Kończę bieżącą stronę…”. Pozostałe przyciski „Przetłumacz” są nieaktywne i podają powód.
- **Koniec:** lista się odświeża. „Gotowe” z linkiem do raportu i liczbą pozycji, „Przerwane” albo komunikat błędu z serwera.
- Stan wraca po odświeżeniu strony i w nowej karcie. Odpytywanie co sekundę działa tylko podczas zadania.
- Przycisk nie otwiera komiksu, a klawiatura obsługuje oba osobno.

#### 2. Raport w czytniku

**File**: `src/inkshift/reader.html`

**Intent**: Przejrzeć zgłoszone dymki i porównać je z oryginałem.

**Contract**:
- **Panel:** przycisk „Raport” na pasku, gdy komiks ma raport. Panel stoi obok stron, a strony dopasowują się do reszty okna. Pozycje są w grupach jak w terminalu, z liczbą w tytule grupy. Pusty raport ma komunikat, że wszystko się udało.
- **Kliknięcie pozycji:** otwiera widok ze stroną po polsku i rysuje ramkę wokół dymku. W „Szerokość okna” przewija do niego. Pozycja jest zaznaczona na liście.
- **Ramka:** jest widoczna w obu wersjach językowych, nie zasłania tekstu i znika po zmianie strony lub zamknięciu panelu. Położenie jest w procentach strony, więc zmiana rozmiaru okna jej nie przesuwa.
- Link do raportu z listy otwiera czytnik z panelem.
- Spacja, strzałki, kółko i pełny ekran działają jak dotąd; kółko nad panelem przewija panel, a nie strony.

#### 3. Dokumentacja

**File**: `README.md`, `AGENTS.md`

**Intent**: Opisać tłumaczenie z przeglądarki i nowy moduł.

**Contract**: README: tłumaczenie z przeglądarki (wymaga Ollamy), przerwanie, raport w pliku. Znika zdanie, że czytnik niczego nie zmienia i nie potrzebuje Ollamy; zostaje, że do samego czytania jej nie trzeba. AGENTS.md: `comic.py`, zadanie w `web.py` i reguła POST z JSON.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Komiks z prób tłumaczy się z przeglądarki do końca w mniej niż 15 minut, z widocznym postępem, a w tym czasie można czytać inny
- Po odświeżeniu strony w trakcie postęp nadal jest widoczny
- „Przerwij” kończy pracę po bieżącej stronie i nie zostawia pliku
- Kliknięcie co najmniej 5 pozycji raportu, w tym na rozkładówce, zaznacza właściwy dymek
- Obsługa jest dla użytkownika wygodna

**Implementation Note**: Przed oddaniem sprawdź interfejs w Chrome na sztucznym komiksie i podmienionych modelach. Stron prawdziwego komiksu nie otwieraj ani nie rób im zrzutów.

---

## Testing Strategy

### Unit Tests:

- Raport: zapis, odczyt, zła budowa.
- `translate_comic`: raport zgodny z dzisiejszym, przerwanie bez zapisu.

### Integration Tests:

- Serwer z podmienionymi modelami: start, postęp, koniec, przerwanie, błąd, kolizja, POST z obcej strony.

### Manual Testing Steps:

1. Przetłumacz komiks z terminala i porównaj raport z poprzednim.
2. Uruchom `uv run inkshift gui .`, naciśnij „Przetłumacz ponownie”, odśwież stronę i przerwij.
3. Uruchom jeszcze raz i poczekaj do końca, czytając w tym czasie `strona-probna`.
4. Otwórz raport i kliknij kilka pozycji w różnych grupach i widokach.
5. Zatrzymaj Ollamę, naciśnij „Przetłumacz” i sprawdź komunikat.

## Performance Considerations

Modele ładują się przy każdym zadaniu od nowa, jak w komendzie. Odczyt dymków mocno obciąża procesor, więc zmiana stron w czytniku może być w tym czasie wolniejsza. Każdy wynik zajmuje ok. 150 MB, a raport najwyżej kilkadziesiąt KB.

## Migration Notes

Pliki `-PL.cbz` sprzed zmiany nie mają raportu; czytnik po prostu nie pokazuje przy nich przycisku „Raport”.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-07)
- Wymagania: `context/foundation/prd.md` (FR-009)
- Poprzedni etap: `context/archive/2026-12-28-web-reader/plan.md`
- Kod: `src/inkshift/__init__.py` (`_translate_comic`, `_run_reader`), `src/inkshift/cbz.py` (`save_comic`, `_write_entries`), `src/inkshift/web.py` (`ReaderServer`)

## Addendum (impl review 2026-12-28)

Różnice między planem a wykonaniem, uzupełnione po przeglądzie (`reviews/impl-review.md`):

- `translate_comic` ma trzeci parametr `on_save`, wywoływany przed zapisem; tak działa przerwanie przed zapisem pliku.
- `GET /api/job` podaje też `stopping` (przerwanie zlecone) i `saving` (trwa zapis; przerwanie nie jest już oferowane, „Przerwij” znika).
- `POST /api/stop` wymaga `{"path": …}` i przerywa tylko zadanie tego komiksu; bez `path` to 400. Nadal 202, gdy nic nie trwa.
- Raport większy niż 5 MB jest traktowany jak brak raportu.
- Napis w trakcie przerywania to „Przerywam po bieżącej stronie…” (w czasie przygotowania: „Przerywam po przygotowaniu modeli…”).
- `tests/test_cli.py`: jedna asercja pomija wpis raportu przy porównaniu zawartości archiwum, bo nowy plik go zawiera.
- Nieaktywne „Przetłumacz” ma `aria-disabled` zamiast `disabled`, żeby powód w `title` był osiągalny z klawiatury.

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Wspólne tłumaczenie i raport w pliku

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — 835b6f5
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 835b6f5
- [x] 1.3 Brak pliku nadal kończy się kodem 2: `uv run inkshift nie-ma.cbz` — 835b6f5

#### Manual

- [x] 1.4 `uv run inkshift <komiks>.cbz` na komiksie z prób pokazuje postęp i raport jak dotąd, a nowy plik otwiera się w czytniku — 835b6f5

### Phase 2: Zadanie na serwerze

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — 90778a3
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 90778a3

### Phase 3: Interfejs

#### Automated

- [x] 3.1 Wszystkie testy przechodzą: `uv run pytest` — 5b42903
- [x] 3.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 5b42903

#### Manual

- [x] 3.3 Komiks z prób tłumaczy się z przeglądarki do końca w mniej niż 15 minut, z widocznym postępem, a w tym czasie można czytać inny — 5b42903
- [x] 3.4 Po odświeżeniu strony w trakcie postęp nadal jest widoczny — 5b42903
- [x] 3.5 „Przerwij” kończy pracę po bieżącej stronie i nie zostawia pliku — 5b42903
- [x] 3.6 Kliknięcie co najmniej 5 pozycji raportu, w tym na rozkładówce, zaznacza właściwy dymek — 5b42903
- [x] 3.7 Obsługa jest dla użytkownika wygodna — 5b42903
