"""
Plan-Logik v0.5 – Ziele zuerst, Nachhaltigkeit danach.

Neu:
- Kühlschrank/Vorrat (pantry) fließt in Score & Einkaufsliste ein
- Leftover-Tracking: Zutaten der letzten 2 Tage geben Bonus ->
  gekaufte Zutaten werden wiederverwendet
- Einkaufsliste nach Kategorien gruppiert
"""
import random
from datetime import date, timedelta
from decimal import Decimal
from collections import defaultdict

import inventory
import nutrition
import plan_checks
from portions import personalize_recipe
import recommender
import rules

TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
TAGE_LANG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag",
             "Freitag", "Samstag", "Sonntag"]


# Kategorien für die Einkaufsliste
KATEGORIEN = {
    "Obst & Gemüse": ["apfel", "banane", "avocado", "zwiebel", "knoblauch",
                      "tomate", "gurke", "paprika", "zucchini", "karotte",
                      "brokkoli", "spinat", "tk-gemüse", "tk-beeren", "salat",
                      "zitrone", "schnittlauch", "petersilie", "basilikum"],
    "Kühlregal": ["eier", "milch", "butter", "naturjoghurt", "skyr",
                  "hüttenkäse", "quark", "feta", "mozzarella",
                  "geriebener käse", "lachsfilet"],
    "Konserven & Trockenware": ["passierte tomaten", "kidneybohnen (dose)",
                                "kichererbsen (dose)", "mais (dose)",
                                "rote linsen", "berglinsen", "thunfisch (dose)",
                                "tofu", "walnüsse", "mandeln", "hummus"],
    "Grundzutaten": ["haferflocken", "reis", "nudeln", "mehl", "couscous",
                     "kartoffeln", "vollkornbrot", "wraps", "chiasamen",
                     "erdnussbutter", "olivenöl", "sojasauce", "currypulver",
                     "currypaste", "kreuzkümmel", "zimt", "haferdrink",
                     "kokosmilch", "gemüsebrühe", "honig", "apfelmus",
                     "ahornsirup", "rosinen", "kurkuma", "paprikapulver"],
}


def categorize(zutat_name):
    name = zutat_name.lower()
    for kat, namen in KATEGORIEN.items():
        if name in namen:
            return kat
    return "Sonstiges"


def get_all_ingredients(recipes):
    """Alle Zutaten-Namen der Datenbank (für die Vorrats-Auswahl)."""
    namen = set()
    for r in recipes:
        for z in r["ingredients"]:
            namen.add(z["name"])
    return sorted(namen)


def protein_target_of(profile):
    if profile.get("protein_target"):
        return profile["protein_target"]
    return nutrition.macro_targets(profile["cal_target"])["protein"]


def make_ctx(profile, meal, leftover_ingredients=None):
    cal_t = profile["cal_target"]
    meal_cal = nutrition.meal_targets(cal_t, profile["meals"])
    anteil = nutrition.MEAL_SHARE[meal] / sum(
        nutrition.MEAL_SHARE[m] for m in profile["meals"])
    budget_day = profile["budget_total"] / profile["days"]

    if profile.get("mode") == "single":
        anteil = nutrition.MEAL_SHARE[meal]
        meal_cal_target = cal_t * nutrition.MEAL_SHARE[meal]
    else:
        meal_cal_target = meal_cal[meal]

    return {
        "meal_cal_target": meal_cal_target,
        "meal_protein_target": protein_target_of(profile) * anteil,
        "meal_budget": budget_day * anteil / profile["persons"],
        "max_time": profile["max_time"],
        "pref_tags": profile.get("pref_tags", []),
        "liked_ingredients": profile.get("liked_ingredients", set()),
        "disliked_ingredients": profile.get("disliked_ingredients", set()),
        "protein_target_day": protein_target_of(profile),
        "cal_target_day": cal_t,
        "recipe_feedback": profile.get("recipe_feedback", {}),
        "pantry_ingredients": {p.lower() for p in profile.get("pantry", [])},
        "leftover_ingredients": leftover_ingredients or set(),
    }


def adapted_recipe(recipe, context, persons, stock):
    return personalize_recipe(recipe, context["meal_cal_target"],
                              context["meal_protein_target"], persons, stock)


def nearby_recipe_ids(plan, index, excluded_meal=None):
    """IDs in jedem Sieben-Tage-Fenster, das den bearbeiteten Tag enthält."""
    return {
        entry["recipe"]["id"]
        for day_index in range(max(0, index - 6), min(len(plan), index + 7))
        for meal, entry in plan[day_index].items()
        if (day_index, meal) != (index, excluded_meal)
    }


# ----------------------------------------------------- Plan bauen
def build_plan(recipes, profile, use_ai=True, prioritize_packs=False):
    plan, fehler = [], []
    batches = [batch.copy() for batch in profile.get("inventory", [])]
    purchases = {}
    start = date.fromisoformat(profile["start_date"]) if "start_date" in profile else date.today()
    history = []          # Zutaten-Sets der vergangenen Tage (Leftover-Logik)

    for d in range(profile["days"]):
        # Zutaten der letzten 2 Tage -> Reste-Verwertung
        leftover = set().union(*history[-2:]) if history else set()

        on_date = start + timedelta(days=d)
        usable = inventory.available(batches, on_date)
        stock = {key: item["amount"] for key, item in usable.items()}

        day = {}
        for meal in profile["meals"]:
            eligible = rules.filter_recipes(recipes, profile, meal)
            previous = plan[-1].get(meal) if d else None
            previous_id = None
            previous_style = previous["recipe"]["meal_style"] if previous else None
            if previous and d % 2 == 1 and profile.get("meal_prep"):
                base = previous["recipe"]
                if (base["meal_prep_suitable"] and base["storage_days"] >= 1
                        and 2 * profile["persons"] <= base["max_prep_portions"]):
                    previous_id = base["id"]
            blocked = nearby_recipe_ids(plan, d) | {entry["recipe"]["id"] for entry in day.values()}
            kandidaten = [r for r in eligible if r["id"] not in blocked or r["id"] == previous_id]
            if not kandidaten:
                reason = "keine passenden Rezepte"
                if eligible:
                    reason = "keine weiteren Rezepte ohne Wiederholung"
                elif profile.get("allergies") and any(
                    rules.matches_meal(recipe, profile, meal) and rules.allergen_details(recipe)[2]
                    for recipe in recipes
                ):
                    reason = "keine verifizierte Auswahl unter diesen Vorgaben; bei Zutaten fehlen Allergenangaben"
                fehler.append(f"{TAGE_LANG[on_date.weekday()]}, {on_date:%d.%m.} · {meal} · {reason}")
                continue
            ctx = make_ctx(profile, meal, leftover_ingredients=leftover)
            ctx["pantry_ingredients"] = {key for key, amount in stock.items() if amount > 0}
            ctx["expiring_ingredients"] = {
                key for key in ctx["pantry_ingredients"]
                if usable[key]["expires"] and usable[key]["expires"] <= (on_date + timedelta(days=2)).isoformat()
            }
            ctx["leftover_ingredients"] |= {key for key, amount in purchases.items() if amount > 0}
            ctx["previous_style"] = previous_style
            ctx["prep_recipe_id"] = previous_id
            usable_amounts = {key: stock.get(key, 0) + purchases.get(key, 0)
                              for key in stock.keys() | purchases.keys()}
            if prioritize_packs:
                def purchase_score(recipe):
                    variant = adapted_recipe(recipe, ctx, profile["persons"], usable_amounts)
                    provisional = {**day, meal: {"recipe": variant}}
                    packs, _ = inventory.consume_day(
                        inventory.requirements(provisional, profile["persons"]),
                        [batch.copy() for batch in batches], purchases.copy(), on_date
                    )
                    cost = sum(count * inventory.PRODUCTS[key]["price_cents"]
                               for key, count in packs.items())
                    quality = recommender.score_recipe(recipe, ctx) if use_ai else 0
                    return cost - 100 * quality

                r = min(kandidaten, key=purchase_score)
            elif use_ai:
                r = recommender.pick_recipe(kandidaten, ctx, ())
            else:
                r = recommender.pick_random(kandidaten, ())
            day[meal] = {"recipe": adapted_recipe(r, ctx, profile["persons"], usable_amounts)}
            if r["id"] == previous_id:
                day[meal]["meal_prep_from"] = d - 1

        plan.append(day)
        inventory.consume_day(inventory.requirements(day, profile["persons"]), batches, purchases, on_date)

        # Zutaten dieses Tages für die Leftover-Logik merken
        history.append({inventory.food_id(z)
                        for e in day.values()
                        for z in e["recipe"]["ingredients"]})
    return plan, fehler


def search_plan(recipes, profile, use_ai=True):
    """Sucht mehrere Kandidaten und bewertet deren ganze Packungen."""
    stock = profile["inventory"]
    start = date.fromisoformat(profile["start_date"])
    budget = round(profile["budget_total"] * 100)

    def evaluate(plan, errors):
        rows, _ = inventory.project(plan, stock, profile["persons"], start)
        cost = sum(row["cost_cents"] for row in rows)
        stats = week_stats(plan)
        deficit = plan_checks.shortfall(stats["kcal_avg"], stats["protein_avg"], profile)
        return plan, errors, cost, deficit

    candidates = []
    for attempt in range(25 if use_ai else 1):
        # Die Vergleichsvariante behält ihre zufällige Rezeptwahl bei.
        plan, errors = build_plan(recipes, profile, use_ai, prioritize_packs=attempt == 1)
        result = evaluate(plan, errors)
        if not errors and result[2] <= budget and result[3] == 0:
            return result
        candidates.append(result)

    return min(candidates, key=lambda item: (
        len(item[1]), item[3] > 0, item[2] if item[3] == 0 else item[3], item[2]
    ))


def replace_meal(recipes, profile, plan, day_idx, meal, use_ai=True):
    aktuell = plan[day_idx].get(meal)
    blocked = nearby_recipe_ids(plan, day_idx, meal)
    if aktuell:
        blocked.add(aktuell["recipe"]["id"])
    kandidaten = [r for r in rules.filter_recipes(recipes, profile, meal)
                  if r["id"] not in blocked]
    if not kandidaten:
        return None
    ctx = make_ctx(profile, meal)
    previous = plan[day_idx - 1].get(meal) if day_idx else None
    ctx["previous_style"] = previous["recipe"]["meal_style"] if previous else None
    if use_ai:
        neu = recommender.pick_recipe(
            kandidaten, ctx, [aktuell["recipe"]["id"]] if aktuell else [])
    else:
        neu = random.choice(kandidaten)
    start = date.fromisoformat(profile["start_date"])
    stock = {key: item["amount"] for key, item in
             inventory.available(inventory.load(), start + timedelta(days=day_idx)).items()}
    variant = adapted_recipe(neu, ctx, profile["persons"], stock)
    plan[day_idx][meal] = {"recipe": variant}
    if day_idx + 1 < len(plan):
        following = plan[day_idx + 1].get(meal, {})
        if following.get("meal_prep_from") == day_idx:
            del following["meal_prep_from"]
    return variant


# ----------------------------------------------------- Statistiken
def day_stats(day, persons=1):
    recipes = [entry["recipe"] for entry in day.values()]
    return (round(sum(recipe["calories"] for recipe in recipes)),
            round(sum(recipe["protein"] for recipe in recipes)),
            sum(recipe["price"] for recipe in recipes) * persons)


def week_stats(plan, persons=1):
    kcals, prots, costs = [], [], []
    for day in plan:
        k, p, c = day_stats(day, persons)
        kcals.append(k); prots.append(p); costs.append(c)
    n = max(len(costs), 1)
    return {"kcal_days": kcals,
            "kcal_avg": sum(kcals) / n,
            "protein_avg": sum(prots) / n,
            "cost_total": sum(costs),
            "cost_avg": sum(costs) / n}


def build_shopping_list(plan, pantry=None, persons=1):
    """Zutaten aggregieren (mit Faktor & Personen), Vorrat abziehen."""
    pantry = {p.lower() for p in (pantry or [])}
    agg = defaultdict(float)
    for day in plan:
        for e in day.values():
            for z in e["recipe"]["ingredients"]:
                key, amount = inventory.ingredient_amount(z, persons)
                agg[key, inventory.PRODUCTS[key]["unit"]] += float(amount)
    return [{"name": name.title(), "amount": amount, "unit": unit}
            for (name, unit), amount in sorted(agg.items()) if name not in pantry]
