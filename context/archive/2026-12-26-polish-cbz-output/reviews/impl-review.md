<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Polski CBZ z podmienionymi dymkami (S-02)

- **Plan**: context/changes/polish-cbz-output/plan.md
- **Scope**: Phases 1–3 of 3 (full plan)
- **Date**: 2026-12-28
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 3 warnings, 5 observations

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | WARNING |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

Automated: `uv run pytest` 59 passed · `uv run mypy src` clean · `uv run inkshift nie-ma.cbz` → "Nie znaleziono pliku: nie-ma.cbz", exit 2.

## Findings

### F1 — One failed Ollama request throws away the whole issue

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/translate.py:45-52, src/inkshift/__init__.py:82
- **Detail**: `_send` turns any HTTP error, dropped connection or 600 s timeout during `/api/chat` into `TranslatorError`. `main` exits with code 2 before `save_comic`, so every page translated so far is lost. This is in the plan's contract, but it goes against the plan's own intent: "błąd jednej strony nie psuł reszty".
- **Fix A ⭐ Recommended**: In `Translator.translate`, catch `TranslatorError` from `_ask` and return `[""] * n` for that page, so its bubbles are reported as untranslated. The start-up check in `__init__` stays fatal.
  - Strength: A few lines in one place. It reuses the existing "nieprzetłumaczone" report path, so nothing is dropped silently.
  - Tradeoff: If Ollama dies for good, every remaining page fails too. That is instant when the connection is refused, but can take up to 600 s per page when the request hangs.
  - Confidence: HIGH — the empty-page path already exists and is tested.
  - Blind spot: How the WSL connection to a closed port behaves (see the comment at translate.py:11).
- **Fix B**: On a `TranslatorError` mid-run, stop and save what is done so far: translated pages edited, the rest copied unchanged, exit 1 with a report.
  - Strength: Stops quickly when Ollama is really gone, and still keeps the work.
  - Tradeoff: Adds a new partial-result state to the CLI and changes the meaning of the exit codes.
  - Confidence: MED — touches the report and the exit-code contract.
  - Blind spot: Whether the user wants a half-translated file at all.
- **Decision**: FIXED (Fix A) — _ask returns None on TranslatorError and prints the error to stderr; test_failed_request_empties_only_its_page

### F2 — Odd Ollama replies crash with a traceback or a misleading message

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/translate.py:48-52, :62, :79, :130
- **Detail**:
  - `["models"]` at :79 and `["message"]["content"]` at :130 are read outside `_send`'s try block, so `{}` or `{"error": …}` with HTTP 200 raises a raw `KeyError`.
  - `content: null` gives a `TypeError` in `json.loads`, and `_parse` catches only `ValueError`.
  - A `TimeoutError` is an `OSError`, so a slow page shows "Brak połączenia z Ollamą… Zainstaluj ją z https://ollama.com", which is the wrong advice.
- **Fix**: Catch `(KeyError, TypeError)` around the reads at :79 and :130 and raise `TranslatorError` (or return `None` from `_ask`). Add `TypeError` to `_parse`. Give `TimeoutError` its own message ("Ollama nie odpowiedziała w 600 s").
- **Decision**: FIXED — odd /api/chat replies → bad answer (None); odd /api/tags → TranslatorError; _parse catches TypeError; timeout has its own message; 5 tests

### F3 — CMYK and alpha pages change colour across the whole page

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/cbz.py:81 (iter_pages), src/inkshift/cbz.py:101 (encode_page)
- **Detail**: `source.convert("RGB")` converts without colour management, and `encode_page` then drops the CMYK profile on purpose. Any CMYK page that gets a translation is re-encoded with a naive conversion over the whole page, not only inside the bubbles. Alpha (RGBA, LA) is flattened in the same way. This breaks the hard rule "no image-quality loss outside speech bubbles". It is rare for digital comics, which are almost always RGB JPEG. Pages without translations are copied raw and are not affected.
- **Fix A ⭐ Recommended**: When a page is not RGB/L, leave it unedited (copy it raw) and list it in the report as "strona pominięta: tryb CMYK".
  - Strength: Small change, and the hard rule can never break. The user sees which pages stayed in English.
  - Tradeoff: Those pages stay in English.
  - Confidence: HIGH — reuses the copy-raw path from __init__.py:42.
  - Blind spot: How many of the user's comics are CMYK (probably close to none).
- **Fix B**: Convert CMYK through the embedded profile with `PIL.ImageCms` into sRGB, and keep sRGB as the output profile.
  - Strength: Those pages get translated too.
  - Tradeoff: More code. Pages with no profile still get the naive conversion, and the result still differs from the CMYK original.
  - Confidence: MED — colour management has edge cases (Adobe-inverted JPEG, no profile).
  - Blind spot: Not tested on a real CMYK comic.
- **Decision**: FIXED (Fix B) — cbz._to_rgb converts CMYK through its embedded profile to sRGB, falls back to convert("RGB") on a broken profile (test). Managed path untested: no CMYK ICC on this machine. Alpha flattening unchanged.

### F4 — A bad page leaves stale context for the next one

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: src/inkshift/translate.py:92-93
- **Detail**: When page N's JSON is invalid, `translate` returns early and keeps `self._previous` unchanged. Page N+1 is then sent page N−1 as its "previous page". The plan says the previous page is the context. `test_bad_answer_empties_only_its_page` makes page 1 the bad one, so it cannot catch this.
- **Fix**: Set `self._previous = []` before `return [""] * len(texts)`, and add a good→bad→good test.
- **Decision**: FIXED — self._previous reset on a bad page; test_bad_page_leaves_no_context

### F5 — Rare archive names can lose or reorder a page

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/__init__.py:43, src/inkshift/cbz.py:134
- **Detail**:
  - `edited` is keyed by `Page.name`. A zip with two entries of the same name (zipfile only warns) ends with both entries written with the second page's image, so one page is lost. This was confirmed with a probe.
  - Separately, renaming `01.jpg` to `01.webp` can move it after a sibling `01.part2.png` in natural sort order.
  - Both cases are very unusual.
- **Fix**: In `_translate_comic`, leave pages with a duplicated name unedited (copied raw) and report them. Skip the reorder case until it shows up.
- **Decision**: FIXED — pages sharing a name are left unedited and reported ("Powtórzona nazwa w archiwum"); README updated; test_pages_sharing_a_name_are_copied_and_reported. Reorder case skipped.

### F6 — The archive comment and damaged non-page entries are dropped silently

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/cbz.py:123-124, :148
- **Detail**:
  - The zip archive comment, where ComicTagger and ComicRack keep ComicBookInfo metadata, is not copied to the Polish file.
  - A damaged non-page entry, such as `ComicInfo.xml`, is skipped with `continue` and never mentioned in the report.
  - No page is lost in either case.
- **Fix**: Add `result.comment = original.comment` in `save_comic`. Leave the damaged-entry case as is, or log one line about it.
- **Decision**: FIXED — save_comic copies the archive comment; test_archive_comment_is_kept. Damaged non-page entries left as is.

### F7 — The plan does not describe several deliberate changes in the code

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Scope Discipline
- **Location**: translate.py:13,26,94-101 · paint.py:123 · cbz.py:134 · __init__.py:42
- **Detail**: All of these are benign, and several are tested:
  - an extra prompt rule ("Przetłumacz każdy dymek… Nie przepisuj angielskiego");
  - `RETRIES = 2`, a per-bubble retry when the English comes back (up to 2 extra requests per such bubble, not in the time budget);
  - the size cap is `max(english_fit, ceil(smallest))`, not just the English fit;
  - the name-clash rule uses a shared stem, not "the name exists";
  - a page with no translations is copied raw instead of re-encoded.
- **Fix**: Add a short "Odstępstwa od planu" section to plan.md listing these five items.
- **Decision**: FIXED — "Odstępstwa od planu" section added to plan.md (implementation deviations + review fixes F1–F6)

### F8 — Manual checks 3.4–3.7 are ticked with no recorded evidence

- **Severity**: 🔍 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: context/changes/polish-cbz-output/plan.md (Progress, Phase 3)
- **Detail**: 3.5 (at least 9 of 10 bubbles, counted over at least 30 bubbles) and 3.6 (under 15 minutes) are measurable, but no count, run time or SHA-256 is written anywhere. Only the commit sha is recorded. The retry logic (F7) suggests a real evaluation found copied English, so this is probably not rubber-stamping. Still, the numbers are what S-04 needs as its baseline.
- **Fix**: Add a line under Progress, e.g. "3.5: 31/33 dymków OK; 3.6: 5 min 40 s".
- **Decision**: FIXED — numbers recorded in Progress: 3.5 = 33/33, 3.6 = 6 min 11 s

## Triage summary

- Fixed: F1 (Fix A), F2, F3 (Fix B), F4, F5, F6, F7, F8 (8)
- Skipped / accepted / rules: none

Checks after the fixes: `uv run pytest` 69 passed · `uv run mypy src` clean.
