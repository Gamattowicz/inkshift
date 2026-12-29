# Wygodniejszy czytnik (S-09) Implementation Plan

## Overview

Czytnik w przeglądarce dostaje siedem udogodnień:
- powiększanie strony;
- podgląd oryginału, dopóki trzymana jest spacja;
- siatkę miniatur i suwak z podglądem;
- kartę na końcu komiksu z następnym zeszytem;
- ściągę skrótów pod `?`;
- przewracanie stron bez czekania;
- postęp tłumaczenia w tytule karty przeglądarki.

Prawie wszystko dzieje się w `src/inkshift/reader.html`. Serwer dostaje trasę miniatur, adresy stron z wersją pliku, pozwolenie dla przeglądarki na zapamiętanie stron i informację o następnym zeszycie. Czytnik pierwszy raz dostaje testy w prawdziwej przeglądarce (Playwright z Chrome zainstalowanym w systemie).

## Current State Analysis

- **Strony nie mogą zostać w przeglądarce.**
  - Każda odpowiedź ma `Cache-Control: no-store` (`src/inkshift/web.py:382`), także `/page` (`web.py:297`).
  - Czytnik rysuje tylko bieżący widok i dwa sąsiednie (`show()`, `reader.html:314`), a resztę usuwa.
  - Powrót o dwa widoki albo dalej oznacza nowe żądania. Następny widok jest już narysowany, ale ten za nim nie.
- **Adres strony nie zależy od pliku.** `/page?path=<id>&lang=pl&number=N` wskazuje komiks po id oryginału. Ponowne tłumaczenie tworzy `-PL (2).cbz` pod tym samym adresem, więc zapamiętana strona byłaby nieaktualna.
- **Miniatury istnieją tylko dla okładek.** `cover()` (`src/inkshift/library.py:210`) robi WebP o szerokości 320 px (`COVER_WIDTH`, `library.py:25`) i zapisuje go w `covers/` pod kluczem z id, `mtime_ns` i rozmiaru. Robią to co najwyżej dwa żądania naraz (`_covering`, `library.py:207`).
- **Kółko:**
  - Obsługa kółka (`wheel`, `reader.html:407`) jest pasywna (`reader.html:846`) i przy Ctrl nic nie robi, więc Ctrl+kółko powiększa całą stronę przeglądarki.
  - Bez Ctrl kółko przewraca strony, a w widoku „Szerokość okna” najpierw przewija.
  - Ramka z raportu jest w procentach wewnątrz `.page` (`drawFrame`).
- **Klawisze:**
  - Klawisze są w `KEYS` (`reader.html:836`).
  - Spacja przełącza PL/EN przy naciśnięciu, a `keyup` spacji jest blokowane, żeby nie naciskał przycisku.
  - Pod `?` nic nie ma.
- **Stan tłumaczenia:** `watch()` (`reader.html:518`) pyta `/api/job` tylko przy otwartej liście (`if (comic) return`). `document.title` to tytuł komiksu albo „inkshift” (`reader.html:807`).
- **Kolejność zeszytów:**
  - `list_comics`/`_join` sortują komiksy folderu naturalnie po ścieżce względnej.
  - `refresh()` (`web.py:208`) przy `/api/comic` odczytuje na nowo katalog komiksu i zostawia jego komiksy w tej kolejności.
- **Testy:**
  - `tests/test_web.py` ma fixture'y `folder` i `server` (`ReaderServer` na wolnym porcie w wątku).
  - Testów w przeglądarce nie ma.
  - Playwright dla Pythona ma wersję 1.66.1 (PyPI, 2026-12-29).
  - W systemie jest `google-chrome` 149.

## Desired End State

Podczas czytania:
- Ctrl+kółko (także gest szczypania na touchpadzie), `+`, `−` i dwuklik powiększają bieżący widok wokół kursora do 4×. Przeciąganie i strzałki przesuwają powiększony widok, a `0` albo przewrócenie strony go zeruje.
- Trzymana spacja pokazuje drugą wersję tylko na czas trzymania, a krótkie naciśnięcie przełącza ją jak dziś.
- Nad paskiem jest suwak stron z miniaturą pod kursorem. `G` albo przycisk „Strony” otwiera siatkę miniatur całego komiksu.
- Za ostatnią stroną pojawia się karta z okładką i tytułem następnego zeszytu z tego samego folderu, z przyciskami „Czytaj dalej” i „Wróć do listy”.
- `?` pokazuje ściągę wszystkich skrótów.
- Przewracanie do przodu jest natychmiastowe, bo czytnik wczytuje w tle dwa kolejne widoki, a przeglądarka pamięta strony.
- Póki trwa tłumaczenie, tytuł karty przeglądarki pokazuje jego postęp, na liście i w czytniku.

`uv run pytest -rs` uruchamia testy czytnika w Chrome i ich nie pomija. Bez Chrome są pomijane, a reszta testów działa jak dziś.

### Key Discoveries:

- Chrome wysyła gest szczypania na touchpadzie jako `wheel` z `ctrlKey`. Zablokowanie powiększania całej strony wymaga niepasywnej obsługi kółka i `preventDefault()` przy Ctrl.
- Ramka z raportu jest dzieckiem `.page`, więc powiększenie jej rodzica (`transform` na widoku) przesuwa ją razem ze stroną bez przeliczania.
- Pierwsza strona otwarcia RAR/7z czeka na rozpakowanie (S-03, ok. 1 s). Wczytywanie z wyprzedzeniem trafia potem w pamięć serwera i jest tanie.
- Playwright z `executable_path` do Chrome z systemu nie potrzebuje `playwright install` ani sieci.

## What We're NOT Doing

- Powiększania na liście komiksów; Ctrl+kółko na liście dalej powiększa stronę przeglądarki.
- Gestów dotykowych poza tym, co Chrome zamienia na Ctrl+kółko.
- Wczytywania całego komiksu w tle i trzymania stron w pamięci serwera poza tym, co już robi S-03.
- Automatycznego przechodzenia do następnego zeszytu bez karty. Przechodzenia między folderami i podfolderami.
- Zmiany kolejności zeszytów na liście i własnej kolejności „serii”.
- Zmiany klawiszy i przycisków, które już są (strzałki, F, PageUp/PageDown, spacja jako przełącznik).
- Powiadomień systemowych i dźwięków o końcu tłumaczenia.
- Testów Playwright, które ściągają przeglądarkę albo potrzebują sieci.

## Implementation Approach

Cztery fazy, każda daje użytkownikowi coś widocznego:
1. Szybkość i tytuł karty, razem z przygotowaniem testów w przeglądarce, z których korzystają kolejne fazy.
2. Powiększanie i podgląd oryginału, które dotyczą tego samego widoku.
3. Miniatury: jedna trasa serwera i dwa sposoby jej użycia.
4. Koniec komiksu i ściąga, która opisuje wszystkie skróty, więc idzie na końcu.

Serwer zmienia się tylko tam, gdzie przeglądarka sama nie da rady: wersja pliku w adresie, nagłówek cache, `/thumb` i `next` w `/api/comic`. Każda funkcja czytnika ma test Playwright.

## Critical Implementation Details

- **Wersja w adresie przed cache:** pozwolenie na zapamiętanie (`Cache-Control: private, max-age=31536000, immutable`) dostają tylko `/page` i `/thumb` z parametrem `v`. `v` to znacznik pliku danej wersji (`mtime_ns` i rozmiar) z `/api/comic`. Bez `v` zostaje `no-store`, więc stare karty i inne miejsca nie dostaną nieaktualnej strony po ponownym tłumaczeniu.
- **Wczytywanie w tle nie konkuruje z czytaniem ani tłumaczeniem:**
  - Jedno żądanie naraz.
  - Najpierw strony w wersji czytanej, potem w drugiej.
  - Kolejka jest czyszczona przy przewróceniu strony i przy zmianie komiksu.
  - Wczytywanie wstrzymuje się, gdy karta przeglądarki jest niewidoczna (`document.hidden`).
- **Okładki zachowują swoje klucze:** wspólna funkcja miniatur nie może zmienić klucza okładki (strona 1 wersji `en` albo `pl`, klucz z id, `mtime_ns` i rozmiaru). Inaczej po aktualizacji przeliczyłyby się okładki całej kolekcji (kilkaset plików na dysku Windows).
- **Spacja bez opóźnienia:** `keydown` (bez `repeat`) od razu przełącza wersję i zapamiętuje czas. `keyup` po ponad 300 ms wraca do poprzedniej wersji, a po krótszym czasie zostawia przełączoną. Krótkie naciśnięcie działa więc jak dziś, a przytrzymanie jest podglądem.

## Phase 1: Szybkie przewracanie i postęp w tytule karty

### Overview

Przewracanie do przodu nie czeka na serwer, a tytuł karty przeglądarki pokazuje postęp tłumaczenia także podczas czytania. Testy czytnika w Chrome są gotowe dla kolejnych faz.

### Changes Required:

#### 1. Wersja pliku i cache stron

**File**: `src/inkshift/web.py`

**Intent**: Przeglądarka może zapamiętać stronę na stałe, bo adres zmienia się razem z plikiem.

**Contract**:
- `describe()` zwraca dodatkowo `stamps: {"pl": str, "en": str}`, czyli znacznik pliku każdej pokazywanej wersji (`mtime_ns` i rozmiar).
- `/page` z parametrem `v` wysyła `Cache-Control: private, max-age=31536000, immutable`, a bez `v` zostaje `no-store`. Serwer nie sprawdza wartości `v`; to tylko klucz dla przeglądarki.
- `_send` dostaje parametr na nagłówek cache, a reszta odpowiedzi się nie zmienia.

#### 2. Wczytywanie z wyprzedzeniem

**File**: `src/inkshift/reader.html`

**Intent**: Dwa widoki przed bieżącym i jeden za nim są już w przeglądarce, kiedy użytkownik do nich dojdzie.

**Contract**:
- Adresy stron w `drawView` mają `v=stamps[version]`.
- Kolejka w tle (`new Image()` z tym samym adresem) wczytuje strony widoków `index+2` i `index-1`, a potem `index+3`: najpierw wersję czytaną, potem drugą. Zasady są w „Critical Implementation Details”.
- Widoki rysowane w DOM zostają takie jak dziś (bieżący ±1).

#### 3. Postęp tłumaczenia w tytule karty

**File**: `src/inkshift/reader.html`

**Intent**: Tytuł karty przeglądarki mówi, ile stron jest przetłumaczonych, niezależnie od tego, czy otwarta jest lista, czy komiks.

**Contract**:
- Odpytywanie `/api/job` jest oddzielone od rysowania listy. Póki tłumaczenie trwa, działa co 1 s przy liście i co 3 s w czytniku. Rysowanie pola zadania i listy zostaje tylko przy liście.
- Tytuł karty to `<stan> · <tytuł bazowy>`. Tytuł bazowy to tytuł komiksu albo „inkshift”. Stan:
  - „Przygotowuję”;
  - „Tłumaczę 12/25”;
  - „Zapisuję”;
  - „Przetłumaczone”, aż użytkownik otworzy coś innego;
  - „Przerwane”, aż użytkownik otworzy coś innego;
  - „Błąd tłumaczenia”, aż użytkownik otworzy coś innego.
- Bez zadania tytuł to sam tytuł bazowy.

#### 4. Testy w przeglądarce

**File**: `pyproject.toml`, `uv.lock`, `tests/test_reader.py` (nowy), `AGENTS.md`

**Intent**: Czytnik ma testy w prawdziwym Chrome, które da się uruchomić bez sieci i które są pomijane, gdy Chrome nie ma.

**Contract**:
- `uv add --dev playwright` (>= 1.66.1).
- Fixture `browser` (zakres modułu) uruchamia Chromium z `executable_path` ustawionym na `shutil.which("google-chrome") or shutil.which("chromium")`, bez okna. Bez programu wywołuje `pytest.skip`.
- Fixture `reader` otwiera stronę na serwerze z fixture'ów `folder` i `server` z `tests/test_web.py` (import, jak `fake_7z`).
- Testy tej fazy:
  - przewrócenie o dwa widoki nie wysyła nowego żądania `/page` w wersji czytanej, bo strona jest już wczytana (licznik żądań przez `page.on("request")`);
  - odpowiedź `/page` z `v` ma nagłówek cache, a bez `v` ma `no-store` (test w `test_web.py`);
  - tytuł karty zmienia się według stanu podanego przez zatrzymywane `/api/job` (`page.route`).
- `AGENTS.md` (Style & Testing) mówi, że testy czytnika używają Chrome z systemu i są pomijane bez niego.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Testy czytnika są uruchomione, nie pominięte: `uv run pytest -rs tests/test_reader.py` nie zgłasza ich jako skipped

#### Manual Verification:

- W prawdziwym komiksie (CBZ i RAR) przewracanie do przodu po pierwszych stronach jest natychmiastowe, także przy powrocie o kilka stron
- Podczas tłumaczenia z listy tytuł karty przeglądarki pokazuje „Tłumaczę N/M”, także po otwarciu innego komiksu do czytania, a po końcu pokazuje „Przetłumaczone”
- Ponowne przetłumaczenie komiksu pokazuje w czytniku nowe polskie strony, nie stare z pamięci przeglądarki

**Implementation Note**: Po fazie i automatycznych sprawdzeniach zatrzymaj się na ręczne potwierdzenie użytkownika.

---

## Phase 2: Powiększanie i podgląd oryginału

### Overview

Bieżący widok można powiększyć i przesuwać we wszystkich trzech trybach, z ramką z raportu. Przytrzymanie spacji pokazuje drugą wersję tylko na czas trzymania.

### Changes Required:

#### 1. Powiększanie

**File**: `src/inkshift/reader.html`

**Intent**: Użytkownik może przyjrzeć się dymkowi bez powiększania całej strony przeglądarki.

**Contract**:
- Stan `zoom = {scale, x, y}` dotyczy bieżącego widoku (`transform` na `.view.current`), w zakresie 1–4×.
- Ctrl+kółko powiększa wokół kursora. Obsługa kółka jest niepasywna i przy Ctrl woła `preventDefault()`.
- `+`/`=` i `-` zmieniają powiększenie o krok wokół środka. `0` zeruje.
- Dwuklik przełącza między 1× a 2,5× w miejscu kliknięcia.
- Powiększony widok:
  - przesuwa się przeciąganiem (pointer events, kursor `grab`) i strzałkami;
  - przesunięcie jest ograniczone do krawędzi strony;
  - kółko bez Ctrl przesuwa go w pionie zamiast przewracać stronę;
  - strzałki w lewo i w prawo przesuwają go, dopóki nie dojdą do krawędzi.
- Przewrócenie strony, zmiana trybu, `showFinding` i zmiana rozmiaru okna zerują powiększenie.
- W trybie „Szerokość okna” powiększenie działa na widoczną część i nie psuje przewijania po wyzerowaniu.

#### 2. Podgląd oryginału spacją

**File**: `src/inkshift/reader.html`

**Intent**: Szybkie zerknięcie na oryginał bez zmiany wybranej wersji.

**Contract**:
- Spacja w `KEYS` działa według zasady z „Critical Implementation Details”.
- `keyup` spacji wraca do wersji sprzed naciśnięcia, jeśli spacja była trzymana ponad 300 ms.
- W komiksie z jedną wersją nic się nie zmienia.
- Utrata fokusu okna (`blur`) w trakcie trzymania też przywraca wersję.
- Podpowiedź przycisku `#switch` mówi: „Spacja: przełącz, przytrzymaj: podgląd”.

#### 3. Testy

**File**: `tests/test_reader.py`

**Intent**: Powiększanie i podgląd mają testy w przeglądarce.

**Contract**: Testy sprawdzają, że:
- Ctrl+kółko powiększa widok (skala z `transform`), a strona przeglądarki zostaje w 100%;
- `0` i przewrócenie strony zerują powiększenie;
- ramka z raportu powiększa się razem ze stroną (jej prostokąt na ekranie rośnie);
- krótka spacja przełącza wersję, a przytrzymana (`keyboard.down`, czekanie, `keyboard.up`) wraca do poprzedniej.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Ctrl+kółko i gest szczypania na touchpadzie powiększają stronę w trzech widokach, a przeciąganie ją przesuwa; ramka z raportu zostaje na swoim dymku
- Przytrzymanie spacji pokazuje oryginał, a puszczenie wraca do polskiej wersji; krótkie naciśnięcie przełącza jak wcześniej

**Implementation Note**: Po fazie i automatycznych sprawdzeniach zatrzymaj się na ręczne potwierdzenie użytkownika.

---

## Phase 3: Miniatury, siatka stron i suwak

### Overview

Serwer robi małe obrazy stron. Czytnik pokazuje z nich siatkę całego komiksu i podgląd nad suwakiem.

### Changes Required:

#### 1. Miniatury stron

**File**: `src/inkshift/library.py`

**Intent**: Jedna funkcja robi i zapamiętuje miniatury stron. Okładka jest jej przypadkiem i zachowuje dotychczasowy klucz.

**Contract**:
- `thumbnail(comic, language, number) -> bytes | None` zwraca WebP o szerokości 320 px (`COVER_WIDTH`), zapisany w `covers/`.
- Klucz dla strony 1 wersji okładki jest taki jak dziś, a dla pozostałych zawiera też język i numer.
- Działa ten sam semafor `_covering` (2 naraz). `ArchiveError` jest przepuszczany, a inny błąd daje `None`.
- Dla okładki zostaje `keep=False`, a dla stron `keep=True` (komiks jest czytany).
- `cover(comic)` woła `thumbnail`.

**File**: `src/inkshift/web.py`

**Contract**:
- `GET /thumb?path&lang&number&v` zwraca 200 `image/webp` z nagłówkiem cache z fazy 1, gdy jest `v`.
- Strona, której nie da się odczytać, daje 404 w JSON z komunikatem.
- Brak wersji daje ten sam błąd co `/page`.

#### 2. Siatka stron

**File**: `src/inkshift/reader.html`

**Intent**: Szybki skok do dowolnej strony po obrazku.

**Contract**:
- Przycisk „Strony” w pasku i klawisz `G` otwierają nakładkę z miniaturami wszystkich stron w czytanej wersji. Obrazki mają `loading="lazy"` i podpis z numerem strony.
- Bieżące strony są wyróżnione i przewinięte do widoku.
- Kliknięcie albo Enter otwiera stronę i zamyka nakładkę. `Esc` i `G` zamykają nakładkę.
- Klawisze czytnika nie działają, gdy nakładka jest otwarta.
- Fokus wraca do przycisku „Strony”.

#### 3. Suwak z podglądem

**File**: `src/inkshift/reader.html`

**Intent**: Przesuwanie po komiksie bez otwierania siatki.

**Contract**:
- `<input type="range">` (1…liczba stron) jest w `#bar` nad przyciskami, więc na pełnym ekranie chowa się razem z paskiem.
- Przy najechaniu i przeciąganiu nad kursorem pojawia się miniatura (`/thumb`) i numer strony pod kursorem.
- Puszczenie suwaka otwiera tę stronę.
- Wartość suwaka śledzi bieżącą stronę.
- Strzałki na suwaku z fokusem przesuwają go o stronę, nie przewracają dwa razy.

#### 4. Testy

**File**: `tests/test_web.py`, `tests/test_library.py`, `tests/test_reader.py`

**Intent**: Miniatury działają po stronie serwera, a siatka i suwak w przeglądarce.

**Contract**:
- `test_library.py` sprawdza, że:
  - `thumbnail` daje WebP szerokości 320 px dla obu wersji;
  - drugi raz czyta miniaturę z dysku;
  - zmieniony plik dostaje nową miniaturę;
  - klucz okładki jest taki sam jak przed zmianą (na stałym przykładzie).
- `test_web.py` sprawdza `/thumb`: 200 z `v` i nagłówkiem cache, 404 dla zepsutej strony i błąd dla brakującej wersji.
- `test_reader.py` sprawdza, że:
  - `G` otwiera siatkę z liczbą obrazków równą liczbie stron;
  - kliknięcie miniatury otwiera tę stronę;
  - `Esc` zamyka siatkę;
  - przesunięcie suwaka zmienia stronę, a jego wartość śledzi przewracanie.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Siatka stron prawdziwego komiksu (CBZ i RAR) otwiera się szybko, a drugie otwarcie jest natychmiastowe; miniatury pokazują wersję, która jest czytana
- Suwak pokazuje miniaturę strony pod kursorem i otwiera ją po puszczeniu; tłumaczenie uruchomione w tym czasie nie zwalnia wyraźnie

**Implementation Note**: Po fazie i automatycznych sprawdzeniach zatrzymaj się na ręczne potwierdzenie użytkownika.

---

## Phase 4: Koniec komiksu i ściąga skrótów

### Overview

Za ostatnią stroną czytnik proponuje następny zeszyt z tego samego folderu. Pod `?` jest ściąga wszystkich skrótów. README opisuje nowe możliwości.

### Changes Required:

#### 1. Następny zeszyt

**File**: `src/inkshift/web.py`

**Intent**: Czytnik wie, który komiks jest następny na liście.

**Contract**:
- `/api/comic` zwraca dodatkowo `next: {"path": str, "title": str} | null`.
- To kolejny komiks po `refresh()` z tym samym `folder` i `subfolder`, w kolejności listy. Ostatni w katalogu ma `null`.

#### 2. Karta końca komiksu

**File**: `src/inkshift/reader.html`

**Intent**: Po ostatniej stronie użytkownik przechodzi do następnego zeszytu jednym ruchem i nie wpada w niego przypadkiem.

**Contract**:
- Przewrócenie za ostatni widok (`→`, przycisk ▶, kółko) pokazuje kartę zamiast stron. Wczytanie strony z postępem nadal oznacza „przeczytany”, jak dziś.
- Na karcie:
  - okładka (`/cover`) i tytuł następnego zeszytu;
  - przycisk „Czytaj dalej” z fokusem;
  - przycisk „Wróć do listy”.
- Bez następnego zeszytu karta mówi „To ostatni zeszyt w tym folderze.” i ma tylko „Wróć do listy”.
- Klawisze na karcie:
  - `→` albo Enter: następny zeszyt;
  - `←`: powrót do ostatniej strony;
  - `Esc`: lista.
- Pozycja w pasku pokazuje „Koniec”, a suwak jest na ostatniej stronie.
- Następny zeszyt otwiera się od zapisanej strony, jak z listy.

#### 3. Ściąga skrótów

**File**: `src/inkshift/reader.html`

**Intent**: Wszystkie skróty czytnika są w jednym miejscu.

**Contract**:
- `?` (i przycisk „?” w pasku z podpowiedzią „Skróty (?)”) otwiera `<dialog>` z listą: strzałki, PageUp/PageDown, spacja (przełącz, przytrzymaj), F, G, `+`/`−`/`0`, dwuklik, Ctrl+kółko, przeciąganie, `?`, Esc.
- `Esc` i `?` zamykają ściągę, a fokus wraca do przycisku.

#### 4. Dokumentacja

**File**: `README.md`

**Intent**: Sekcja „Czytnik w przeglądarce” opisuje nowe skróty i zachowanie: powiększanie, podgląd spacją, siatkę, suwak, kartę końca, ściągę i postęp w tytule karty przeglądarki.

**Contract**: Krótka lista w istniejącej sekcji README, bez osobnych rozdziałów.

#### 5. Testy

**File**: `tests/test_web.py`, `tests/test_reader.py`

**Intent**: Kolejność zeszytów działa po stronie serwera, a karta i ściąga w przeglądarce.

**Contract**:
- `test_web.py` sprawdza `next`:
  - naturalna kolejność (`2` przed `10`);
  - ostatni w podfolderze ma `null`;
  - komiks z innego podfolderu nie jest następny;
  - polska wersja bez oryginału też się liczy.
- `test_reader.py` sprawdza, że:
  - `→` na ostatniej stronie pokazuje kartę z tytułem następnego zeszytu, a Enter go otwiera;
  - ostatni zeszyt ma tylko „Wróć do listy”;
  - `?` otwiera ściągę, a `Esc` ją zamyka.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Na końcu zeszytu z serii (np. Dark Avengers 03) karta pokazuje okładkę następnego (04), a „Czytaj dalej” go otwiera; na ostatnim zeszycie folderu karta mówi, że to ostatni
- `?` pokazuje ściągę, której skróty zgadzają się z tym, jak czytnik działa

**Implementation Note**: Po fazie i automatycznych sprawdzeniach zatrzymaj się na ręczne potwierdzenie użytkownika.

---

## Testing Strategy

### Unit Tests:

- Serwer:
  - `stamps` i nagłówki cache dla `/page` i `/thumb` z `v` i bez niego;
  - `thumbnail`: rozmiar, obie wersje, zapis na dysku, nowy plik daje nową miniaturę, a klucz okładki się nie zmienia;
  - `next`: kolejność, podfoldery, ostatni zeszyt.
- Atrapy `fake_7z` i `fake_models` działają jak w dotychczasowych testach serwera.

### Integration Tests:

- `tests/test_reader.py` (Playwright z Chrome z systemu, pomijany bez niego):
  - wczytywanie z wyprzedzeniem (licznik żądań);
  - tytuł karty (zatrzymywane `/api/job`);
  - powiększanie i ramka;
  - podgląd spacją;
  - siatka i suwak;
  - karta końca;
  - ściąga.
- Komiksy w testach to małe PNG z `make_cbz`. Żaden test nie potrzebuje sieci, Ollamy ani modeli.

### Manual Testing Steps:

1. Otwórz prawdziwy komiks CBZ i RAR. Przewracaj do przodu i wstecz, powiększ dymek Ctrl+kółkiem i przesuń go, przytrzymaj spację.
2. Otwórz siatkę klawiszem `G` i skocz do strony. Przesuń suwak i obejrzyj podgląd.
3. Dojdź do końca zeszytu z serii i przejdź do następnego.
4. Uruchom tłumaczenie, otwórz inny komiks i obserwuj tytuł karty przeglądarki.
5. Naciśnij `?` i porównaj ściągę z działaniem.

## Performance Considerations

- Wczytywanie w tle to jedno żądanie naraz, tylko przy widocznej karcie. Serwer czyta wtedy stronę z ZIP-a albo z rozpakowanego RAR-a w pamięci, bez dekodowania obrazu.
- Miniatury dekodują obrazy, więc działają pod semaforem okładek (2 naraz), a w siatce są wczytywane leniwie.
- Odpytywanie `/api/job` w czytniku: co 3 s i tylko wtedy, gdy trwa tłumaczenie.

## Migration Notes

- Okładki w `covers/` zostają ważne, bo ich klucz się nie zmienia. Miniatury stron trafiają do tego samego katalogu.
- Strony zapamiętane przez przeglądarkę mają adresy z `v`. Stare adresy bez `v` nadal działają z `no-store`.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-09)
- Poprzednie zmiany czytnika: `context/archive/2026-12-28-web-reader/`, `context/archive/2026-12-28-web-translate/`, `context/archive/2026-12-28-library/`, `context/archive/2026-12-29-cbr-input/`
- Okładki: `src/inkshift/library.py:210`
- Rysowanie widoków: `src/inkshift/reader.html:284`, `:314`
- Kółko i klawisze: `src/inkshift/reader.html:407`, `:836`
- Stan tłumaczenia: `src/inkshift/reader.html:518`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Szybkie przewracanie i postęp w tytule karty

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — 2ecfc73
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 2ecfc73
- [x] 1.3 Testy czytnika są uruchomione, nie pominięte: `uv run pytest -rs tests/test_reader.py` nie zgłasza ich jako skipped — 2ecfc73

#### Manual

- [x] 1.4 W prawdziwym komiksie (CBZ i RAR) przewracanie do przodu po pierwszych stronach jest natychmiastowe, także przy powrocie o kilka stron — 2ecfc73
- [x] 1.5 Podczas tłumaczenia z listy tytuł karty przeglądarki pokazuje „Tłumaczę N/M”, także po otwarciu innego komiksu do czytania, a po końcu pokazuje „Przetłumaczone” — 2ecfc73
- [x] 1.6 Ponowne przetłumaczenie komiksu pokazuje w czytniku nowe polskie strony, nie stare z pamięci przeglądarki — 2ecfc73

### Phase 2: Powiększanie i podgląd oryginału

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — 50ba795
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 50ba795

#### Manual

- [x] 2.3 Ctrl+kółko i gest szczypania na touchpadzie powiększają stronę w trzech widokach, a przeciąganie ją przesuwa; ramka z raportu zostaje na swoim dymku — 50ba795
- [x] 2.4 Przytrzymanie spacji pokazuje oryginał, a puszczenie wraca do polskiej wersji; krótkie naciśnięcie przełącza jak wcześniej — 50ba795

### Phase 3: Miniatury, siatka stron i suwak

#### Automated

- [x] 3.1 Wszystkie testy przechodzą: `uv run pytest` — 0282a85
- [x] 3.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 0282a85

#### Manual

- [x] 3.3 Siatka stron prawdziwego komiksu (CBZ i RAR) otwiera się szybko, a drugie otwarcie jest natychmiastowe; miniatury pokazują wersję, która jest czytana — 0282a85
- [x] 3.4 Suwak pokazuje miniaturę strony pod kursorem i otwiera ją po puszczeniu; tłumaczenie uruchomione w tym czasie nie zwalnia wyraźnie — 0282a85

### Phase 4: Koniec komiksu i ściąga skrótów

#### Automated

- [x] 4.1 Wszystkie testy przechodzą: `uv run pytest` — eb2c9e0
- [x] 4.2 Sprawdzanie typów przechodzi: `uv run mypy src` — eb2c9e0

#### Manual

- [x] 4.3 Na końcu zeszytu z serii (np. Dark Avengers 03) karta pokazuje okładkę następnego (04), a „Czytaj dalej” go otwiera; na ostatnim zeszycie folderu karta mówi, że to ostatni — eb2c9e0
- [x] 4.4 `?` pokazuje ściągę, której skróty zgadzają się z tym, jak czytnik działa — eb2c9e0
