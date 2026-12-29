# Poprawki czytnika i listy z przeglądu projektu Implementation Plan

## Overview

Wdrażamy wszystkie 25 uwag z przeglądu projektu `/impeccable critique` (`.impeccable/critique/2026-12-29T15-26-30Z__src-inkshift-reader-html.md`, ocena 28/40). Kolejność wybrał użytkownik: najpierw spokojniejszy czytnik, potem nawigacja i raport, widoczne tłumaczenie, a na końcu lista. Prawie wszystko dzieje się w `src/inkshift/reader.html`. Serwer (`src/inkshift/web.py`) dostaje trzy małe pola: wersje następnego zeszytu, ostatnio czytany komiks na kartę końca i szacowany czas tłumaczenia. Każda faza ma testy Playwright w `tests/test_reader.py`, jak w S-09.

## Current State Analysis

- **Pasek czytnika** (`#bar`, `reader.html:245-265`):
  - ma 13 elementów: suwak, „Komiksy”, tytuł, ◀, pozycję, ▶, „Strony”, trzy przyciski widoku (`#modes`), „Raport”, „Pełny ekran”, „?” i przełącznik;
  - poza pełnym ekranem jest zawsze widoczny i zajmuje własny wiersz siatki `#reader` (`grid-template: auto minmax(0, 1fr) auto`, `reader.html:94`);
  - na pełnym ekranie jest `position: fixed` z `opacity: 0` i wraca tylko pod myszą albo fokusem (`reader.html:161-162`). Tę zasadę daje sam CSS, bez czasomierza.
- **Znacznik `#marker`** (tytuł i numer strony) jest tylko na pełnym ekranie, z `bottom: 3.5rem` (`reader.html:165`). Pokazany pasek zasłania go suwakiem (F18).
- **Suwak** `#slider` ma `accent-color: var(--caption)` (`reader.html:105`): jaskrawy żółty na całą szerokość (F4).
- **Przełącznik:**
  - `setLanguage()` (`reader.html:683-691`) wpisuje w jeden przycisk `#switch` nazwę bieżącej wersji („Po polsku”/„Oryginał”);
  - przy jednej wersji przycisk dostaje `disabled`, ale `#bar #switch { opacity: 1 }` (`reader.html:156`) rysuje go w pełnym kolorze (F5, F6);
  - obie wersje strony są w drzewie dostępności, niewidoczna ma tylko `opacity: 0` (`reader.html:131`).
- **Widok** zapisuje się w ciasteczku `inkshift` jako `{mode}` (`loadMode`/`save`, `reader.html:275-286`). Ciasteczko, bo edytory przekierowują serwer pod zmieniający się port.
- **Siatka stron** `#grid` (`reader.html:225`, `openGrid` `:622`):
  - to `role="dialog"` bez nagłówka, × i `aria-modal`;
  - `#grid-switch[aria-expanded]` nie ma stylu (F19).
- **Powiększenie** (`zoomAt`, `:568`) nie pokazuje poziomu. Zerkanie spacją jest opisane tylko w ściądze i w `title` przełącznika (F17).
- **Otwieranie i klawisze:**
  - `open()` (`:1089`) otwiera zapisaną stronę. Przeczytany do końca komiks otwiera się więc na ostatniej (F8).
  - `Progress.save` (`library.py:120`) zostawia `finished: true` na zawsze, także po powrocie do środka, więc samo `finished` nie mówi, że czytelnik stoi na końcu.
  - `KEYS` (`:1115`) nie ma Home/End. Esc w czytniku działa tylko na kartę końca, siatkę i ściągę (`:1136-1161`), nie zamyka raportu i nie wraca do listy (F15).
- **Raport:**
  - `openReport()` (`:452-477`) zaczyna od „Liczba dymków: 40”, nie ma nagłówka ani ×;
  - szczegóły to surowe `detail` z `comic.py:121-135`:
    - tekst dymka dla `untranslated`;
    - `"EN -> PL"` dla `uncertain`;
    - nazwa pliku dla `damaged` i `repeated`;
  - nagłówki grup łamią się nierówno, bo nigdzie nie ma `text-wrap` (F12, F25).
- **Karta końca:**
  - `showEnd()` (`:481-500`) dostaje z `/api/comic` tylko `next: {path, title}` (`web.py`, gałąź `/api/comic`). Nie wie, czy następny zeszyt ma polską wersję (F13).
  - Na ostatnim zeszycie w folderze jest tylko „Wróć do listy” (F24).
- **Tłumaczenie:**
  - Jedna ramka `#job` (`:703-707`) przenosi się do kafelka swojego komiksu (`drawJob`, `:776-777`). `filterList()` (`:884`) chowa kafelek razem z ramką (F1).
  - W czytniku `watch()` (`:781-802`) ustawia tylko tytuł karty (F2).
  - Błąd to zwykły tekst `job.error` (`:765`) bez „Spróbuj ponownie” (F10).
  - `jobStop` (`:705`) przerywa bez pytania (F16).
  - Ramka pisze „Pozycje w raporcie: N” zamiast `findingsText()` (`:775` i `:876`, F20).
  - `Job.describe()` (`web.py`) nie ma czasu, więc nie da się oszacować końca (F23).
  - `unreadable()` (`:843-850`) wstawia komunikat na okładce, ale zostawia aktywne „Przetłumacz” (F7). `drawJob()` i tak nadpisuje `ariaDisabled` wszystkich przycisków stanem zadania.
- **Lista:**
  - Każdy kafelek z wersją angielską ma pełnej szerokości „Przetłumacz” (`drawItem`, `:862-866`, F9).
  - O wersji polskiej mówi tylko para flag 26×16 px w `.meta` (`:855`, F14). Flaga brytyjska oznacza angielski (F22).
  - Postęp czytania to pasek bez liczb, z dymkiem tylko po najechaniu (`progressMark`, `:823`).
  - `.name { min-height: 2.5em }` (`:50`) zostawia dziurę nad `.meta` przy tytułach w jednej linii (F21).
  - Nie ma zwijania grup ani filtrów (`drawList`, `:892-933`, F11).
- **Testy:**
  - `tests/test_reader.py` ma 7 testów z S-09. Używa `#reader`, `#switch`, `#stage[data-lang]`, `#grid-switch`, `#slider`, `#end`, `#keys` i stubu `/api/job` przez `page.route`.
  - `tests/test_web.py` sprawdza pełny słownik `/api/comic` (z `"next": None`).

## Desired End State

- **Czytnik:**
  - Strona komiksu zajmuje cały ekran także w oknie.
  - Pasek i suwak nakładają się na dół strony. Wracają, gdy rusza się mysz, i znikają po 2 s bez ruchu, chyba że kursor jest nad paskiem albo ma on fokus klawiatury.
  - Gdy paska nie ma, w rogu jest tytuł i numer strony.
  - Widok zmienia jeden przycisk albo klawisz V.
  - Przełącznik „Po polsku │ Oryginał” pokazuje obie możliwości z wypełnioną bieżącą. Przy jednej wersji jest przygaszony napis.
  - Podczas powiększenia widać jego poziom.
  - Siatka stron ma nagłówek i ×.
- **Nawigacja:**
  - Przeczytany do końca komiks otwiera się od strony 1. Home i End skaczą na początek i koniec.
  - Esc zamyka raport albo wraca do listy.
  - Raport ma nagłówek z liczbą uwag i ×, a szczegóły są opisane po polsku.
  - Karta końca mówi, czy następny zeszyt ma polską wersję, i pozwala go przetłumaczyć. Na ostatnim zeszycie proponuje ostatnio czytany komiks.
- **Tłumaczenie:**
  - Pasek zadania stoi nad listą i szukanie go nie chowa. Pokazuje stronę, szacowany czas i „Przerwij”, które pyta o potwierdzenie.
  - Błąd jest w ramce narratora z „Spróbuj ponownie”.
  - W czytniku postęp jest w pasku, a koniec pokazuje krótki dymek z linkiem.
  - Pliki, których nie da się otworzyć, nie mają aktywnego „Przetłumacz”.
- **Lista:**
  - Okładka komiksu z wersją polską ma znacznik PL.
  - „Przetłumacz” pojawia się na okładce dopiero pod myszą albo fokusem, a na ekranach dotykowych jest zawsze widoczne.
  - Foldery i podfoldery się zwijają, a stan zostaje zapamiętany.
  - Filtry „Po polsku” i „Nieprzeczytane” działają razem z szukaniem.
  - Postęp czytania ma liczby, np. „6/12”, a wiersz pod tytułem przylega do okładki.
- **Weryfikacja:**
  - `uv run pytest` i `uv run mypy src` przechodzą, a testy czytnika nie są pominięte.
  - Ponowny `/impeccable critique` (poza planem) powinien dać wyższą ocenę.

### Key Discoveries:

- Pełny ekran ukrywa pasek samym CSS (`reader.html:161-162`). Nowe chowanie w oknie zastępuje tę regułę jedną dla obu trybów, sterowaną klasą na `#reader`.
- `finished` w postępie zostaje na zawsze (`library.py:120-124`). „Otwórz od początku” musi więc patrzeć, czy zapisana strona leży w ostatnim widoku, a nie na samo `finished`.
- `detail` znaleziska zależy od rodzaju (`comic.py:107-135`). Opis po polsku powstaje w czytniku według `kind`, a raport w CBZ i w terminalu zostaje bez zmian.
- `drawJob()` ustawia `ariaDisabled` na wszystkich przyciskach „Przetłumacz” (`reader.html:750-754`). Wyłączenie przycisku nieczytelnego pliku musi przetrwać kolejne `drawJob()`.
- Ciasteczka są ograniczone do około 4 KB, a ścieżki folderów bywają długie. Zwinięte grupy zapisujemy jako krótkie skróty nazw, nie pełne ścieżki.
- `/api/comic` buduje `next` z `self.server.comics` (`web.py`). Wersje są w `comic.versions`, więc dodanie `versions` to jedno pole.

## What We're NOT Doing

- Nie zmieniamy wyglądu świata aplikacji: kolorów, fontu, okładek, dymków ani ramek. To poprawki, nie nowy projekt.
- Nie przenosimy interfejsu na framework i nie dzielimy `reader.html` na moduły (osobny temat).
- Nie tłumaczymy wielu komiksów naraz. Przycisk „Przetłumacz” na karcie końca uruchamia jedno tłumaczenie, jak na liście (non-goal v1).
- Nie zmieniamy treści raportu w CBZ ani wyjścia w terminalu (`comic.py`, `__init__.py`).
- Nie ma ciemnego motywu raportu ani widoku „jeden kafelek na serię” (pytania z przeglądu, nie uwagi).
- Nie dodajemy Backspace jako drugiego klawisza powrotu ani pułapki fokusu w siatce. Wystarczają Esc i `aria-modal`.
- Nie robimy `/impeccable polish` ani ponownego przeglądu w ramach planu.

## Implementation Approach

Każda faza to jeden obszar z przeglądu, zamknięty testami i ręcznym sprawdzeniem. Fazy 1, 2 i 4 to prawie wyłącznie `reader.html`. Faza 2 dokłada w `web.py` propozycję na kartę końca, a faza 3 wersje następnego zeszytu i szacowany czas. Istniejące testy Playwright poprawiamy w tej samej fazie, która zmienia to, czego dotyczą (przełącznik, widoki). README („Czytanie”, „Tłumaczenie z przeglądarki”) aktualizuje każda faza w swoim zakresie.

## Critical Implementation Details

- **Chowanie paska i fokus:**
  - Pasek ma zostać, gdy jest pod kursorem albo w nim jest fokus klawiatury (`:has(:focus-visible)`). Tylko wtedy Tab do paska działa po jego schowaniu.
  - Przewracanie stron klawiaturą nie pokazuje paska. Pokazuje go tylko ruch myszy (`pointermove` na `#reader`) albo dotknięcie.
  - Istniejące `$("bar").addEventListener("click", … blur())` (`:1112`) zostaje, żeby kliknięty przycisk nie trzymał paska.
- **Zwinięte grupy w ciasteczku:**
  - osobne ciasteczko `inkshift-folds` z listą krótkich skrótów (np. 8 znaków szesnastkowych prostego hasha z `ścieżka folderu + "\0" + podfolder`);
  - wygasa po roku, jak `inkshift`;
  - przy aktywnym szukaniu albo filtrze zwinięte grupy z trafieniami są pokazane, a ich zapisany stan się nie zmienia.
- **Szacowany czas:**
  - liczy go serwer z `time.monotonic()` od pierwszej strony, czyli pomija przygotowanie modeli, które trwa inaczej niż strony;
  - wynik to `left`, sekundy albo `null`, gdy przetłumaczona jest mniej niż jedna strona.

## Phase 1: Spokojniejszy czytnik

### Overview

Strona komiksu prowadzi, a interfejs znika. Pasek chowa się w oknie i na pełnym ekranie, jest jeden przycisk widoku, suwak jest cichy, przełącznik czytelny, a siatka i powiększenie mówią, co się dzieje. Uwagi: F3, F4, F5, F6, F17, F18, F19.

### Changes Required:

#### 1. Pasek chowany w obu trybach

**File**: `src/inkshift/reader.html`

**Intent**: Pasek i suwak nie zabierają miejsca stronie. Pojawiają się po ruchu myszy, a po 2 s bezruchu znikają, w oknie i na pełnym ekranie tak samo (F3).

**Contract**:
- `#reader` nie ma już wiersza na pasek. `#bar` leży nad dołem `#stage` (`position: absolute`, tło `--ink`), a jego widoczność zależy od klasy `idle` na `#reader`.
- Reguły `:fullscreen #bar …` zastępuje jedna reguła dla obu trybów: pasek widoczny, gdy `#reader` nie ma `idle`, kursor jest nad `#bar` albo `#bar:has(:focus-visible)`.
- Pasek pojawia się na `pointermove` i `pointerdown` w `#reader`, a znika 2 s po ostatnim. Po otwarciu komiksu jest widoczny przez pierwsze 2 s.
- Przejście `opacity` jest krótkie (≤ 0,2 s) i wyłączone przy `prefers-reduced-motion`.
- Przy otwartej siatce, karcie końca albo ściądze pasek się nie chowa.

#### 2. Jeden przycisk widoku i klawisz V

**File**: `src/inkshift/reader.html`

**Intent**: Trzy przyciski widoku stają się jednym, który pokazuje bieżący widok i przełącza na następny (F3).

**Contract**:
- `#modes` zastępuje `<button id="mode">` z napisem bieżącego widoku („Dwie strony” → „Jedna strona” → „Szerokość okna” → znów „Dwie strony”) i `title="Klawisz V: następny widok"`.
- `KEYS.v` robi to samo, z pominięciem `event.repeat`.
- Ciasteczko `inkshift` i `setMode()` zostają bez zmian. Ściąga dostaje wiersz „V”.

#### 3. Cichy suwak

**File**: `src/inkshift/reader.html`

**Intent**: Suwak nie świeci na ciemnej scenie, a żółknie dopiero, gdy się go używa (F4).

**Contract**:
- `#slider` w spoczynku ma kolor neutralny (`--on-ink` z małym kryciem, cienki tor), a pod kursorem i przy `:focus-visible` kolor `--caption`.
- Podgląd miniatury `#glimpse` działa bez zmian.

#### 4. Znacznik bez kolizji z paskiem

**File**: `src/inkshift/reader.html`

**Intent**: Tytuł i numer strony w rogu są widoczne zawsze, gdy paska nie ma, i nie wchodzą pod pokazany pasek (F18).

**Contract**:
- `#marker` jest pokazany w obu trybach, gdy pasek jest schowany, i znika, gdy pasek jest widoczny. Siedzi przy dolnej krawędzi (`bottom: 0`).
- Szerokość liczona z `--ratio` i reguła `@container` zostają.

#### 5. Przełącznik „Po polsku │ Oryginał”

**File**: `src/inkshift/reader.html`, `tests/test_reader.py`

**Intent**: Widać, która wersja jest na ekranie i jaka jest druga. Wyłączony stan nie udaje przycisku (F5, F6).

**Contract**:
- `#switch` to grupa (`role="group"`, `aria-label="Wersja"`) z dwoma przyciskami: „Po polsku” w kształcie dymku i „Oryginał” w kształcie ramki narratora.
  - Bieżący jest wypełniony i ma `aria-pressed="true"`, drugi ma obrys.
  - Klik w drugi przełącza. Spacja i zerkanie działają jak dziś.
- Gdy wersja jest jedna, grupę zastępuje przygaszony napis bez ramki: „Tylko po angielsku” albo „Tylko po polsku”.
- Obraz niewidocznej wersji dostaje `aria-hidden="true"`, ustawiane w `setLanguage()` i w `drawView()`. Czytnik ekranu ogłasza jedną stronę.
- `stage.dataset.lang` zostaje. Testy z S-09, które czytały napis albo `data-lang` przycisku `#switch`, przechodzą na `aria-pressed`.

#### 6. Powiększenie i zerkanie widoczne

**File**: `src/inkshift/reader.html`

**Intent**: Podczas powiększenia widać jego poziom i sposób powrotu. Zerkanie spacją użytkownik odkrywa bez czytania ściągi (F17).

**Contract**:
- Przy `zoom.scale > 1` w prawym górnym rogu `#stage` jest mała plakietka „250% · 0 przywraca” (`aria-live="polite"`), która znika przy zwykłej wielkości.
- Po pierwszym przełączeniu wersji (klik albo krótka spacja) na 4 s pojawia się podpowiedź „Przytrzymaj spację, żeby tylko zerknąć”.
  - Pokazuje się raz. Ciasteczko `inkshift` dostaje pole `hinted: true` obok `mode`, a `loadMode`/`save` czytają i zapisują oba pola.

#### 7. Siatka stron z nagłówkiem

**File**: `src/inkshift/reader.html`

**Intent**: Siatkę widać jako osobny widok, który da się zamknąć myszą (F19).

**Contract**:
- `#grid` ma `aria-modal="true"` i nagłówek „Strony · N” z przyciskiem × (`aria-label="Zamknij siatkę"`), który wywołuje `closeGrid()`.
- `#grid-switch[aria-expanded="true"]` ma ten sam styl co `[aria-pressed="true"]`.

#### 8. Testy i README

**File**: `tests/test_reader.py`, `README.md`

**Intent**: Zachowania tej fazy są pilnowane w Chrome, a README opisuje nowy pasek.

**Contract**:
- Nowe testy:
  - Pasek: po 2 s bez ruchu myszy `#bar` ma `opacity` 0, po `page.mouse.move` znów 1, a z fokusem klawiatury w pasku zostaje. Czas skraca zegar Playwright (`page.clock`) albo odczekanie.
  - Widok: przycisk i V przechodzą „Dwie strony” → „Jedna strona” → „Szerokość okna” → „Dwie strony”, a `#stage[data-mode]` się zgadza.
  - Przełącznik: przy dwóch wersjach `aria-pressed` zmienia się po kliknięciu i spacji. Przy jednej wersji nie ma przycisków, jest tylko napis.
  - Powiększenie: po `+` plakietka pokazuje procent, po `0` znika.
  - Siatka: × ją zamyka.
- Istniejące testy z S-09 są poprawione tam, gdzie zależały od `#modes` albo napisu `#switch`.
- README, „Czytanie”: pasek chowa się sam, widok zmienia V albo przycisk, przełącznik ma dwie części.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Testy czytnika są uruchomione, nie pominięte: `uv run pytest -rs tests/test_reader.py`

#### Manual Verification:

- W oknie i na pełnym ekranie pasek znika po chwili bez ruchu myszy, wraca po ruchu, a pod kursorem albo z fokusem Tab zostaje; tytuł i numer strony w rogu nie chowają się pod paskiem
- Przycisk widoku i klawisz V przechodzą przez trzy widoki; suwak w spoczynku nie razi, żółknie pod kursorem
- Przełącznik „Po polsku │ Oryginał” jasno pokazuje bieżącą wersję; komiks tylko po angielsku pokazuje przygaszony napis zamiast przycisku
- Podczas powiększenia widać procent; podpowiedź o zerkaniu pojawia się raz i nie wraca po odświeżeniu

**Implementation Note**: After completing this phase and all automated verification passes, pause here for manual confirmation from the human that the manual testing was successful before proceeding to the next phase. Phase blocks use plain bullets — the corresponding `- [ ]` checkboxes for these items live in the `## Progress` section at the bottom of the plan.

---

## Phase 2: Nawigacja i raport

### Overview

Ponowne czytanie, wyjście z czytnika i raport działają bez szukania myszą. Karta końca nie kończy się ślepą uliczką. Uwagi: F8, F12, F15, F24, F25.

### Changes Required:

#### 1. Od początku, Home i End

**File**: `src/inkshift/reader.html`

**Intent**: Komiks przeczytany do końca otwiera się od strony 1, a Home i End skaczą na pierwszą i ostatnią stronę (F8).

**Contract**:
- W `open()`, jeśli zapisana strona leży w ostatnim widoku bieżącego trybu, `page = 1`. Inne strony otwierają się jak dziś.
  - Przez trwałe `finished` nie wolno opierać się na samym tym polu.
  - Odświeżenie na ostatniej stronie też otworzy więc od początku. Kto chce wrócić na koniec, ma End.
- `KEYS.Home` to `goTo(1)`, `KEYS.End` to `goTo(comic.pages)`.
- Ściąga dostaje wiersz „Home, End”.

#### 2. Esc zamyka raport albo wraca do listy

**File**: `src/inkshift/reader.html`

**Intent**: Z czytnika da się wyjść klawiaturą (F15).

**Contract**:
- Esc w czytniku, poza istniejącymi przypadkami (ściąga, karta końca, siatka), zamyka raport, jeśli jest otwarty, a inaczej wraca do listy (`location.hash = ""`).
- Na pełnym ekranie Esc zostaje przeglądarce, która wychodzi z pełnego ekranu.
- Wiersz Esc w ściądze opisuje to wszystko.

#### 3. Raport z nagłówkiem i opisami po polsku

**File**: `src/inkshift/reader.html`

**Intent**: Raport mówi, co zawiera i jak go zamknąć, a szczegóły nie wyglądają jak log (F12, F25).

**Contract**:
- `#report` zaczyna się nagłówkiem „Raport · 3 uwagi na 40 dymków” (bez uwag: „Raport · bez uwag, 40 dymków”) i przyciskiem × (`aria-label="Zamknij raport"`) wywołującym `closeReport()`.
  - Odmiana „dymek/dymki/dymków” jest przez `Intl.PluralRules`, jak `findingsText()`.
- Szczegół znaleziska według `kind`:
  - `uncertain`: „odczytano „EN”, przetłumaczono „PL”” (`detail` dzielony na ` -> `);
  - `untranslated`: „„tekst””;
  - `damaged` i `repeated`: „plik: nazwa”;
  - pozostałe rodzaje bez zmian.
- `h1, h2, h3` mają `text-wrap: balance`.

#### 4. Propozycja po ostatnim zeszycie

**File**: `src/inkshift/web.py`, `src/inkshift/library.py`, `src/inkshift/reader.html`

**Intent**: Na ostatnim zeszycie folderu karta końca proponuje komiks, który czytelnik zaczął i nie skończył (F24).

**Contract**:
- `Progress` dostaje publiczny odczyt wszystkich wpisów, np. `items() -> list[tuple[str, dict[str, Any]]]`.
- `/api/comic` zwraca `"elsewhere": {"path", "title"} | None`: komiks z biblioteki (`self.server.comics`) o najpóźniejszym `opened`, z `finished: false`, inny niż bieżący. Pole jest liczone tylko wtedy, gdy `next` to `None`.
- `showEnd()` przy `next === null` i `elsewhere` pokazuje „To ostatni zeszyt w tym folderze.” oraz „Czytasz też: <tytuł>” z okładką i przyciskami „Czytaj” i „Wróć do listy”. Bez `elsewhere` jest jak dziś.

#### 5. Testy i README

**File**: `tests/test_reader.py`, `tests/test_web.py`, `README.md`

**Intent**: Nowe ścieżki są pilnowane, a README je opisuje.

**Contract**:
- `test_web.py`:
  - oczekiwany słownik `/api/comic` ma `elsewhere`;
  - nowy test sprawdza, że `elsewhere` to ostatnio otwarty nieskończony inny komiks, a `None`, gdy go nie ma albo jest `next`.
- `test_reader.py`:
  - komiks zapisany na ostatnim widoku otwiera się na „1 / N”, a zapisany w środku na swojej stronie;
  - Home i End;
  - Esc zamyka raport, a drugie Esc wraca do listy;
  - raport ma nagłówek z liczbą i ×, a szczegół `uncertain` jest opisany słowami;
  - karta ostatniego zeszytu pokazuje „Czytasz też”.
- README, „Czytanie”: Home/End, Esc i karta końca z propozycją.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Komiks przeczytany do końca otwiera się od strony 1, a przerwany w środku na swojej stronie; Home i End działają
- Esc w czytniku zamyka raport, a bez raportu wraca do listy; na pełnym ekranie najpierw wychodzi z pełnego ekranu
- Raport prawdziwego komiksu ma nagłówek z liczbą uwag i ×, a szczegóły czyta się jak zdania
- Na ostatnim zeszycie folderu karta proponuje komiks z „Czytasz teraz” i otwiera go

**Implementation Note**: After completing this phase and all automated verification passes, pause here for manual confirmation from the human that the manual testing was successful before proceeding to the next phase.

---

## Phase 3: Widoczne tłumaczenie

### Overview

Trwające tłumaczenie widać zawsze, na liście i w czytniku, a jego koniec, błąd i przerwanie są jasne i bezpieczne. Uwagi: F1, F2, F7, F10, F13, F16, F20, F23.

### Changes Required:

#### 1. Szacowany czas i wersje następnego zeszytu

**File**: `src/inkshift/web.py`

**Intent**: Serwer podaje, ile zostało do końca tłumaczenia (F23) i czy następny zeszyt ma polską wersję (F13).

**Contract**:
- `Job` zapisuje `time.monotonic()` przy pierwszej stronie. `describe()` zwraca dodatkowo `"left": int | None`, szacowane sekundy do końca: średni czas strony razy liczba stron do końca. `None` przed pierwszą skończoną stroną i poza stanem `running`.
- `next` w `/api/comic` dostaje `"versions": list[str]`.

#### 2. Pasek zadania nad listą

**File**: `src/inkshift/reader.html`

**Intent**: Postęp tłumaczenia nie znika przy szukaniu i nie gubi się w długiej liście (F1, F20, F23).

**Contract**:
- `#job` ma stałe miejsce w `#list` między `#tools` a `#comics`. Nie przenosi się już do kafelka.
- Zawiera:
  - tytuł komiksu jako link do niego;
  - stan, np. „Strona 4 z 12 · ok. 9 min”: minuty zaokrąglone w górę, poniżej minuty „niecała minuta”, bez `left` bez czasu;
  - postęp;
  - „Przerwij”;
  - po końcu „Raport: 2 uwagi” (`findingsText()`).
- Kafelek tłumaczonego komiksu ma w `.meta` mały napis „Tłumaczę 4/12” zamiast ramki.

#### 3. Błąd, ponowienie i potwierdzone przerwanie

**File**: `src/inkshift/reader.html`

**Intent**: Nieudane tłumaczenie wygląda jak błąd i da się je powtórzyć, a 10 minut pracy nie przepada jednym kliknięciem (F10, F16).

**Contract**:
- Stan `failed` rysuje `#job` w stylu ramki narratora (jak `#error`) z `job.error` i przyciskiem „Spróbuj ponownie”. Przycisk wysyła `/api/translate` dla `job.path`, bez drugiego pytania o ponowne tłumaczenie.
- „Przerwij” pyta `confirm("Przerwać tłumaczenie „<tytuł>”? Polski plik nie powstanie.")`.

#### 4. Brak „Przetłumacz” przy plikach nie do otwarcia

**File**: `src/inkshift/reader.html`

**Intent**: Aplikacja nie proponuje tłumaczenia pliku, o którym sama mówi, że go nie otworzy (F7).

**Contract**:
- `unreadable()` oznacza wpis w `rows` jako nieczytelny. Przycisk dostaje `aria-disabled="true"`, a jego `title` to treść komunikatu.
- `drawJob()` nie zdejmuje tego wyłączenia.

#### 5. Tłumaczenie w czytniku

**File**: `src/inkshift/reader.html`

**Intent**: Podczas czytania widać trwające tłumaczenie, a jego koniec nie umyka, nawet przy schowanym pasku (F2).

**Contract**:
- `#bar` ma cichy wpis `#job-status`, np. „Tłumaczę: Saga 03 · 4/12”, widoczny tylko podczas tłumaczenia. Aktualizuje go `watch()` co 3 s, jak dziś tytuł karty.
- Przy przejściu z aktywnego stanu do `done`, `stopped` albo `failed` w czytniku pojawia się dymek `#toast` nad paskiem, niezależny od jego chowania:
  - „Gotowe: <tytuł>, 2 uwagi” z linkiem „Otwórz” do komiksu;
  - „Przerwane: <tytuł>”;
  - „Błąd tłumaczenia: <tytuł>” z linkiem do listy.
- Dymek ma `role="status"` i znika po 8 s albo po ×.

#### 6. Karta końca a polska wersja

**File**: `src/inkshift/reader.html`

**Intent**: „Czytaj dalej” nie wrzuca bez ostrzeżenia w zeszyt tylko po angielsku, a tłumaczenie można zacząć stąd (F13).

**Contract**:
- Karta pokazuje pod tytułem „Po polsku” albo „Tylko po angielsku” (z `next.versions`).
- Bez wersji polskiej przyciski to „Czytaj oryginał” (otwiera) i „Przetłumacz”. Ten drugi wysyła `/api/translate` dla `next.path`, a po starcie stan pokazuje `#job-status`.
  - Gdy inne tłumaczenie trwa, przycisk jest `aria-disabled`, a `title` mówi, co się tłumaczy.

#### 7. Testy i README

**File**: `tests/test_web.py`, `tests/test_reader.py`, `README.md`

**Intent**: Stany zadania i nowe pola są pilnowane, a README je opisuje.

**Contract**:
- `test_web.py`:
  - `Job.describe()` ma `left`, `None` przed pierwszą stroną i liczbę po kilku (z `time.monotonic` podmienionym przez `monkeypatch`);
  - `next` ma `versions`;
  - istniejące porównania słowników są poprawione.
- `test_reader.py` ze stubem `/api/job`:
  - wpisanie szukania, które nie pasuje do tłumaczonego komiksu, zostawia `#job` widoczny;
  - `failed` pokazuje „Spróbuj ponownie”;
  - „Przerwij” po odrzuceniu `confirm` nie wysyła `/api/stop`;
  - w czytniku `#job-status` pokazuje postęp, a przejście do `done` pokazuje `#toast`;
  - karta końca przy następnym zeszycie bez PL ma „Przetłumacz”;
  - nieczytelny plik ma `aria-disabled` na „Przetłumacz”.
- README, „Tłumaczenie z przeglądarki”: pasek nad listą, szacowany czas, potwierdzenie przerwania, ponowienie po błędzie, stan w czytniku i tłumaczenie z karty końca.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Prawdziwe tłumaczenie: pasek nad listą pokazuje stronę i szacowany czas, a wpisanie szukania go nie chowa; „Przerwij” pyta przed przerwaniem
- Podczas czytania innego komiksu pasek czytnika pokazuje postęp, a po końcu pojawia się dymek „Gotowe” z linkiem
- Nieudane tłumaczenie (np. przy zatrzymanej Ollamie) pokazuje błąd w ramce narratora z „Spróbuj ponownie”
- Karta końca przed zeszytem bez polskiej wersji mówi „Tylko po angielsku” i pozwala go przetłumaczyć; plik PDF/uszkodzony nie ma aktywnego „Przetłumacz”

**Implementation Note**: After completing this phase and all automated verification passes, pause here for manual confirmation from the human that the manual testing was successful before proceeding to the next phase.

---

## Phase 4: Czytelniejsza lista

### Overview

Lista wygląda jak półka z komiksami. Na pierwszy rzut oka widać, co jest po polsku i co jest czytane, a 900 komiksów da się ogarnąć bez długiego przewijania. Uwagi: F9, F11, F14, F21, F22.

### Changes Required:

#### 1. Znacznik PL zamiast flag

**File**: `src/inkshift/reader.html`

**Intent**: Polska wersja to najważniejsza informacja na okładce, a flaga brytyjska przestaje oznaczać angielski (F14, F22).

**Contract**:
- Okładka komiksu z wersją polską ma w lewym górnym rogu znacznik w kształcie dymku: „PL” przy obu wersjach, „tylko PL” bez oryginału. Komiks tylko po angielsku nie ma znacznika.
- Znacznik nie koliduje ze znaczkiem uwag (prawy górny róg).
- Flagi (`flags()`, symbole `flag-pl` i `flag-en`, CSS `.flags`) są usunięte. Słowny stan („Po polsku i oryginał” itd.) zostaje w `aria-label` linku.

#### 2. Postęp z liczbami i wiersz przy okładce

**File**: `src/inkshift/reader.html`

**Intent**: Postęp czytania jest czytelny bez najechania, a wiersz pod tytułem nie odstaje (F21, F22).

**Contract**:
- `progressMark()` pokazuje obok paska „6/12”. Znaczek ✓ i jego dymek zostają.
- `.name` nie ma `min-height`. Wiersze kafelków w rzędzie są wyrównane tak, że `.meta` przylega do tytułu, a różne długości tytułów nie rozjeżdżają okładek (np. `grid-template-rows: subgrid` albo `margin-top: auto` w linku rozciągniętym na wysokość kafelka).

#### 3. „Przetłumacz” na okładce pod myszą

**File**: `src/inkshift/reader.html`

**Intent**: Lista nie jest ścianą przycisków, a akcja zostaje pod ręką (F9).

**Contract**:
- Przycisk „Przetłumacz” i „Przetłumacz ponownie” leży na dole okładki, w tym samym miejscu co komunikat `.notice`, i nie zajmuje miejsca pod kafelkiem.
- Jest widoczny przy `.tile:hover` i `.tile:focus-within`, a przy `@media (hover: none)` zawsze.
- „Przetłumacz ponownie” ma cichszy styl niż pierwsze tłumaczenie.
- Kafelek tłumaczonego komiksu nadal pokazuje „Tłumaczę N/M” z fazy 3.

#### 4. Zwijane foldery i filtry

**File**: `src/inkshift/reader.html`

**Intent**: Duża kolekcja da się zwinąć do potrzebnych folderów i przefiltrować do wersji polskich albo nieprzeczytanych (F11).

**Contract**:
- Nagłówek folderu (`h2`) i podfolderu (`h3`) zawiera przycisk z `aria-expanded` i znaczkiem ▸/▾, który zwija i rozwija grupę.
  - Stan jest zapisany w ciasteczku `inkshift-folds` (zob. Critical Implementation Details).
  - „Czytasz teraz” się nie zwija.
- Obok szukania są dwa przełączniki z `aria-pressed`: „Po polsku” (komiksy z wersją polską) i „Nieprzeczytane” (bez `progress.finished`).
  - Łączą się z szukaniem w `filterList()`. Kafelki niosą `data-pl` i `data-finished`.
  - Nie są zapamiętywane po odświeżeniu.
- Przy aktywnym szukaniu albo filtrze zwinięte grupy z trafieniami są pokazane. Komunikat „brak wyników” uwzględnia filtry.

#### 5. Testy i README

**File**: `tests/test_reader.py`, `README.md`

**Intent**: Zachowania listy są pilnowane, a README je opisuje.

**Contract**:
- Nowe testy w `test_reader.py`:
  - komiks z wersją polską ma znacznik „PL” na okładce, a tylko angielski nie ma;
  - „Przetłumacz” jest niewidoczny bez najechania, a widoczny po `hover` i po fokusie;
  - zwinięcie folderu chowa jego kafelki i zostaje po odświeżeniu;
  - „Po polsku” zostawia tylko komiksy z wersją polską, a razem z szukaniem działa jako „i”;
  - postęp pokazuje „N/M”.
- Testy z S-09 i z faz 1–3 zależne od flag albo położenia przycisku są poprawione.
- README, opis listy: znacznik PL, przycisk pod myszą, zwijanie i filtry.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Na prawdziwej kolekcji od razu widać, które komiksy mają polską wersję; lista nie ma ściany przycisków, a „Przetłumacz” pojawia się pod myszą i przy Tab
- Zwinięte foldery zostają zwinięte po odświeżeniu; filtry „Po polsku” i „Nieprzeczytane” działają razem z szukaniem
- Postęp czytania ma liczby, a wiersz pod tytułem przylega do okładki w każdej szerokości okna, także na telefonie (390 px)

**Implementation Note**: After completing this phase and all automated verification passes, pause here for manual confirmation from the human that the manual testing was successful.

---

## Testing Strategy

### Unit Tests:

- `tests/test_web.py`:
  - `elsewhere` w `/api/comic` (ostatnio otwarty nieskończony inny komiks; `None` bez niego albo przy `next`);
  - `next.versions`;
  - `Job.describe()["left"]` przy podmienionym `time.monotonic`.

### Integration Tests:

- `tests/test_reader.py` (Playwright, Chrome z systemu, pomijany bez niego), w każdej fazie dla jej zachowań:
  - faza 1: chowanie paska, przycisk widoku, przełącznik, powiększenie, siatka;
  - faza 2: otwieranie od początku, Home i End, Esc, raport, karta końca;
  - faza 3: stany zadania ze stubem `/api/job` i `confirm` obsłużone przez `page.on("dialog")`;
  - faza 4: znacznik PL, przycisk pod myszą, zwijanie, filtry.

### Manual Testing Steps:

1. Otworzyć prawdziwy komiks w oknie, poczekać 2 s i sprawdzić, że pasek znika, a po ruchu myszy wraca. To samo na pełnym ekranie.
2. Przejść V przez trzy widoki, przełączyć wersję kliknięciem i spacją, powiększyć i wrócić klawiszem 0.
3. Doczytać komiks do końca, wrócić do listy i otworzyć go ponownie: powinien zacząć się od strony 1.
4. Uruchomić tłumaczenie, wpisać szukanie i otworzyć inny komiks: postęp widać na liście i w czytniku, a po końcu pojawia się dymek.
5. Na liście zwinąć folder, odświeżyć i włączyć „Po polsku” z szukaniem.

## Performance Considerations

- Chowanie paska to jeden czasomierz na `pointermove`, bez pracy przy każdym ruchu poza jego przestawieniem.
- `elsewhere` przegląda wpisy `progress.json` raz na otwarcie komiksu, czyli najwyżej kilkaset wpisów.
- `filterList()` przy 900 kafelkach już działa przy każdej literze. Filtry dokładają dwa porównania na kafelek.

## Migration Notes

- Ciasteczko `inkshift` dostaje pole `hinted`. Stare ciasteczko bez niego działa, a podpowiedź pokaże się raz.
- Nowe ciasteczko `inkshift-folds` startuje puste: wszystko rozwinięte.

## References

- Przegląd projektu: `.impeccable/critique/2026-12-29T15-26-30Z__src-inkshift-reader-html.md`
- Poprzednia zmiana czytnika: `context/archive/2026-12-29-reader-comfort/plan.md`
- Testy przeglądarkowe: `tests/test_reader.py`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Spokojniejszy czytnik

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — d578f43
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — d578f43
- [x] 1.3 Testy czytnika są uruchomione, nie pominięte: `uv run pytest -rs tests/test_reader.py` — d578f43

#### Manual

- [x] 1.4 W oknie i na pełnym ekranie pasek znika po chwili bez ruchu myszy, wraca po ruchu, a pod kursorem albo z fokusem Tab zostaje; tytuł i numer strony w rogu nie chowają się pod paskiem — d578f43
- [x] 1.5 Przycisk widoku i klawisz V przechodzą przez trzy widoki; suwak w spoczynku nie razi, żółknie pod kursorem — d578f43
- [x] 1.6 Przełącznik „Po polsku │ Oryginał” jasno pokazuje bieżącą wersję; komiks tylko po angielsku pokazuje przygaszony napis zamiast przycisku — d578f43
- [x] 1.7 Podczas powiększenia widać procent; podpowiedź o zerkaniu pojawia się raz i nie wraca po odświeżeniu — d578f43

### Phase 2: Nawigacja i raport

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — 9b4e313
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 9b4e313

#### Manual

- [x] 2.3 Komiks przeczytany do końca otwiera się od strony 1, a przerwany w środku na swojej stronie; Home i End działają — 9b4e313
- [x] 2.4 Esc w czytniku zamyka raport, a bez raportu wraca do listy; na pełnym ekranie najpierw wychodzi z pełnego ekranu — 9b4e313
- [x] 2.5 Raport prawdziwego komiksu ma nagłówek z liczbą uwag i ×, a szczegóły czyta się jak zdania — 9b4e313
- [x] 2.6 Na ostatnim zeszycie folderu karta proponuje komiks z „Czytasz teraz” i otwiera go — 9b4e313

### Phase 3: Widoczne tłumaczenie

#### Automated

- [x] 3.1 Wszystkie testy przechodzą: `uv run pytest` — c9392f5
- [x] 3.2 Sprawdzanie typów przechodzi: `uv run mypy src` — c9392f5

#### Manual

- [x] 3.3 Prawdziwe tłumaczenie: pasek nad listą pokazuje stronę i szacowany czas, a wpisanie szukania go nie chowa; „Przerwij” pyta przed przerwaniem — c9392f5
- [x] 3.4 Podczas czytania innego komiksu pasek czytnika pokazuje postęp, a po końcu pojawia się dymek „Gotowe” z linkiem — c9392f5
- [x] 3.5 Nieudane tłumaczenie (np. przy zatrzymanej Ollamie) pokazuje błąd w ramce narratora z „Spróbuj ponownie” — c9392f5
- [x] 3.6 Karta końca przed zeszytem bez polskiej wersji mówi „Tylko po angielsku” i pozwala go przetłumaczyć; plik PDF/uszkodzony nie ma aktywnego „Przetłumacz” — c9392f5

### Phase 4: Czytelniejsza lista

#### Automated

- [x] 4.1 Wszystkie testy przechodzą: `uv run pytest` — bf7aaa5
- [x] 4.2 Sprawdzanie typów przechodzi: `uv run mypy src` — bf7aaa5

#### Manual

- [x] 4.3 Na prawdziwej kolekcji od razu widać, które komiksy mają polską wersję; lista nie ma ściany przycisków, a „Przetłumacz” pojawia się pod myszą i przy Tab — bf7aaa5
- [x] 4.4 Zwinięte foldery zostają zwinięte po odświeżeniu; filtry „Po polsku” i „Nieprzeczytane” działają razem z szukaniem — bf7aaa5
- [x] 4.5 Postęp czytania ma liczby, a wiersz pod tytułem przylega do okładki w każdej szerokości okna, także na telefonie (390 px) — bf7aaa5
