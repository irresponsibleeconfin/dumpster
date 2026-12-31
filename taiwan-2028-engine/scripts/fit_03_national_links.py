# -*- coding: utf-8 -*-
"""fit_03_national_links.py - how the presidency, the party list and the districts move together.

PLAIN-LANGUAGE WALKTHROUGH
 The 2028 engine has to price a pair of outcomes, so what matters is how the two halves are tied. This script measures
 the ties that the results can show. It does not forecast anything.
 A. WHICH NATIONAL NUMBER DO THE DISTRICTS FOLLOW? Takes the average district margin in each general election and lines
    it up against the presidential margin and the party-list margin. Five elections at most, so the answer is a
    starting value. The question matters because a joint 藍白 ticket would change the presidential margin overnight
    without changing how anyone votes in the districts.
 B. HOW FAR APART ARE THE LIST AND THE PRESIDENTIAL MARGIN? The gap is the candidates' own pull.
 C. A JOINT TICKET ON 2024 NUMBERS. Moves 柯文哲's voters by the shares estimated in fit_01 and shows the new margin.
 D. WHAT THE 2024 MAP IMPLIES. Shifts every 2024 district margin by the same amount and counts seats, to show how large a
    move each kind of majority needs. The winner of a seat keeps it only while the shifted margin says so.
 E. WHAT THE 5% THRESHOLD IS WORTH. Hands out the 34 list seats for a range of TPP shares.
 F. HOW TIGHT CAN THE GATES BE? If the engine were perfectly calibrated, how far would coverage and the size of the
    standardised misses still wander because the number of races is small?
 G. SEATS OUTSIDE THE FORMULA. Who has won the six indigenous seats, 金門 and 連江, and how many independents won elsewhere.

RUN: python3 fit_03_national_links.py   (after fit_01 and fit_02) -> prints the report, writes data/diagnostics_national.json"""
import json, os
import numpy as np, pandas as pd
from scipy import stats
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); R = lambda f: pd.read_csv(os.path.join(D, f)); OUT = {}
ISL = ["金門縣", "連江縣"]; KMT, DPP, TPP = "中國國民黨", "民主進步黨", "台灣民眾黨"
n = R("president_national.csv").set_index("year"); d = R("ly_districts.csv"); lc = R("ly_candidates.csv"); pl = R("party_list.csv")

# ---------------------------------------------------------------- A. which national number do the districts follow?
g = d[~d.county.isin(ISL) & d.margin.notna()].groupby("year").margin.mean()
q = lc[(lc.year == 2008) & ~lc.county.isin(ISL)]                                         # 2008 is not in ly_districts; DPP against the strongest other candidate
g08 = q[q.party == DPP].set_index("district").share; b08 = q[q.party != DPP].groupby("district").share.max(); g.loc[2008] = float((b08 - g08).dropna().mean()); g = g.sort_index()
t = pd.DataFrame({"districts": g}); t["president"] = n.kmt_share - n.dpp_share; t["party_list"] = n.list_kmt - n.list_dpp
BLUE = {KMT, "親民黨", "新黨", "民國黨", "軍公教聯盟黨", "無黨團結聯盟", "中華統一促進黨", "和平鴿聯盟黨"}
GREEN = {DPP, "台灣團結聯盟", "時代力量", "台灣基進", "自由台灣黨", "綠黨", "綠黨社會民主黨聯盟", "台灣綠黨", "喜樂島聯盟", "一邊一國行動黨", "台灣維新", "台澎黨", "台灣獨立黨", "台灣主義黨"}
bl = pl[pl.party.isin(BLUE)].groupby("year").share.sum(); gr = pl[pl.party.isin(GREEN)].groupby("year").share.sum(); wh = pl[pl.party == TPP].groupby("year").share.sum().reindex(t.index).fillna(0)
t["list_blocs"] = bl - gr; t["list_blocs_with_TPP"] = bl + wh - gr
print("A. average district margin and four national numbers (strongest non-green minus green, or KMT minus DPP)"); print(t.round(1).to_string()); OUT["levels"] = {int(k): v for k, v in t.round(2).T.to_dict().items()}
OUT["level_links"] = {}
for lab, z in (("2008-2024", t), ("2012-2024", t[t.index > 2008])):
    for k in ("president", "party_list", "list_blocs", "list_blocs_with_TPP"):
        b, a = np.polyfit(z[k], z.districts, 1); e = z.districts - a - b * z[k]; loo = [z.districts.iloc[i] - np.polyval(np.polyfit(z[k].drop(z.index[i]), z.districts.drop(z.index[i]), 1), z[k].iloc[i]) for i in range(len(z))]
        OUT["level_links"][f"{lab} {k}"] = r = dict(intercept=float(a), slope=float(b), spread=float(np.sqrt((e ** 2).sum() / (len(z) - 2))), left_out_rms=float(np.sqrt(np.mean(np.square(loo))))); print("  %s  districts = %5.1f + %.2f x %-20s spread %.1f, left-out error %.1f" % (lab, a, b, k, r["spread"], r["left_out_rms"]))
s = t.diff().dropna(); OUT["swings"] = {int(k): v for k, v in s.round(2).T.to_dict().items()}; print("  change from one election to the next:"); print(s.round(1).to_string())
for k in ("president", "party_list"): b = float((s[k] * s.districts).sum() / (s[k] ** 2).sum()); e = s.districts - b * s[k]; OUT[f"swing_slope_{k}"] = dict(slope=b, spread=float(np.sqrt((e ** 2).sum() / (len(s) - 1)))); print("  swing in the districts = %.2f x swing in %s, spread %.1f" % (b, k, OUT[f"swing_slope_{k}"]["spread"]))

# ---------------------------------------------------------------- B. list against presidential margin
x = t.party_list - t.president; OUT["list_minus_president"] = dict(by_year={int(k): round(float(v), 1) for k, v in x.items()}, mean=float(x.mean()), sd=float(x.std(ddof=1)), mean_since_2012=float(x[x.index > 2008].mean()), sd_since_2012=float(x[x.index > 2008].std(ddof=1)))
print("\nB. list margin minus presidential margin:", OUT["list_minus_president"])

# ---------------------------------------------------------------- C. joint ticket on 2024 numbers
print("\nC. a joint ticket on 2024 numbers (KMT %.1f, DPP %.1f, 柯文哲 %.1f)" % (n.kmt_share[2024], n.dpp_share[2024], n.third_share[2024])); OUT["joint_2024"] = []
for a, b in ((.65, .15), (.75, .15), (.55, .15), (.65, .05), (.65, .25), (.50, .25)):
    k_, d_ = n.kmt_share[2024] + a * n.third_share[2024], n.dpp_share[2024] + b * n.third_share[2024]; m = 100 * (k_ - d_) / (k_ + d_); OUT["joint_2024"].append(dict(to_joint=a, to_dpp=b, stay_home=round(1 - a - b, 2), margin=round(float(m), 1))); print("   %2.0f%% to the joint ticket, %2.0f%% to the DPP, %2.0f%% at home: margin %+.1f" % (100 * a, 100 * b, 100 * (1 - a - b), m))

# ---------------------------------------------------------------- D. what the 2024 map implies
b = R("ly_baseline_2028.csv"); m = b[~b.county.isin(ISL)].margin_2024.dropna(); assert len(m) == 71
def lists(sh):                                                                            # largest remainder over the parties at 5% or more
    q = {k: v for k, v in sh.items() if v >= 5}; tot = sum(q.values()); raw = {k: 34 * v / tot for k, v in q.items()}; s = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - s[k], reverse=True)[: 34 - sum(s.values())]: s[k] += 1
    return s
l24 = {"DPP": n.list_dpp[2024], "KMT": n.list_kmt[2024], "TPP": n.list_tpp[2024]}; print("\nD. uniform shift of the 2024 map (+ = towards the DPP); list seats and the six indigenous seats held at 2024:", lists(l24)); OUT["map_2024"] = []
for sh in (-12, -10, -8, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 8, 10):
    dp = int((m - sh < 0).sum()); r = dict(shift=sh, dpp_districts=dp, dpp_total=dp + lists(l24)["DPP"] + 2, non_dpp_districts=73 - dp); OUT["map_2024"].append(r)
print(pd.DataFrame(OUT["map_2024"]).to_string(index=False))
srt = np.sort(m.values); L = lists(l24)
need = 57 - L["DPP"] - 2; OUT["shift_for_DPP_57"] = float(srt[need - 1]); print("   DPP 57 needs %d districts: every seat moves %.1f points towards it" % (need, srt[need - 1]))
need_k = 57 - L["KMT"] - 3; lose = 72 - need_k; OUT["shift_for_KMT_57"] = float(-srt[lose]); print("   KMT 57 alone needs %d districts (陳超明's seat not counted for the KMT, 金門 and 連江 counted): the DPP down to %d, every seat moves %.1f points away from the DPP" % (need_k, lose, -srt[lose]))
need_b = need_k - L["TPP"]; lose = 72 - need_b; OUT["shift_against_KMT_TPP_57"] = float(srt[lose]) if lose < len(srt) else None; print("   KMT and TPP together lose 57 once the DPP holds more than %d districts: every seat moves %.1f points towards it" % (lose, srt[lose]))

# ---------------------------------------------------------------- E. the 5% threshold
print("\nE. list seats for a range of TPP shares; the other parties keep their 2024 proportions"); OUT["threshold"] = []
for s_ in (3, 4.9, 5, 6, 8, 10, 12, 15, 18, 22):
    f = (100 - s_) / (100 - l24["TPP"]); r = lists({"DPP": l24["DPP"] * f, "KMT": l24["KMT"] * f, "TPP": s_}); OUT["threshold"].append(dict(tpp_share=s_, **{k: r.get(k, 0) for k in ("DPP", "KMT", "TPP")}))
print(pd.DataFrame(OUT["threshold"]).to_string(index=False))

# ---------------------------------------------------------------- F. how tight can the gates be?
print("\nF. if the engine were perfectly calibrated and races independent: 90% range of what the gates would show"); OUT["gate_noise"] = {}
rp = R("race_poll_averages.csv")                                                                                            # written by fit_02: the chief races with a media-funded poll
for lab, k in (("presidential elections", 4), ("by-elections on 13 March 2027", 8), ("chief races, two or more media houses", int((rp.houses >= 2).sum())), ("chief races, any media house", len(rp)), ("districts in one general election", 71), ("districts 2012-2024", 280)):
    lo, hi = stats.binom.ppf([.05, .95], k, .9); r1, r2 = np.sqrt(stats.chi2.ppf([.05, .95], k) / k); inside = stats.binom.cdf(np.floor(.95 * k), k, .9) - stats.binom.cdf(np.ceil(.85 * k) - 1, k, .9)
    OUT["gate_noise"][lab] = dict(n=k, coverage=[float(100 * lo / k), float(100 * hi / k)], rms_z=[float(r1), float(r2)], chance_coverage_in_85_95=float(100 * inside)); print("   %-40s n=%3d  coverage %3.0f to %3.0f%%   RMS %.2f to %.2f   chance a perfect engine lands in 85-95%%: %.0f%%" % (lab, k, 100 * lo / k, 100 * hi / k, r1, r2, 100 * inside))

# ---------------------------------------------------------------- G. seats outside the formula
s = R("seat_rule_check.csv"); print("\nG. indigenous seats by election:"); i = s[s.indigenous > 0].pivot_table(index="year", columns="party", values="indigenous", aggfunc="sum", fill_value=0).astype(int); print(i.to_string()); OUT["indigenous"] = {int(k): {a: int(b) for a, b in v.items() if b} for k, v in i.T.to_dict().items()}
w = lc[(lc.elected == 1) & (lc.year >= 2012)]; o = w[w.county.isin(ISL)][["year", "district", "name", "party"]]; print(o.to_string(index=False)); OUT["kinmen_lienchiang"] = o.to_dict("records")
o = w[~w.county.isin(ISL) & ~w.party.isin([KMT, DPP, TPP])][["year", "district", "name", "party", "share"]]; print(o.to_string(index=False)); OUT["other_winners"] = o.to_dict("records")
json.dump(OUT, open(os.path.join(D, "diagnostics_national.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
