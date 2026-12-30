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
        self.answers: list[str | Exception] = []
        self.payloads: list[dict[str, Any]] = []

    def send(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        if payload is None:
            assert path == "/api/tags"
            return {"models": [{"name": name} for name in self.models]}
        assert path == "/api/chat"
        self.payloads.append(payload)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return {"message": {"content": answer}}


def reply(*bubbles: tuple[str, str]) -> str:
    """Answer like the model: for every bubble its English text and the Polish one."""
    width = len(str(len(bubbles)))
    return json.dumps({str(number).zfill(width): {"en": en, "pl": pl} for number, (en, pl) in enumerate(bubbles, start=1)})


@pytest.fixture
def ollama(monkeypatch: pytest.MonkeyPatch) -> FakeOllama:
    fake = FakeOllama()
    monkeypatch.setattr(translate, "_send", fake.send)
    return fake


def test_keeps_bubble_order_and_count(ollama: FakeOllama) -> None:
    ollama.answers = [json.dumps({"2": {"en": "TWICE", "pl": "dwa\n  razy"}, "1": {"en": "ONE", "pl": "raz"}, "4": {"en": "X", "pl": "nadmiar"}}), "{}", "{}"]

    assert Translator().translate(["ONE", "TWICE", "THREE"]) == ["raz", "dwa razy", ""]
    assert ollama.payloads[0]["format"]["required"] == ["1", "2", "3"]


def test_numbers_keep_their_order_when_sorted_as_text(ollama: FakeOllama) -> None:
    texts = [f"BUBBLE {letter * 5}" for letter in "ABCDEFGHIJKL"]
    ollama.answers = [reply(*[(text, text.replace("BUBBLE", "dymek")) for text in texts])]

    assert Translator().translate(texts) == [text.replace("BUBBLE", "dymek") for text in texts]
    keys = ollama.payloads[0]["format"]["required"]  # Ollama sorts them, and the model answers in that order
    assert keys == sorted(keys) and len(keys) == 12
    assert ollama.payloads[0]["messages"][-1]["content"].startswith("01. BUBBLE AAAAA\n02. ")


def test_translation_of_another_bubble_is_asked_again_alone(ollama: FakeOllama) -> None:
    texts = ["GLARFF!", "WE'VE DISCUSSED THIS!", "SYMBIE LIVES IN THE N0W."]
    ollama.answers = [
        reply((texts[1], "Omawialiśmy to!"), (texts[1], "Omawialiśmy to!"), ("Symbie lives in the now.", "Symbie żyje chwilą.")),
        reply((texts[0], "Glarf!")),
    ]

    assert Translator().translate(texts) == ["Glarf!", "Omawialiśmy to!", "Symbie żyje chwilą."]
    assert ollama.payloads[1]["messages"][-1]["content"] == "1. GLARFF!"


def test_bubble_that_stays_mixed_up_counts_as_untranslated(ollama: FakeOllama) -> None:
    ollama.answers = [reply(("WHERE IS HE?", "Gdzie on jest?"))] * 3

    assert Translator().translate(["PATCHES!"]) == [""]


def test_long_page_is_asked_again_without_the_one_before(ollama: FakeOllama) -> None:
    ollama.answers = [reply(("ONE", "raz")), '{"1": {"en": "TW', reply(("TWO", "dwa"))]
    translator = Translator()
    translator.translate(["ONE"])

    assert translator.translate(["TWO"]) == ["dwa"]
    assert [message["role"] for message in ollama.payloads[2]["messages"]] == ["system", "user"]


def test_page_without_bubbles_sends_nothing(ollama: FakeOllama) -> None:
    assert Translator().translate([]) == []
    assert ollama.payloads == []


@pytest.mark.parametrize("answer", ['{"1": "uci', "[]", ""])
def test_bad_answer_empties_only_its_page(ollama: FakeOllama, answer: str) -> None:
    good = reply(("GOOD", "dobrze"))
    ollama.answers = [answer, good, good]
    translator = Translator()

    assert translator.translate(["BAD", "PAGE"]) == ["", ""]
    assert translator.translate(["GOOD"]) == ["dobrze"]
    assert [message["role"] for message in ollama.payloads[1]["messages"]] == ["system", "user"]


def test_bad_page_leaves_no_context(ollama: FakeOllama) -> None:
    ollama.answers = [reply(("ONE", "raz")), "nie JSON", "nie JSON", reply(("THREE", "trzy"))]
    translator = Translator()
    for text in ("ONE", "BAD", "THREE"):
        translator.translate([text])

    assert [message["role"] for message in ollama.payloads[3]["messages"]] == ["system", "user"]


def test_failed_request_empties_only_its_page(ollama: FakeOllama) -> None:
    ollama.answers = [TranslatorError("Ollama zgłosiła błąd 500"), reply(("GOOD", "dobrze"))]
    translator = Translator()

    assert translator.translate(["LOST", "PAGE"]) == ["", ""]
    assert translator.translate(["GOOD"]) == ["dobrze"]


def test_only_previous_page_is_context(ollama: FakeOllama) -> None:
    ollama.answers = [reply(("ONE", "raz")), reply(("TWO", "dwa")), reply(("THREE", "trzy"))]
    translator = Translator()
    for text in ("ONE", "TWO", "THREE"):
        translator.translate([text])

    assert [message["content"] for message in ollama.payloads[2]["messages"][1:]] == [
        "1. TWO",
        '{"1": {"en": "TWO", "pl": "dwa"}}',
        "1. THREE",
    ]


def test_copied_english_is_asked_again_alone(ollama: FakeOllama) -> None:
    where = "WHERE IS HE?"
    ollama.answers = [
        reply(("HEY", "Hej"), (where, "Where is he?")),
        reply((where, "WHERE IS HE")),
        reply((where, "Gdzie on jest?")),
        reply(("HERE", "Tu")),
    ]
    translator = Translator()

    assert translator.translate(["HEY", "WHERE IS HE?"]) == ["Hej", "Gdzie on jest?"]
    assert [message["content"] for message in ollama.payloads[1]["messages"][1:]] == ["1. WHERE IS HE?"]

    translator.translate(["HERE"])
    assert ollama.payloads[3]["messages"][2]["content"] == json.dumps(
        {"1": {"en": "HEY", "pl": "Hej"}, "2": {"en": where, "pl": "Gdzie on jest?"}}
    )


def test_text_still_in_english_counts_as_untranslated(ollama: FakeOllama) -> None:
    ollama.answers = [
        reply(("PETER!", "Peter!"), ("#@%&!", "#@%&!")),
        reply(("PETER!", "Peter!")),
        reply(("PETER!", "PETER")),
    ]

    assert Translator().translate(["PETER!", "#@%&!"]) == ["", "#@%&!"]
    assert len(ollama.payloads) == 3


def test_missing_model_names_the_command(ollama: FakeOllama) -> None:
    ollama.models = ["other:latest"]

    with pytest.raises(TranslatorError, match=f"ollama pull {MODEL}"):
        Translator()


@pytest.mark.parametrize("reply", [{"error": "model crashed"}, {"message": {"content": None}}])
def test_odd_chat_reply_empties_the_page(ollama: FakeOllama, monkeypatch: pytest.MonkeyPatch, reply: Any) -> None:
    translator = Translator()
    monkeypatch.setattr(translate, "_send", lambda path, payload=None: reply)

    assert translator.translate(["HEY"]) == [""]


def test_odd_tags_reply_is_a_translator_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(translate, "_send", lambda path, payload=None: {})

    with pytest.raises(TranslatorError, match="nieoczekiwaną"):
        Translator()


@pytest.mark.parametrize("error", [TimeoutError("timed out"), URLError(TimeoutError("timed out"))])
def test_timeout_is_not_reported_as_missing_ollama(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    monkeypatch.setattr(translate._opener, "open", Mock(side_effect=error))

    with pytest.raises(TranslatorError, match="nie odpowiedziała w ciągu 10 s"):
        Translator()


def test_ollama_not_running(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(translate._opener, "open", Mock(side_effect=URLError("Connection refused")))

    with pytest.raises(TranslatorError, match="https://ollama.com.*ollama serve"):
        Translator()
