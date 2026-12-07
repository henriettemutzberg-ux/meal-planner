"""
KI-Komponente: Content-Based Recommender v0.5

PRIORITÄT: Kalorien- und Proteinziele dominieren (75 % Basisgewicht).
Dazu zwei Nachhaltigkeits-Boni (jeweils gedeckelt, damit sie die
Ziele nie verdrängen):
  - PANTRY_BONUS: Rezepte, die Zutaten aus dem Kühlschrank nutzen
  - LEFTOVER_BONUS: Rezepte, die Zutaten der letzten Tage
    wiederverwenden -> kleinere Einkaufsliste, weniger Verschwendung
"""

from inventory import food_id


WEIGHTS = {
    "kalorien": 0.30,
    "protein": 0.25,
    "dichte": 0.20,
    "kosten": 0.10,
    "zeit": 0.05,
    "tags": 0.10,
}

FEEDBACK_BONUS = 0.15
FEEDBACK_MALUS = 0.20
PANTRY_BONUS = 0.10      # pro Vorrats-Zutat im Rezept
LEFTOVER_BONUS = 0.08    # pro Zutat aus den letzten Tagen
BONUS_CAP = 0.30         # Deckel pro Bonus-Art


def protein_density(recipe):
    return recipe["protein"] / max(recipe["calories"], 1)


def score_recipe(recipe, ctx):
    # 1) Kalorien-Passung
    cal_t = max(ctx["meal_cal_target"], 1)
    cal_fit = max(0.0, 1 - abs(recipe["calories"] - cal_t) / cal_t)

    # 2) Protein-Deckung
    prot_t = ctx["meal_protein_target"]
    prot_fit = min(recipe["protein"] / prot_t, 1.0) if prot_t > 0 else 1.0

    # 3) Proteindichte relativ zum Nutzerziel
    ziel_dichte = ctx["protein_target_day"] / max(ctx["cal_target_day"], 1)
    dichte_fit = (min(protein_density(recipe) / ziel_dichte, 1.0)
                  if ziel_dichte > 0 else 1.0)

    # 4) Kosten (Budget darf voll ausgeschöpft werden)
    bud = ctx["meal_budget"]
    cost_fit = 1.0 if recipe["price"] <= bud else max(0.0, 1 - (recipe["price"] - bud) / bud)

    # 5) Zeit
    tmax = ctx["max_time"]
    time_fit = 1.0 if recipe["time"] <= tmax else max(0.0, 1 - (recipe["time"] - tmax) / tmax)

    # 6) Tags
    prefs = set(ctx["pref_tags"])
    tags = set(recipe["tags"])
    tag_fit = len(prefs & tags) / len(prefs) if prefs else 0.5

    score = (WEIGHTS["kalorien"] * cal_fit
             + WEIGHTS["protein"] * prot_fit
             + WEIGHTS["dichte"] * dichte_fit
             + WEIGHTS["kosten"] * cost_fit
             + WEIGHTS["zeit"] * time_fit
             + WEIGHTS["tags"] * tag_fit)

    # ---- Feedback & Nachhaltigkeit (gedeckelte Boni) ----
    zutaten = {z["name"].lower() for z in recipe["ingredients"]}

    score += FEEDBACK_BONUS * len(zutaten & ctx["liked_ingredients"])
    score -= FEEDBACK_MALUS * len(zutaten & ctx["disliked_ingredients"])

    food_ids = {food_id(z) for z in recipe["ingredients"]}
    pantry_hit = len(food_ids & ctx.get("pantry_ingredients", set()))
    leftover_hit = len(food_ids & ctx.get("leftover_ingredients", set()))
    score += min(PANTRY_BONUS * pantry_hit, BONUS_CAP)
    score += min(PANTRY_BONUS * len(food_ids & ctx.get("expiring_ingredients", set())), BONUS_CAP)
    if recipe["id"] == ctx.get("prep_recipe_id"):
        score += .22
    elif recipe.get("meal_style") == ctx.get("previous_style"):
        score -= .18
    score += min(LEFTOVER_BONUS * leftover_hit, BONUS_CAP)

    score += 0.25 * ctx.get("recipe_feedback", {}).get(recipe["id"], 0)
    return score


def pick_recipe(candidates, ctx, recent_ids, k=5):
    if not candidates:
        return None
    scored = []
    for r in candidates:
        s = score_recipe(r, ctx)
        if r["id"] in recent_ids:
            s -= 0.5
        scored.append((s, r))
    scored.sort(key=lambda x: x[0], reverse=True)

    top = scored[:k]
    weights = [max(s, 0.01) for s, _ in top]
    total = sum(weights)
    import random
    pick = random.random() * total
    acc = 0.0
    for w, (s, r) in zip(weights, top):
        acc += w
        if pick <= acc:
            return r
    return top[0][1]


def pick_random(candidates, recent_ids):
    import random
    fresh = [r for r in candidates if r["id"] not in recent_ids] or candidates
    return random.choice(fresh) if fresh else None
