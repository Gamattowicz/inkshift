# Odczyt tekstu z dymków (S-01) Implementation Plan

## Overview

Komenda `inkshift plik.cbz` odczytuje angielski tekst z dymków i ramek narratora i wypisuje go strona po stronie, z postępem i podsumowaniem problemów. Wszystko działa lokalnie i za darmo. To pierwszy etap roadmapy: sprawdza najmniej pewną część produktu i daje następnemu etapowi (S-02) tekst razem z położeniem dymków.

## Current State Analysis

- `src/inkshift/__init__.py` zawiera tylko `main()` z powitaniem. Nie ma testów ani zależności uruchomieniowych (`pyproject.toml`).
- Punkt wejścia `inkshift = "inkshift:main"` już istnieje i zostaje bez zmian.
- Komputer użytkownika: 16 wątków CPU i RTX 5070 Ti. Karta nie jest potrzebna, bo próba na samym CPU była wystarczająco szybka.

## Desired End State

Użytkownik uruchamia `uv run inkshift komiks.cbz` i widzi kolejne strony z tekstem dymków w przybliżonej kolejności czytania. Niepewne odczyty są oznaczone, a na końcu jest podsumowanie. Oryginalny plik się nie zmienia. Na prawdziwym komiksie co najmniej 9 z 10 dymków ma w pełni zrozumiały tekst.

### Key Discoveries:

Próba z 2026-12-26 objęła 7 stron i 70 pól tekstowych: Pepper&Carrot (CC BY) oraz skany z lat 40. z domeny publicznej, na CPU.

- **Wykrywanie:** model `ogkalu/comic-text-and-bubble-detector` (Apache 2.0, `detector.onnx`, 168 481 531 B) znalazł prawie wszystkie dymki. Klasy: 0 = dymek, 1 = tekst w dymku, 2 = tekst poza dymkiem. Ramki narratora zwykle trafiają do klasy 1.
- **Odczyt:** `rapidocr` 3.10.1 ma modele w paczce, więc niczego nie pobiera. Z ustawieniami domyślnymi pominął 5 z 70 pól, a z ustawieniami z tego planu żadnego.
- **Pewność:** próg 0,9 na najsłabszej linii oznaczył 11 z 70 pól i wyłapał większość poważnych błędów. Nie wyłapuje sklejonych słów ani fragmentów sąsiedniego dymku.
- **Nowoczesne strony 2481×3503:** 1 niepewny dymek z 18, ok. 1–2 s na stronę.
- **Podwójne wykrycia:** połączone dymki bywają wykryte jako całość i osobno, więc zwykłe porównanie nakładania (IoU) nie wystarcza.
- **Typy:** `onnxruntime` nie ma informacji o typach i mypy zgłasza `import-untyped`.

## What We're NOT Doing

- Tłumaczenia, zamalowywania dymków i zapisu nowego pliku (S-02).
- Plików CBR (S-03) i PDF (S-05). Dostają czytelny komunikat, że na razie działa tylko CBZ.
- Tekstu poza dymkami, czyli onomatopei i napisów na rysunku (klasa 2, PRD §Non-Goals).
- Odczytu w chmurze, obsługi karty graficznej, opcji konfiguracyjnych i zapisu wyniku do osobnego formatu.
- Wykrywania kadrów. Kolejność czytania jest przybliżona.

## Implementation Approach

Trzy małe pliki: `cbz.py` (strony), `bubbles.py` (model, wykrywanie, odczyt) i `__init__.py` (komenda). Strony są przetwarzane pojedynczo, bez rozpakowywania na dysk. Funkcja odczytu zwraca tekst razem z prostokątem w pikselach strony, bo S-02 będzie w tym miejscu malować.

## Critical Implementation Details

- **Ustawienia odczytu:** wycinek pola trzeba powiększyć 3× (Lanczos) z marginesem 6 px, a `RapidOCR` utworzyć z `params={"Det.limit_type": "max", "Det.limit_side_len": 2000}`. Bez tego limitu czytnik gubi całe dymki. Biały margines wokół wycinka w próbie pogarszał wynik.
- **Kolory:** detektor dostaje RGB, a RapidOCR oczekuje tablicy BGR.
- **Uszkodzone obrazy:** `Image.open` czyta tylko nagłówek, więc uszkodzenie wychodzi dopiero przy `load()`. Trzeba je wywołać w miejscu, które obsługuje błąd strony.

## Phase 1: Strony z pliku CBZ

### Overview

Aplikacja potrafi podać kolejne strony z pliku CBZ i wskazać uszkodzone.

### Changes Required:

#### 1. Zależności

**File**: `pyproject.toml`, `uv.lock`

**Intent**: Dodać biblioteki używane w tym etapie i w etapie 2, poleceniem `uv add pillow numpy onnxruntime rapidocr`.

**Contract**: Cztery wpisy w `dependencies`. Do tego wyjątek mypy `ignore_missing_imports` tylko dla `onnxruntime`.

#### 2. Czytanie stron

**File**: `src/inkshift/cbz.py`

**Intent**: Podawać strony po jednej, we właściwej kolejności, bez zmieniania pliku i bez wypakowywania na dysk.

**Contract**: `iter_pages(path: Path) -> Iterator[Page]`, gdzie `Page` ma pola `number`, `total`, `name` i `image: Image | None` (RGB; `None` = strona uszkodzona). Archiwum otwierane wyłącznie w trybie `"r"`. Kolejność naturalna (`2.jpg` przed `10.jpg`), także w podfolderach. Pomijane są pliki inne niż obrazy, pliki ukryte i `__MACOSX`. `CbzError` z komunikatem po polsku, gdy pliku nie ma, nie jest poprawnym CBZ albo nie zawiera obrazów; pliki `.cbr` i `.pdf` dostają osobny komunikat.

#### 3. Testy stron

**File**: `tests/test_cbz.py`

**Intent**: Sprawdzić reguły, których złamanie po cichu zepsułoby komiks.

**Contract**: Pliki CBZ tworzone w `tmp_path`. Przypadki: kolejność naturalna, pomijanie plików innych niż obrazy, ucięty obraz daje `image is None` bez przerwania reszty, niepoprawny plik daje `CbzError`, bajty oryginału bez zmian.

### Success Criteria:

#### Automated Verification:

- Testy stron przechodzą: `uv run pytest tests/test_cbz.py`
- Sprawdzanie typów przechodzi: `uv run mypy src`

---

## Phase 2: Dymki i odczyt tekstu

### Overview

Z obrazu strony powstaje uporządkowana lista dymków z tekstem, położeniem i pewnością odczytu.

### Changes Required:

#### 1. Pobranie modelu

**File**: `src/inkshift/bubbles.py`

**Intent**: Pobrać detektor raz, przy pierwszym użyciu, i nigdy nie użyć niepełnego lub podmienionego pliku.

**Contract**: `ensure_model() -> Path` zwraca `$XDG_CACHE_HOME/inkshift/detector.onnx` (domyślnie `~/.cache/inkshift/`). Pobieranie przez `urllib` do pliku tymczasowego w tym samym folderze, kontrola SHA-256, potem `os.replace`. Błąd sieci lub złej sumy daje `ModelError` z komunikatem po polsku i nie zostawia pliku. Przed pobraniem komunikat o rozmiarze na stderr. Adres jest przypięty do wersji:

```
https://huggingface.co/ogkalu/comic-text-and-bubble-detector/resolve/16e8a622f91fabc6b5b65c96d32d1183f8843546/detector.onnx
sha256 065744e91c0594ad8663aa8b870ce3fb27222942eded5a3cc388ce23421bd195
```

#### 2. Wykrywanie i kolejność

**File**: `src/inkshift/bubbles.py`

**Intent**: Znaleźć pola tekstu w dymkach i ramkach narratora, usunąć powtórzenia i ułożyć je w przybliżonej kolejności czytania.

**Contract**: Wejścia modelu: `images` (float32, 1×3×640×640, wartości 0–1, zwykłe przeskalowanie bez zachowania proporcji) i `orig_target_sizes` (int64, `[[szerokość, wysokość]]`). Wyjścia: `labels`, `boxes` (lewo, góra, prawo, dół w pikselach strony), `scores`. Zostaje klasa 1 z wynikiem powyżej 0,5. Usuwanie powtórzeń: od najwyższego wyniku, odrzucić pole, gdy część wspólna to co najmniej 70% mniejszego z dwóch pól. Kolejność: pole należy do bieżącego wiersza, gdy jego górna krawędź leży powyżej środka pierwszego pola w tym wierszu; w wierszu od lewej do prawej. Oba kroki to osobne funkcje na prostokątach, testowalne bez modelu. Przy kolejności komentarz `ponytail:` z ograniczeniem (nietypowe układy kadrów) i drogą rozbudowy (wykrywanie kadrów).

#### 3. Odczyt tekstu

**File**: `src/inkshift/bubbles.py`

**Intent**: Odczytać tekst każdego pola i uczciwie ocenić jego pewność.

**Contract**: `BubbleReader` ładuje oba modele raz; `read(image) -> list[Bubble]`. `Bubble` ma pola `box`, `text` (linie połączone spacją) i `confidence` (najniższy wynik linii, 0 przy braku tekstu) oraz właściwość `uncertain` (`confidence < 0.9`). Pole bez tekstu zostaje na liście z pustym `text`. Komunikaty RapidOCR są wyciszone.

#### 4. Testy dymków

**File**: `tests/test_bubbles.py`

**Intent**: Sprawdzić reguły bez pobierania 170 MB w testach.

**Contract**: Usuwanie powtórzeń (duże pole i dwa zawarte w nim), kolejność w wierszach, zła suma kontrolna daje `ModelError` i nie zostawia pliku (adres `file://` i podmienione stałe). Odczyt wycinka narysowanego przez Pillow (`ImageFont.load_default(size=36)`, „WHERE IS / THE CAPTAIN?”), sprawdzony w próbie.

### Success Criteria:

#### Automated Verification:

- Testy dymków przechodzą: `uv run pytest tests/test_bubbles.py`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Model pobiera się i przechodzi kontrolę sumy: `uv run python -c "from inkshift.bubbles import ensure_model; print(ensure_model())"`

---

## Phase 3: Komenda i sprawdzenie na prawdziwym komiksie

### Overview

Całość działa jedną komendą i jest oceniona na komiksie z kolekcji użytkownika.

### Changes Required:

#### 1. Komenda

**File**: `src/inkshift/__init__.py`

**Intent**: Połączyć strony i odczyt w jedną komendę, która stale pokazuje postęp i niczego nie pomija po cichu.

**Contract**: `argparse` z jednym argumentem: ścieżką do pliku. Komunikaty po polsku. Nagłówek `Strona 12/25` pojawia się przed przetworzeniem strony, z natychmiastowym opróżnieniem bufora; gdy stdout nie jest terminalem, także na stderr. Dymki są numerowane na stronie, niepewne mają znak `(?)`, a puste opis `[nieodczytany]`. Podsumowanie podaje liczbę dymków oraz listę niepewnych, nieodczytanych i uszkodzonych stron z numerami. Kody wyjścia: 0 = wszystkie strony przetworzone (także z niepewnymi dymkami), 1 = pominięto uszkodzone strony, 2 = nie da się zacząć (`CbzError`, `ModelError`, zły argument), bez śladu stosu.

#### 2. Test komendy

**File**: `tests/test_cli.py`

**Intent**: Sprawdzić wynik i kody wyjścia bez prawdziwych modeli.

**Contract**: Podmieniony `BubbleReader`. Przypadki: zwykły plik (0), jedna uszkodzona strona (1, strona w podsumowaniu), brak pliku (2), oznaczenie niepewnego i nieodczytanego dymku.

#### 3. Dokumentacja

**File**: `README.md`, `context/foundation/prd.md`, `context/foundation/roadmap.md`, `AGENTS.md`

**Intent**: Zapisać podjęte decyzje i usunąć zdania, które przestają być prawdą.

**Contract**: README: instalacja, użycie, jednorazowe pobranie ok. 170 MB, źródło i licencja modelu. PRD, FR-002: ramki narratora są traktowane jak zwykłe dymki. Roadmapa: rozstrzygnięte niewiadome S-01; odczyt lokalny, pytanie o zewnętrzną usługę zostaje tylko dla tłumaczenia. `AGENTS.md`: odczyt nie jest już nierozstrzygnięty, kod nie jest już szkieletem, testy istnieją.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Brak pliku kończy się kodem 2 i czytelnym komunikatem: `uv run inkshift nie-ma.cbz`

#### Manual Verification:

- Na prawdziwym komiksie CBZ co najmniej 9 z 10 dymków ma w pełni zrozumiały tekst
- Postęp jest widoczny przez cały czas pracy, a zeszyt ok. 25 stron kończy się w mniej niż 15 minut
- Plik z jedną uszkodzoną stroną: pozostałe strony są odczytane, a uszkodzona jest w podsumowaniu

**Implementation Note**: Po testach automatycznych zatrzymaj się i poproś użytkownika o sprawdzenie na prawdziwym komiksie. Wynik poniżej 9 z 10 wstrzymuje S-02 i wymaga decyzji użytkownika, np. o odczycie niepewnych dymków w chmurze.

---

## Testing Strategy

### Unit Tests:

- Strony: kolejność, filtrowanie, uszkodzenia, nietknięty oryginał.
- Dymki: powtórzenia, kolejność, kontrola pobranego pliku, odczyt narysowanego tekstu.

### Integration Tests:

- Komenda od argumentu do kodu wyjścia, z podmienionym czytnikiem.

### Manual Testing Steps:

1. Przygotuj angielski, nowoczesny komiks w CBZ. CBR trzeba wcześniej przepakować, bo jego obsługa dochodzi w S-03.
2. Uruchom `uv run inkshift <plik>.cbz`. Pierwsze uruchomienie pobiera model.
3. Wybierz kilka kolejnych stron z łącznie co najmniej 30 dymkami i ramkami. Policz na obrazie wszystkie, a potem te z w pełni zrozumiałym tekstem. Dymek niewykryty liczy się jako błąd.
4. Wynik to zrozumiałe / wszystkie; wymagane co najmniej 90%.
5. Podmień w kopii pliku jedną stronę na ucięty obraz i sprawdź podsumowanie oraz kod wyjścia (`echo $?` = 1).

## Performance Considerations

W próbie strona zajmowała ok. 1–2 s na CPU, więc zeszyt powinien zająć ok. minuty wobec limitu 15 minut z PRD. Osobna obsługa karty graficznej nie jest potrzebna.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-01)
- Wymagania: `context/foundation/prd.md` (US-01, FR-001, FR-002)
- Model: https://huggingface.co/ogkalu/comic-text-and-bubble-detector
- RapidOCR: https://github.com/RapidAI/RapidOCR

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Strony z pliku CBZ

#### Automated

- [x] 1.1 Testy stron przechodzą: `uv run pytest tests/test_cbz.py` — 421c57d
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 421c57d

### Phase 2: Dymki i odczyt tekstu

#### Automated

- [x] 2.1 Testy dymków przechodzą: `uv run pytest tests/test_bubbles.py` — 6ca296c
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 6ca296c
- [x] 2.3 Model pobiera się i przechodzi kontrolę sumy: `uv run python -c "from inkshift.bubbles import ensure_model; print(ensure_model())"` — 6ca296c

### Phase 3: Komenda i sprawdzenie na prawdziwym komiksie

#### Automated

- [x] 3.1 Wszystkie testy przechodzą: `uv run pytest` — 19f2f50
- [x] 3.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 19f2f50
- [x] 3.3 Brak pliku kończy się kodem 2 i czytelnym komunikatem: `uv run inkshift nie-ma.cbz` — 19f2f50

#### Manual

- [x] 3.4 Na prawdziwym komiksie CBZ co najmniej 9 z 10 dymków ma w pełni zrozumiały tekst — 19f2f50
- [x] 3.5 Postęp jest widoczny przez cały czas pracy, a zeszyt ok. 25 stron kończy się w mniej niż 15 minut — 19f2f50
- [x] 3.6 Plik z jedną uszkodzoną stroną: pozostałe strony są odczytane, a uszkodzona jest w podsumowaniu — 19f2f50
