# Poprawki czytnika i listy z przeglądu projektu — Plan Brief

> Full plan: `context/changes/reader-polish/plan.md`
> Research: `.impeccable/critique/2026-12-29T15-26-30Z__src-inkshift-reader-html.md` (przegląd projektu, 28/40)

## What & Why

Wdrażamy wszystkie 25 uwag z przeglądu projektu czytnika i listy. Czytanie jest najmocniejszą częścią aplikacji, ale interfejs nie znika ze strony komiksu. Samo tłumaczenie, czyli to, po co jest aplikacja, łatwo traci się z oczu, a lista bardziej eksponuje „Przetłumacz” niż to, co już jest po polsku.

## Starting Point

Cały interfejs to `src/inkshift/reader.html` (1177 linii, bez frameworka) na serwerze z `src/inkshift/web.py`. Po S-09 czytnik ma powiększanie, zerkanie, siatkę, suwak, kartę końca i ściągę, a 7 testów Playwright w `tests/test_reader.py` pilnuje tych zachowań.

## Desired End State

- **Czytnik:** strona komiksu zajmuje cały ekran, a pasek pojawia się tylko przy ruchu myszy, także w oknie. Widok zmienia jeden przycisk albo V, a przełącznik „Po polsku │ Oryginał” pokazuje stan. Przeczytany komiks otwiera się od początku, Esc wraca do listy, a raport mówi po polsku, co zawiera.
- **Tłumaczenie:** stały pasek nad listą z szacowanym czasem, a w czytniku wpis w pasku i dymek po zakończeniu. Błąd ma ramkę narratora i „Spróbuj ponownie”.
- **Lista:** wygląda jak półka: znacznik PL na okładce, „Przetłumacz” dopiero pod myszą, zwijane foldery i filtry „Po polsku” i „Nieprzeczytane”.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) | Source |
| --- | --- | --- | --- |
| Kolejność | Czytnik → nawigacja → tłumaczenie → lista | Wybór użytkownika w przeglądzie | Research |
| Zakres | Wszystkie 25 uwag | Wybór użytkownika w przeglądzie | Research |
| Pasek | Chowa się po 2 s także w oknie | Strona komiksu ma prowadzić, a interfejs znikać | Research |
| Widok | Jeden przycisk, kolejny widok + klawisz V | Najmniej miejsca i kodu, szybkie z klawiatury | Plan |
| Przełącznik | Dwuczęściowy „Po polsku │ Oryginał” (dymek i ramka) | Widać stan i drugą możliwość, komiksowe kształty zostają | Plan |
| Tłumaczenie w czytniku | Wpis w pasku + dymek po zakończeniu | Nie przeszkadza w czytaniu, a koniec nie umyka przy schowanym pasku | Plan |
| „Przetłumacz” na liście | Na okładce pod myszą i przy fokusie, na dotyku zawsze | Lista to półka, akcja zostaje pod ręką | Plan |
| Lista | Zwijane foldery (zapamiętane) + filtry „Po polsku” i „Nieprzeczytane” | 900 komiksów do ogarnięcia bez przewijania | Plan |
| Przeczytany komiks | Od strony 1, gdy zapisana strona jest w ostatnim widoku; Home/End | `finished` zostaje na zawsze, więc decyduje miejsce, nie flaga | Plan |
| Flagi | Usunięte, zastąpione znacznikiem PL na okładce | Polska wersja jest najważniejsza; flaga brytyjska myliła | Plan |
| Testy | Playwright dla zachowań + aktualizacja testów S-09 | Ten sam wzorzec co S-09 łapie regresje w przeglądarce | Plan |

## Scope

**In scope:**
- `reader.html`: pasek, widok, suwak, przełącznik, powiększenie, siatka, raport, klawisze, karta końca, pasek zadania, dymek, lista;
- `web.py`: `elsewhere` i `next.versions` w `/api/comic` oraz `left` w `Job.describe()`;
- `library.py`: publiczny odczyt `Progress`;
- testy i README.

**Out of scope:**
- nowy wygląd (kolory, font, kształty);
- framework i podział na moduły;
- tłumaczenie wielu komiksów;
- zmiany raportu w CBZ i w terminalu;
- ciemny motyw raportu;
- `/impeccable polish` i ponowny przegląd (po planie).

## Architecture / Approach

Prawie wszystko to zmiany w jednym pliku HTML z CSS i JS. Chowanie paska to klasa `idle` na `#reader` ustawiana czasomierzem, wspólna dla okna i pełnego ekranu. Stan zadania dalej przychodzi z `watch()` (odpytywanie `/api/job`). Ramka zadania dostaje stałe miejsce nad listą, a w czytniku wpis w pasku i dymek. Serwer dokłada trzy pola liczone z danych, które już ma.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Spokojniejszy czytnik | Pasek chowany wszędzie, jeden przycisk widoku, cichy suwak, przełącznik dwuczęściowy, plakietka powiększenia, nagłówek siatki | Pasek nad stroną zasłania jej dół, gdy jest widoczny; fokus klawiatury musi go trzymać |
| 2. Nawigacja i raport | Od początku + Home/End, Esc, raport z nagłówkiem i opisami, propozycja po ostatnim zeszycie | Otwieranie od początku po odświeżeniu na ostatniej stronie |
| 3. Widoczne tłumaczenie | Pasek zadania nad listą z czasem, błąd z ponowieniem, potwierdzenie przerwania, stan i dymek w czytniku, tłumaczenie z karty końca | Szacowany czas skacze przy nierównych stronach |
| 4. Czytelniejsza lista | Znacznik PL, „Przetłumacz” pod myszą, zwijanie, filtry, postęp z liczbami | Przycisk na okładce na urządzeniach dotykowych; rozmiar ciasteczka |

**Prerequisites:** Chrome i `libatomic1` dla testów Playwright (już są). Ollama tylko do ręcznego sprawdzenia fazy 3.
**Estimated effort:** ~4 sesje, po jednej na fazę.

## Open Risks & Assumptions

- Widoczny pasek nad stroną przykrywa jej dół, ale tylko gdy rusza się mysz, tak jak dziś na pełnym ekranie.
- Odświeżenie strony na ostatnim widoku otworzy komiks od początku. Kto chce na koniec, ma End.
- Szacowany czas zakłada podobny czas każdej strony. Strony z wieloma dymkami mogą go zawyżać albo zaniżać.

## Success Criteria (Summary)

- Podczas czytania na ekranie jest tylko komiks, dopóki użytkownik nie ruszy myszą.
- Trwające tłumaczenie widać zawsze, a jego koniec i błąd są jasne.
- Na liście od razu widać, co jest po polsku, a dużą kolekcję da się zwinąć i przefiltrować.
