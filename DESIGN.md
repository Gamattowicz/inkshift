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
    fontSize: "0.75rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.1em"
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

- **navy** tło, **deep** pasek czytnika, **raised** miejsce na obraz i panel na granacie.
- **cream** tekst na granacie oraz kartki: raport, ściąga, podpowiedzi, komunikaty.
- **red** wypełnienia (przycisk główny, wybrana wersja, przeczytana część suwaka). Jako tekst albo linia na granacie tylko **red-text**, bo `red` ma za mały kontrast.
- **blue** tusz na kremie. **muted** tekst drugorzędny. **amber** uwagi i ostrzeżenia; poza nimi tylko w przelewających się kolorach fal, razem z jasnym niebieskim `#7d97ff`, którego nie ma nigdzie indziej.
- Pasek pod okładką ma dominujący kolor tej okładki, rozjaśniony do kontrastu 3:1 na granacie; szara okładka daje krem.

## Typography

- **Caveat (pismo odręczne)** tylko w kilku dużych miejscach: logo, tytuł czytanego komiksu, tytuł na karcie końca, pole szukania. Wszędzie indziej męczy.
- **Jost** cała reszta.
- **Courier Prime**, wersalikami z rozstrzelonymi literami: krótkie napisy, przyciski, liczniki. Bez wersalików: znaczek uwag („2 uwagi”) i „Tłumaczę 4/12”.

## Layout

- Lista zajmuje szerokość ekranu (do 160rem). Okładki w siatce `minmax(12rem, 1fr)`, tytuły do trzech linii; poniżej 30rem dwie kolumny.
- Czytnik to strony na cały ekran; pasek leży na ich dole i chowa się bez ruchu myszy. Raport otwiera się z boku.

## Elevation & Depth

Płasko. Cień mają tylko okładki i znaczki leżące na nich; reszta oddziela się kolorem tła albo cienką linią. Bez twardych, przesuniętych cieni.

## Shapes

Proste rogi. Okrągłe tylko kropki uwag na suwaku i ✓ przeczytanego komiksu, a zaokrąglone rogi ma tylko ramka wokół dymku z raportu.

## Components

- **Przełącznik wersji:** dwa przyciski obok siebie; ten na ekranie czerwony, drugi jak pusty papier.
- **Suwak:** segment na stronę. Przeczytane czerwone, widoczne na ekranie kremowe i wysokie, uwagi jako żółte kropki w osobnym rzędzie, żeby nie zasłaniały położenia.
- **Fale tłumaczenia:** linia na stronę; przetłumaczone płyną w kolorach, bieżąca czerwona, reszta lekko drga. Tylko gdy tłumaczenie trwa.
- **Kartki** (raport, ściąga, komunikaty): kremowe z czerwonym pasem u góry.

### Ruch

- Przewrócona strona wsuwa się ze swojej strony (160 ms). Nie przy przytrzymanym klawiszu, kolejnym przewróceniu w ciągu 250 ms ani przy powiększeniu. Zmiana PL/EN jest zawsze natychmiastowa.
- Lista i czytnik przenikają się (View Transitions); kliknięcia i klawisze w tym czasie działają.
- Okładka unosi się pod kursorem, to, co się otwiera, pojawia się miękko.
- `prefers-reduced-motion: reduce` wyłącza cały ruch, także fale.

## Do's and Don'ts

- Do: kontrast tekstu co najmniej 4,5:1; widoczny fokus klawiatury, a na okładce obrys wewnątrz elementu, bo okładka bywa jasna.
- Don't: nadtytuł nad nagłówkiem; pismo odręczne w drobnym tekście; animacja, która każe czekać.
