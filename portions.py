"""Passt einzelne Rezeptzutaten anhand geschätzter Nährwertbeiträge an."""

from math import ceil, floor

import inventory


def personalize_recipe(recipe, calorie_target, protein_target, persons=1, stock=None):
    """Erstellt eine unabhängige Rezeptvariante mit begrenzten Zutatenmengen."""
    ingredients = [item.copy() for item in recipe["ingredients"]]
    kcal, protein, price = recipe["calories"], recipe["protein"], recipe["price"]
    stock = stock or {}

    def deficit(calories, grams):
        return (abs(calories - calorie_target) / max(calorie_target, 1)
                + 1.4 * max(0, protein_target - grams) / max(protein_target, 1))

    for _ in range(60):
        best = None
        current = deficit(kcal, protein)
        for item in ingredients:
            step = item.get("step")
            if not step:
                continue
            for change in (-step, step):
                amount = round(item["amount"] + change, 4)
                if not item["min_amount"] <= amount <= item["max_amount"]:
                    continue
                new_kcal = kcal + change * item["kcal_per_unit"]
                new_protein = protein + change * item["protein_per_unit"]
                if new_kcal <= 0 or new_protein < 0:
                    continue
                improvement = current - deficit(new_kcal, new_protein)
                if improvement <= 1e-8:
                    continue
                key, actual = inventory.ingredient_amount({**item, "amount": amount}, persons)
                rank = improvement + (.002 if change > 0 and stock.get(key, 0) >= actual else 0)
                if best is None or rank > best[0]:
                    best = (rank, item, amount, new_kcal, new_protein, change)
        if best is None:
            break
        _, item, amount, kcal, protein, change = best
        key = inventory.food_id(item)
        product = inventory.PRODUCTS[key]
        price += change * product["recipe_units"][item["unit"]] / product["package_size"] * product["price_cents"] / 100
        item["amount"] = amount
    return {**recipe, "ingredients": ingredients, "calories": kcal,
            "protein": protein, "price": max(0, price)}
