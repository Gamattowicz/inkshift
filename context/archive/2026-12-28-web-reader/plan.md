# Czytnik w przeglądarce z przełącznikiem PL/EN (S-06) Implementation Plan

## Overview

Komenda `inkshift gui <folder>` uruchamia mały serwer na `127.0.0.1`. W przeglądarce widać listę komiksów z folderu, a otwarty komiks można czytać i jednym przyciskiem albo spacją przełączać między `-PL.cbz` a oryginałem.

## Current State Analysis

- Jest tylko komenda `inkshift <plik>.cbz` (`src/inkshift/__init__.py`, `main`). Nie ma serwera ani strony HTML.
- `iter_pages` (`src/inkshift/cbz.py`) ustala kolejność stron, ale dekoduje każdą z nich. Czytnik potrzebuje tylko wymiarów i oryginalnych bajtów jednej strony.
- `save_comic` zachowuje liczbę i kolejność stron, więc strona N oryginału odpowiada stronie N wyniku.
- `tech-stack.md` i `AGENTS.md` opisują narzędzie bez serwera.

## Desired End State

Po `uv run inkshift gui ~/komiksy` terminal wypisuje adres. Pod nim jest lista komiksów z folderu i podfolderów. Komiks otwiera się po polsku na ostatnio czytanej stronie, w widoku dwóch stron. Spacja albo przycisk pokazuje w tym samym miejscu oryginał, bez widocznego opóźnienia. Żaden plik na dysku się nie zmienia.

### Key Discoveries:

- Na komiksie z prób (30 stron) wszystkie pary stron z oryginału i `-PL (3)` mają zgodne nazwy bez rozszerzeń i te same wymiary.
- Odczyt samych nagłówków wszystkich stron trwa 0,03 s dla oryginału i 0,33 s dla wyniku, więc nie trzeba pamięci podręcznej na dysku.
- Strony mają do 4,0 MB w oryginale i do 6,6 MB w wyniku. Przełączanie będzie natychmiastowe tylko wtedy, gdy obie wersje są już wczytane.
- Strona 23 to gotowa rozkładówka w jednym obrazie (3975 × 3056). Reguła parowania daje tam: 20-21, 22, 23, 24-25, …, 28-29, 30.

## What We're NOT Doing

- Tłumaczenia, postępu i raportu w przeglądarce (S-07).
- CBR i PDF (S-03, S-05). Czytnik korzysta z `cbz.py`, więc obsłuży je, gdy tam się pojawią.
- Przełączania pojedynczych dymków, edycji tekstu, usuwania i zmiany nazw plików.
- Ciągłego przewijania i dowolnego przybliżania. Większy obraz daje widok „szerokość okna”.
- Miniatur, wyszukiwarki, ustawień, dostępu z innych urządzeń.
- Nowych zależności, frameworka i kroku budowania frontendu.

## Implementation Approach

Serwer to `ThreadingHTTPServer` z biblioteki standardowej, a interfejs to jeden plik HTML z CSS i JavaScriptem w środku. Lista, parowanie wersji i układ stron powstają w Pythonie, żeby sprawdzał je pytest; JavaScript tylko wyświetla wynik. Najpierw serwer z testami, potem strona.

## Critical Implementation Details

- **Bezpieczeństwo:** serwer słucha tylko na `127.0.0.1` i odrzuca żądania z nagłówkiem `Host` innym niż `127.0.0.1:<port>` lub `localhost:<port>`. Bez tego obca strona w przeglądarce mogłaby przez podmianę DNS czytać komiksy. Ścieżka z żądania musi być na liście komiksów; nigdy nie jest doklejana do folderu.
- **Stały port:** ostatnia strona jest w `localStorage`, które zależy od adresu z portem. Losowy port kasowałby pamięć po każdym uruchomieniu.
- **Przełączanie:** obie wersje widocznych stron leżą w DOM jedna na drugiej i są zdekodowane, a przełącznik zmienia tylko widoczność. Dzięki temu zostaje też pozycja przewijania.

## Phase 1: Serwer i dane

### Overview

Działa `inkshift gui <folder>`, a serwer podaje listę komiksów, układ stron i obrazy.

### Changes Required:

#### 1. Pojedyncza strona i wymiary

**File**: `src/inkshift/cbz.py`

**Intent**: Dać czytnikowi strony bez dekodowania całego komiksu i bez drugiej definicji kolejności stron.

**Contract**:
- Otwieranie archiwum z posortowaną listą stron jest wydzielone z `iter_pages` i wspólne. Komunikaty i zachowanie `iter_pages` się nie zmieniają.
- `page_sizes(path: Path) -> list[tuple[int, int] | None]`: wymiary z nagłówków; `None` dla strony, której nie da się odczytać.
- `read_page(path: Path, number: int) -> tuple[str, bytes]`: rozszerzenie i niezmienione bajty strony. TIFF, którego przeglądarki zwykle nie pokazują, przechodzi przez `_to_rgb` i `encode_page`. Zły numer lub uszkodzona strona to `CbzError`.

#### 2. Serwer

**File**: `src/inkshift/web.py` (nowy)

**Intent**: Podawać przeglądarce komiksy z jednego folderu, tylko do odczytu.

**Contract**:
- **Lista:** pliki `.cbz` z folderu i podfolderów, w naturalnej kolejności. `<tytuł>-PL.cbz` i `<tytuł>-PL (N).cbz` są przypisane do `<tytuł>.cbz` z tego samego folderu; przy kilku wygrywa najnowsza data zmiany. Wersja PL bez oryginału jest osobną pozycją, tylko po polsku.
- **Układ:** `page_views(sizes) -> list[list[int]]`. Strona 1 sama, dalej pary; strona szersza niż wyższa sama, a parowanie rusza od następnej. Strona bez wymiarów liczy się jak zwykła.
- **Adresy (tylko GET):** `/` to strona HTML; `/api/comics` to lista; `/api/comic?path=…` podaje liczbę stron, układ dwóch stron i dostępne wersje; `/page?path=…&lang=pl|en&number=N` zwraca obraz z właściwym `Content-Type` i `X-Content-Type-Options: nosniff`.
- **Różna liczba stron** w obu wersjach: przełącznik jest niedostępny, a odpowiedź podaje powód. Czytana jest wersja polska.
- **Błędy:** nieznana ścieżka lub strona to 404, zły `Host` to 403, zły parametr to 400. Treść po polsku. Przerwane połączenie przeglądarki nie wypisuje śladu błędu.

#### 3. Komenda

**File**: `src/inkshift/__init__.py`

**Intent**: Uruchamiać czytnik bez zmiany obecnej komendy.

**Contract**: `inkshift gui [folder]`, domyślnie bieżący folder, port 8765. Wypisuje adres i działa do Ctrl+C (kod 0). Brak folderu lub zajęty port to komunikat i kod 2. `inkshift <plik>.cbz` działa jak dotąd. Czytnik nie ładuje modeli i nie wymaga Ollamy. Przeglądarka nie otwiera się sama: w tym WSL Python wybrałby Chrome z Linuksa, a nie przeglądarkę Windows.

#### 4. Testy

**File**: `tests/test_web.py` (nowy), `tests/test_cbz.py`, `tests/test_cli.py`

**Intent**: Sprawdzić reguły i granice zaufania na prawdziwym serwerze na wolnym porcie.

**Contract**:
- Układ: zwykłe strony, szeroka strona po nieparzystej i po parzystej, szeroka pierwsza, jedna strona, strona bez wymiarów.
- Lista: podfoldery, najnowsza z kilku wersji PL, PL bez oryginału.
- Strona N po polsku i po angielsku zwraca bajty z właściwego pliku. TIFF wraca jako WebP.
- Ścieżka spoza folderu (`../`, bezwzględna) daje 404, zły `Host` daje 403.
- Różna liczba stron wyłącza przełącznik.
- Pliki w folderze są po żądaniach bez zmian.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Brak folderu kończy się kodem 2: `uv run inkshift gui nie-ma`

#### Manual Verification:

- Adres wypisany przez `uv run inkshift gui <folder>` otwiera się w przeglądarce Windows, a `/api/comics` pokazuje komiks z prób z wersją `-PL (3)`

**Implementation Note**: W tej fazie `/` może zwracać prostą stronę zastępczą. Po testach automatycznych zatrzymaj się i poczekaj na potwierdzenie użytkownika.

---

## Phase 2: Czytnik

### Overview

Lista i czytnik w przeglądarce, z trzema widokami, przełącznikiem PL/EN i pamięcią strony.

### Changes Required:

#### 1. Strona

**File**: `src/inkshift/reader.html` (nowy)

**Intent**: Wygodne czytanie, w którym komiks zajmuje prawie cały ekran.

**Contract**:
- **Lista:** tytuł, podfolder i oznaczenie, czy jest polska wersja. Pusty folder ma zrozumiały komunikat.
- **Widoki:** „Dwie strony” (domyślny, strony stykają się pośrodku), „Jedna strona”, „Szerokość okna” (jedna strona, przewijanie w dół). Dwa pierwsze mieszczą całość w oknie. Zmiana widoku zostaje na tej samej stronie, a wybór jest pamiętany.
- **Przełącznik:** przycisk i spacja. Zmienia wszystkie widoczne strony i zawsze pokazuje, która wersja jest na ekranie. Komiks otwiera się po polsku. Przejście na inną stronę zachowuje wybraną wersję. Gdy jest jedna wersja, przycisk jest nieaktywny i podaje powód.
- **Nawigacja:** strzałki w lewo i prawo oraz przyciski. Widać numer, np. „2–3 / 30”. Powrót do listy.
- **Wczytywanie:** obie wersje bieżącego widoku, potem obie wersje następnego i poprzedniego. Dalsze obrazy są zwalniane.
- **Pamięć:** `localStorage` trzyma numer strony dla każdej ścieżki komiksu, a nie numer widoku. Numer większy niż liczba stron jest przycinany.
- **Błędy:** strona, której nie da się pokazać, ma w swoim miejscu komunikat z numerem, a reszta działa.
- **Dostępność:** prawdziwe przyciski z etykietami, widoczny fokus, `lang="pl"`, kontrast tekstu co najmniej 4,5:1. Spacja nie uruchamia przy okazji przycisku z fokusem.
- Nazwy plików trafiają na stronę przez `textContent`, nie `innerHTML`. Nic nie jest pobierane z internetu.

#### 2. Dokumentacja

**File**: `README.md`, `AGENTS.md`, `context/foundation/tech-stack.md`

**Intent**: Opisać czytnik i usunąć nieaktualne stwierdzenie, że serwer nie jest potrzebny.

**Contract**: README: uruchomienie, klawisze, trzy widoki. AGENTS.md: komenda oraz `web.py` i `reader.html` w strukturze. tech-stack.md: lokalny serwer z biblioteki standardowej; FastAPI nadal odrzucone.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Zbudowana paczka zawiera `reader.html`: `uv build --wheel -o <folder tymczasowy>` i lista plików w paczce

#### Manual Verification:

- W widoku dwóch stron kolejność na komiksie z prób to 1, 2-3, …, 20-21, 22, 23, 24-25, …, 30
- Spacja i przycisk przełączają obie widoczne strony bez mignięcia i przesunięcia obrazu
- W „Szerokość okna” przełączenie zachowuje miejsce przewinięcia
- Po zamknięciu karty i ponownym uruchomieniu serwera komiks otwiera się na ostatniej stronie
- Czytanie i przełączanie jest dla użytkownika wygodne

**Implementation Note**: Stron prawdziwego komiksu nie otwieraj ani nie rób im zrzutów; wygląd sprawdzaj na sztucznym komiksie, a prawdziwy ogląda użytkownik.

---

## Testing Strategy

### Unit Tests:

- `page_views`, przypisanie wersji PL, `page_sizes`, `read_page`.

### Integration Tests:

- Serwer na wolnym porcie lokalnym: lista, układ, obrazy, 400, 403 i 404. Bez internetu i modeli.

### Manual Testing Steps:

1. Uruchom `uv run inkshift gui .` w folderze projektu i otwórz wypisany adres.
2. Przejdź cały komiks strzałkami w widoku dwóch stron.
3. Na kilku stronach, w tym na rozkładówce 23, przełącz PL/EN w każdym z trzech widoków.
4. Zamknij kartę i serwer, uruchom ponownie, sprawdź ostatnią stronę.

## Performance Considerations

W pamięci przeglądarki są najwyżej trzy widoki w dwóch wersjach, czyli do 12 obrazów. Lista jest czytana z dysku przy każdym otwarciu; przy bardzo dużej kolekcji można ją zapamiętać, gdy okaże się wolna.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-06)
- Wymagania: `context/foundation/prd.md` (US-02, FR-007, FR-008)
- Kod: `src/inkshift/cbz.py` (`iter_pages`, `encode_page`, `save_comic`), `src/inkshift/__init__.py` (`main`)

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Serwer i dane

#### Automated

- [x] 1.1 Wszystkie testy przechodzą: `uv run pytest` — 23e54ee
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 23e54ee
- [x] 1.3 Brak folderu kończy się kodem 2: `uv run inkshift gui nie-ma` — 23e54ee

#### Manual

- [x] 1.4 Adres wypisany przez `uv run inkshift gui <folder>` otwiera się w przeglądarce Windows, a `/api/comics` pokazuje komiks z prób z wersją `-PL (3)` — 23e54ee

### Phase 2: Czytnik

#### Automated

- [x] 2.1 Wszystkie testy przechodzą: `uv run pytest` — 0e471a1
- [x] 2.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 0e471a1
- [x] 2.3 Zbudowana paczka zawiera `reader.html`: `uv build --wheel -o <folder tymczasowy>` i lista plików w paczce — 0e471a1

#### Manual

- [x] 2.4 W widoku dwóch stron kolejność na komiksie z prób to 1, 2-3, …, 20-21, 22, 23, 24-25, …, 30 — 0e471a1
- [x] 2.5 Spacja i przycisk przełączają obie widoczne strony bez mignięcia i przesunięcia obrazu — 0e471a1
- [x] 2.6 W „Szerokość okna” przełączenie zachowuje miejsce przewinięcia — 0e471a1
- [x] 2.7 Po zamknięciu karty i ponownym uruchomieniu serwera komiks otwiera się na ostatniej stronie — 0e471a1
- [x] 2.8 Czytanie i przełączanie jest dla użytkownika wygodne — 0e471a1
