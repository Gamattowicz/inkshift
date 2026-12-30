# Nowy wygląd listy i czytnika: plan implementacji

## Overview

Interfejs w przeglądarce dostaje nowy wygląd wybrany przez użytkownika (`change.md`, szkice w `mockups/`): układ i typografia „katalogu” w palecie wkładki do kasety. Razem z nim dochodzą trzy nowe rzeczy na ekranie (duży czytany komiks, fale tłumaczenia, segmentowy suwak z uwagami) i ruch: animowane przewracanie stron oraz przejście lista ↔ czytnik.

## Current State Analysis

- Cały interfejs to `src/inkshift/reader.html` (ok. 1400 linii: CSS w liniach 6–225, HTML, JS). Bez frameworka i budowania.
- Kolory to sześć zmiennych w `:root`; font „Comic Neue” z jedną trasą w `web.py` (`/ComicNeue-Bold.ttf`). `paint.py` używa tego samego pliku do dymków.
- CSP `default-src 'self' 'unsafe-inline'`: fonty i obrazy tylko z serwera.
- „Czytasz teraz” to zwykła półka do 6 kafelków w `#comics`, budowana w `drawList()`; szukanie i filtry chowają w niej kafelki.
- Postęp tłumaczenia to ramka `#job` nad listą z `<progress>`; stan daje `/api/job` (`page`, `pages`, `left`).
- Suwak to natywny `input[type=range]` z dymkiem podglądu `#glimpse`. Raport (`/api/report`) czytnik pobiera dopiero po otwarciu panelu.
- `/api/comics` nie zwraca liczby stron komiksu; jest tylko w `progress`.
- `tests/test_reader.py` sprawdza m.in. przezroczystość paska, teksty `.lang`, `.count`, `#job`, klasę `failed`; `tests/test_web.py` sprawdza podawanie fontu.

## Desired End State

Lista i czytnik wyglądają jak na szkicach `mockups/lista.png`, `mockups/czytnik.png`, `mockups/koniec.png`, także na ekranach, których szkice nie pokazują (foldery, siatka stron, ściąga, powiadomienia, błędy). Wszystkie dzisiejsze funkcje i skróty działają jak przedtem. Fonty są w aplikacji. System wizualny jest opisany w `DESIGN.md`.

### Key Discoveries:

- `web.py` `_get`: font ma własną gałąź z dokładną ścieżką; nowe fonty potrzebują zamkniętej listy nazw, nie ścieżki z zapytania.
- `.view.current` używa `transform` do powiększenia (`transform-origin: 0 0`), więc animacja przewracania musi używać właściwości `translate`.
- Okładki są z tego samego serwera, więc kolor można z nich odczytać przez `canvas`.
- `test_reader.py` wybiera półki kolekcji jako `#comics .part:not(:first-child)`: pierwsza część listy musi zostać sekcją „Czytasz teraz”.

## What We're NOT Doing

- Bez numerów katalogowych „INK 002”.
- Bez liczby stron pod nieczytanym komiksem (szkic ją pokazywał): lista jej nie zna, a otwieranie setek archiwów byłoby za wolne.
- Bez jasnego motywu i bez osobnego projektu dla telefonu: wąskie okno ma działać i się nie rozjeżdżać.
- Bez obrotu kartki i bez nowych funkcji poza wymienionymi w Overview.
- Bez zmian w tłumaczeniu, malowaniu dymków, formacie raportu i API (poza trasami fontów).
- Comic Neue zostaje w repozytorium, bo używa go `paint.py`.

## Implementation Approach

Najpierw fundament (fonty, tokeny, typografia na wszystkich ekranach) bez nowych zachowań, żeby regresje były widoczne od razu. Potem lista, potem czytnik, na końcu ruch i dokumentacja. Wszystko w `reader.html`, natywnymi środkami (CSS, SVG, `canvas`, View Transitions API); żadnych nowych zależności.

## Critical Implementation Details

- **Paleta:** granat `#171A24` (tło), `#11131B` (pasek), krem `#F4F1E8` (tekst, kartki), czerwień `#D7263D` (akcent, wypełnienia), `#FF6B7D` (czerwony tekst na granacie, bo `#D7263D` ma za mały kontrast), niebieski tusz `#1D3FA8` (tekst na kremie), `#9AA0B8` (tekst drugorzędny), żółć `#E9B44C` (uwagi i ostrzeżenia).
- **Zasada pisma odręcznego:** Caveat tylko w logo „inkshift”, dużym tytule czytanego komiksu, dużym tytule na karcie końca i w polu szukania. Wszystko inne to Jost, a krótkie napisy wersalikami to Courier Prime.
- **Przewracanie:** animacja nie startuje przy przytrzymanym klawiszu (`event.repeat`), przy kolejnym przewróceniu szybciej niż 250 ms, przy powiększonej stronie i przy `prefers-reduced-motion`. Zmiana wersji PL/EN nigdy nie jest animowana (ma być natychmiastowa).
- **Kolor serii:** grupa to folder + podfolder; kolor pochodzi z okładki pierwszego komiksu grupy, z jasnością podniesioną tak, by pasek miał kontrast co najmniej 3:1 na granacie; okładka szara albo nieczytelna daje krem. Gdy grupa jest w „Czytasz teraz”, ta okładka jest wczytywana od razu.

## Phase 1: Fundament

### Overview

Nowe fonty, paleta i typografia na wszystkich ekranach. Zachowanie aplikacji się nie zmienia.

### Changes Required:

#### 1. Fonty w aplikacji

**File**: `src/inkshift/fonts/` (nowy), `src/inkshift/web.py`

**Intent**: Jost, Caveat i Courier Prime Bold są dołączone do aplikacji z licencjami OFL i podawane przez serwer.

**Contract**: Pliki TTF z repozytorium `google/fonts` i ich `OFL.txt`. `GET /fonts/<nazwa>` obsługuje tylko nazwy z zamkniętej listy (404 dla innych), z długim cache. Trasa `/ComicNeue-Bold.ttf` znika z czytnika; plik zostaje dla `paint.py`.

#### 2. Tokeny i typografia

**File**: `src/inkshift/reader.html`

**Intent**: Ciemna paleta i trzy kroje zastępują obecny wygląd we wszystkich widokach: lista, foldery, czytnik, siatka, karta końca, ściąga, raport, powiadomienia, błędy, stany fokusu i `disabled`.

**Contract**: Zmienne w `:root` zgodne z paletą z Critical Implementation Details; `color-scheme: dark`; widoczny obrys fokusu na każdym tle; kontrast tekstu co najmniej 4,5:1. Flagowe elementy obecnego wyglądu (dymki z ogonkiem, ramki narratora) zastąpione płaskimi kartkami i paskami.

#### 3. Testy

**File**: `tests/test_web.py`, `tests/test_reader.py`

**Contract**: Test podawania fontu obejmuje nowe trasy i 404 dla obcej nazwy. Nowy test w przeglądarce: trzy rodziny fontów się wczytują (`document.fonts`).

#### 4. Fakty o produkcie

**File**: `PRODUCT.md`

**Intent**: Plik powstał przy wyborze kierunku i nie jest jeszcze w repozytorium; wchodzi do commita tej fazy.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Każdy dołączony font ma znaki ąćęłńóśźż i ĄĆĘŁŃÓŚŹŻ (jednorazowo: `uv run --with fonttools`)

#### Manual Verification:

- Na prawdziwej kolekcji lista, czytnik, foldery, siatka, ściąga i raport mają nową paletę i fonty, a polskie znaki wyglądają dobrze
- Fokus klawiaturą (Tab) jest wszędzie widoczny

**Implementation Note**: After completing this phase and all automated verification passes, pause here for manual confirmation from the human that the manual testing was successful before proceeding to the next phase.

---

## Phase 2: Lista

### Overview

Lista jak na `mockups/lista.png`: duży czytany komiks, fale tłumaczenia, nowe kafelki.

### Changes Required:

#### 1. Góra listy

**File**: `src/inkshift/reader.html`

**Intent**: Logo „inkshift” z licznikiem, pod nim ostatnio czytany komiks dużym tytułem z „Czytaj dalej”, a pozostałe rozpoczęte (do 5) jako półka „Czytasz teraz”.

**Contract**:
- Licznik „N pozycji · M po polsku” liczony z odpowiedzi `/api/comics`.
- Duży blok: „czytasz teraz · strona X z Y”, tytuł (link), przycisk „Czytaj dalej”. Długi tytuł zawija się najwyżej w 2 linie i ma pełną wersję w `title`.
- Półka pozostałych zostaje pierwszą sekcją `.part` w `#comics`; przy jednym rozpoczętym komiksie jej nie ma.
- Przy aktywnym szukaniu albo filtrze duży blok jest schowany, a ostatnio czytany komiks wraca na półkę „Czytasz teraz”, żeby dało się go znaleźć.
- Bez rozpoczętych komiksów nie ma ani bloku, ani półki.

#### 2. Fale tłumaczenia

**File**: `src/inkshift/reader.html`

**Intent**: W czasie tłumaczenia obok dużego bloku rysują się fale: jedna linia to jedna strona, przetłumaczone falują, reszta leży płasko.

**Contract**:
- SVG budowany w JS; linii jest `min(pages, 32)`, przetłumaczona część proporcjonalna do `(page - 1) / pages`; przy „przygotowuję modele” wszystkie płaskie.
- Teksty, „Przerwij”, „Spróbuj ponownie”, link do raportu i klasa `failed` w `#job` działają jak dziś; `<progress>` zostaje dla czytników ekranu.
- Po końcu, przerwaniu albo błędzie fale znikają i zostaje sam komunikat. Gdy nic się nie tłumaczy, obszaru nie ma.
- Bez dużego bloku (nic nie czytane, szukanie) `#job` zajmuje całą szerokość. Szukanie nigdy go nie chowa.

#### 3. Kafelki, narzędzia i foldery

**File**: `src/inkshift/reader.html`

**Intent**: Znaczki PL (czerwony) i EN (kremowy) na dole okładki, pod nią pasek serii wypełniony postępem, tytuł drukowany; pole szukania jak kremowa kartka z czerwonym paskiem.

**Contract**:
- `.count`, rola `progressbar`, ✓ z dymkiem, `.job-mark`, `.badge` z uwagami, komunikat `.notice` i „Przetłumacz” pod kursorem działają jak dziś; znaczki nie zasłaniają przycisku „Przetłumacz” ani `.notice`.
- Komiks nierozpoczęty ma pasek przygaszony, bez liczby.
- Kolor serii według Critical Implementation Details.
- Zwijane foldery, filtry i komunikat o braku wyników działają jak dziś.

#### 4. Testy i README

**File**: `tests/test_reader.py`, `README.md`

**Contract**: Nowe testy: duży blok prowadzi do ostatnio czytanego komiksu i znika przy szukaniu; fale mają tyle linii, ile stron (najwyżej 32), i przetłumaczoną część zgodną ze stanem; pasek dostaje kolor z okładki (kolorowa okładka testowa), a szara daje krem. Istniejące testy zaktualizowane. README: opis listy.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Góra listy pokazuje ostatnio czytany komiks, a „Czytaj dalej” otwiera go na właściwej stronie; długie tytuły z kolekcji wyglądają dobrze
- Kolory pasków serii pasują do okładek i są widoczne, a PL i EN widać na pierwszy rzut oka
- Przy prawdziwym tłumaczeniu fale przybywają strona po stronie, a „Przerwij” działa
- Przy dużej kolekcji lista nie zwalnia w porównaniu z obecną

**Implementation Note**: After completing this phase and all automated verification passes, pause here for manual confirmation from the human that the manual testing was successful before proceeding to the next phase.

---

## Phase 3: Czytnik

### Overview

Czytnik jak na `mockups/czytnik.png` i `mockups/koniec.png`. Układ, przyciski i skróty bez zmian.

### Changes Required:

#### 1. Pasek, przełącznik i suwak

**File**: `src/inkshift/reader.html`

**Intent**: Napisy na pasku krojem maszynowym, czerwono-kremowy przełącznik „Po polsku │ Oryginał”, a suwak z osobnym segmentem na stronę.

**Contract**:
- Natywny `input[type=range]` zostaje (klawiatura, przeciąganie, `#glimpse`); segmenty są warstwą pod nim bez obsługi zdarzeń.
- Segmenty do bieżącej strony czerwone; strony z uwagami wyższe i żółte. Powyżej 120 stron segmenty zlewają się w ciągły pasek, a znaczniki uwag zostają na swoich miejscach.
- Komiks z raportem pobiera `/api/report` po otwarciu; błąd albo brak raportu zostawia suwak bez znaczników i nic nie psuje.
- Chowanie paska, marker w rogu i układ przy wąskim oknie działają jak dziś.

#### 2. Panele i nakładki

**File**: `src/inkshift/reader.html`

**Intent**: Raport jako kremowa kartka z czerwonym paskiem u góry; karta końca z dużym odręcznym tytułem następnego zeszytu; siatka stron, ściąga, podpowiedź, powiększenie i dymek o tłumaczeniu w tym samym stylu.

**Contract**: Treść, przyciski i kolejność fokusu bez zmian. Ramka wokół dymku z raportu pozostaje widoczna na każdym rysunku.

#### 3. Testy i README

**File**: `tests/test_reader.py`, `README.md`

**Contract**: Nowe testy: suwak ma tyle segmentów, ile stron, a strony z uwagami są oznaczone; kliknięcie suwaka nadal zmienia stronę. README: opis suwaka.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Na prawdziwym komiksie pasek, przełącznik i raport są czytelne i nie przeszkadzają w czytaniu wieczorem
- Suwak pokazuje, gdzie są uwagi, a podgląd i przeciąganie działają
- Karta końca, siatka stron i ściąga wyglądają spójnie z resztą

**Implementation Note**: After completing this phase and all automated verification passes, pause here for manual confirmation from the human that the manual testing was successful before proceeding to the next phase.

---

## Phase 4: Ruch i dokumentacja

### Overview

Animacje ze znaczeniem i przejścia; system wizualny zapisany w `DESIGN.md`.

### Changes Required:

#### 1. Ruch

**File**: `src/inkshift/reader.html`

**Intent**: Nowa strona wsuwa się z kierunku przewracania (ok. 160 ms); przejście lista ↔ czytnik przez View Transitions API; okładka unosi się pod kursorem, fale i paski dochodzą do miejsca, panele pojawiają się miękko.

**Contract**:
- Warunki pomijania animacji przewracania z Critical Implementation Details.
- Przeglądarka bez `document.startViewTransition` przełącza widok od razu.
- `prefers-reduced-motion: reduce` wyłącza cały ruch.
- Żadna animacja nie opóźnia obsługi klawiszy ani kliknięć.

#### 2. Testy i dokumentacja

**File**: `tests/test_reader.py`, `DESIGN.md`, `README.md`

**Contract**: Testy działają domyślnie z `reduced_motion="reduce"`; osobny test z ruchem: strzałka animuje nową stronę, przytrzymana strzałka i powiększona strona nie, a lista ↔ czytnik działa. `DESIGN.md` opisuje paletę, kroje z zasadą pisma odręcznego, komponenty i ruch.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Przewracanie i przejście do czytnika są płynne na prawdziwych, dużych stronach i nie spowalniają czytania; szybkie przewracanie nie ma animacji
- Przy wyłączonych animacjach w systemie nic się nie rusza
- W wąskim oknie (390 px) lista i czytnik się nie rozjeżdżają

---

## Testing Strategy

- Playwright w `tests/test_reader.py` (systemowy Chrome), na sztucznych komiksach; bez sieci i bez Ollamy.
- Zrzuty ekranu tylko na sztucznych komiksach; prawdziwych stron nie otwieram ani nie fotografuję.
- Ręcznie: prawdziwa kolekcja i jedno prawdziwe tłumaczenie.

## Performance Considerations

Kolor serii liczony z miniatury zmniejszonej do kilkunastu pikseli, raz na grupę. Fale to najwyżej 32 ścieżki SVG, przerysowywane tylko po zmianie strony. Lista ma działać tak szybko jak dziś przy setkach komiksów.

## Migration Notes

Ciasteczka `inkshift` i `inkshift-folds` bez zmian.

## References

- Kierunek: `context/changes/reader-redesign/change.md`, szkice `mockups/`
- Fakty o produkcie: `PRODUCT.md`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles.

### Phase 1: Fundament

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — 1a1894d
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 1a1894d
- [x] 1.3 Każdy dołączony font ma znaki ąćęłńóśźż i ĄĆĘŁŃÓŚŹŻ (jednorazowo: `uv run --with fonttools`) — 1a1894d

#### Manual

- [x] 1.4 Na prawdziwej kolekcji lista, czytnik, foldery, siatka, ściąga i raport mają nową paletę i fonty, a polskie znaki wyglądają dobrze — 1a1894d
- [x] 1.5 Fokus klawiaturą (Tab) jest wszędzie widoczny — 1a1894d

### Phase 2: Lista

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — bb2ac96
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — bb2ac96

#### Manual

- [x] 2.3 Góra listy pokazuje ostatnio czytany komiks, a „Czytaj dalej” otwiera go na właściwej stronie; długie tytuły z kolekcji wyglądają dobrze — bb2ac96
- [x] 2.4 Kolory pasków serii pasują do okładek i są widoczne, a PL i EN widać na pierwszy rzut oka — bb2ac96
- [x] 2.5 Przy prawdziwym tłumaczeniu fale przybywają strona po stronie, a „Przerwij” działa — bb2ac96
- [x] 2.6 Przy dużej kolekcji lista nie zwalnia w porównaniu z obecną — bb2ac96

### Phase 3: Czytnik

#### Automated

- [x] 3.1 Wszystkie testy przechodzą: `uv run pytest` — 5e173c1
- [x] 3.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 5e173c1

#### Manual

- [x] 3.3 Na prawdziwym komiksie pasek, przełącznik i raport są czytelne i nie przeszkadzają w czytaniu wieczorem — 5e173c1
- [x] 3.4 Suwak pokazuje, gdzie są uwagi, a podgląd i przeciąganie działają — 5e173c1
- [x] 3.5 Karta końca, siatka stron i ściąga wyglądają spójnie z resztą — 5e173c1

### Phase 4: Ruch i dokumentacja

#### Automated

- [x] 4.1 Wszystkie testy przechodzą: `uv run pytest` — 390d0da
- [x] 4.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 390d0da

#### Manual

- [x] 4.3 Przewracanie i przejście do czytnika są płynne na prawdziwych, dużych stronach i nie spowalniają czytania; szybkie przewracanie nie ma animacji — 390d0da
- [x] 4.4 Przy wyłączonych animacjach w systemie nic się nie rusza — 390d0da
- [x] 4.5 W wąskim oknie (390 px) lista i czytnik się nie rozjeżdżają — 390d0da
