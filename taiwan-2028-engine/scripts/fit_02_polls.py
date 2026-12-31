# -*- coding: utf-8 -*-
"""fit_02_polls.py - how polls have turned into votes: bias, undecided voters, noise, and a scorecard by house and mode.

PLAIN-LANGUAGE WALKTHROUGH
 Uses only polls that could have been published (outside the ten-day blackout), finished in the last 31 days, live
 interviews or a stated panel, and the last one from each house in each race. "Miss" = official margin minus poll margin.
 A. PRESIDENTIAL RACES. Averages the media-funded houses in each election and compares three readings of the same polls:
    the printed lead, which amounts to splitting the undecided equally; sharing the undecided in proportion; and halfway.
    Each is judged with and without a penalty against the ruling party, and on the election the penalty has not seen.
    It also works out how the undecided really split. Last, it shows what TVBS alone would have said: an earlier version
    of this record had only TVBS for 2016 and 2020 and reached the opposite answer on the undecided. A2 measures how far
    apart the houses were in each election.
 B. CHIEF RACES. The same, averaged race by race over media-funded polls. Then tests three ways of turning a poll lead
    into an expected result, each judged by leaving one election out: take the lead and add a flat penalty against the
    ruling party; shrink the lead and add a penalty; or shrink only the part of the lead beyond 10 points.
 C. NOISE BY TIER. What error is left once the penalty is in, for races with two or more media houses, with one, and
    with none.
 D. THE SPREAD FLOOR. Does half the gap between houses work as a minimum for the noise?
 D2. THE TIER RULES as written in the specification, applied to all polled chief races, each election
    predicted from the other three.
 E. SCORECARDS by house, by mode and by who paid. "lean" is how much bluer (+) or greener (-) the house read than the
    result, after taking out the average miss of all media houses in the same race. Two or three races do not make a
    verdict; the table prints the count so that nobody forgets.
 E2. DO LEANS LAST? Compares a house's lean in one election with its lean in a later one. A lean is only worth
    correcting for if it carries over.
 F. THIRD CANDIDATES. How much of a third candidate's polled share survived to polling day.
 G. DISTRICT-LEVEL POLLS. Everything found so far, including polls more than a month out. The last poll before the vote
    is scored in each contest, once as blue minus green and once against the party holding the presidency.

RUN: python3 fit_02_polls.py   (after build_03) -> report, data/diagnostics_polls.json, race_poll_averages.csv, scorecard_*.csv"""
import json, os, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); OUT = {}; ols = lambda X, y: np.linalg.lstsq(X, y, rcond=None)[0]; rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
p = pd.read_csv(os.path.join(D, "polls.csv")); p["ruling"] = np.where(p.president_party == "DPP", 1, -1); g = p[(p.contest == "green_v_nongreen")]; f = g[g.use_in_fit == 1].copy()
k = ["year", "level", "race"]
def races(z): return z.groupby(k).agg(houses=("house", "nunique"), lead_printed=("margin_raw", "mean"), lead_allocated=("margin_alloc", "mean"), low=("margin_raw", "min"), high=("margin_raw", "max"), result=("result_margin", "first"), ruling=("ruling", "first"), tier=("tier", "first")).reset_index()
r = races(f[f.sponsor_class == "media"])

# ---------------------------------------------------------------- A. presidential
pr = r[r.level == "president"].copy().reset_index(drop=True); pr["lead_half_shared"] = (pr.lead_printed + pr.lead_allocated) / 2; READ = ("printed", "half_shared", "allocated")
for c in READ: pr["miss_" + c] = (pr.result - pr["lead_" + c]) * pr.ruling
print("A. presidential races, average of media-funded houses; miss against the ruling party (positive = ruling party did worse)"); print(pr[["year", "houses", "lead_printed", "lead_allocated", "result", "miss_printed", "miss_half_shared", "miss_allocated"]].round(1).to_string(index=False)); OUT["president"] = {}
for c in READ:
    v = pr["miss_" + c]; left = [v[i] - v.drop(i).mean() for i in v.index]; OUT["president"][c] = dict(by_year=dict(zip(pr.year.astype(int).tolist(), v.round(2).tolist())), mean=float(v.mean()), se=float(v.std(ddof=1) / 2), sd=float(v.std(ddof=1)), rms=rms(v), left_out_rms_with_penalty=rms(left)); q = OUT["president"][c]; print("   %-12s penalty %.1f (standard error %.1f); typical miss %.1f with no penalty, %.1f when the penalty is taken from the other three elections" % (c, q["mean"], q["se"], q["rms"], q["left_out_rms_with_penalty"]))
g_ = f[(f.level == "president") & (f.sponsor_class == "media")].groupby("year")[["green_pct", "blue_pct", "green_result", "blue_result"]].mean(); up = (g_.green_result - g_.green_pct, g_.blue_result - g_.blue_pct); OUT["president"]["undecided_split"] = {int(y): dict(went_to_dpp_pct=float(100 * up[0][y] / (up[0][y] + up[1][y])), proportional_rule_would_give=float(100 * g_.green_pct[y] / (g_.green_pct[y] + g_.blue_pct[y]))) for y in g_.index}
print("   between the DPP and KMT, share of the undecided that went to the DPP, judged by how far each side rose from the final polls to the vote:", {y: "%.0f%% (proportional rule: %.0f%%)" % tuple(v.values()) for y, v in OUT["president"]["undecided_split"].items()})
tv = f[(f.level == "president") & (f.house == "TVBS")].set_index("year"); OUT["president"]["tvbs_alone"] = {c: {int(y): float((tv.result_margin[y] - tv[col][y]) * tv.ruling[y]) for y in tv.index} for c, col in (("printed", "margin_raw"), ("allocated", "margin_alloc"))}; print("   TVBS alone:", {c: {y: round(v, 1) for y, v in d.items()} for c, d in OUT["president"]["tvbs_alone"].items()}, "typical miss: printed %.1f, allocated %.1f" % tuple(rms(list(OUT["president"]["tvbs_alone"][c].values())) for c in ("printed", "allocated")))
# A2. how far apart the houses were. Where a sample size is not known, 1,050 is assumed
z = f[(f.level == "president") & f.sponsor_class.isin(["media", "association"])].copy(); z["sampling"] = 100 * np.sqrt(((z.green_pct + z.blue_pct) / 100 - ((z.blue_pct - z.green_pct) / 100) ** 2) / z.n.fillna(1050)); h = z.groupby("year").agg(houses=("house", "nunique"), lowest=("margin_raw", "min"), highest=("margin_raw", "max"), spread_sd=("margin_raw", "std"), sampling=("sampling", rms)); h["house_effect"] = np.sqrt(np.maximum(h.spread_sd ** 2 - h.sampling ** 2, 0)); print("A2. spread between houses, printed leads"); print(h.round(1).to_string()); OUT["president"]["house_effect"] = dict(by_year={int(y): float(v) for y, v in h.house_effect.items()}, pooled=rms(h.house_effect), sampling=rms(h.sampling)); print("   house effect, four elections equal: %.1f; sampling error of one poll's lead: %.1f" % (OUT["president"]["house_effect"]["pooled"], OUT["president"]["house_effect"]["sampling"]))

# ---------------------------------------------------------------- B. chief races
c = r[r.level == "chief"].reset_index(drop=True); c["miss_printed"] = (c.result - c.lead_printed) * c.ruling; c["miss_allocated"] = (c.result - c.lead_allocated) * c.ruling
print("\nB. chief races with a media-funded poll in the final month:", len(c)); t = c.groupby("year")[["miss_printed", "miss_allocated"]].agg(["mean", "size"]).round(1); print(t.to_string())
OUT["chief"] = dict(n=len(c), by_cycle_printed=c.groupby("year").miss_printed.mean().round(2).to_dict(), by_cycle_allocated=c.groupby("year").miss_allocated.mean().round(2).to_dict())
for v in ("printed", "allocated"): m = c.groupby("year")["miss_" + v].mean(); OUT["chief"]["penalty_" + v] = dict(mean_of_cycles=float(m.mean()), se=float(m.std(ddof=1) / 2), sd_of_cycles=float(m.std(ddof=1)), median_race=float(c["miss_" + v].median()), rms_as_read=rms(c.result - c["lead_" + v])); print("  ", v, OUT["chief"]["penalty_" + v])
def loco(F, off):
    e = np.zeros(len(c))
    for y in c.year.unique(): tr = (c.year != y).values; b = ols(F[tr], c.result.values[tr] - off[tr]); e[~tr] = c.result.values[~tr] - off[~tr] - F[~tr] @ b
    return ols(F, c.result.values - off), e
s = c.ruling.values.astype(float); zero = np.zeros(len(c)); close = (c.lead_printed.abs() <= 15).values; A = (c.tier == "A").values; OUT["chief"]["rules"] = {}
core = c.lead_printed.clip(-10, 10).values
for lab, F, off in (("printed lead + flat penalty", np.c_[s], c.lead_printed.values), ("allocated lead + flat penalty", np.c_[s], c.lead_allocated.values), ("shrunk printed lead + penalty", np.c_[s, c.lead_printed], zero), ("shrunk allocated lead + penalty", np.c_[s, c.lead_allocated], zero), ("soft cap: full to 10 points, shrunk beyond, + penalty", np.c_[s, c.lead_printed.values - core], core)):
    b, e = loco(F, off); OUT["chief"]["rules"][lab] = dict(coef=np.round(b, 2).tolist(), loco_all=rms(e), loco_close=rms(e[close]), loco_lopsided=rms(e[~close]), loco_tierA_close=rms(e[close & A])); print("   %-54s" % lab, {a: (np.round(v, 2).tolist() if isinstance(v, list) else round(v, 1)) for a, v in OUT["chief"]["rules"][lab].items()})
print("   races: close (lead up to 15)", int(close.sum()), " lopsided", int((~close).sum()), " two or more media houses", int(A.sum()))

# ---------------------------------------------------------------- C. noise by tier   D. spread floor
pen = OUT["chief"]["penalty_printed"]["mean_of_cycles"]; c["left"] = c.result - c.lead_printed - pen * c.ruling; b, e = loco(np.c_[s, c.lead_printed.values - core], core); c["left_softcap_loco"] = e; c["half_spread"] = (c.high - c.low) / 2
print("\nC. error left after a flat penalty of %.1f (printed lead)" % pen); OUT["noise"] = {}
for lab, m in (("two or more media houses", A), ("  of these, close", A & close), ("one media house", ~A), ("  of these, close", ~A & close)): key = lab.strip() + (" A" if (m & A).any() else " B"); OUT["noise"][key] = dict(n=int(m.sum()), rms_flat=rms(c.left[m]), rms_softcap_loco=rms(c.left_softcap_loco[m])); print("   %-28s n=%2d  flat %.1f   soft cap, left-out %.1f" % (lab, m.sum(), rms(c.left[m]), rms(c.left_softcap_loco[m])))
print("D. noise = the larger of 4 and half the spread between houses, two-house races"); a = c[A]; OUT["spread_floor"] = {}
for lab, err in (("flat penalty", a.left), ("soft cap, left-out", a.left_softcap_loco)):
    for nm, sg in (("4 only", 4 + 0 * a.half_spread), ("max(4, half spread)", a.half_spread.clip(lower=4)), ("max(4, half spread) capped at 7", a.half_spread.clip(4, 7))): q = err / sg; OUT["spread_floor"][lab + " | " + nm] = dict(rms_z=rms(q), cover90=float(100 * (q.abs() <= 1.645).mean())); print("   %-20s %-32s RMS standardised %.2f, 90%% interval covers %.0f%%" % (lab, nm, rms(q), 100 * (q.abs() <= 1.645).mean()))
print("   correlation of half-spread with the size of the error: %.2f" % np.corrcoef(a.half_spread, a.left.abs())[0, 1]); c.round(2).to_csv(os.path.join(D, "race_poll_averages.csv"), index=False, encoding="utf-8-sig")

# D2. the specification's tier rules applied to every polled chief race: flat penalty for leads up to 15 points, soft cap beyond. Each election is predicted from the other three
lop = (c.lead_printed.abs() > 15).values; L = c.lead_printed.values; pred = np.zeros(len(c)); TIER = dict(A=4.0, B=7.0, lopsided=9.0)
for y in c.year.unique():
    te = (c.year == y).values; tr = c[~te]; flat = tr.groupby("year").miss_printed.mean().mean(); b_ = ols(np.c_[s[~te], L[~te] - core[~te]], c.result.values[~te] - core[~te])
    pred[te] = np.where(lop[te], core[te] + b_[1] * (L[te] - core[te]) + b_[0] * s[te], L[te] + flat * s[te])
sig = np.where(lop, TIER["lopsided"], np.where(c.tier == "A", c.half_spread.clip(lower=TIER["A"]), TIER["B"])); e_ = c.result.values - pred; z_ = e_ / sig; OUT["tier_rules_left_out"] = dict(tiers=TIER, n=len(c), rms_z=rms(z_), cover90=float(100 * (np.abs(z_) <= 1.645).mean()), winners_right=int((np.sign(pred) == np.sign(c.result)).sum()), rms_error={})
for lab, m in (("two or more houses, close", (c.tier == "A").values & ~lop), ("one house, close", (c.tier == "B").values & ~lop), ("lopsided", lop)): OUT["tier_rules_left_out"]["rms_error"][lab] = dict(n=int(m.sum()), error=rms(e_[m]), z=rms(z_[m]))
print("D2. tier rules on all %d polled chief races, each election left out: RMS standardised %.2f, 90%% range covers %.0f%%, right winner in %d" % (len(c), rms(z_), OUT["tier_rules_left_out"]["cover90"], OUT["tier_rules_left_out"]["winners_right"]), {k: (v["n"], round(v["error"], 1), round(v["z"], 2)) for k, v in OUT["tier_rules_left_out"]["rms_error"].items()})

# ---------------------------------------------------------------- E. scorecards
f["miss"] = f.miss_raw; med = f[f.sponsor_class == "media"].groupby(k).miss.agg(["mean", "size"]).rename(columns={"mean": "race_mean", "size": "race_n"}).reset_index(); f = f.merge(med, on=k, how="left")
own = (f.sponsor_class == "media"); f["peer_mean"] = np.where(own & (f.race_n > 1), (f.race_mean * f.race_n - f.miss) / (f.race_n - 1), np.where(own, np.nan, f.race_mean)); f["lean_v_peers"] = f.peer_mean - f.miss       # + = read bluer than the other media houses in the same race
def card(z, by):
    q = z.groupby(by).agg(polls=("miss", "size"), races=("race", "nunique"), cycles=("year", "nunique"), mean_miss=("miss", "mean"), rms_miss=("miss", rms), lean_vs_peers=("lean_v_peers", "mean"), races_with_peers=("lean_v_peers", "count")).reset_index(); q["mean_miss_vs_ruling"] = z.assign(v=z.miss * z.ruling).groupby(by).v.mean().values; return q.round(1).sort_values("polls", ascending=False)
ff = f[f.level.isin(["chief", "president"])]
for nm, by, z in (("house", ["house"], ff[ff.sponsor_class.isin(["media", "association"])]), ("house_by_year", ["house", "year", "level"], ff[ff.sponsor_class.isin(["media", "association"])]), ("mode", ["mode"], ff[ff.sponsor_class == "media"]), ("mode_2026", ["mode"], ff[(ff.sponsor_class == "media") & (ff.year == 2026)]), ("sponsor", ["sponsor_class"], ff), ("sponsor_2026", ["sponsor_class"], ff[ff.year == 2026])):
    q = card(z, by); q.to_csv(os.path.join(D, f"scorecard_{nm}.csv"), index=False, encoding="utf-8-sig"); OUT["scorecard_" + nm] = q.to_dict("records"); 
    if nm != "house_by_year": print("\nE. scorecard by", nm); print(q.to_string(index=False))
# does a house's lean carry over from one election to the next?
hy = card(ff[ff.sponsor_class.isin(["media", "association"])], ["house", "year", "level"]); hy = hy[hy.races_with_peers > 0].sort_values(["house", "year"]); pairs = [(h, a.year, a.lean_vs_peers, b_.year, b_.lean_vs_peers) for h, z in hy.groupby("house") for i, a in enumerate(z.itertuples()) for b_ in list(z.itertuples())[i + 1:]]
pairs = pd.DataFrame(pairs, columns=["house", "first_year", "first_lean", "later_year", "later_lean"]); OUT["lean_persistence"] = {}; print("\nE2. does a house's lean carry over to a later election? (1.00 = fully, 0 = not at all)")
for lab, z in (("both elections 2022 or later", pairs[pairs.first_year >= 2022]), ("first election before 2022", pairs[pairs.first_year < 2022])):
    sl = float((z.first_lean * z.later_lean).sum() / (z.first_lean ** 2).sum()); OUT["lean_persistence"][lab] = r_ = dict(pairs=len(z), houses=int(z.house.nunique()), carry_over=sl, same_direction_pct=float(100 * (z.first_lean * z.later_lean > 0).mean()), rms_uncorrected=rms(z.later_lean), rms_corrected=rms(z.later_lean - min(sl, 1) * z.first_lean)); print("   %-32s %2d pairs, %d houses: carry-over %.2f, same direction %.0f%%, later lean %.1f uncorrected, %.1f corrected" % (lab, len(z), z.house.nunique(), sl, r_["same_direction_pct"], r_["rms_uncorrected"], r_["rms_corrected"]))
# partisan sponsors: did the poll flatter whoever paid?
s_ = g[(g.level == "chief") & (g.year == 2026) & (g.sponsor_class == "party")].copy(); s_["side"] = np.where(s_.sponsor.str.contains("KMT|謝國樑"), 1, -1); s_["flatter"] = (s_.margin_raw - s_.result_margin) * s_.side; OUT["party_sponsor_2026"] = dict(polls=len(s_), races=int(s_.race.nunique()), mean_flattery=float(s_.flatter.mean()), share_flattering=float(100 * (s_.flatter > 0).mean())); print("\n   party-paid 2026 polls: %d in %d races, read %.1f points better for the payer than the result on average (%d%% of them flattering)" % (len(s_), s_.race.nunique(), s_.flatter.mean(), 100 * (s_.flatter > 0).mean()))

# ---------------------------------------------------------------- F. third candidates
q = f[(f.other_imputed == 0) & f.sponsor_class.isin(["media", "association"]) & ((f.level == "president") | ((f.level == "chief") & (f.other_used >= 8)))].groupby(k).agg(polled_share=("other_share_alloc", "mean"), result=("other_result", "first"), polls=("house", "size")).reset_index()
q["kept"] = q.result / q.polled_share; OUT["third"] = q.round(2).to_dict("records"); print("\nF. candidates outside the top two: share of the vote among those who chose, against the result"); print(q.round(2).to_string(index=False)); u = q[q.polled_share < 25]; print("   under 25%% polled: kept %.0f%% on average; 25%% or more: kept %.0f%%" % (100 * u.kept.mean(), 100 * q[q.polled_share >= 25].kept.mean())); OUT["third_kept_under25"] = float(u.kept.mean()); OUT["third_kept_25plus"] = float(q[q.polled_share >= 25].kept.mean())

# ---------------------------------------------------------------- G. districts
q = g[g.level.isin(["district", "byelection"])].copy(); q["miss_vs_ruling"] = q.miss_raw * q.ruling; print("\nG. district-level polls (miss + = blue side did better than the poll; vs_ruling + = the president's party did worse)"); print(q[["year", "level", "race", "house", "president_party", "days_before_vote", "margin_raw", "result_margin", "miss_raw", "miss_vs_ruling"]].round(1).to_string(index=False))
v = q.sort_values("days_before_vote").groupby(["year", "race"]).first(); OUT["district_polls"] = dict(polls=len(q), contests=len(v), mean_miss=float(v.miss_raw.mean()), sd_miss=float(v.miss_raw.std(ddof=1)), rms_miss=rms(v.miss_raw), green_side_did_better=int((v.miss_raw < 0).sum()), winners_right=int((np.sign(v.margin_raw) == np.sign(v.result_margin)).sum()), final_month=dict(contests=int((v.days_before_vote <= 31).sum()), mean_miss=float(v.miss_raw[v.days_before_vote <= 31].mean()), rms_miss=rms(v.miss_raw[v.days_before_vote <= 31])))
for lab, z in v.groupby("president_party"): OUT["district_polls"]["under_" + lab + "_president"] = dict(contests=len(z), mean_miss=float(z.miss_raw.mean()), mean_miss_vs_ruling=float(z.miss_vs_ruling.mean()))
print("  ", OUT["district_polls"])
json.dump(OUT, open(os.path.join(D, "diagnostics_polls.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
