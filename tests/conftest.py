from pathlib import Path

import pytest

import inkshift.cbz


@pytest.fixture(autouse=True)
def user_folders(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep the user's saved folders, reading positions and cache out of reach of the tests."""
    home = tmp_path_factory.mktemp("home")
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
        monkeypatch.setenv(name, str(home / name))
    return home


@pytest.fixture(autouse=True)
def no_panels(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never load or download the detector of panels."""
    monkeypatch.setattr("inkshift.web.find_panels", lambda data: [])


@pytest.fixture(autouse=True)
def no_seven_zip(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never run the real 7-Zip, unless one asks for it, and start with nothing unpacked."""
    monkeypatch.setattr("inkshift.cbz._seven_zip", lambda: None)
    inkshift.cbz._unpacked.clear()
