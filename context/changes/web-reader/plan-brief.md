# Czytnik w przeglądarce z przełącznikiem PL/EN (S-06) — Plan Brief

> Full plan: `context/changes/web-reader/plan.md`

## What & Why

Lokalny czytnik w przeglądarce, żeby korzystanie z inkshift było łatwiejsze i przyjemniejsze. Jednym przyciskiem można podejrzeć, jak wyglądał tekst oryginału.

## Starting Point

Działa tylko komenda w terminalu, która tworzy `<tytuł>-PL.cbz`. Strona N wyniku odpowiada stronie N oryginału, więc oba pliki wystarczą do przełączania.

## Desired End State

`uv run inkshift gui <folder>` wypisuje adres, pod którym jest lista komiksów. Komiks otwiera się po polsku na ostatnio czytanej stronie, a spacja lub przycisk pokazuje oryginał w tym samym miejscu.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Forma | Przeglądarka i serwer na `127.0.0.1` | Działa z WSL, a strony nie opuszczają komputera. |
| Technika | Biblioteka standardowa i jeden plik HTML | Bez nowych zależności i budowania frontendu. |
| Główny widok | Dwie strony: 1, potem 2-3, 4-5 | Wybór użytkownika. |
| Pozostałe widoki | Jedna strona, szerokość okna | Użytkownik chce kilku trybów; te dwa dobrał plan. |
| Gotowa rozkładówka | Szeroka strona sama, parowanie rusza od następnej | Taka strona już zawiera dwie. |
| Przełącznik | Całe widoczne strony | Nie wymaga zapisywania pozycji dymków. |
| Lista | Folder z podfolderami | Wybór użytkownika. |
| Kilka wersji PL | Najnowszy plik | Zwykle to najlepszy wynik; starsze zostają na dysku. |
| Pamięć strony | Tak, w przeglądarce | Wybór użytkownika; nie wymaga bazy ani plików. |

## Scope

**In scope:** lista komiksów, trzy widoki, przełącznik PL/EN, pamięć strony, testy, dokumentacja.

**Out of scope:** tłumaczenie z przeglądarki (S-07), CBR i PDF, przełączanie dymków, edycja, ciągłe przewijanie, dostęp z innych urządzeń.

## Architecture / Approach

`cbz.py` podaje wymiary i bajty pojedynczych stron. Nowy `web.py` łączy oryginał z wersją PL, układa strony w pary i udostępnia je lokalnie, tylko do odczytu. `reader.html` wyświetla wynik i trzyma obie wersje w pamięci, więc przełączenie nie czeka na wczytanie.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Serwer i dane | `inkshift gui`, lista, układ stron, obrazy, testy | Dostęp do plików spoza folderu; pilnują tego testy |
| 2. Czytnik | Interfejs, trzy widoki, przełącznik, pamięć, dokumentacja | Mignięcie przy przełączaniu dużych stron |

**Prerequisites:** komiks z prób i jego wersja PL na dysku; Ollama nie jest potrzebna.
**Estimated effort:** 2 fazy, po każdej sprawdzenie przez użytkownika.

## Open Risks & Assumptions

- Adres `127.0.0.1` z WSL powinien działać w przeglądarce Windows; sprawdza to pierwsza faza.
- Zachowania strony w przeglądarce nie sprawdza pytest, tylko ręczne kroki z fazy 2.
- Stały port 8765 może być zajęty; wtedy komenda kończy się komunikatem.

## Success Criteria (Summary)

- Cały komiks da się przeczytać w widoku dwóch stron we właściwej kolejności.
- Przełączenie PL/EN jest natychmiastowe i nie przesuwa obrazu.
- Żaden plik komiksu się nie zmienia.
