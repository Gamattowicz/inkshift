---
change_id: web-reader
title: Czytnik w przeglądarce z przełącznikiem PL/EN
status: archived
created: 2026-12-28
updated: 2026-12-28
archived_at: 2026-12-28T16:03:00Z
---

## Notes

S-06 z roadmapy: lokalny czytnik gotowych komiksów z przełączaniem między polską wersją a oryginałem. Tłumaczenie z przeglądarki to osobna zmiana (S-07).

Odstępstwo od planu (faza 1): nagłówek `Host` jest sprawdzany bez portu. Przekierowanie portu z WSL do Windows może zmienić numer (u użytkownika 8765 → 8766), a przed podmianą DNS chroni sama nazwa hosta.

Odstępstwo od planu (faza 2): ostatnia strona i widok są w ciasteczku, nie w `localStorage`. Cursor przy kolejnych uruchomieniach daje inny port (8766, potem 8767), a `localStorage` zależy od portu; ciasteczko nie.

Dodane w fazie 2 na prośbę użytkownika: pełny ekran (przycisk i klawisz F), z paskiem chowanym do dolnej krawędzi oraz tytułem i numerem strony po lewej; zmiana stron kółkiem myszy.
