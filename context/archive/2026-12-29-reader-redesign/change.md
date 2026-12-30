---
change_id: reader-redesign
title: Nowy wygląd listy i czytnika: katalog w barwach wkładki
status: archived
created: 2026-12-29
updated: 2026-12-30
archived_at: 2026-12-30T11:39:19Z
---

## Notes

Kierunek wybrany przez użytkownika 2026-12-29 (szkice w `mockups/`; okładki i strony są sztuczne, a szkice pokazują wygląd i nie są kodem do przeniesienia):

- Układ i typografia „katalogu” (wielkie nagłówki, dużo oddechu, fale tłumaczenia, gdzie jedna linia to jedna strona) w palecie wkładki do kasety: granat `#171A24`, krem `#F4F1E8`, czerwień `#D7263D`, niebieski tusz `#1D3FA8`; serie mają własny kolor paska. Bez metafory kaset.
- Pismo odręczne (Caveat) tylko w logo, dużym tytule czytanego lub następnego komiksu i polu szukania. Tytuły na półce, foldery, pasek i raport drukowane (Jost); krótkie napisy „maszynowe” (Courier Prime).
- Bez numerów katalogowych „INK 002”.
- Na górze listy czytany komiks z „Czytaj dalej”, obok fale tłumaczenia; pod okładką pasek serii wypełniony postępem; znaczki PL (czerwony) i EN (kremowy) na dole okładki.
- Czytnik: układ i przyciski jak dotąd, suwak z osobnym segmentem na stronę (przeczytane czerwone, strony z uwagami wyższe i żółte), przełącznik „Po polsku │ Oryginał” czerwono-kremowy, raport jako kremowa kartka.
- Fonty muszą być dołączone do aplikacji (CSP nie pozwala na zasoby z sieci) i mieć pełne polskie znaki.

Fakty o produkcie: `PRODUCT.md`.

Po przeglądzie fazy 2 na prawdziwej kolekcji (2026-12-30), zamiast tego, co mówi plan:

- Pasek pod okładką ma dominujący kolor tej okładki, nie kolor z pierwszego zeszytu folderu.
- Fale płyną cały czas i mają przykuwać wzrok (wyłącza je `prefers-reduced-motion`), nie przerysowują się tylko po zmianie strony.
- Tytuł czytanego komiksu jest mniejszy, a lista zajmuje szerokość ekranu (do 160rem), z większymi okładkami i tytułami do trzech linii.

Po przeglądzie wdrożenia (2026-12-30, `reviews/impl-review.md`), zamiast tego, co mówi plan:

- Na suwaku uwagi to żółte kropki w osobnym rzędzie, a wyższe i kremowe są strony widoczne na ekranie.
