"""Regelbasierte Filter für Ernährungsweise, Allergenstatus und Kochzeit."""

import inventory

DIET_ALLOWS = {
    "vegan": {"vegan"},
    "vegetarisch": {"vegan", "vegetarisch"},
    "pescetarisch": {"vegan", "vegetarisch", "pescetarisch"},
    "omnivor": {"vegan", "vegetarisch", "pescetarisch", "omnivor"},
}


def allergen_details(recipe):
    contains = set(recipe.get("allergens", ()))
    traces = set()
    unknown = set()
    for ingredient in recipe["ingredients"]:
        product = inventory.PRODUCTS.get(inventory.food_id(ingredient))
        if not product or not product["allergen_status_verified"]:
            unknown.add(ingredient["name"])
        if product:
            contains.update(product["allergens_contains"])
            traces.update(product["allergens_may_contain"])
    return contains, traces - contains, unknown


def recipe_allergens(recipe):
    return allergen_details(recipe)[0]


def allergens_allowed(recipe, profile):
    excluded = set(profile.get("allergies", ()))
    if not excluded:
        return True
    contains, traces, unknown = allergen_details(recipe)
    blocked = contains | traces if profile.get("exclude_traces", True) else contains
    return not unknown and not excluded.intersection(blocked)


def matches_meal(recipe, profile, meal_type):
    if (recipe["meal"] != meal_type
            or recipe["diet"] not in DIET_ALLOWS[profile["diet"]]
            or recipe["time"] > profile["max_time"]):
        return False

    for ingredient in recipe["ingredients"]:
        product = inventory.PRODUCTS.get(inventory.food_id(ingredient))
        if product and product.get("diet") and not DIET_ALLOWS[profile["diet"]].intersection(product["diet"]):
            return False
    return True


def filter_recipes(recipes, profile, meal_type):
    return [recipe for recipe in recipes
            if matches_meal(recipe, profile, meal_type) and allergens_allowed(recipe, profile)]
