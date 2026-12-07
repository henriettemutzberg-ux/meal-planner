"""
Healthy Meal Planner – App-Version 0.4
Kalorien- und Proteinziele haben oberste Priorität:
- KI-Score gewichtet Kalorien/Protein/Proteindichte mit 75 %
- geeignete Zutaten werden einzeln angepasst
- Tagesbilanz zeigt ehrlich "erreicht / Ziel" in Prozent

Start:  python -m streamlit run app.py   (streamlit >= 1.67)
"""
import json
import streamlit as st
from datetime import date, timedelta
from pathlib import Path

import inventory
import nutrition
import planner
import plan_checks
import rules

# ---------------------------------------------------------------- Setup
st.set_page_config(page_title="Meal Planner", page_icon="🥗", layout="centered")

DATA = json.loads((Path(__file__).parent / "data" / "recipes.json").read_text(encoding="utf-8"))
RECIPES = DATA["rezepte"]

ALLERGEN_LABEL = {"gluten": "Gluten", "milch": "Milch", "ei": "Ei", "nuesse": "Nüsse",
                  "erdnuss": "Erdnuss", "soja": "Soja", "fisch": "Fisch", "sesam": "Sesam", "senf": "Senf", "sulfite": "Sulfite"}
MEAL_LABEL = {"breakfast": "Frühstück", "lunch": "Mittagessen", "dinner": "Abendessen"}
DIET_OPTIONS = [("omnivor", "🍽️", "Alles essen"), ("pescetarisch", "🐟", "Pescetarisch"),
                ("vegetarisch", "🧀", "Vegetarisch"), ("vegan", "🌱", "Vegan")]

# ---------------------------------------------------------------- CSS
st.markdown("""
<style>
:root{--bg:#101614;--card:#18211D;--primary:#1C6B48;--primary2:#267956;
      --text:#F3F8F4;--muted:#AAB8AF;--line:#2B3A32;--soft:#233A30;}
#MainMenu,footer{visibility:hidden!important}
header[data-testid="stHeader"]{background:transparent!important;height:8px}
.block-container{max-width:860px!important;margin:0 auto!important;
  padding:0 1.2rem 7.5rem 1.2rem!important}
.appbar{position:sticky;top:0;z-index:99;margin:0 -1.2rem 1rem -1.2rem;
  padding:.85rem 1.15rem;display:flex;align-items:center;gap:.65rem;
  background:linear-gradient(135deg,var(--primary),var(--primary2));color:#fff;
  border-radius:0 0 22px 22px;box-shadow:0 4px 14px rgba(23,107,69,.28)}
.appbar .logo{font-size:1.55rem}
.appbar h1{font-size:1.08rem;margin:0;color:#fff;font-weight:700}
.appbar p{margin:0;font-size:.72rem;opacity:.85}
.hero{background:var(--card);border:1px solid var(--line);border-radius:24px;
  padding:1.7rem 1.3rem;text-align:center;margin-bottom:.9rem}
.hero .big{font-size:3.6rem}
.hero h2{margin:.4rem 0 .25rem;font-size:1.45rem;color:var(--text)}
.hero p{color:var(--muted);margin:0 0 1.1rem;font-size:.9rem}
.stat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.55rem}
.feat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.55rem}
.feat{background:var(--card);border:1px solid var(--line);border-radius:18px;
  padding:.85rem .4rem;text-align:center}
.feat .ic{font-size:1.5rem}
.feat b{display:block;font-size:.82rem;color:var(--text);margin-top:.2rem}
.feat span{font-size:.7rem;color:var(--muted)}
.meal{background:var(--card);border:1px solid var(--line);border-radius:18px;
  padding:.8rem .9rem;display:flex;gap:.75rem;align-items:center;margin-bottom:.55rem}
.meal .em{font-size:1.9rem}
.meal .nm{font-weight:700;color:var(--text);font-size:.93rem}
.meal .mt{font-size:.72rem;color:var(--muted)}
.meal .tag{font-size:.63rem;color:var(--primary);background:var(--soft);
  border-radius:999px;padding:.08rem .5rem;margin-left:.3rem}
.meal .tag.portion{color:#B76E00;background:#FFF4E5}
.meal.missing{background:#FBF3F2;border-color:#F2D7D3}
.meal-big{background:var(--card);border:1px solid var(--line);border-radius:22px;
  padding:1.4rem;text-align:center;margin-bottom:.8rem}
.meal-big .em{font-size:4rem}
.meal-big .nm{font-size:1.25rem;font-weight:800;color:var(--text);margin:.4rem 0 .2rem}
.meal-big .mt{font-size:.85rem;color:var(--muted)}
.stat{background:var(--card);border:1px solid var(--line);border-radius:16px;
  padding:.6rem .3rem;text-align:center}
.stat b{display:block;font-size:1rem;color:var(--text)}
.stat span{font-size:.65rem;color:var(--muted)}
.sect{font-size:.78rem;font-weight:700;color:var(--muted);
  text-transform:uppercase;letter-spacing:.04em;margin:1.1rem 0 .45rem .15rem}
.prog{background:var(--line);border-radius:999px;height:7px;margin:.2rem 0 1.1rem}
.prog>div{background:linear-gradient(90deg,var(--primary),var(--primary2));
  height:7px;border-radius:999px}
.stButton>button{border-radius:14px!important;font-weight:600!important;min-height:42px}
[data-testid="stBottom"]{background:#fff;border-top:1px solid var(--line);
  box-shadow:0 -6px 18px rgba(23,33,27,.07);padding:.3rem .5rem .6rem}
[data-testid="stBottom"] .stButton>button{width:100%!important;border:none!important;
  background:transparent!important;color:var(--muted)!important;font-size:.74rem!important}
[data-testid="stBottom"] button[kind="primary"]{color:var(--primary)!important;
  background:var(--soft)!important}
[data-testid="stBottom"] [data-testid="stHorizontalBlock"]{max-width:860px;margin:0 auto}
[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#101614!important}
[data-testid="stHeader"] [data-testid="stToolbar"]{display:none!important}
[data-testid="stBottom"],[data-testid="stBottomBlockContainer"]{
  background:#18211D!important;border-color:#2B3A32!important;box-shadow:none!important}
[data-testid="stBottom"] [data-testid="stHorizontalBlock"]{
  display:grid!important;grid-template-columns:repeat(5,minmax(0,1fr));gap:.15rem!important}
[data-testid="stBottom"] [data-testid="stColumn"]{width:auto!important;min-width:0!important}
[data-testid="stBottom"] .stButton>button{
  padding:.2rem .1rem!important;font-size:clamp(.65rem,2.4vw,.9rem)!important}
[data-testid="stBottom"] .stButton>button p{font-size:inherit!important;white-space:nowrap}
.meal.missing{background:#392620;border-color:#684838}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- State
DEFAULTS = {
    "screen": "home", "wizard_step": 0,
    "w_mode": "week", "w_single_meal": "dinner",
    "w_persons": 1, "w_days": 7, "w_b": True, "w_l": True, "w_d": True,
    "w_diet": "omnivor", "w_allergies": [], "w_exclude_traces": True,
    "w_liked_txt": "", "w_disliked_txt": "", "w_meal_prep": False,
    "w_budget": 35, "w_time": 30, "w_start_date": date.today(),
    "pending_plan": None, "spent_cents": 0, "cooked": set(), "prepared_batches": set(), "recipe_feedback": {},
    "w_use_body": False, "w_cal": 2000,
    "w_sex": "weiblich", "w_age": 22, "w_height": 175, "w_weight": 70,
    "w_activity": "leicht aktiv (1-2x/Woche)", "w_goal": "gewicht halten",
    "w_use_protein": False, "w_protein": 120,
    "eval_ai": True, "plan": None, "profile": None, "active_day": 0,
    "liked": set(), "disliked": set(),
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


# ---------------------------------------------------------------- Bausteine
def appbar():
    st.markdown("""
    <div class="appbar"><span class="logo">🥗</span>
      <div><h1>Meal Planner</h1><p>gesund · günstig · individuell</p></div>
    </div>
    """, unsafe_allow_html=True)


def chip_row(options, current, key_prefix, n_cols=None):
    n_cols = n_cols or len(options)
    cols = st.columns(n_cols)
    for i, (val, label) in enumerate(options):
        with cols[i % n_cols]:
            if st.button(label, key=f"{key_prefix}_{val}",
                         type="primary" if val == current else "secondary",
                         use_container_width=True):
                st.session_state[{"mode": "w_mode", "smeal": "w_single_meal", "time": "w_time"}[key_prefix]] = val
                st.rerun()
    return current


def progress_bar(step, total):
    st.markdown(f'<div class="prog"><div style="width:{step/total*100:.0f}%"></div></div>',
                unsafe_allow_html=True)


def parse_ingredients(txt):
    return {x.strip().lower() for x in txt.split(",") if x.strip()}


def fmt(x):
    """Deutsche Zahl: 1.5 -> '1,5'"""
    return f"{x:.1f}".replace(".", ",").replace(",0", "")


def display_amount(product, amount):
    drained = product.get("drained_grams")
    if drained:
        quarters = float(amount) * 4 / drained
        if quarters.is_integer():
            whole, fraction = divmod(int(quarters), 4)
            if whole or fraction:
                pieces = f"{whole or ''}{('', '¼', '½', '¾')[fraction]}"
                unit = "Dose" if whole == 0 or (whole == 1 and not fraction) else "Dosen"
                return f"{pieces} {unit} (ca. {fmt(float(amount))} g Abtropfgewicht)"
    if product.get("grams_per_piece"):
        pieces = float(amount) / product["grams_per_piece"]
        if pieces % 1 == 0:
            return f"{int(pieces)} St."
        if pieces % 1 == .5:
            whole = int(pieces)
            return f"{whole}½ St." if whole else "½ St."
    return f"{fmt(float(amount))} {product['unit']}"


def allergen_names(codes):
    return ", ".join(ALLERGEN_LABEL.get(code, code) for code in sorted(codes))


@st.dialog("Rezept")
def recipe_dialog(r):
    s = st.session_state
    persons = s.profile["persons"]
    kcal = round(r["calories"])
    prot = round(r["protein"])
    preis = r["price"] * persons
    st.markdown(f"## {r['emoji']} {r['name']}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🔥 kcal", kcal)
    c2.metric("💪 Protein", f"{prot} g")
    c3.metric("⏱ Zeit", f"{r['time']} Min.")
    c4.metric("💶 Preis", f"{preis:.2f} €")
    st.caption(f"Kalorien und Protein pro Person. Preis und Zutaten für {persons} Person(en).")
    st.markdown("#### 🧺 Zutaten")
    for z in r["ingredients"]:
        key, amount = inventory.ingredient_amount(z, persons)
        product = inventory.PRODUCTS[key]
        name = product["name"].removesuffix(" (Dose)") if product.get("drained_grams") else product["name"]
        st.markdown(f"- {name} · {display_amount(product, amount)}")
    st.markdown("#### 👩‍🍳 Zubereitung")
    for i, step in enumerate(r["steps"], 1):
        st.markdown(f"**{i}.** {step}")
    contains, traces, unknown = rules.allergen_details(r)
    if contains:
        st.caption("Enthält laut Katalog: " + allergen_names(contains))
    if traces:
        st.caption("Kann Spuren enthalten: " + allergen_names(traces))
    if unknown:
        st.caption("Produktangaben ungeprüft: " + ", ".join(sorted(unknown)))
    st.caption("Bei Allergien die Etiketten der verwendeten Produkte prüfen.")

    c1, c2 = st.columns(2)
    if c1.button("👍 Schmeckt mir", use_container_width=True):
        s.recipe_feedback[r["id"]] = 1
        st.toast("Gericht positiv bewertet")
    if c2.button("👎 Nicht meins", use_container_width=True):
        s.recipe_feedback[r["id"]] = -1
        st.toast("Gericht wird bei Empfehlungen niedriger bewertet")


def current_calorie_target(state):
    if state.w_use_body:
        return nutrition.calorie_target(state.w_age, state.w_height, state.w_weight,
                                        state.w_sex, state.w_activity, state.w_goal)
    return state.w_cal


def generate_plan():
    s = st.session_state
    if s.w_mode == "single":
        meals, days = [s.w_single_meal], 1
    elif s.w_mode == "day":
        meals = [m for m, b in [("breakfast", s.w_b), ("lunch", s.w_l),
                                ("dinner", s.w_d)] if b]
        days = 1
    else:
        meals = [m for m, b in [("breakfast", s.w_b), ("lunch", s.w_l),
                                ("dinner", s.w_d)] if b]
        days = s.w_days
    if not meals:
        st.error("Bitte mindestens eine Mahlzeit auswählen.")
        return

    cal = current_calorie_target(s)
    if not 1200 <= cal <= 4000 or (s.w_use_protein and s.w_protein > nutrition.protein_limits(cal)["hard_max"]):
        return

    profile = {
        "mode": s.w_mode, "persons": s.w_persons, "days": days, "meals": meals,
        "diet": s.w_diet, "allergies": list(s.w_allergies),
        "exclude_traces": s.w_exclude_traces,
        "budget_total": s.w_budget, "max_time": s.w_time if s.w_time > 0 else 999,
        "cal_target": cal,
        "protein_target": s.w_protein if s.w_use_protein else None,
        "inventory": inventory.load(),
        "start_date": s.w_start_date.isoformat(),
        "meal_prep": s.w_meal_prep and days > 1,
        "pref_tags": [],
        "liked_ingredients": parse_ingredients(s.w_liked_txt) | s.liked,
        "disliked_ingredients": parse_ingredients(s.w_disliked_txt) | s.disliked,
    }
    propose_plan(profile)


def propose_plan(profile):
    s = st.session_state
    profile = {**profile, "inventory": inventory.load(), "recipe_feedback": dict(s.recipe_feedback)}
    plan, errors, cost, deficit = planner.search_plan(RECIPES, profile, use_ai=s.eval_ai)
    proposal = (profile, plan, errors, cost, deficit)
    if errors or cost > profile["budget_total"] * 100 or deficit:
        s.pending_plan = proposal
        s.screen = "proposal"
    else:
        accept_plan(proposal)


def accept_plan(proposal):
    s = st.session_state
    s.profile, s.plan, errors, _, _ = proposal
    s.plan_errors = errors
    s.pending_plan = None
    s.cooked = set()
    s.spent_cents = 0
    s.prepared_batches = set()
    s.active_day = 0
    s.screen = "plan"


def screen_proposal():
    s = st.session_state
    profile, plan, errors, cost, deficit = s.pending_plan
    has_recipes = any(plan)
    st.subheader("Vorschlag für deinen Plan" if has_recipes else "Keine passenden Gerichte gefunden")
    st.write(f"{profile['days']} Tage · {profile['persons']} Person(en) · "
             f"{profile['cal_target']} kcal und {planner.protein_target_of(profile):g} g Protein pro Tag")
    if errors:
        st.warning("Für einige Mahlzeiten fehlen passende Rezepte. " + " · ".join(errors))
    if deficit and not errors:
        st.warning("Die Suche hat keinen Plan gefunden, der die Nährwertziele annähernd erreicht.")
    if cost > profile["budget_total"] * 100:
        st.warning(f"Die Einkaufskosten liegen über deinem Budget von {profile['budget_total']:.2f} €.")
    if has_recipes:
        st.metric("Geschätzter Einkauf für diesen Vorschlag", f"{cost / 100:.2f} €")
        st.caption("Die Suche prüft eine begrenzte Auswahl. Der Betrag ist eine Schätzung, kein garantiertes Mindestbudget.")
    if not errors and not deficit and cost > profile["budget_total"] * 100:
        if st.button(f"Budget auf {cost / 100:.2f} € setzen und Plan öffnen"):
            s.w_budget = cost / 100
            accept_plan(({**profile, "budget_total": s.w_budget}, *s.pending_plan[1:]))
            st.rerun()
    if has_recipes and st.button("Vorschlag trotzdem anzeigen"):
        accept_plan(s.pending_plan)
        st.rerun()
    if st.button("Vorgaben anpassen"):
        s.screen = "wizard"
        s.wizard_step = 1 if errors else 2
        s.pending_plan = None
        st.rerun()


def plan_date(profile, index):
    return date.fromisoformat(profile["start_date"]) + timedelta(days=index)


def mark_cooked(day_index, meal):
    s = st.session_state
    key = (day_index, meal)
    if key in s.cooked:
        st.caption("✓ Gekocht · Vorrat aktualisiert")
    elif st.button("Gericht gekocht", key=f"cooked_{day_index}_{meal}"):
        missing = inventory.deduct_cooked(s.plan[day_index][meal], s.profile["persons"])
        if missing:
            st.warning("Noch nicht genug im Vorrat. Ergänze zuerst: " + ", ".join(missing))
        else:
            s.cooked.add(key)
            st.rerun()


# ---------------------------------------------------------------- Screens
def screen_home():
    s = st.session_state
    st.markdown("""
    <div class="hero">
      <div class="big">🥗</div>
      <h2>Dein Plan. Dein Budget.</h2>
      <p>Individuelle Essenspläne mit Rezepten und Einkaufsliste –
      abgestimmt auf Ernährungsweise, Allergien und Geldbeutel.</p>
    </div>
    """, unsafe_allow_html=True)
    if st.button("➕  Essensplan erstellen", type="primary", use_container_width=True):
        s.wizard_step = 0
        s.screen = "wizard"
        st.rerun()
    st.markdown("""
    <div class="feat-grid">
      <div class="feat"><div class="ic">🎯</div><b>Kalorien und Protein</b>
        <span>Kalorien & Protein haben Vorrang</span></div>
      <div class="feat"><div class="ic">🌱</div><b>individuell</b>
        <span>Vegan, Allergien & mehr</span></div>
      <div class="feat"><div class="ic">💶</div><b>budgetschonend</b>
        <span>Plane nach deinem Geldbeutel</span></div>
    </div>
    """, unsafe_allow_html=True)

    if s.plan:
        st.markdown('<div class="sect">Dein aktueller Plan</div>', unsafe_allow_html=True)
        stats = planner.week_stats(s.plan, s.profile["persons"])
        p = s.profile
        cal_ziel, prot_ziel = plan_checks.targets(p)
        st.markdown(f"""
        <div class="meal"><span class="em">📅</span>
          <div><div class="nm">{p['days']}-Tage-Plan</div>
          <div class="mt">{stats['kcal_avg']:.0f} / {cal_ziel:g} kcal ·
          {stats['protein_avg']:.0f} / {prot_ziel:g} g Protein ·
          Einkaufskosten im Plan ansehen</div></div>
        </div>
        """, unsafe_allow_html=True)
        if st.button("Plan ansehen", use_container_width=True):
            s.screen = "plan"
            st.rerun()


def screen_wizard():
    s = st.session_state
    step = s.wizard_step
    TOTAL = 4
    st.markdown(f'<div class="sect">Schritt {step+1} von {TOTAL}</div>', unsafe_allow_html=True)
    progress_bar(step + 1, TOTAL)

    if step == 0:
        s.w_start_date = st.date_input("Startdatum", value=max(date.today(), s.w_start_date), min_value=date.today(), format="DD.MM.YYYY")
        st.markdown("#### Was möchtest du planen?")
        s.w_mode = chip_row([("single", "🍽️ Ein Gericht"),
                             ("day", "☀️ Ein Tag"),
                             ("week", "🗓️ Mehrere Tage")], s.w_mode, "mode")
        st.markdown("#### Für wie viele Personen?")
        s.w_persons = st.number_input("Personen", 1, 8, s.w_persons,
                                      label_visibility="collapsed")
        if s.w_mode == "single":
            st.markdown("#### Welche Mahlzeit?")
            s.w_single_meal = chip_row(
                [("breakfast", "🥣 Frühstück"), ("lunch", "🍽️ Mittag"),
                 ("dinner", "🌙 Abend")], s.w_single_meal, "smeal")
        else:
            st.markdown("#### Welche Mahlzeiten?")
            c1, c2, c3 = st.columns(3)
            s.w_b = c1.toggle("🥣 Frühstück", s.w_b)
            s.w_l = c2.toggle("🍽️ Mittag", s.w_l)
            s.w_d = c3.toggle("🌙 Abend", s.w_d)
            if s.w_mode == "week":
                st.markdown("#### Wie viele Tage?")
                s.w_days = st.number_input("Tage", 2, 14, s.w_days,
                                           label_visibility="collapsed")

    elif step == 1:
        st.markdown("#### Wie ernährst du dich?")
        for row in range(2):
            cols = st.columns(2)
            for col, (val, emoji, label) in zip(cols, DIET_OPTIONS[row*2:row*2+2]):
                if col.button(f"{emoji}  {label}",
                              type="primary" if s.w_diet == val else "secondary",
                              use_container_width=True, key=f"diet_{val}"):
                    s.w_diet = val
                    st.rerun()
        st.markdown("#### Was musst du ausschließen?")
        st.caption("Bei einem Allergenausschluss werden Rezepte mit ungeprüften Zutaten ausgefiltert. "
                   "Prüfe bei Allergien auch die Produktetiketten.")
        allergy_choices = list(ALLERGEN_LABEL.items())
        for row in range(0, len(allergy_choices), 4):
            cols = st.columns(4)
            for col, (val, label) in zip(cols, allergy_choices[row:row+4]):
                aktiv = val in s.w_allergies
                if col.button(label, key=f"alg_{val}",
                              type="primary" if aktiv else "secondary",
                              use_container_width=True):
                    if aktiv:
                        s.w_allergies.remove(val)
                    else:
                        s.w_allergies.append(val)
                    st.rerun()
        if s.w_allergies:
            s.w_exclude_traces = st.radio(
                "Umgang mit Spurenhinweisen", [True, False], index=0 if s.w_exclude_traces else 1,
                format_func=lambda strict: "Auch Spuren ausschließen" if strict else "Nur enthaltene Allergene ausschließen",
            )
        st.markdown("#### Was magst du besonders?")
        s.w_liked_txt = st.text_input("Lieblingszutaten (Komma-getrennt)",
                                      s.w_liked_txt,
                                      placeholder="z. B. Tofu, Linsen, Avocado")
        st.markdown("#### Was magst du gar nicht?")
        s.w_disliked_txt = st.text_input("Zutaten, die du meidest (Komma-getrennt)",
                                          s.w_disliked_txt,
                                          placeholder="z. B. Pilze, Rosinen")

    elif step == 2:
        if s.w_mode == "week":
            s.w_meal_prep = st.toggle("Meal Prep für aufeinanderfolgende Tage", s.w_meal_prep)
            st.caption("Bei aktiver KI-Auswahl kann ein geeignetes Gericht für zwei Tage eingeplant werden.")
        st.caption("Deinen gespeicherten Vorrat findest du im Tab Vorrat.")
        st.markdown("#### Gesamtbudget")
        minus, amount, plus = st.columns(3)
        if minus.button("− 5 €", disabled=s.w_budget < 10):
            s.w_budget -= 5
            st.rerun()
        amount.metric("Für den neuen Einkauf", f"{s.w_budget:g} €")
        if plus.button("+ 5 €", disabled=s.w_budget > 995):
            s.w_budget += 5
            st.rerun()
        with st.expander("Anderen Betrag eingeben"):
            with st.form("custom_budget"):
                custom = st.number_input("Betrag in €", 5.0, 1000.0, float(s.w_budget))
                if st.form_submit_button("Betrag übernehmen"):
                    s.w_budget = custom
                    st.rerun()
        st.markdown("#### Wie viel Zeit zum Kochen?")
        s.w_time = chip_row([(15, "⏱ 15 Min"), (30, "⏱ 30 Min"),
                             (45, "⏱ 45 Min"), (0, "egal")], s.w_time, "time")

    elif step == 3:
        st.markdown("#### Deine Ziele 🎯")
        st.caption("Kalorien und Protein haben **oberste Priorität** – "
                   "geeignete Zutaten werden gezielt angepasst.")

        s.w_use_body = st.toggle("Kalorienbedarf automatisch schätzen", s.w_use_body)
        if s.w_use_body:
            s.w_sex = st.radio("Geschlecht", ["weiblich", "männlich"], horizontal=True)
            c1, c2 = st.columns(2)
            s.w_age = c1.number_input("Alter", 16, 100, s.w_age)
            s.w_height = c2.number_input("Größe (cm)", 140, 220, s.w_height)
            s.w_weight = st.number_input("Gewicht (kg)", 40.0, 200.0, s.w_weight)
            s.w_activity = st.selectbox("Aktivität", list(nutrition.ACTIVITY_FACTORS))
            s.w_goal = st.selectbox("Ziel", ["gewicht halten", "abnehmen", "zunehmen"])
            est = nutrition.calorie_target(s.w_age, s.w_height, s.w_weight,
                                           s.w_sex, s.w_activity, s.w_goal)
            st.info(f"→ geschätztes Tagesziel: **{est} kcal** (Schätzwert)")
        else:
            s.w_cal = st.number_input("Tages-Kalorienziel (kcal)",
                                      1200, 4000, s.w_cal, 100)

        cal = current_calorie_target(s)
        limits = nutrition.protein_limits(cal)
        invalid_calories = not 1200 <= cal <= 4000
        if invalid_calories:
            st.warning("Die Schätzung liegt außerhalb des Planungsbereichs von 1.200 bis 4.000 kcal. "
                       "Für einen Plan kannst du das Tagesziel manuell eingeben.")
        s.w_use_protein = st.toggle("Proteinziel selbst festlegen", s.w_use_protein)
        invalid_protein = False
        if s.w_use_protein:
            s.w_protein = st.number_input("Protein in g pro Tag", 30, 250, s.w_protein, 5)
            st.caption(f"Orientierungsbereich im Planer: {limits['recommended_min']}–"
                       f"{limits['recommended_max']} g pro Tag. Das ist eine interne Planungsgrenze.")
            invalid_protein = s.w_protein > limits["hard_max"]
            if invalid_protein:
                st.warning(f"Bei {cal} kcal erlaubt der Planer höchstens {limits['hard_max']} g Protein "
                           f"pro Tag. Dein Ziel liegt bei {s.w_protein} g.")
                lower, raise_cal = st.columns(2)
                if lower.button(f"Protein auf {limits['hard_max']} g setzen", disabled=invalid_calories):
                    s.w_protein = limits["hard_max"]
                    st.rerun()
                if raise_cal.button("Kalorienziel erhöhen"):
                    s.w_use_body = False
                    s.w_cal = max(1200, ((s.w_protein * 10 + 99) // 100) * 100)
                    st.rerun()
        else:
            st.caption(f"💡 automatisch: ca. {nutrition.macro_targets(cal)['protein']} g/Tag")

        if s.w_mode == "single":
            plan_desc = f"1 Gericht ({MEAL_LABEL[s.w_single_meal]})"
        else:
            meals = [MEAL_LABEL[m] for m, b in
                     [("breakfast", s.w_b), ("lunch", s.w_l), ("dinner", s.w_d)] if b]
            tage = "1 Tag" if s.w_mode == "day" else f"{s.w_days} Tage"
            plan_desc = f"{tage} · {', '.join(meals) or 'keine Mahlzeit'}"
        diet_label = next(l for v, e, l in DIET_OPTIONS if v == s.w_diet)
        st.markdown(f"""
        <div class="meal"><span class="em">📋</span><div>
          <div class="nm">Zusammenfassung</div>
          <div class="mt">{s.w_persons} Person(en) · {plan_desc}<br>
          {diet_label} · {s.w_budget} € Budget · {len(s.w_allergies)} Ausschlüsse</div>
        </div></div>
        """, unsafe_allow_html=True)

        if st.button("🍽️  Plan erstellen", type="primary", use_container_width=True, disabled=invalid_protein or invalid_calories):
            generate_plan()
            if s.screen != "wizard":
                st.rerun()

    c1, c2 = st.columns(2)
    if step > 0 and c1.button("← Zurück", use_container_width=True):
        s.wizard_step -= 1
        st.rerun()
    if step < 3 and c2.button("Weiter →", type="primary", use_container_width=True):
        s.wizard_step += 1
        st.rerun()
    if st.button("Abbrechen"):
        s.screen = "home"
        st.rerun()


def ziel_box(profile, check, remaining, stock, start):
    st.markdown("#### Zielcheck")
    if check["valid"]:
        st.success("Kalorien und Protein liegen im Planschnitt im Zielbereich. Der neue Einkauf passt ins Budget.")
        return
    st.warning("Der Plan erfüllt deine Vorgaben noch nicht vollständig.")
    period = "für das Gericht" if profile["mode"] == "single" else "pro Tag im Schnitt"
    if not check["complete"]:
        st.write("Für mindestens eine geplante Mahlzeit fehlt ein passendes Rezept.")
    if check["missing_kcal"]:
        st.write(f"Bis zum Kalorienziel fehlen {check['missing_kcal']} kcal {period}.")
    if check["missing_protein"]:
        st.write(f"Bis zum Proteinziel fehlen {check['missing_protein']} g {period}.")
    if check["excess_kcal"]:
        st.write(f"Das Kalorienziel wird um {check['excess_kcal']} kcal {period} überschritten.")
    if check["budget_difference"] > 0:
        st.write(f"Der Einkauf liegt voraussichtlich {check['budget_difference'] / 100:.2f} € über dem Budget.")

    suggestion = plan_checks.suggest_additions(check, profile, remaining, stock, start)
    if suggestion:
        loss, cost, _, selected, kcal, protein = suggestion
        st.markdown("##### Mögliche Ergänzung")
        st.caption("Die Kosten sind eine Vorschau. Die Ergänzung ist noch kein Teil der Einkaufsliste.")
        for recipe, count in selected:
            st.write(f"{recipe['emoji']} {recipe['name']} · {count} Portion(en) je offenem Planungstag "
                     f"· +{recipe['calories'] * count} kcal · +{recipe['protein'] * count} g Protein pro Person")
        st.write(f"Mit Ergänzung: ca. {kcal:.0f} kcal und {protein:.0f} g Protein {period}.")
        total = cost / 100
        st.write(f"Geschätzter neuer Einkauf mit Ergänzung: **{total:.2f} €**.")
        if total > profile["budget_total"]:
            st.caption(f"Das wären {total - profile['budget_total']:.2f} € über dem Budget.")
        if loss:
            st.caption("Die Ergänzung verringert das Defizit. Ein Teil der Vorgaben bleibt offen.")


def screen_plan():
    s = st.session_state
    if not s.plan:
        st.info("Noch kein Plan vorhanden.")
        if st.button("Plan erstellen", type="primary"):
            s.screen = "wizard"
            st.rerun()
        return

    profile = s.profile
    stats = planner.week_stats(s.plan, profile["persons"])

    if s.get("plan_errors"):
        st.warning(" · ".join(s.plan_errors))
    remaining = remaining_meals()
    stock = inventory.load()
    start = plan_date(profile, 0)
    rows, _ = inventory.project(remaining, stock, profile["persons"], start)
    checkout_cents = sum(row["cost_cents"] for row in rows)
    check = plan_checks.evaluate(s.plan, profile, stats, checkout_cents)
    st.metric("Geschätzter neuer Einkauf", f"{check['total_cents'] / 100:.2f} €",
              f"{check['budget_difference'] / 100:+.2f} € zum Budget", delta_color="inverse")
    ziel_box(profile, check, remaining, stock, start)

    if profile.get("meal_prep"):
        for index in range(0, len(s.plan) - 1, 2):
            for meal, first in s.plan[index].items():
                second = s.plan[index + 1].get(meal)
                if (not second or first["recipe"]["id"] != second["recipe"]["id"]
                        or second.get("meal_prep_from") != index):
                    continue
                keys = {(index, meal), (index + 1, meal)}
                if s.cooked & keys:
                    if keys <= s.cooked and (index, meal) in s.get("prepared_batches", set()):
                        st.caption(f"✓ {first['recipe']['name']} für beide Tage vorbereitet")
                    continue
                first_date, second_date = plan_date(profile, index), plan_date(profile, index + 1)
                persons = profile["persons"]
                with st.expander(f"Meal Prep · {first['recipe']['name']} · {first_date:%d.%m.} und {second_date:%d.%m.}"):
                    st.write(f"Zusammen kochen: {persons * 2} Mahlzeitenportionen · je {persons} pro Tag")
                    entries = {"first": first, "second": second}
                    for key, amount in inventory.requirements(entries, persons).items():
                        product = inventory.PRODUCTS[key]
                        st.write(f"{display_amount(product, amount)} {product['name']}")
                    if st.button("Beide Mahlzeiten vorbereitet", key=f"prepare_{index}_{meal}"):
                        missing = inventory.deduct_batch(entries, persons)
                        if missing:
                            st.warning("Noch nicht genug im Vorrat: " + ", ".join(missing))
                        else:
                            s.cooked.update(keys)
                            s.prepared_batches.add((index, meal))
                            st.rerun()

    # ---------- MODUS: einzelnes Gericht ----------
    if profile["mode"] == "single":
        meal = profile["meals"][0]
        entry = s.plan[0].get(meal)
        if entry is None:
            st.warning("Dafür gibt es aktuell kein passendes Rezept. "
                       "Passe deine Ausschlüsse an.")
        else:
            r = entry["recipe"]
            kcal = round(r["calories"])
            prot = round(r["protein"])
            preis = r["price"] * profile["persons"]
            st.markdown(f"""
            <div class="meal-big"><div class="em">{r["emoji"]}</div>
              <div class="nm">{r["name"]}</div>
              <div class="mt">{MEAL_LABEL[meal]} · {kcal} kcal · {prot} g Protein ·
              ⏱ {r["time"]} Min · {preis:.2f} €
</div>
            </div>
            """, unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            if c1.button("📖 Details", use_container_width=True):
                recipe_dialog(r)
            if c2.button("🎲 Anderes Gericht", use_container_width=True, disabled=(0, meal) in s.cooked):
                neu = planner.replace_meal(RECIPES, {**profile, "recipe_feedback": s.recipe_feedback}, s.plan, 0, meal,
                                          use_ai=s.eval_ai)
                if neu:
                    st.rerun()
                else:
                    st.toast("Keine Alternative verfügbar")
            mark_cooked(0, meal)
        if st.button("← Einstellungen ändern", use_container_width=True):
            s.wizard_step = 0
            s.screen = "wizard"
            st.rerun()
        return

    # ---------- MODUS: Tag / mehrere Tage ----------
    prot_ziel = planner.protein_target_of(profile)
    st.markdown(f"""
    <div class="stat-grid">
      <div class="stat"><b>{stats["kcal_avg"]:.0f} / {profile["cal_target"]}</b>
        <span>kcal pro Tag</span></div>
      <div class="stat"><b>{stats["protein_avg"]:.0f} / {prot_ziel} g</b>
        <span>Protein pro Tag</span></div>
    </div>
    """, unsafe_allow_html=True)

    if profile["days"] > 1:
        st.markdown('<div class="sect">Deine Tage</div>', unsafe_allow_html=True)
        n = min(profile["days"], 7)
        cols = st.columns(n)
        for i in range(profile["days"]):
            with cols[i % n]:
                day_date = plan_date(profile, i)
                label = f"{planner.TAGE[day_date.weekday()]} {day_date:%d.%m.}"
                if st.button(label, key=f"day_{i}",
                             type="primary" if i == s.active_day else "secondary",
                             use_container_width=True):
                    s.active_day = i
                    st.rerun()

    day = s.plan[s.active_day]
    kcal, prot, cost = planner.day_stats(day, profile["persons"])
    st.markdown(f"""
    <div class="meal"><span class="em">📅</span><div>
      <div class="nm">{planner.TAGE_LANG[plan_date(profile, s.active_day).weekday()]}, {plan_date(profile, s.active_day):%d.%m.}</div>
      <div class="mt">{kcal} kcal · {prot} g Protein · {cost:.2f} € anteilige Zutatenkosten</div>
    </div></div>
    """, unsafe_allow_html=True)

    for meal in profile["meals"]:
        entry = day.get(meal)
        if entry is None:
            st.markdown(f"""
            <div class="meal missing"><span class="em">😕</span><div>
              <div class="nm">Kein passendes Rezept</div>
              <div class="mt">{MEAL_LABEL[meal]} – Einstellungen anpassen</div>
            </div></div>
            """, unsafe_allow_html=True)
            continue

        r = entry["recipe"]
        prep_label = '<span class="tag">Meal Prep vom Vortag</span>' if "meal_prep_from" in entry else ""
        kcal = round(r["calories"])
        prot = round(r["protein"])
        preis = r["price"] * profile["persons"]
        st.markdown(f"""
        <div class="meal"><span class="em">{r["emoji"]}</span><div>
          <div class="nm">{r["name"]}<span class="tag">{MEAL_LABEL[meal]}</span>{prep_label}
          </div>
          <div class="mt">{kcal} kcal · {prot} g Protein ·
          ⏱ {r["time"]} Min · {preis:.2f} €</div>
        </div></div>
        """, unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        if c1.button("📖 Details", key=f"det_{s.active_day}_{meal}",
                     use_container_width=True):
            recipe_dialog(r)
        if c2.button("🔄 Tauschen", key=f"rep_{s.active_day}_{meal}",
                     use_container_width=True, disabled=any(i == s.active_day for i, _ in s.cooked)):
            neu = planner.replace_meal(RECIPES, {**profile, "recipe_feedback": s.recipe_feedback}, s.plan,
                                       s.active_day, meal, use_ai=s.eval_ai)
            if neu:
                st.rerun()
            else:
                st.toast("Keine Alternative verfügbar")

        mark_cooked(s.active_day, meal)

    if st.button("🔄  Ganz neuen Plan erstellen", use_container_width=True):
        propose_plan(profile)
        st.rerun()


def screen_inventory():
    st.subheader("Mein Vorrat")
    stock = inventory.load()
    category = st.selectbox("Bereich", list(dict.fromkeys(
        product["category"] for product in inventory.PRODUCTS.values()
    )))
    keys = [key for key, product in inventory.PRODUCTS.items() if product["category"] == category]
    today = date.today()
    soon = sorted(
        (batch for batch in stock if batch["expiry_date"]
         and today.isoformat() <= batch["expiry_date"] <= (today + timedelta(days=2)).isoformat()),
        key=lambda batch: batch["expiry_date"],
    )
    if soon:
        st.markdown("#### Bald verbrauchen")
        for batch in soon:
            product = inventory.PRODUCTS[batch["food_id"]]
            until = date.fromisoformat(batch["expiry_date"])
            st.write(f"{product['name']} · {display_amount(product, batch['amount'])} · bis {until:%d.%m.%Y}")

    key = st.selectbox("Produkt", sorted(keys), format_func=lambda key: inventory.PRODUCTS[key]["name"])
    product = inventory.PRODUCTS[key]
    batches = [batch for batch in stock if batch["food_id"] == key]
    if batches:
        st.caption(f"Gespeicherte Packungen oder Teilmengen: {len(batches)}")
    def batch_label(batch_id):
        if batch_id is None:
            return "Neue Charge hinzufügen"
        index, item = next((index, batch) for index, batch in enumerate(batches, 1)
                           if batch["batch_id"] == batch_id)
        label = f"Charge {index} · {display_amount(product, item['amount'])}"
        if item["expiry_date"]:
            until = date.fromisoformat(item["expiry_date"])
            label += f" · bis {until:%d.%m.%Y}"
        if item["opened"]:
            label += " · geöffnet"
        return label

    batch_id = st.selectbox("Charge", [None, *(batch["batch_id"] for batch in batches)],
                            format_func=batch_label, key=f"batch_select_{key}")
    item = next((batch for batch in batches if batch["batch_id"] == batch_id), {})
    with st.expander("Nährwerte und Packung"):
        nutrients = product["nutrition_per_100"]
        st.caption(f"Geschätzt pro {product['nutrition_basis']}")
        fiber = (f"{fmt(nutrients['fiber'])} g Ballaststoffe" if nutrients["fiber"] is not None
                 else "Ballaststoffe ohne Angabe")
        st.write(f"{fmt(nutrients['calories'])} kcal · {fmt(nutrients['protein'])} g Protein · "
                 f"{fmt(nutrients['carbs'])} g Kohlenhydrate · {fmt(nutrients['fat'])} g Fett · {fiber}")
        pack = product["package"]
        st.caption(f"Modellpackung: {pack['amount']} {pack['unit']} · {pack['price']:.2f} €")
        if product["allergens_contains"]:
            st.caption("Enthält laut Katalog: " + allergen_names(product["allergens_contains"]))
        if product["allergens_may_contain"]:
            st.caption("Kann Spuren enthalten: " + allergen_names(product["allergens_may_contain"]))
        if not product["allergen_status_verified"]:
            st.caption("Allergenangaben für dieses Produkt sind ungeprüft.")
        elif product.get("allergen_source"):
            st.link_button("Produktdeklaration ansehen", product["allergen_source"])
    with st.form(f"inventory_{key}_{batch_id}"):
        amount = st.number_input(f"Menge in {product['unit']}", min_value=0.0,
                                 value=float(item.get("amount", 0)), step=1.0)
        opened = st.checkbox("Geöffnet", value=item.get("opened", False))
        purchased = st.date_input("Kaufdatum (optional)", max_value=today,
                                  value=date.fromisoformat(item["purchase_date"]) if item.get("purchase_date") else None)
        expiry = st.date_input("Verbrauchsdatum (optional)",
                               value=date.fromisoformat(item["expiry_date"]) if item.get("expiry_date") else None)
        save = st.form_submit_button("Speichern")
        remove = st.form_submit_button("Verbraucht", disabled=batch_id is None)
    if save or remove:
        if save and purchased and expiry and expiry < purchased:
            st.error("Das Verbrauchsdatum liegt vor dem Kaufdatum.")
        elif inventory.save_item(key, 0 if remove else amount, opened, expiry, purchased, batch_id):
            st.rerun()
        else:
            st.warning("Die Charge wurde bereits geändert. Lade die Ansicht neu.")


def remaining_meals():
    s = st.session_state
    return [{meal: entry for meal, entry in day.items() if (index, meal) not in s.cooked}
                 for index, day in enumerate(s.plan)]

def remaining_projection():
    s = st.session_state
    return inventory.project(remaining_meals(), inventory.load(), s.profile["persons"], plan_date(s.profile, 0))


def screen_shopping():
    s = st.session_state
    if not s.plan:
        st.info("Erstelle zuerst einen Essensplan.")
        if st.button("Plan erstellen", type="primary"):
            s.screen = "wizard"
            st.rerun()
        return
    profile = s.profile
    rows, daily = remaining_projection()
    shopping = [row for row in rows if row["packs"]]
    total = sum(row["cost_cents"] for row in shopping) / 100
    st.subheader("Einkaufsliste")
    st.metric("Noch einzukaufen", f"{total:.2f} €")
    st.caption(f"Budget für den neuen Einkauf: {profile['budget_total']:.2f} € · "
               f"Für diesen Plan bereits als gekauft erfasst: {s.spent_cents / 100:.2f} €")
    if total > profile["budget_total"]:
        st.warning(f"Ganze Packungen liegen {total - profile['budget_total']:.2f} € über dem Budget.")
    values = st.columns(3)
    values[0].metric("Wert der benötigten Zutaten", f"{inventory.estimated_value({r['key']:r['required'] for r in rows}):.2f} €")
    values[1].metric("Davon aus dem Vorrat", f"{inventory.estimated_value({r['key']:r['from_stock'] for r in rows}):.2f} €")
    values[2].metric("Geschätzter Restwert", f"{inventory.estimated_value(daily[-1] if daily else {}):.2f} €")
    if not shopping:
        st.success("Für diesen Plan brauchst du keine zusätzlichen Packungen.")
    for category in dict.fromkeys(p["category"] for p in inventory.PRODUCTS.values()):
        group = [row for row in shopping if inventory.PRODUCTS[row["key"]]["category"] == category]
        if not group:
            continue
        st.markdown(f"#### {category}")
        for row in group:
            key = row["key"]
            product = inventory.PRODUCTS[key]
            st.checkbox(
                f"{product['name']} · {row['packs']} × {product.get('purchase_amount', product['package_size'])}"
                f" {product.get('purchase_unit', product['unit'])}"
                f" · {row['cost_cents'] / 100:.2f} €",
                key=f"pack_{key}_{row['packs']}"
            )
            st.caption(f"Benötigt: {display_amount(product, row['required'])} · "
                       f"aus Vorrat: {display_amount(product, row['from_stock'])} · "
                       f"danach übrig: {display_amount(product, daily[-1].get(key, 0))}")
    checked_rows = [row for row in shopping if s.get(f"pack_{row['key']}_{row['packs']}")]
    if checked_rows and st.button("Markierte Packungen zum Vorrat hinzufügen"):
        inventory.add_packs(checked_rows)
        s.spent_cents += sum(row["cost_cents"] for row in checked_rows)
        st.rerun()
    if daily:
        st.subheader("Voraussichtlicher Vorrat")
        day = st.selectbox("Nach Tag", range(1, len(daily) + 1), index=len(daily) - 1,
                           format_func=lambda day: plan_date(profile, day - 1).strftime("%d.%m."))
        for key, amount in sorted(daily[day - 1].items()):
            product = inventory.PRODUCTS[key]
            st.write(f"{product['name']} · {display_amount(product, amount)}")
        st.caption("Bei Obst und Gemüse beruhen Stückgewichte auf Schätzungen. Die Vorschau verändert deinen gespeicherten Vorrat nicht.")
    st.caption("Packungsgrößen und Preise sind Modellwerte. Neue Packungen werden als eigene Chargen gespeichert. "
               "Ihr Verbrauchsdatum kannst du im Vorrat ergänzen.")


def screen_profile():
    s = st.session_state
    st.markdown('<div class="sect">Einstellungen</div>', unsafe_allow_html=True)
    if s.profile:
        p = s.profile
        prot = f"{p['protein_target']} g/Tag" if p.get("protein_target") else "automatisch"
        st.markdown(f"""
        <div class="meal"><span class="em">👤</span><div>
          <div class="nm">Dein Profil</div>
          <div class="mt">{p['persons']} Person(en) · {p['days']} Tag(e) ·
          {p['diet']} · {p['budget_total']} € · {p['cal_target']} kcal ·
          Protein: {prot}</div>
        </div></div>
        """, unsafe_allow_html=True)
        if st.button("✏️  Einstellungen ändern", use_container_width=True):
            s.wizard_step = 0
            s.screen = "wizard"
            st.rerun()
    if s.liked or s.disliked:
        st.markdown('<div class="sect">Gelernte Vorlieben</div>', unsafe_allow_html=True)
        if s.liked:
            st.markdown("👍 **Magst du:** " + ", ".join(sorted(s.liked)))
        if s.disliked:
            st.markdown("👎 **Meidest du:** " + ", ".join(sorted(s.disliked)))
    st.markdown('<div class="sect">Evaluationsmodus</div>', unsafe_allow_html=True)
    st.caption("Für unsere Projekt-Evaluation: Vergleich KI vs. Zufallsauswahl.")
    s.eval_ai = st.toggle("KI-Personalisierung", s.eval_ai,
                          help="Aus = zufällige Rezeptauswahl (Baseline)")
    st.markdown('<div class="sect">Rechtliches</div>', unsafe_allow_html=True)
    st.info("Alle Nährwerte, Kalorien und Preise sind **Schätzwerte** und können "
            "abweichen. Diese App ersetzt keine medizinische oder professionelle "
            "Ernährungsberatung. Vorratsdaten werden lokal gespeichert. "
            "Profileingaben bleiben in dieser Sitzung.")


# ---------------------------------------------------------------- Router
appbar()
if st.session_state.screen == "home":
    screen_home()
elif st.session_state.screen == "wizard":
    screen_wizard()
elif st.session_state.screen == "proposal":
    screen_proposal()
elif st.session_state.screen == "plan":
    screen_plan()
elif st.session_state.screen == "inventory":
    screen_inventory()
elif st.session_state.screen == "shopping":
    screen_shopping()
elif st.session_state.screen == "profile":
    screen_profile()

# ---------------------------------------------------------------- Bottom-Nav
NAV = [("home", "🏠", "Start"), ("plan", "📅", "Plan"),
       ("inventory", "🧊", "Vorrat"), ("shopping", "🛒", "Einkauf"), ("profile", "👤", "Profil")]
if st.session_state.screen not in {"wizard", "proposal"}:
    with st.bottom:
        cols = st.columns(len(NAV))
        for col, (target, icon, label) in zip(cols, NAV):
            aktiv = st.session_state.screen == target
            if col.button(f"{icon} {label}", key=f"nav_{target}",
                          type="primary" if aktiv else "secondary",
                          use_container_width=True):
                st.session_state.screen = target
                st.rerun()
