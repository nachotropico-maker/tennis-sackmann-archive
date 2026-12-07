"""Apprend les poids du modèle complet (régression logistique) et les compare à l'Elo seul.
Entraînement 2012-2022, test 2023 → aujourd'hui. Usage : python agent/fit.py  (écrit agent/data/poids.json)"""
import json, os, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from features import build, FEATURES, LABELS
from engine import DATA

out = {}
for tour in ["atp", "wta"]:
    st, X = build(tour)
    rng = np.random.default_rng(1)
    flip = rng.random(len(X)) < 0.5
    sign = np.where(flip, -1.0, 1.0)
    M = X[FEATURES].values * sign[:, None]
    y = (~flip).astype(int)
    tr = (X.date >= 20120101).values & (X.date <= 20221231).values
    te = (X.date >= 20230101).values
    full = LogisticRegression(fit_intercept=False, C=0.5, max_iter=2000).fit(M[tr], y[tr])
    base = LogisticRegression(fit_intercept=False, max_iter=2000).fit(M[tr][:, :1], y[tr])
    pf, pb = full.predict_proba(M[te])[:, 1], base.predict_proba(M[te][:, :1])[:, 1]
    res = lambda p: {"precision": round(float(((p > .5) == (y[te] == 1)).mean()), 4),
                     "brier": round(float(((p - y[te]) ** 2).mean()), 4)}
    # impact moyen de chaque critère (en points de %), sur le test
    coef = dict(zip(FEATURES, full.coef_[0]))
    imp = {}
    for i, f in enumerate(FEATURES):
        M2 = M[te].copy(); M2[:, i] = 0
        imp[f] = round(float(np.mean(np.abs(pf - full.predict_proba(M2)[:, 1]))) * 100, 2)
    d26 = (X.date[te] >= 20260101).values; gs = (X.level[te] == "G").values
    sub = lambda p, msk: round(float(((p[msk] > .5) == (y[te][msk] == 1)).mean()), 4)
    extra = {"complet_2026": sub(pf, d26), "elo_2026": sub(pb, d26), "complet_gc": sub(pf, gs), "elo_gc": sub(pb, gs),
             "n_2026": int(d26.sum())}
    # Calibration (07/12) : la WTA sous-estimait ses favoris, l'ATP les surestimait légèrement.
    # p' = sigmoïde(a × logit(p)), a appris sur 2023-2024, vérifié sur 2025-2026, puis réappris sur tout 2023+.
    zt = M[te] @ full.coef_[0]; yt = y[te]; dt = X.date[te].values
    def fit_a(msk):
        from scipy.optimize import minimize_scalar
        f = lambda a: float(np.mean(np.logaddexp(0, -a * zt[msk]) * yt[msk] + np.logaddexp(0, a * zt[msk]) * (1 - yt[msk])))
        return float(minimize_scalar(f, bounds=(0.5, 2.0), method="bounded").x)
    a1 = fit_a(dt <= 20241231); v = dt >= 20250101
    sg = lambda q: 1 / (1 + np.exp(-q))
    br0 = float(np.mean((sg(zt[v]) - yt[v]) ** 2)); br1 = float(np.mean((sg(a1 * zt[v]) - yt[v]) ** 2))
    fav = lambda pp: np.maximum(pp, 1 - pp); won = lambda pp: np.where(pp > .5, yt[v] == 1, yt[v] == 0)
    cal = {}
    for nm, pp in (("avant", sg(zt[v])), ("apres", sg(a1 * zt[v]))):
        k = fav(pp) > .75
        cal[nm] = {"annonce": round(float(fav(pp)[k].mean()), 3), "reel": round(float(won(pp)[k].mean()), 3), "n": int(k.sum())}
    a = fit_a(np.ones(len(zt), bool))
    extra["calibration"] = round(a, 3)
    print(tour.upper(), f"calibration a={a1:.3f} (2023-24) -> Brier 2025-26 {br0:.5f} -> {br1:.5f} ; favoris >75 % {cal}")
    print(tour.upper(), extra)
    out[tour] = {**extra, "coef": {k: round(float(v), 4) for k, v in coef.items()},
                 "elo_seul": res(pb), "complet": res(pf), "n_test": int(te.sum()),
                 "impact_moyen_pts": imp}
    print(tour.upper(), "Elo seul", res(pb), "| complet", res(pf), "| n_test", int(te.sum()))
    for f in sorted(FEATURES, key=lambda f: -imp[f]):
        print(f"   {LABELS[f]:45s} poids {coef[f]:+.3f}   impact moyen {imp[f]:.2f} pts")
json.dump(out, open(os.path.join(DATA, "poids.json"), "w"), ensure_ascii=False, indent=1)
