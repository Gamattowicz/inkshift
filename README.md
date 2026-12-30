# inkshift

Lokalne narzędzie wiersza poleceń, które zamienia angielski komiks (CBZ, CBR albo CB7) w polski. Odczytuje tekst dymków i ramek narratora, tłumaczy go modelem działającym na Twoim komputerze i zapisuje obok nowy plik `<tytuł>-PL.cbz`.

## Instalacja

Potrzebne są [uv](https://docs.astral.sh/uv/) i [Ollama](https://ollama.com). Model do tłumaczenia zajmuje ok. 12 GB na dysku i działa najszybciej na karcie graficznej z 16 GB pamięci.

```
uv sync
ollama pull SpeakLeash/bielik-11b-v3.2-instruct:Q8_0
```

Do komiksów CBR (RAR) i CB7 (7z) potrzebny jest [7-Zip](https://7-zip.org). Pod WSL wystarczy 7-Zip zainstalowany w Windows; w samym Ubuntu: `sudo apt install 7zip 7zip-rar`. Pliki CBZ go nie potrzebują.

## Użycie

```
uv run inkshift "ścieżka/do/komiksu.cbz"
```

- Oryginalny plik nie jest zmieniany, a strony i tekst komiksu nie opuszczają komputera.
- Format jest rozpoznawany po zawartości pliku, nie po rozszerzeniu, więc działa też archiwum RAR albo 7z nazwane `.cbz`. Wynik to zawsze `<tytuł>-PL.cbz`. PDF jeszcze nie działa.
- Istniejący plik nigdy nie jest nadpisywany: kolejny wynik to `<tytuł>-PL (2).cbz`, potem `(3)` itd.
- Zmienione strony są zapisane jako bezstratny WebP, więc nowy plik jest większy od oryginału. Pozostałe strony są skopiowane bez zmian. Strona, której nie da się wyjąć z archiwum, zostaje zastąpiona pustą.
- Tekst leżący prosto na rysunku i onomatopeje zostają po angielsku i nie ma ich w raporcie.

### Czytnik w przeglądarce

```
uv run inkshift gui
uv run inkshift gui "ścieżka/do/folderu"
```

Komenda wypisuje adres czytnika. Ctrl+C kończy pracę. Czytnik jest dostępny tylko z tego komputera. Do samego czytania Ollama nie jest potrzebna.

#### Biblioteka

- Foldery z komiksami ustawia się w czytniku przyciskiem „Foldery”. „Dodaj folder” pozwala przejść po dysku albo wkleić ścieżkę (pod WSL otwiera okno wyboru folderu Windows), a „Usuń z listy” tylko zapomina folder: pliki zostają na dysku. `inkshift gui <folder>` też dopisuje folder do listy.
- Każdy folder jest na liście osobną grupą, razem z podfolderami. Lista pokazuje pliki `.cbz` i `.cbr`. Pierwsze otwarcie komiksu RAR albo 7z trwa ok. sekundy, bo 7-Zip go rozpakowuje; dwa ostatnio otwarte zostają rozpakowane w pamięci czytnika. Plik, którego nie da się otworzyć (np. PDF, albo RAR bez zainstalowanego 7-Zip), ma komunikat na okładce.
- Przy każdym komiksie jest okładka, postęp czytania (np. „6/12”, a ✓ przy przeczytanym) i liczba uwag z raportu. Na dole okładki są znaczki dostępnych wersji: czerwony „PL” i kremowy „EN”, a pod okładką pasek w dominującym kolorze tej okładki, wypełniony tak daleko, jak przeczytano (szara okładka daje pasek kremowy). Przycisk „Przetłumacz” pojawia się na dole okładki pod kursorem albo z fokusem klawiatury (na ekranie dotykowym zawsze). Kliknięcie znaczka, np. „3 uwagi”, otwiera komiks z raportem. Ostatnio otwarty, nieprzeczytany komiks jest na górze dużym tytułem z przyciskiem „Czytaj dalej”, a pozostałe (do 5) na półce „Czytasz teraz”; przy szukaniu i filtrach wszystkie są na półce.
- Pole szukania filtruje listę po tytule i nazwie folderu, bez względu na wielkość liter i polskie znaki: „zolw” znajduje „Żółw”. Esc czyści pole. Przełączniki „Po polsku” i „Nieprzeczytane” obok zawężają listę razem z szukaniem; po odświeżeniu są wyłączone.
- Kliknięcie nazwy folderu albo podfolderu zwija go i rozwija. Zwinięte zostają po odświeżeniu, a szukanie i filtry pokazują także to, co jest w nich.
- Komiks otwiera się na ostatnio czytanej stronie. Postęp jest zapisany na serwerze, więc przetrwa restart i otwarcie w innej przeglądarce.
- Przewracana strona lekko się wsuwa, a lista i czytnik przenikają się. Przy wyłączonych animacjach w systemie nic się nie rusza.

Czytnik zapisuje w katalogu użytkownika (zmienne `XDG_CONFIG_HOME`, `XDG_DATA_HOME` i `XDG_CACHE_HOME` zmieniają te miejsca):

- `~/.config/inkshift/folders.json`: foldery biblioteki,
- `~/.local/share/inkshift/progress.json`: postęp czytania,
- `~/.cache/inkshift/covers/`: okładki; po usunięciu powstaną ponownie.

#### Czytanie

- Pasek na dole jest widoczny, gdy rusza się mysz, i chowa się po 2 sekundach bez ruchu, w oknie i na pełnym ekranie. Zostaje, gdy kursor jest nad nim albo ma w sobie fokus klawiatury (Tab). Przewracanie stron klawiszami go nie przywołuje. Gdy paska nie ma, tytuł i numer strony są w lewym dolnym rogu.
- **Spacja** albo przełącznik „Po polsku │ Oryginał” w prawym dolnym rogu zmienia wersję; wypełniona jest ta na ekranie. Przytrzymana spacja pokazuje drugą wersję tylko na czas trzymania (podpowiedź o tym pojawia się raz). Komiks w jednej wersji ma w tym miejscu tylko napis „Tylko po angielsku” albo „Tylko po polsku”. Gdy są pliki `-PL.cbz`, `-PL (2).cbz` itd., pokazywany jest najnowszy.
- **Kółko myszy** albo **strzałki w lewo i prawo** zmieniają stronę, a **Home** i **End** przechodzą na pierwszą i ostatnią. Komiks przeczytany do końca otwiera się znów od pierwszej strony. W widoku „Szerokość okna” kółko i strzałki w górę i w dół przewijają stronę; na jej końcu kolejny ruch kółka przechodzi do następnej.
- **Dwie strony** to widok domyślny: pierwsza strona sama, potem 2–3, 4–5 itd. Gotowa rozkładówka jest pokazywana sama. Pozostałe widoki to „Jedna strona” i „Szerokość okna”. Przycisk „Widok” albo klawisz **V** przechodzi do następnego.
- **F** albo przycisk „Pełny ekran” włącza i wyłącza pełny ekran (wyłącza go też Esc).
- **Ctrl+kółko** (także szczypanie na touchpadzie), **+** i **−** powiększają stronę do 4×, a **dwuklik** powiększa ją w klikniętym miejscu. Powiększoną stronę przesuwa się myszą, kółkiem albo strzałkami. **0**, kolejny dwuklik albo przewrócenie strony wraca do zwykłej wielkości. W prawym górnym rogu widać wtedy poziom powiększenia.
- **G** albo przycisk „Strony” pokazuje miniatury wszystkich stron; kliknięcie otwiera stronę, a ×, Esc albo G zamyka siatkę. Suwak nad paskiem ma segment na każdą stronę: przeczytane są czerwone, strony widoczne na ekranie wyższe i kremowe, a nad stronami z uwagami z raportu jest żółta kropka (powyżej 120 stron segmenty zlewają się w jeden pasek). Pokazuje miniaturę strony pod kursorem i otwiera ją po puszczeniu.
- Za ostatnią stroną jest karta z okładką następnego zeszytu z tego samego folderu (w kolejności listy). Otwiera go „Czytaj dalej”, Enter albo strzałka w prawo; kółko myszy go nie otwiera. Po ostatnim zeszycie folderu karta proponuje komiks, który czytasz i nie skończyłeś.
- **Esc** zamyka raport, a bez niego wraca do listy (na pełnym ekranie najpierw wyłącza pełny ekran).
- **?** albo przycisk „?” pokazuje ściągę wszystkich skrótów.
- Kolejne strony wczytują się w tle, więc przewracanie do przodu nie czeka.

### Tłumaczenie w przeglądarce

Przycisk „Przetłumacz” na liście robi to samo co komenda `inkshift <plik>.cbz` i tak samo potrzebuje Ollamy.

- Naraz tłumaczy się jeden komiks. W tym czasie można czytać inne, odświeżyć stronę albo zamknąć kartę. Postęp i szacowany czas do końca są na górze listy, pod płynącymi falami, w których jedna linia to jedna strona (przy długich komiksach linii jest najwyżej 32): przetłumaczone falują w kolorach, tłumaczona jest czerwona, reszta tylko lekko drga; szukanie ich nie chowa, a okładka tłumaczonego komiksu ma znacznik „Tłumaczę 4/12”. Tytuł karty przeglądarki pokazuje postęp także podczas czytania, pasek czytnika ma cichą linijkę „Tłumaczę: …”, a koniec tłumaczenia ogłasza dymek na dole.
- Gdy tłumaczenie się nie uda, ramka pokazuje błąd i przycisk „Spróbuj ponownie”. Pliku, którego nie da się otworzyć, nie można też tłumaczyć.
- Karta za ostatnią stroną mówi, czy następny zeszyt jest po polsku. Gdy nie, „Przetłumacz” zaczyna jego tłumaczenie od razu.
- „Przerwij” pyta o potwierdzenie, kończy pracę po bieżącej stronie i polski plik nie powstaje. Tak samo działa Ctrl+C w terminalu; drugie Ctrl+C kończy od razu. Podczas przygotowania modeli przerwanie czeka, aż się załadują (przy pierwszym uruchomieniu także na pobranie detektora).
- „Przetłumacz ponownie” tworzy kolejny plik, a dotychczasowy zostaje.
- Przycisk „Raport” w czytniku otwiera raport obok stron, z liczbą uwag u góry i × do zamknięcia. Kliknięcie pozycji pokazuje stronę z ramką wokół dymku, a spacja porównuje go z oryginałem.

### Raport tłumaczenia

Raport jest zapisany w polskim pliku (`inkshift-report.json`), a komenda także go wypisuje. Pliki przetłumaczone starszą wersją inkshift go nie mają. Zawiera numery stron i dymków:

- **Nieodczytane:** zostały po angielsku.
- **Nieprzetłumaczone:** model oddał ten sam tekst albo żaden, albo zapytanie do Ollamy się nie udało (błąd jest wtedy wypisany), więc zostały po angielsku. Często to same imiona i nazwy.
- **Niepewny odczyt:** przetłumaczone, ale angielski tekst mógł być źle odczytany.
- **Bardzo mały tekst:** polski tekst zmieścił się dopiero poniżej progu czytelności, czyli 1/140 wysokości strony (22 px na stronie o wysokości 3056 px).
- **Tekst dotyka konturu:** polskie litery stykają się z konturem dymku albo z rysunkiem, bo w czytelnym rozmiarze nie dało się ich ułożyć inaczej.
- **Uszkodzone strony:** nie dało się ich odczytać.
- **Powtórzona nazwa w archiwum:** kilka stron ma tę samą nazwę pliku, więc są skopiowane bez zmian i zostały po angielsku.

Kody wyjścia: 0 = plik powstał, 1 = plik powstał, ale są uszkodzone strony, 2 = plik nie powstał.

Pierwsze uruchomienie pobiera model do wykrywania dymków (ok. 170 MB) do `~/.cache/inkshift/`. Potem internet nie jest potrzebny.

## Modele i font

- Wykrywanie dymków: [ogkalu/comic-text-and-bubble-detector](https://huggingface.co/ogkalu/comic-text-and-bubble-detector), licencja Apache 2.0.
- Odczyt tekstu: [RapidOCR](https://github.com/RapidAI/RapidOCR), modele są w paczce.
- Tłumaczenie: [Bielik 11B v3.2](https://huggingface.co/speakleash/Bielik-11B-v3.2-Instruct), licencja Apache 2.0.
- Font w dymkach: [Comic Neue Bold](https://github.com/google/fonts/tree/main/ofl/comicneue), licencja SIL OFL 1.1 (`src/inkshift/ComicNeue-OFL.txt`).
- Fonty czytnika: [Jost](https://github.com/google/fonts/tree/main/ofl/jost), [Caveat](https://github.com/google/fonts/tree/main/ofl/caveat) i [Courier Prime](https://github.com/google/fonts/tree/main/ofl/courierprime), licencja SIL OFL 1.1 (`src/inkshift/fonts/`).
