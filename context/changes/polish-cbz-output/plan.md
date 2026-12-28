# Polski CBZ z podmienionymi dymkami (S-02) Implementation Plan

## Overview

Komenda `inkshift plik.cbz` tłumaczy dymki lokalnym modelem, zamalowuje angielski tekst, wpisuje polski i zapisuje obok nowy plik `<tytuł>-PL.cbz`. Oryginał zostaje nietknięty, a ani strony, ani tekst nie opuszczają komputera. To główne kryterium sukcesu z PRD, na razie dla wejścia CBZ.

## Current State Analysis

- `BubbleReader.read(image)` w `src/inkshift/bubbles.py` zwraca dymki z polem (`box`), tekstem i pewnością, w przybliżonej kolejności czytania.
- `iter_pages(path)` w `src/inkshift/cbz.py` podaje strony po jednej jako RGB; uszkodzona strona ma `image is None`. Nie ma żadnego zapisu.
- `_read_comic` w `src/inkshift/__init__.py` wypisuje angielski tekst i podsumowanie. Kody wyjścia: 0, 1 (uszkodzone strony), 2 (nie da się zacząć).
- Ollama nie jest zainstalowana. Komputer ma RTX 5070 Ti (16 GB), a WSL działa z systemd.

## Desired End State

`uv run inkshift komiks.cbz` pokazuje postęp strona po stronie, tworzy obok `komiks-PL.cbz` z kompletem stron w tej samej kolejności i kończy raportem dymków wymagających uwagi. Poza dymkami każdy piksel zmienionej strony jest taki sam jak w oryginale, a pozostałe strony są skopiowane bajt w bajt. Na prawdziwym komiksie co najmniej 9 z 10 dymków ma poprawne i naturalne tłumaczenie.

### Key Discoveries:

Próby z 2026-12-26 i 2026-12-27 na prawdziwym zeszycie (30 stron, 229 dymków, 225 z tekstem, ok. 11 200 znaków) oraz na Pepper&Carrot:

- **Modele:** finaliści to `SpeakLeash/bielik-11b-v3.2-instruct:Q8_0` i `gemma4:12b-it-q8_0` (po ok. 12 GB). Przetłumaczyły cały zeszyt w 141 s i 118 s, bez brakujących dymków, w całości na karcie (zajęte ok. 14,3 z 16 GB). Pierwsze ładowanie modelu trwało do ok. 2 minut. Odpadły: Bielik v3.0 (wymyślał słowa), `gemma4:26b` (wolniejszy i nie lepszy) i `translategemma:12b` (mylił znaczenia).
- **Przekleństwa:** zakaz dodawania wulgaryzmów łagodził też te z oryginału („Oh, shit” jako „O, kurczę”). Reguła ze skalą siły to poprawiła, ale oba modele nadal czasem łagodzą („shut the fuck up” u Bielika jako „zamknij się”).
- **Komplet odpowiedzi:** schemat JSON z numerem każdego dymku w `required` sprawił, że żaden model nie zgubił dymku.
- **Długość:** polski tekst ma średnio tę samą długość co angielski (1,01–1,03). Font zmniejsza się zwykle o 0–25%, najgorzej o 35%. Poniżej 22 px na stronie o wysokości 3056 px był 1 dymek z 224.
- **Zamalowanie:** usuwanie tylko tych plam, które nie dotykają brzegu wycinka, zostawia kontur dymka. Po zamalowaniu czytnik nie znalazł w żadnym dymku 2 lub więcej znaków.
- **Kolory:** 188 dymków ma białe tło, 25 ciemne, 16 kolorowe, więc kolory tła i liter trzeba brać z dymka.
- **Format:** bezstratny WebP jest ok. 2,4 raza większy od oryginalnego JPEG i zapisuje się ok. 2 s na stronę; PNG jest 3,5 raza większy.
- **Font:** domyślny font Pillow nie ma polskich liter. Comic Neue Bold (OFL, 56 KB) ma komplet.

## What We're NOT Doing

- Wejścia CBR (S-03) i PDF (S-05).
- Ostatecznego progu czytelności i omijania konturów przez tekst (S-04). W próbie litery dotykały konturu w 33 z 224 dymków.
- Wykrywania dymków, których detektor nie znalazł: nie ma ich też w raporcie.
- Cenzurowania lub łagodzenia języka: przekleństwa mają zachować siłę oryginału.
- Tłumaczenia w chmurze, wyboru modelu z linii poleceń, podglądu i ręcznej korekty.
- Automatycznej instalacji Ollamy i pobierania modelu przez aplikację.
- Pilnowania limitu kosztu w kodzie: model lokalny nie ma opłat za zeszyt.

## Implementation Approach

Jeden przebieg, strona po stronie: odczyt → tłumaczenie → zamalowanie i wpisanie → zapamiętanie zmienionej strony. Na końcu powstaje cały plik. Dochodzą dwa pliki kodu: `translate.py` i `paint.py`; zapis trafia do istniejącego `cbz.py`. Tłumaczenie używa lokalnego API Ollamy przez `urllib`, bez nowej zależności.

## Critical Implementation Details

- **Prywatność:** adres Ollamy jest stały (`127.0.0.1:11434`), a otwieracz `urllib` ma pusty `ProxyHandler`. Bez tego ustawiony w systemie serwer pośredniczący mógłby dostać tekst komiksu.
- **Kolejność malowania:** najpierw zamalować wszystkie dymki na stronie, dopiero potem wpisywać teksty. Marginesy sąsiednich dymków mogą na siebie zachodzić, więc inaczej świeży polski tekst zostałby częściowo starty.
- **Prawa pliku:** `tempfile.NamedTemporaryFile` daje plik z prawami 0600, które przeszłyby na wynik. Użyć `TemporaryDirectory(dir=folder)` i zwykłego pliku w środku, jak w `ensure_model`.

## Phase 1: Lokalne tłumaczenie

### Overview

Z listy angielskich tekstów jednej strony powstaje lista polskich, z kontekstem poprzedniej strony.

### Changes Required:

#### 1. Model

**File**: `src/inkshift/translate.py`

**Intent**: Użyć Bielika v3.2, wybranego przez użytkownika 2026-12-27 po porównaniu z Gemmą 4 12B na własnym komiksie.

**Contract**: Stała `MODEL = "SpeakLeash/bielik-11b-v3.2-instruct:Q8_0"`. Model jest już pobrany do Ollamy użytkownika.

#### 2. Tłumacz

**File**: `src/inkshift/translate.py`

**Intent**: Tłumaczyć stronę jednym zapytaniem, żeby model widział rozmowę, a błąd jednej strony nie psuł reszty.

**Contract**: `Translator()` sprawdza przez `GET /api/tags`, czy Ollama działa i ma model. Jeśli nie, zgłasza `TranslatorError` z komunikatem po polsku i dokładną komendą (instalacja z ollama.com albo `ollama pull <MODEL>`). `translate(texts: Sequence[str]) -> list[str]` zwraca listę tej samej długości; pusty napis oznacza brak tłumaczenia. Zapytanie `POST /api/chat`: `stream: false`, `temperature: 0.3` (domyślna dla Bielika v3.2; przy 0 opisano zacinanie się na pustych wierszach), `num_ctx: 8192`, `num_predict: 4096`, limit czasu 600 s, `format` = schemat obiektu z kluczami `"1"…"n"` typu string, wszystkie w `required`. Poprzednia strona idzie jako poprzednia para wiadomości user/assistant. Białe znaki w wyniku są scalane do spacji. Niepoprawny lub ucięty JSON daje puste napisy dla całej strony i nie trafia do kontekstu następnej. Zerwane połączenie lub błąd HTTP daje `TranslatorError`.

Polecenie sprawdzone w próbie:

```
Jesteś tłumaczem komiksów z angielskiego na polski. Dostajesz ponumerowane teksty dymków z jednej strony, w kolejności czytania.
Zasady:
- Pisz naturalnym, potocznym językiem polskiego komiksu, a nie słowo w słowo. Idiomy oddawaj polskimi odpowiednikami.
- Tekst pochodzi z automatycznego odczytu: może mieć sklejone słowa i literówki. Domyśl się właściwego brzmienia.
- Tłumacz zwięźle: dymek ma mało miejsca, więc polski tekst nie powinien być dłuższy niż angielski.
- Imiona, pseudonimy bohaterów i nazwy własne zostaw bez zmian, ale odmieniaj je po polsku.
- Zdanie może przechodzić z dymku do dymku. Zachowaj podział na dymki.
- To komiks dla dorosłego czytelnika. Przekleństwa tłumacz bez cenzury i bez łagodzenia, z tą samą siłą co w oryginale. Skala: "hell", "damn" to "cholera", "do diabła"; "ass", "bastard", "shit" to "dupa", "drań", "gówno"; "fuck", "motherfucker" to "kurwa", "pierdolić", "skurwysyn". Łagodnych zdań nie zaostrzaj.
- Jeśli przekleństwo jest zapisane symbolami, np. #@%&, przepisz te symbole.
- Nie dodawaj treści, których nie ma w oryginale. Używaj tylko prawdziwych polskich słów i poprawnej odmiany.
- Jeżeli tekstu nie da się zrozumieć, zwróć pusty napis.
Zwróć JSON: numer dymku -> polski tekst.
```

#### 3. Testy tłumacza

**File**: `tests/test_translate.py`

**Intent**: Sprawdzić obsługę odpowiedzi bez Ollamy i bez sieci.

**Contract**: Podmieniona funkcja wysyłająca zapytanie. Przypadki: kolejność i długość wyniku, niepoprawny JSON daje puste napisy, druga strona zawiera kontekst pierwszej, brak Ollamy i brak modelu dają `TranslatorError` z właściwą komendą.

### Success Criteria:

#### Automated Verification:

- Testy tłumacza przechodzą: `uv run pytest tests/test_translate.py`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Użytkownik wybrał model na podstawie strony z porównaniem
- Ollama jest zainstalowana i ma wybrany model, a krótkie zdanie próbne wraca po polsku

**Implementation Note**: Model jest wybrany, a Ollama zainstalowana, więc punkt 1.3 można odhaczyć od razu. Po tym etapie zatrzymaj się i poczekaj na potwierdzenie.

---

## Phase 2: Polska strona i nowy plik

### Overview

Ze strony, dymków i tłumaczeń powstaje polska strona, a z oryginału i zmienionych stron nowy CBZ.

### Changes Required:

#### 1. Zależność i font

**File**: `pyproject.toml`, `uv.lock`, `src/inkshift/ComicNeue-Bold.ttf`, `src/inkshift/ComicNeue-OFL.txt`

**Intent**: Dodać wprost bibliotekę, która już jest zainstalowana jako część RapidOCR, oraz font z licencją.

**Contract**: `uv add opencv-python-headless` (ten sam pakiet, który ma RapidOCR; zwykły `opencv-python` nadpisałby moduł `cv2`). Pliki z `https://github.com/google/fonts/tree/main/ofl/comicneue`; SHA-256 fontu: `3e7e5fccfd7e0788f317b43312151c1bd5cf058c9697a8d83eac3939050bd61e`. Font wczytywany ze ścieżki obok modułu.

#### 2. Malowanie

**File**: `src/inkshift/paint.py`

**Intent**: Usunąć angielskie litery bez naruszania konturu i rysunku, a potem wpisać polski tekst w to samo miejsce.

**Contract**: `paint_page(image: Image.Image, texts: Sequence[tuple[Bubble, str]]) -> tuple[Image.Image, list[Bubble]]` zwraca nową stronę i dymki z fontem poniżej progu czytelności. Obraz wejściowy się nie zmienia.
- **Zamalowanie:** wycinek to `box` z marginesem 6 px. Tło to mediana najczęstszego koloru (kolory zgrupowane co 16). Litery to spójne plamy różniące się od tła o ponad 40 w dowolnym kanale, które nie dotykają brzegu wycinka. Maska liter jest poszerzona elementem 7×7, z pominięciem pikseli w odległości 1 px od plam, które zostają.
- **Kolor liter:** mediana 25% pikseli liter najbardziej różnych od tła; gdy liter nie znaleziono, czarny lub biały, zależnie od jasności tła.
- **Rozmiar:** tekst wielkimi literami, łamany między słowami, odstęp wierszy równy rozmiarowi fontu, wyśrodkowany w `box`. Rozmiar to największy, przy którym mieści się polski tekst, ale nie większy niż największy, przy którym w tym samym polu mieści się angielski. Dzięki temu krótkie tłumaczenie nie jest sztucznie powiększone.
- **Próg czytelności:** tymczasowo 1/140 wysokości strony (ok. 22 px przy 3056 px). Poniżej progu font maleje dalej, aż tekst się zmieści, a dymek jest zgłaszany. Komentarz `ponytail:` wskazuje, że próg ustala S-04.

#### 3. Zapis CBZ

**File**: `src/inkshift/cbz.py`

**Intent**: Zapisać komplet stron w tej samej kolejności, nigdy nie nadpisując żadnego pliku i nie zostawiając niepełnego wyniku.

**Contract**: `encode_page(image: Image.Image) -> tuple[str, bytes]` zwraca rozszerzenie i dane: WebP z `lossless=True, quality=50, method=2`, a przy boku ponad 16 383 px PNG. EXIF jest zachowany; profil kolorów tylko wtedy, gdy jest profilem RGB.

`save_comic(source: Path, edited: Mapping[str, tuple[str, bytes]]) -> Path`, gdzie kluczem jest `Page.name`:
- Wpisy idą w kolejności archiwum. Niezmienione, także `ComicInfo.xml` i strony z uszkodzonym obrazem, są kopiowane bajt w bajt.
- Zmieniona strona zachowuje folder i nazwę, zmienia się tylko rozszerzenie. Gdy taka nazwa już istnieje, rozszerzenie jest dopisywane do pełnej nazwy (`1.jpg.webp`).
- Strona, której nie da się odczytać z archiwum, zostaje zastąpiona pustą białą, żeby liczba i numery stron się zgadzały.
- Wynik to `<tytuł>-PL.cbz`, a gdy istnieje, pierwszy wolny `<tytuł>-PL (2).cbz`, `(3)` itd. Plik powstaje w katalogu tymczasowym w tym samym folderze i dopiero gotowy dostaje nazwę.
- Błąd zapisu daje `CbzError` po polsku. Brak prawa zapisu w folderze jest sprawdzany przed rozpoczęciem pracy osobną funkcją `check_writable(source)`.

Zmienione strony są trzymane w pamięci (ok. 150 MB na zeszyt); komentarz `ponytail:` wskazuje limit i drogę rozbudowy (zapis stron na bieżąco).

#### 4. Testy

**File**: `tests/test_paint.py`, `tests/test_cbz.py`

**Intent**: Sprawdzić zasady, których złamanie zniszczyłoby komiks.

**Contract**: Malowanie na narysowanym dymku: litery znikają, kontur i piksele poza wycinkiem są identyczne, białe litery na czarnym tle zostają białe, za długi tekst jest zgłoszony, font ma wszystkie polskie litery. Zapis: kolejność i liczba stron, niezmienione wpisy bajt w bajt, zmieniona strona wraca piksel w piksel, istniejący plik nietknięty i powstaje `(2)`, błąd w trakcie nie zostawia żadnego pliku, oryginał bez zmian.

### Success Criteria:

#### Automated Verification:

- Testy malowania przechodzą: `uv run pytest tests/test_paint.py`
- Testy stron i zapisu przechodzą: `uv run pytest tests/test_cbz.py`
- Sprawdzanie typów przechodzi: `uv run mypy src`

#### Manual Verification:

- Na jednej stronie prawdziwego komiksu litery są usunięte, kontury całe, a polski tekst czytelny

**Implementation Note**: Po testach automatycznych zatrzymaj się i poczekaj, aż użytkownik obejrzy stronę próbną. Stron komiksu nie wysyłaj do żadnej usługi, także do oceny przez asystenta.

---

## Phase 3: Komenda, raport i ocena

### Overview

Całość działa jedną komendą, a wynik jest oceniony na komiksie z kolekcji użytkownika.

### Changes Required:

#### 1. Komenda

**File**: `src/inkshift/__init__.py`

**Intent**: Połączyć odczyt, tłumaczenie, malowanie i zapis, stale pokazywać postęp i niczego nie pomijać po cichu.

**Contract**: Zostaje jeden argument i nagłówek `Strona 12/25` przed przetworzeniem strony, także na stderr, gdy stdout nie jest terminalem. Znika wypisywanie wszystkich dymków. Prawo zapisu i tłumacz są sprawdzane, zanim zacznie się praca nad stronami. Raport na końcu podaje ścieżkę nowego pliku, liczbę dymków i listy z numerem strony i dymku:
- nieodczytane (zostały po angielsku),
- nieprzetłumaczone (zostały po angielsku), z tekstem angielskim,
- niepewny odczyt (przetłumaczone, do sprawdzenia), z tekstem angielskim i polskim,
- mały tekst,
- uszkodzone strony.

Kody wyjścia: 0 = plik powstał, 1 = plik powstał, ale są uszkodzone strony, 2 = plik nie powstał (`CbzError`, `ModelError`, `TranslatorError` albo żadnej strony nie dało się odczytać). Przerwanie w trakcie nie zostawia pliku.

#### 2. Test komendy

**File**: `tests/test_cli.py`

**Intent**: Sprawdzić cały przepływ bez prawdziwych modeli.

**Contract**: Podmienione `BubbleReader` i `Translator`. Przypadki: zwykły plik (0, nowy CBZ z kompletem stron, oryginał bez zmian), wszystkie rodzaje dymków w raporcie, uszkodzona strona (1), brak pliku i brak Ollamy (2, bez nowego pliku).

#### 3. Dokumentacja

**File**: `README.md`, `AGENTS.md`, `context/foundation/prd.md`, `context/foundation/tech-stack.md`, `context/foundation/roadmap.md`

**Intent**: Zapisać podjęte decyzje tam, gdzie dziś są otwarte pytania.

**Contract**:
- **README:** instalacja Ollamy i modelu, nowe działanie, raport, kody wyjścia, licencje modelu i fontu.
- **AGENTS:** opis stanu, komendy, nowe pliki; tłumaczenie jest lokalne przez Ollamę, tekst i strony nie są wysyłane; limit kosztu to 3 zł za zeszyt; przekleństwa są tłumaczone bez łagodzenia.
- **PRD:** przekleństwa zachowują siłę oryginału (FR-003); limit 3 zł i zamknięte Open Question 1; FR-005 z kolejnym numerem przy istniejącym pliku; FR-004: poniżej progu font maleje dalej, a dymek jest zgłoszony.
- **tech-stack:** odczyt i tłumaczenie nie są już otwarte.
- **roadmap:** rozstrzygnięte pytania S-02, FR-006 zrealizowane, S-04 zawężone do progu czytelności i tekstu dotykającego konturów.

### Success Criteria:

#### Automated Verification:

- Wszystkie testy przechodzą: `uv run pytest`
- Sprawdzanie typów przechodzi: `uv run mypy src`
- Brak pliku kończy się kodem 2 i czytelnym komunikatem: `uv run inkshift nie-ma.cbz`

#### Manual Verification:

- Nowy CBZ otwiera się w czytniku użytkownika, ma komplet stron w tej samej kolejności, a oryginał ma tę samą sumę SHA-256 co przedtem
- Co najmniej 9 z 10 dymków ma poprawne i naturalne tłumaczenie
- Postęp jest stale widoczny, a zeszyt kończy się w mniej niż 15 minut
- Ponowne uruchomienie tworzy `<tytuł>-PL (2).cbz` i nie zmienia pierwszego wyniku

**Implementation Note**: Jeśli wynik tłumaczenia jest poniżej 9 z 10, nie zamykaj zmiany. Najpierw wypróbuj `gemma4:12b-it-q8_0` z porównania (dodaj w zapytaniu `"think": false`), a potem wróć do użytkownika z decyzją.

---

## Odstępstwa od planu

Wprowadzone w trakcie implementacji:

- **Polecenie:** dodana reguła „Przetłumacz każdy dymek, także krótki. Nie przepisuj angielskiego tekstu…”, bo w ocenie model czasem oddawał angielski.
- **Ponowienie:** dymek, który wrócił po angielsku, jest pytany osobno, bez kontekstu, do `RETRIES = 2` razy. Jeśli nadal jest po angielsku, trafia do raportu jako nieprzetłumaczony. To do 2 dodatkowych zapytań na taki dymek.
- **Rozmiar:** górna granica to `max(rozmiar angielskiego, próg czytelności)`, a nie sam rozmiar angielskiego. Dymek, który już po angielsku był poniżej progu, nie jest przez to zgłaszany (`paint.py`).
- **Nazwa zmienionej strony:** rozszerzenie jest dopisywane do pełnej nazwy, gdy inny wpis ma ten sam rdzeń nazwy (np. `1.jpg` obok `1.xml`), a nie tylko gdy nowa nazwa już istnieje.
- **Strona bez tłumaczeń:** jest kopiowana bajt w bajt, a nie kodowana na nowo.

Po przeglądzie implementacji (`reviews/impl-review.md`):

- **F1:** nieudane zapytanie do `/api/chat` (błąd HTTP, zerwane połączenie, przekroczony czas) nie kończy już pracy. Dymki tej strony trafiają do raportu jako nieprzetłumaczone, a błąd jest wypisany na stderr. Kończy ją tylko sprawdzenie Ollamy na starcie.
- **F2:** nieoczekiwana odpowiedź Ollamy nie daje surowego wyjątku, a przekroczony czas ma osobny komunikat.
- **F3:** strona CMYK jest zamieniana na sRGB przez własny profil kolorów; przy uszkodzonym profilu odbywa się zwykła zamiana.
- **F4:** zła odpowiedź czyści kontekst, więc następna strona nie dostaje strony sprzed dwóch.
- **F5:** strony o tej samej nazwie w archiwum są kopiowane bez zmian i zgłaszane w raporcie.
- **F6:** komentarz archiwum (metadane ComicBookInfo) jest przenoszony do nowego pliku.

## Testing Strategy

### Unit Tests:

- Tłumacz: długość i kolejność wyniku, błędna odpowiedź, kontekst, brak Ollamy lub modelu.
- Malowanie: nienaruszone otoczenie, kolory, dopasowanie rozmiaru, polskie litery.
- Zapis: komplet stron, kopiowanie bajt w bajt, brak nadpisania, brak niepełnego pliku.

### Integration Tests:

- Cała komenda na małym CBZ z podmienionymi modelami.

### Manual Testing Steps:

1. Zapisz sumę oryginału: `sha256sum <plik>.cbz`.
2. Uruchom `uv run inkshift <plik>.cbz` i zmierz czas.
3. Otwórz wynik w swoim czytniku i porównaj liczbę oraz kolejność stron.
4. Wybierz kilka kolejnych stron z łącznie co najmniej 30 dymkami i policz te z poprawnym i naturalnym tłumaczeniem. Złagodzone przekleństwo liczy się jako błąd. Wymagane co najmniej 90%.
5. Sprawdź kilka dymków z raportu, w tym ciemne i kolorowe.
6. Uruchom komendę jeszcze raz i sprawdź, że powstał plik z `(2)`.
7. Sprawdź jeszcze raz sumę oryginału.

## Performance Considerations

Odczyt zeszytu zajął w próbie ok. 53 s, tłumaczenie 118–141 s, a zapis WebP to ok. 2 s na zmienioną stronę. Z ładowaniem modelu daje to ok. 4–6 minut wobec limitu 15 minut. Nowy plik będzie mieć ok. 150 MB przy oryginale 70 MB.

## References

- Roadmapa: `context/foundation/roadmap.md` (S-02)
- Wymagania: `context/foundation/prd.md` (US-01, FR-003 do FR-006)
- Poprzedni etap: `context/archive/2026-12-26-read-bubble-text/plan.md`
- API Ollamy: https://github.com/ollama/ollama/blob/main/docs/api.md
- Font: https://github.com/google/fonts/tree/main/ofl/comicneue

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Lokalne tłumaczenie

#### Automated

- [x] 1.1 Testy tłumacza przechodzą: `uv run pytest tests/test_translate.py` — c93d343
- [x] 1.2 Sprawdzanie typów przechodzi: `uv run mypy src` — c93d343

#### Manual

- [x] 1.3 Użytkownik wybrał model na podstawie strony z porównaniem — c93d343
- [x] 1.4 Ollama jest zainstalowana i ma wybrany model, a krótkie zdanie próbne wraca po polsku — c93d343

### Phase 2: Polska strona i nowy plik

#### Automated

- [x] 2.1 Testy malowania przechodzą: `uv run pytest tests/test_paint.py` — 5f0b83d
- [x] 2.2 Testy stron i zapisu przechodzą: `uv run pytest tests/test_cbz.py` — 5f0b83d
- [x] 2.3 Sprawdzanie typów przechodzi: `uv run mypy src` — 5f0b83d

#### Manual

- [x] 2.4 Na jednej stronie prawdziwego komiksu litery są usunięte, kontury całe, a polski tekst czytelny — 5f0b83d

### Phase 3: Komenda, raport i ocena

#### Automated

- [x] 3.1 Wszystkie testy przechodzą: `uv run pytest` — 4b37d55
- [x] 3.2 Sprawdzanie typów przechodzi: `uv run mypy src` — 4b37d55
- [x] 3.3 Brak pliku kończy się kodem 2 i czytelnym komunikatem: `uv run inkshift nie-ma.cbz` — 4b37d55

#### Manual

- [x] 3.4 Nowy CBZ otwiera się w czytniku użytkownika, ma komplet stron w tej samej kolejności, a oryginał ma tę samą sumę SHA-256 co przedtem — 4b37d55
- [x] 3.5 Co najmniej 9 z 10 dymków ma poprawne i naturalne tłumaczenie — 4b37d55 (wynik: 33/33)
- [x] 3.6 Postęp jest stale widoczny, a zeszyt kończy się w mniej niż 15 minut — 4b37d55 (zeszyt: 6 min 11 s)
- [x] 3.7 Ponowne uruchomienie tworzy `<tytuł>-PL (2).cbz` i nie zmienia pierwszego wyniku — 4b37d55
