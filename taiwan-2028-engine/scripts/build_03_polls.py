# -*- coding: utf-8 -*-
"""build_03_polls.py - attaches the official result to every poll and works out how far each poll missed.

PLAIN-LANGUAGE WALKTHROUGH
 INPUT. data/polls_input.csv is the hand-entered list, one poll per line. You can open it in Excel, add a line, save it
 as CSV and run this script again; everything else follows by itself. Leave a cell empty when the source does not say.
   - green_pct is the DPP-side candidate. blue_pct is the strongest candidate on the other side (the one who finished
     highest). other_pct is everyone else added together. undecided_pct is undecided, refused or will not say.
   - In the three counties with no DPP candidate, contest = "ownership": blue_pct is the KMT nominee and green_pct is
     the strongest rival, named in rival_name. Those lines never enter a DPP-versus-blue calculation.
   - sponsor_class: media = a news organisation paid; association = think-tank, foundation, civic group or a polling
     firm paying for its own poll; party = a party, caucus or candidate; commissioned = any other private client.
   - evidence says how the figures were confirmed: your export, page read, your log, site listing, compilation, and so on.
 WHAT THE SCRIPT ADDS
   1. The official result, from the CEC-based results files.
   2. Two versions of the poll's margin. margin_raw is blue minus green as printed. margin_alloc shares the undecided
      out in proportion to those who chose, which is the 2028 default.
      When a release does not print the minor candidates, the script assumes they had the share they went on to win.
   3. The miss: official margin minus poll margin. Positive = the blue side did better than the poll said.
      miss_*_vs_ruling flips the sign when the KMT held the presidency: positive = the ruling party did worse.
   4. days_before_vote, using the last day of fieldwork, or the publication date where fieldwork is not known.
   5. The evidence tier of the race: A = two or more media-funded houses finished fieldwork in the last 31 days,
      B = one, C = none.
   6. use_in_fit = 1 for the last poll of each house in each race, inside the last 31 days, outside the blackout,
      live interviews or a stated panel (automated calls are out).

RUN: python3 build_03_polls.py   (after build_01 and build_02)"""
import os
import numpy as np, pandas as pd
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
R = lambda f: pd.read_csv(os.path.join(D, f))
p = R("polls_input.csv"); ch = R("chief_races.csv").set_index(["year", "race"]); cc = R("chief_candidates.csv")
pn = R("president_national.csv").set_index("year"); ly = R("ly_districts.csv").set_index(["year", "district"]); be = R("ly_byelections.csv").set_index(["year", "district"])
PDAY = {2012: "2012-01-14", 2016: "2016-01-16", 2020: "2020-01-11", 2024: "2024-01-13"}; PRUL = {2012: "KMT", 2016: "KMT", 2020: "DPP", 2024: "DPP"}
BLACKOUT_DAYS = 10
def result(r):
    k = (r.year, r.race)
    if r.level == "president":
        q = pn.loc[r.year]; return q.dpp_share, q.kmt_share, q.third_share, PDAY[r.year], PRUL[r.year]
    if r.level == "chief":
        q = ch.loc[k]
        if r.contest == "ownership":
            s = cc[(cc.year == r.year) & (cc.race == r.race)].set_index("name").share; top = q.nongreen_name if q.nongreen_party == "中國國民黨" else s.index[cc[(cc.year == r.year) & (cc.race == r.race)].party.eq("中國國民黨").values][0]
            return s[r.rival_name], s[top], 100 - s[r.rival_name] - s[top], q.election_date, q.president_party
        return q.green_share, q.nongreen_share, q.other_share, q.election_date, q.president_party
    if r.level == "district":
        q = ly.loc[k]; return q.green_share, q.nongreen_share, q.other_share, PDAY[r.year], PRUL[r.year]
    q = be.loc[k]; return q.green_share, q.nongreen_share, q.other_share, q.election_date, q.president_party
x = pd.DataFrame([result(r) for r in p.itertuples()], columns=["green_result", "blue_result", "other_result", "election_date", "president_party"]); p = pd.concat([p, x], axis=1)
p["date_used"] = p.field_end.fillna(p.published); p["date_basis"] = np.where(p.field_end.notna(), "fieldwork", "publication")
assert p.date_used.notna().all()
p["days_before_vote"] = (pd.to_datetime(p.election_date) - pd.to_datetime(p.date_used)).dt.days
p["in_blackout"] = (p.days_before_vote < BLACKOUT_DAYS).astype(int)
two = p.green_pct + p.blue_pct; p["other_imputed"] = p.other_pct.isna().astype(int)
p["other_used"] = np.where(p.other_pct.isna(), two * p.other_result / (100 - p.other_result), p.other_pct)
den = two + p.other_used
p["margin_raw"] = p.blue_pct - p.green_pct; p["margin_alloc"] = 100 * p.margin_raw / den; p["not_allocated_pct"] = 100 - den
p["result_margin"] = p.blue_result - p.green_result
p["miss_raw"] = p.result_margin - p.margin_raw; p["miss_alloc"] = p.result_margin - p.margin_alloc
s = np.where(p.president_party == "DPP", 1, -1); p["miss_raw_vs_ruling"] = p.miss_raw * s; p["miss_alloc_vs_ruling"] = p.miss_alloc * s
p["other_share_alloc"] = np.where(p.other_imputed == 1, np.nan, 100 * p.other_used / den)
ok = (p.days_before_vote <= 31) & (p.in_blackout == 0) & (p["mode"] != "ivr"); k = ["year", "level", "race"]
nm = p[ok & (p.sponsor_class == "media")].groupby(k).house.nunique().rename("media_houses_31d"); p = p.merge(nm, on=k, how="left")
p["media_houses_31d"] = p.media_houses_31d.fillna(0).astype(int); p["tier"] = np.where(p.media_houses_31d >= 2, "A", np.where(p.media_houses_31d == 1, "B", "C"))
p = p.sort_values(k + ["house", "sponsor_class", "date_used"]).reset_index(drop=True)
ok = (p.days_before_vote <= 31) & (p.in_blackout == 0) & (p["mode"] != "ivr"); p["use_in_fit"] = 0
last = p[ok].groupby(k + ["house", "sponsor_class"]).tail(1).index; p.loc[last, "use_in_fit"] = 1
p = p.sort_values(["year", "level", "race", "date_used"]).round(3)
p.to_csv(os.path.join(D, "polls.csv"), index=False, encoding="utf-8-sig")
c = p.groupby(["year", "level"]).agg(polls=("poll_id", "size"), races=("race", "nunique"), in_fit=("use_in_fit", "sum"), media=("sponsor_class", lambda v: (v == "media").sum()), with_sample=("n", "count"), with_fieldwork=("field_end", "count"), with_undecided=("undecided_pct", "count"), page_or_log=("evidence", lambda v: v.str.contains("page read|your log|your export").sum())).reset_index()
tot = {("chief", y): int(ch.loc[y].green_name.notna().sum()) for y in (2014, 2018, 2022, 2026)}
c["contests_with_a_DPP_side_candidate"] = [tot.get((l, y), {"president": 1, "district": 73, "byelection": np.nan}.get(l)) for l, y in zip(c.level, c.year)]
c.to_csv(os.path.join(D, "polls_coverage.csv"), index=False, encoding="utf-8-sig"); print(c.to_string(index=False)); print("polls", len(p), "in fit", int(p.use_in_fit.sum()))
