# Repository Guidelines

inkshift is a local, single-user Python 3.13 CLI, managed with `uv`, that turns an English comic file into a Polish CBZ. `inkshift <file>` works end to end for CBZ, CBR (RAR) and CB7 (7z), told apart by content, not extension; RAR and 7z are unpacked by 7-Zip (Linux `7z`/`7zz`, or the Windows `7z.exe` under WSL). PDF input does not exist yet. `inkshift gui [folder]` opens a library in the browser (saved folders, covers, reading progress, findings, search) and a reader that switches between Polish and the original, translates one comic at a time and shows its report.

## Hard Rules

- Never modify or overwrite the input comic. Write the result next to it as `<title>-PL.cbz`, or `<title>-PL (2).cbz` and so on when that name is taken.
- Keep every page, in the original order, with no image-quality loss outside speech bubbles.
- Never drop a problem bubble silently. Unreadable bubbles stay in English; text that does not fit at the minimum legible font size is flagged. Both go in the end-of-run report.
- Do not build v1 non-goals: batch or folder processing, manual translation editing, sound effects or text over artwork, background reconstruction, other languages.
- Everything runs locally: an ONNX bubble detector plus RapidOCR read the text, Ollama on `127.0.0.1` translates it. Never send pages or comic text to an outside service. The per-issue cost cap is 3 zł; the local model costs nothing per issue.
- Translate swearing at full strength. Never add prompt rules or filters that soften or censor it.

## Commands

- `uv sync`: create `.venv` and install the locked dependencies.
- `uv run inkshift <file>.cbz`: run the CLI (entry point `inkshift:main`). It needs a running Ollama with the model from `translate.py` (`ollama pull SpeakLeash/bielik-11b-v3.2-instruct:Q8_0`). The first run downloads a 170 MB detector to `~/.cache/inkshift/`.
- `uv run inkshift gui [folder]`: serve the reader on `127.0.0.1:8765`; a given folder is added to the saved library. Reading needs neither Ollama nor the models; translating needs both. The view "Panel po panelu" (the default on a phone) goes from panel to panel with a 12 MB detector downloaded at the first use; without it a page is one large panel, shown in even parts on a phone. Editors may forward it under a changing port, so never depend on the port. Requests that change something must be POST with `application/json`; that check keeps foreign websites out. With `--wifi` it also listens to the local network: any other device needs the code from `access_code()` in its cookie and never gets `ONLY_HERE` (the disk and the folders). Without it, keep the server on `127.0.0.1`.
- `uv run mypy src`: type-check.
- `uv run pytest`: run tests. They need neither the network, nor Ollama, nor the downloaded models.
- `uv add <pkg>` or `uv add --dev <pkg>`: add dependencies; commit `pyproject.toml` and `uv.lock` together.

## Project Structure

- `src/inkshift/`: application package. `cbz.py` yields pages and saves the new CBZ, `bubbles.py` finds and reads bubbles, `panels.py` finds the panels of a page for the view of one panel, `translate.py` translates a page of bubbles, `paint.py` replaces the text in them, `comic.py` runs these steps for a whole comic and builds the report, `library.py` keeps the library (saved folders, reading progress, languages set by hand, favourites, covers, finding counts) and finds the comics in it, `web.py` is the local server with one background translation (`Job`) and `reader.html` its whole interface, `icon.svg` the icon of its tab, `fonts/` the fonts of the reader (served only when listed in `FONTS` in `web.py`), `__init__.py` is the command and its report.
- `DESIGN.md` describes the visual system of the reader and `PRODUCT.md` the facts behind it; keep `DESIGN.md` in step with `reader.html`. Both are in Polish.
- `context/foundation/`: long-lived docs, edited in place. Read @context/foundation/prd.md for requirements (FR-001 to FR-006) and @context/foundation/tech-stack.md for stack decisions. Both are in Polish.
- `context/changes/<change-id>/`: plans, research and reviews for one change; never put these in `foundation/`.
- `context/archive/`: completed changes, read-only.

## Style & Testing

- The library lives in the user's directories: `folders.json` in `$XDG_CONFIG_HOME/inkshift/`, `progress.json`, `languages.json` and `favorites.json` in `$XDG_DATA_HOME/inkshift/`, `covers/` and both detectors in `$XDG_CACHE_HOME/inkshift/`. `tests/conftest.py` points all three variables at a temporary folder for every test, so tests never touch the user's files. It also replaces the panel detector with one that finds nothing, and hides 7-Zip: RAR and 7z tests use the `fake_7z` fixture from `tests/test_cbz.py`, and only `test_real_7zip_reads_and_saves` runs the real program, skipped when it is missing.
- `tests/test_reader.py` drives the reader with Playwright in the system Chrome (`google-chrome` or `chromium`), without downloading a browser. The tests are skipped when there is no Chrome or Playwright's Node.js does not start (on Ubuntu it needs `libatomic1`).
- Annotate every function signature, as `main() -> int` does; mypy skips the bodies of unannotated functions by default.
- No formatter, linter or CI workflow is configured. Run mypy and pytest locally before handing work over.

## Commits

- No message convention is established yet.
