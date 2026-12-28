# Polski CBZ z podmienionymi dymkami (S-02) — Plan Brief

> Full plan: `context/changes/polish-cbz-output/plan.md`

## What & Why

Komenda `inkshift plik.cbz` ma utworzyć obok oryginału polską wersję komiksu. To główny cel produktu: użytkownik swobodniej czyta po polsku, a ma komiksy tylko po angielsku.

## Starting Point

Aplikacja odczytuje już angielski tekst dymków razem z ich położeniem, ale tylko go wypisuje. Przed planem powstała próba tłumaczenia, zamalowania i zapisu na prawdziwym zeszycie.

## Desired End State

Użytkownik podaje plik CBZ, widzi postęp i po kilku minutach ma `<tytuł>-PL.cbz` z kompletem stron. Na końcu dostaje raport dymków do sprawdzenia. Oryginał jest nietknięty, a nic nie opuszcza komputera.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Tłumaczenie | Lokalny model przez Ollamę | Bez opłat za zeszyt, a tekst nie jest wysyłany. |
| Model | Bielik 11B v3.2 (Q8) | Użytkownik wybrał go po porównaniu z Gemmą 4 12B na własnym komiksie. |
| Przekleństwa | Bez cenzury, z siłą oryginału | Użytkownik chce poprawnego, dorosłego tłumaczenia. |
| Limit kosztu | 3 zł za zeszyt | Zapisany w PRD; model lokalny go nie zużywa. |
| Niepewne dymki | Przetłumaczone i zgłoszone | Większość da się zrozumieć z kontekstu, a nic nie ginie. |
| Zmienione strony | Bezstratny WebP | Poza dymkami każdy piksel zostaje taki sam. |
| Za długi tekst | Mniejszy font i wpis w raporcie | Cały komiks ma być po polsku. |
| Plik już istnieje | Kolejny numer, `-PL (2).cbz` | Można porównać wersje i nic nie znika. |
| Font | Comic Neue Bold | Komiksowy, z polskimi literami, na wolnej licencji. |

## Scope

**In scope:** tłumaczenie dymków i ramek narratora, zamalowanie i polski tekst, nowy CBZ, raport, testy, dokumentacja.

**Out of scope:** CBR (S-03), PDF (S-05), ostateczny próg czytelności i omijanie konturów (S-04), dymki niewykryte przez detektor, chmura, ręczna korekta.

## Architecture / Approach

Strona po stronie: `cbz.py` podaje stronę → `bubbles.py` czyta dymki → `translate.py` tłumaczy je z kontekstem poprzedniej strony → `paint.py` zamalowuje i wpisuje tekst. Na końcu `cbz.py` zapisuje nowy plik, kopiując niezmienione strony bajt w bajt.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Lokalne tłumaczenie | Polskie teksty dymków | Jakość dialogów z małego modelu |
| 2. Polska strona i nowy plik | Podmienione dymki i zapisany CBZ | Uszkodzenie rysunku lub konturów |
| 3. Komenda, raport i ocena | Działająca całość i dokumentacja | Wynik poniżej 9 z 10 |

**Prerequisites:** spełnione: Ollama i Bielik v3.2 są zainstalowane.
**Estimated effort:** średnia zmiana: 3 etapy, dwa nowe pliki kodu i dwa nowe pliki testów.

## Open Risks & Assumptions

- W zdaniach próbnych oba modele robiły błędy: Gemma „nocnego czaplę”, Bielik „dobra pani” (good grief). Oba czasem łagodzą przekleństwa. O jakości rozstrzyga ocena na prawdziwym komiksie.
- Próba objęła jeden zeszyt. Inny styl dymków, zwłaszcza na tle rysunku, może wyglądać gorzej.
- W 33 z 224 dymków litery dotykały konturu; poprawia to dopiero S-04.
- Czytnik użytkownika musi obsługiwać WebP. Sprawdza to etap 3, a zmiana na PNG jest mała.

## Success Criteria (Summary)

- Co najmniej 9 z 10 dymków ma poprawne i naturalne polskie tłumaczenie.
- Nowy plik ma komplet stron w tej samej kolejności, a oryginał się nie zmienia.
- Zeszyt kończy się w mniej niż 15 minut, a wszystkie dymki z problemem są w raporcie.
