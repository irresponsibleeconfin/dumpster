# -*- coding: utf-8 -*-
"""fit_05_engine_parameters.py - the last numbers the 2028 engine needs, and the table of what moved in conversation 2.

PLAIN-LANGUAGE WALKTHROUGH
 A. THE JOINT TICKET. In 2023 four media houses asked the same people about a three-way race and about a joint 藍白 ticket.
    The change in the lead between the two questions, divided by the TPP's share, is a minus b: the net share of TPP
    voters that the ticket brings to the KMT side. The polls are read exactly as the engine reads them (leads as printed,
    the TPP's share among those who chose). Each survey counts once and each house counts once. The polls cannot show how
    many TPP voters would stay home, so that stays a judgement: 20%, near the one cross-tabulation I found (17%).
 B. THE DISTRICT RULE. The same fit as fit_01, plus the one thing it did not save: how the errors of the three
    coefficients move together, so that the engine can draw them together.
 C. THE DISTRICT LEVEL. The link between the presidential gap and the average district margin, with the link between the
    errors of its two numbers.
 D. HOUSE RECORDS. Each house's lean since 2022, shrunk because few races are on file, and its typical miss.
 E. DOES ONE HOUSE MISLEAD ON DRIFT? The drift figure rests on TVBS. For the 2024 campaign the new polls let me measure
    the same thing with four other houses.
 F. A STAND-IN FOR THE TPP'S LIST SHARE when no list poll exists: how its list share compares with its presidential share.
 G. THE TABLE. Every setting: start value in the specification, value after conversation 2, value the engine uses, and why.

RUN: python3 fit_05_engine_parameters.py   (after build_03 and fit_01 to fit_04) -> report, data/diagnostics_engine.json, data/house_record_2028.csv, data/parameter_table.csv"""
import json, os
import numpy as np, pandas as pd
import engine_fits as F
D = F.D; OUT = {}; r2 = lambda v, k=2: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), k)
pol, drf, nat, st = F.stored("polls"), F.stored("drift_list"), F.stored("national"), F.stored("structural")

# ---------------------------------------------------------------- A. joint ticket
j, s, h, t = F.transfers(); OUT["joint_ticket"] = dict(**t, by_house={k: float(v) for k, v in h.items()}, by_survey=s.to_dict("records"), all_orders=F.transfers(which=("KMT-led", "TPP-led", "either order"))[3]["a_minus_b"], tpp_led=F.transfers(which=("TPP-led", "either order"))[3]["a_minus_b"], november_only=float(s[s.when >= "2023-11"].groupby("house").a_minus_b.mean().mean()), if_a_plus_b_is={str(k): F.transfers(k)[3]["a_minus_b"] for k in (.7, .8, .9)})
n1 = F.transfers(.75)[0]; OUT["joint_ticket"]["no_tpp_ticket_one_house"] = float(n1[n1.scenario == "no TPP ticket"].a_minus_b.iloc[0])
print("A. a minus b, by survey"); print(s.round(2).to_string(index=False)); print("   by house:", h.round(2).to_dict()); print("   four houses: %.2f (spread between houses %.2f, surveys from %.2f to %.2f) -> a %.2f, b %.2f. TPP-led tickets %.2f. The two houses that asked in November: %.2f. No TPP ticket, one house: %.2f" % (t["a_minus_b"], t["house_sd"], t["lowest"], t["highest"], t["a"], t["b"], OUT["joint_ticket"]["tpp_led"], OUT["joint_ticket"]["november_only"], OUT["joint_ticket"]["no_tpp_ticket_one_house"]))

# ---------------------------------------------------------------- B, C. districts and their level
OUT["districts"] = dict(all=F.districts(), left_out={str(y): F.districts(y) for y in F.ELECTIONS}); OUT["level"] = dict(all=F.level(), left_out={str(y): F.level(y) for y in F.ELECTIONS}); d, l = OUT["districts"]["all"], OUT["level"]["all"]
q = st["district"]["forecast: last lean + last margin + incumbent"]; assert [round(v, 2) for v in d["coef"]] == [q["last_lean"][0], q["last_margin"][0], q["INC"][0]] and abs(d["sd"] - q["sd"]) < 1e-9; w = nat["level_links"]["2008-2024 president"]; assert abs(l["constant"] - w["intercept"]) < 1e-9 and abs(l["left_out_error"] - w["left_out_rms"]) < 1e-9
print("\nB. district rule: lean %.2f (%.2f), last margin %.2f (%.2f), incumbent %.1f (%.1f); errors move together: lean-margin %.2f, lean-incumbent %.2f, margin-incumbent %.2f; county share %.1f, own error %.1f" % (*[v for p in zip(d["coef"], d["se"]) for v in p], *d["corr"].values(), d["county_share"], d["own_error"]))
print("C. level = %.1f (%.1f) + %.2f (%.2f) x gap; the two errors move together at %.2f; left-out error %.1f" % (l["constant"], l["se_constant"], l["slope"], l["se_slope"], l["corr"], l["left_out_error"]))
v = pd.read_csv(os.path.join(D, "ly_districts.csv")); v = v[~v.county.isin(F.ISL) & (v.year >= 2016)]; OUT["stands_again"] = dict(seats=len(v), rate=float((v.n_incumbents > 0).mean())); print("   sitting members who stood again, 2016 to 2024: %.2f over %d seats" % (OUT["stands_again"]["rate"], len(v)))

# ---------------------------------------------------------------- D. house records
hr = F.houses(); hr.round(2).to_csv(os.path.join(D, "house_record_2028.csv"), index=False, encoding="utf-8-sig"); OUT["houses"] = hr.round(3).replace({np.nan: None}).to_dict("records"); print("\nD. house records since 2022"); print(hr.round(1).to_string(index=False))

# ---------------------------------------------------------------- E. drift, a second look
p = pd.read_csv(os.path.join(D, "polls.csv")); z = p[(p.level == "president") & (p.year == 2024) & (p.sponsor_class == "media") & (p.days_before_vote > 30.44)].copy(); z["months"] = z.days_before_vote / 30.44; z["per_month"] = z.miss_raw / z.months; w = pd.read_csv(os.path.join(D, "president_waves.csv")); w = w[(w.cycle == 2024) & (w.months_out >= 1)]
b = z.groupby("house").agg(polls=("per_month", "size"), earliest_months=("months", "max"), typical_per_month=("per_month", F.rms), average_move=("miss_raw", "mean")); b.loc["TVBS (its own series)"] = [len(w), w.months_out.max(), F.rms(w.moved / w.months_out), w.moved.mean()]; b = b.drop("TVBS", errors="ignore"); o = b.drop("TVBS (its own series)"); OUT["drift_second_look_2024"] = dict(by_house=b.round(2).to_dict("index"), other_houses_typical=F.rms(o.typical_per_month), tvbs_same_recipe=float(b.typical_per_month.iloc[-1]))
print("\nE. 2024 campaign, move from poll to result per month left"); print(b.round(1).to_string()); print("   other houses %.1f a month, TVBS %.1f (every poll counted equally)" % (OUT["drift_second_look_2024"]["other_houses_typical"], OUT["drift_second_look_2024"]["tvbs_same_recipe"]))

# ---------------------------------------------------------------- F. list share against presidential share
n = pd.read_csv(os.path.join(D, "president_national.csv")).set_index("year"); lp = pd.read_csv(os.path.join(D, "list_polls.csv")); lp = lp[(lp.year == 2024) & (lp.party == "台灣民眾黨") & (lp.house == "TVBS")].set_index("field_end").shared_out; wv = pd.read_csv(os.path.join(D, "president_waves.csv")).query("cycle == 2024").set_index("date").third_share
rt = {"TVBS October 2023": float(lp["2023-10-17"] / wv["2023-10-24"]), "TVBS December 2023": float(lp["2023-12-21"] / wv["2023-12-21"]), "official result 2024": float(n.list_tpp[2024] / n.third_share[2024])}; OUT["list_over_presidential"] = dict(cases=rt, mean=float(np.mean(list(rt.values())))); print("\nF. TPP list share divided by its presidential share:", {k: round(x, 2) for k, x in rt.items()}, "mean %.2f" % OUT["list_over_presidential"]["mean"])

# ---------------------------------------------------------------- G. what moved
P = pol["president"]; dl, dt = drf["drift"]["line"], drf["third_drift"]["root"]; he = P["house_effect"]; lg = F.list_gap(); by = lambda x, k=1: " | ".join(f"{float(v):.{k}f}" for v in x.values()); kept = {str(int(x["year"])): x["kept"] for x in pol["third"] if x["level"] == "president"}
T = [  # setting, start value, start uncertainty, after conversation 2, uncertainty, used, moved, note
 ("Penalty against the ruling party, presidency", "+1.9", "1.5", f"+{P['printed']['mean']:.2f}", f"{P['printed']['se']:.1f}", "+1.9", "no", "壹電視's 2016 final added. The refit moves it from 1.95 to 1.99. Your ruling R2 stands"),
 ("Spread between houses", "4.8", "1.6 to 8.0", f"{he['pooled']:.2f}", by(he["by_year"]), "4.7", "slightly", "壹電視, EZchoice and 兩岸政策協會's last wave added for 2016"),
 ("Sampling error of a poll's gap", "2.4", "none", f"{he['sampling']:.2f}", "none", "2.4", "no", "each poll's own sample size is used where stated"),
 ("Joint ticket: a minus b", "0.50", "0.14", f"{t['a_minus_b']:.2f}", f"{t['house_sd']:.2f} between houses", "0.55", "yes", "nine surveys by four media houses, May to November 2023. Judgement: nobody has voted on a joint 藍白 ticket"),
 ("Joint ticket: a, to the KMT side", "0.65", "0.12", f"{t['a']:.3f}", "not identified", "0.675", "yes", "a + b stays at 0.80: a judgement, near the one cross-tabulation I found (美麗島, October 2023: just over 73% and under 10%)"),
 ("Joint ticket: b, to the DPP", "0.15", "0.08", f"{t['b']:.3f}", "not identified", "0.125", "yes", "as above"),
 ("No TPP ticket: a minus b", "0.25", "0.14", f"{OUT['joint_ticket']['no_tpp_ticket_one_house']:.2f}", "one house", "0.25", "no", "美麗島 in May 2023 is the only poll I found that asked. One house does not settle a setting, so the start value stays"),
 ("Third ticket keeps, below 20% polled", "0.50", "0.15", f"{np.mean([kept['2012'], kept['2016'], kept['2020']]):.2f}", by({k: kept[k] for k in ('2012', '2016', '2020')}, 2), "0.50", "no", "2016 moved from 0.73 to 0.71"),
 ("Drift of the lead, per month left", "2.6", "1.5 to 3.5", f"{dl['size']:.2f}", by(dl["by_campaign"]), "2.6", "no", f"TVBS only. In the 2024 campaign the other houses moved {OUT['drift_second_look_2024']['other_houses_typical']:.1f} a month against TVBS's {OUT['drift_second_look_2024']['tvbs_same_recipe']:.1f}"),
 ("Drift of the third ticket, per root-month", "4.3", "2.4 to 6.4", f"{dt['size']:.2f}", by(dt["by_campaign"]), "4.3", "no", "same data"),
 ("Fading of old polls, per root-month", "4.3", "none", f"{drf['staleness']['per_root_month']:.2f}", "none", "4.3", "no", "same data"),
 ("District level: constant", "2.3", "0.8", f"{l['constant']:.2f}", f"{l['se_constant']:.2f}", "2.3", "uncertainty", "the specification's 0.8 was rounded down; the fit gives 0.89"),
 ("District level: slope", "0.60", "0.05", f"{l['slope']:.2f}", f"{l['se_slope']:.3f}", "0.60", "no", f"drawn together with the constant (correlation {l['corr']:.2f})"),
 ("District: 2024 lean", "-0.60", "0.14", f"{d['coef'][0]:.2f}", f"{d['se'][0]:.2f}", "-0.60", "no", "the three are drawn together"),
 ("District: 2024 margin", "+0.46", "0.06", f"+{d['coef'][1]:.2f}", f"{d['se'][1]:.2f}", "+0.46", "no", f"correlation with the lean {d['corr']['lean_margin']:.2f}, with the incumbent {d['corr']['margin_incumbent']:.2f}"),
 ("District: incumbent", "+3.8", "1.0", f"+{d['coef'][2]:.1f}", f"{d['se'][2]:.1f}", "+3.8", "no", ""),
 ("District errors: county share, own", "3.3, 7.9", "none", f"{d['county_share']:.1f}, {d['own_error']:.1f}", "none", "3.3, 7.9", "no", ""),
 ("List gap minus presidential gap", "+8.7", "6.4", f"+{lg.mean():.1f}", f"{lg.std(ddof=1):.1f}", "+8.7", "no", ""),
 ("Error of the list-poll average", "8.5", "none", f"{drf['list_gap']['printed']['rms']:.1f}", "none", "8.5", "no", "鏡新聞's November 2023 list poll added; its December poll still counts as the final"),
 ("Shadow run 10: penalty and error with the undecided shared out", "+2.4, 8", "none", f"+{P['allocated']['mean']:.1f}, {P['allocated']['rms']:.1f}", "none", "+2.2, 8", "slightly", "follows from the 2016 additions"),
 ("Penalty, local races", "+4.1", "1.4", f"+{pol['chief']['penalty_printed']['mean_of_cycles']:.1f}", f"{pol['chief']['penalty_printed']['se']:.1f}", "+4.1", "no", "not used in the 2028 engine")]
tb = pd.DataFrame(T, columns=["setting", "start_value", "start_uncertainty", "after_conversation_2", "uncertainty_after", "engine_uses", "moved", "note"]); tb.to_csv(os.path.join(D, "parameter_table.csv"), index=False, encoding="utf-8-sig"); print("\nG. what moved"); print(tb.drop(columns="note").to_string(index=False))
json.dump(OUT, open(os.path.join(D, "diagnostics_engine.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
