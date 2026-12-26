---
project: inkshift
version: 1
status: draft
created: 2026-12-26
updated: 2026-12-26
prd_version: 1
main_goal: low-complexity
top_blocker: decisions
---

# Roadmap: inkshift

> Na podstawie `context/foundation/prd.md` (v1) i sprawdzonego stanu kodu.
> Edytuj w miejscu; zarchiwizuj, gdy zastąpi ją nowa wersja.
> Etapy są ułożone w kolejności zależności. Tabela „At a glance” to spis treści.

## Vision recap

Właściciel kolekcji komiksów ma je na dysku po angielsku, a swobodniej czyta po polsku. inkshift ma wczytać wskazany plik i utworzyć obok nowy CBZ, w którym zwykłe dymki zawierają naturalne polskie tłumaczenie. Oryginał zostaje nietknięty.

## North star

**S-02: użytkownik może wskazać angielski plik CBZ i dostać obok niego `<tytuł>-PL.cbz` z polskim tekstem w zwykłych dymkach, kompletem stron i nietkniętym oryginałem** — to główne kryterium sukcesu z PRD, na razie dla najprostszego formatu wejścia.

> „North star” oznacza tu najmniejszy pełny przepływ, który udowodni, że produkt działa. Stoi tak wcześnie, jak pozwalają zależności, bo reszta ma sens tylko wtedy, gdy ten etap się uda.

## At a glance

| ID | Change ID | Outcome (user can …) | Prerequisites | PRD refs | Status |
| --- | --- | --- | --- | --- | --- |
| S-01 | read-bubble-text | użytkownik może wskazać plik CBZ i zobaczyć angielski tekst odczytany ze zwykłych dymków, strona po stronie, z widocznym postępem | — | US-01, FR-001, FR-002, NFR (postęp) | done |
| S-02 | polish-cbz-output | użytkownik może wskazać angielski plik CBZ i dostać obok niego `<tytuł>-PL.cbz` z polskim tekstem w zwykłych dymkach, kompletem stron i nietkniętym oryginałem | S-01 | US-01, FR-003, FR-004, FR-005, NFR (czas przetwarzania, koszt) | proposed |
| S-03 | cbr-input | użytkownik może wskazać plik CBR i dostać taki sam polski CBZ jak dla wejścia CBZ | S-02 | US-01, FR-001 | proposed |
| S-04 | text-fit-and-report | użytkownik może przeczytać polski tekst dopasowany do dymków, a na końcu zobaczyć raport dymków nieodczytanych i takich, w których tekst się nie zmieścił | S-02 | FR-002, FR-004, NFR (raport) | proposed |
| S-05 | pdf-input | użytkownik może wskazać komiks w pliku PDF i dostać polski CBZ z kompletem stron w tej samej kolejności | S-02 | FR-001 | proposed |

## Baseline

Stan kodu na 2026-12-26, sprawdzony i potwierdzony przez użytkownika.

- **Frontend:** partial — komenda `inkshift` działa, ale tylko wypisuje powitanie (`src/inkshift/__init__.py`)
- **Backend / API:** absent — brak logiki przetwarzania komiksu; serwer nie jest potrzebny
- **Data:** absent — PRD nie wymaga bazy danych
- **Auth:** absent — niepotrzebne: jeden użytkownik, aplikacja lokalna
- **Deploy / infra:** absent — GitHub Actions jest tylko zapisane w `tech-stack.md`
- **Observability:** absent — postęp i raport dla użytkownika powstają w S-01 i S-04

## Foundations

Brak osobnych prac przygotowawczych. Żadna brakująca warstwa nie blokuje S-01, więc każdy element techniczny powstaje w pierwszym etapie, który go potrzebuje.

## Slices

### S-01: Odczyt tekstu z dymków

- **Outcome:** użytkownik może wskazać plik CBZ i zobaczyć angielski tekst odczytany ze zwykłych dymków, strona po stronie, z widocznym postępem
- **Change ID:** read-bubble-text
- **PRD refs:** US-01, FR-001, FR-002, NFR (postęp)
- **Prerequisites:** —
- **Parallel with:** —
- **Blockers:** —
- **Unknowns:**
  - Jakim sposobem odczytywać tekst z dymków? — Rozstrzygnięte: lokalnie, dwoma darmowymi modelami (wykrywanie dymków i RapidOCR); ramki narratora są traktowane jak zwykłe dymki.
  - Na których komiksach sprawdzamy odczyt? — Rozstrzygnięte: na nowoczesnym, cyfrowym komiksie w CBZ; próg to 9 z 10 dymków w pełni zrozumiałych.
- **Risk:** Odczyt liternictwa komiksowego jest najmniej pewną częścią produktu; jeśli zawiedzie, lepiej wiedzieć o tym przed budową tłumaczenia i podmiany dymków.
- **Status:** done

### S-02: Polski CBZ z podmienionymi dymkami

- **Outcome:** użytkownik może wskazać angielski plik CBZ i dostać obok niego `<tytuł>-PL.cbz` z polskim tekstem w zwykłych dymkach, kompletem stron i nietkniętym oryginałem
- **Change ID:** polish-cbz-output
- **PRD refs:** US-01, FR-003, FR-004, FR-005, NFR (czas przetwarzania, koszt)
- **Prerequisites:** S-01
- **Parallel with:** —
- **Blockers:** —
- **Unknowns:**
  - Jakim sposobem tłumaczyć tekst na naturalny polski? — Owner: użytkownik, w trakcie `/10x-plan`. Block: no.
  - Jaki jest maksymalny koszt przetłumaczenia zeszytu? Kwotę trzeba ustalić przy planowaniu tego etapu, na podstawie szacunku kosztów, a przed implementacją. — Owner: użytkownik. Block: no.
  - Co zrobić, gdy `<tytuł>-PL.cbz` już istnieje? — Owner: użytkownik. Block: no.
- **Risk:** To pierwszy moment, w którym powstaje komiks do czytania; dopasowanie zbyt długiego tekstu dochodzi dopiero w S-04, więc część dymków może tu jeszcze wyglądać źle.
- **Status:** proposed

### S-03: Komiksy CBR

- **Outcome:** użytkownik może wskazać plik CBR i dostać taki sam polski CBZ jak dla wejścia CBZ
- **Change ID:** cbr-input
- **PRD refs:** US-01, FR-001
- **Prerequisites:** S-02
- **Parallel with:** S-04, S-05
- **Blockers:** —
- **Unknowns:**
  - Czy użytkownik zgadza się doinstalować osobny program do rozpakowywania CBR, jeśli okaże się potrzebny? — Owner: użytkownik. Block: no.
- **Risk:** Kolekcja to głównie CBR, więc ten etap jako pierwszy otwiera ją bez ręcznego przepakowywania; stoi po S-02, żeby format wejścia nie komplikował głównego przepływu.
- **Status:** proposed

### S-04: Dopasowanie tekstu i raport

- **Outcome:** użytkownik może przeczytać polski tekst dopasowany do dymków, a na końcu zobaczyć raport dymków nieodczytanych i takich, w których tekst się nie zmieścił
- **Change ID:** text-fit-and-report
- **PRD refs:** FR-002, FR-004, NFR (raport)
- **Prerequisites:** S-02
- **Parallel with:** S-03, S-05
- **Blockers:** —
- **Unknowns:**
  - Jaki najmniejszy rozmiar tekstu jest jeszcze czytelny? — Owner: użytkownik, na podstawie stron z S-02. Block: no.
- **Risk:** Polski tekst bywa dłuższy od angielskiego; próg czytelności łatwiej ustalić na prawdziwych stronach z S-02 niż z góry.
- **Status:** proposed

### S-05: Komiksy PDF

- **Outcome:** użytkownik może wskazać komiks w pliku PDF i dostać polski CBZ z kompletem stron w tej samej kolejności
- **Change ID:** pdf-input
- **PRD refs:** FR-001
- **Prerequisites:** S-02
- **Parallel with:** S-03, S-04
- **Blockers:** —
- **Unknowns:** —
- **Risk:** Zamiana stron PDF na obrazy może pogorszyć jakość, czego PRD zabrania; stoi na końcu, bo kolekcja to głównie CBR.
- **Status:** proposed

## Backlog Handoff

| Roadmap ID | Change ID | Suggested issue title | Ready for `/10x-plan` | Notes |
| --- | --- | --- | --- | --- |
| S-01 | read-bubble-text | Odczyt angielskiego tekstu z dymków w pliku CBZ | yes | Uruchom `/10x-plan read-bubble-text` |
| S-02 | polish-cbz-output | Tłumaczenie komiksu CBZ na polski i zapis nowego pliku | no | Czeka na S-01 |
| S-03 | cbr-input | Obsługa plików CBR na wejściu | no | Czeka na S-02 |
| S-04 | text-fit-and-report | Dopasowanie tekstu do dymków i raport problemów | no | Czeka na S-02 |
| S-05 | pdf-input | Obsługa plików PDF na wejściu | no | Czeka na S-02 |

## Open Roadmap Questions

1. **Jaki jest maksymalny dopuszczalny koszt przetłumaczenia jednego zeszytu (kwota w zł)?** — Owner: użytkownik. Block: niczego teraz; do ustalenia przed implementacją S-02. Odczyt tekstu (S-01) jest lokalny i darmowy.
2. **Czy tekst komiksu może być wysyłany do zewnętrznej usługi w celu tłumaczenia?** PRD mówi, że aplikacja działa lokalnie, a notatki wspominają o LLM. Odczyt (S-01) jest lokalny, więc pytanie dotyczy już tylko tłumaczenia. — Owner: użytkownik. Block: niczego teraz; odpowiedź wpływa na wybór sposobu tłumaczenia (S-02).

## Parked

- **Font w stylu komiksowym (FR-006)** — nie jest konieczny (nice-to-have), a celem jest prostota. Pełny zestaw polskich znaków obowiązuje już od S-02.
- **GitHub Actions** — zapisane w `tech-stack.md`, ale PRD tego nie wymaga; wraca, gdy będą testy do uruchamiania.
- **Ręczna korekta i podgląd tłumaczeń** — PRD §Non-Goals.
- **Wiele plików naraz oraz spójność imion i terminów między zeszytami** — PRD §Non-Goals.
- **Czysta podmiana z odtworzeniem tła, onomatopeje, tekst na tle rysunku** — PRD §Non-Goals.
- **Inne języki niż angielski → polski** — PRD §Non-Goals.

## Done

- **S-01: użytkownik może wskazać plik CBZ i zobaczyć angielski tekst odczytany ze zwykłych dymków, strona po stronie, z widocznym postępem** — Archived 2026-12-26 → `context/archive/2026-12-26-read-bubble-text/`. Lesson: —.
