# -*- coding: utf-8 -*-
"""build_04_baseline_2028.py - the starting map for January 2028: one line per legislative district.

PLAIN-LANGUAGE WALKTHROUGH
 Takes the 73 districts as they stood in 2024 and records what the engine will need to know about each before any
 candidate is named: how the seat voted in 2024, how green the place leans, who holds it, and whether the seat is
 empty and being filled at the by-elections of 13 March 2027.
 The two columns to fill in later are left blank on purpose: INC_2028 (is a sitting member standing, +1 blue side,
 -1 DPP) and blue_white_overlap_2028 (are both the KMT and the TPP standing). They cannot be known before nominations.
 SOURCES. District votes: CEC 2024 files. Sitting members on 30 December 2026: Legislative Yuan roster
 (https://www.ly.gov.tw/Pages/List.aspx?nodeid=109). Vacancies and polling day: CEC 第631次委員會議 and its notices of
 29 and 31 December 2026.

RUN: python3 build_04_baseline_2028.py   (after build_01)"""
import os
import pandas as pd
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); d = pd.read_csv(os.path.join(D, "ly_districts.csv")); d = d[d.year == 2024].copy()
VAC = {"臺中市7": "何欣純", "臺南市3": "陳亭妃", "高雄市8": "賴瑞隆", "彰化縣4": "陳素月", "雲林縣2": "劉建國", "嘉義縣1": "蔡易餘", "嘉義市": "王美惠", "金門縣": "陳玉珍"}
for k, v in VAC.items(): assert d.loc[d.district == k, "winner"].str.contains(v).all(), (k, v)
d["lean_2024"] = d.pres_dpp - d.nat_pres_dpp; d["seat_empty"] = d.district.isin(VAC).astype(int); d["left_by"] = d.district.map(VAC).fillna(""); d["by_election"] = d.district.isin(VAC).map({True: "2027-03-13", False: ""}); d["INC_2028"] = ""; d["blue_white_overlap_2028"] = ""
o = d[["district", "county", "winner", "winner_party", "green_name", "green_share", "nongreen_name", "nongreen_party", "nongreen_share", "margin", "tpp_share", "lean_2024", "pres_dpp", "pres_kmt", "pres_third", "seat_empty", "left_by", "by_election", "INC_2028", "blue_white_overlap_2028"]].rename(columns={"margin": "margin_2024", "green_share": "green_share_2024", "nongreen_share": "nongreen_share_2024", "tpp_share": "tpp_candidate_share_2024"})
o.round(3).to_csv(os.path.join(D, "ly_baseline_2028.csv"), index=False, encoding="utf-8-sig")
print("districts", len(o), "| won in 2024:", o.winner_party.value_counts().to_dict(), "| empty:", o.seat_empty.sum(), "| sitting:", o[o.seat_empty == 0].winner_party.value_counts().to_dict())
print("within 5 points in 2024:", int((o.margin_2024.abs() <= 5).sum()), "| within 10:", int((o.margin_2024.abs() <= 10).sum()))
