"""% de bons pronos de l'agent, joueur par joueur (onglet « Joueurs » de la page).
Chaque match du circuit principal depuis 2024 est prédit par le modèle entraîné sur 2012-2022 seulement (il ne connaît
pas ces résultats). Un bon prono = le favori de l'agent a gagné.
Joueurs : les 120 premiers du classement Elo de chaque circuit (comme l'onglet « Classements Elo »).
Usage : python agent/stats_joueurs.py   -> agent/data/stats_joueurs.json + agent/page/joueurs.js (chargé par la page)"""
import json, os, re, unicodedata
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from features import State, FEATURES, load_all, tourney_country, parse_score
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

def categorie(niveau, tournoi, annee, tour, main=True):
    t0 = str(tournoi).lower()
    if "next gen" in t0 or "nextgen" in t0: return "Next Gen Finals"
    if niveau == "C": return "Challenger"
    if not main: return "Qualifications"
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

# Joueurs suivis AVEC leurs matchs Challenger et qualifications (Next Gen ATP Finals 2026, demande du 08/12).
AVEC_CHALLENGERS = {"atp": ["Martin Landaluce", "Moise Kouame", "Rei Sakamoto", "Federico Cina", "Darwin Blanch",
                            "Jan Kumstat", "Joel Schwaerzler", "Pierluigi Basile"], "wta": []}

def predictions(tour):
    d = load_all(tour); st = State(tour); rows = []
    extra = set(AVEC_CHALLENGERS.get(tour, []))
    for r in d.itertuples(index=False):
        if (r.main and r.tourney_date >= 20120101) or (r.tourney_date >= DEPUIS and (r.winner_name in extra or r.loser_name in extra)):
            f, _, _, _ = st.features(r.winner_id, r.loser_id, r.surf, r.mdate, r.best_of, r.round, r.tourney_level,
                                     tourney_country(r.tourney_name), r.tourney_name)
            rows.append({"date": int(r.tourney_date), "tournoi": r.tourney_name, "niveau": str(r.tourney_level), "surface": r.surf,
                         "tour_tab": r.round, "score": r.score, "gagnant": r.winner_name, "perdant": r.loser_name, "main": bool(r.main),
                         "best_of": r.best_of, "w_rank": r.winner_rank, "l_rank": r.loser_rank, "jour": int(r.mdate), "minutes": r.minutes,
                         **{c: getattr(r, c) for c in STATS}, **f})
        st.update(r)
    X = pd.DataFrame(rows)
    rng = np.random.default_rng(1); flip = rng.random(len(X)) < .5; s = np.where(flip, -1., 1.); y = (~flip).astype(int)
    tr = ((X.date <= 20221231) & X.main).values
    lr = LogisticRegression(fit_intercept=False, C=.5, max_iter=3000).fit((X[FEATURES].values * s[:, None])[tr], y[tr])
    X["p_gagnant"] = 1 / (1 + np.exp(-(X[FEATURES].values @ lr.coef_[0])))
    return X[X.date >= DEPUIS]

STATS = [f"{s}_{c}" for s in ("w", "l") for c in ("ace", "df", "svpt", "1stIn", "1stWon", "2ndWon", "bpSaved", "bpFaced")]
# Service / retour : [matchs avec stats, % 1res, pts 1re, pts 2e, aces, doubles fautes, retour 1re, retour 2e, BP sauvées, BP converties, pts service, pts retour]
SV_LABELS = ["matchs_stats", "premieres", "pts_1re", "pts_2e", "aces", "doubles_fautes", "retour_1re", "retour_2e",
             "bp_sauvees", "bp_converties", "pts_service", "pts_retour"]

def cotes(m):
    """Colonnes « joueur » (j_) et « adversaire » (o_) à partir des colonnes vainqueur / perdant."""
    out = {}
    for c in ("ace", "df", "svpt", "1stIn", "1stWon", "2ndWon", "bpSaved", "bpFaced", "rank"):
        out["j_" + c] = np.where(m.victoire, m["w_" + c], m["l_" + c])
        out["o_" + c] = np.where(m.victoire, m["l_" + c], m["w_" + c])
    return m.assign(**out)

def service(x):
    x = x.dropna(subset=["j_svpt", "o_svpt", "j_1stIn", "o_1stIn"])
    x = x[(x.j_svpt > 0) & (x.o_svpt > 0)]
    if len(x) < 3: return None
    S = x.sum(numeric_only=True)
    sv2, o2 = S.j_svpt - S.j_1stIn, S.o_svpt - S.o_1stIn
    pc = lambda a, b: round(float(a) / float(b) * 100, 1) if b else None
    return [int(len(x)), pc(S.j_1stIn, S.j_svpt), pc(S.j_1stWon, S.j_1stIn), pc(S.j_2ndWon, sv2), pc(S.j_ace, S.j_svpt),
            pc(S.j_df, S.j_svpt), pc(S.o_1stIn - S.o_1stWon, S.o_1stIn), pc(o2 - S.o_2ndWon, o2), pc(S.j_bpSaved, S.j_bpFaced),
            pc(S.o_bpFaced - S.o_bpSaved, S.o_bpFaced), pc(S.j_1stWon + S.j_2ndWon, S.j_svpt),
            pc(S.o_svpt - S.o_1stWon - S.o_2ndWon, S.o_svpt)]

def service_par_surface(x):
    d = {"Toutes": service(x)}
    for sf in ("Dur", "Terre battue", "Gazon"):
        d[sf] = service(x[x.surf == sf])
    return {k: v for k, v in d.items() if v}

TRANCHES = [(10, "Top 10"), (50, "11e à 50e"), (100, "51e à 100e"), (10**6, "Au-delà de la 100e place")]

def tranche(r):
    if r != r or not r: return "Classement inconnu"
    for lim, nom in TRANCHES:
        if r <= lim: return nom

def moments(x):
    """Tie-breaks, sets décisifs, balles de break : [tb gagnés, tb perdus, sets décisifs gagnés, perdus,
    BP sauvées, BP subies, BP converties, BP obtenues]."""
    tbw = tbl = dw = dl = 0
    for q in x.itertuples():
        _, a, b, dec, ret = parse_score(q.score, q.best_of)
        if ret: continue
        if q.victoire: tbw += a; tbl += b; dw += bool(dec)
        else: tbw += b; tbl += a; dl += bool(dec)
    y = x.dropna(subset=["j_bpFaced", "o_bpFaced"])
    return [int(tbw), int(tbl), int(dw), int(dl), int(y.j_bpSaved.sum()), int(y.j_bpFaced.sum()),
            int((y.o_bpFaced - y.o_bpSaved).sum()), int(y.o_bpFaced.sum())]

def adversaires(x):
    """Bilan selon le classement ATP / WTA de l'adversaire le jour du match, et surprises."""
    rows = []
    for _, nom in TRANCHES + [(0, "Classement inconnu")]:
        g = x[x.tranche_adv == nom]
        if len(g): rows.append({"nom": nom, "matchs": int(len(g)), "pct_bons": round(g.victoire.mean() * 100, 1),
                                "bilan": f"{int(g.victoire.sum())}-{int(len(g) - g.victoire.sum())}",
                                "ecart": round(float(g.victoire.sum() - g.p_joueur.sum()), 1)})
    k = x.dropna(subset=["j_rank", "o_rank"])
    moins = k[k.o_rank > k.j_rank]; mieux = k[k.o_rank < k.j_rank]
    return rows, [int((~moins.victoire).sum()), int(len(moins)), int(mieux.victoire.sum()), int(len(mieux))]

FIN = {"QF", "SF", "F"}

def premier_set(score):
    """+1 si le vainqueur du match a gagné le 1er set, -1 s'il l'a perdu, 0 si inconnu."""
    t = str(score).split()
    if not t: return 0
    m = re.match(r"(\d+)-(\d+)", t[0])
    if not m: return 0
    a, b = int(m.group(1)), int(m.group(2))
    if max(a, b) < 6 or a == b: return 0   # set non terminé (abandon)
    return 1 if a > b else -1

def match_long(q):
    _, _, _, dec, ret = parse_score(q.score, q.best_of)
    lim = 240 if q.best_of == 5 else 150
    return bool(dec) or (q.minutes == q.minutes and q.minutes >= lim)

def contexte(m):
    """Colonnes : match précédent du joueur dans le même tournoi (long ou non), fin de tournoi, 1er set."""
    m = m.sort_values(["jour", "date"]).copy()
    prev_long, prev_court, premier = [], [], []
    last = None
    for q in m.itertuples():
        same = last is not None and last.tournoi == q.tournoi and last.date == q.date and 0 <= q.jour - last.jour <= 2
        prev_long.append(same and match_long(last)); prev_court.append(same and not match_long(last)); premier.append(not same)
        last = q
    m["apres_long"] = prev_long; m["apres_court"] = prev_court
    m["premier_match"] = premier   # 1er match du joueur dans le tournoi, même au 2e tour (tête de série exemptée)
    m["fin_tournoi"] = m.tour_tab.isin(FIN)
    ps = m.score.map(premier_set)
    m["set1"] = np.where(ps == 0, 0, np.where(m.victoire, ps, -ps))   # +1 : le joueur a gagné le 1er set
    return m

def physique(x):
    rows = []
    for nom, k in (("Le lendemain d'un match long", x.apres_long), ("Le lendemain d'un match rapide", x.apres_court),
                   ("Premier match du tournoi (exemptés compris)", x.premier_match),
                   ("Matchs suivants, avant les quarts", ~x.premier_match & ~x.fin_tournoi),
                   ("Quarts de finale et après", x.fin_tournoi)):
        g = x[k]
        if len(g): rows.append({"nom": nom, "matchs": int(len(g)), "pct_bons": round(g.victoire.mean() * 100, 1),
                                "bilan": f"{int(g.victoire.sum())}-{int(len(g) - g.victoire.sum())}",
                                "ecart": round(float(g.victoire.sum() - g.p_joueur.sum()), 1)})
    longs = x[[match_long(q) for q in x.itertuples()]]
    if len(longs): rows.append({"nom": "Matchs longs (set décisif ou plus de 2 h 30)", "matchs": int(len(longs)),
                                "pct_bons": round(longs.victoire.mean() * 100, 1),
                                "bilan": f"{int(longs.victoire.sum())}-{int(len(longs) - longs.victoire.sum())}",
                                "ecart": round(float(longs.victoire.sum() - longs.p_joueur.sum()), 1)})
    return rows

def premier_par_categorie(x):
    """Premier match du tournoi, par catégorie (ATP 250 / 500 / Masters 1000 / Grand Chelem…)."""
    g = x[x.premier_match]
    if g.empty: return []
    out = []
    for nom, h in g.groupby("categorie"):
        out.append({"nom": nom, "matchs": int(len(h)), "pct_bons": round(h.victoire.mean() * 100, 1),
                    "bilan": f"{int(h.victoire.sum())}-{int(len(h) - h.victoire.sum())}",
                    "ecart": round(float(h.victoire.sum() - h.p_joueur.sum()), 1)})
    ordre = ["Grand Chelem", "Masters 1000", "WTA 1000", "ATP 500", "WTA 500", "ATP 250", "WTA 250"]
    return sorted(out, key=lambda r: (ordre.index(r["nom"]) if r["nom"] in ordre else 99, -r["matchs"]))

def retournements(x):
    """[victoires après avoir perdu le 1er set, matchs où il a perdu le 1er set,
        défaites après avoir gagné le 1er set, matchs où il a gagné le 1er set]"""
    p, g = x[x.set1 == -1], x[x.set1 == 1]
    return [int(p.victoire.sum()), int(len(p)), int((~g.victoire).sum()), int(len(g))]

def bloc(m, key):
    g = m.groupby(key, sort=False).agg(matchs=("bon", "size"), bons=("bon", "sum"), victoires=("victoire", "sum"),
                                       attendu=("p_joueur", "sum")).reset_index()
    g = g.sort_values("matchs", ascending=False)
    return [{"nom": str(r[key]), "matchs": int(r.matchs), "pct_bons": round(r.bons / r.matchs * 100, 1),
             "bilan": f"{int(r.victoires)}-{int(r.matchs - r.victoires)}",
             "ecart": round(float(r.victoires - r.attendu), 1)} for _, r in g.iterrows()]

out = []
for tour in ["atp", "wta"]:
    noms = joueurs(tour)
    extra = AVEC_CHALLENGERS.get(tour, [])
    rangs = {n: r for r, n in noms}
    noms = noms + [(None, n) for n in extra if n not in rangs]
    PA = predictions(tour)
    P = PA[PA.main]
    moy = round(float((P.p_gagnant > .5).mean() * 100), 1)
    ps = P.score.map(premier_set); moy_remontee = round(float((ps == -1).sum() / (ps != 0).sum() * 100), 1)
    Pc = P.assign(victoire=True, surf=P.surface.map(SURF).fillna("Autre"))
    moy_service = service_par_surface(cotes(Pc))   # moyenne d'un joueur du circuit (vainqueurs et perdants confondus)
    Pl = P.assign(victoire=False, surf=P.surface.map(SURF).fillna("Autre"))
    ml = service_par_surface(cotes(Pl))
    moy_service = {k: [round((a + b) / 2, 1) if a is not None and b is not None else None for a, b in zip(moy_service[k], ml[k])] for k in moy_service}
    for rang, j in noms:
        src = PA if j in extra else P
        m = src[(src.gagnant == j) | (src.perdant == j)].copy()
        if m.empty:
            continue
        m["victoire"] = m.gagnant == j
        m["p_joueur"] = m.p_gagnant.where(m.victoire, 1 - m.p_gagnant)
        m["bon"] = m.p_gagnant > .5
        m["annee"] = (m.date // 10000).astype(str)
        m["categorie"] = [categorie(n, t, d // 10000, tour, mn) for n, t, d, mn in zip(m.niveau, m.tournoi, m.date, m.main)]
        m["tournoi"] = m.tournoi.map(lambda t: nom_tournoi(t, tour))
        m["surf"] = m.surface.map(SURF).fillna("Autre")
        m["adversaire"] = m.perdant.where(m.victoire, m.gagnant)
        m = cotes(m)
        m["tranche_adv"] = m.o_rank.map(tranche)
        m = contexte(m)
        def chiffres(x):
            fav = x.p_joueur > .5
            return {"matchs": int(len(x)), "pct_bons": round(x.bon.mean() * 100, 1),
                    "pct_victoires": round(x.victoire.mean() * 100, 1), "pct_favori": round(fav.mean() * 100, 1),
                    "bons_quand_favori": round(x[fav].victoire.mean() * 100, 1) if fav.any() else None,
                    "bons_quand_outsider": round((~x[~fav].victoire).mean() * 100, 1) if (~fav).any() else None,
                    "victoires": int(x.victoire.sum()), "attendues": round(float(x.p_joueur.sum()), 1),
                    "service": service_par_surface(x), "moments": moments(x),
                    **dict(zip(("adversaires", "surprises"), adversaires(x))),
                    "physique": physique(x), "premier_cat": premier_par_categorie(x), "retournements": retournements(x)}
        def rates(x, n):
            r = x[~x.bon].assign(ecart=lambda z: (z.p_gagnant - .5).abs()).sort_values("ecart", ascending=False).head(n)
            return [{"date": int(q.date), "tournoi": q.tournoi, "tour": q.tour_tab, "adversaire": q.adversaire,
                     "victoire": bool(q.victoire), "score": str(q.score), "proba_joueur": round(float(q.p_joueur) * 100)} for q in r.itertuples()]
        annees = {a: {**chiffres(x), "surfaces": bloc(x, "surf"), "categories": bloc(x, "categorie"),
                      "tournois": bloc(x, "tournoi"), "plus_gros_rates": rates(x, 3)} for a, x in m.groupby("annee")}
        rate = m[~m.bon].assign(ecart=lambda x: (x.p_gagnant - .5).abs()).sort_values("ecart", ascending=False).head(5)
        out.append({
            "id": slug(j), "nom": j, "rang_elo": rang, "challengers": j in extra, "circuit": tour.upper(), "depuis": DEPUIS,
            "moyenne_circuit": moy, "moyenne_service": moy_service, "moyenne_remontee": moy_remontee, "matchs": int(len(m)), "pct_bons": round(m.bon.mean() * 100, 1),
            "pct_victoires": round(m.victoire.mean() * 100, 1), "pct_favori": round((m.p_joueur > .5).mean() * 100, 1),
            "bons_quand_favori": round(m[m.p_joueur > .5].victoire.mean() * 100, 1) if (m.p_joueur > .5).any() else None,
            "bons_quand_outsider": round((~m[m.p_joueur <= .5].victoire).mean() * 100, 1) if (m.p_joueur <= .5).any() else None,
            "saisons": sorted(bloc(m, "annee"), key=lambda x: x["nom"]),
            "surfaces": bloc(m, "surf"), "categories": bloc(m, "categorie"), "tournois": bloc(m, "tournoi"),
            "annees": annees, **{k: v for k, v in chiffres(m).items() if k in ("victoires", "attendues", "service", "moments", "adversaires", "surprises", "physique", "premier_cat", "retournements")},
            "plus_gros_rates": [{"date": int(r.date), "tournoi": r.tournoi, "tour": r.tour_tab, "adversaire": r.adversaire,
                                 "victoire": bool(r.victoire), "score": str(r.score),
                                 "proba_joueur": round(float(r.p_joueur) * 100)} for r in rate.itertuples()],
        })
out.sort(key=lambda x: -x["pct_bons"])
json.dump(out, open(os.path.join(DATA, "stats_joueurs.json"), "w"), ensure_ascii=False, indent=1)
# Version compacte pour la page : listes [nom, matchs, %, bilan], tournois joués au moins 2 fois (25 au plus)
def compact(x, min_tn=2, max_tn=25):
    y = dict(x)
    for k in ("saisons", "surfaces", "categories", "tournois", "adversaires", "physique", "premier_cat"):
        if k not in x: continue
        rows = x[k] if k != "tournois" else [r for r in x[k] if r["matchs"] >= min_tn][:max_tn]
        y[k] = [[r["nom"], r["matchs"], r["pct_bons"], r["bilan"], r.get("ecart")] for r in rows]
    y["plus_gros_rates"] = [[r["date"], r["tournoi"], r["tour"], r["adversaire"], int(r["victoire"]), r["score"], r["proba_joueur"]]
                            for r in x["plus_gros_rates"]]
    y.pop("moyenne_service", None) if "moyenne_service" not in x else None
    if "annees" in x:   # sur une saison, on garde tous les tournois joués (15 au plus)
        y["annees"] = {a: compact(v, 1, 15) for a, v in x["annees"].items()}
    return y
js = json.dumps([compact(x) for x in out], ensure_ascii=False, separators=(",", ":"))
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page", "joueurs.js"), "w").write(
    "/* Généré par agent/stats_joueurs.py — ne pas modifier à la main. */\nwindow.JOUEURS_STATS=" + js + ";\n")
print(len(out), "joueurs ;", len(js) // 1024, "Ko")
