"""% de bons pronos de l'agent, joueur par joueur (onglet « Joueurs » de la page).
Chaque match du circuit principal depuis 2024 est prédit par le modèle entraîné sur 2012-2022 seulement (il ne connaît
pas ces résultats). Un bon prono = le favori de l'agent a gagné.
Joueurs : les 120 premiers du classement Elo de chaque circuit (comme l'onglet « Classements Elo »).
Usage : python agent/stats_joueurs.py   -> agent/data/stats_joueurs.json + agent/page/joueurs.js (chargé par la page)"""
import json, os, re, unicodedata
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from features import State, FEATURES, load_all, tourney_country
from engine import DATA, Model, ROOT

def joueurs(tour, n=120):
    """Les n premiers du classement Elo (même liste que classements/atp et classements/wta)."""
    return [(i + 1, r["nom"]) for i, r in enumerate(Model(tour).rankings(150)[:n])]
DEPUIS = 20240101
NIV = {"G": "Grand Chelem", "M": "Masters 1000", "PM": "WTA 1000", "P": "WTA 500", "A": "ATP 250 / 500",
       "I": "WTA 250", "F": "Masters de fin d'année", "D": "Coupe Davis / BJK Cup", "O": "Jeux olympiques"}
SURF = {"Hard": "Dur", "Clay": "Terre battue", "Grass": "Gazon"}

# Les archives classent les ATP 250 et 500 dans le même niveau « A » : on les sépare par la liste officielle des 500.
ATP500 = {"rotterdam", "rio de janeiro", "acapulco", "dubai", "barcelona", "halle", "queen's club", "hamburg",
          "washington", "beijing", "tokyo", "basel", "vienna"}
ATP500_DEPUIS_2025 = {"doha", "munich", "dallas"}
EQUIPES = {"united cup", "laver cup"}

def categorie(niveau, tournoi, annee, tour):
    if tour == "atp" and niveau == "A":
        t = str(tournoi).lower()
        if t in EQUIPES: return "Épreuves par équipes"
        if t in ATP500 or (t in ATP500_DEPUIS_2025 and annee >= 2025): return "ATP 500"
        return "ATP 250"
    if str(tournoi).lower() == "united cup": return "Épreuves par équipes"
    return NIV.get(niveau, "Autre")

def nom_tournoi(t, tour):
    """Une même épreuve porte parfois deux noms selon la source (archive / saisie live)."""
    t = str(t); low = t.lower()
    if low.startswith("davis cup") or low.startswith("coupe davis"): return "Coupe Davis"
    if "billie jean" in low or low.startswith("bjk"): return "BJK Cup"
    if low == "us open": return "US Open"
    if low in ("montreal", "toronto", "canada masters"): return "Canada (Montréal / Toronto)"
    if tour == "atp":
        m = {"tour finals": "ATP Finals", "shanghai": "Shanghai Masters", "cincinnati": "Cincinnati Masters",
             "paris": "Paris Masters", "madrid": "Madrid Masters", "rome": "Rome Masters", "miami": "Miami Masters",
             "indian wells": "Indian Wells Masters", "monte carlo": "Monte Carlo Masters", "rio de janeiro": "Rio de Janeiro"}
        return m.get(low, t)
    if low in ("riyadh finals", "wta finals", "finals - indian wells"): return "WTA Finals"
    return t

def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

def predictions(tour):
    d = load_all(tour); st = State(tour); rows = []
    for r in d.itertuples(index=False):
        if r.main and r.tourney_date >= 20120101:
            f, _, _, _ = st.features(r.winner_id, r.loser_id, r.surf, r.mdate, r.best_of, r.round, r.tourney_level,
                                     tourney_country(r.tourney_name), r.tourney_name)
            rows.append({"date": int(r.tourney_date), "tournoi": r.tourney_name, "niveau": str(r.tourney_level), "surface": r.surf,
                         "tour_tab": r.round, "score": r.score, "gagnant": r.winner_name, "perdant": r.loser_name, **f})
        st.update(r)
    X = pd.DataFrame(rows)
    rng = np.random.default_rng(1); flip = rng.random(len(X)) < .5; s = np.where(flip, -1., 1.); y = (~flip).astype(int)
    tr = (X.date <= 20221231).values
    lr = LogisticRegression(fit_intercept=False, C=.5, max_iter=3000).fit((X[FEATURES].values * s[:, None])[tr], y[tr])
    X["p_gagnant"] = 1 / (1 + np.exp(-(X[FEATURES].values @ lr.coef_[0])))
    return X[X.date >= DEPUIS]

def bloc(m, key):
    g = m.groupby(key, sort=False).agg(matchs=("bon", "size"), bons=("bon", "sum"), victoires=("victoire", "sum")).reset_index()
    g = g.sort_values("matchs", ascending=False)
    return [{"nom": str(r[key]), "matchs": int(r.matchs), "pct_bons": round(r.bons / r.matchs * 100, 1),
             "bilan": f"{int(r.victoires)}-{int(r.matchs - r.victoires)}"} for _, r in g.iterrows()]

out = []
for tour in ["atp", "wta"]:
    noms = joueurs(tour)
    P = predictions(tour)
    moy = round(float((P.p_gagnant > .5).mean() * 100), 1)
    for rang, j in noms:
        m = P[(P.gagnant == j) | (P.perdant == j)].copy()
        if m.empty:
            continue
        m["victoire"] = m.gagnant == j
        m["p_joueur"] = m.p_gagnant.where(m.victoire, 1 - m.p_gagnant)
        m["bon"] = m.p_gagnant > .5
        m["annee"] = (m.date // 10000).astype(str)
        m["categorie"] = [categorie(n, t, d // 10000, tour) for n, t, d in zip(m.niveau, m.tournoi, m.date)]
        m["tournoi"] = m.tournoi.map(lambda t: nom_tournoi(t, tour))
        m["surf"] = m.surface.map(SURF).fillna("Autre")
        m["adversaire"] = m.perdant.where(m.victoire, m.gagnant)
        rate = m[~m.bon].assign(ecart=lambda x: (x.p_gagnant - .5).abs()).sort_values("ecart", ascending=False).head(5)
        out.append({
            "id": slug(j), "nom": j, "rang_elo": rang, "circuit": tour.upper(), "depuis": DEPUIS,
            "moyenne_circuit": moy, "matchs": int(len(m)), "pct_bons": round(m.bon.mean() * 100, 1),
            "pct_victoires": round(m.victoire.mean() * 100, 1), "pct_favori": round((m.p_joueur > .5).mean() * 100, 1),
            "bons_quand_favori": round(m[m.p_joueur > .5].victoire.mean() * 100, 1) if (m.p_joueur > .5).any() else None,
            "bons_quand_outsider": round((~m[m.p_joueur <= .5].victoire).mean() * 100, 1) if (m.p_joueur <= .5).any() else None,
            "saisons": sorted(bloc(m, "annee"), key=lambda x: x["nom"]),
            "surfaces": bloc(m, "surf"), "categories": bloc(m, "categorie"), "tournois": bloc(m, "tournoi"),
            "plus_gros_rates": [{"date": int(r.date), "tournoi": r.tournoi, "tour": r.tour_tab, "adversaire": r.adversaire,
                                 "victoire": bool(r.victoire), "score": str(r.score),
                                 "proba_joueur": round(float(r.p_joueur) * 100)} for r in rate.itertuples()],
        })
out.sort(key=lambda x: -x["pct_bons"])
json.dump(out, open(os.path.join(DATA, "stats_joueurs.json"), "w"), ensure_ascii=False, indent=1)
# Version compacte pour la page : listes [nom, matchs, %, bilan], tournois joués au moins 2 fois (25 au plus)
def compact(x):
    y = dict(x)
    for k in ("saisons", "surfaces", "categories", "tournois"):
        rows = x[k] if k != "tournois" else [r for r in x[k] if r["matchs"] >= 2][:25]
        y[k] = [[r["nom"], r["matchs"], r["pct_bons"], r["bilan"]] for r in rows]
    y["plus_gros_rates"] = [[r["date"], r["tournoi"], r["tour"], r["adversaire"], int(r["victoire"]), r["score"], r["proba_joueur"]]
                            for r in x["plus_gros_rates"]]
    return y
js = json.dumps([compact(x) for x in out], ensure_ascii=False, separators=(",", ":"))
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page", "joueurs.js"), "w").write(
    "/* Généré par agent/stats_joueurs.py — ne pas modifier à la main. */\nwindow.JOUEURS_STATS=" + js + ";\n")
print(len(out), "joueurs ;", len(js) // 1024, "Ko")
