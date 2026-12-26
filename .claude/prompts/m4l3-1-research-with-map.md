/10x-research investigate-end-to-end-data-access Przeanalizuj wydajność i sposób implementacji przepływu danych podczas operacji CRUD na całej ścieżce:
Next.js/React → frontendowa warstwa API → HTTP → FastAPI → SQLModel/PostgreSQL → odpowiedź → odświeżenie UI.
Potraktuj context/map/repo-map.md jako zbiór hipotez i wskazanych hotspotów, które należy zweryfikować w aktualnym kodzie.

Wykorzystaj trzech równoległych sub-agentów:

1. Trace e2e: odtwórz ścieżkę od entry pointu, przez warstwy, do zapisu/odczytu
   i z powrotem. Daj sekwencję kroków z file:line oraz diagram Mermaid.
2. Luki w testach: które metody i gałęzie na tej ścieżce mają pokrycie,
   a które nie.
3. Blast radius: co musi zmienić się razem przy zmianie tego przepływu — szew
   interfejsu, warstwy generowane, model, migracje, testy. Połącz graf statyczny
   z co-change z historii gita.

Skup się wyłącznie na analizie i opisie stanu obecnego repozytorium.

Twój raport musi zawierać dwie jawne i krytyczne sekcje:

1. Feature overview
2. Technical debt

Oddziel dowody (evidence) od interpretacji (inference) i białych plam (unknown).

Zapisz wnioski z badania do context/changes/investigate-end-to-end-data-access/research.md
