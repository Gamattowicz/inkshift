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
- Skala: .8125rem napisy, .875rem szczegóły pod tekstem, 1rem tekst, 1.2rem nagłówki paneli i podfolderów, 1.5rem nagłówki folderów i pole szukania, `display` tytuły, do tego tylko logo (2.9rem, w niskim oknie 2rem).
- **Courier Prime**, wersalikami z rozstrzelonymi literami: krótkie napisy, przyciski, liczniki. Bez wersalików: liczba uwag („2 uwagi”) i „Tłumaczę 4/12”.

## Layout

- Na górze listy w jednym rzędzie: okładka czytanego komiksu z tytułem, mała półka pozostałych czytanych, a z prawej trwające tłumaczenie. Wszystko mieści się w wysokości dużej okładki, więc start tłumaczenia nie przesuwa listy, a pierwsze serie widać bez przewijania. Półka pokazuje tylko całe okładki, resztę po przewinięciu, i zwęża się przed tytułem, żeby nie ucinał numeru; od 100rem okładki u góry są większe. Poniżej 75rem tłumaczenie ma własny rząd z niższymi falami.
- Lista to półka serii: jedna okładka na podfolder, z liczbą zeszytów i postępem („5/21”). Serie z jednego dużego folderu stoją razem pod jego nazwą, pozostałe pod „Serie”. Kliknięcie otwiera serię w miejscu półki, zaraz pod paskiem narzędzi; „Wszystkie serie” (albo „Wyniki szukania”, gdy seria była otwarta z nich), Esc i „wstecz” wracają w to samo miejsce. Nagłówek serii mówi, ile z niej przeczytano, i ma „Czytaj dalej: #04”; fokus trafia na ten zeszyt. Parę plików leżących obok podfolderów z seriami to „nazwa folderu: luźne zeszyty”. Biblioteka z jedną serią pokazuje od razu zeszyty.
- Spis serii z boku (18rem) jest domyślnie zamknięty; otwarcie jest zapamiętane. Duże foldery się w nim zwijają, otwarta seria jest kremowa, a liczby, także przy „Wszystkie serie”, to zeszyty pasujące do szukania i filtrów. Kończy się nad dolną krawędzią okna i przewija do otwartej serii. W oknie do 60rem otwiera się nad okładkami i zamyka po wyborze, a zamknięty wraca tam, gdzie była lista.
- Szukanie i filtry przyklejają się do góry okna (nie w oknie niższym albo węższym niż 30rem). Filtry mają obrys, a to, co coś otwiera, jest bez obrysu i stoi po tej stronie, po której się otwiera: „Spis serii” z lewej, „Foldery” z prawej. Za filtrami jest stałe miejsce na liczbę trafień („130 z 940”), więc pole szukania nie zmienia szerokości przy pisaniu. „Po polsku” i „Do przetłumaczenia” wykluczają się, więc stykają się w jeden przełącznik.
- Szukanie obejmuje całą bibliotekę, także z otwartej serii: najpierw pasujące serie (te, których nazwa zaczyna się od szukanego tekstu, przed innymi), pod nimi zeszyty w jednej siatce, wszystko z nazwą folderu pod tytułem. Liczba znaczy cały numer: „5” to nie „75”. Filtry działają na półce, w serii i w spisie.
- Lista zajmuje szerokość ekranu (do 160rem). Okładki w siatce `minmax(9rem, 1fr)`, tytuły do trzech linii; poniżej 30rem dwie kolumny. W oknie niższym niż 30rem (także przy dużym powiększeniu) góra listy jest niska, żeby pierwsze serie były na pierwszym ekranie.
- Czytnik to strony na cały ekran; pasek leży na ich dole i chowa się bez ruchu myszy. Wraca przy dolnej krawędzi (120 px) albo po wyraźnym ruchu, nie po drgnięciu. Do 1400 px przełącznik wersji ma napisy PL i EN, a „Tylko po angielsku” znika; do 1000 px zostaje też sama strzałka zamiast „Biblioteka”. Do 1200 px pasek może zająć drugi rząd; nic nie wychodzi poza okno. W oknie wyższym niż szerszym domyślna jest jedna strona. Raport otwiera się z boku; w oknie do 1000 px zostaje wtedy jedna strona.
- Komunikaty układają się jeden nad drugim na dole okna, nad paskiem, więc widać je przy każdym przewinięciu.

## Elevation & Depth

Płasko. Cień mają tylko okładki i napisy PL/EN leżące na nich; reszta, także kartki nad stroną komiksu, oddziela się kolorem tła albo cienką linią. Bez twardych, przesuniętych cieni.

## Shapes

Proste rogi. Okrągłe tylko kropki uwag na suwaku i w siatce stron oraz ✓ przeczytanego komiksu, a zaokrąglone rogi ma tylko ramka wokół dymku z raportu.

## Components

- **Napis PL/EN na okładce:** cichy, granatowy, gdy jest polska wersja; kremowy tylko na zeszycie wyłącznie po angielsku, bo to on czeka na tłumaczenie.
- **Okładka serii:** pierwszy zeszyt z numerem, bo dodatki bywają z innej serii. Pasek pokazuje też zaczęte zeszyty, a w trakcie tłumaczenia stoi pod nim „Tłumaczę 2/24”. Kremowy napis „EN” albo „1 EN” tylko wtedy, gdy coś w serii czeka na tłumaczenie.
- **Menu ⋯** na każdej okładce zeszytu: widoczne pod myszą i przy fokusie. W otwartej serii stoi też za liczbą zeszytów i oznacza ją całą: jako przeczytaną, nieprzeczytaną albo polską. To, co zmienia oznaczenie, da się cofnąć jednym ruchem w komunikacie („Cofnij”, Ctrl+Z); oznaczenie folderu jako polski najpierw pyta. Komunikat nie znika pod myszą ani z fokusem.
- **Liczba uwag:** pod tytułem, nie na okładce, żeby nie zasłaniała rysunku. Zwykle **muted**; **amber** tylko wtedy, gdy czegoś nie dało się odczytać, i wtedy mówi to też słowami.
- **Przełącznik wersji:** dwa przyciski obok siebie; ten na ekranie czerwony, drugi tylko obrysowany.
- **Widok:** trzy przyciski z rysunkiem układu stron; wybrany podkreślony.
- **Ikony** są rysowane (SVG, linia 2 px), nie są znakami z fontu. Ikona karty to `src/inkshift/icon.svg`.
- **Suwak:** segment na stronę. Czerwone do zapisanego miejsca w komiksie (podgląd uwagi z raportu go nie przesuwa), widoczne na ekranie kremowe i wysokie, uwagi jako żółte kropki w osobnym rzędzie, żeby nie zasłaniały położenia. Nieprzeczytane to cienka linia, przeczytane jest grubsze, więc różnią się nie tylko kolorem.
- **Powrót po skoku:** „Wróć na stronę N” nad paskiem, dopóki czytanie nie ruszy z nowego miejsca; także na karcie końca. Skok na ostatnią stronę to tylko zerknięcie: nie zmienia miejsca i nie oznacza komiksu jako przeczytany.
- **Uwaga na stronie:** bursztynowa ramka wokół dymku; przy zamkniętym raporcie ma obok kartkę z rodzajem uwagi i odczytanym tekstem, najwyżej trzy linie.
- **Już po polsku:** gdy pierwsze dymki okażą się polskie, tłumaczenie staje i pyta: „Oznacz jako polski” (czerwony) albo „Przetłumacz mimo to”. To nie błąd, więc nie jest bursztynowe; komunikat czeka na decyzję.
- **Linia tłumaczenia** na dole okna, gdy fal nie widać: tylko stan i „Przerwij”, bez skoku na górę. Lista ma pod sobą miejsce na tę linię.
- **Fale tłumaczenia:** linia na stronę; przetłumaczone płyną w kolorach, bieżąca czerwona, reszta lekko drga. Tylko gdy tłumaczenie trwa.
- **Pasek postępu pod okładką:** komiks nietknięty ma tylko cienką linię; licznik stron stoi obok w tym samym rzędzie. Komiks czytany ponownie ma licznik i ✓.
- **Kartki** (pomoc, pytania, menu, komunikaty): kremowe z czerwonym pasem u góry; błąd jest bursztynowy i czeka na zamknięcie.
- **Raport:** granatowy panel z czerwonym pasem u góry i przyklejonym nagłówkiem; wybrana uwaga bursztynowa. Uwagi idą według stron, tak jak kropki na suwaku i klawisze N i P; dymek z kilkoma problemami to jeden wpis. Pod rodzajem uwagi stoją osobno tekst EN (**muted**) i PL (**cream**), do dwóch linii, a w wybranej uwadze w całości.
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
