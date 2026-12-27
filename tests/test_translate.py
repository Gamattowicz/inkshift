import json
from typing import Any
from unittest.mock import Mock
from urllib.error import URLError

import pytest

from inkshift import translate
from inkshift.translate import MODEL, Translator, TranslatorError


class FakeOllama:
    def __init__(self) -> None:
        self.models = [MODEL]
        self.answers: list[str] = []
        self.payloads: list[dict[str, Any]] = []

    def send(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        if payload is None:
            assert path == "/api/tags"
            return {"models": [{"name": name} for name in self.models]}
        assert path == "/api/chat"
        self.payloads.append(payload)
        return {"message": {"content": self.answers.pop(0)}}


@pytest.fixture
def ollama(monkeypatch: pytest.MonkeyPatch) -> FakeOllama:
    fake = FakeOllama()
    monkeypatch.setattr(translate, "_send", fake.send)
    return fake


def test_keeps_bubble_order_and_count(ollama: FakeOllama) -> None:
    ollama.answers = [json.dumps({"2": "dwa\n  razy", "1": "raz", "4": "nadmiar"})]

    assert Translator().translate(["ONE", "TWICE", "THREE"]) == ["raz", "dwa razy", ""]
    assert ollama.payloads[0]["format"]["required"] == ["1", "2", "3"]


def test_page_without_bubbles_sends_nothing(ollama: FakeOllama) -> None:
    assert Translator().translate([]) == []
    assert ollama.payloads == []


@pytest.mark.parametrize("answer", ['{"1": "uci', "[]", ""])
def test_bad_answer_empties_only_its_page(ollama: FakeOllama, answer: str) -> None:
    good = '{"1": "dobrze"}'
    ollama.answers = [answer, good, good]
    translator = Translator()

    assert translator.translate(["BAD", "PAGE"]) == ["", ""]
    assert translator.translate(["GOOD"]) == ["dobrze"]
    assert [message["role"] for message in ollama.payloads[1]["messages"]] == ["system", "user"]


def test_only_previous_page_is_context(ollama: FakeOllama) -> None:
    ollama.answers = ['{"1": "raz"}', '{"1": "dwa"}', '{"1": "trzy"}']
    translator = Translator()
    for text in ("ONE", "TWO", "THREE"):
        translator.translate([text])

    assert [message["content"] for message in ollama.payloads[2]["messages"][1:]] == [
        "1. TWO",
        '{"1": "dwa"}',
        "1. THREE",
    ]


def test_copied_english_is_asked_again_alone(ollama: FakeOllama) -> None:
    ollama.answers = ['{"1": "Hej", "2": "Where is he?"}', '{"1": "WHERE IS HE"}', '{"1": "Gdzie on jest?"}', '{"1": "Tu"}']
    translator = Translator()

    assert translator.translate(["HEY", "WHERE IS HE?"]) == ["Hej", "Gdzie on jest?"]
    assert [message["content"] for message in ollama.payloads[1]["messages"][1:]] == ["1. WHERE IS HE?"]

    translator.translate(["HERE"])
    assert ollama.payloads[3]["messages"][2]["content"] == '{"1": "Hej", "2": "Gdzie on jest?"}'


def test_text_still_in_english_counts_as_untranslated(ollama: FakeOllama) -> None:
    ollama.answers = ['{"1": "Peter!", "2": "#@%&!"}', '{"1": "Peter!"}', '{"1": "PETER"}']

    assert Translator().translate(["PETER!", "#@%&!"]) == ["", "#@%&!"]
    assert len(ollama.payloads) == 3


def test_missing_model_names_the_command(ollama: FakeOllama) -> None:
    ollama.models = ["other:latest"]

    with pytest.raises(TranslatorError, match=f"ollama pull {MODEL}"):
        Translator()


def test_ollama_not_running(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(translate._opener, "open", Mock(side_effect=URLError("Connection refused")))

    with pytest.raises(TranslatorError, match="https://ollama.com.*ollama serve"):
        Translator()
