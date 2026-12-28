import json
import re
import sys
from collections.abc import Sequence
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

MODEL = "SpeakLeash/bielik-11b-v3.2-instruct:Q8_0"
OLLAMA_URL = "http://127.0.0.1:11434"
CHECK_TIMEOUT = 10  # seconds; WSL can leave a connection to a closed port hanging for over two minutes
TIMEOUT = 600  # the first translation also loads the model
RETRIES = 2  # for a bubble that came back in English

PROMPT = """\
Jesteś tłumaczem komiksów z angielskiego na polski. Dostajesz ponumerowane teksty dymków z jednej strony, w kolejności czytania.
Zasady:
- Pisz naturalnym, potocznym językiem polskiego komiksu, a nie słowo w słowo. Idiomy oddawaj polskimi odpowiednikami.
- Tekst pochodzi z automatycznego odczytu: może mieć sklejone słowa i literówki. Domyśl się właściwego brzmienia.
- Tłumacz zwięźle: dymek ma mało miejsca, więc polski tekst nie powinien być dłuższy niż angielski.
- Imiona, pseudonimy bohaterów i nazwy własne zostaw bez zmian, ale odmieniaj je po polsku.
- Zdanie może przechodzić z dymku do dymku. Zachowaj podział na dymki.
- To komiks dla dorosłego czytelnika. Przekleństwa tłumacz bez cenzury i bez łagodzenia, z tą samą siłą co w oryginale. Skala: "hell", "damn" to "cholera", "do diabła"; "ass", "bastard", "shit" to "dupa", "drań", "gówno"; "fuck", "motherfucker" to "kurwa", "pierdolić", "skurwysyn". Łagodnych zdań nie zaostrzaj.
- Jeśli przekleństwo jest zapisane symbolami, np. #@%&, przepisz te symbole.
- Nie dodawaj treści, których nie ma w oryginale. Używaj tylko prawdziwych polskich słów i poprawnej odmiany.
- Przetłumacz każdy dymek, także krótki. Nie przepisuj angielskiego tekstu; bez zmian zostają tylko same imiona i nazwy własne.
- Jeżeli tekstu nie da się zrozumieć, zwróć pusty napis.
Zwróć JSON: numer dymku -> polski tekst."""

# Comic text must stay on this computer, so a system-wide proxy is never used.
_opener = build_opener(ProxyHandler({}))


class TranslatorError(Exception):
    """The translation model is unavailable; the message is meant for the user."""


def _send(path: str, payload: dict[str, Any] | None = None) -> Any:
    """Return Ollama's JSON answer: GET without a payload, POST with one."""
    data, timeout = (None, CHECK_TIMEOUT) if payload is None else (json.dumps(payload).encode(), TIMEOUT)
    request = Request(OLLAMA_URL + path, data, {"Content-Type": "application/json"})
    try:
        with _opener.open(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        details = error.read().decode(errors="replace")
        raise TranslatorError(f"Ollama zgłosiła błąd {error.code}: {details}") from error
    except (OSError, HTTPException, ValueError) as error:
        if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
            raise TranslatorError(
                f"Ollama nie odpowiedziała w ciągu {timeout} s. Jeśli nie działa, uruchom ją poleceniem: ollama serve"
            ) from error
        raise TranslatorError(
            f"Brak połączenia z Ollamą ({error}). Zainstaluj ją z https://ollama.com "
            "albo, jeśli już jest, uruchom poleceniem: ollama serve"
        ) from error


def _question(texts: Sequence[str]) -> str:
    return "\n".join(f"{number}. {text}" for number, text in enumerate(texts, start=1))


def _parse(content: str, count: int) -> list[str] | None:
    """Return one text per bubble, or None when the answer is not the requested JSON object."""
    try:
        answer = json.loads(content)
    except (TypeError, ValueError):  # TypeError: content was not text at all
        return None
    if not isinstance(answer, dict):
        return None
    values = [answer.get(str(number)) for number in range(1, count + 1)]
    return [" ".join(value.split()) if isinstance(value, str) else "" for value in values]


def _copied(text: str, translated: str) -> bool:
    """Tell whether the model gave the English words back; bare symbols such as #@%& may stay the same."""
    english, polish = (re.sub(r"\W+", "", value).casefold() for value in (text, translated))
    return english != "" and english == polish


class Translator:
    def __init__(self) -> None:
        models = _send("/api/tags")
        try:
            names = {model["name"].casefold() for model in models["models"]}
        except (AttributeError, KeyError, TypeError) as error:
            raise TranslatorError(f"Ollama dała nieoczekiwaną odpowiedź: {models!r:.200}") from error
        if MODEL.casefold() not in names:
            raise TranslatorError(f"Brakuje modelu do tłumaczenia. Pobierz go poleceniem: ollama pull {MODEL}")
        self._previous: list[dict[str, str]] = []

    def translate(self, texts: Sequence[str]) -> list[str]:
        """Translate the bubbles of one page; an empty string means there is no translation.

        That includes text which stays the same in Polish, such as a lone name.
        """
        if not texts:
            return []
        translated = self._ask(texts, self._previous)
        if translated is None:
            self._previous = []  # the page before this one is no longer the previous page
            return [""] * len(texts)
        # The model sometimes copies the English of a bubble or of the whole end of a page. Asked alone, it rarely does.
        for index, text in enumerate(texts):
            for _ in range(RETRIES):
                if not _copied(text, translated[index]):
                    break
                translated[index] = (self._ask([text], []) or [""])[0]
            if _copied(text, translated[index]):
                translated[index] = ""
        # Copied English must not become an example for the next page.
        answer = {str(number): text for number, text in enumerate(translated, start=1)}
        self._previous = [
            {"role": "user", "content": _question(texts)},
            {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)},
        ]
        return translated

    def _ask(self, texts: Sequence[str], context: list[dict[str, str]]) -> list[str] | None:
        keys = [str(number) for number in range(1, len(texts) + 1)]
        payload = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": PROMPT},
                *context,
                {"role": "user", "content": _question(texts)},
            ],
            "stream": False,
            "format": {
                "type": "object",
                "properties": {key: {"type": "string"} for key in keys},
                "required": keys,
            },
            "options": {"temperature": 0.3, "num_ctx": 8192, "num_predict": 4096},
        }
        try:
            answer = _send("/api/chat", payload)
        except TranslatorError as error:  # one failed request costs only these bubbles; they go into the report
            print(error, file=sys.stderr)
            return None
        try:
            content = answer["message"]["content"]
        except (KeyError, TypeError):  # e.g. {"error": ...}: a bad answer, like broken JSON
            return None
        return _parse(content, len(texts))
