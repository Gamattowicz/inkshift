---
bootstrapped_at: 2026-12-26T13:49:56Z
starter_id: python-cli
starter_name: Python CLI (uv)
project_name: inkshift
language_family: python
package_manager: uv
cwd_strategy: subdir-then-move
bootstrapper_confidence: first-class
phase_3_status: ok
audit_command: pip-audit
---

## Hand-off

```yaml
starter_id: python-cli
package_manager: uv
project_name: inkshift
hints:
  language_family: python
  team_size: solo
  deployment_target: self-host
  ci_provider: github-actions
  ci_default_flow: manual-promotion
  bootstrapper_confidence: first-class
  path_taken: custom
  quality_override: false
  self_check_answers:
    typed: true
    from_official_starter: true
    conventions: true
    docs_current: true
    can_judge_agent: true
  has_auth: false
  has_payments: false
  has_realtime: false
  has_ai: true
  has_background_jobs: false
```

### Why this stack

inkshift to lokalne narzędzie wiersza poleceń dla jednego użytkownika, budowane solo w około 2 tygodnie po godzinach. Najtrudniejsza część MVP to odczyt tekstu z dymków, edycja obrazu strony i obsługa CBR, CBZ oraz PDF, a Python ma do tego najszerszy wybór bibliotek. Python i uv są już zainstalowane, więc start nie wymaga nowych narzędzi. Rejestr nie miał startera dla CLI w Pythonie, dlatego dodano lokalną kartę python-cli opartą na oficjalnym szablonie uv, z pytest i mypy; FastAPI odrzucono, bo narzędzie nie potrzebuje serwera. Komenda szkieletu została sprawdzona ręcznie, ale nie przez cały bootstrapper, stąd poziom first-class. Narzędzie działa na komputerze użytkownika, testy uruchamia GitHub Actions, a nowe wersje instaluje się ręcznie. Wybór OCR i sposobu tłumaczenia pozostaje otwarty do etapu planowania.

## Pre-scaffold verification

| Signal      | Value   | Severity | Notes |
| ----------- | ------- | -------- | ----- |
| npm package | not run | n/a      | non-JS starter |
| GitHub repo | not run | n/a      | no recency signal available: card.docs_url (https://docs.astral.sh/uv/concepts/projects/init/) is not a GitHub URL |

## Scaffold log

**Resolved invocation**: `uv init --package --vcs none --author-from none --name "$(basename "$PWD")" .bootstrap-scaffold && uv add --directory .bootstrap-scaffold --no-sync --dev pytest mypy`
**Strategy**: subdir-then-move
**Exit code**: 0
**Files moved**: 5
**Conflicts (.scaffold siblings)**: none
**.gitignore handling**: absent in scaffold
**.bootstrap-scaffold cleanup**: deleted

Moved files:

- `.python-version`
- `README.md`
- `pyproject.toml`
- `src/inkshift/__init__.py`
- `uv.lock`

Smoke check (extra, run in a temporary copy): `uv run inkshift` printed "Hello from inkshift!"; `uv run mypy src` found no issues. No tests exist yet, so pytest was not run. No `.venv` was created in the project.

## Post-scaffold audit

**Tool**: pip-audit
**Summary**: 0 CRITICAL, 0 HIGH, 0 MODERATE, 0 LOW
**Direct vs transitive**: not distinguished by this tool

`pip-audit` is not installed, so the configured command exited 127. The audit was run through uvx against the exported lockfile instead: `uv export --frozen --all-groups --no-emit-project --format requirements-txt -o req.txt && uvx pip-audit -r req.txt --disable-pip --format json` (exit 0, "No known vulnerabilities found").

It covered 11 packages, all from the dev group; the project has no runtime dependencies yet.

Raw output:

```json
{"dependencies": [{"name": "ast-serialize", "version": "0.13.1", "vulns": []}, {"name": "iniconfig", "version": "2.3.1", "vulns": []}, {"name": "librt", "version": "0.17.0", "vulns": []}, {"name": "mypy", "version": "2.5.0", "vulns": []}, {"name": "mypy-extensions", "version": "1.2.0", "vulns": []}, {"name": "packaging", "version": "26.4", "vulns": []}, {"name": "pathspec", "version": "1.1.1", "vulns": []}, {"name": "pluggy", "version": "1.7.0", "vulns": []}, {"name": "pygments", "version": "2.21.1", "vulns": []}, {"name": "pytest", "version": "9.2.0", "vulns": []}, {"name": "typing-extensions", "version": "4.16.0", "vulns": []}], "fixes": []}
```

#### CRITICAL findings

None.

#### HIGH findings

None.

#### MODERATE findings

None.

#### LOW / INFO findings

None.

## Hints recorded but not acted on

| Hint | Value |
| ---- | ----- |
| bootstrapper_confidence | first-class |
| quality_override | false |
| path_taken | custom |
| self_check_answers | typed: true, from_official_starter: true, conventions: true, docs_current: true, can_judge_agent: true |
| team_size | solo |
| deployment_target | self-host |
| ci_provider | github-actions |
| ci_default_flow | manual-promotion |
| has_auth | false |
| has_payments | false |
| has_realtime | false |
| has_ai | true |
| has_background_jobs | false |

## Next steps

Next: a future skill will set up agent context (CLAUDE.md, AGENTS.md). For now, your project is scaffolded and verified — happy hacking.

Useful manual steps in the meantime:
- `git init` (if you have not already) to start your own repo history.
- Review any `.scaffold` siblings the conflict policy created and decide which version of each file to keep.
- Address audit findings per your project's risk tolerance — the full breakdown is in this log.
