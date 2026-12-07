"""Prüft Nährwertziele und Einkauf auf derselben Packungsbasis wie die App."""

from itertools import product
from math import ceil

import inventory
import nutrition
import rules


def targets(profile):
    share = nutrition.MEAL_SHARE[profile["meals"][0]] if profile["mode"] == "single" else 1
    calories = profile["cal_target"]
    protein = profile.get("protein_target") or nutrition.macro_targets(calories)["protein"]
    return calories * share, protein * share


def shortfall(calories, protein, profile):
    kcal_target, protein_target = targets(profile)
    kcal_ratio, protein_ratio = calories / kcal_target, protein / protein_target
    return max(0, .95 - kcal_ratio, kcal_ratio - 1.10) + max(0, .95 - protein_ratio)


def evaluate(plan, profile, stats, checkout_cents, spent_cents=0):
    kcal_target, protein_target = targets(profile)
    calories, protein = stats["kcal_avg"], stats["protein_avg"]
    total_cents = checkout_cents + spent_cents
    budget_difference = total_cents - round(profile["budget_total"] * 100)
    complete = bool(plan) and all(set(profile["meals"]) <= day.keys() for day in plan)
    return {
        "valid": complete and budget_difference <= 0 and shortfall(calories, protein, profile) == 0,
        "complete": complete,
        "calories": calories, "protein": protein,
        "kcal_target": kcal_target, "protein_target": protein_target,
        "missing_kcal": ceil(max(0, kcal_target - calories)),
        "missing_protein": ceil(max(0, protein_target - protein)),
        "excess_kcal": ceil(max(0, calories - kcal_target)) if calories > 1.10 * kcal_target else 0,
        "total_cents": total_cents, "budget_difference": budget_difference,
    }


BOOSTERS = [
    {
        "name": "Skyr mit Haferflocken",
        "emoji": "🥣",
        "diet": "vegetarisch",
        "allergens": {"milch", "gluten"},
        "calories": 330,
        "protein": 32,
        "ingredients": [
            {"name": "Skyr", "amount": 250, "unit": "g"},
            {"name": "Haferflocken", "amount": 50, "unit": "g"},
        ],
    },
    {
        "name": "Tofu mit Reis",
        "emoji": "🍚",
        "diet": "vegan",
        "allergens": {"soja"},
        "calories": 350,
        "protein": 22,
        "ingredients": [
            {"name": "Tofu", "amount": 150, "unit": "g"},
            {"name": "Reis", "amount": 50, "unit": "g"},
        ],
    },
    {
        "name": "Hüttenkäse mit Vollkornbrot",
        "emoji": "🍞",
        "diet": "vegetarisch",
        "allergens": {"milch", "gluten"},
        "calories": 330,
        "protein": 29,
        "ingredients": [
            {"name": "Hüttenkäse", "amount": 150, "unit": "g"},
            {"name": "Vollkornbrot", "amount": 2, "unit": "Scheiben"},
        ],
    },
    {
        "name": "Eier mit Vollkornbrot",
        "emoji": "🍳",
        "diet": "vegetarisch",
        "allergens": {"ei", "gluten"},
        "calories": 300,
        "protein": 20,
        "ingredients": [
            {"name": "Eier", "amount": 2, "unit": "St."},
            {"name": "Vollkornbrot", "amount": 2, "unit": "Scheiben"},
        ],
    },
    {
        "name": "Linsen-Ergänzung",
        "emoji": "🍲",
        "diet": "vegan",
        "allergens": set(),
        "calories": 280,
        "protein": 20,
        "ingredients": [
            {"name": "Rote Linsen", "amount": 80, "unit": "g"},
        ],
    },
]



def suggest_additions(check, profile, remaining, stock, start):
    """Schätzt Ergänzungen für Tage mit offenen Mahlzeiten samt Packungskosten."""
    days = [index for index, day in enumerate(remaining) if day]
    if not days or not check["complete"] or check["excess_kcal"]:
        return None
    if (check["calories"] >= .95 * check["kcal_target"]
            and check["protein"] >= .95 * check["protein_target"]):
        return None
    options = [
        recipe for recipe in BOOSTERS
        if recipe["diet"] in rules.DIET_ALLOWS[profile["diet"]]
        and rules.allergens_allowed(recipe, profile)
    ]
    fraction = len(days) / len(remaining)
    eligible = []
    for counts in product(range(3), repeat=len(options)):
        count = sum(counts)
        if not 1 <= count <= 2:
            continue
        selected = [(recipe, number) for recipe, number in zip(options, counts) if number]
        kcal = sum(recipe["calories"] * n for recipe, n in selected)
        protein = sum(recipe["protein"] * n for recipe, n in selected)
        new_kcal = check["calories"] + kcal * fraction
        new_protein = check["protein"] + protein * fraction
        loss = shortfall(new_kcal, new_protein, profile)
        if new_kcal > 1.10 * check["kcal_target"] or loss >= shortfall(check["calories"], check["protein"], profile):
            continue
        trial = [day.copy() for day in remaining]
        for index in days:
            for i, recipe in enumerate(recipe for recipe, n in selected for _ in range(n)):
                trial[index][f"extra_{i}"] = {"recipe": recipe}
        rows, _ = inventory.project(trial, stock, profile["persons"], start)
        cost = sum(row["cost_cents"] for row in rows)
        eligible.append((loss, cost, abs(new_kcal - check["kcal_target"]), selected, new_kcal, new_protein))
    return min(eligible, key=lambda item: item[:3], default=None)
