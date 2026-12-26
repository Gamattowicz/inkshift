# inkshift

Lokalne narzędzie wiersza poleceń, które docelowo zamieni angielski komiks w polski plik CBZ. Na razie odczytuje angielski tekst z dymków i ramek narratora w pliku CBZ i wypisuje go strona po stronie.

## Instalacja

Potrzebny jest [uv](https://docs.astral.sh/uv/).

```
uv sync
```

## Użycie

```
uv run inkshift "ścieżka/do/komiksu.cbz"
```

- `(?)` oznacza niepewny odczyt, a `[nieodczytany]` dymek, z którego nie udało się odczytać tekstu. Na końcu jest podsumowanie z numerami stron.
- Oryginalny plik nie jest zmieniany, a strony komiksu nie opuszczają komputera.
- Kody wyjścia: 0 = wszystkie strony przetworzone, 1 = pominięto uszkodzone strony, 2 = nie udało się zacząć.

Pierwsze uruchomienie pobiera model (ok. 170 MB) do `~/.cache/inkshift/`. Potem internet nie jest potrzebny.

## Modele

- Wykrywanie dymków: [ogkalu/comic-text-and-bubble-detector](https://huggingface.co/ogkalu/comic-text-and-bubble-detector), licencja Apache 2.0.
- Odczyt tekstu: [RapidOCR](https://github.com/RapidAI/RapidOCR), modele są w paczce.
