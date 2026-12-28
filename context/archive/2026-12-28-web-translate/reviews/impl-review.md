<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Tłumaczenie z przeglądarki (S-07)

- **Plan**: context/changes/web-translate/plan.md
- **Scope**: All phases (1–3 of 3)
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
| Success Criteria | PASS |

Automated: `uv run pytest` 109 passed · `uv run mypy src` clean · `uv run inkshift nie-ma.cbz` → exit 2. Manual checks 1.4 and 3.3–3.7 are ticked; they were done by hand, so the diff cannot confirm them.

## Findings

### F1 — A stop during the save is ignored; the file gets written

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/comic.py:139, src/inkshift/web.py:142
- **Detail**: The stop flag is checked last in on_save(), before save_comic. Writing about 150 MB takes seconds. A "Przerwij" pressed in that window shows "Przerywam po bieżącej stronie…", then the job ends as `done` and the file exists. README:44 and FR-009 promise "plik nie powstaje".
- **Fix**: Once on_save passes, set `self.saving = True` on Job. Make describe() return `stopping: False` while saving and hide "Przerwij" (state "saving" or a flag), so the UI never promises a stop it cannot keep.
- **Decision**: FIXED

### F2 — The saved report gets "repeated" entries only through list aliasing

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/comic.py:131-138
- **Detail**: `report = Report(total, findings)` is built before the loop that does `findings += [...repeated...]`. It only works because `+=` extends the same list in place. Rewriting that line as `findings = findings + [...]` would silently drop the "repeated" pages from the report, which breaks the "never drop silently" hard rule.
- **Fix**: Do the damaged-pages check on `findings` directly, run the repeated-names loop, then build `Report(total, findings)` right before on_save().
- **Decision**: FIXED

### F3 — No test for Ctrl+C while a translation runs

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: src/inkshift/__init__.py:49-57 (tests/test_cli.py)
- **Detail**: Phase 2 §4 lists tests/test_cli.py, but 90778a3 did not touch it. The new branch (stop the job, print the message, join, second Ctrl+C, exit 0) is never exercised. The only Ctrl+C test (test_cli.py:168) covers the no-job case.
- **Fix**: Add one test: a fake server whose serve_forever raises KeyboardInterrupt while it holds an active fake job. Assert stop() was called, the message is printed and the exit code is 0.
- **Decision**: FIXED

### F4 — /api/stop is not tied to a specific job

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/web.py:289-292
- **Detail**: It stops whatever job is current. If tab A's stop arrives just after tab B started a new job, it stops B. Very unlikely with one user.
- **Fix**: Send `path` and compare it to job.comic.id, or accept the risk.
- **Decision**: FIXED

### F5 — A second Ctrl+C during the save leaves a .inkshift-* folder

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/__init__.py:51, src/inkshift/cbz.py:214-233
- **Detail**: The daemon thread dies and skips the TemporaryDirectory cleanup. In a tiny window (after touch, before os.replace) it also leaves an empty -PL.cbz. The comment at :51 is wrong too: pages are kept in memory, so the hidden folder exists only while saving.
- **Fix**: Correct the comment. Clean up stale folders only if this ever actually happens.
- **Decision**: FIXED

### F6 — Stopping during "preparing" waits for the models to load

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: src/inkshift/web.py:166-174
- **Detail**: The flag is first checked at page 1. On the first run that means after the 170 MB detector download plus model loading (up to about 2 min). README's "po bieżącej stronie" does not describe this case.
- **Fix**: Check _stop between Translator() and BubbleReader(), or accept it.
- **Decision**: FIXED (differently: messages and README instead of a stop check, since Translator() is only a quick Ollama check)

### F7 — Small undocumented drift from the plan

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Scope Discipline
- **Location**: reader.html:392, tests/test_cli.py:96, comic.py:84, web.py:142, cbz.py:22
- **Detail**: The UI says "Przerywam po bieżącej stronie…" where the plan says "Kończę bieżącą stronę…". A test_cli assertion now filters REPORT_NAME, against the plan's "asercje zostają". Not in the plan but justified: the on_save parameter, the `stopping` field and the 5 MB report cap. Phase 3 Progress rows have no commit sha.
- **Fix**: Add a short addendum to the plan and the 5b42903 sha on rows 3.1–3.7.
- **Decision**: FIXED

### F8 — The reason on a disabled "Przetłumacz" lives only in `title`

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: src/inkshift/reader.html (list rendering)
- **Detail**: Disabled buttons cannot take focus, so keyboard and screen-reader users never get the reason the plan asks for.
- **Fix**: Use aria-disabled instead of disabled (it stays focusable) and block the click in JS, or show the reason as text next to the job status.
- **Decision**: FIXED
