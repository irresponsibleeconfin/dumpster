# -*- coding: utf-8 -*-
"""fit_04_drift_and_list.py - how far presidential leads move before polling day, and how party-list polls have done.

PLAIN-LANGUAGE WALKTHROUGH
 Two hand-entered lists feed this script; both open in Excel.
   data/president_waves_input.csv  one line per TVBS presidential poll in the 2012, 2016, 2020 and 2024 campaigns.
   data/list_polls_input.csv       one line per party-list poll found so far, one column per party.
 A. DRIFT TO THE RESULT. For each TVBS poll the script takes the KMT-minus-DPP lead as printed, which is how the engine
    reads presidential polls, and compares it with the final result. Two descriptions of how the gap grows are tried:
      root   the typical move grows with the square root of the months left;
      line   it grows in step with the months left.
    TVBS polled much more often near the vote. So that those polls do not drown out the early ones, the script groups
    polls by distance (1-2, 2-4, 4-7, 7+ months), counts each group equally inside a campaign, and each campaign equally.
    Each description is then judged on the campaign it has not seen: the lower the "left-out score", the better, and the
    closer the "left-out size of misses" is to 1.00, the better the stated error matches the real one.
    A last line compares the polls with using no poll at all, that is, assuming a tie.
    TVBS has read bluer than other media houses in every presidential final. To check that this lean is not mistaken for
    drift, the script repeats the test against TVBS's own last poll before the ban instead of the result.
    Polls inside the last month are printed but left out of the fit, because there the polls' own error dominates.
    Early polls often test a different nominee, or two candidates where three ran. That uncertainty is real today as
    well, so it is left in.
 A2. HOW FAST A POLL GOES STALE. Compares TVBS polls with each other inside a campaign. Polls under three weeks apart
    show the noise; whatever polls three weeks to five months apart add on top is real movement.
 A3. THE THIRD TICKET. The same as A for the third ticket's share (宋楚瑜 2012 and 2016, 柯文哲 2024), counted among
    those who chose.
 B. PARTY LIST. used = 1 marks each house's last poll before the ten-day ban; averages use media-funded houses.
    B1 compares the KMT-minus-DPP gap with the result, as printed and with the undecided shared in proportion.
    B2 shares the undecided out and compares each smaller party's share with what it won. "kept" is the result divided by
    the polled share: 1.00 means the polls were right, 0.50 means the party lost half its support before polling day.
    Parties averaging under 3% are printed but not used, because rounding to a whole number swamps them.

RUN: python3 fit_04_drift_and_list.py   (after build_03) -> report, president_waves.csv, list_polls.csv, diagnostics_drift_list.json"""
import json, os
from itertools import combinations
import numpy as np, pandas as pd
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); R = lambda f: pd.read_csv(os.path.join(D, f)); OUT = {}; rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
n = R("president_national.csv").set_index("year"); pl = R("party_list.csv"); PDAY = {2012: "2012-01-14", 2016: "2016-01-16", 2020: "2020-01-11", 2024: "2024-01-13"}; away = lambda cyc, d: (pd.to_datetime(cyc.map(PDAY)) - pd.to_datetime(d)).dt.days

# ---------------------------------------------------------------- A. drift to the result
w = R("president_waves_input.csv"); two = w.dpp_pct + w.kmt_pct; third = w.third_pct.fillna(0) + w.fourth_pct.fillna(0); th = w.cycle.map(n.third_share)
miss = w.third_pct.isna() & (w.ballot != "two-way"); w["third_used"] = np.where(miss, two * th / (100 - th), third)       # not printed: assume the share won on the day
w["lead"] = w.kmt_pct - w.dpp_pct; w["result"] = w.cycle.map(n.kmt_share - n.dpp_share); w["moved"] = w.result - w.lead; w["months_out"] = away(w.cycle, w.date) / 30.44; w["used"] = (w.months_out >= 1).astype(int)
is3 = w.third_pct.notna() & w.third_name.isin(["宋楚瑜", "柯文哲"]) & (w.cycle != 2020); w["third_share"] = np.where(is3, 100 * w.third_pct / (two + w.third_used), np.nan); w["third_moved"] = np.where(is3, th - w.third_share, np.nan)
print("A. TVBS presidential waves (KMT minus DPP, as printed)"); print(w[["cycle", "date", "ballot", "dpp_pct", "kmt_pct", "third_pct", "lead", "result", "moved", "months_out"]].round(1).to_string(index=False))
GROUPS = ["1-2", "2-4", "4-7", "7+"]
def shape(col, months="months_out"):
    """Fits both rules to one column of moves, scores each on the campaign it has not seen, and tabulates moves by distance."""
    u = w[(w[months] >= 1) & w[col].notna()].copy(); u["months_out"] = u[months]; u["x"] = u[col]; u["group"] = pd.cut(u.months_out, [1, 2, 4, 7, 14], right=False, labels=GROUPS).astype(str)
    u["weight"] = u.groupby(["cycle", "group"]).x.transform(lambda v: 1 / len(v)); u["weight"] /= u.groupby("cycle").group.transform("nunique"); cyc = [int(y) for y in u.cycle.unique()]
    size = lambda z, p: float(np.sqrt((z.weight * z.x ** 2 / z.months_out ** (2 * p)).sum() / z.weight.sum())); score = lambda z, k, p: float((z.weight * (np.log(k * z.months_out ** p) + z.x ** 2 / (2 * (k * z.months_out ** p) ** 2))).sum() / z.weight.sum()); off = lambda z, k, p: float(np.sqrt((z.weight * (z.x / (k * z.months_out ** p)) ** 2).sum() / z.weight.sum()))
    g = u.groupby(["group", "cycle"]).agg(polls=("x", "size"), months=("months_out", "mean"), mean_move=("x", "mean"), typical_move=("x", rms)).reset_index(); t = g.groupby("group").agg(campaigns=("cycle", "size"), polls=("polls", "sum"), months=("months", "mean"), typical_move=("typical_move", rms)).reindex(GROUPS).dropna().round(1)
    o = dict(polls_used={int(a): int(b) for a, b in u.groupby("cycle").size().items()}, by_distance=t.reset_index().to_dict("records"), by_distance_and_campaign=g.round(1).to_dict("records"))
    for nm, p in (("root", .5), ("line", 1.)): k = {y: size(u[u.cycle != y], p) for y in cyc}; s = {y: score(u[u.cycle == y], k[y], p) for y in cyc}; o[nm] = dict(size=size(u, p), by_campaign={y: size(u[u.cycle == y], p) for y in cyc}, left_out_size=k, left_out_score=s, left_out_score_mean=float(np.mean(list(s.values()))), left_out_size_of_misses=rms([off(u[u.cycle == y], k[y], p) for y in cyc]), sd_at={m: size(u, p) * m ** p for m in (12, 9, 6, 3, 1)})
    return o, g, t
def show(o, g, t):
    """Prints what shape() found."""
    print(g.pivot(index="group", columns="cycle", values="mean_move").reindex(GROUPS).dropna(how="all").round(1).to_string()); print("  typical size of the move, campaigns equal:"); print(t.to_string())
    for nm, lab in (("root", "points per root-month"), ("line", "points per month")): q = o[nm]; r1 = lambda d: {a: round(b, 1) for a, b in d.items()}; print("  %-5s %.1f %s; by campaign %s; left-out score by campaign %s, mean %.2f; left-out size of misses %.2f; typical error with 12, 9, 6, 3, 1 months to go: %s" % (nm, q["size"], lab, r1(q["by_campaign"]), {a: round(b, 2) for a, b in q["left_out_score"].items()}, q["left_out_score_mean"], q["left_out_size_of_misses"], [round(v, 1) for v in q["sd_at"].values()]))
print("\n  average move from poll to result, by months to go (minus = towards the DPP)"); OUT["drift"], g, t = shape("moved"); show(OUT["drift"], g, t)
tie = rms([n.kmt_share[y] - n.dpp_share[y] for y in PDAY]); OUT["drift"]["no_poll_assume_a_tie"] = tie; print("  no poll at all, assuming a tie: typical miss %.1f over the same four elections" % tie)
fin = R("polls.csv"); fin = fin[(fin.level == "president") & (fin.house == "TVBS") & (fin.use_in_fit == 1)].set_index("year"); w["moved_own"] = w.cycle.map(fin.margin_raw) - w.lead; w["months_own"] = (pd.to_datetime(w.cycle.map(fin.date_used)) - pd.to_datetime(w.date)).dt.days / 30.44; w.round(1).to_csv(os.path.join(D, "president_waves.csv"), index=False, encoding="utf-8-sig")
OUT["drift_to_own_final_poll"], g2, t2 = shape("moved_own", "months_own"); q = OUT["drift_to_own_final_poll"]; print("  against TVBS's own last poll instead of the result: root %.1f, line %.1f (left-out score %.2f and %.2f, left-out size of misses %.2f and %.2f)" % (q["root"]["size"], q["line"]["size"], q["root"]["left_out_score_mean"], q["line"]["left_out_score_mean"], q["root"]["left_out_size_of_misses"], q["line"]["left_out_size_of_misses"]))
q = w[w.used == 1]; old = q.groupby("cycle").apply(lambda z: float(np.sqrt((z.moved ** 2 / z.months_out).mean()))); OUT["drift"]["root_every_poll_equal"] = dict(by_campaign={int(a): float(b) for a, b in old.items()}, size=rms(old)); print("  root rule with every poll counted equally (the recipe used before the 2012 series arrived): %.1f; by campaign %s" % (rms(old), old.round(1).to_dict()))
e = w[w.months_out >= 7].groupby("cycle").agg(mean=("moved", "mean"), polls=("moved", "size"), months=("months_out", "mean")); OUT["drift"]["early_polls_moved"] = {int(a): dict(mean=float(b["mean"]), polls=int(b["polls"]), months=float(b["months"])) for a, b in e.iterrows()}; OUT["drift"]["early_move_per_month"] = float(e["mean"].mean() / e.months.mean())
print("  polls seven months out or earlier, average move to the result (minus = towards the DPP):", {int(a): round(b, 1) for a, b in e["mean"].items()}, "average %.1f at %.1f months, or %.1f a month" % (e["mean"].mean(), e.months.mean(), OUT["drift"]["early_move_per_month"]))

# ---------------------------------------------------------------- A2. how fast a poll goes stale
P = pd.DataFrame([(y, abs(a.months_out - b.months_out), b.lead - a.lead) for y, z in w.groupby("cycle") for a, b in combinations(z.itertuples(), 2)], columns=["cycle", "apart", "change"]); P["group"] = pd.cut(P.apart, [0, .7, 1.5, 3, 5], right=False, labels=["under 3 weeks", "3 to 6 weeks", "1.5 to 3 months", "3 to 5 months"]).astype(str); P = P[P.group != "nan"]
g = P.groupby(["group", "cycle"]).agg(pairs=("change", "size"), apart=("apart", "mean"), size=("change", rms)).reset_index(); t = g.groupby("group").agg(campaigns=("cycle", "size"), pairs=("pairs", "sum"), apart=("apart", "mean"), size=("size", rms)).sort_values("apart"); noise = t["size"].iloc[0]; t["real_per_root_month"] = np.sqrt(np.maximum(t["size"] ** 2 - noise ** 2, 0) / t.apart); real = t.iloc[1:]
OUT["staleness"] = dict(noise_between_two_polls=float(noise), per_root_month=rms(real.real_per_root_month), by_gap=t.round(2).reset_index().to_dict("records")); print("\nA2. TVBS polls compared with each other"); print(t.round(1).to_string()); print("  real movement between polls: %.1f points per root-month, after taking off noise of %.1f between any two polls" % (OUT["staleness"]["per_root_month"], noise))

# ---------------------------------------------------------------- A3. the third ticket
print("\nA3. third ticket's share among those who chose: average move from poll to result"); OUT["third_drift"], g, t = shape("third_moved"); show(OUT["third_drift"], g, t); print(w[is3 & (w.months_out < 1.5)][["cycle", "date", "third_name", "third_share", "third_moved", "months_out"]].round(1).to_string(index=False))

# ---------------------------------------------------------------- B. party list
q = R("list_polls_input.csv"); P = [c for c in q.columns if c in set(pl.party)]; act = pl.set_index(["year", "party"]).share; G, K = "民主進步黨", "中國國民黨"; q["days"] = away(q.year, q.field_end); last = set(q[q.days >= 10].sort_values("field_end").groupby(["year", "house"]).tail(1).index); rows, gaps = [], []
for i, r in q.iterrows():
    v = {p: r[p] for p in P if pd.notna(r[p]) and (r.year, p) in act.index}; a = {p: float(act[(r.year, p)]) for p in v}
    den = 100 - r.undecided_pct if pd.notna(r.undecided_pct) else sum(v.values()) / (sum(a.values()) / 100)                # undecided not printed: assume unlisted parties had the share they won
    head = dict(year=r.year, house=r.house, sponsor_class=r.sponsor_class, field_end=r.field_end, days_before_vote=int(r.days), used=int(i in last))
    for p in v: rows.append(dict(**head, party=p, printed=v[p], shared_out=100 * v[p] / den, result=a[p], kept=a[p] / (100 * v[p] / den)))
    if G in v and K in v: gaps.append(dict(**head, gap_printed=v[K] - v[G], gap_shared=100 * (v[K] - v[G]) / den, result=a[K] - a[G]))
x = pd.DataFrame(rows); x.round(dict(shared_out=1, result=1, kept=2)).to_csv(os.path.join(D, "list_polls.csv"), index=False, encoding="utf-8-sig")
m = pd.DataFrame(gaps); print("\nB1. KMT minus DPP on the list, every poll"); print(m.round(1).to_string(index=False)); e = m[(m.used == 1) & (m.sponsor_class == "media")].groupby("year").agg(houses=("house", "size"), printed=("gap_printed", "mean"), shared=("gap_shared", "mean"), result=("result", "first")); OUT["list_gap"] = dict(by_election=e.round(2).reset_index().to_dict("records")); print("  average of media houses, last poll before the ban"); print(e.round(1).to_string())
for c in ("printed", "shared"):
    d = e.result - e[c]; OUT["list_gap"][c] = dict(miss_by_election={int(y): float(v) for y, v in d.items()}, mean=float(d.mean()), se=float(d.std(ddof=1) / np.sqrt(len(d))), sd=float(d.std(ddof=1)), rms=rms(d)); t = OUT["list_gap"][c]; print("  %-8s miss by election %s; mean %.1f (standard error %.1f), typical size %.1f" % (c, {a: round(b, 1) for a, b in t["miss_by_election"].items()}, t["mean"], t["se"], t["rms"]))
u = x[(x.used == 1) & (x.sponsor_class == "media") & ~x.party.isin([G, K])].groupby(["year", "party"]).agg(houses=("house", "size"), printed=("printed", "mean"), shared_out=("shared_out", "mean"), result=("result", "first")).reset_index(); u["kept"] = u.result / u.shared_out; u["counted"] = (u.shared_out >= 3).astype(int); print("\nB2. smaller parties: average of media houses, undecided shared, against the result"); print(u.round(2).to_string(index=False)); OUT["list_kept"] = dict(cases=u.round(2).to_dict("records"))
for lab, z in (("twenty_or_more", u[u.shared_out >= 20]), ("three_to_twenty", u[(u.shared_out >= 3) & (u.shared_out < 20)])): OUT["list_kept"][lab] = dict(cases=len(z), mean=float(z.kept.mean()), median=float(z.kept.median()), lowest=float(z.kept.min()), highest=float(z.kept.max()), ratio_spread=float(np.exp(np.log(z.kept).std(ddof=1))) if len(z) > 1 else None); print("  ", lab, {a: (round(b, 2) if isinstance(b, float) else b) for a, b in OUT["list_kept"][lab].items()})
z = x[(x.used == 1) & (x.party == "台灣民眾黨")]; print("  TPP by house:"); print(z[["year", "house", "sponsor_class", "printed", "shared_out", "result", "kept"]].round(2).to_string(index=False))
json.dump(OUT, open(os.path.join(D, "diagnostics_drift_list.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
