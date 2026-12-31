# -*- coding: utf-8 -*-
"""fit_01_structural.py - what the results alone say, before any poll is looked at.

PLAIN-LANGUAGE WALKTHROUGH
 This script estimates the starting values for the engine's structural side. It does not forecast anything.
 Everywhere, margin = strongest non-green share minus green share, and "lean" = how much greener the place is than the
 country in a presidential election (DPP share there minus DPP share nationally).
 A. CHIEF RACES 2014-2026. Explains each margin with the county's lean and whether an incumbent is standing. Then adds
    the open-seat term to see whether it earns its place.
 B. LEGISLATIVE DISTRICTS 2012-2024. The same, in two versions. "Explain" uses the presidential vote of the same day.
    "Forecast" uses only what is known beforehand (the last presidential lean, the last margin in that seat, and
    whether an incumbent is standing), which is the version the 2028 engine needs.
 C. SHAPE OF THE ERRORS. Are big surprises more common than a bell curve allows (t-distribution)? Do seats in the same
    county miss together? Do the south or the north miss as a block?
 D. THE NATIONAL LEVEL. How the average district margin has moved with the presidential and party-list results. Four
    elections only, so this is the weakest link and is labelled as such.
 E. SPLIT FIELDS AND THE TPP VOTE. What a second blue-side candidate cost the main one, and where 柯文哲's 2024 voters
    appear to have gone in the district vote. The second is an "ecological" estimate from area totals: it shows
    patterns across places, not what individual voters did.
 F. BY-ELECTIONS as an outside check on the district noise.
 G. LOCAL-TO-NATIONAL PAIRS: how little five pairs can say.
 "Leave one cycle out" (LOCO) means: fit on all elections but one, predict the one left out, repeat. It is the honest
 error. Standard errors for districts are clustered by county, for chief races by nothing (four cycles are too few).

RUN: python3 fit_01_structural.py   -> prints the report, writes data/diagnostics_structural.json"""
import json, os, warnings
import numpy as np, pandas as pd
from scipy import stats
warnings.filterwarnings("ignore")
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); R = lambda f: pd.read_csv(os.path.join(D, f)); OUT = {}
ols = lambda X, y: np.linalg.lstsq(X, y, rcond=None)[0]
def fit(z, cols, fe, cluster=None):
    """least squares with one free level per election; returns coefficients, standard errors, spread, leave-one-election-out error"""
    F = pd.get_dummies(z[fe]).astype(float); X = np.c_[z[cols].to_numpy(float), F]; y = z.margin.to_numpy(float); b = ols(X, y); r = y - X @ b
    dof = len(y) - X.shape[1]; B = np.linalg.inv(X.T @ X)
    if cluster:
        g = z[cluster].values; M = sum(np.outer(X[g == k].T @ r[g == k], X[g == k].T @ r[g == k]) for k in np.unique(g)); se = np.sqrt(np.diag(B @ M @ B))
    else: se = np.sqrt(np.diag(B) * (r @ r) / dof)
    e = []
    for k in z[fe].unique():
        tr, te = z[z[fe] != k], z[z[fe] == k]; bb = ols(np.c_[tr[cols].to_numpy(float), pd.get_dummies(tr[fe]).astype(float)], tr.margin.to_numpy(float))
        q = te.margin.to_numpy(float) - te[cols].to_numpy(float) @ bb[: len(cols)]; lv = q.mean(); e.append(pd.DataFrame(dict(k=k, name=te["nm"].values, e=q - lv, pred=te.margin.to_numpy(float) - (q - lv), act=te.margin.values)))
    e = pd.concat(e); s = dict(n=len(z), sd=float(np.sqrt(r @ r / dof)), loco_rms=float(np.sqrt((e.e ** 2).mean())), winners_right_pct=float(100 * ((e.pred < 0) == (e.act < 0)).mean()))
    s.update({c: [round(float(b[i]), 2), round(float(se[i]), 2)] for i, c in enumerate(cols)}); return s, r, e
show = lambda lab, s: print(f"  {lab:<46}", {k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items()})

# ---------------------------------------------------------------- A. chief races
c = R("chief_races.csv"); p = R("president_by_county.csv"); n = R("president_national.csv").set_index("year")
UP = {"臺北縣": "新北市", "桃園縣": "桃園市", "臺中縣": "臺中市", "臺南縣": "臺南市", "高雄縣": "高雄市"}; p["c"] = p.county.replace(UP)
q = p.groupby(["year", "c"])[["dpp_votes", "kmt_votes", "third_votes"]].sum(); sh = 100 * q.dpp_votes / q.sum(axis=1)
LAST = {2014: 2012, 2018: 2016, 2022: 2020, 2026: 2024}; c = c[c.year.isin(LAST) & c.margin.notna() & ~c.race.isin(["金門縣", "連江縣"])].copy(); c["c"] = c.race.replace(UP); c["nm"] = c.race
c["lean"] = [sh[(LAST[y], r)] - n.dpp_share[LAST[y]] for y, r in zip(c.year, c.c)]; c["ruling"] = np.where(c.president_party == "DPP", 1, -1)
print("A. chief races 2014-2026"); OUT["chief"] = {}
for lab, cols in (("lean", ["lean"]), ("lean + incumbent", ["lean", "INC"]), ("lean + incumbent + open seat", ["lean", "INC", "OPEN"])):
    s, r, e = fit(c, cols, "year"); OUT["chief"][lab] = s; show(lab, s)
    if lab == "lean + incumbent": c["r"] = r; ce = e
print("  by cycle:"); OUT["chief_by_cycle"] = {}
for y in LAST:
    z = c[c.year == y]; b = ols(np.c_[np.ones(len(z)), z.lean, z.INC, z.OPEN], z.margin); OUT["chief_by_cycle"][y] = dict(incumbent=round(b[2], 1), open_seat=round(b[3], 1)); print("   ", y, OUT["chief_by_cycle"][y])
lv = []
for y in LAST:                                       # how far off is the level when the cycle is not known in advance?
    tr, te = c[c.year != y], c[c.year == y]; f = lambda z: np.c_[np.ones(len(z)), z.ruling, z.lean, z.INC]; b = ols(f(tr), tr.margin); lv.append(float((te.margin - f(te) @ b).mean()))
OUT["chief_level_error_by_cycle"] = dict(zip(LAST, np.round(lv, 1).tolist())); OUT["chief_level_error_sd"] = float(np.std(lv, ddof=1)); print("  level error when the cycle is unseen:", OUT["chief_level_error_by_cycle"], "sd %.1f" % OUT["chief_level_error_sd"])

# ---------------------------------------------------------------- B. districts
d = R("ly_districts.csv"); d = d[d.margin.notna() & ~d.county.isin(["金門縣", "連江縣"])].copy(); d["nm"] = d.district
d["lean"] = d.pres_dpp - d.nat_pres_dpp; d["last_lean"] = d.prev_pres_dpp - d.nat_prev_pres_dpp; d["last_margin"] = d.prev_margin
print("\nB. districts 2012-2024"); OUT["district"] = {}
for lab, cols in (("explain: lean + incumbent", ["lean", "INC"]), ("explain + open seat", ["lean", "INC", "OPEN"]), ("forecast: last lean + last margin + incumbent", ["last_lean", "last_margin", "INC"]), ("forecast + open seat", ["last_lean", "last_margin", "INC", "OPEN"])):
    z = d.dropna(subset=cols); s, r, e = fit(z, cols, "year", "county"); OUT["district"][lab] = s; show(lab, s)
    if lab.startswith("explain: "): d["r"] = r
    if lab == "forecast: last lean + last margin + incumbent": fr, fe_, fz = r, e, z.assign(r=r)
print("  incumbent by year (explain):", {y: round(float(ols(np.c_[np.ones(len(z)), z.lean, z.INC], z.margin)[2]), 1) for y, z in d.groupby("year")})

# ---------------------------------------------------------------- C. error shape
print("\nC. shape of district errors (forecast version, leave-one-election-out)"); x = fe_.e.to_numpy(); OUT["district_shape"] = {}
ll = {df: float(stats.t.logpdf(x, df, 0, stats.t.fit(x, fdf=df, floc=0)[2]).sum()) for df in (3, 4, 5, 6, 8, 10, 15, 30)}; ll["normal"] = float(stats.norm.logpdf(x, 0, np.sqrt((x ** 2).mean())).sum())
print("  log-likelihood by t degrees of freedom:", {k: round(v, 1) for k, v in ll.items()}); OUT["district_shape"].update(loglik_by_df=ll, excess_kurtosis=float(stats.kurtosis(x)))
sg = OUT["district"]["forecast: last lean + last margin + incumbent"]["sd"]
for df in (5, 8, 1e6):
    sc = sg * np.sqrt((df - 2) / df) if df < 1e5 else sg; h = stats.t.ppf(.95, df) * sc; cov = float(100 * (np.abs(x) <= h).mean()); OUT["district_shape"][f"coverage90_df{df:g}"] = cov; print("  90%% interval with sd %.1f and df %g covers %.1f%% of left-out seats" % (sg, df, cov))
OUT["district_shape"]["rms_standardised"] = float(np.sqrt((x ** 2).mean()) / sg); print("  RMS of standardised misses %.2f" % OUT["district_shape"]["rms_standardised"])
def shared(z, by):
    g = z.groupby(["year", by]).r; w = ((z.r - g.transform("mean")) ** 2).sum() / (len(z) - g.ngroups); b = (g.size() * g.mean() ** 2).sum() / (g.ngroups - 1); nb = (len(z) - (g.size() ** 2).sum() / len(z)) / (g.ngroups - 1); return float(np.sqrt(max(0, (b - w) / nb))), float(np.sqrt(w))
S = {"臺南市", "高雄市", "屏東縣", "嘉義縣", "嘉義市", "雲林縣"}; N = {"臺北市", "新北市", "桃園市", "桃園縣", "基隆市", "新竹市", "新竹縣"}
for lab, z in (("forecast", fz), ("explain", d)):
    z = z.assign(region=np.where(z.county.isin(S), "south", np.where(z.county.isin(N), "north", "rest"))); a, w = shared(z, "county"); m = z.groupby(["year", "region"]).r.mean().unstack().round(1); a2, _ = shared(z, "region")
    OUT["district_shape"][lab] = dict(county_shared_sd=a, within_county_sd=w, region_shared_sd=a2, region_means={str(k): v for k, v in m.T.to_dict().items()}); print(f"  {lab}: seats in one county share a miss of sd {a:.1f} (rest {w:.1f}); whole-region shared sd {a2:.1f}; region means {m.T.to_dict()}")

# ---------------------------------------------------------------- D. national level
print("\nD. average district margin against the national result (four elections)"); L = {}
for y, z in d.groupby("year"):
    b = OUT["district"]["explain: lean + incumbent"]; L[y] = float((z.margin - b["lean"][0] * z.lean - b["INC"][0] * z.INC).mean())
t = pd.DataFrame({"level": L}); t["pres_kmt_minus_dpp"] = n.kmt_share - n.dpp_share; t["list_kmt_minus_dpp"] = n.list_kmt - n.list_dpp; print(t.round(1).to_string()); OUT["district_level"] = {str(k): v for k, v in t.round(2).T.to_dict().items()}
for k in ("pres_kmt_minus_dpp", "list_kmt_minus_dpp"): b, a = np.polyfit(t[k], t.level, 1); e = t.level - a - b * t[k]; OUT[f"level_on_{k}"] = dict(intercept=float(a), slope=float(b), resid_sd=float(np.sqrt((e ** 2).sum() / 2))); print("  level = %.1f + %.2f x %s, spread %.1f" % (a, b, k, OUT[f"level_on_{k}"]["resid_sd"]))

# ---------------------------------------------------------------- E. split fields and the TPP vote
print("\nE. split fields and where the 2024 third-candidate vote went"); lc = R("ly_candidates.csv")
BLUE = {"中國國民黨", "台灣民眾黨", "親民黨", "新黨", "無黨團結聯盟", "民國黨", "軍公教聯盟黨"}
o = lc.merge(d[["year", "district", "green_name", "nongreen_name"]], on=["year", "district"]); o = o[(o.name != o.green_name) & (o.name != o.nongreen_name)]
d["blue_split"] = d.set_index(["year", "district"]).index.map(o[o.party.isin(BLUE)].groupby(["year", "district"]).share.sum()).to_numpy(float); d["blue_split"] = d.blue_split.fillna(0)
d["tpp_ran"] = d.set_index(["year", "district"]).index.map(o[o.party == "台灣民眾黨"].groupby(["year", "district"]).share.sum()).to_numpy(float); OUT["split"] = {}
s, _, _ = fit(d, ["lean", "INC", "blue_split"], "year", "county"); OUT["split"]["all years"] = s["blue_split"]; print("  cost to the main blue candidate per point taken by another blue-side candidate, all years:", s["blue_split"])
def simple(z, y, xs, cl="county"):
    X = np.c_[np.ones(len(z)), z[xs].to_numpy(float)]; Y = z[y].to_numpy(float); b = ols(X, Y); r = Y - X @ b; B = np.linalg.inv(X.T @ X); g = z[cl].values; M = sum(np.outer(X[g == k].T @ r[g == k], X[g == k].T @ r[g == k]) for k in np.unique(g)); return {k: [round(float(v), 2), round(float(s), 2)] for k, v, s in zip(["level"] + xs, b, np.sqrt(np.diag(B @ M @ B)))}
z = d[d.year == 2024]; OUT["split"]["2024"] = simple(z, "margin", ["lean", "INC", "blue_split"])["blue_split"]; print("  2024 only:", OUT["split"]["2024"], "| TPP district candidates in 2024:", int(z.tpp_ran.notna().sum()), "average share %.1f" % z.tpp_ran.mean())
nt = z[z.blue_split < 3]; OUT["third_vote_2024"] = dict(n=len(nt), main_blue=simple(nt, "nongreen_share", ["pres_kmt", "pres_third"]), green=simple(nt, "green_share", ["pres_kmt", "pres_third"]))
print("  seats without a second blue candidate (n=%d): main blue share %s ; green share %s" % (len(nt), OUT["third_vote_2024"]["main_blue"], OUT["third_vote_2024"]["green"]))

def flows(z, y):                                                                          # the same estimate written per voter: what share of each presidential camp backed this side's district candidate
    X = z[["pres_dpp", "pres_kmt", "pres_third"]].to_numpy(float); Y = z[y].to_numpy(float); b = ols(X, Y); r = Y - X @ b; B = np.linalg.inv(X.T @ X); g = z.county.values; M = sum(np.outer(X[g == k].T @ r[g == k], X[g == k].T @ r[g == k]) for k in np.unique(g)); return {k: [round(float(v), 2), round(float(q), 2)] for k, v, q in zip(("賴清德 voters", "侯友宜 voters", "柯文哲 voters"), b, np.sqrt(np.diag(B @ M @ B)))}
OUT["third_vote_2024"]["per_voter"] = dict(to_main_blue_candidate=flows(nt, "nongreen_share"), to_green_candidate=flows(nt, "green_share")); print("  per voter:", OUT["third_vote_2024"]["per_voter"])

# ---------------------------------------------------------------- F. by-elections
b = R("ly_byelections.csv"); b = b[b.swing_from_general.notna()]; OUT["byelections"] = dict(n=len(b), mean_swing=float(b.swing_from_general.mean()), sd_swing=float(b.swing_from_general.std()), sd_without_tainan2=float(b[b.district != "臺南市2"].swing_from_general.std()), mean_turnout=float(b.turnout_pct.mean()))
s = np.where(b.president_party == "DPP", 1, -1); OUT["byelections"]["swing_against_ruling_mean"] = float((b.swing_from_general * s).mean()); OUT["byelections"]["swing_against_ruling_median"] = float(np.median(b.swing_from_general * s)); v_ = b.swing_from_general * s; w_ = v_[b.district != "臺南市2"]; OUT["byelections"].update(swing_against_ruling_sd=float(v_.std()), swing_against_ruling_mean_without_tainan2=float(w_.mean()), swing_against_ruling_sd_without_tainan2=float(w_.std())); print("\nF. by-elections 2013-2023:", {k: round(v, 1) for k, v in OUT["byelections"].items()})

# ---------------------------------------------------------------- G. local-to-national
g = R("local_national_pairs.csv"); f = g[g.pres_margin_kmt_minus_dpp.notna()]; X, Y = f.local_margin_kmt_minus_dpp.to_numpy(), f.pres_margin_kmt_minus_dpp.to_numpy(); sl, ic = np.polyfit(X, Y, 1); e = Y - ic - sl * X; s2 = (e @ e) / 3; sx = ((X - X.mean()) ** 2).sum(); x0 = float(g[g.local_cycle == "2026"].local_margin_kmt_minus_dpp.iloc[0])
pse = np.sqrt(s2 * (1 + 1 / 5 + (x0 - X.mean()) ** 2 / sx)); loo = [Y[i] - np.polyval(np.polyfit(np.delete(X, i), np.delete(Y, i), 1), X[i]) for i in range(5)]; mean_only = [Y[i] - np.delete(Y, i).mean() for i in range(5)]
OUT["pairs"] = dict(slope=float(sl), slope_se=float(np.sqrt(s2 / sx)), intercept=float(ic), resid_sd=float(np.sqrt(s2)), correlation=float(np.corrcoef(X, Y)[0, 1]), local_2026=x0, predicted_2028=float(ic + sl * x0), prediction_sd=float(pse), loco_rms_with_local=float(np.sqrt(np.mean(np.square(loo)))), loco_rms_mean_only=float(np.sqrt(np.mean(np.square(mean_only)))), loco_rms_tie=float(np.sqrt(np.mean(Y ** 2))))
print("\nG. local-to-national:", {k: round(v, 2) for k, v in OUT["pairs"].items()})
json.dump(OUT, open(os.path.join(D, "diagnostics_structural.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
