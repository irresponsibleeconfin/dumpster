# -*- coding: utf-8 -*-
"""engine_fits.py - the estimates the 2028 engine needs beyond fit_01 to fit_04. A helper: fit_05 and the validation use it.

PLAIN-LANGUAGE WALKTHROUGH
 Every function takes an optional "leave" (a year to leave out), so that the validation can rebuild each number without
 the election it is about to replay. Nothing here prints or saves anything.
   districts()     the district rule of step 6: margin explained by the last presidential lean, the last margin and the
                   incumbent. Returns the three coefficients, how their errors move together (clustered by county, as in
                   fit_01), and the county and own parts of the error.
   level()         the link of step 5: average district margin against the presidential gap, five elections.
   houses()        each polling house's lean against the other media houses in the same race, 2022 onwards, and the typical
                   size of its misses against the official result.
   transfers()     the joint-ticket shares a and b from the 2023 polls that asked both questions, read as the engine reads
                   polls: leads as printed, the TPP's share among those who chose.
   final_polls()   the average of the media houses' final presidential polls and how far it missed.
   list_gap()      party-list gap minus presidential gap."""
import json, os
import numpy as np, pandas as pd
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); R = lambda f: pd.read_csv(os.path.join(D, f)); rms = lambda v: float(np.sqrt(np.mean(np.square(np.asarray(v, float)))))
ISL = ["金門縣", "連江縣"]; COLS = ["last_lean", "last_margin", "INC"]; DPP = "民主進步黨"; ELECTIONS = [2012, 2016, 2020, 2024]

def district_table():
    d = R("ly_districts.csv"); d = d[d.margin.notna() & ~d.county.isin(ISL)].copy(); d["last_lean"] = d.prev_pres_dpp - d.nat_prev_pres_dpp; d["last_margin"] = d.prev_margin; return d.dropna(subset=COLS)

def districts(leave=None):
    z = district_table(); z = z[z.year != leave]; F = pd.get_dummies(z.year).astype(float); X = np.c_[z[COLS].to_numpy(float), F]; y = z.margin.to_numpy(float); b = np.linalg.lstsq(X, y, rcond=None)[0]; r = y - X @ b
    B = np.linalg.inv(X.T @ X); g = z.county.values; M = sum(np.outer(X[g == k].T @ r[g == k], X[g == k].T @ r[g == k]) for k in np.unique(g)); V = (B @ M @ B)[:3, :3]; se = np.sqrt(np.diag(V)); C = V / np.outer(se, se)
    q = z.assign(r=r).groupby(["year", "county"]).r; w = ((r - q.transform("mean").to_numpy()) ** 2).sum() / (len(z) - q.ngroups); b2 = (q.size() * q.mean() ** 2).sum() / (q.ngroups - 1); nb = (len(z) - (q.size() ** 2).sum() / len(z)) / (q.ngroups - 1)
    return dict(n=len(z), coef=b[:3].tolist(), se=se.tolist(), corr=dict(lean_margin=float(C[0, 1]), lean_incumbent=float(C[0, 2]), margin_incumbent=float(C[1, 2])), sd=float(np.sqrt(r @ r / (len(y) - X.shape[1]))), county_share=float(np.sqrt(max(0, (b2 - w) / nb))), own_error=float(np.sqrt(w)))

def level_table():
    n = R("president_national.csv").set_index("year"); d = R("ly_districts.csv"); lc = R("ly_candidates.csv"); g = d[~d.county.isin(ISL) & d.margin.notna()].groupby("year").margin.mean(); q = lc[(lc.year == 2008) & ~lc.county.isin(ISL)]
    g.loc[2008] = float((q[q.party != DPP].groupby("district").share.max() - q[q.party == DPP].set_index("district").share).dropna().mean()); t = pd.DataFrame({"districts": g.sort_index()}); t["president"] = n.kmt_share - n.dpp_share; t["party_list"] = n.list_kmt - n.list_dpp; return t

def level(leave=None):
    t = level_table(); t = t[t.index != leave]; x, y = t.president.to_numpy(), t.districts.to_numpy(); n = len(t); b, a = np.polyfit(x, y, 1); e = y - a - b * x; s = float(np.sqrt((e @ e) / (n - 2))); sx = ((x - x.mean()) ** 2).sum()
    loo = [y[i] - np.polyval(np.polyfit(np.delete(x, i), np.delete(y, i), 1), x[i]) for i in range(n)]
    return dict(n=n, constant=float(a), slope=float(b), se_constant=s * float(np.sqrt(1 / n + x.mean() ** 2 / sx)), se_slope=s / float(np.sqrt(sx)), corr=float(-x.mean() / np.sqrt(sx / n + x.mean() ** 2)), spread=s, left_out_error=rms(loo))

def houses(before=None, since=2022):
    """lean + = read bluer than the other media houses in the same race. own_record = typical miss against the official result, for houses with three or more scored races. before = only races held before this year"""
    p = R("polls.csv"); f = p[(p.contest == "green_v_nongreen") & (p.use_in_fit == 1) & p.level.isin(["chief", "president"])].copy(); f = f[f.year >= since]; f = f if before is None else f[f.year < before]; k = ["year", "level", "race"]
    m = f[f.sponsor_class == "media"].groupby(k).miss_raw.agg(["mean", "size"]).reset_index(); f = f.merge(m, on=k, how="left"); own = f.sponsor_class == "media"
    f["peers"] = np.where(own & (f["size"] > 1), (f["mean"] * f["size"] - f.miss_raw) / (f["size"] - 1), np.where(own, np.nan, f["mean"])); f["lean"] = f.peers - f.miss_raw; f = f[f.sponsor_class.isin(["media", "association"])]; out = []
    for h, z in f.groupby("house"):
        q = z.lean.dropna(); n = len(q); out.append(dict(house=h, sponsor_class=z.sponsor_class.iloc[-1], elections="|".join(str(y) for y in sorted(z.year.unique())), scored_races=len(z), own_record=rms(z.miss_raw) if len(z) >= 3 else np.nan, races_with_peers=n, lean=float(q.mean()) if n else np.nan, lean_used=float(q.mean() * n / (n + 1)) if n else 0.0))
    return pd.DataFrame(out).sort_values(["scored_races", "house"], ascending=[False, True]).reset_index(drop=True)

def transfers(stay=0.80, which=("KMT-led", "either order")):
    """a minus b on the engine's own terms: leads as printed, the TPP's share counted among those who chose. The polls cannot say how many TPP voters would stay home, so a + b is given
    (stay). Each survey counts once, each house counts once; which = the orders of names on the ticket to use."""
    j = R("joint_ticket_pairs_input.csv"); j = j[(j.used == 1) | (j.scenario == "no TPP ticket")].copy(); j["S"] = j.kmt_alone - j.dpp_alone; j["T"] = 100 * j.tpp_alone / (j.dpp_alone + j.kmt_alone + j.tpp_alone + j.kuo_alone.fillna(0)); j["M"] = j.joint_pct - j.dpp_joint
    j["a_minus_b"] = (j.M * (100 - j["T"] + stay * j["T"]) / 100 - j.S) / j["T"]; j["when"] = j.field_end.fillna(j.published); z = j[j.scenario.isin(which)]; s = z.groupby(["house", "when"]).a_minus_b.mean().reset_index(); h = s.groupby("house").a_minus_b.mean(); m = float(h.mean())
    return j, s, h, dict(houses=len(h), surveys=len(s), a_plus_b=stay, a_minus_b=m, a=(stay + m) / 2, b=(stay - m) / 2, house_sd=float(h.std(ddof=1)), lowest=float(s.a_minus_b.min()), highest=float(s.a_minus_b.max()))

def final_polls():
    p = R("polls.csv"); f = p[(p.level == "president") & (p.use_in_fit == 1) & (p.sponsor_class == "media")].copy(); f["ruling"] = np.where(f.president_party == "DPP", 1, -1); g = f.groupby("year").agg(houses=("house", "nunique"), lead=("margin_raw", "mean"), result=("result_margin", "first"), ruling=("ruling", "first")); g["miss"] = (g.result - g.lead) * g.ruling; return g

def list_gap(): t = level_table(); return (t.party_list - t.president)[lambda s: s.index > 2008]
def stored(name): return json.load(open(os.path.join(D, f"diagnostics_{name}.json"), encoding="utf-8"))
