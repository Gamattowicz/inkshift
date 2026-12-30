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
- Skala: .8125rem napisy, .875rem szczegóły pod tekstem, 1rem tekst, 1.2rem nagłówki paneli i podfolderów, 1.5rem nagłówki folderów i pole szukania, `display` tytuły, do tego tylko logo (2.9rem).
- **Courier Prime**, wersalikami z rozstrzelonymi literami: krótkie napisy, przyciski, liczniki. Bez wersalików: znaczek uwag („2 uwagi”) i „Tłumaczę 4/12”.

## Layout

- Na górze listy w jednym rzędzie: okładka czytanego komiksu z tytułem, mała półka pozostałych czytanych, a z prawej trwające tłumaczenie. Wszystko mieści się w wysokości dużej okładki, więc start tłumaczenia nie przesuwa listy, a pierwszy folder widać bez przewijania. Poniżej 60rem tłumaczenie ma własny rząd z niższymi falami.
- Szukanie, filtry i skok do folderu przyklejają się do góry okna (nie w oknie niższym niż 30rem). Filtry mają obrys, a to, co coś otwiera, stoi po prawej bez obrysu. Zamknięte pole skoku pokazuje folder, który jest na ekranie.
- Wyniki szukania leżą w jednej siatce, bez nagłówków; nazwa folderu stoi pod tytułem.
- Lista zajmuje szerokość ekranu (do 160rem). Okładki w siatce `minmax(12rem, 1fr)`, tytuły do trzech linii; poniżej 30rem dwie kolumny.
- Czytnik to strony na cały ekran; pasek leży na ich dole i chowa się bez ruchu myszy. Wraca przy dolnej krawędzi (120 px) albo po wyraźnym ruchu, nie po drgnięciu. Do 1000 px napisy na pasku skracają się (PL, EN, strzałka zamiast „Biblioteka”), żeby został jeden rząd. Raport otwiera się z boku; w oknie do 1000 px zostaje wtedy jedna strona.
- Komunikaty układają się jeden nad drugim na dole okna, nad paskiem, więc widać je przy każdym przewinięciu.

## Elevation & Depth

Płasko. Cień mają tylko okładki i znaczki leżące na nich; reszta oddziela się kolorem tła albo cienką linią. Bez twardych, przesuniętych cieni.

## Shapes

Proste rogi. Okrągłe tylko kropki uwag na suwaku i w siatce stron oraz ✓ przeczytanego komiksu, a zaokrąglone rogi ma tylko ramka wokół dymku z raportu.

## Components

- **Napis PL/EN na okładce:** cichy, granatowy, gdy jest polska wersja; kremowy tylko na zeszycie wyłącznie po angielsku, bo to on czeka na tłumaczenie.
- **Menu ⋯** na każdej okładce i przy folderze: widoczne pod myszą i przy fokusie. To, co zmienia oznaczenie, da się cofnąć w komunikacie („Cofnij”); cały folder najpierw pyta.
- **Przełącznik wersji:** dwa przyciski obok siebie; ten na ekranie czerwony, drugi tylko obrysowany.
- **Widok:** trzy przyciski z rysunkiem układu stron; wybrany podkreślony.
- **Ikony** są rysowane (SVG, linia 2 px), nie są znakami z fontu. Ikona karty to `src/inkshift/icon.svg`.
- **Suwak:** segment na stronę. Czerwone do zapisanego miejsca w komiksie (podgląd uwagi z raportu go nie przesuwa), widoczne na ekranie kremowe i wysokie, uwagi jako żółte kropki w osobnym rzędzie, żeby nie zasłaniały położenia. Nieprzeczytane to cienka linia, przeczytane jest grubsze, więc różnią się nie tylko kolorem.
- **Powrót po skoku:** „Wróć na stronę N” nad paskiem, dopóki czytanie nie ruszy z nowego miejsca.
- **Uwaga na stronie:** bursztynowa ramka wokół dymku; przy zamkniętym raporcie ma obok kartkę z opisem.
- **Fale tłumaczenia:** linia na stronę; przetłumaczone płyną w kolorach, bieżąca czerwona, reszta lekko drga. Tylko gdy tłumaczenie trwa.
- **Pasek postępu pod okładką:** komiks nietknięty ma tylko cienką linię; licznik stron stoi obok w tym samym rzędzie.
- **Kartki** (pomoc, pytania, menu, komunikaty): kremowe z czerwonym pasem u góry; błąd jest bursztynowy i czeka na zamknięcie.
- **Raport:** granatowy panel z czerwonym pasem u góry i przyklejonym nagłówkiem; wybrana uwaga bursztynowa.

### Ruch

- Przewrócona strona wsuwa się ze swojej strony (160 ms). Nie przy przytrzymanym klawiszu, kolejnym przewróceniu w ciągu 250 ms ani przy powiększeniu. Zmiana PL/EN jest zawsze natychmiastowa.
- Lista i czytnik przenikają się (View Transitions); kliknięcia i klawisze w tym czasie działają.
- Okładka unosi się pod kursorem, to, co się otwiera, pojawia się miękko.
- `prefers-reduced-motion: reduce` wyłącza cały ruch, także fale.

## Do's and Don'ts

- Do: Tab zatrzymuje się raz na półce, a po okładkach i siatce stron chodzą strzałki. To, co ukryte do najechania, jest przezroczyste, nie `hidden`, żeby fokus mógł na nie wrócić.
- Do: stan pokazany tylko wypełnieniem ma też regułę w `forced-colors`.
- Do: kontrast tekstu co najmniej 4,5:1; widoczny fokus klawiatury, a na okładce obrys wewnątrz elementu, bo okładka bywa jasna.
- Do: cele kliknięcia co najmniej 24 px; pytania i komunikaty w wyglądzie strony, nie w oknach przeglądarki.
- Don't: nadtytuł nad nagłówkiem; pismo odręczne w drobnym tekście; animacja, która każe czekać.
