# Próg czytelności i kontury (S-04) Implementation Plan

## Overview

Polski tekst w dymku nie dotyka już konturu ani rysunku, a próg „bardzo małego tekstu” jest ustalony na urządzeniu użytkownika zamiast tymczasowego 1/140 wysokości strony. Dymki, w których nie da się tego osiągnąć, trafiają do raportu.

## Current State Analysis

- `paint_page` w `src/inkshift/paint.py:103` zamalowuje litery, a potem wpisuje polski tekst wyśrodkowany w prostokątnym polu tekstu z detektora (`bubble.box`). Zwraca `(strona, dymki z małym tekstem)`.
- Rozmiar wybiera `_largest_size` (`paint.py:79`) tylko z prostokąta: wiersze łamane na pełną szerokość pola. Górna granica to `max(rozmiar angielskiego, próg)` (`paint.py:123`).
- `_find_letters` (`paint.py:40`) wylicza już maskę `kept`: plamy dotykające brzegu wycinka, czyli kontur dymku i rysunek. Nie jest zwracana.
- Próg to `MIN_FONT_SHARE = 1 / 140` wysokości strony (`paint.py:19`), z komentarzem `ponytail:`, że ustala go S-04.
- Raport w `src/inkshift/__init__.py` ma listy: nieodczytane, nieprzetłumaczone, niepewny odczyt, bardzo mały tekst, uszkodzone strony, powtórzona nazwa.

## Desired End State

Na komiksie z próby S-02 żaden dymek spoza pozycji raportu „Tekst dotyka konturu” nie ma polskich liter stykających się z konturem ani z rysunkiem. Typowe dymki mają tekst tej samej wielkości co dziś. Próg czytelności jest stałą wybraną przez użytkownika na stronie próbnej oglądanej w jego czytniku.

### Key Discoveries:

- W próbie z S-02 litery dotykały konturu w 33 z 224 dymków. Sposób liczenia nie został zapisany, więc punkt odniesienia trzeba policzyć od nowa tym samym skryptem na wyniku z S-02.
- Tylko 1 z 224 dymków miał tekst poniżej 22 px na stronie o wysokości 3056 px, więc prawdziwych małych dymków jest za mało, żeby na nich ustalić próg.
- Przyczyna styku: najdłuższe wiersze wypełniają całą szerokość prostokątnego pola, a dymki są zaokrąglone, więc rogi pola leżą przy konturze.
- Użytkownik czyta z całą stroną dopasowaną do ekranu, więc próg zostaje ułamkiem wysokości strony.

## What We're NOT Doing

- Tekstu w całym wnętrzu dymku (ramka dymku z detektora, wypełnianie tła) i łamania wierszy pod kształt dymku.
- Przesuwania tekstu poza środek pola.
- Progu z linii poleceń lub z pliku ustawień.
- Odstępu od konturu większego niż brak styku (wybór użytkownika: „byle nie dotykał”).
- Dymków niewykrytych przez detektor, onomatopei, tekstu na tle rysunku.
- Pokazywania stron komiksu asystentowi: skrypty wypisują tylko liczby, oględziny robi użytkownik.

## Implementation Approach

Najpierw próg, bo od niego zależy reguła dla dymków bez miejsca. Strona próbna powstaje jednorazowym skryptem w folderze zmiany. Potem w `paint.py` każdy kandydat (rozmiar, szerokość łamania) jest sprawdzany przez narysowanie tekstu w masce wycinka i test styku z `kept`. Ostatnia faza ocenia wynik skryptem liczącym styki na prawdziwym komiksie i oględzinami.

## Critical Implementation Details

- **Maska konturu z oryginału:** `kept` każdego dymku trzeba zapamiętać w pierwszym przebiegu (zamalowanie), na wycinku oryginalnej strony. Na zamalowanej stronie są już polskie litery sąsiadów, które nie są konturem.
- **Jedna definicja styku:** styk jest sprawdzany na ostatecznie wpisanym tekście. Dzięki temu dymek zgłoszony jako bardzo mały może też trafić do „dotyka konturu”, a raport nie zależy od tego, którą drogą wybrano rozmiar.

## Phase 1: Próg czytelności

### Overview

Użytkownik ogląda w swoim czytniku stronę z polskim tekstem w kilku rozmiarach i wybiera najmniejszy wygodny. Ten ułamek wysokości strony staje się progiem.

### Changes Required:

#### 1. Strona próbna

**File**: `context/changes/text-fit-and-report/sample_sizes.py`

**Intent**: Pokazać tekst w kolejnych rozmiarach na stronie tej samej wielkości co strony komiksu użytkownika, bez dotykania samego komiksu.

**Contract**: `uv run python context/changes/text-fit-and-report/sample_sizes.py <komiks>.cbz <wyjście>.cbz`.
- Wymiary bierze z pierwszej czytelnej strony (`iter_pages`). Wejścia nie zmienia, a gdy `<wyjście>` istnieje, kończy się błędem.
- Jedna biała strona, a na niej dymki (zaokrąglone, z czarnym konturem) z tym samym polskim zdaniem z ogonkami, wielkimi literami, fontem Comic Neue Bold.
- Rozmiary: wysokość strony × 1/200, 1/180, 1/160, 1/140, 1/120, 1/100. Przy każdym dymku duży podpis z ułamkiem i rozmiarem w px.
- Skrypt jednorazowy: nie trafia do pakietu, nie ma testów.

#### 2. Próg

**File**: `src/inkshift/paint.py`

**Intent**: Zastąpić tymczasowy próg wybranym przez użytkownika.

**Contract**: `MIN_FONT_SHARE = 1 / <N>` według wyboru. Komentarz `ponytail:` znika, a nowy podaje, skąd wartość (strona próbna, cała strona na ekranie, data).

#### 3. Dokumentacja

**File**: `README.md`, `context/foundation/roadmap.md`

**Intent**: Zapisać, co znaczy „bardzo mały tekst”, i zamknąć pytanie z roadmapy.

**Contract**: README: opis pozycji „Bardzo mały tekst” podaje próg jako ułamek wysokości strony. Roadmapa, S-04: pytanie „Jaki najmniejszy rozmiar tekstu jest jeszcze czytelny?” rozstrzygnięte z wartością.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Strona próbna otwiera się w czytniku użytkownika i ma 6 opisanych rozmiarów
- Użytkownik wybrał próg, a `MIN_FONT_SHARE` ma tę wartość

**Implementation Note**: Po utworzeniu strony próbnej zatrzymaj się i poczekaj, aż użytkownik poda wybrany rozmiar. Strony nie otwieraj ani nie oceniaj sam.

---

## Phase 2: Tekst z dala od konturu

### Overview

Polski tekst jest układany tak, żeby żadna litera nie stykała się z konturem ani z rysunkiem w wycinku. Węższe łamanie ma pierwszeństwo przed mniejszym fontem. Dymki, w których się nie da, są zgłaszane.

### Changes Required:

#### 1. Dopasowanie tekstu

**File**: `src/inkshift/paint.py`

**Intent**: Wybierać największy rozmiar, przy którym tekst mieści się w polu i nie dotyka konturu, zanim font zostanie zmniejszony.

**Contract**:
- **Maska konturu:** `_find_letters` zwraca też `kept` (kontur i rysunek wycinka). `paint_page` zapamiętuje ją dla każdego dymku w pierwszym przebiegu.
- **Styk:** litera dotyka konturu, gdy któryś z jej pikseli leży na pikselu `kept` albo obok niego, w tym po skosie. To `kept` poszerzone elementem 3×3.
- **Kandydaci:** rozmiary od górnej granicy (`max(rozmiar angielskiego, próg)`, jak dziś) w dół. Dla każdego rozmiaru szerokości łamania od pełnej szerokości pola w dół, np. 100%, 90%, 80%, 70%, 60%. Wiersze zawsze wyśrodkowane w polu, w tym samym układzie co `_write`.
- **Wybór:** pierwszy kandydat (największy rozmiar, przy nim najszersze łamanie), który mieści się w prostokącie pola i nie ma styku, o ile rozmiar jest nie mniejszy niż próg.
- **Brak takiego kandydata:** tekst jest układany jak dziś (największy rozmiar mieszczący się w prostokącie przy pełnej szerokości, pod tę samą górną granicę, a poniżej progu dalej w dół, aż się zmieści).
- **Zgłoszenia:** `paint_page(image, texts) -> tuple[Image.Image, list[Bubble], list[Bubble]]` zwraca `(strona, mały tekst, styk z konturem)`. Styk jest sprawdzany na ostatecznie wpisanym tekście.

#### 2. Raport

**File**: `src/inkshift/__init__.py`, `README.md`

**Intent**: Pokazać dymki, w których tekst dotyka konturu, żeby użytkownik wiedział, co obejrzeć.

**Contract**: Nowa lista „Tekst dotyka konturu” z `strona N, dymek M`, po „Bardzo mały tekst”. README opisuje tę pozycję.

#### 3. Testy

**File**: `tests/test_paint.py`, `tests/test_cli.py`

**Intent**: Sprawdzić regułę bez prawdziwego komiksu.

**Contract**:
- Owalny dymek z polem na całą ramkę owalu i tekstem, który przy pełnej szerokości dotykałby konturu: żaden piksel polskiego tekstu nie styka się z konturem, rozmiar nie spada poniżej progu, dymek nie jest zgłoszony.
- Kontur przecinający środek pola: dymek w liście styku.
- Dotychczasowe testy zostają.
- `test_every_problem_is_reported` obejmuje nową pozycję.

#### 4. Ocena na prawdziwym komiksie

**File**: `context/changes/text-fit-and-report/count_touching.py`

**Intent**: Policzyć styki tak samo przed zmianą i po niej, bez pokazywania stron komukolwiek.

**Contract**: `uv run python context/changes/text-fit-and-report/count_touching.py <oryginał>.cbz <wynik>.cbz`.
- Strony paruje po kolejności z `iter_pages` i pomija strony skopiowane bez zmian.
- Na oryginale wykrywa pola tekstu detektorem z `BubbleReader`, bez OCR, i liczy `kept` przez `_find_letters`.
- Na wyniku za litery uznaje piksele zmienione względem oryginału i różne od tła wycinka.
- Wypisuje liczbę dymków, liczbę dymków ze stykiem i ich numery (strona, dymek). Nie wypisuje tekstu ani obrazów.
- Skrypt jednorazowy, bez testów.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Brak pliku nadal kończy się kodem 2: `uv run inkshift nie-ma.cbz`

#### Manual Verification:

- Skrypt na wyniku z S-02 podaje punkt odniesienia (oczekiwane ok. 33 z 224)
- Na nowym wyniku dla tego samego komiksu skrypt nie znajduje styku poza dymkami z pozycji „Tekst dotyka konturu”
- Użytkownik obejrzał co najmniej 5 stron, w tym ciemne i kolorowe dymki: litery nie dotykają konturów, a tekst w typowych dymkach nie jest wyraźnie mniejszy niż w wyniku z S-02
- Zeszyt nadal kończy się w mniej niż 15 minut (w S-02: 6 min 11 s)

**Implementation Note**: Skrypt liczący uruchamia się lokalnie i wypisuje same liczby; wyników stron nie otwieraj. Po testach automatycznych zatrzymaj się i poczekaj na oględziny użytkownika.

---

## Testing Strategy

### Unit Tests:

- Owalny dymek: brak styku i rozmiar co najmniej progu.
- Kontur w środku pola: zgłoszenie styku.
- Dotychczasowe: tylko litery się zmieniają, kolory, za długi tekst, puste tłumaczenie, krótkie tłumaczenie nie rośnie, polskie znaki.

### Integration Tests:

- Komenda z podmienionymi modelami pokazuje nową pozycję raportu.

### Manual Testing Steps:

1. Uruchom `sample_sizes.py` na swoim komiksie, obejrzyj stronę próbną w czytniku i podaj najmniejszy wygodny rozmiar.
2. Uruchom `count_touching.py` na oryginale i wyniku z S-02, zapisz liczbę.
3. Uruchom `uv run inkshift <komiks>.cbz` i zmierz czas.
4. Uruchom `count_touching.py` na oryginale i nowym wyniku; porównaj z listą „Tekst dotyka konturu”.
5. Obejrzyj co najmniej 5 stron, w tym ciemne i kolorowe dymki.

## Performance Considerations

Każdy kandydat to narysowanie tekstu w masce wycinka (rzędu milisekund). Przy ok. 30 rozmiarach i 5 szerokościach to do ok. 150 prób na dymek, ale zwykle pierwszy albo drugi rozmiar już pasuje. Przy ok. 8 dymkach na stronę i 30 stronach to dodatkowe sekundy, nie minuty, wobec 6 min 11 s w S-02 i limitu 15 minut.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-04)
- Wymagania: `context/foundation/prd.md` (FR-004, FR-006)
- Poprzedni etap: `context/archive/2026-12-26-polish-cbz-output/plan.md`
- Kod: `src/inkshift/paint.py:40` (`_find_letters`), `:79` (`_largest_size`), `:103` (`paint_page`)

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Próg czytelności

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — 014c585
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 014c585

#### Manual

- [x] 1.3 Strona próbna otwiera się w czytniku użytkownika i ma 6 opisanych rozmiarów — 014c585
- [x] 1.4 Użytkownik wybrał próg, a `MIN_FONT_SHARE` ma tę wartość — 014c585

### Phase 2: Tekst z dala od konturu

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — f03fc85
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — f03fc85
- [x] 2.3 Brak pliku nadal kończy się kodem 2: `uv run inkshift nie-ma.cbz` — f03fc85

#### Manual

- [x] 2.4 Skrypt na wyniku z S-02 podaje punkt odniesienia (oczekiwane ok. 33 z 224) — f03fc85
- [x] 2.5 Na nowym wyniku dla tego samego komiksu skrypt nie znajduje styku poza dymkami z pozycji „Tekst dotyka konturu” — f03fc85
- [x] 2.6 Użytkownik obejrzał co najmniej 5 stron, w tym ciemne i kolorowe dymki: litery nie dotykają konturów, a tekst w typowych dymkach nie jest wyraźnie mniejszy niż w wyniku z S-02 — f03fc85
- [x] 2.7 Zeszyt nadal kończy się w mniej niż 15 minut (w S-02: 6 min 11 s) — f03fc85
