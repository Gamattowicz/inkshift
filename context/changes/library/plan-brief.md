# Biblioteka komiksów (S-08) — Plan Brief

> Full plan: `context/changes/library/plan.md`

## What & Why

Lista komiksów w czytniku pokazuje dziś jeden folder jako gołe tytuły, a ostatnia strona mieści się w cookie tylko dla ok. 30 komiksów. S-08 zamienia listę w bibliotekę całej kolekcji: kilka folderów, okładki, postęp czytania, uwagi z raportu i szukanie.

## Starting Point

`inkshift gui [folder]` przegląda jeden folder z podfolderami, a identyfikator komiksu to ścieżka względem niego. Pozycje czytania są w cookie; raport czyta się z archiwum PL przy każdym otwarciu.

## Desired End State

`inkshift gui` otwiera bibliotekę zapisanych folderów, ustawianych w sekcji „Foldery” przez przeglądanie dysku. Lista to siatka okładek w grupach folderów, z postępem („str. 12 z 30” / „Przeczytany”), znaczkiem „3 uwagi” i paskiem „Czytasz teraz”. Szukanie działa po tytule i folderze, bez polskich znaków. Postęp przetrwa restart, zmianę portu i inną przeglądarkę.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Ustawianie folderów | Sekcja „Foldery” w czytniku | Wybór użytkownika: wygoda na co dzień bez terminala. |
| Wybór folderu | Przeglądanie dysku na serwerze + pole na ścieżkę | Przeglądarka nie poda ścieżki z okna wyboru, a ręczne ścieżki do `/mnt/c` są podatne na literówki. |
| `inkshift gui <folder>` | Dopisuje folder do listy | Jedno źródło prawdy, stare polecenie dalej działa. |
| Postęp czytania | Plik JSON na serwerze (`~/.local/share/inkshift/`) | Bez limitu cookie, niezależny od portu i przeglądarki. |
| „Przeczytany” | Po zobaczeniu ostatniej strony | Zero dodatkowych kliknięć. |
| Stare pozycje z cookie | Zaczynamy od zera | Czytnik ma kilka dni; kod przejściowy nie jest wart kilkunastu pozycji. |
| Układ listy | Siatka okładek | Wygląda jak biblioteka i najlepiej wykorzystuje okładki. |
| Znaczek | Liczba wszystkich pozycji raportu | Ta sama liczba co po tłumaczeniu. |
| Ostatnio czytane | Pasek „Czytasz teraz” na górze | Foldery zostają w przewidywalnej kolejności. |
| Szukanie | Tytuł i nazwy folderów, bez polskich znaków | Znajduje i zeszyt, i serię. |
| Identyfikator komiksu | Pełna ścieżka pliku | Ten sam `a.cbz` w dwóch folderach musi się różnić; nadal tylko klucz listy. |
| Zagnieżdżone foldery | Odrzucane z komunikatem | Inaczej komiksy byłyby na liście podwójnie. |

## Scope

**In scope:** zapisane foldery i sekcja „Foldery”, przeglądanie dysku, grupy folderów, postęp na serwerze, „Czytasz teraz”, okładki w siatce, znaczek uwag, szukanie, README i AGENTS.md.

**Out of scope:** usuwanie plików, obserwowanie folderów, czyszczenie starych okładek, przenoszenie pozycji z cookie, ręczne „przeczytany”, sortowanie, synchronizacja między komputerami, funkcje czytnika z S-09, CBR i PDF, nowe zależności.

## Architecture / Approach

Nowy moduł `library.py` trzyma foldery (`~/.config/inkshift/folders.json`), postęp (`~/.local/share/inkshift/progress.json`), okładki (`~/.cache/inkshift/covers/`) i liczby uwag w pamięci. `web.py` dodaje adresy `/api/folders`, `/api/dirs`, `/api/progress` i `/cover` z dotychczasowymi regułami bezpieczeństwa; `reader.html` przebudowuje listę.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Wiele folderów | Sekcja „Foldery”, grupy, pełne ścieżki jako identyfikatory | Zmiana identyfikatora dotyka zadania, raportu i linków. |
| 2. Postęp czytania | „str. 12 z 30”, „Przeczytany”, „Czytasz teraz” | Zapisy z wielu wątków przy każdej zmianie strony. |
| 3. Okładki i siatka | Lista jako siatka okładek | Generowanie okładek obciąża procesor podczas tłumaczenia. |
| 4. Znaczek, szukanie, dokumentacja | „3 uwagi”, pole szukania | Pierwsze wejście na listę czyta wszystkie raporty. |

**Prerequisites:** S-07 zakończone; FR-007 zaktualizowane (2026-12-28).
**Estimated effort:** ~3-4 sesje, po jednej na fazę.

## Open Risks & Assumptions

- Foldery na `/mnt/c` w WSL przegląda się wolno; plan ogranicza skanowanie, ale pierwsze wejście na dużą listę może trwać kilka sekund.
- Testy muszą przekierować katalogi XDG, zanim cokolwiek zapisze listę folderów lub postęp.

## Success Criteria (Summary)

- Kolekcja z kilku folderów jest widoczna w jednej bibliotece z okładkami i daje się przeszukać.
- Powrót do lektury to jedno kliknięcie w „Czytasz teraz”, także po restarcie.
- Uwagi z raportu są widoczne na liście i prowadzą do raportu.
