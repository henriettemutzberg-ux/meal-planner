"""
Berechnung des persönlichen Kalorienbedarfs und der Nährstoffziele.

Grundlage: Mifflin-St. Jeor-Formel (Standardformel zur Schätzung des
Grundumsatzes). Alle Werte sind SCHAETZWERTE und ersetzen keine
medizinische oder ernährungstherapeutische Beratung.
"""

ACTIVITY_FACTORS = {
    "sitzend (kaum Sport)": 1.2,
    "leicht aktiv (1-2x/Woche)": 1.375,
    "moderat aktiv (3-4x/Woche)": 1.55,
    "sehr aktiv (5+/Woche)": 1.725,
}

# Kalorienverteilung auf die Mahlzeiten (Summe = 1.0)
MEAL_SHARE = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.40}

# Makronährstoffverteilung (angelehnt an DGE-Referenzwerte)
MACRO_SPLIT = {"protein": 0.20, "fat": 0.30, "carbs": 0.50}

# Tagesziele für Mikronährstoffe (Näherung, DGE-Referenzwerte Erwachsene)
MICRO_TARGETS = {"fiber": 30, "iron": 14, "vitc": 95, "calcium": 1000}


def calorie_target(age, height, weight, sex, activity, goal):
    """Schätzt den täglichen Kalorienbedarf (Mifflin-St. Jeor)."""
    if sex == "männlich":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161
    tdee = bmr * ACTIVITY_FACTORS[activity]

    if goal == "abnehmen":
        return round(tdee - 500)          # moderates Defizit
    if goal == "zunehmen":
        return round(tdee + 300)          # moderater Überschuss
    return round(tdee)                    # Gewicht halten


def protein_limits(calorie_target):
    """App-interne Planungsgrenzen für Erwachsene."""
    return {
        "recommended_min": max(30, round(calorie_target * .15 / 4 / 5) * 5),
        "recommended_max": min(250, round(calorie_target * .30 / 4 / 5) * 5),
        "hard_max": min(250, calorie_target // 10),
    }


def macro_targets(cal_target):
    """Zielt in Gramm: Protein/KH zu 4 kcal/g, Fett zu 9 kcal/g."""
    return {
        "protein": round(cal_target * MACRO_SPLIT["protein"] / 4),
        "carbs": round(cal_target * MACRO_SPLIT["carbs"] / 4),
        "fat": round(cal_target * MACRO_SPLIT["fat"] / 9),
    }


def meal_targets(cal_target, active_meals):
    """Verteilt das Tagesziel auf die AKTIVIERTEN Mahlzeiten (normalisiert)."""
    total = sum(MEAL_SHARE[m] for m in active_meals)
    return {m: round(cal_target * MEAL_SHARE[m] / total) for m in active_meals}
