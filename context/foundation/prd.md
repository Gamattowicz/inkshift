---
project: inkshift
version: 1
status: draft
created: 2026-12-26
context_type: greenfield
product_type: cli
target_scale:
  users: small
  qps: low
  data_volume: small
timeline_budget:
  mvp_weeks: 2
  hard_deadline: null
  after_hours_only: true
---

# inkshift — PRD

## Vision & Problem Statement

Właściciel kolekcji komiksów zapisanych na dysku jako pliki CBR ma je po angielsku. Czyta po angielsku, ale wolniej i mniej swobodnie niż po polsku, więc woli mieć polską wersję do przeczytania. Dziś nie ma jej skąd wziąć, więc czyta oryginał wolniej.

Pożądany przepływ: użytkownik wskazuje ścieżkę do pliku CBR, aplikacja go wczytuje i tworzy nowy plik (w v1: CBZ), w którym tekst dymków jest podmieniony z angielskiego na dobre polskie tłumaczenie. „Szybko” oznacza wydajność pracy aplikacji (czas przetworzenia pliku), nie tempo czytania. Insight: użytkownik nie zna gotowego narzędzia, które robi to end-to-end. Wygląd wyniku: użytkownik chce rozważyć (1) czystą podmianę tekstu w dymku i (2) zamalowanie dymka + nałożenie polskiego tekstu. Na v1 wybrał wariant 2; wariant 1 wraca, gdy całość działa.

## User & Persona

Właściciel kolekcji (jedyny użytkownik). Ma komiksy w plikach CBR na własnym dysku, zna angielski, ale po polsku czyta swobodniej i szybciej. Sięga po aplikację, gdy ma komiks tylko po angielsku i chce przeczytać polską wersję. Przetwarza jeden plik naraz.

## Success Criteria

MVP flow:
1. Użytkownik podaje aplikacji ścieżkę do pliku komiksu (CBR, CBZ lub PDF).
2. Aplikacja odczytuje angielski tekst z dymków.
3. Aplikacja tłumaczy tekst na polski.
4. Aplikacja tworzy nowy plik (CBZ) z podmienionymi dymkami, który użytkownik może czytać.

### Primary
- Powyższy przepływ działa end-to-end dla jednego pliku: ze wskazanego pliku powstaje nowy CBZ, w którym zwykłe dymki zawierają polskie tłumaczenie (dymek zamalowany, polski tekst nałożony).

### Secondary
- Polski tekst jest złożony fontem w stylu komiksowym.

### Guardrails
- Oryginalny plik nigdy nie jest modyfikowany ani nadpisywany; zawsze powstaje nowy plik.
- Nowy plik zawiera komplet stron w tej samej kolejności, bez utraty jakości obrazu poza dymkami.
- Polski tekst mieści się w dymku i jest czytelny (polskie znaki, sensowny rozmiar).

## User Stories

### US-01: Tłumaczenie jednego komiksu

- **Given** mam plik CBR z angielskimi dymkami na dysku
- **When** podaję aplikacji ścieżkę do tego pliku
- **Then** obok powstaje nowy plik `<tytuł>-PL.cbz`, w którym zwykłe dymki mają polskie tłumaczenie, a oryginał jest nietknięty

### US-02: Czytanie z przełącznikiem PL/EN

- **Given** mam w folderze komiks i jego polską wersję `-PL.cbz`
- **When** otwieram go w przeglądarce i naciskam przełącznik
- **Then** widzę tę samą stronę po angielsku, a po kolejnym naciśnięciu znów po polsku

## Functional Requirements

- FR-001: Użytkownik może wskazać aplikacji ścieżkę do pliku komiksu w formacie CBR, CBZ lub PDF. Priority: must-have
  > Socrates: Kontrargument rozważony: „pliki w kolekcji mają różne formaty; samo CBR/CBZ nie wystarczy”. Rozstrzygnięcie: v1 obsługuje na wejściu CBR, CBZ i PDF.
- FR-002: Aplikacja odczytuje angielski tekst ze zwykłych dymków na każdej stronie (ramki narratora są traktowane jak zwykłe dymki); dymek, którego nie odczyta, zostaje po angielsku i jest zgłoszony w raporcie. Priority: must-have
  > Socrates: Rozważone kontrargumenty (zawodny odczyt liternictwa komiksowego; kolejność dymków). Rozstrzygnięcie: brak kontrargumentu — zostaje bez zmian.
- FR-003: Aplikacja tłumaczy odczytany tekst na polski; przekleństwa zachowują siłę oryginału, bez cenzury i łagodzenia. Priority: must-have
  > Socrates: Rozważone kontrargumenty (utrata kontekstu przy tłumaczeniu dymek po dymku; polski tekst dłuższy od angielskiego). Rozstrzygnięcie: brak kontrargumentu — zostaje bez zmian.
- FR-004: Aplikacja zamalowuje oryginalny tekst w dymku i wpisuje w to miejsce polskie tłumaczenie; gdy tekst się nie mieści, zmniejsza font, a gdy zejdzie poniżej czytelnego minimum, zmniejsza go dalej, aż tekst się zmieści, i zgłasza taki dymek. Priority: must-have
  > Socrates: Kontrargumenty uznane: „zamalowanie zniszczy dymki z tłem” oraz „tekst się nie zmieści”. Rozstrzygnięcie: w v1 użytkownik akceptuje gorszy wygląd dymków z tłem; za długi tekst zmniejsza font, a dymek z fontem poniżej czytelnego minimum jest zgłaszany.
- FR-005: Aplikacja zapisuje wynik jako nowy plik CBZ obok oryginału, o nazwie `<tytuł>-PL.cbz`, nie naruszając oryginału; gdy taki plik już istnieje, dodaje kolejny numer: `<tytuł>-PL (2).cbz`. Priority: must-have
  > Socrates: Rozważone kontrargumenty (mieszane formaty w kolekcji; konflikt nazw przy ponownym uruchomieniu). Rozstrzygnięcie: brak kontrargumentu — zostaje bez zmian.
- FR-006: Polski tekst jest złożony fontem w stylu komiksowym, który ma pełny zestaw polskich znaków. Priority: nice-to-have
  > Socrates: Kontrargument uznany: „wiele fontów komiksowych nie ma polskich znaków”. Rozstrzygnięcie: font musi mieć pełny zestaw polskich znaków.
- FR-007: Użytkownik może uruchomić lokalny interfejs w przeglądarce, wybrać komiks z podanych folderów (jednego lub kilku), najpierw serię z półki serii albo ze spisu z boku, a potem zeszyt, i czytać go w jednym z pięciu widoków: dwie strony (domyślny), jedna strona, szerokość okna, przewijanie wszystkich stron, panel po panelu. Czytnik ma pełny ekran i pamięta ostatnią stronę komiksu. Lista pokazuje okładkę, postęp czytania i liczbę uwag z raportu każdego komiksu, a ostatnio czytane są na górze; można ją przeszukiwać po tytule i po folderze. Priority: nice-to-have
  > Rozstrzygnięcie 2026-12-28: przeglądarka zamiast okienkowego GUI. Lista z folderu zamiast okna wyboru pliku, bo przeglądarka nie podaje ścieżki, a wynik ma powstać obok oryginału. Lista obejmuje podfoldery. W widoku dwóch stron pierwsza jest sama, potem 2-3, 4-5 itd.; strona szersza niż wyższa (gotowa rozkładówka) jest pokazywana sama.
  > Rozstrzygnięcie 2026-12-28: wiele folderów zamiast jednego, każdy jako osobna grupa z podfolderami; lista z okładkami, postępem czytania, uwagami z raportu i szukaniem (roadmapa S-08). To nadal tylko wybór jednego komiksu do czytania lub tłumaczenia, nie przetwarzanie folderów.
  > Rozstrzygnięcie 2026-12-30: polską wersję rozpoznaje się po osobnym „PL” albo „polish” w nazwie pliku, a gdy nazwa tego nie mówi, użytkownik ustawia język ręcznie. Komiks można oznaczyć jako nieprzeczytany; miejsce czytania zmienia tylko przewracanie stron, nie oglądanie uwag.
  > Rozstrzygnięcie 2026-12-30: w oknie wyższym niż szerszym domyślny jest widok jednej strony. Skok na ostatnią stronę nie zmienia miejsca czytania i nie oznacza komiksu jako przeczytany. Przeczytany komiks czytany ponownie wraca na górę listy. Raport w czytniku idzie według stron, z jednym wpisem na dymek, i tak też liczone są uwagi na liście.
  > Rozstrzygnięcie 2026-12-30: przy ponad 900 zeszytach jedna długa lista była nie do przejrzenia. Lista zaczyna się od półki serii (seria to podfolder z komiksami), a spis serii z boku jest domyślnie zamknięty. Zastępuje to osobne grupy folderów i skok do folderu.
  > Rozstrzygnięcie 2026-12-30: z 55 zeszytów uznanych po nazwie za angielskie 33 były po polsku. Polską wersję rozpoznaje się też po nazwie grupy (911Comics, MStranslations), a przed tłumaczeniem po języku pierwszych dymków: gdy są po polsku, tłumaczenie staje, plik nie powstaje, a użytkownik oznacza zeszyt jako polski albo tłumaczy mimo to.
  > Rozstrzygnięcie 2026-12-30: całą serię można oznaczyć jako przeczytaną albo nieprzeczytaną.
  > Rozstrzygnięcie 2026-12-31: serię i zeszyt można oznaczyć jako ulubione, a filtr „Ulubione” pokazuje tylko je.
  > Rozstrzygnięcie 2027-01-01: na telefonie cała strona ma za małe litery, więc domyślny jest tam widok panel po panelu; stuknięcie prowadzi do następnego panelu, a wielkość ustawiona palcami zostaje. Równe kawałki strony odrzucono, bo panele rzadko leżą równo. Panele znajduje lokalny model.
  > Rozstrzygnięcie 2027-01-01: widok panel po panelu wzorowany na GlobalComix: panel na środku, reszta przyciemniona (słabiej, bo model czasem źle wytnie panel), płynne przejście także między stronami, a na początku każdej strony widok całości, żeby było widać kompozycję (można go wyłączyć na pasku). Na komputerze domyślny zostaje widok dwóch stron.
  > Rozstrzygnięcie 2027-01-01: pięć rzeczy wzorowanych na GlobalComix: na telefonie grupy serii jako rzędy przesuwane palcem, wybór widoku pod jednym przyciskiem „Widok”, numer zeszytu na okładce, duża okładka z przyciskiem do czytania w otwartej serii i widok z przewijaniem wszystkich stron.
  > Rozstrzygnięcie 2027-01-01: cztery rzeczy podpatrzone w Marvel Unlimited i WEBTOON: z czytnika można przejść do innego zeszytu serii przez rząd okładek, także na karcie końca; biblioteka pokazuje niezaczęte pliki z ostatnich 30 dni jako „Ostatnio dodane”; panel po panelu może pokazać całą stronę także na końcu; zeszyty serii można oglądać jako zwartą listę i od najnowszych. Własne listy czytania będą osobną zmianą.
  > Rozstrzygnięcie 2026-12-30: 96% zeszytów jest po polsku, więc filtr „Po polsku” znika, a „Zaczęte” zastępuje „Do przeczytania”. W serii czytanej od środka następny jest pierwszy nieprzeczytany po ostatnio przeczytanym.
- FR-008: Użytkownik może w czytniku jednym przyciskiem lub klawiszem przełączyć widoczną stronę lub obie widoczne strony między polską wersją a angielskim oryginałem. Priority: nice-to-have
  > Rozstrzygnięcie 2026-12-28: przełączane są całe strony, nie pojedynczy dymek.
- FR-009: Użytkownik może w przeglądarce uruchomić tłumaczenie jednego komiksu, widzieć postęp i raport, a z pozycji raportu przejść do danej strony, na której dymek jest zaznaczony ramką. Komenda w terminalu nadal działa. Priority: nice-to-have
  > Rozstrzygnięcie 2026-12-28: raport jest zapisany w pliku `-PL.cbz`. Trwające tłumaczenie można przerwać; plik wtedy nie powstaje. Komiks z polską wersją można po potwierdzeniu przetłumaczyć ponownie, do kolejnego pliku.

## Non-Functional Requirements

- Przetłumaczenie typowego zeszytu (~25 stron) trwa nie dłużej niż 15 minut.
- Podczas przetwarzania użytkownik stale widzi postęp (która strona jest przetwarzana, np. 12/25).
- Po zakończeniu użytkownik widzi raport dymków zgłoszonych przez aplikację (np. tekst nie zmieścił się powyżej czytelnego minimum fontu albo dymek nie został odczytany).
- Koszt przetłumaczenia jednego zeszytu nie przekracza 3 zł.

## Business Logic

Aplikacja sama rozstrzyga całe tłumaczenie: każdy zwykły dymek angielskiego komiksu zastępuje tekstem w naturalnym polskim języku komiksu, tak że na wyjściu powstaje ten sam komiks po polsku.

Wejście: angielski komiks (plik CBR, CBZ lub PDF). Wyjście: ten sam komiks po polsku (nowy plik CBZ). Miarą dobrego tłumaczenia jest naturalny polski język komiksu, a nie wierność słowo w słowo. Użytkownik nie ingeruje w tłumaczenie: wskazuje plik i dostaje gotowy wynik.

## Access Control

Jeden użytkownik; bez logowania i bez ról; aplikacja działa lokalnie na komputerze użytkownika, na jego plikach. Interfejs w przeglądarce jest dostępny tylko z tego komputera (`127.0.0.1`).

> Rozstrzygnięcie 2026-12-31: po uruchomieniu z `--wifi` interfejs otwiera też telefon tego samego użytkownika w tej samej sieci, po jednorazowym podaniu kodu. Telefon czyta i tłumaczy, a folderów i dysku nie widzi. Bez `--wifi` nic się nie zmienia, a strony i tekst nadal nie trafiają do internetu.

## Non-Goals

- Brak ręcznej korekty: v1 nie oferuje podglądu ani edycji tłumaczeń przed zapisem; wynik jest taki, jaki wyjdzie. Czytnik (FR-007, FR-008) pokazuje gotowe pliki i niczego w nich nie zmienia.
- Brak wielu plików naraz: v1 nie tłumaczy całych folderów/serii (lista komiksów w przeglądarce służy tylko do wyboru jednego) i nie dba o spójność imion i terminów między zeszytami.
- Brak czystej podmiany i trudnego tekstu: v1 nie robi wariantu 1 (czysta podmiana z odtworzeniem tła), nie tłumaczy onomatopei ani tekstu na tle rysunku.
- Brak innych języków: tylko angielski → polski.

## Open Questions

1. Jaki jest maksymalny dopuszczalny koszt przetłumaczenia jednego zeszytu? — Rozstrzygnięte 2026-12-27: 3 zł. Lokalny model nie ma opłat za zeszyt.
