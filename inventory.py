"""Lokale Vorratschargen und geschätzter Einkauf in ganzen Packungen."""

from collections import defaultdict
from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal
import json
from math import ceil
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

try:
    import fcntl
except ImportError:
    import msvcrt
    fcntl = None

DATA = Path(__file__).parent / "data"
with (DATA / "foods.json").open(encoding="utf-8") as file:
    foods = json.load(file)["foods"]
with (DATA / "products.json").open(encoding="utf-8") as file:
    packs = json.load(file)["products"]
PRODUCTS = {food["id"]: {**food, **packs[food["id"]]} for food in foods}
IDS_BY_NAME = {food["name"].casefold(): food["id"] for food in foods}
INVENTORY_FILE = DATA / "inventory.json"


def food_id(ingredient):
    return ingredient.get("food_id") or IDS_BY_NAME.get(ingredient.get("name", "").casefold())


def load():
    with INVENTORY_FILE.open(encoding="utf-8") as file:
        data = json.load(file)
    if "inventory_batches" in data:
        return data["inventory_batches"]

    batches = []
    for key, entry in data.items():
        product = PRODUCTS[key]
        amount = entry["amount"]
        if product.get("grams_per_piece") and entry.get("unit") != "g":
            amount *= product["grams_per_piece"]
        elif product.get("drained_grams") and entry.get("unit") != "g":
            amount *= product["drained_grams"]
        if amount > 0:
            batches.append({
                "batch_id": f"legacy:{key}", "food_id": key, "amount": amount,
                "unit": product["unit"], "opened": entry.get("opened", False),
                "purchase_date": None, "expiry_date": entry.get("expires"),
            })
    return batches


@contextmanager
def locked_stock():
    with INVENTORY_FILE.with_suffix(".lock").open("a+b") as lock:
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)
        else:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        yield


def write_stock(batches):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=INVENTORY_FILE.parent, delete=False) as file:
        json.dump({"inventory_batches": batches}, file, ensure_ascii=False, indent=2)
        file.write("\n")
    Path(file.name).replace(INVENTORY_FILE)


def save_item(key, amount, opened=False, expires=None, purchase=None, batch_id=None):
    """Erstellt oder bearbeitet genau eine Charge."""
    with locked_stock():
        batches = load()
        if batch_id and not any(batch["batch_id"] == batch_id and batch["food_id"] == key for batch in batches):
            return False
        updated = [batch for batch in batches if batch["batch_id"] != batch_id]
        if amount > 0:
            updated.append({
                "batch_id": batch_id or uuid4().hex, "food_id": key,
                "amount": amount, "unit": PRODUCTS[key]["unit"], "opened": opened,
                "purchase_date": purchase.isoformat() if purchase else None,
                "expiry_date": expires.isoformat() if expires else None,
            })
        write_stock(updated)
        return True


def usable_batches(batches, on_date):
    day = on_date.isoformat()
    return sorted(
        (batch for batch in batches if batch["amount"] > 0
         and (not batch["expiry_date"] or batch["expiry_date"] >= day)
         and (not batch["purchase_date"] or batch["purchase_date"] <= day)),
        key=lambda batch: (batch["expiry_date"] or "9999-12-31",
                           batch["purchase_date"] or "", batch["batch_id"]),
    )


def available(batches, on_date):
    totals = {}
    for batch in usable_batches(batches, on_date):
        key = batch["food_id"]
        item = totals.setdefault(key, {"amount": Decimal(0), "expires": batch["expiry_date"]})
        item["amount"] += Decimal(str(batch["amount"]))
    return totals


def ingredient_amount(ingredient, persons):
    key = food_id(ingredient)
    product = PRODUCTS[key]
    conversion = product["recipe_units"][ingredient["unit"]]
    amount = Decimal(str(ingredient["amount"])) * conversion * persons
    step = product.get("rounding_step")
    if step:
        amount = Decimal(ceil(amount / step) * step)
    return key, amount


def requirements(day, persons):
    needed = defaultdict(Decimal)
    for entry in day.values():
        for ingredient in entry["recipe"]["ingredients"]:
            key, amount = ingredient_amount(ingredient, persons)
            needed[key] += amount
    return needed


def consume_batches(needed, batches, on_date):
    """Verbraucht verfügbare Chargen zuerst nach Ablaufdatum und dann nach Kaufdatum."""
    used = defaultdict(Decimal)
    for batch in usable_batches(batches, on_date):
        key = batch["food_id"]
        amount = Decimal(str(batch["amount"]))
        take = min(amount, needed.get(key, 0) - used[key])
        if take > 0:
            used[key] += take
            batch["amount"] = amount - take
            batch["opened"] = True
    return used


def deduct_cooked(entry, persons):
    return deduct_batch({"meal": entry}, persons)


def deduct_batch(entries, persons):
    with locked_stock():
        batches = load()
        today = date.today()
        usable = available(batches, today)
        needed = requirements(entries, persons)
        missing = [PRODUCTS[key]["name"] for key, amount in needed.items()
                   if usable.get(key, {}).get("amount", 0) < amount]
        if missing:
            return missing
        consume_batches(needed, batches, today)
        remaining = [{**batch, "amount": float(batch["amount"])}
                     for batch in batches if batch["amount"] > 0]
        write_stock(remaining)
        return []


def add_packs(rows):
    with locked_stock():
        batches = load()
        today = date.today().isoformat()
        for row in rows:
            key = row["key"]
            product = PRODUCTS[key]
            for _ in range(row["packs"]):
                batches.append({
                    "batch_id": uuid4().hex, "food_id": key,
                    "amount": product["package_size"], "unit": product["unit"],
                    "opened": False, "purchase_date": today, "expiry_date": None,
                })
        write_stock(batches)


def consume_day(needed, batches, purchased, on_date):
    packs = {}
    used = consume_batches(needed, batches, on_date)
    for key, amount in needed.items():
        unmet = amount - used[key]
        pack_size = PRODUCTS[key]["package_size"]
        old_purchases = purchased.get(key, Decimal(0))
        shortfall = max(Decimal(0), unmet - old_purchases)
        packs[key] = ceil(shortfall / pack_size)
        purchased[key] = old_purchases + packs[key] * pack_size - unmet
    return packs, used


def project(plan, stock, persons, start=None):
    """Simuliert die FEFO-Entnahme und den Einkauf ohne gespeicherte Mengen zu ändern."""
    start = start or date.today()
    remaining = [batch.copy() for batch in stock]
    purchased, packs, needed = {}, defaultdict(int), defaultdict(Decimal)
    daily = []
    consumed_stock = defaultdict(Decimal)
    for index, day in enumerate(plan):
        on_date = start + timedelta(days=index)
        day_need = requirements(day, persons)
        for key, amount in day_need.items():
            needed[key] += amount
        day_packs, used = consume_day(day_need, remaining, purchased, on_date)
        for key, count in day_packs.items():
            packs[key] += count
            consumed_stock[key] += used[key]
        usable = available(remaining, on_date)
        daily.append({key: usable.get(key, {}).get("amount", 0) + purchased.get(key, 0)
                      for key in usable.keys() | purchased.keys()
                      if usable.get(key, {}).get("amount", 0) + purchased.get(key, 0) > 0})
    rows = [dict(key=key, required=amount, from_stock=consumed_stock[key], packs=packs[key],
                 cost_cents=packs[key] * PRODUCTS[key]["price_cents"])
            for key, amount in sorted(needed.items())]
    return rows, daily


def estimated_value(amounts):
    return sum(
        float(amount) * PRODUCTS[key]["price_cents"] / PRODUCTS[key]["package_size"]
        for key, amount in amounts.items()
    ) / 100
