"""Premier match du tournoi (dont têtes de série exemptées du 1er tour) : effet au-delà des critères actuels ?
Entraînement 2012-2022, test 2023+."""
import sys, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from features import State, FEATURES, load_all, tourney_country, norm

def run(tour):
    d = load_all(tour); st = State(tour); rows = []
    for r in d.itertuples(index=False):
        if r.main and r.tourney_date >= 20120101:
            f, fa, fb, p = st.features(r.winner_id, r.loser_id, r.surf, r.mdate, r.best_of, r.round, r.tourney_level,
                                       tourney_country(r.tourney_name), r.tourney_name)
            def first(pid):
                return not any(x[0] >= r.mdate - 14 and x[0] < r.mdate and norm(str(x[9])) == norm(r.tourney_name) for x in st.hist[pid])
            fa1, fb1 = first(r.winner_id), first(r.loser_id)
            f["premier_match"] = float(fa1) - float(fb1)                       # l'un débute, l'autre a déjà joué
            rows.append({"date": r.tourney_date, "round": r.round, "fa1": fa1, "fb1": fb1, "won_first": None, **f})
        st.update(r)
    X = pd.DataFrame(rows)
    rng = np.random.default_rng(1); flip = rng.random(len(X)) < .5; s = np.where(flip, -1., 1.); y = (~flip).astype(int)
    tr = (X.date <= 20221231).values; te = (X.date >= 20230101).values
    out = [f"\n{tour.upper()}"]
    asym = X.premier_match != 0
    out.append(f"  matchs où l'un débute et l'autre a déjà joué : {asym.sum()} ({asym.mean()*100:.1f} %), surtout au 2e tour")
    # taux de victoire brut de celui qui débute dans ces matchs, et ce que l'Elo prévoyait
    k = asym.values
    debutant_gagne = (X.premier_match[k] > 0).mean()
    out.append(f"  celui qui débute (souvent tête de série exemptée) gagne {debutant_gagne*100:.1f} % de ces matchs")
    for name, cols in (("actuel", list(FEATURES)), ("+ premier match du tournoi", list(FEATURES) + ["premier_match"])):
        M = X[cols].values * s[:, None]
        lr = LogisticRegression(fit_intercept=False, C=.5, max_iter=3000).fit(M[tr], y[tr])
        pp = lr.predict_proba(M[te])[:, 1]
        acc = ((pp > .5) == (y[te] == 1)); br = (pp - y[te]) ** 2
        ka = k[te]
        # calibration : victoires réelles vs attendues pour celui qui débute
        sign = np.where(X.premier_match[te] > 0, 1, -1)
        pdeb = np.where(sign[ka] > 0, np.where(y[te][ka] == 1, pp[ka], 1 - pp[ka]) * 0 + (np.where(s[te][ka] > 0, pp[ka], 1 - pp[ka])), 0)
        c = dict(zip(cols, lr.coef_[0]))
        out.append(f"  {name:28s} précision {acc.mean():.4f}  brier {br.mean():.5f}  | sur ces matchs : précision {acc[ka].mean():.4f}  brier {br[ka].mean():.5f}"
                   + (f"  coef {c['premier_match']:+.3f}" if "premier_match" in c else ""))
    # écart réel / attendu pour le débutant avec le modèle actuel
    M = X[list(FEATURES)].values * s[:, None]
    lr = LogisticRegression(fit_intercept=False, C=.5, max_iter=3000).fit(M[tr], y[tr])
    pw = 1 / (1 + np.exp(-(X[list(FEATURES)].values @ lr.coef_[0])))   # proba du vainqueur réel
    t = te & k
    deb_w = X.premier_match.values[t] > 0                      # le vainqueur réel était celui qui débutait
    p_deb = np.where(deb_w, pw[t], 1 - pw[t])
    out.append(f"  test 2023+ : le joueur qui débute gagne {deb_w.mean()*100:.1f} % pour {p_deb.mean()*100:.1f} % attendus par l'agent actuel (n={t.sum()})")
    print("\n".join(out), flush=True)

for t in sys.argv[1:] or ["atp", "wta"]: run(t)
