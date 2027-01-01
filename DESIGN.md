---
name: inkshift
description: Czytnik komiksów jak wkładka do kasety — granatowy karton, kremowy papier, czerwony pas, niebieski tusz.
colors:
  navy: "#171a24"
  raised: "#232736"
  deep: "#11131b"
  cream: "#f4f1e8"
  red: "#d7263d"
  red-text: "#ff6b7d"
  blue: "#1d3fa8"
  muted: "#9aa0b8"
  amber: "#e9b44c"
typography:
  display:
    fontFamily: "Caveat, cursive"
    fontSize: "clamp(2.25rem, 3vw, 3.25rem)"
    fontWeight: 700
    lineHeight: 1.15
  body:
    fontFamily: "Jost, sans-serif"
    fontSize: "1rem"
    fontWeight: 500
    lineHeight: 1.45
  label:
    fontFamily: "Courier Prime, monospace"
    fontSize: "0.8125rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.12em"
  small:
    fontFamily: "Jost, sans-serif"
    fontSize: "0.875rem"
  heading:
    fontFamily: "Jost, sans-serif"
    fontSize: "1.2rem"
  section:
    fontFamily: "Jost, sans-serif"
    fontSize: "1.5rem"
rounded:
  none: "0"
components:
  button-primary:
    backgroundColor: "{colors.red}"
    textColor: "#ffffff"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
  button-outline:
    textColor: "{colors.cream}"
    typography: "{typography.label}"
    padding: "0.45rem 0.9rem"
  card:
    backgroundColor: "{colors.cream}"
    textColor: "{colors.navy}"
---

# inkshift — system wizualny

## Overview

Cały interfejs to jeden plik, `src/inkshift/reader.html`, z tymi kolorami jako zmiennymi CSS. Tłem jest granat, na nim krem. Komiks jest najważniejszy: czytnik chowa pasek, a ozdoby mają miejsce na liście. Fonty leżą w `src/inkshift/fonts/`; strona nie pobiera niczego z sieci.

## Colors

- **navy** tło, **deep** pasek czytnika, **raised** miejsce na obraz i panele na granacie: raport, foldery, stan tłumaczenia, wyłączony przycisk na okładce.
- **cream** tekst na granacie oraz małe kartki: pomoc, pytania, menu, podpowiedzi, komunikaty. Nigdy panel na całą wysokość: przy czytaniu w ciemności razi.
- **red** wypełnienia (przycisk główny, wybrana wersja w czytniku, suwak do zapisanego miejsca). Jako tekst albo linia na granacie tylko **red-text**, bo `red` ma za mały kontrast.
- **blue** tusz na kremie. **muted** tekst drugorzędny. **amber** uwagi, ostrzeżenia i błędy; poza nimi tylko w przelewających się kolorach fal, razem z jasnym niebieskim `#7d97ff`, którego nie ma nigdzie indziej.
- Cienka linia między częściami to `--line`; obrys przycisku i pusty tor to `--edge`, co najmniej 3:1 na granacie.
- Pasek pod okładką ma dominujący kolor tej okładki, rozjaśniony do kontrastu 3:1 na granacie; szara okładka daje krem.

## Typography

- **Caveat (pismo odręczne)** tylko w kilku dużych miejscach: logo, tytuł czytanego komiksu, tytuł na karcie końca, pole szukania. Wszędzie indziej męczy.
- **Jost** cała reszta.
- Skala: .8125rem napisy, .875rem szczegóły pod tekstem, 1rem tekst, 1.2rem nagłówki paneli i podfolderów, 1.5rem nagłówki folderów i pole szukania, `display` tytuły, do tego tylko logo (2.9rem, w oknie do 50rem wysokości 2.2rem, do 30rem 2rem).
- **Courier Prime**, wersalikami z rozstrzelonymi literami: krótkie napisy, przyciski, liczniki. Bez wersalików: liczba uwag („2 uwagi”) i „Tłumaczę 4/12”.

## Layout

- Na górze listy w jednym rzędzie: okładka czytanego komiksu z tytułem, mała półka pozostałych czytanych, a z prawej trwające tłumaczenie. Wszystko mieści się w wysokości dużej okładki, więc start tłumaczenia nie przesuwa listy, a pierwsze serie widać bez przewijania. Półka pokazuje tylko całe okładki, resztę po przewinięciu, i zwęża się przed tytułem, żeby nie ucinał numeru; od 100rem okładki u góry są większe. Nad małą półką stoi „Czytasz też · 8”. Poniżej 75rem trwające tłumaczenie ma tylko linijkę na dole okna.
- Lista to półka serii: jedna okładka na podfolder, z liczbą zeszytów i postępem („5/21”). Serie z jednego dużego folderu stoją razem pod jego nazwą, pozostałe pod „Osobne serie” (bez takich folderów po prostu „Serie”). Kliknięcie otwiera serię w miejscu półki, zaraz pod paskiem narzędzi; „Wszystkie serie” (albo „Wyniki szukania”, gdy seria była otwarta z nich), Esc i „wstecz” wracają w to samo miejsce. Nagłówek serii mówi, ile z niej przeczytano i z jakiego jest folderu (przygaszony), a powrót stoi nad nim, bez obrysu. Seria ma dużą okładkę, a pod nią tytuł następnego zeszytu i szerokie czerwone „Czytaj dalej: #04”. Gdy lista ma co najmniej 58rem, stoją w kolumnie 13rem obok zeszytów i zostają na ekranie przy przewijaniu; węziej okładka (7rem) i przycisk są nad zeszytami. Gdy zeszyt nazywa się inaczej niż seria, przycisk to samo „Czytaj dalej”, bo tytuł stoi nad nim. Dalej znaczy: zeszyt zaczęty, a bez niego pierwszy nieprzeczytany po ostatnio przeczytanym. Fokus trafia na jego okładkę, gdy widać ją całą, a w zaczętej serii ma ona czerwony napis „Czytasz” albo „Następny”. Parę plików leżących obok podfolderów z seriami to „nazwa folderu: luźne zeszyty”. Biblioteka z jedną serią pokazuje od razu zeszyty.
- „Ostatnio dodane · 3” to rząd małych okładek (7rem, do 24) nad półką serii: pliki z ostatnich 30 dni, których jeszcze nie zaczęto, od najnowszego dnia. Pliki dodane razem z najstarszymi się nie liczą, bo w świeżej bibliotece nowe byłoby wszystko. Przy szukaniu, filtrach i w otwartej serii rzędu nie ma.
- W serii od trzech zeszytów obok nazwy (na telefonie pod nią) są przełączniki „Lista” i „Od najnowszych”, wspólne dla wszystkich serii i zapamiętane. Lista ma okładki 3.5rem, a obok tytuł, postęp, uwagi i „⋯”; w szerokim oknie ma dwie kolumny. „Przetłumacz ponownie” jest tylko na dużych okładkach. Kolejność wyświetlania nie zmienia tego, który zeszyt jest następny.
- Spis serii z boku (18rem) jest domyślnie zamknięty; otwarcie jest zapamiętane. Pokazuje foldery w folderach tak jak na dysku; każdy się zwija, wcięcie rośnie o 0.95rem na poziom, a liczba przy folderze obejmuje wszystko, co jest niżej. Zeszyty leżące obok podfolderów stoją w tym samym folderze jako pierwsze. Foldery nad otwartą serią są rozwinięte, otwarta seria jest kremowa, a liczby, także przy „Wszystkie serie”, to zeszyty pasujące do szukania i filtrów. Kończy się nad dolną krawędzią okna i przewija do otwartej serii. W oknie do 60rem otwiera się nad okładkami i zamyka po wyborze, a zamknięty wraca tam, gdzie była lista. Obok listy zamknięcie też wraca w to samo miejsce, jeśli nikt jej w tym czasie nie przewinął.
- Szukanie i filtry przyklejają się do góry okna (nie w oknie niższym albo węższym niż 30rem). Filtry mają obrys, a to, co coś otwiera, jest bez obrysu i stoi po tej stronie, po której się otwiera: „Spis serii” z lewej, „Foldery” z prawej. Za filtrami jest stałe miejsce na liczbę trafień („130 z 940”), więc pole szukania nie zmienia szerokości przy pisaniu. Są trzy: „Ulubione” (tylko gdy coś jest ulubione), „Zaczęte” (serie zaczęte, a w nich to, co zostało do przeczytania) i „Do przetłumaczenia”. Gdy przez filtr nic nie pasuje do szukania, „Bez filtrów: 19 zeszytów” zostawia wpisany tekst. Fokus na pasku nie przewija listy.
- Szukanie obejmuje całą bibliotekę, także z otwartej serii: najpierw pasujące serie (te, których nazwa zaczyna się od szukanego tekstu, przed innymi), pod nimi zeszyty w jednej siatce, wszystko z nazwą folderu pod tytułem. Liczba znaczy cały numer: „5” to nie „75”. Od pierwszej litery wyniki stoją zaraz pod paskiem, a szukanie zaczęte w serii ma nagłówek „Zeszyty w całej bibliotece”. „/” zaznacza stary tekst, a Esc na wyniku wraca do pola. Filtry działają na półce, w serii i w spisie.
- Lista zajmuje szerokość ekranu (do 160rem). Okładki w siatce `minmax(9rem, 1fr)`, tytuły do pięciu linii; poniżej 30rem dwie kolumny. Na telefonie w pionie, gdy grup jest więcej niż jedna, każda jest jednym rzędem okładek (8.5rem) przesuwanym palcem aż do krawędzi ekranu; ucięta okładka mówi, że jest ich więcej, a „Wszystkie” obok nazwy rozkłada rząd w siatkę. Rząd pamięta swoje miejsce. Szukanie i otwarta seria zostają siatką. W oknie do 50rem wysokości (laptop) góra listy jest niższa, a nazwy na małej półce mają jedną linię, zawsze z numerem, żeby pierwsze serie były z nazwami na pierwszym ekranie; do 30rem (także przy dużym powiększeniu) jest jeszcze niższa.
- Czytnik to strony na cały ekran; pasek leży na ich dole i chowa się bez ruchu myszy. Wraca przy dolnej krawędzi (120 px) albo po wyraźnym ruchu, nie po drgnięciu. Do 1400 px przełącznik wersji ma napisy PL i EN, a „Tylko po angielsku” znika; do 1000 px zostaje też sama strzałka zamiast „Biblioteka”. Do 1200 px pasek może zająć drugi rząd; nic nie wychodzi poza okno. W oknie wyższym niż szerszym domyślna jest jedna strona. Raport otwiera się z boku; w oknie do 1000 px zostaje wtedy jedna strona.
- Przewijanie: wszystkie strony jedna pod drugą w odstępie .5rem, do 60rem szerokości (rozkładówka do dwa razy szersza). Czytana jest strona w górnej ćwiartce okna i to ona jest na suwaku. Za ostatnią stroną kartę końca otwiera dopiero nowy ruch. Bez powiększania. Na telefonie przewija palec, a pasek wtedy znika.
- Panel po panelu (na telefonie domyślny; wzorzec: GlobalComix): każda strona zaczyna się od widoku całości bez przyciemnienia, żeby było widać kompozycję, a potem idą panele; przy cofaniu najpierw ostatni panel. Widok całości wyłącza „Całość na początku” w oknie „Widok”, a „Całość na końcu” (domyślnie wyłączona) pokazuje stronę jeszcze raz po ostatnim panelu; wtedy cofanie na poprzednią stronę zaczyna się od jej całości. Całość jest pomijana, gdy jedyny panel byłby od niej większy najwyżej o 15%. Panel stoi na środku okna, także gdy leży na brzegu strony. Reszta strony jest przyciemniona czernią 60%, z krawędzią rozmytą na 12 px ekranu; to słabiej niż we wzorcu, bo źle wycięty panel może zostawić dymek poza światłem, a jego tekst ma być czytelny. Strony leżą obok siebie w odstępie 12 px przed powiększeniem, sąsiednie pod czernią 85%, a tło jest czarne, bo granat czytnika jest jaśniejszy od przyciemnionej strony. Przejście to jeden ruch: 250 ms w obrębie strony, 350 ms na sąsiednią, od razu przy trzymanym klawiszu i ograniczonym ruchu; stuknięcie w trakcie rusza z miejsca, w którym strona jest. Światło gaśnie, gdy widać całą stronę albo uwagę z raportu. Na komputerze panel zajmuje do 94% okna, a strona jest powiększona najwyżej 2 razy; zwykły kursor, a z lewej (30%) i z prawej (40%) ręka.
- Telefon (ekran dotykowy do 30rem szerokości albo wysokości, wzorzec: Galaxy S24+, 384 × 832 px) pokazuje stronę panel po panelu, w kolejności czytania. Panel wypełnia ekran, ale strona nie jest wtedy większa niż 1600 px wysokości; panel, który w całości dałby stronę niższą niż 850 px, jest pokazywany przy 1000 px w częściach zachodzących na siebie co najmniej w 15%, od lewej do prawej i w dół. Przy 1000 px linia tekstu ma ok. 9 px (na całej stronie 5). Strona bez znalezionych paneli jest jednym dużym panelem. Wielkość ustawiona palcami zostaje. Stuknięcie: lewe 30% wstecz, prawe 40% dalej, środek pasek. Pasek otwiera też stuknięcie w dolne 64 px na całej szerokości; gdy jest schowany, pokazuje to miejsce kremowy uchwyt 3.5rem × 5 px. Czytnik rozpoznaje stuknięcie sam, po palcu, bo Chrome nie wysyła kliknięcia po pierwszym stuknięciu po przesunięciu. Pasek ma suwak i dwa rzędy: tytuł, pełny ekran i wersja, pod nimi reszta; w poziomie jeden. Przyciski mają co najmniej 2.75rem wysokości, schowany pasek nie łapie stuknięć, raport zajmuje cały ekran, a ramka uwagi nie rośnie z powiększeniem. W bibliotece „?” stoi obok nazwy, żeby filtry miały własny rząd.
- Komunikaty układają się jeden nad drugim na dole okna, nad paskiem, więc widać je przy każdym przewinięciu.

## Elevation & Depth

Płasko. Cień mają tylko okładki i napisy PL/EN leżące na nich; reszta, także kartki nad stroną komiksu, oddziela się kolorem tła albo cienką linią. Bez twardych, przesuniętych cieni.

## Shapes

Proste rogi. Okrągłe tylko kropki uwag na suwaku i w siatce stron oraz ✓ przeczytanego komiksu, a zaokrąglone rogi ma tylko ramka wokół dymku z raportu.

## Components

- **Gwiazdka na okładce:** kremowa na granatowym, w prawym górnym rogu ulubionej serii albo zeszytu; przy zeszycie z napisem „Następny” stoi pod nim. Bez żółtego, bo ten znaczy uwagi.
- **Napis PL/EN na okładce:** tylko tam, gdzie coś mówi. Para wersji ma cichy, granatowy „PL EN”. Zeszyt tylko po polsku nie ma nic, bo takich jest większość, a tylko po angielsku ma kremowe „Przetłumacz” (na małej półce u góry kremowe „EN”).
- **Okładka serii:** pierwszy zeszyt z numerem nazwany jak seria, bo dodatki bywają z innej; bez takiego pierwszy z numerem. Prawie kwadratowa pierwsza strona to plansza autorów skanu, więc okładką jest wtedy druga. Pasek pokazuje też zaczęte zeszyty, a w trakcie tłumaczenia stoi pod nim „Tłumaczę 2/24”. Kremowy napis „EN” albo „1 EN” tylko wtedy, gdy coś w serii czeka na tłumaczenie.
- **Menu ⋯** na każdej okładce zeszytu: widoczne pod myszą i przy fokusie. W otwartej serii stoi też za liczbą zeszytów i oznacza ją całą: jako przeczytaną, nieprzeczytaną albo polską. To, co zmienia oznaczenie, da się cofnąć jednym ruchem w komunikacie („Cofnij”, Ctrl+Z); oznaczenie serii jako polskiej albo nieprzeczytanej najpierw pyta. Komunikat nie znika pod myszą ani z fokusem.
- **Liczba uwag:** pod tytułem, nie na okładce, żeby nie zasłaniała rysunku. Zwykle **muted**; **amber** tylko wtedy, gdy czegoś nie dało się odczytać, i wtedy mówi to też słowami.
- **Przełącznik wersji:** dwa przyciski obok siebie; ten na ekranie czerwony, drugi tylko obrysowany.
- **Widok:** jeden przycisk ze słowem na pasku otwiera kremową kartkę nad nim (na telefonie na dole ekranu, na całą szerokość). Na niej kafle z rysunkiem i nazwą układu, wybrany granatowy, i przełączniki „Całość na początku” i „Całość na końcu”. Wybór kafla zamyka kartkę, przełącznik nie. Same rysunki na pasku były brane za coś innego.
- **Zeszyty:** przycisk na pasku otwiera taką samą kartkę jak „Widok”, z jednym przesuwanym rzędem okładek (7rem) całej serii: numer, postęp w granacie, a zeszyt bez numeru ma tytuł. Otwarty zeszyt stoi na środku, ma czerwoną ramkę i napis „Czytasz”. Ten sam rząd jest na dole karty końca, gdy okno ma ponad 40rem wysokości. Komiks sam w folderze nie ma przycisku.
- **„Nowy”:** kremowy napis w miejscu „Czytasz”, na okładce w serii; znika po zaczęciu zeszytu. Gdy zeszyt jest też następny, zostaje tylko „Następny”.
- **Numer zeszytu:** kremowe „#12” na granatowym, w prawym dolnym rogu okładki, bo tytuły w jednej serii bywają pisane różnie. Nad przyciskiem „Przetłumacz”, gdy jest, a obok napisu „PL EN”. Nie ma go na seriach ani na małej półce u góry, a sam rok to nie numer.
- **Ikony** są rysowane (SVG, linia 2 px), nie są znakami z fontu. Ikona karty to `src/inkshift/icon.svg`.
- **Suwak:** segment na stronę. Czerwone do zapisanego miejsca w komiksie (podgląd uwagi z raportu go nie przesuwa), widoczne na ekranie kremowe i wysokie, uwagi jako żółte kropki w osobnym rzędzie, żeby nie zasłaniały położenia. Nieprzeczytane to cienka linia, przeczytane jest grubsze, więc różnią się nie tylko kolorem.
- **Powrót po skoku:** „Wróć na stronę N” nad paskiem, dopóki czytanie nie ruszy z nowego miejsca; także na karcie końca. Skok na ostatnią stronę to tylko zerknięcie: nie zmienia miejsca i nie oznacza komiksu jako przeczytany.
- **Uwaga na stronie:** bursztynowa ramka wokół dymku; przy zamkniętym raporcie ma obok kartkę z rodzajem uwagi i odczytanym tekstem, najwyżej trzy linie.
- **Już po polsku:** gdy pierwsze dymki okażą się polskie, tłumaczenie staje i pyta: „Oznacz jako polski” (czerwony) albo „Przetłumacz mimo to”. To nie błąd, więc nie jest bursztynowe; komunikat czeka na decyzję.
- **Linia tłumaczenia** na dole okna, gdy fal nie widać: tylko stan i „Przerwij”, bez skoku na górę. Lista ma pod sobą miejsce na tę linię.
- **Fale tłumaczenia:** linia na stronę; przetłumaczone płyną w kolorach, bieżąca czerwona, reszta lekko drga. Tylko gdy tłumaczenie trwa. W oknie do 75rem szerokości nie ma na nie miejsca obok okładek, więc zostaje sama linijka na dole i lista się nie przesuwa.
- **Pasek postępu pod okładką:** komiks nietknięty ma tylko cienką linię; licznik stron stoi obok w tym samym rzędzie. Komiks czytany ponownie ma licznik i ✓.
- **Kartki** (pomoc, pytania, menu, komunikaty): kremowe z czerwonym pasem u góry; błąd jest bursztynowy i czeka na zamknięcie. „Gotowe” po tłumaczeniu też czeka na liście, a znika, gdy widać pole z tym samym u góry albo gdy otworzy się zeszyt. Pole u góry nie przesuwa przewiniętej listy, gdy się pojawia i znika. Pomoc ma otwartą część o tym, co jest na ekranie, a drugą zwiniętą.
- **Raport:** granatowy panel z czerwonym pasem u góry i przyklejonym nagłówkiem; wybrana uwaga bursztynowa. Uwagi idą według stron, tak jak kropki na suwaku i klawisze N i P; dymek z kilkoma problemami to jeden wpis. Pod rodzajem uwagi stoją osobno tekst EN (**muted**) i PL (**cream**), do dwóch linii, a w wybranej uwadze w całości i granatowe. Fokus w raporcie idzie za wybraną uwagą.
- **Brak serwera:** jeden bursztynowy komunikat, który znika sam po jego powrocie; strona komiksu pisze wtedy „czeka na serwer”, a nie że jest uszkodzona.

### Ruch

- Przewrócona strona wsuwa się ze swojej strony (160 ms). Nie przy przytrzymanym klawiszu, kolejnym przewróceniu w ciągu 250 ms ani przy powiększeniu. Zmiana PL/EN jest zawsze natychmiastowa.
- Lista i czytnik przenikają się (View Transitions); kliknięcia i klawisze w tym czasie działają.
- Okładka unosi się pod kursorem, to, co się otwiera, pojawia się miękko.
- `prefers-reduced-motion: reduce` wyłącza cały ruch, także fale.

## Do's and Don'ts

- Do: Tab zatrzymuje się raz na półce, a po okładkach, spisie serii i siatce stron chodzą strzałki. To, co ukryte do najechania, jest przezroczyste, nie `hidden`, żeby fokus mógł na nie wrócić.
- Do: stan pokazany tylko wypełnieniem ma też regułę w `forced-colors`.
- Do: kontrast tekstu co najmniej 4,5:1; widoczny fokus klawiatury, a na okładce obrys wewnątrz elementu, bo okładka bywa jasna.
- Do: cele kliknięcia co najmniej 24 px; pytania i komunikaty w wyglądzie strony, nie w oknach przeglądarki.
- Don't: nadtytuł nad nagłówkiem; pismo odręczne w drobnym tekście; animacja, która każe czekać.
