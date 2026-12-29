# Komiksy CBR i CB7 (S-03) — Plan Brief

> Full plan: `context/changes/cbr-input/plan.md`

## What & Why

Większość kolekcji to archiwa RAR, część z rozszerzeniem `.cbz`, a 9 plików to 7z. Dziś 364 pliki `.cbr` nie są nawet na liście, a 73 „CBZ-y” w innym formacie mają tylko komunikat na okładce. Po tej zmianie wszystkie otwierają się i tłumaczą jak CBZ.

## Starting Point

Kod czyta wyłącznie ZIP (`_open_pages`, `save_comic` w `cbz.py`), lista pokazuje tylko `.cbz`. Format jest już rozpoznawany po pierwszych bajtach, ale tylko do komunikatu. W WSL nie ma programu do RAR; jest 7-Zip w Windows.

## Desired End State

Na liście są `.cbz` i `.cbr`; RAR (RAR4, RAR5) i 7z mają okładki, otwierają się w czytniku i tłumaczą z listy oraz z CLI do `<tytuł>-PL.cbz`. Pierwsze otwarcie trwa ok. 1 s, potem strony są natychmiastowe. Bez 7-Zip widać, czego brakuje i jak to zainstalować.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Program do RAR | 7-Zip z Windows przez WSL (albo linuksowy `7z`/`7zz`, gdy jest) | Jest już zainstalowany, a pomiar pokazał start 80-150 ms i rozpakowanie komiksu poniżej 1 s. |
| 7z (CB7) | W zakresie | Ten sam program, 9 plików z kolekcji przestaje wymagać przepakowania. |
| Sposób czytania | Rozpakowanie całości raz do nieskompresowanego ZIP-a w pamięci | Reszta kodu działa bez zmian, a wyjmowanie stron pojedynczo dawałoby 4-11 s na otwarcie. |
| Pamięć podręczna | W pamięci serwera, 2 ostatnie komiksy | Bez plików na dysku i sprzątania; po restarcie tylko 1 s czekania. |
| Brak 7-Zip | Kafelek i CLI z komunikatem i poleceniem | Widać, czego brakuje, jak w komunikacie z S-08. |
| Lista | `.cbz` i `.cbr`, format po zawartości | Odsłania 364 komiksy; 35 `.cbr` będących ZIP-em działa od razu. |
| Testy | Atrapa 7-Zip + jeden test z prawdziwym, pomijany bez niego | `pytest` dalej nie potrzebuje niczego z zewnątrz. |

## Scope

**In scope:** RAR4, RAR5 i 7z niezależnie od rozszerzenia; czytnik, okładki, tłumaczenie z listy i CLI; `.cbr` na liście; komunikaty o braku 7-Zip; README i AGENTS.md.

**Out of scope:** PDF (S-05), archiwa zaszyfrowane i wieloczęściowe, pamięć podręczna na dysku, nowe zależności Pythona, konwersja plików użytkownika.

## Architecture / Approach

Jedna funkcja w `cbz.py` rozpoznaje plik po zawartości: ZIP zwraca bez zmian, RAR i 7z rozpakowuje 7-Zipem do folderu tymczasowego i pakuje do ZIP-a bez kompresji w pamięci (dwa ostatnie, z blokadą na plik). `_open_pages` i `save_comic` otwierają `ZipFile` na wyniku, więc strony, rozmiary, okładki, tłumaczenie i zapis działają jak dla CBZ. Okładki rozpakowują z pominięciem pamięci podręcznej, żeby nie wypierać czytanego komiksu.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Czytanie RAR i 7z | RAR/7z otwierają się, mają okładki, tłumaczą się (też z CLI) | Zachowanie 7z.exe przez WSL (ścieżki, kody błędów, pytanie o hasło) |
| 2. CBR na liście i dokumentacja | 364 `.cbr` na liście, komunikat o braku 7-Zip, README/AGENTS | Pierwsze wejście na listę z setkami CBR obciąża procesor okładkami |

**Prerequisites:** 7-Zip w Windows (jest) albo `7zip` + `7zip-rar` w Ubuntu.
**Estimated effort:** ~2 sesje w 2 fazach.

## Open Risks & Assumptions

- Działa tylko z 7-Zip: na Linuksie bez WSL trzeba doinstalować `7zip` i `7zip-rar`.
- Atrapa nie wychwyci dziwactw 7-Zip; łapie je tylko test z prawdziwym programem (na 7z, bo RAR-a 7-Zip nie zbuduje).
- Zakładamy brak archiwów zaszyfrowanych i wieloczęściowych (w kolekcji ich nie ma); dostaną komunikat.

## Success Criteria (Summary)

- Dark Avengers 03-05, komiks RAR5 i komiks 7z otwierają się w czytniku i mają okładki.
- Angielski `.cbr` daje `-PL.cbz` z listy i z CLI, oryginał nietknięty.
- Lista pokazuje wszystkie `.cbr` z kolekcji.
