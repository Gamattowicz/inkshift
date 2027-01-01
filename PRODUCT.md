# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Jeden użytkownik: właściciel kolekcji komiksów zapisanych na dysku (CBZ, CBR, CB7), głównie po angielsku. Zna angielski, ale po polsku czyta swobodniej. Czyta w przeglądarce na laptopie albo monitorze przy biurku, myszą i klawiaturą, często wieczorem w ciemnym pokoju, gdzie ekran jest głównym źródłem światła.

## Product Purpose

inkshift zamienia angielski komiks w polski: odczytuje dymki, tłumaczy je lokalnym modelem i zapisuje obok oryginału nowy plik `<tytuł>-PL.cbz`. Interfejs w przeglądarce to biblioteka (zapisane foldery, okładki, postęp czytania, uwagi z raportu, szukanie, filtry) i czytnik, który przełącza stronę między wersją polską a oryginałem, tłumaczy jeden komiks naraz i pokazuje raport. Sukces: użytkownik wybiera komiks, czyta go po polsku i w każdej chwili może zerknąć na oryginał.

## Positioning

Całość działa lokalnie i end to end: detektor dymków, OCR i tłumaczenie (Ollama na 127.0.0.1) bez wysyłania stron ani tekstu na zewnątrz, a czytnik pokazuje obie wersje tej samej strony jednym klawiszem.

## Operating Context

- Serwer `inkshift gui` z biblioteki standardowej Pythona, jeden plik HTML bez frameworka i bez budowania; port może się zmieniać (edytor go przekierowuje). Z `--wifi` także na telefonie w tej samej sieci, po podaniu kodu; tam nie ma „Folderów”.
- Długie sesje czytania; tłumaczenie zeszytu trwa minuty i biegnie w tle, podczas czytania innych komiksów.
- Kolekcja liczy setki komiksów w kilku folderach z podfolderami.

## Capabilities and Constraints

- Strony komiksu są pokazywane bez zmian i bez utraty jakości; oryginał nigdy nie jest modyfikowany.
- Widoki: dwie strony, jedna strona, szerokość okna, przewijanie wszystkich stron, panel po panelu, a na telefonie panel po panelu, cała strona albo przewijanie; pełny ekran, powiększenie, siatka stron, okładki całej serii do przejścia do innego zeszytu, karta końca zeszytu, ściąga skrótów.
- Biblioteka: rząd ostatnio dodanych, a w serii duże okładki albo zwarta lista, od pierwszego albo od najnowszego zeszytu.
- Interfejs po polsku. Zmiany wymagają POST z `application/json`; CSP `default-src 'self' 'unsafe-inline'`, więc żadnych zasobów z zewnątrz (fonty i ikony muszą być lokalne albo systemowe).
- Poza zakresem: ręczna edycja tłumaczeń, wiele plików naraz, inne języki.

## Brand Commitments

- Nazwa „inkshift”.
- Kierunek wskazany przez użytkownika przy przeprojektowaniu (2026-12-29): wygląd nowoczesny, schludny, ale dynamiczny. Obecny wygląd nie jest wiążący.

## Evidence on Hand

Brak logo, zrzutów marketingowych czy innych zasobów marki. Okładki i strony pochodzą z komiksów użytkownika i nie mogą być wysyłane ani publikowane.

## Product Principles

- Komiks jest najważniejszy: w czytniku interfejs ustępuje stronom.
- Wszystko lokalnie i prywatnie.
- Problemy są widoczne, nigdy przemilczane (raport, nieodczytane dymki, pliki, których nie da się otworzyć).
- Jedna rzecz naraz: jeden komiks do czytania, jedno tłumaczenie w tle.

## Accessibility & Inclusion

Dobre praktyki: kontrast WCAG AA, pełna obsługa klawiaturą z widocznym fokusem, ograniczony ruch przy `prefers-reduced-motion`. Częste czytanie w ciemności.
