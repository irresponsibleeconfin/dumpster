# -*- coding: utf-8 -*-
"""build_02_byelections_pairs_seats.py - three small tables that sit between the raw results and the model.

PLAIN-LANGUAGE WALKTHROUGH
 1. BY-ELECTIONS (ly_byelections.csv). One line per legislative by-election, 2009 to 2023, from the CEC candidate files.
    Each line carries the margin (strongest non-green share minus DPP share), turnout, and, from 2013 on, the same
    district's margin at the general election before it. That second number is what makes the by-elections usable as an
    outside check: how far does a seat move between a general election and a by-election?
 2. LOCAL-TO-NATIONAL PAIRS (local_national_pairs.csv). Adds up every party's vote across all county and city chief
    races in each local cycle, and sets the KMT-minus-DPP gap beside the same gap in the presidential vote that
    followed. There are five complete pairs. 2026 is the sixth local reading with no presidential result yet.
 3. SEAT RULE CHECK (seat_rule_check.csv). The 34 party-list seats go to parties at or above 5% by "largest remainder":
    each party's share of the qualifying votes times 34, whole numbers first, leftovers to the largest fractions. The
    script applies that rule to the official list votes, adds district and indigenous winners, and compares the totals
    with the published size of each party. If the rule were wrong the totals would not match.

RUN: python3 build_02_byelections_pairs_seats.py   (after build_01_results.py)"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cec_reader import read_cand, ROOT
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
DPP, KMT = "民主進步黨", "中國國民黨"
R = lambda f: pd.read_csv(os.path.join(D, f))

# ------------------------------------------------------------------ 1. by-elections
# polling days: 2019-03-16, 2023-01-08 and 2023-03-04 are printed in TVBS reports read for this build; the rest are
# desk knowledge and only the year is used anywhere.
WHEN = {"2009苗栗縣1": ("苗栗縣1", "2009-03-14"), "台北市6": ("臺北市6", "2009-03-28"), "雲林縣2": ("雲林縣2", "2009-09-26"),
        "南投縣1": ("南投縣1", "2009-12-05"), "2010桃園縣2": ("桃園縣2", "2010-01-09"), "2010台中縣3": ("臺中縣3", "2010-01-09"),
        "臺東縣": ("臺東縣", "2010-01-09"), "2010桃園縣3": ("桃園縣3", "2010-02-27"), "2010新竹縣": ("新竹縣", "2010-02-27"),
        "嘉義縣2": ("嘉義縣2", "2010-02-27"), "花蓮縣": ("花蓮縣", "2010-02-27"), "台南市4": ("臺南市4", "2011-03-05"),
        "高雄市4": ("高雄市4", "2011-03-05"), "台中市2": ("臺中市2", "2013-01-26"), "2015苗栗縣2": ("苗栗縣2", "2015-02-07"),
        "2015台中市6": ("臺中市6", "2015-02-07"), "2015南投縣2": ("南投縣2", "2015-02-07"), "2015彰化縣4": ("彰化縣4", "2015-02-07"),
        "2015屏東縣3": ("屏東縣3", "2015-02-07")}
def newer(f):
    y = int(f[:4]); s = f.split("立法委員")[1].replace("選舉區缺額補選", "").replace("第", "")
    return s, {"臺北市2": "2019-01-27", "臺中市5": "2019-01-27", "新北市3": "2019-03-16", "彰化縣1": "2019-03-16", "臺南市2": "2019-03-16",
               "金門縣": "2019-03-16", "臺中市2": "2022-01-09", "臺北市3": "2023-01-08", "南投縣2": "2023-03-04"}[s]
b = R("ly_byelection_candidates.csv"); ly = R("ly_districts.csv"); out = []
for f, g in b.groupby("folder", sort=False):
    dist, day = WHEN[f] if f in WHEN else newer(f); y = int(day[:4])
    gr = g[g.party == DPP]; ng = g[g.party != DPP].sort_values("votes", ascending=False).iloc[0]
    r = dict(year=y, election_date=day, district=dist, president_party="KMT" if 2008 <= y < 2016 else "DPP",
             green_name=gr["name"].iloc[0] if len(gr) else "", green_share=gr.share.iloc[0] if len(gr) else np.nan,
             nongreen_name=ng["name"], nongreen_party=ng.party, nongreen_share=ng.share, valid=g.valid.iloc[0], electors=g.electors.iloc[0])
    r["margin"] = r["nongreen_share"] - r["green_share"]; r["other_share"] = 100 - r["nongreen_share"] - (r["green_share"] if len(gr) else 0)
    r["turnout_pct"] = 100 * g.cast.iloc[0] / g.electors.iloc[0]
    prev = {2013: 2012, 2015: 2012, 2019: 2016, 2022: 2020, 2023: 2020}.get(y)
    p = ly[(ly.year == prev) & (ly.district == dist)] if prev else ly.iloc[:0]
    r["prev_general"] = prev; r["prev_general_margin"] = p.margin.iloc[0] if len(p) else np.nan
    r["prev_general_lean"] = (p.pres_dpp.iloc[0] - p.nat_pres_dpp.iloc[0]) if len(p) else np.nan
    r["swing_from_general"] = r["margin"] - r["prev_general_margin"]; out.append(r)
be = pd.DataFrame(out).sort_values(["election_date", "district"]).reset_index(drop=True)
be.round(4).to_csv(os.path.join(D, "ly_byelections.csv"), index=False, encoding="utf-8-sig")
print("by-elections", len(be)); print(be[be.prev_general.notna()][["year", "district", "green_share", "nongreen_share", "margin", "prev_general_margin", "swing_from_general", "turnout_pct"]].round(1).to_string(index=False))

# ------------------------------------------------------------------ 2. local-to-national pairs
c = R("chief_candidates.csv"); pn = R("president_national.csv").set_index("year"); lv = R("ly_districts.csv")
PAIRS = [("2005-06", [2005, 2006], 2008), ("2009-10", [2009, 2010], 2012), ("2014", [2014], 2016), ("2018", [2018], 2020), ("2022", [2022], 2024), ("2026", [2026], 2028)]
rows = []
for lab, ys, n in PAIRS:
    s = c[c.year.isin(ys)]; v = s.votes.sum(); dp, km = s[s.party == DPP].votes.sum(), s[s.party == KMT].votes.sum()
    r = dict(local_cycle=lab, national_year=n, local_valid=v, local_dpp_share=100 * dp / v, local_kmt_share=100 * km / v)
    r["local_margin_kmt_minus_dpp"] = r["local_kmt_share"] - r["local_dpp_share"]
    if n in pn.index:
        q = pn.loc[n]; r.update(pres_dpp_share=q.dpp_share, pres_kmt_share=q.kmt_share, pres_third_share=q.third_share, pres_margin_kmt_minus_dpp=q.kmt_share - q.dpp_share,
                                list_margin_kmt_minus_dpp=q.list_kmt - q.list_dpp)
    r["president_party_at_local"] = {"2005-06": "DPP", "2009-10": "KMT", "2014": "KMT", "2018": "DPP", "2022": "DPP", "2026": "DPP"}[lab]
    r["incumbent_president_ran"] = {2008: 0, 2012: 1, 2016: 0, 2020: 1, 2024: 0, 2028: np.nan}[n]; rows.append(r)
pr = pd.DataFrame(rows); pr.round(4).to_csv(os.path.join(D, "local_national_pairs.csv"), index=False, encoding="utf-8-sig")
print(pr.round(2).to_string(index=False))

# ------------------------------------------------------------------ 3. seat rule
def largest_remainder(sh, seats=34, bar=5.0):
    q = {k: v for k, v in sh.items() if v >= bar}; t = sum(q.values()); x = {k: seats * v / t for k, v in q.items()}
    n = {k: int(v) for k, v in x.items()}
    for k in sorted(x, key=lambda k: x[k] - n[k], reverse=True)[: seats - sum(n.values())]: n[k] += 1
    return n
pl = R("party_list.csv"); FO = {2012: "20120114-總統及立委", 2016: "2016總統立委", 2020: "2020總統立委", 2024: "2024總統立委"}
PUB = {2012: {"中國國民黨": 64, "民主進步黨": 40, "親民黨": 3, "台灣團結聯盟": 3}, 2016: {"民主進步黨": 68, "中國國民黨": 35, "時代力量": 5, "親民黨": 3},
       2020: {"民主進步黨": 61, "中國國民黨": 38, "台灣民眾黨": 5, "時代力量": 3}, 2024: {"中國國民黨": 52, "民主進步黨": 51, "台灣民眾黨": 8}}
sr = []
for y, fo in FO.items():
    li = largest_remainder(dict(zip(pl[pl.year == y].party, pl[pl.year == y].share)))
    w = lv[lv.year == y].winner_party.value_counts().to_dict()
    ab = pd.concat([read_cand(os.path.join(ROOT, fo, k)) for k in ("山地立委", "平地立委")]); ab = ab[ab.win == "*"].party.value_counts().to_dict()
    for p in sorted(set(li) | set(w) | set(ab)):
        t = li.get(p, 0) + w.get(p, 0) + ab.get(p, 0)
        sr.append(dict(year=y, party=p, district=w.get(p, 0), indigenous=ab.get(p, 0), list_by_rule=li.get(p, 0), total=t, published_total=PUB[y].get(p, np.nan)))
sr = pd.DataFrame(sr); sr["match"] = np.where(sr.published_total.isna(), "", np.where(sr.total == sr.published_total, "yes", "NO"))
sr.to_csv(os.path.join(D, "seat_rule_check.csv"), index=False, encoding="utf-8-sig"); print(sr.to_string(index=False)); print(sr.groupby("year")[["district", "indigenous", "list_by_rule", "total"]].sum())
