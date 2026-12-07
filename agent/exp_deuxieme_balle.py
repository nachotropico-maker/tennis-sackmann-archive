"""Test 5 : la 2e balle (solidité de sa 2e, retour sur la 2e adverse) et la 1re (% de 1res, points gagnés derrière,
retour sur la 1re adverse) prédisent-elles mieux que le service / retour globaux ? Entraînement 2012-2022, test 2023+.
Usage : python agent/exp_deuxieme_balle.py [atp|wta]"""
import sys
from collections import defaultdict, deque
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from features import State, FEATURES, load_all, tourney_country

PRIOR = {"atp": dict(fsp=.62, s1=.73, s2=.51, r1=.27, r2=.49), "wta": dict(fsp=.62, s1=.64, s2=.45, r1=.36, r2=.55)}

class S5(State):
    def __init__(self, tour):
        super().__init__(tour); self.sv2 = defaultdict(lambda: deque(maxlen=120))

    def split(self, pid, day):
        P = PRIOR[self.tour]
        sv = [x for x in self.sv2[pid] if day - 365 <= x[0] < day]
        t = np.sum([x[1:] for x in sv], axis=0) if sv else np.zeros(9)
        svpt, in1, w1, w2, osvpt, oin1, ow1, ow2, df = t
        k = 150
        return {"fsp": (in1 + k * P["fsp"]) / (svpt + k),
                "s1": (w1 + k * P["s1"]) / (in1 + k),
                "s2": (w2 + k * P["s2"]) / (svpt - in1 + k),
                "r1": (oin1 - ow1 + k * P["r1"]) / (oin1 + k),
                "r2": (osvpt - oin1 - ow2 + k * P["r2"]) / (osvpt - oin1 + k),
                "df": (df + k * .09) / (svpt - in1 + k)}

    def update(self, r):
        day = r.mdate
        v = [r.w_svpt, r.w_1stIn, r.w_1stWon, r.w_2ndWon, r.l_svpt, r.l_1stIn, r.l_1stWon, r.l_2ndWon, r.w_df, r.l_df]
        if all(x == x for x in v) and r.w_svpt > 0 and r.l_svpt > 0:
            self.sv2[r.winner_id].append((day, r.w_svpt, r.w_1stIn, r.w_1stWon, r.w_2ndWon, r.l_svpt, r.l_1stIn, r.l_1stWon, r.l_2ndWon, r.w_df))
            self.sv2[r.loser_id].append((day, r.l_svpt, r.l_1stIn, r.l_1stWon, r.l_2ndWon, r.w_svpt, r.w_1stIn, r.w_1stWon, r.w_2ndWon, r.l_df))
        super().update(r)

def run(tour):
    d = load_all(tour); st = S5(tour); rows = []
    for r in d.itertuples(index=False):
        if r.main and r.tourney_date >= 20120101:
            f, fa, fb, p = st.features(r.winner_id, r.loser_id, r.surf, r.mdate, r.best_of, r.round,
                                       r.tourney_level, tourney_country(r.tourney_name), r.tourney_name)
            a, b = st.split(r.winner_id, r.mdate), st.split(r.loser_id, r.mdate)
            for k in a: f["x_" + k] = (a[k] - b[k]) * 10
            # duels croisés : ma 2e contre son retour sur 2e, etc.
            f["x_duel2"] = ((a["s2"] - b["r2"]) - (b["s2"] - a["r2"])) * 10
            f["x_duel1"] = ((a["s1"] - b["r1"]) - (b["s1"] - a["r1"])) * 10
            rows.append({"date": r.tourney_date, "surf": r.surf, **f})
        st.update(r)
    X = pd.DataFrame(rows)
    rng = np.random.default_rng(1); flip = rng.random(len(X)) < .5; s = np.where(flip, -1., 1.); y = (~flip).astype(int)
    tr = (X.date <= 20221231).values; te = (X.date >= 20230101).values
    base = list(FEATURES); sans = [c for c in base if c not in ("service", "retour")]
    split = ["x_fsp", "x_s1", "x_s2", "x_r1", "x_r2"]
    V = {"actuel (service + retour globaux)": base,
         "+ 2e balle et retour sur 2e": base + ["x_s2", "x_r2"],
         "+ détail complet 1re/2e": base + split + ["x_df"],
         "détail 1re/2e À LA PLACE du global": sans + split + ["x_df"],
         "+ duels croisés (ma 2e vs son retour)": base + ["x_duel1", "x_duel2"]}
    print(f"\n{tour.upper()}  (test 2023+, n={te.sum()})")
    for k, cols in V.items():
        M = X[cols].values * s[:, None]
        lr = LogisticRegression(fit_intercept=False, C=.5, max_iter=3000).fit(M[tr], y[tr])
        p = lr.predict_proba(M[te])[:, 1]
        acc = ((p > .5) == (y[te] == 1)); br = (p - y[te]) ** 2
        hard = (X.surf[te] == "Hard").values
        c = dict(zip(cols, lr.coef_[0]))
        show = {k2: round(v, 3) for k2, v in c.items() if k2.startswith("x_") or k2 in ("service", "retour")}
        print(f"  {k:40s} précision {acc.mean():.4f} (dur {acc[hard].mean():.4f})  brier {br.mean():.5f}  {show}")

for t in sys.argv[1:] or ["atp", "wta"]: run(t)
