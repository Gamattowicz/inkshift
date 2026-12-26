# Odczyt tekstu z dymków (S-01) — Plan Brief

> Full plan: `context/changes/read-bubble-text/plan.md`

## What & Why

Komenda `inkshift plik.cbz` ma pokazać angielski tekst z dymków, strona po stronie. Odczyt liter komiksowych to najmniej pewna część produktu, więc sprawdzamy go przed budową tłumaczenia.

## Starting Point

Projekt to pusty szkielet: komenda tylko wypisuje powitanie. Przed planem powstała próba na 7 stronach, z której pochodzą wybrane narzędzia i ustawienia.

## Desired End State

Użytkownik podaje plik CBZ i widzi postęp, tekst dymków oraz podsumowanie problemów. Oryginał pozostaje nietknięty, a strony nie opuszczają komputera.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Sposób odczytu | Lokalnie, dwa darmowe modele | 0 zł, nic nie jest wysyłane, a próba wypadła dobrze. |
| Ramki narratora | Jak zwykłe dymki | Bez nich polski komiks byłby częściowo po angielsku. |
| Niepewny odczyt | Pokazany i oznaczony | Nic nie ginie i widać, gdzie odczyt zawodzi. |
| Model (ok. 170 MB) | Pobierany przy pierwszym użyciu | Repozytorium zostaje małe, a użytkownik nic nie robi ręcznie. |
| Uszkodzona strona | Pominięta i zgłoszona | Jedna strona nie psuje całego odczytu. |
| Próg sukcesu | 9 z 10 dymków zrozumiałych | Realny i sprawdzalny na kilku stronach. |
| Materiał do oceny | Nowoczesny, cyfrowy komiks | Taka jest większość kolekcji. |

## Scope

**In scope:** pliki CBZ, dymki i ramki narratora, postęp, podsumowanie, testy, uzupełnienie dokumentacji.

**Out of scope:** tłumaczenie i nowy plik (S-02), CBR (S-03), PDF (S-05), onomatopeje i napisy na rysunku, odczyt w chmurze.

## Architecture / Approach

`cbz.py` podaje strony → `bubbles.py` znajduje pola tekstu i je odczytuje → `__init__.py` wypisuje wynik. Odczyt zwraca też położenie dymków, którego użyje S-02.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Strony z pliku CBZ | Strony we właściwej kolejności, wykryte uszkodzenia | Nietypowe nazwy plików w archiwach |
| 2. Dymki i odczyt tekstu | Lista dymków z tekstem i pewnością | Niepoprawne ustawienia gubią całe dymki |
| 3. Komenda i sprawdzenie na prawdziwym komiksie | Działająca komenda i ocena jakości | Wynik poniżej 9 z 10 |

**Prerequisites:** internet przy pierwszym uruchomieniu; co najmniej jeden nowoczesny angielski komiks w CBZ.
**Estimated effort:** mała zmiana: 3 etapy, trzy pliki kodu i trzy pliki testów.

## Open Risks & Assumptions

- Próba objęła tylko jeden nowoczesny komiks, więc inny krój liter może wypaść gorzej. Rozstrzygnie to ocena w etapie 3.
- Próg pewności nie wyłapuje sklejonych słów ani fragmentów sąsiedniego dymku.
- Kolejność czytania jest przybliżona i może się mylić przy nietypowych układach kadrów.

## Success Criteria (Summary)

- Co najmniej 9 z 10 dymków w prawdziwym komiksie ma w pełni zrozumiały tekst.
- Postęp jest stale widoczny, a zeszyt kończy się w mniej niż 15 minut.
- Problemy są w podsumowaniu, a oryginalny plik się nie zmienia.
