# 🥗 Healthy Meal Planner (Prototyp)

KI-gestützter Essensplaner für Studierende: individuelle Wochenpläne
mit Rezepten und Einkaufsliste – unter Berücksichtigung von Budget,
Ernährungsweise, Allergien und Nährstoffzielen.

## Start
    pip install -r requirements.txt
    streamlit run app.py

## Architektur
- `rules.py` – regelbasierte Filter (Allergien, Ernährungsweise, Zeit) → KEINE KI
- `recommender.py` – KI: Content-Based Recommender (gewichteter Score)
- `nutrition.py` – Kalorienbedarf (Mifflin-St. Jeor), Makro-/Mikroziele
- `planner.py` – Wochenplan, Statistiken, Einkaufsliste
- `app.py` – Streamlit-UI

## KI-Begründung (für die Doku)
Empfehlungssystem (laut Vorgabe zulässige KI-Komponente). Sicherheitskritische
Prüfungen (Allergene) laufen deterministisch über Regeln – bewusstes
Hybrid-Design. Der Toggle „KI an/aus“ ermöglicht den vorgesehenen
Vergleich mit/ohne KI für die Evaluation.

## Rezepte ergänzen
Neue Rezepte in `data/recipes.json` eintragen (Schema siehe bestehende Einträge).
Alle Preise/Nährwerte sind Schätzwerte.
