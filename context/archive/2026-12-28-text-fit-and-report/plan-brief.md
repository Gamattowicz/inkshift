# Próg czytelności i kontury (S-04) — Plan Brief

> Full plan: `context/changes/text-fit-and-report/plan.md`

## What & Why

Polski tekst ma nie dotykać konturów dymków, a „bardzo mały tekst” ma być zgłaszany według progu sprawdzonego na urządzeniu użytkownika. W S-02 litery dotykały konturu w 33 z 224 dymków, a próg 1/140 wysokości strony był tymczasowy.

## Starting Point

`paint.py` wpisuje tekst wyśrodkowany w prostokątnym polu tekstu z detektora, z wierszami na pełną szerokość pola, więc w zaokrąglonych dymkach rogi tekstu wchodzą na kontur. Maska konturu (`kept`) jest już liczona przy zamalowaniu, ale nie jest używana przy wpisywaniu.

## Desired End State

Na komiksie z próby S-02 żadna polska litera nie styka się z konturem poza dymkami wypisanymi w nowej pozycji raportu „Tekst dotyka konturu”. Typowe dymki mają tekst tej samej wielkości co dziś. Próg czytelności wybrał użytkownik na stronie próbnej w swoim czytniku.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) |
| --- | --- | --- |
| Jednostka progu | Ułamek wysokości strony | Użytkownik czyta z całą stroną dopasowaną do ekranu. |
| Ustalenie progu | Strona próbna z 6 rozmiarami, od 1/200 do 1/100 | Prawdziwych małych dymków jest za mało (1 z 224). |
| Miejsce na tekst | Pole tekstu bez pikseli przy konturze; najpierw węższe łamanie, potem mniejszy font | Mała zmiana w `paint.py`; tam, gdzie dziś jest dobrze, nic się nie zmienia. |
| Odstęp od konturu | Brak styku (≥ 1 px) | Wybór użytkownika: najwięcej miejsca na tekst. |
| Brak miejsca bez styku | Font nie schodzi poniżej progu dla konturu; styk jest zgłaszany | Tekst zostaje czytelny, a użytkownik wie, co obejrzeć. |
| Sprawdzenie | Skrypt liczący styki (same liczby) + oględziny użytkownika | Liczba porównywalna z S-02, a strony nie opuszczają komputera. |

## Scope

**In scope:**
- Strona próbna i nowa wartość `MIN_FONT_SHARE`.
- Dopasowanie tekstu z testem styku w `paint.py`.
- Pozycja raportu „Tekst dotyka konturu”.
- Skrypt liczący styki.
- Testy i README.

**Out of scope:**
- Tekst w całym wnętrzu dymku i łamanie pod kształt dymku.
- Przesuwanie tekstu poza środek pola.
- Próg w ustawieniach.
- Większy odstęp od konturu.
- Niewykryte dymki i onomatopeje.

## Architecture / Approach

Zmiany są w `paint.py`. W pierwszym przebiegu każdy dymek zapamiętuje maskę konturu z oryginalnej strony. Przy wpisywaniu kandydaci (rozmiar od góry w dół, szerokość łamania od 100% do 60%) są rysowani w masce wycinka i odrzucani przy styku z konturem. Wygrywa pierwszy bez styku, nie mniejszy niż próg; jeśli takiego nie ma, tekst jest układany jak dziś. `paint_page` zwraca dodatkowo listę dymków ze stykiem, a komenda dopisuje ją do raportu.

## Phases at a Glance

| Phase | What it delivers | Key risk |
| --- | --- | --- |
| 1. Próg czytelności | Strona próbna, wybrany próg w kodzie i README | Sztuczna strona może wyglądać inaczej niż prawdziwe liternictwo |
| 2. Tekst z dala od konturu | Brak styku, nowa pozycja raportu, ocena na komiksie | Węższe łamanie może zmniejszyć tekst w ciasnych dymkach |

**Prerequisites:** komiks z próby S-02 (oryginał i wynik `-PL.cbz`) na dysku użytkownika; działająca Ollama z modelem.
**Estimated effort:** ok. 1–2 sesje.

## Open Risks & Assumptions

- Maska `kept` obejmuje wszystko, co dotyka brzegu wycinka. Rysunek wchodzący w pole też jest omijany, a to, czego program nie uznał za kontur, wyłapią tylko oględziny.
- Sposób liczenia 33 z 224 w S-02 nie został zapisany, więc punkt odniesienia liczy się od nowa nowym skryptem.

## Success Criteria (Summary)

- Poza zgłoszonymi dymkami żadna polska litera nie dotyka konturu na komiksie z próby.
- Tekst w typowych dymkach ma tę samą wielkość co w S-02, a zeszyt kończy się w mniej niż 15 minut.
- Próg „bardzo małego tekstu” odpowiada temu, co użytkownik uznał za czytelne na swoim urządzeniu.
