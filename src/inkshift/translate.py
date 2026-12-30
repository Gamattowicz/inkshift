import json
import re
import sys
import unicodedata
from collections.abc import Iterable, Sequence
from difflib import SequenceMatcher
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

MODEL = "SpeakLeash/bielik-11b-v3.2-instruct:Q8_0"
OLLAMA_URL = "http://127.0.0.1:11434"
CHECK_TIMEOUT = 10  # seconds; WSL can leave a connection to a closed port hanging for over two minutes
TIMEOUT = 600  # the first translation also loads the model
RETRIES = 2  # for a bubble that came back in English or with the text of another bubble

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
Zwróć JSON: numer dymku -> {"en": angielski tekst tego dymku, przepisany bez zmian, "pl": jego polskie tłumaczenie}."""

# Comic text must stay on this computer, so a system-wide proxy is never used.
_opener = build_opener(ProxyHandler({}))


# Common words of one language that hardly occur in the other; without accents, which the reading of a bubble may lose.
POLISH_WORDS = frozenset("nie sie jest co jak tak mnie ci cie tym juz tylko moze czy dla jestem wiem jego ich bedzie masz byc byl tego tej kto gdzie".split())
ENGLISH_WORDS = frozenset("the and you is are was have with that this what for your of it not they his her".split())


class LanguageCheck:
    """Tells from the text of the bubbles, page after page, whether the comic is in Polish already."""

    def __init__(self) -> None:
        self.polish = self.english = 0

    def is_polish(self, texts: Iterable[str]) -> bool:
        """Take in the texts of one more page; true once the comic is surely Polish."""
        for text in texts:
            plain = unicodedata.normalize("NFD", text.lower().replace("ł", "l")).encode("ascii", "ignore").decode()
            for word in re.findall(r"[a-z]+", plain):
                self.polish += word in POLISH_WORDS
                self.english += word in ENGLISH_WORDS
        return self.polish >= 8 and self.polish > 3 * self.english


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


def _keys(count: int) -> list[str]:
    """Number the bubbles with equal width. Ollama makes the model answer in the alphabetical order of the keys,
    and with "10" before "2" the translations would land in the wrong bubbles."""
    return [str(number).zfill(len(str(count))) for number in range(1, count + 1)]


def _question(texts: Sequence[str]) -> str:
    return "\n".join(f"{key}. {text}" for key, text in zip(_keys(len(texts)), texts))


def _parse(content: str, texts: Sequence[str]) -> list[str | None] | None:
    """Return one text per bubble, or None when the answer is not the requested JSON object.

    A bubble gets None when its translation is missing or belongs to another bubble: the model sometimes joins
    or skips bubbles, which moves all the texts after them.
    """
    try:
        answer = json.loads(content)
    except (TypeError, ValueError):  # TypeError: content was not text at all
        return None
    if not isinstance(answer, dict):
        return None
    found: list[str | None] = []
    for key, text in zip(_keys(len(texts)), texts):
        match answer.get(key):
            case {"en": str(english), "pl": str(polish)} if _same_bubble(text, english):
                found.append(" ".join(polish.split()))
            case _:
                found.append(None)
    return found


def _letters(text: str) -> str:
    return re.sub(r"\W+", "", text).casefold()


def _same_bubble(text: str, repeated: str) -> bool:
    """Tell whether the model repeated the text of this bubble; it may correct what was misread."""
    wanted, given = (_letters(value) or value.strip() for value in (text, repeated))
    return SequenceMatcher(None, wanted, given, autojunk=False).ratio() >= 0.6


def _copied(text: str, translated: str) -> bool:
    """Tell whether the model gave the English words back; bare symbols such as #@%& may stay the same."""
    return _letters(text) != "" and _letters(text) == _letters(translated)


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
        answered = self._ask(texts, self._previous)
        if answered is None and self._previous:  # two long pages together may be too much for the model
            answered = self._ask(texts, [])
        if answered is None:
            self._previous = []  # the page before this one is no longer the previous page
            return [""] * len(texts)
        # The model sometimes copies the English of a bubble or of the whole end of a page, or mixes the bubbles up.
        # Asked about one bubble alone, it rarely does.
        translated: list[str] = []
        for text, polish in zip(texts, answered):
            for _ in range(RETRIES):
                if polish is not None and not _copied(text, polish):
                    break
                polish = (self._ask([text], []) or [None])[0]
            translated.append("" if polish is None or _copied(text, polish) else polish)
        # Copied English must not become an example for the next page.
        answer = {key: {"en": text, "pl": polish} for key, text, polish in zip(_keys(len(texts)), texts, translated)}
        self._previous = [
            {"role": "user", "content": _question(texts)},
            {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)},
        ]
        return translated

    def _ask(self, texts: Sequence[str], context: list[dict[str, str]]) -> list[str | None] | None:
        keys = _keys(len(texts))
        bubble = {"type": "object", "properties": {"en": {"type": "string"}, "pl": {"type": "string"}}, "required": ["en", "pl"]}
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
                "properties": {key: bubble for key in keys},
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
        return _parse(content, texts)
