# Tłumaczenie z przeglądarki (S-07) — Plan Brief

> Full plan: `context/changes/web-translate/plan.md`

## What & Why

Tłumaczenie ma się dać uruchomić z czytnika, bez terminala, z widocznym postępem. Raport ma prowadzić prosto do dymków wartych sprawdzenia, zamiast kazać liczyć je na stronie.

## Starting Point

Czytnik z S-06 tylko czyta gotowe pliki. Tłumaczenie działa w jednej funkcji komendy, która od razu wypisuje postęp i raport, a położenie dymków ginie po zakończeniu.

## Desired End State

Przycisk „Przetłumacz” na liście uruchamia pracę w tle, a lista pokazuje „Strona 12 z 30” i „Przerwij”. Po zakończeniu raport otwiera się obok stron, a kliknięcie pozycji pokazuje stronę z ramką wokół dymku. Komenda w terminalu działa jak dotąd.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Miejsce raportu | W pliku `-PL.cbz` | Wybór użytkownika: raport działa zawsze, także po tłumaczeniu z terminala. |
| Pokazanie dymku | Ramka na stronie | Wybór użytkownika: nie trzeba liczyć dymków. |
| Przerwanie | Tak, po bieżącej stronie, bez pliku | Wybór użytkownika: pomyłka nie blokuje aplikacji. |
| Ponowne tłumaczenie | Tak, po potwierdzeniu; powstaje kolejny plik | Wybór użytkownika; stary plik nigdy nie jest nadpisywany. |
| Wiele komiksów | Jeden naraz, bez kolejki | PRD wyklucza przetwarzanie wielu plików. |
| Postęp | Pytanie serwera co sekundę | Prostsze niż stałe połączenie, a strona trwa kilkanaście sekund. |
| Ochrona przed obcą stroną | POST tylko z `application/json` | Zwykły formularz z internetu nie uruchomi tłumaczenia. |

## Scope

**In scope:** wspólny moduł tłumaczenia, raport w pliku, zadanie w tle, przerwanie, postęp, panel raportu z ramką, testy, dokumentacja.

**Out of scope:** kolejka, edycja tłumaczeń, tłumaczenie pojedynczej strony, wznawianie, usuwanie starych plików, raport dla starszych wyników, CBR i PDF.

## Architecture / Approach

Nowy `comic.py` tłumaczy komiks i zwraca raport jako dane; używają go komenda i serwer. `cbz.py` zapisuje raport w archiwum. `web.py` prowadzi jedno zadanie w tle i podaje jego stan. `reader.html` pokazuje przyciski, postęp i panel raportu.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Wspólne tłumaczenie i raport w pliku | `comic.py`, raport w `-PL.cbz`, komenda bez zmian | Niezamierzona zmiana działania komendy; pilnują tego obecne testy |
| 2. Zadanie na serwerze | Start, postęp, przerwanie, raport przez API | Zadanie, które utknie i zablokuje następne |
| 3. Interfejs | Przyciski, postęp, panel raportu, ramka | Ramka w złym miejscu na rozkładówce lub po zmianie okna |

**Prerequisites:** działająca Ollama z modelem; komiks z prób na dysku.
**Estimated effort:** 3 fazy; sprawdzenie przez użytkownika po pierwszej i trzeciej.

## Open Risks & Assumptions

- Podczas tłumaczenia procesor jest zajęty, więc czytnik może działać wolniej.
- Przerwanie czeka na bieżące zapytanie do modelu; zwykle to sekundy, a gdy Ollama się zawiesi, do 10 minut.
- Kod czytnika z S-06 nie przeszedł osobnego przeglądu, a ta zmiana go rozbudowuje.

## Success Criteria (Summary)

- Cały komiks da się przetłumaczyć i sprawdzić bez terminala.
- Kliknięcie pozycji raportu zaznacza właściwy dymek.
- Komenda `inkshift <plik>.cbz` wypisuje to samo co dotąd.
