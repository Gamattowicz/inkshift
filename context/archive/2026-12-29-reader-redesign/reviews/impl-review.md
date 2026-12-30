<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Nowy wygląd listy i czytnika

- **Plan**: context/changes/reader-redesign/plan.md
- **Scope**: Phases 1–4 of 4 (`1a1894d^..728bf68`)
- **Date**: 2026-12-30
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 5 warnings, 4 observations

Werdykt i numery linii opisują stan z `728bf68`, przed poprawkami. Po poprawkach: `uv run pytest` 191 passed, `uv run mypy src` bez błędów.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | WARNING |
| Success Criteria | WARNING |

## Findings

### F1 — Nieczytelny znaczek „N uwag” na okładce

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/reader.html:73 (nadpisane przez :65)
- **Detail**: `.tile > a { color: inherit }` wygrywało z `.badge { color: navy }`. Kremowy tekst na żółtym miał kontrast 1,68:1 zamiast 4,5:1, a pod kursorem znikał.
- **Fix**: Selektory `.tile > .badge` i `.tile > .badge:hover`; test sprawdza kolor.
- **Decision**: FIXED

### F2 — Czytnik zmienia stan, zanim ruszy przejście

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/reader.html:1466-1500
- **Detail**: `comic` był już nowy, a `path` i `page` stare aż do wywołania draw() w przejściu, więc klawisz w tej luce (2–44 ms) mógł zapisać postęp pod złym komiksem. Przy powrocie do listy zanikał pusty czytnik zamiast strony komiksu.
- **Fix**: Cała zmiana stanu w jednej funkcji przekazywanej do fade(), ze sprawdzeniem adresu; test ze spowolnionym przejściem.
- **Decision**: FIXED

### F3 — Kliknięcie segmentu suwaka bywa sąsiednią stroną

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/reader.html:173-184, :849
- **Detail**: Natywny suwak liczył strony od brzegu do brzegu, a segmenty dzielą szerokość po równo. Kliknięcie przy brzegu segmentu otwierało sąsiednią stronę.
- **Fix**: Uchwyt szeroki na segment (`100% / var(--pages)`), podgląd liczony przez floor; test klika przy brzegu segmentu. Sprawdzone w Chrome, nie w Firefoksie.
- **Decision**: FIXED

### F4 — Fokus klawiatury ginie na jasnych okładkach

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: src/inkshift/reader.html:36
- **Detail**: Kremowy obrys znaczka uwag i „Przetłumacz” leżał wprost na okładce, a na białej był prawie niewidoczny. Punkt 1.5 był odhaczony.
- **Fix**: Granatowy obrys wewnątrz tła tych elementów.
- **Decision**: FIXED

### F5 — Wyłączone animacje: okładka skacze, fale startują puste

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: src/inkshift/reader.html:71, :75, :286, :934
- **Detail**: Przy prefers-reduced-motion okładka nadal przeskakiwała o 4 px pod kursorem, a fale były puste przez ok. 1 s. Punkt 4.4 był odhaczony.
- **Fix**: `translate: none` w regule reduced-motion; ripple() pomija rysowanie tylko w trakcie animacji.
- **Decision**: FIXED

### F6 — Uwagi na suwaku inne niż w planie, bez zapisu

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: src/inkshift/reader.html:178-179, change.md
- **Detail**: Plan: strony z uwagami wyższe i żółte. Jest: żółta kropka nad segmentem, a wyższe i kremowe są strony na ekranie. change.md tego nie zapisywał.
- **Fix**: Odstępstwo dopisane do change.md.
- **Decision**: FIXED

### F7 — Fale rysują się także po przewinięciu listy

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/reader.html:934
- **Detail**: checkVisibility() nie uwzględnia przewinięcia; niewidoczne fale zajmowały ok. 7,6% rdzenia.
- **Fix**: Klatka jest pomijana, gdy dolna krawędź fal jest nad ekranem. Bez osobnego testu i ponownego pomiaru.
- **Decision**: FIXED

### F8 — Długi komiks: ostatnia strona wygląda na gotową

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/reader.html:921
- **Detail**: Powyżej 64 stron zaokrąglenie dawało na ostatniej stronie 32 z 32 linii i żadna nie była czerwona.
- **Fix**: Math.floor zamiast Math.round; sprawdzenie w teście fal.
- **Decision**: FIXED

### F9 — Dokumentacja i komentarze nie nadążają za kodem

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: DESIGN.md, AGENTS.md, src/inkshift/reader.html
- **Detail**: Czerwone linie na granacie wbrew DESIGN.md, brakujące wyjątki w DESIGN.md, brak fonts/, DESIGN.md i PRODUCT.md w AGENTS.md, nieaktualne komentarze, ogonek dymku w podpowiedzi postępu.
- **Fix**: Podkreślenia na red-text, uzupełnione DESIGN.md i AGENTS.md, poprawione komentarze, ogonek usunięty.
- **Decision**: FIXED
