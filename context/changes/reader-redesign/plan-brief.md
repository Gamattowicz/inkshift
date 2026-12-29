# Nowy wygląd listy i czytnika: streszczenie planu

> Pełny plan: `context/changes/reader-redesign/plan.md`; szkice: `context/changes/reader-redesign/mockups/`

## Co i po co

Nowy charakter aplikacji: nowoczesny, schludny i dynamiczny. Układ „katalogu” w barwach wkładki do kasety (granat, krem, czerwień, niebieski tusz), z pismem odręcznym tylko w kilku dużych miejscach.

## Punkt wyjścia

Jeden plik `reader.html` z jasnoniebieską, „dymkową” paletą i fontem Comic Neue. Funkcje są kompletne i przetestowane; zmienia się wygląd.

## Stan docelowy

Lista z dużym czytanym komiksem, falami tłumaczenia i paskami w kolorach serii; czytnik z segmentowym suwakiem, na którym widać uwagi; animowane przewracanie i przejścia. Opisane w `DESIGN.md`.

## Kluczowe decyzje

| Decyzja | Wybór | Dlaczego |
| --- | --- | --- |
| Pismo odręczne | tylko logo, duże tytuły, szukanie | wszędzie zaczęłoby męczyć |
| Numery „INK 002” | usunięte | zmieniałyby się po dodaniu komiksów |
| „Czytasz teraz” | duży jeden + półka do 5 | wygląd ze szkicu i nic nie znika |
| Fale | tylko podczas tłumaczenia | zawsze coś znaczą |
| Kolor serii | z okładki | pasuje do rysunku |
| Ruch | ze znaczeniem i przejścia | ma być dynamicznie |
| Przewracanie | krótkie przesunięcie | pokazuje kierunek, nie spowalnia |
| Telefon | ma działać, bez osobnego projektu | czytanie na laptopie i monitorze |

## Zakres

**W zakresie:** fonty w aplikacji, paleta i typografia na wszystkich ekranach, nowa góra listy, kafelki, suwak, panele, animacje, testy, README, `DESIGN.md`.

**Poza zakresem:** jasny motyw, osobny układ telefonu, liczba stron pod nieczytanymi, zmiany w tłumaczeniu i raporcie.

## Fazy

| Faza | Co daje | Główne ryzyko |
| --- | --- | --- |
| 1. Fundament | nowe fonty i kolory, zachowanie bez zmian | polskie znaki i kontrast |
| 2. Lista | duży czytany, fale, nowe kafelki | kolor z okładki, szukanie i duży blok |
| 3. Czytnik | pasek, suwak z uwagami, panele | suwak musi dalej działać jak natywny |
| 4. Ruch i dokumentacja | przewracanie, przejścia, `DESIGN.md` | płynność na dużych stronach |

**Warunki:** sieć raz, do pobrania fontów; prawdziwe tłumaczenie do ręcznych sprawdzeń.

## Ryzyka i założenia

- Caveat w polu szukania może okazać się mało czytelny; wtedy zostaje Jost.
- Kolory z okładek mogą wyjść podobne w seriach o zbliżonej grafice.

## Kryteria sukcesu

- Wszystkie dzisiejsze funkcje i skróty działają, testy przechodzą.
- Po polsku czy po angielsku widać od razu, a czytanie wieczorem nie męczy.
- Aplikacja wygląda jak na szkicach i ma własny charakter.
