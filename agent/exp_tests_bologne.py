"""Tests 1, 2, 3, 4, 6 issus de la Coupe Davis 2026 (Bologne). Entraînement 2012-2022, test 2023+.
1 séries de défaites selon l'adversaire · 2 pression à domicile · 3 outsider sans rien à perdre
4 points importants = trait stable ? · 6 fenêtre des face-à-face et longues pauses.
Usage : python agent/exp_tests_bologne.py [atp|wta]"""
import sys
from collections import defaultdict
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from features import State, FEATURES, load_all, tourney_country, MEANS

def streak(h):
    """(défaites de suite, dont « mauvaises » = attendu > 0,5, surprise cumulée de la série)"""
    n = bad = 0; sur = 0.0
    for x in reversed(h):
        if x[1]: break
        n += 1; sur += x[2]; bad += x[2] > .5
    return n, bad, sur

def run(tour):
    d = load_all(tour); st = State(tour); rows = []
    ms, mr = MEANS[tour]
    clutch_py = defaultdict(lambda: [0, 0, 0.0, 0, 0, 0.0])   # (pid, année) -> bpf, bps, svpt-won-rate*bpf..., bpo, bpc, ...
    for r in d.itertuples(index=False):
        if r.main and r.tourney_date >= 20120101:
            day = r.mdate; a, b = r.winner_id, r.loser_id
            f, fa, fb, p = st.features(a, b, r.surf, day, r.best_of, r.round, r.tourney_level,
                                       tourney_country(r.tourney_name), r.tourney_name)
            ha = [x for x in st.hist[a] if x[0] < day]; hb = [x for x in st.hist[b] if x[0] < day]
            sa, sb = streak(ha), streak(hb)
            # 1
            f["serie_brute"] = min(sa[0], 6) - min(sb[0], 6)
            f["serie_mauvaises"] = min(sa[1], 4) - min(sb[1], 4)
            f["serie_surprise"] = sa[2] - sb[2]          # somme des probas attendues des défaites (défaites « coûteuses »)
            # 2
            x0 = f["elo"]; home = f["domicile"]; D = 1.0 if str(r.tourney_level) == "D" else 0.0
            f["elo_si_domicile"] = x0 * abs(home)   # antisymétrique (home*x0 serait symétrique = fuite)
            f["dom_x_ecart"] = home * abs(x0)
            f["dom_coupe_davis"] = home * D
            f["dom_hors_davis"] = home * (1 - D)
            # 3
            f["elo_coupe_davis"] = x0 * D
            f["elo_gros_ecart"] = x0 * (1.0 if abs(x0) > 1.4 else 0.0)   # favori > ~80 %
            # 4 : sur-performance sur les points importants, par rapport à son niveau au service / retour
            f["clutch_service"] = ((fa["bps"] - fa["spw"]) - (fb["bps"] - fb["spw"])) * 10
            f["clutch_retour"] = ((fa["bpc"] - fa["rpw"]) - (fb["bpc"] - fb["rpw"])) * 10
            # 6
            key = (a, b) if a < b else (b, a)
            def hh(yrs, same=True):
                rec = [x for x in st.h2h[key] if x[0] >= day - yrs * 365 and (x[1] == r.surf or not same)]
                wa = sum(1 for x in rec if x[2] == a); return (wa - (len(rec) - wa)) / (len(rec) + 3)
            for y in (1, 2, 5): f[f"h2h_{y}a"] = hh(y)
            f["h2h_3a_toutes"] = hh(3, False)
            la = day - ha[-1][0] if ha else 999; lb = day - hb[-1][0] if hb else 999
            for lo, hi, nm in ((45, 90, "pause_45_90"), (90, 180, "pause_90_180"), (180, 9999, "pause_180")):
                f[nm] = (lo < la <= hi) - (lo < lb <= hi)
            rows.append({"date": r.tourney_date, "level": str(r.tourney_level), "p_ref": p, **f})
        st.update(r)
        # 4 : données par joueur et par saison pour la stabilité d'une année sur l'autre
        if r.w_bpFaced == r.w_bpFaced and r.w_svpt == r.w_svpt and r.w_svpt > 0 and r.l_svpt > 0:
            yr = r.tourney_date // 10000
            for pid, bpf, bps, sw, svpt, bpo, bpc, rw, rpt in (
                (r.winner_id, r.w_bpFaced, r.w_bpSaved, r.w_1stWon + r.w_2ndWon, r.w_svpt, r.l_bpFaced, r.l_bpFaced - r.l_bpSaved, r.l_svpt - r.l_1stWon - r.l_2ndWon, r.l_svpt),
                (r.loser_id, r.l_bpFaced, r.l_bpSaved, r.l_1stWon + r.l_2ndWon, r.l_svpt, r.w_bpFaced, r.w_bpFaced - r.w_bpSaved, r.w_svpt - r.w_1stWon - r.w_2ndWon, r.w_svpt)):
                c = clutch_py[(pid, yr)]
                c[0] += bpf; c[1] += bps; c[2] += sw / svpt * bpf; c[3] += bpo; c[4] += bpc; c[5] += rw / rpt * bpo

    X = pd.DataFrame(rows)
    rng = np.random.default_rng(1); flip = rng.random(len(X)) < .5; s = np.where(flip, -1., 1.); y = (~flip).astype(int)
    tr = (X.date <= 20221231).values; te = (X.date >= 20230101).values
    base = list(FEATURES)
    def fit(cols):
        M = X[cols].values * s[:, None]
        lr = LogisticRegression(fit_intercept=False, C=.5, max_iter=3000).fit(M[tr], y[tr])
        return lr.predict_proba(M[te])[:, 1], dict(zip(cols, lr.coef_[0]))
    p0, _ = fit(base)
    out = [f"\n===== {tour.upper()} (test 2023+, n={te.sum()}) ====="]
    def line(name, cols, show):
        p, c = fit(cols); acc = ((p > .5) == (y[te] == 1)).mean(); br = ((p - y[te]) ** 2).mean()
        out.append(f"  {name:42s} précision {acc:.4f}  brier {br:.5f}  " + " ".join(f"{k}={c[k]:+.3f}" for k in show))
    line("actuel", base, ["domicile", "face_a_face", "rouille", "bp_sauvees"])
    out.append(" Test 1 — séries de défaites")
    line("+ série brute", base + ["serie_brute"], ["serie_brute"])
    line("+ défaites « mauvaises » de la série", base + ["serie_mauvaises"], ["serie_mauvaises"])
    line("+ surprise cumulée de la série", base + ["serie_surprise"], ["serie_surprise"])
    out.append(" Test 2 — domicile")
    line("Elo resserré quand un joueur est chez lui", base + ["elo_si_domicile"], ["domicile", "elo_si_domicile"])
    line("bonus domicile selon l'écart de niveau", base + ["dom_x_ecart"], ["domicile", "dom_x_ecart"])
    out.append(f"   matchs à domicile dans le test : {(X.domicile[te] != 0).sum()} (dont Coupe Davis {((X.domicile[te] != 0) & (X.level[te] == 'D')).sum()})")
    nb = [c for c in base if c != "domicile"]
    line("domicile séparé Coupe Davis / reste", nb + ["dom_coupe_davis", "dom_hors_davis"], ["dom_coupe_davis", "dom_hors_davis"])
    out.append(" Test 3 — outsider")
    line("Elo atténué en Coupe Davis", base + ["elo_coupe_davis"], ["elo", "elo_coupe_davis"])
    line("Elo atténué quand l'écart est énorme", base + ["elo_gros_ecart"], ["elo", "elo_gros_ecart"])
    # calibration des gros outsiders
    yt = y[te]; pt = p0; lv = X.level[te].values
    for nm, m in (("tous", np.ones(te.sum(), bool)), ("Coupe Davis", lv == "D"), ("Grand Chelem", lv == "G")):
        fav = np.maximum(pt, 1 - pt); won = np.where(pt > .5, yt == 1, yt == 0)
        for lo, hi in ((.75, .85), (.85, 1.0)):
            k = m & (fav > lo) & (fav <= hi)
            if k.sum() >= 20:
                out.append(f"   calibration {nm:12s} favori {int(lo*100)}-{int(hi*100)} % : annoncé {fav[k].mean():.3f}  réel {won[k].mean():.3f}  (n={k.sum()})")
    out.append(" Test 4 — points importants")
    line("+ sur-performance sur balles de break", base + ["clutch_service", "clutch_retour"], ["clutch_service", "clutch_retour"])
    # stabilité d'une saison à l'autre
    C = pd.DataFrame([(k[0], k[1], *v) for k, v in clutch_py.items()], columns=["pid", "yr", "bpf", "bps", "exps", "bpo", "bpc", "expc"])
    C["sv_res"] = (C.bps - C.exps * 0 - C.exps) / C.bpf.clip(lower=1)  # sauvées - attendu (≈ % de points gagnés au service)
    C["rt_res"] = (C.bpc - C.expc) / C.bpo.clip(lower=1)
    for col, nmin, lab in (("sv_res", "bpf", "balles de break sauvées"), ("rt_res", "bpo", "balles de break converties")):
        A = C[C[nmin] >= 60][["pid", "yr", col]]; B = A.assign(yr=A.yr - 1)
        J = A.merge(B, on=["pid", "yr"], suffixes=("", "_suiv"))
        out.append(f"   stabilité {lab:28s} corrélation saison N / N+1 = {J[col].corr(J[col + '_suiv']):+.3f}  (n={len(J)} joueurs-saisons)")
    out.append(" Test 6 — face-à-face et pauses")
    nh = [c for c in base if c != "face_a_face"]
    for k in ("h2h_1a", "h2h_2a", "h2h_5a", "h2h_3a_toutes"):
        line(f"face-à-face {k} à la place de 3 ans", nh + [k], [k])
    line("sans aucun face-à-face", nh, [])
    nr = [c for c in base if c != "rouille"]
    line("pauses par tranches au lieu de « >45 j »", nr + ["pause_45_90", "pause_90_180", "pause_180"], ["pause_45_90", "pause_90_180", "pause_180"])
    print("\n".join(out), flush=True)

for t in sys.argv[1:] or ["atp", "wta"]: run(t)
