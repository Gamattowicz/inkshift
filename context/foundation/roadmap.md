---
project: inkshift
version: 1
status: draft
created: 2026-12-26
updated: 2026-12-29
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
| S-02 | polish-cbz-output | użytkownik może wskazać angielski plik CBZ i dostać obok niego `<tytuł>-PL.cbz` z polskim tekstem w zwykłych dymkach, kompletem stron i nietkniętym oryginałem | S-01 | US-01, FR-003, FR-004, FR-005, FR-006, NFR (czas przetwarzania, koszt, raport) | done |
| S-03 | cbr-input | użytkownik może wskazać plik CBR i dostać taki sam polski CBZ jak dla wejścia CBZ | S-02 | US-01, FR-001 | done |
| S-04 | text-fit-and-report | użytkownik może przeczytać polski tekst, który nie dotyka konturów dymków, a za małe litery są zgłaszane według progu ustalonego na prawdziwych stronach | S-02 | FR-004 | done |
| S-05 | pdf-input | użytkownik może wskazać komiks w pliku PDF i dostać polski CBZ z kompletem stron w tej samej kolejności | S-02 | FR-001 | parked |
| S-06 | web-reader | użytkownik może otworzyć w przeglądarce komiks z listy i jednym przyciskiem przełączać stronę między polską wersją a oryginałem | S-02 | US-02, FR-007, FR-008 | done |
| S-07 | web-translate | użytkownik może w przeglądarce uruchomić tłumaczenie komiksu, widzieć postęp i przejść z raportu do strony | S-06 | FR-009, NFR (postęp, raport) | done |
| S-08 | library | użytkownik widzi na liście komiksy z kilku folderów jako osobne grupy, z okładkami, postępem czytania i liczbą uwag z raportu, ostatnio czytane na górze, i może szukać po tytule | S-07 | FR-007 (zmiana: wiele folderów zamiast jednego; rozszerzenie), FR-009 | done |
| S-09 | reader-comfort | użytkownik może powiększać stronę, zajrzeć do oryginału przytrzymując klawisz, skakać po stronach przez siatkę miniatur i suwak z podglądem, przejść na końcu do następnego zeszytu, zobaczyć ściągę skrótów pod `?`, przewracać strony bez czekania i widzieć postęp tłumaczenia w tytule karty | S-08 | FR-007, FR-008, FR-009 (rozszerzenie) | done |

Ustalona kolejność dalszych prac (2026-12-29): S-03, potem S-09. S-03 wrócił z odłożonych decyzją użytkownika, bo część kolekcji to pliki CBR, także z rozszerzeniem `.cbz`. S-05 jest odłożony (zob. „Parked”).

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
- **PRD refs:** US-01, FR-003, FR-004, FR-005, FR-006, NFR (czas przetwarzania, koszt, raport)
- **Prerequisites:** S-01
- **Parallel with:** —
- **Blockers:** —
- **Unknowns:**
  - Jakim sposobem tłumaczyć tekst na naturalny polski? — Rozstrzygnięte: lokalnie, modelem Bielik 11B v3.2 przez Ollamę.
  - Jaki jest maksymalny koszt przetłumaczenia zeszytu? — Rozstrzygnięte: 3 zł; model lokalny nie ma opłat za zeszyt.
  - Co zrobić, gdy `<tytuł>-PL.cbz` już istnieje? — Rozstrzygnięte: powstaje plik z kolejnym numerem, `<tytuł>-PL (2).cbz`.
- **Risk:** To pierwszy moment, w którym powstaje komiks do czytania; próg czytelności jest tymczasowy, a litery mogą dotykać konturów do czasu S-04.
- **Status:** done

### S-03: Komiksy CBR

- **Outcome:** użytkownik może wskazać plik CBR i dostać taki sam polski CBZ jak dla wejścia CBZ
- **Change ID:** cbr-input
- **PRD refs:** US-01, FR-001
- **Prerequisites:** S-02
- **Parallel with:** S-04, S-05
- **Blockers:** —
- **Unknowns:**
  - Czy użytkownik zgadza się doinstalować osobny program do rozpakowywania CBR, jeśli okaże się potrzebny? — Owner: użytkownik. Block: no.
- **Risk:** Kolekcja to głównie CBR, więc ten etap jako pierwszy otwiera ją bez ręcznego przepakowywania; stoi po S-02, żeby format wejścia nie komplikował głównego przepływu. Format trzeba rozpoznawać po zawartości pliku, nie po rozszerzeniu: w kolekcji są archiwa RAR z rozszerzeniem `.cbz` (2026-12-29); czytnik pokazuje je dziś z komunikatem na okładce.
- **Status:** done

### S-04: Próg czytelności i kontury

- **Outcome:** użytkownik może przeczytać polski tekst, który nie dotyka konturów dymków, a za małe litery są zgłaszane według progu ustalonego na prawdziwych stronach
- **Change ID:** text-fit-and-report
- **PRD refs:** FR-004
- **Prerequisites:** S-02
- **Parallel with:** S-03, S-05
- **Blockers:** —
- **Unknowns:**
  - Jaki najmniejszy rozmiar tekstu jest jeszcze czytelny? — Rozstrzygnięte: 1/140 wysokości strony, wybrane przez użytkownika na stronie próbnej oglądanej w całości na ekranie.
- **Risk:** Raport i zmniejszanie fontu działają już od S-02. W próbie litery dotykały konturu w 33 z 224 dymków.
- **Status:** done

### S-05: Komiksy PDF

- **Outcome:** użytkownik może wskazać komiks w pliku PDF i dostać polski CBZ z kompletem stron w tej samej kolejności
- **Change ID:** pdf-input
- **PRD refs:** FR-001
- **Prerequisites:** S-02
- **Parallel with:** S-03, S-04
- **Blockers:** —
- **Unknowns:** —
- **Risk:** Zamiana stron PDF na obrazy może pogorszyć jakość, czego PRD zabrania; stoi na końcu, bo kolekcja to głównie CBR.
- **Status:** parked

### S-06: Czytnik w przeglądarce z przełącznikiem PL/EN

- **Outcome:** użytkownik może otworzyć w przeglądarce komiks z listy i jednym przyciskiem przełączać stronę między polską wersją a oryginałem
- **Change ID:** web-reader
- **PRD refs:** US-02, FR-007, FR-008
- **Prerequisites:** S-02
- **Parallel with:** S-03, S-05
- **Blockers:** —
- **Unknowns:** —
- **Risk:** Strony mają po kilka MB, więc przełączanie będzie natychmiastowe tylko wtedy, gdy obie wersje strony są wczytane wcześniej. Do czasu S-03 czytnik otwiera tylko CBZ.
- **Status:** done

### S-07: Tłumaczenie z przeglądarki

- **Outcome:** użytkownik może w przeglądarce uruchomić tłumaczenie komiksu, widzieć postęp i przejść z raportu do strony
- **Change ID:** web-translate
- **PRD refs:** FR-009, NFR (postęp, raport)
- **Prerequisites:** S-06
- **Parallel with:** S-05
- **Blockers:** —
- **Unknowns:** —
- **Risk:** Tłumaczenie i wypisywanie raportu są dziś w jednej funkcji (`src/inkshift/__init__.py`); trzeba je rozdzielić bez zmiany działania komendy.
- **Status:** done

### S-08: Biblioteka komiksów

- **Outcome:** użytkownik widzi na liście komiksy z kilku folderów jako osobne grupy, z okładkami, postępem czytania i liczbą uwag z raportu, ostatnio czytane na górze, i może szukać po tytule
- **Change ID:** library
- **PRD refs:** FR-007 (zmiana: wiele folderów zamiast jednego; rozszerzenie), FR-009
- **Prerequisites:** S-07
- **Parallel with:** —
- **Blockers:** —
- **Unknowns:**
  - Foldery podawać w wierszu poleceń czy dodawać w czytniku? — Owner: użytkownik. Block: no; najpierw wiersz poleceń, pole „Dodaj folder” tylko wtedy, gdy to nie wystarczy.
- **Risk:** Komiks jest dziś rozpoznawany po ścieżce względem jednego folderu (`web.py`), więc ten sam `a.cbz` z dwóch folderów miałby jeden identyfikator. Pozycje czytania są w jednym cookie, które mieści ok. 30 komiksów, więc trzeba je przenieść na serwer, do pliku w katalogu użytkownika. Okładki i liczbę uwag trzeba trzymać w pamięci podręcznej (`~/.cache/inkshift/`), bo otwieranie setek archiwów przy każdym wyświetleniu listy byłoby za wolne. Wymaga zmiany FR-007 w PRD. Duży etap: plan podzieli go na kilka faz.
- **Status:** done

### S-09: Wygodniejszy czytnik

- **Outcome:** użytkownik może powiększać stronę, zajrzeć do oryginału przytrzymując klawisz, skakać po stronach przez siatkę miniatur i suwak z podglądem, przejść na końcu do następnego zeszytu, zobaczyć ściągę skrótów pod `?`, przewracać strony bez czekania i widzieć postęp tłumaczenia w tytule karty
- **Change ID:** reader-comfort
- **PRD refs:** FR-007, FR-008, FR-009 (rozszerzenie)
- **Prerequisites:** S-08
- **Parallel with:** —
- **Blockers:** —
- **Unknowns:**
  - Który klawisz do podglądu oryginału? Spacja już przełącza PL/EN. — Owner: użytkownik. Block: no.
- **Risk:** Powiększanie musi działać w trzech widokach i z ramką z raportu; dziś Ctrl+kółko powiększa całą stronę przeglądarki. Miniatury i kolejność zeszytów pochodzą z S-08. Wczytywanie stron z wyprzedzeniem nie może zapchać serwera ani spowolnić tłumaczenia, które mocno obciąża procesor. Duży etap: plan podzieli go na kilka faz.
- **Status:** done

## Backlog Handoff

| Roadmap ID | Change ID | Suggested issue title | Ready for `/10x-plan` | Notes |
| --- | --- | --- | --- | --- |
| S-01 | read-bubble-text | Odczyt angielskiego tekstu z dymków w pliku CBZ | yes | Zrobione |
| S-02 | polish-cbz-output | Tłumaczenie komiksu CBZ na polski i zapis nowego pliku | yes | Zrobione |
| S-03 | cbr-input | Obsługa plików CBR na wejściu | yes | Uruchom `/10x-plan cbr-input` |
| S-04 | text-fit-and-report | Próg czytelności i tekst niedotykający konturów | yes | Zrobione |
| S-05 | pdf-input | Obsługa plików PDF na wejściu | no | Odłożone |
| S-06 | web-reader | Czytnik w przeglądarce z przełącznikiem PL/EN | yes | Zrobione |
| S-07 | web-translate | Tłumaczenie z przeglądarki z postępem i raportem | yes | Zrobione |
| S-08 | library | Biblioteka: wiele folderów, okładki, postęp czytania, uwagi z raportu, szukanie | yes | Zrobione |
| S-09 | reader-comfort | Czytnik: powiększanie, podgląd oryginału, miniatury, suwak, następny zeszyt, skróty, wyprzedzanie stron, tytuł karty | yes | Po S-03 |

## Open Roadmap Questions

1. **Jaki jest maksymalny dopuszczalny koszt przetłumaczenia jednego zeszytu?** — Rozstrzygnięte: 3 zł; odczyt i tłumaczenie są lokalne i darmowe.
2. **Czy tekst komiksu może być wysyłany do zewnętrznej usługi w celu tłumaczenia?** — Rozstrzygnięte: nie; tłumaczy lokalny model.

## Parked

- **Komiksy PDF (S-05)** — odłożone 2026-12-28 decyzją użytkownika: na razie niepotrzebne. FR-001 w PRD nadal ma priorytet must-have. CBR (S-03) wrócił do kolejki 2026-12-29.
- **GitHub Actions** — zapisane w `tech-stack.md`, ale PRD tego nie wymaga; wraca, gdy będą testy do uruchamiania.
- **Ręczna korekta i podgląd tłumaczeń przed zapisem** — PRD §Non-Goals. Czytnik gotowych plików to S-06.
- **Przełączanie PL/EN pojedynczego dymka** — wymaga zapisywania pozycji dymków; wraca, jeśli przełączanie całej strony nie wystarczy.
- **Wiele plików naraz oraz spójność imion i terminów między zeszytami** — PRD §Non-Goals.
- **Czysta podmiana z odtworzeniem tła, onomatopeje, tekst na tle rysunku** — PRD §Non-Goals.
- **Inne języki niż angielski → polski** — PRD §Non-Goals.

## Done

- **S-01: użytkownik może wskazać plik CBZ i zobaczyć angielski tekst odczytany ze zwykłych dymków, strona po stronie, z widocznym postępem** — Archived 2026-12-26 → `context/archive/2026-12-26-read-bubble-text/`. Lesson: —.
- **S-02: użytkownik może wskazać angielski plik CBZ i dostać obok niego `<tytuł>-PL.cbz` z polskim tekstem w zwykłych dymkach, kompletem stron i nietkniętym oryginałem** — Archived 2026-12-28 → `context/archive/2026-12-26-polish-cbz-output/`. Lesson: —.
- **S-04: użytkownik może przeczytać polski tekst, który nie dotyka konturów dymków, a za małe litery są zgłaszane według progu ustalonego na prawdziwych stronach** — Archived 2026-12-28 → `context/archive/2026-12-28-text-fit-and-report/`. Lesson: —.
- **S-06: użytkownik może otworzyć w przeglądarce komiks z listy i jednym przyciskiem przełączać stronę między polską wersją a oryginałem** — Archived 2026-12-28 → `context/archive/2026-12-28-web-reader/`. Lesson: —.
- **S-07: użytkownik może w przeglądarce uruchomić tłumaczenie komiksu, widzieć postęp i przejść z raportu do strony** — Archived 2026-12-28 → `context/archive/2026-12-28-web-translate/`. Lesson: —.
- **S-08: użytkownik widzi na liście komiksy z kilku folderów jako osobne grupy, z okładkami, postępem czytania i liczbą uwag z raportu, ostatnio czytane na górze, i może szukać po tytule** — Archived 2026-12-29 → `context/archive/2026-12-28-library/`. Lesson: —.
- **S-03: użytkownik może wskazać plik CBR i dostać taki sam polski CBZ jak dla wejścia CBZ** — Archived 2026-12-29 → `context/archive/2026-12-29-cbr-input/`. Lesson: —.
- **S-09: użytkownik może powiększać stronę, zajrzeć do oryginału przytrzymując klawisz, skakać po stronach przez siatkę miniatur i suwak z podglądem, przejść na końcu do następnego zeszytu, zobaczyć ściągę skrótów pod `?`, przewracać strony bez czekania i widzieć postęp tłumaczenia w tytule karty** — Archived 2026-12-29 → `context/archive/2026-12-29-reader-comfort/`. Lesson: —.
