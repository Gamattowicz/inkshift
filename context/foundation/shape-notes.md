---
project: inkshift
context_type: greenfield
created: 2026-12-26
updated: 2026-12-26
product_type: cli
target_scale:
  users: small
  qps: low
  data_volume: small
timeline_budget:
  mvp_weeks: 2
  hard_deadline: null
  after_hours_only: true
checkpoint:
  current_phase: 8
  phases_completed: [1, 2, 3, 4, 5, 6, 7]
  gray_areas_resolved:
    - topic: "wygląd przetłumaczonej strony"
      decision: "v1: wariant 2 — dymek zamalowany i polski tekst nałożony; wariant 1 (czysta podmiana) odłożony do czasu, aż całość działa"
    - topic: "format pliku wynikowego"
      decision: "wejście CBR, CBZ lub PDF; wyjście CBZ obok oryginału jako <tytuł>-PL.cbz"
    - topic: "zakres tekstu w v1"
      decision: "tylko zwykłe dymki; bez onomatopei i tekstu na tle rysunku"
    - topic: "skala przetwarzania"
      decision: "jeden plik CBR naraz"
    - topic: "persona"
      decision: "tylko właściciel (jeden użytkownik)"
    - topic: "rodzaj produktu"
      decision: "narzędzie wiersza poleceń; interfejs graficzny ewentualnie w v2"
    - topic: "przewaga / insight"
      decision: "użytkownik nie zna gotowego narzędzia robiącego to end-to-end"
  frs_drafted: 6
  quality_check_status: accepted
---

# inkshift — shape notes

Seed idea (verbatim): "chce stworzyc aplikacje, ktora pozwoli mi szybko przetlumacz komiksy, ktore mam na dysku z jezyka angielskiego na polski"

Doprecyzowanie (verbatim): "mowiac szybko mam na mysli efektywnosc pracy aplikacji, bo myslalem o tym, ze mam niby taki plik cbr z dymkami po angielsku, wskazuje sciezke aplikacji ona sobie zaczytuje i tworzy nowy cbr gdzie podmienia dymki z angielskiego na wersje polska i uzywa np. llm, zeby przetlumaczyc dobrze i szybko tekst"

## Vision & Problem Statement

Właściciel kolekcji komiksów zapisanych na dysku jako pliki CBR ma je po angielsku. Czyta po angielsku, ale wolniej i mniej swobodnie niż po polsku, więc woli mieć polską wersję do przeczytania. Dziś nie ma jej skąd wziąć, więc czyta oryginał wolniej.

Pożądany przepływ: użytkownik wskazuje ścieżkę do pliku CBR, aplikacja go wczytuje i tworzy nowy plik (w v1: CBZ), w którym tekst dymków jest podmieniony z angielskiego na dobre polskie tłumaczenie. „Szybko” oznacza wydajność pracy aplikacji (czas przetworzenia pliku), nie tempo czytania. Insight: użytkownik nie zna gotowego narzędzia, które robi to end-to-end.

Wygląd wyniku: użytkownik chce rozważyć (1) czystą podmianę tekstu w dymku i (2) zamalowanie dymka + nałożenie polskiego tekstu. Na v1 wybrał wariant 2; wariant 1 wraca, gdy całość działa.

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

## Timeline

`timeline_budget.mvp_weeks: 2` — szacunek użytkownika, „nie jest to sztywne”. Zakres zawężony w kroku 3 (wyjście CBZ, tylko wariant 2, tylko zwykłe dymki).

## User Stories

### US-01: Tłumaczenie jednego komiksu

- **Given** mam plik CBR z angielskimi dymkami na dysku
- **When** podaję aplikacji ścieżkę do tego pliku
- **Then** obok powstaje nowy plik `<tytuł>-PL.cbz`, w którym zwykłe dymki mają polskie tłumaczenie, a oryginał jest nietknięty

## Functional Requirements

- FR-001: Użytkownik może wskazać aplikacji ścieżkę do pliku komiksu w formacie CBR, CBZ lub PDF. Priority: must-have
  > Socrates: Kontrargument rozważony: „pliki w kolekcji mają różne formaty; samo CBR/CBZ nie wystarczy”. Rozstrzygnięcie: v1 obsługuje na wejściu CBR, CBZ i PDF.
- FR-002: Aplikacja odczytuje angielski tekst ze zwykłych dymków na każdej stronie; dymek, którego nie odczyta, zostaje po angielsku i jest zgłoszony w raporcie. Priority: must-have
  > Socrates: Rozważone kontrargumenty (zawodny odczyt liternictwa komiksowego; kolejność dymków). Rozstrzygnięcie: brak kontrargumentu — zostaje bez zmian.
- FR-003: Aplikacja tłumaczy odczytany tekst na polski. Priority: must-have
  > Socrates: Rozważone kontrargumenty (utrata kontekstu przy tłumaczeniu dymek po dymku; polski tekst dłuższy od angielskiego). Rozstrzygnięcie: brak kontrargumentu — zostaje bez zmian.
- FR-004: Aplikacja zamalowuje oryginalny tekst w dymku i wpisuje w to miejsce polskie tłumaczenie; gdy tekst się nie mieści, zmniejsza font nie poniżej czytelnego minimum i wtedy zgłasza taki dymek. Priority: must-have
  > Socrates: Kontrargumenty uznane: „zamalowanie zniszczy dymki z tłem” oraz „tekst się nie zmieści”. Rozstrzygnięcie: w v1 użytkownik akceptuje gorszy wygląd dymków z tłem; za długi tekst zmniejsza font do czytelnego minimum, poniżej którego aplikacja zgłasza dymek.
- FR-005: Aplikacja zapisuje wynik jako nowy plik CBZ obok oryginału, o nazwie `<tytuł>-PL.cbz`, nie naruszając oryginału. Priority: must-have
  > Socrates: Rozważone kontrargumenty (mieszane formaty w kolekcji; konflikt nazw przy ponownym uruchomieniu). Rozstrzygnięcie: brak kontrargumentu — zostaje bez zmian.
- FR-006: Polski tekst jest złożony fontem w stylu komiksowym, który ma pełny zestaw polskich znaków. Priority: nice-to-have
  > Socrates: Kontrargument uznany: „wiele fontów komiksowych nie ma polskich znaków”. Rozstrzygnięcie: font musi mieć pełny zestaw polskich znaków.

## Non-Functional Requirements

- Przetłumaczenie typowego zeszytu (~25 stron) trwa nie dłużej niż 15 minut.
- Podczas przetwarzania użytkownik stale widzi postęp (która strona jest przetwarzana, np. 12/25).
- Po zakończeniu użytkownik widzi raport dymków zgłoszonych przez aplikację (np. tekst nie zmieścił się powyżej czytelnego minimum fontu albo dymek nie został odczytany).
- Koszt przetłumaczenia jednego zeszytu nie przekracza ustalonej kwoty — kwota nieustalona (do Open Questions).

## Business Logic

Aplikacja sama rozstrzyga całe tłumaczenie: każdy zwykły dymek angielskiego komiksu zastępuje tekstem w naturalnym polskim języku komiksu, tak że na wyjściu powstaje ten sam komiks po polsku.

Wejście: angielski komiks (plik CBR, CBZ lub PDF). Wyjście: ten sam komiks po polsku (nowy plik CBZ). Miarą dobrego tłumaczenia jest naturalny polski język komiksu, a nie wierność słowo w słowo. Użytkownik nie ingeruje w tłumaczenie: wskazuje plik i dostaje gotowy wynik.

## Access Control

Jeden użytkownik; bez logowania i bez ról; aplikacja działa lokalnie na komputerze użytkownika, na jego plikach.

## Non-Goals

- Brak ręcznej korekty: v1 nie oferuje podglądu ani edycji tłumaczeń przed zapisem; wynik jest taki, jaki wyjdzie.
- Brak wielu plików naraz: v1 nie tłumaczy całych folderów/serii i nie dba o spójność imion i terminów między zeszytami.
- Brak czystej podmiany i trudnego tekstu: v1 nie robi wariantu 1 (czysta podmiana z odtworzeniem tła), nie tłumaczy onomatopei ani tekstu na tle rysunku.
- Brak innych języków: tylko angielski → polski.

## Open Questions

1. Jaki jest maksymalny dopuszczalny koszt przetłumaczenia jednego zeszytu (kwota w zł)? — użytkownik: „nie wiem”. Właściciel: użytkownik.

## Quality cross-check

Wszystkie elementy obecne (Access Control, Business Logic, artefakty, timeline ≤ 3 tyg., Non-Goals). Status: accepted.

## Forward: tech-stack

- Użytkownik wspomniał o użyciu „np. LLM”, żeby tłumaczyć dobrze i szybko — informacja dla etapu wyboru technologii, nie decyzja PRD.
