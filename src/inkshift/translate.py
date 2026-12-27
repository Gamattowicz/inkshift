import json
from collections.abc import Sequence
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

MODEL = "SpeakLeash/bielik-11b-v3.2-instruct:Q8_0"
OLLAMA_URL = "http://127.0.0.1:11434"
CHECK_TIMEOUT = 10  # seconds; WSL can leave a connection to a closed port hanging for over two minutes
TIMEOUT = 600  # the first translation also loads the model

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
        raise TranslatorError(
            f"Brak połączenia z Ollamą ({error}). Zainstaluj ją z https://ollama.com "
            "albo, jeśli już jest, uruchom poleceniem: ollama serve"
        ) from error


def _parse(content: str, count: int) -> list[str] | None:
    """Return one text per bubble, or None when the answer is not the requested JSON object."""
    try:
        answer = json.loads(content)
    except ValueError:
        return None
    if not isinstance(answer, dict):
        return None
    values = [answer.get(str(number)) for number in range(1, count + 1)]
    return [" ".join(value.split()) if isinstance(value, str) else "" for value in values]


class Translator:
    def __init__(self) -> None:
        names = {model["name"].casefold() for model in _send("/api/tags")["models"]}
        if MODEL.casefold() not in names:
            raise TranslatorError(f"Brakuje modelu do tłumaczenia. Pobierz go poleceniem: ollama pull {MODEL}")
        self._previous: list[dict[str, str]] = []

    def translate(self, texts: Sequence[str]) -> list[str]:
        """Translate the bubbles of one page; an empty string means there is no translation."""
        if not texts:
            return []
        keys = [str(number) for number in range(1, len(texts) + 1)]
        question = {"role": "user", "content": "\n".join(f"{key}. {text}" for key, text in zip(keys, texts))}
        answer = _send(
            "/api/chat",
            {
                "model": MODEL,
                "messages": [{"role": "system", "content": PROMPT}, *self._previous, question],
                "stream": False,
                "format": {
                    "type": "object",
                    "properties": {key: {"type": "string"} for key in keys},
                    "required": keys,
                },
                "options": {"temperature": 0.3, "num_ctx": 8192, "num_predict": 4096},
            },
        )
        content: str = answer["message"]["content"]
        translated = _parse(content, len(texts))
        if translated is None:
            return [""] * len(texts)
        self._previous = [question, {"role": "assistant", "content": content}]
        return translated
