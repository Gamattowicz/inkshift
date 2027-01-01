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

Komenda wypisuje adres czytnika. Ctrl+C kończy pracę. Czytnik jest dostępny tylko z tego komputera, chyba że włączysz dostęp z telefonu. Do samego czytania Ollama nie jest potrzebna.

#### Na telefonie

```sh
uv run inkshift gui --wifi
```

Komenda wypisuje też adres dla telefonu w tej samej sieci, z kodem dostępu. Otwórz go na telefonie raz: telefon zostanie zapamiętany, także po restarcie czytnika. Można też wpisać sam adres bez `/?kod=…`, a kod podać na stronie. Telefon czyta, tłumaczy i ma wspólny postęp z komputerem, ale nie widzi dysku i nie zmienia folderów. Usunięcie `~/.config/inkshift/wifi-code.txt` i ponowne uruchomienie tworzy nowy kod i odcina wszystkie telefony.

Cała strona na ekranie telefonu ma za małe litery, więc telefon pokazuje ją panel po panelu:

- Stuknięcie z prawej prowadzi do następnego panelu, a z ostatniego na następną stronę; z lewej wraca. Stuknięcie w środku pokazuje i chowa pasek. Schowany pasek wraca też po stuknięciu na samym dole ekranu, gdzie widać mały uchwyt.
- Na początku widać całą stronę, a następne stuknięcie przechodzi do pierwszego panelu. Wyłącza to i włącza „Całość na początku” pod „Widok” na pasku; „Całość na końcu” pokazuje ją jeszcze raz po ostatnim panelu. Czytnik pamięta wybór, osobno na każdym urządzeniu.
- Panel jest na środku, a reszta strony przyciemniona. Tekst obok da się nadal przeczytać, gdy panel zostanie źle wycięty.
- Panel za duży, żeby go czytać w całości, jest pokazywany w częściach, od lewej do prawej i w dół. Tak samo strona, na której panele nie zostały znalezione.
- Palec przesuwa stronę, a szybkie machnięcie w bok przechodzi do następnego albo poprzedniego panelu.
- Dwa palce zmieniają wielkość paneli, także następnych i po ponownym otwarciu.
- Dwa szybkie stuknięcia w środku pokazują całą stronę i znów panel.
- „Widok” na pasku zmienia układ: panel po panelu, jedna strona albo „Przewijanie”, czyli wszystkie strony jedna pod drugą, przesuwane palcem.
- W bibliotece każda grupa serii to jeden rząd okładek przesuwany palcem; „Wszystkie” obok nazwy rozkłada go w siatkę.
- Raport zajmuje cały ekran, a wybrana uwaga otwiera stronę z dymkiem na środku.

Połączenie nie jest szyfrowane, więc włączaj `--wifi` tylko w sieci, której ufasz.

Pod WSL potrzebna jest sieć `networkingMode=mirrored` w `.wslconfig` i jedna reguła zapory, dodana raz w PowerShellu uruchomionym jako administrator:

```powershell
New-NetFirewallHyperVRule -Name inkshift -DisplayName "inkshift" -Direction Inbound -VMCreatorId "{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}" -Protocol TCP -LocalPorts 8765 -Action Allow
```

Usuwa ją `Remove-NetFirewallHyperVRule -Name inkshift`.

#### Biblioteka

- Foldery z komiksami ustawia się w czytniku przyciskiem „Foldery”. „Dodaj folder” pozwala przejść po dysku albo wkleić ścieżkę (pod WSL otwiera okno wyboru folderu Windows), a „Usuń z listy” tylko zapomina folder: pliki zostają na dysku. `inkshift gui <folder>` też dopisuje folder do listy.
- Lista zaczyna się od półki serii: jedna okładka na podfolder z komiksami. Kliknięcie otwiera serię, a „Wszystkie serie” albo Esc wraca. Otwarta seria ma dużą okładkę i przycisk do czytania, które w szerokim oknie zostają na ekranie przy przewijaniu, a każdy zeszyt ma na okładce numer, np. „#12”. Zeszyty stoją według numerów, bez względu na to, czy w nazwie pliku jest „v5”, czy „vol 5”. „Spis serii” otwiera z boku listę wszystkich serii, z folderami w folderach tak jak na dysku. Zeszyty są z plików pliki `.cbz`, `.cbr` i `.cb7`, z tytułami bez znaczników wydania; pełna nazwa pliku jest w podpowiedzi. Folder na odłączonym dysku ma przycisk „Sprawdź ponownie”. Pierwsze otwarcie komiksu RAR albo 7z trwa ok. sekundy, bo 7-Zip go rozpakowuje; dwa ostatnio otwarte zostają rozpakowane w pamięci czytnika. Plik, którego nie da się otworzyć (np. PDF, albo RAR bez zainstalowanego 7-Zip), ma komunikat na okładce.
- „Ostatnio dodane” nad seriami to niezaczęte pliki z ostatnich 30 dni; w serii mają na okładce „Nowy”. Liczy się data, kiedy plik trafił do folderu, a nowe tłumaczenie nie robi z komiksu nowego.
- W otwartej serii „Lista” zamienia duże okładki na wiersze z małą okładką, a „Od najnowszych” odwraca kolejność. Oba wybory są zapamiętane.
- Przy każdym komiksie jest okładka, postęp czytania (np. „6/12”, a ✓ przy przeczytanym; czytany ponownie ma jedno i drugie). Komiks w obu wersjach ma na okładce „PL EN”, a pod okładką jest pasek w dominującym kolorze tej okładki, wypełniony tak daleko, jak przeczytano (szara okładka daje pasek kremowy). Komiks tylko po angielsku ma na okładce przycisk „Przetłumacz”, a mający obie wersje „Przetłumacz ponownie”, widoczny pod kursorem albo z fokusem klawiatury (na ekranie dotykowym zawsze). Pod tytułem jest liczba uwag z raportu, np. „3 uwagi”: kliknięcie otwiera komiks z raportem, a żółta oznacza, że czegoś nie dało się odczytać. Ostatnio czytany komiks jest na górze z okładką i przyciskiem „Czytaj dalej”, a obok półka pozostałych (do 8). Samo otwarcie komiksu tu nie wystarcza, trzeba przewrócić stronę.
- Plik ma wersję polską, gdy w nazwie jest osobne „PL” albo „polish” albo znak polskiej grupy (911Comics, MStranslations). Gdy nazwa tego nie mówi, w menu „⋯” na okładce można wybrać „Oznacz jako polski”. Tłumaczenie samo też sprawdza język pierwszych dymków: gdy są po polsku, zatrzymuje się, nie tworzy pliku i proponuje to oznaczenie (w terminalu `--mimo-to` tłumaczy taki plik mimo wszystko). To samo menu oznacza komiks jako przeczytany albo nieprzeczytany, a „⋯” przy nazwie otwartej serii oznacza tak całą serię, także jako polską. Każde oznaczenie cofa „Cofnij” w komunikacie na dole albo **Ctrl+Z**, dopóki komunikat widać.
- „Dodaj do ulubionych” w menu „⋯” na okładce zeszytu albo serii (także przy nazwie otwartej serii) daje jej gwiazdkę. Obok szukania pojawia się wtedy przełącznik „Ulubione”, który pokazuje tylko ulubione serie w całości i ulubione zeszyty z pozostałych.
- Pole szukania filtruje listę po tytule i nazwie folderu, bez względu na wielkość liter i polskie znaki: „zolw” znajduje „Żółw”, a „wolverine 5” zeszyt 5, nie 75. ↓ przechodzi do wyników, Enter otwiera wynik, gdy jest tylko jeden, a Esc wraca z wyniku do pola i je czyści. Przełączniki „Zaczęte” (zaczęte serie i to, co w nich zostało) i „Do przetłumaczenia” obok zawężają listę razem z szukaniem, a liczba trafień („1 z 3”) stoi obok nich i przy nagłówkach. Szukanie i filtry są zapisane w adresie, więc przetrwają odświeżenie. **/** przenosi do pola szukania, a **?** pokazuje skróty.
- Komiks otwiera się na ostatnio czytanej stronie. Powrót do biblioteki zostawia ją w tym samym miejscu. Postęp jest zapisany na serwerze, więc przetrwa restart i otwarcie w innej przeglądarce.
- Przewracana strona lekko się wsuwa, a lista i czytnik przenikają się. Przy wyłączonych animacjach w systemie nic się nie rusza.

Czytnik zapisuje w katalogu użytkownika (zmienne `XDG_CONFIG_HOME`, `XDG_DATA_HOME` i `XDG_CACHE_HOME` zmieniają te miejsca):

- `~/.config/inkshift/folders.json`: foldery biblioteki,
- `~/.config/inkshift/wifi-code.txt`: kod dostępu dla telefonu (powstaje przy pierwszym `--wifi`),
- `~/.local/share/inkshift/progress.json`: postęp czytania,
- `~/.local/share/inkshift/favorites.json`: ulubione zeszyty i serie,
- `~/.local/share/inkshift/languages.json`: wersje językowe ustawione ręcznie,
- `~/.cache/inkshift/covers/`: okładki; po usunięciu powstaną ponownie.

#### Czytanie

- Pasek na dole chowa się po 2 sekundach bez ruchu myszy, w oknie i na pełnym ekranie, a wraca, gdy mysz zbliży się do dolnej krawędzi albo wyraźnie się przesunie. Zostaje, gdy kursor jest nad nim albo ma w sobie fokus klawiatury (Tab). Przewracanie stron klawiszami go nie przywołuje. Gdy paska nie ma, tytuł i numer strony są w lewym dolnym rogu.
- **Spacja** albo przełącznik „Po polsku │ Oryginał” w prawym dolnym rogu zmienia wersję; wypełniona jest ta na ekranie. Przytrzymana spacja pokazuje drugą wersję tylko na czas trzymania (podpowiedź o tym pojawia się raz). Na przycisku wybranym klawiszem Tab spacja działa jak zwykle: naciska go. Komiks w jednej wersji ma w tym miejscu napis „Tylko po angielsku” albo „Tylko po polsku”; przy angielskim jest też „Przetłumacz”, a gdy nazwa pliku nie podaje języka, „Oznacz jako polski” (w węższym oknie tylko w menu na okładce). Gdy są pliki `-PL.cbz`, `-PL (2).cbz` itd., pokazywany jest najnowszy.
- **Kółko myszy**, **strzałki w lewo i prawo**, **Page Up** i **Page Down** albo kliknięcie obok strony zmieniają stronę, a **Home** i **End** przechodzą na pierwszą i ostatnią. Komiks jest przeczytany, gdy dojdzie się do ostatniej strony, przewracając kolejne; skok na koniec się nie liczy i nie zmienia zapisanego miejsca. Przeczytany otwiera się znów od pierwszej strony. W widoku „Szerokość okna” kółko, Page Up, Page Down i strzałki w górę i w dół przewijają stronę; na jej końcu kolejny ruch kółka albo Page Down przechodzi do następnej.
- **Dwie strony** to widok domyślny (w oknie wyższym niż szerszym „Jedna strona”): pierwsza strona sama, potem 2–3, 4–5 itd. Gotowa rozkładówka jest pokazywana sama. Pozostałe widoki to „Jedna strona”, „Szerokość okna”, „Przewijanie” i „Panel po panelu”. Wybiera się je pod przyciskiem „Widok” na pasku, a klawisz **V** przechodzi do następnego.
- **Przewijanie** pokazuje wszystkie strony jedna pod drugą. Kółko, Page Up, Page Down i strzałki w górę i w dół przewijają, a strzałki w lewo i prawo przechodzą do sąsiedniej strony. Nie ma w nim powiększania.
- **Panel po panelu** pokazuje najpierw całą stronę (wyłącza to „Całość na początku” pod „Widok”, a „Całość na końcu” pokazuje ją też po panelach), a potem ustawia panel na środku i przyciemnia resztę. Strzałki w lewo i prawo, kółko, Page Up i Page Down albo kliknięcie z lewej lub z prawej przechodzą do poprzedniego i następnego panelu, także na sąsiednią stronę. Dwuklik w środku pokazuje całą stronę i z powrotem panel, a strony można też przesuwać myszą.
- **F** albo przycisk „Pełny ekran” włącza i wyłącza pełny ekran (wyłącza go też Esc).
- **Ctrl+kółko** (także szczypanie na touchpadzie), **+** i **−** powiększają stronę do 4×, a **dwuklik** powiększa ją w klikniętym miejscu. Powiększoną stronę przesuwa się myszą, kółkiem albo strzałkami. **0**, kolejny dwuklik albo przewrócenie strony wraca do zwykłej wielkości. W prawym górnym rogu widać wtedy poziom powiększenia.
- **G** albo przycisk „Strony” pokazuje miniatury wszystkich stron; kliknięcie otwiera stronę, a ×, Esc albo G zamyka siatkę. Suwak nad paskiem ma segment na każdą stronę: czerwone sięgają zapisanego miejsca, strony widoczne na ekranie wyższe i kremowe, a nad stronami z uwagami z raportu jest żółta kropka (powyżej 120 stron segmenty zlewają się w jeden pasek). Pokazuje miniaturę strony pod kursorem z liczbą uwag i otwiera ją po puszczeniu.
- Za ostatnią stroną jest karta z okładką następnego zeszytu z tego samego folderu (w kolejności listy). Otwiera go „Czytaj dalej”, Enter albo strzałka w prawo; kółko myszy go nie otwiera. Po ostatnim zeszycie folderu karta proponuje komiks, który czytasz i nie skończyłeś.
- „Zeszyty” na pasku pokazuje okładki całej serii z numerami i postępem i przenosi do wybranego zeszytu bez wracania do biblioteki. Ten sam rząd jest na karcie końca.
- **Esc** zamyka raport, a bez niego wraca do listy (na pełnym ekranie najpierw wyłącza pełny ekran).
- Gdy serwer przestanie działać, czytnik o tym mówi, a po jego powrocie sam wczytuje brakujące strony i zapisuje miejsce.
- **?** albo przycisk „?” pokazuje ściągę wszystkich skrótów.
- Kolejne strony wczytują się w tle, więc przewracanie do przodu nie czeka.

### Tłumaczenie w przeglądarce

Przycisk „Przetłumacz” na liście, w czytniku i na karcie końca robi to samo co komenda `inkshift <plik>.cbz` i tak samo potrzebuje Ollamy.

- Naraz tłumaczy się jeden komiks. W tym czasie można czytać inne, odświeżyć stronę albo zamknąć kartę. Postęp i szacowany czas do końca są na górze listy, pod płynącymi falami, w których jedna linia to jedna strona (przy długich komiksach linii jest najwyżej 32): przetłumaczone falują w kolorach, tłumaczona jest czerwona, reszta tylko lekko drga; szukanie ich nie chowa, a okładka tłumaczonego komiksu ma znacznik „Tłumaczę 4/12”. Tytuł karty przeglądarki pokazuje postęp także podczas czytania, pasek czytnika ma cichą linijkę „Tłumaczę 4/12: …”, a na przewiniętej liście i w oknie węższym niż 1200 px taka linijka jest na dole okna. Koniec tłumaczenia ogłasza komunikat na dole, który czeka na zamknięcie.
- Gdy tłumaczenie się nie uda, ramka pokazuje powód i przycisk „Spróbuj ponownie”, a po przerwaniu „Przetłumacz od nowa”; × ją zamyka. Pliku, którego nie da się otworzyć, nie można też tłumaczyć.
- Karta za ostatnią stroną mówi, czy następny zeszyt jest po polsku. Gdy nie, „Przetłumacz” zaczyna jego tłumaczenie od razu.
- „Przerwij” pyta o potwierdzenie i mówi, ile gotowych stron przepadnie; kończy pracę po bieżącej stronie i polski plik nie powstaje. Tak samo działa Ctrl+C w terminalu; drugie Ctrl+C kończy od razu. Podczas przygotowania modeli przerwanie czeka, aż się załadują (przy pierwszym uruchomieniu także na pobranie detektora).
- „Przetłumacz ponownie” tworzy kolejny plik, a dotychczasowy zostaje.
- Przycisk „Raport” w czytniku otwiera raport obok stron, z liczbą uwag u góry i × do zamknięcia. Uwagi idą po kolei według stron, a dymek z kilkoma problemami jest na liście raz, z odczytanym tekstem (EN) i tłumaczeniem (PL). Kliknięcie pozycji pokazuje stronę z ramką wokół dymku, a spacja porównuje go z oryginałem. **N** i **P** przechodzą do następnej i poprzedniej uwagi, także przy zamkniętym raporcie. Oglądanie uwag nie zmienia zapisanego miejsca w komiksie.

### Raport tłumaczenia

Raport jest zapisany w polskim pliku (`inkshift-report.json`), a komenda także go wypisuje, od najważniejszych uwag. Pliki przetłumaczone starszą wersją inkshift go nie mają. Zawiera numery stron i dymków oraz rodzaj uwagi:

- **Uszkodzone strony:** nie dało się ich odczytać.
- **Nieodczytane:** zostały po angielsku.
- **Niepewny odczyt:** przetłumaczone, ale angielski tekst mógł być źle odczytany.
- **Tekst dotyka konturu:** polskie litery stykają się z konturem dymku albo z rysunkiem, bo w czytelnym rozmiarze nie dało się ich ułożyć inaczej.
- **Bardzo mały tekst:** polski tekst zmieścił się dopiero poniżej progu czytelności, czyli 1/140 wysokości strony (22 px na stronie o wysokości 3056 px).
- **Powtórzona nazwa w archiwum:** kilka stron ma tę samą nazwę pliku, więc są skopiowane bez zmian i zostały po angielsku.
- **Nieprzetłumaczone:** model oddał ten sam tekst albo żaden, albo zapytanie do Ollamy się nie udało (błąd jest wtedy wypisany), więc zostały po angielsku. Często to same imiona i nazwy.

Kody wyjścia: 0 = plik powstał, 1 = plik powstał, ale są uszkodzone strony, 2 = plik nie powstał.

Pierwsze uruchomienie pobiera model do wykrywania dymków (ok. 170 MB) do `~/.cache/inkshift/`, a pierwsze czytanie na telefonie albo w widoku „Panel po panelu” model do wykrywania paneli (ok. 12 MB). Potem internet nie jest potrzebny.

## Modele i font

- Wykrywanie dymków: [ogkalu/comic-text-and-bubble-detector](https://huggingface.co/ogkalu/comic-text-and-bubble-detector), licencja Apache 2.0.
- Wykrywanie paneli: [cedarrapidsboy/inkwell-panel-models](https://huggingface.co/cedarrapidsboy/inkwell-panel-models), licencja AGPL 3.0; model jest pobierany, nie ma go w repozytorium.
- Odczyt tekstu: [RapidOCR](https://github.com/RapidAI/RapidOCR), modele są w paczce.
- Tłumaczenie: [Bielik 11B v3.2](https://huggingface.co/speakleash/Bielik-11B-v3.2-Instruct), licencja Apache 2.0.
- Font w dymkach: [Comic Neue Bold](https://github.com/google/fonts/tree/main/ofl/comicneue), licencja SIL OFL 1.1 (`src/inkshift/ComicNeue-OFL.txt`).
- Fonty czytnika: [Jost](https://github.com/google/fonts/tree/main/ofl/jost), [Caveat](https://github.com/google/fonts/tree/main/ofl/caveat) i [Courier Prime](https://github.com/google/fonts/tree/main/ofl/courierprime), licencja SIL OFL 1.1 (`src/inkshift/fonts/`).
