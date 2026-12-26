# Repository Guidelines

inkshift is a local, single-user Python 3.13 CLI, managed with `uv`, that turns an English comic file into a Polish CBZ. So far it only reads: `inkshift <file>.cbz` prints the English bubble text page by page. Translation and writing the Polish CBZ do not exist yet.

## Hard Rules

- Never modify or overwrite the input comic. Write the result next to it as `<title>-PL.cbz`.
- Keep every page, in the original order, with no image-quality loss outside speech bubbles.
- Never drop a problem bubble silently. Unreadable bubbles stay in English; text that does not fit at the minimum legible font size is flagged. Both go in the end-of-run report.
- Do not build v1 non-goals: batch or folder processing, manual translation editing, sound effects or text over artwork, background reconstruction, other languages.
- Bubble text is read locally (ONNX bubble detector plus RapidOCR); pages are never uploaded. The translation approach is undecided: settle it in a change plan before adding dependencies for it. The per-issue cost cap is also open: ask the user, do not invent a figure.

## Commands

- `uv sync`: create `.venv` and install the locked dependencies.
- `uv run inkshift <file>.cbz`: run the CLI (entry point `inkshift:main`). The first run downloads a 170 MB model to `~/.cache/inkshift/`.
- `uv run mypy src`: type-check.
- `uv run pytest`: run tests. They need neither the network nor the downloaded model.
- `uv add <pkg>` or `uv add --dev <pkg>`: add dependencies; commit `pyproject.toml` and `uv.lock` together.

## Project Structure

- `src/inkshift/`: application package. `cbz.py` yields pages, `bubbles.py` finds and reads bubbles, `__init__.py` is the command.
- `context/foundation/`: long-lived docs, edited in place. Read @context/foundation/prd.md for requirements (FR-001 to FR-006) and @context/foundation/tech-stack.md for stack decisions. Both are in Polish.
- `context/changes/<change-id>/`: plans, research and reviews for one change; never put these in `foundation/`.
- `context/archive/`: completed changes, read-only.

## Style & Testing

- Annotate every function signature, as `main() -> int` does; mypy skips the bodies of unannotated functions by default.
- No formatter, linter or CI workflow is configured. Run mypy and pytest locally before handing work over.

## Commits

- No message convention is established yet.
