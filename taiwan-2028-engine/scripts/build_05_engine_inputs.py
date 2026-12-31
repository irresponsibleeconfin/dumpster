# -*- coding: utf-8 -*-
"""build_05_engine_inputs.py - writes the engine's input files for the first time.

PLAIN-LANGUAGE WALKTHROUGH
 Creates, in engine/inputs:
   settings_2028.csv            every number you may want to change, with its uncertainty, its status and one plain sentence
   presidential_polls_2028.csv  empty, with its column headings
   list_polls_2028.csv          empty, with its column headings
   ly_baseline_2028.csv         the 2024 map from data/, plus the columns the engine reads
   house_record_2028.csv        each polling house's lean and record since 2022, from fit_05
 and in engine/test_inputs the same files with MADE-UP polls, so that you can see the engine work.
 The fitted numbers are read from the diagnostics files, not typed.
 IT NEVER OVERWRITES. If a file is already there it is left alone, because by then it holds your entries. To start again,
 delete the file yourself and run this.

RUN: python3 build_05_engine_inputs.py   (after fit_01 to fit_05)"""
import csv, os
import numpy as np, pandas as pd
import engine_fits as F
D = F.D; E = os.path.join(os.path.dirname(D), "engine"); eng, pol, drf, nat = F.stored("engine"), F.stored("polls"), F.stored("drift_list"), F.stored("national")
d, l, j = eng["districts"]["all"], eng["level"]["all"], eng["joint_ticket"]; seen = lambda x: "|".join(f"{float(v):.2f}" for v in x.values()); SP = "diagnostics_polls.json"; SD = "diagnostics_drift_list.json"; SE = "diagnostics_engine.json"
TE, VS, RG, TD = "typical error", "values seen in past campaigns; one is picked for each simulated election", "range", "times or divided by"
S = [  # name, value, uncertainty, what the uncertainty is, status, plain sentence, source
("# THIS RUN",),
("run_label", "TEST", "", "", "yours", "The name printed on every page. While it says TEST, every page is stamped as a test and nothing is logged as an edition.", ""),
("forecast_date", "", "", "", "yours", "The day the forecast is made, as 2027-02-15. Blank means today. Polls dated later are ignored. Fill it in for an edition, so that the run can be repeated.", ""),
("vote_date", "2028-01-15", "", "", "assumption", "Polling day. The Commission has not set it. The last four votes fell between 11 and 16 January, and this is the only Saturday in that window in 2028.", "中央選舉委員會 has not announced it, as of 31 December 2026"),
("vote_date_announced", "no", "", "", "yours", "Type yes once the Commission has set the date.", ""),
("draws", 1200000, "", "", "your ruling", "How many elections are simulated. At this count an edition takes a minute or two and needs about 3 GB of free memory.", "ruling of 1 January 2027"),
("seed", 7, "", "", "your brief", "The starting point of the random numbers. The same seed gives the same results.", ""),
("ruling_party", "DPP", "", "", "fact", "The party holding the presidency. The poll penalty runs against it.", ""),
("# YOUR ODDS: 藍白合",),
("odds_joint_ticket", 50, "", "", "TEST ONLY: yours to set", "Chance in percent that the KMT and TPP run one presidential ticket.", "ruling R1"),
("odds_separate_tickets", 35, "", "", "TEST ONLY: yours to set", "Chance in percent that both run their own, as in 2024.", "ruling R1"),
("odds_no_tpp_ticket", 15, "", "", "TEST ONLY: yours to set", "Chance in percent that the TPP runs nobody and there is no deal, as in 2020.", "ruling R1"),
("odds_are_mine", "no", "", "", "yours", "Type yes once the three odds above are your own. An edition will not run until you do.", ""),
("# YOUR ODDS: WHO THE KMT NOMINATES. Add a line for anyone else, copying the pattern.",),
("nominee: 蔣萬安", "", "", "", "NEEDED FROM YOU", "Chance in percent. Every person with odds needs at least one poll that names them. Write the name exactly as in the poll file.", ""),
("nominee: 鄭麗文", "", "", "", "NEEDED FROM YOU", "As above.", ""),
("# STEP 1. WHERE THE RACE STANDS TODAY",),
("tpp_party_support", "", 4.0, TE, "needed only if no three-way poll exists", "The TPP's party support in percent, among those who name a party. It stands in for the TPP candidate's share, and for its list share, until polls ask about them.", "the error of 4 is a judgement"),
("sampling_error", 2.4, "", "", "fitted", "Sampling error of one poll's KMT-DPP gap, in points. Used only when a poll does not state its sample size.", SP),
("house_spread", 4.7, seen(pol["president"]["house_effect"]["by_year"]), VS, "fitted, thin", "How far apart polling houses really are, in points, beyond sampling error.", SP + ": 2012, 2016, 2020, 2024"),
("poll_fading", 4.3, "", "", "fitted", "How fast an old poll loses weight, in points per root-month.", SD),
("largest_house_weight", 33.3, "", "", "specification", "The most weight one house may carry, in percent.", ""),
("largest_house_weight_from", 4, "", "", "specification", "That limit applies once this many houses are in.", ""),
("use_house_leans", 1, "", "", "switch", "1 takes each house's lean off its poll, 0 does not. Shadow run 3 sets it to 0.", ""),
("share_out_undecided", 0, "", "", "ruling R3", "0 reads the lead as printed. Shadow run 10 sets it to 1.", ""),
("override_lead_today", "", "", "", "yours, normally blank", "Your own KMT-DPP gap in points, to overrule the poll average. The version without it is then printed beside the headline, at the same size.", "specification, section 7"),
("# STEP 2. DRIFT UNTIL POLLING DAY",),
("drift_lead", 2.6, seen(drf["drift"]["line"]["by_campaign"]), VS, "ruling R6; fitted, thin", "How far the KMT-DPP lead moves, in points for each month left.", SD + ": TVBS, 2012, 2016, 2020, 2024"),
("drift_centre", 0, "", "", "ruling R6", "Points per month in one direction. Zero means neither side is favoured. Minus is towards the DPP.", ""),
("drift_tpp_candidate", 4.3, seen(drf["third_drift"]["root"]["by_campaign"]), VS, "fitted, thin", "How far the TPP candidate's share moves, in points per root-month.", SD + ": 2012, 2016, 2024"),
("# STEP 3. FROM THE FINAL POLLS TO THE VOTE",),
("poll_penalty", 1.9, 1.5, TE, "ruling R2; thin", "Points by which the ruling party does worse than its final polls. It cannot be told apart from zero.", SP + ": the refit gives 1.99"),
("poll_to_vote_error", 4.0, "", "", "judgement", "Typical miss of the final poll average, in points. Large misses are more common than a bell curve allows (t-distribution, 5 degrees of freedom).", SP),
("third_low_mark", 20, "", "", "fitted, thin", "At or below this polled share, a third presidential ticket keeps the share on the next line.", SP),
("third_keeps_low", 0.50, 0.15, TE, "fitted, thin", "Part of its polled share that a small third ticket keeps on the day.", SP + ": 0.32, 0.71, 0.43"),
("third_high_mark", 25, "", "", "fitted, thin", "At or above this polled share it keeps the share on the next line. Between the two marks the engine uses a straight line.", SP),
("third_keeps_high", 0.95, 0.05, TE, "fitted, thin", "Part of its polled share that a large third ticket keeps on the day.", SP + ": 柯文哲 kept 0.98"),
("# STEP 4. 藍白合: WHERE TPP VOTERS GO. Judgement: no joint 藍白 ticket has ever faced a vote",),
("joint_to_kmt_side", 0.675, 0.12, TE, "judgement, from 2023 polls", "Share of TPP voters who follow a joint ticket. This minus the next line is 0.55, from nine surveys by four media houses.", SE + "; joint_ticket_pairs_input.csv"),
("joint_to_dpp", 0.125, 0.08, TE, "judgement, from 2023 polls", "Share of TPP voters who go to the DPP instead. The rest stay home.", SE),
("noticket_to_kmt_side", 0.50, 0.12, TE, "judgement", "Share of TPP voters who back the KMT when the TPP runs nobody and there is no deal.", "one poll, 美麗島 in May 2023, points lower: 0.15 net against 0.25 here"),
("noticket_to_dpp", 0.25, 0.08, TE, "judgement", "Share of them who back the DPP.", ""),
("joint_polls_needed", 3, "", "", "specification", "Once this many media houses have asked about the real joint ticket, their average replaces the arithmetic above.", ""),
("# STEP 5. THE AVERAGE DISTRICT MARGIN",),
("level_constant", round(l["constant"], 2), round(l["se_constant"], 2), TE, "fitted, thin", "Average district margin when the presidential gap is zero: slightly on the blue side.", SE + ": 2008 to 2024"),
("level_slope", round(l["slope"], 3), round(l["se_slope"], 3), TE, "fitted, thin", "How much of the presidential gap reaches the average district.", SE),
("level_correlation", round(l["corr"], 2), "", "", "fitted, thin", "How the errors of the two lines above move together.", SE),
("level_error", 3.0, "", "", "fitted, thin", "Typical miss of the average district margin, in points.", "diagnostics_national.json"),
("# STEP 6. EACH DISTRICT",),
("district_lean", round(d["coef"][0], 3), round(d["se"][0], 3), TE, "fitted", "Points of margin for each point the district leaned to the DPP in 2024.", SE + ": 280 seats"),
("district_margin", round(d["coef"][1], 3), round(d["se"][1], 3), TE, "fitted", "How much of its 2024 margin a district keeps.", SE),
("district_incumbent", round(d["coef"][2], 2), round(d["se"][2], 2), TE, "fitted", "What a sitting member standing again is worth, in points.", SE),
("corr_lean_margin", round(d["corr"]["lean_margin"], 2), "", "", "fitted", "How the errors of the three lines above move together. The engine draws the three as one.", SE),
("corr_lean_incumbent", round(d["corr"]["lean_incumbent"], 2), "", "", "fitted", "As above.", SE),
("corr_margin_incumbent", round(d["corr"]["margin_incumbent"], 2), "", "", "fitted", "As above.", SE),
("county_share", 3.3, "", "", "ruling R9", "The part of a district's error it shares with the rest of its county, in points.", SE),
("own_error", 7.9, "", "", "ruling R9", "The part that is its own. Together with the line above: 8.6.", SE),
("own_error_shape", 8, "", "", "ruling R9", "Degrees of freedom of that error. Lower means more large surprises.", "diagnostics_structural.json"),
("stands_again", 0.83, "", "", "fitted", "Chance that a sitting member stands again, until nominations close. Then fill in INC_2028 in ly_baseline_2028.csv.", SE + ": 213 seats, 2016 to 2024"),
("# STEP 7. DISTRICTS WHERE THE TPP AND THE KMT BOTH STAND",),
("rival_gain", 0.35, 0.15, TE, "judgement", "Points the main blue candidate gains for each point of a TPP rival who does not stand. Kept between 0 and 0.7.", "the two readings are 0.17 and about 0.6"),
("# STEP 8. THE PARTY LIST",),
("list_gap_shift", 8.7, 6.4, TE, "fitted, thin", "The KMT-DPP gap on the list is this much bluer than the presidential gap.", SE + ": 4.0, 7.9, 17.9, 5.0"),
("list_poll_weight", 50, "", "", "specification", "Weight in percent of the list polls against the line above, once there are list polls.", ""),
("list_poll_correction", 0, 5.0, TE, "fitted, thin", "Correction to the list polls' KMT-DPP gap.", SD + ": three elections"),
("list_poll_error", 8.5, "", "", "fitted, thin", "Typical miss of the list polls' KMT-DPP gap, in points.", SD),
("tpp_list_drift", 2.0, "", "", "judgement", "How far the TPP's list share moves, in points per root-month.", ""),
("tpp_list_over_candidate", 0.81, 4.0, "typical error, in points of list share", "fitted on one campaign", "If there is neither a list poll nor a figure for party support, the TPP's list share starts at this part of its candidate's share.", SE + ": 0.81, 0.79 and 0.83 in 2023-24"),
("list_kept_mark", 10, "", "", "fitted, thin", "At or above this polled share a third party keeps the share on the next line, below it the one after.", SD),
("list_kept_high", 1.0, 0.08, TE, "fitted, thin", "Part of its polled list share that a larger third party keeps.", SD),
("list_kept_low", 0.85, 1.3, TD, "fitted, thin", "Part of its polled list share that a smaller third party keeps.", SD),
("others_list_share", 12, 5, TE, "judgement", "List vote of all other parties together, in percent.", "20.8, 29.0, 21.4 and 7.2 since 2012"),
("other_party_clears", 0.25, "", "", "judgement", "Chance that one of them reaches 5%.", "2012, 2016 and 2020 yes; 2024 no"),
("other_party_size", 7, "5 to 9", RG, "judgement", "Its list share if it does, anywhere in the range.", "winners took 5.5 to 9.0 since 2012"),
("list_seats", 34, "", "", "rule", "Seats handed out from the party list.", "憲法增修條文第四條"),
("list_threshold", 5, "", "", "rule", "A party needs this share, in percent, to get any of them.", "憲法增修條文第四條"),
("# STEP 9. SEATS OUTSIDE THE FORMULA",),
("islands_kmt_holds", 0.90, "", "", "judgement", "Chance that the KMT holds 金門, and the same for 連江. Otherwise an independent wins.", "the DPP has won neither since 2012"),
("indigenous_kmt", 3, "", "", "judgement", "Indigenous seats for the KMT.", "2020 and 2024"),
("indigenous_dpp", 2, "", "", "judgement", "Indigenous seats for the DPP.", "2020 and 2024"),
("indigenous_other", 1, "", "", "ruling R8", "Indigenous seats for neither camp: 高金素梅.", "2020 and 2024"),
("indigenous_seat_moves", 0.15, "", "", "judgement", "Chance that one seat moves between the KMT and the DPP, equally likely either way.", ""),
("# WHAT IS PRINTED, AND WHEN A NEW EDITION IS DUE",),
("no_poll_error", 16, "", "", "ruling R6", "Typical error of assuming a tie. Shadow run 9.", SD + ": 16.2 over four elections"),
("no_poll_beside_until_months", 6, "", "", "ruling R6", "Until this many months before the vote, the version with no polls is printed beside the headline.", ""),
("trigger_lead", 3, "", "", "specification", "A new edition is due if the average lead moves by this many points.", ""),
("trigger_tpp_list", 7, "", "", "specification", "And if the TPP's list average crosses this share.", ""),
("# SHADOW RUNS: THE SIZE OF EACH EDIT",),
("shadow_1_drift_centre", -1.1, "", "", "specification", "Run 1. Leads shrink towards the DPP by this many points a month.", SD + ": half the average early move"),
("shadow_2_penalty", 4, "", "", "specification", "Run 2b. The poll penalty at the size found in local elections. Run 2a sets it to zero.", ""),
("shadow_4_weight", 0.5, "", "", "specification", "Run 4. How much a district poll counts, against 1 for full weight.", ""),
("shadow_5_open_seat", 4.3, "", "", "specification", "Run 5. Points an open seat moves against the party that held it.", ""),
("shadow_6_list_factor", 0.7, "", "", "specification", "Run 6. The TPP's list share is multiplied by this under a joint ticket.", ""),
("shadow_7_tpp_contests", 20, "", "", "specification", "Run 7. Districts the TPP contests on separate tickets. It contested 10 in 2024. The extra ones are picked at random each time.", ""),
("shadow_8_low", 0.3, "", "", "specification", "Run 8a. a minus b under a joint ticket.", ""),
("shadow_8_high", 0.7, "", "", "specification", "Run 8b. a minus b under a joint ticket.", ""),
("shadow_10_penalty", 2.2, "", "", "fitted, thin", "Run 10. The penalty that goes with sharing out the undecided.", SP),
("shadow_10_error", 8, "", "", "fitted, thin", "Run 10. The error that goes with it.", SP),
("# INTERNAL SWITCHES. Leave these alone: the shadow runs use them",),
("no_polls", 0, "", "", "switch", "Run 9 sets it to 1.", ""), ("district_poll_weight", 0, "", "", "switch", "Run 4 raises it.", ""), ("district_poll_shift", -5, "", "", "specification", "Points added to a district poll before use. They read too blue by about 5.", SP),
("open_seat_penalty", 0, "", "", "ruling R4", "Run 5 raises it. Zero means no open-seat term.", ""), ("joint_list_factor", 1, "", "", "switch", "Run 6 lowers it.", ""), ("tpp_contests_districts", "", "", "", "switch", "Run 7 fills it in. Blank means as in 2024.", "")]

def write(path, rows):
    if os.path.exists(path): print("left alone (already there):", os.path.relpath(path, E)); return False
    with open(path, "w", encoding="utf-8-sig", newline="") as h: csv.writer(h, lineterminator="\r\n").writerows(rows)
    print("written:", os.path.relpath(path, E)); return True
HEAD = ["name", "value", "uncertainty", "uncertainty_is", "status", "plain_sentence", "source"]; rows = [HEAD] + [list(x) + [""] * (len(HEAD) - len(x)) for x in S]; assert {len(x) for x in rows} == {len(HEAD)} and len({x[0] for x in rows}) == len(rows)
PC = ["house", "sponsor_class", "sponsor", "mode", "field_start", "field_end", "published", "n", "ballot", "kmt_nominee", "dpp_candidate", "tpp_candidate", "dpp_pct", "kmt_pct", "tpp_pct", "other_pct", "undecided_pct", "real_ticket", "source", "note"]
LC = ["house", "sponsor_class", "sponsor", "mode", "field_start", "field_end", "published", "n", "dpp_pct", "kmt_pct", "tpp_pct", "others_pct", "undecided_pct", "source", "note"]

# ---------------------------------------------------------------- the district map
m = pd.read_csv(os.path.join(D, "ly_baseline_2028.csv"), dtype=str, keep_default_na=False); num = pd.to_numeric(m.margin_2024, errors="coerce"); tpp = pd.to_numeric(m.tpp_candidate_share_2024); isl = m.county.isin(F.ISL)
m["sitting_side"] = np.where(m.seat_empty == "1", 0, np.where(num < 0, -1, 1)); main = m.nongreen_party == "台灣民眾黨"
m["nongreen_party_2028"] = np.where(main, "TPP", "KMT"); m["independent_member"] = np.where(m.district == "苗栗縣1", "1", ""); m["tpp_rival_share_2024"] = np.where((tpp > 0) & ~main & ~isl, m.tpp_candidate_share_2024, ""); m["district_poll_gap"] = ""
assert (m.tpp_rival_share_2024 != "").sum() == 6 and (m.nongreen_party_2028 == "TPP").sum() == 2 and (m.sitting_side == 0).sum() == 8
MAP = [list(m.columns)] + m.values.tolist(); hr = pd.read_csv(os.path.join(D, "house_record_2028.csv"), dtype=str, keep_default_na=False); hr.loc[hr.house == "美麗島電子報", "own_record"] = ""  # ruling of 1 January 2027: it counts like any other house
HR = [list(hr.columns)] + hr.values.tolist()
os.makedirs(os.path.join(E, "inputs"), exist_ok=True); os.makedirs(os.path.join(E, "test_inputs"), exist_ok=True); I = lambda f: os.path.join(E, "inputs", f); X = lambda f: os.path.join(E, "test_inputs", f)
write(I("settings_2028.csv"), rows); write(I("presidential_polls_2028.csv"), [PC]); write(I("list_polls_2028.csv"), [LC]); write(I("ly_baseline_2028.csv"), MAP); write(I("house_record_2028.csv"), HR)

# ---------------------------------------------------------------- made-up polls for the test
def test_rows():
    out = []
    for r in rows:
        r = list(r)
        if r[0] == "forecast_date": r[1] = "2027-10-15"
        if r[0] == "nominee: 蔣萬安": r[0], r[1], r[4] = "nominee: TEST A", 60, "MADE UP"
        if r[0] == "nominee: 鄭麗文": r[0], r[1], r[4] = "nominee: TEST B", 40, "MADE UP"
        out.append(r)
    return out
U = "MADE UP for testing"; pl = lambda h, md, f, n, b, who, dp, k, t, o, u, real="": [h, "media", h, md, "", f, f, n, b, who, "TEST DPP", "TEST TPP" if b == "three-way" else "", dp, k, t, o, u, real, U, U]
P = [pl("TVBS", "dual", "2027-10-10", 1100, "three-way", "TEST A", 35, 33, 15, "", 17), pl("TVBS", "dual", "2027-10-10", 1100, "three-way", "TEST B", 41, 24, 18, "", 17), pl("聯合報", "dual", "2027-10-02", 1050, "three-way", "TEST A", 32, 32, 14, "", 22),
     pl("ETtoday", "online", "2027/9/28", 1500, "three-way", "TEST A", 36, 37, 13, "", 14), pl("鏡新聞", "dual", "2027-09-20", "", "two-way", "TEST A", 43, 38, "", "", 19), pl("美麗島電子報", "landline", "2027-10-12", 1070, "three-way", "TEST A", 40, 29, 14, "", 17), pl("美麗島電子報", "landline", "2027-10-12", 1070, "three-way", "TEST B", 46, 19, 18, "", 17),
     pl("TVBS", "dual", "2027-10-10", 1100, "joint ticket", "TEST A", 40, 45, "", "", 15, "no")]
L = [["TVBS", "media", "TVBS", "dual", "", "2027-10-10", "2027-10-11", 1100, 30, 33, 12, 7, 18, U, U], ["鏡新聞", "media", "鏡電視", "dual", "", "2027-09-20", "2027-09-22", 1080, 31, 32, 11, 8, 18, U, U]]
write(X("settings_2028.csv"), test_rows()); write(X("presidential_polls_2028.csv"), [PC] + P); write(X("list_polls_2028.csv"), [LC] + L); write(X("ly_baseline_2028.csv"), MAP); write(X("house_record_2028.csv"), HR)
print("settings lines:", sum(1 for x in S if len(x) > 1))
