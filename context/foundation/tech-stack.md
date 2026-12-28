---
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
---

## Why this stack

inkshift to lokalne narzędzie wiersza poleceń dla jednego użytkownika, budowane solo w około 2 tygodnie po godzinach. Najtrudniejsza część MVP to odczyt tekstu z dymków, edycja obrazu strony i obsługa CBR, CBZ oraz PDF, a Python ma do tego najszerszy wybór bibliotek. Python i uv są już zainstalowane, więc start nie wymaga nowych narzędzi. Rejestr nie miał startera dla CLI w Pythonie, dlatego dodano lokalną kartę python-cli opartą na oficjalnym szablonie uv, z pytest i mypy; FastAPI odrzucono: czytnik w przeglądarce działa na małym lokalnym serwerze z biblioteki standardowej (`http.server`) i jednym pliku HTML, bez frameworka i budowania frontendu. Komenda szkieletu została sprawdzona ręcznie, ale nie przez cały bootstrapper, stąd poziom first-class. Narzędzie działa na komputerze użytkownika, testy uruchamia GitHub Actions, a nowe wersje instaluje się ręcznie. Tekst dymków odczytują lokalnie detektor ONNX i RapidOCR, a tłumaczy go Bielik 11B v3.2 uruchamiany przez Ollamę na komputerze użytkownika; tekst i strony nie są nigdzie wysyłane.
