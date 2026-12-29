# Wygodniejszy czytnik (S-09) — Plan Brief

> Full plan: `context/changes/reader-comfort/plan.md`

## What & Why

Czytnik w przeglądarce działa, ale jest mniej wygodny niż czytnik komiksów:
- nie da się powiększyć dymka;
- podejrzenie oryginału wymaga dwóch naciśnięć;
- do odległej strony trzeba przewracać po jednej;
- na końcu zeszytu trzeba wracać do listy;
- przewracanie czeka na serwer;
- postęp tłumaczenia widać tylko na liście.

S-09 dodaje siedem udogodnień z roadmapy.

## Starting Point

Wszystko jest w jednym pliku, `src/inkshift/reader.html`.
- Strony mają `Cache-Control: no-store`, a w pamięci strony zostaje tylko bieżący widok i dwa sąsiednie.
- Ctrl+kółko powiększa całą stronę przeglądarki.
- Spacja przełącza PL/EN.
- Okładki, czyli miniatury pierwszej strony, robi `cover()` w `library.py` i zapisuje je na dysku.
- Stan tłumaczenia jest odpytywany tylko przy liście.

## Desired End State

Podczas czytania:
- Ctrl+kółko, `+`/`−` i dwuklik powiększają stronę, a przeciąganie ją przesuwa.
- Trzymana spacja pokazuje oryginał.
- `G` otwiera siatkę miniatur, a suwak w pasku ma podgląd.
- Za ostatnią stroną jest karta z następnym zeszytem.
- `?` pokazuje ściągę skrótów.
- Przewracanie do przodu jest natychmiastowe.
- Tytuł karty przeglądarki pokazuje „Tłumaczę 12/25” w trakcie tłumaczenia.

Czytnik ma testy w Chrome (Playwright).

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Podgląd oryginału | Przytrzymanie spacji (krótko: przełącz, długo: podgląd) | Jeden klawisz, przełączenie od razu przy naciśnięciu, bez opóźnienia. |
| Powiększanie | Ctrl+kółko, `+`/`−`/`0`, dwuklik, przeciąganie; do 4×, zerowane przy przewróceniu | Znane z przeglądarek obrazów; ramka z raportu skaluje się sama. |
| Miniatury | Serwer, WebP 320 px w `covers/`, 2 naraz | Szybka siatka i natychmiastowe drugie otwarcie; wspólny kod z okładkami. |
| Wersja miniatur | Ta, która jest czytana | Podgląd zgadza się ze stroną, na którą się trafi. |
| Koniec zeszytu | Karta z okładką następnego z tego samego podfolderu | Nie da się wpaść w następny zeszyt przypadkiem. |
| Suwak | Nad przyciskami w pasku, miniatura pod kursorem | Szybki skok bez wychodzenia ze strony. |
| Wyprzedzanie | 2 widoki do przodu, 1 wstecz, jedno żądanie naraz; cache z wersją pliku w adresie | Bez czekania i bez obciążania serwera; ponowne tłumaczenie nie pokaże starych stron. |
| Tytuł karty | Zawsze, gdy trwa tłumaczenie, także w czytniku (co 3 s) | Postęp widać przy czytaniu innego komiksu. |
| Testy czytnika | Playwright z Chrome z systemu, pomijane bez niego | Wybór użytkownika: testy w przeglądarce zamiast tylko ręcznego sprawdzania. |

## Scope

**In scope:**
- siedem udogodnień z roadmapy S-09;
- trasa `/thumb`, `stamps` i `next` w `/api/comic`, nagłówek cache dla stron z wersją;
- testy Playwright i wpis w AGENTS.md;
- README.

**Out of scope:**
- powiększanie listy;
- gesty dotykowe poza szczypaniem na touchpadzie;
- wczytywanie całego komiksu w tle;
- przechodzenie między folderami;
- własna kolejność serii;
- zmiana obecnych klawiszy;
- powiadomienia systemowe.

## Architecture / Approach

Serwer zmienia się tylko tam, gdzie przeglądarka sama nie da rady:
- znacznik pliku każdej wersji (`stamps`) idzie do adresów stron, więc przeglądarka może je zapamiętać;
- `/thumb` robi miniatury tym samym kodem co okładki, a okładki zachowują swoje klucze;
- `/api/comic` podaje następny zeszyt.

Reszta jest w `reader.html`: kolejka wczytywania w tle, odpytywanie stanu tłumaczenia oddzielone od listy, powiększanie przez `transform` bieżącego widoku, nakładka siatki, suwak, karta końca i `<dialog>` ze ściągą.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Szybkie przewracanie i tytuł karty | Wyprzedzanie, cache stron z wersją, postęp w tytule karty, testy Playwright | Stare strony z cache po ponownym tłumaczeniu; Playwright z Chrome z systemu |
| 2. Powiększanie i podgląd oryginału | Zoom w trzech widokach z ramką, spacja jako podgląd | Kółko: przewracanie, przewijanie w „Szerokości okna” i zoom bez konfliktów |
| 3. Miniatury, siatka i suwak | `/thumb`, siatka `G`, suwak z podglądem | Przeliczenie okładek przy zmianie klucza; obciążenie przy tłumaczeniu |
| 4. Koniec komiksu i ściąga | Karta następnego zeszytu, `?`, README | Kolejność po `refresh()` w dużych folderach |

**Prerequisites:** S-08 i S-03 zrobione, Chrome w systemie (do testów czytnika).
**Estimated effort:** ~4 sesje, po jednej na fazę.

## Open Risks & Assumptions

- Gest szczypania na touchpadzie przychodzi w Chrome jako Ctrl+kółko. Inne przeglądarki mogą się różnić, ale czytnik jest sprawdzany w Chrome.
- Playwright 1.66 działa z Chrome 149 z systemu przez `executable_path`. Gdyby nie działał, testy czytnika są pomijane, a reszta testów działa.
- Lossless WebP polskich stron jest duży, więc wyprzedzanie zwiększa zużycie pamięci przeglądarki. Ograniczenie do 2 widoków to trzyma.

## Success Criteria (Summary)

- Czytanie prawdziwego komiksu nie wymaga czekania na strony. Dymek da się powiększyć, a oryginał podejrzeć przytrzymaniem spacji.
- Do dowolnej strony i do następnego zeszytu dochodzi się jednym ruchem. Skróty są opisane pod `?`.
- Postęp tłumaczenia widać w tytule karty przeglądarki, a `uv run pytest -rs` uruchamia testy czytnika w Chrome.
