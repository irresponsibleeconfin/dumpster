# -*- coding: utf-8 -*-
"""update_01_conv2_inputs.py - enters what conversation 2 found into the hand-entered poll files. Run once.

PLAIN-LANGUAGE WALKTHROUGH
 Reads the three _input files and exports_needed.csv as text, so nothing else in them is reformatted, and then
   1. corrects dates, methods and sources on five rows whose figures were already right (P187, P189, P190, P193, P198);
   2. adds three 2016 finals and twelve 2023 presidential polls to polls_input.csv (P200 to P214);
   3. adds one 2023 party-list poll and corrects one 2020 row in list_polls_input.csv;
   4. writes joint_ticket_pairs_input.csv: the 2023 polls that asked about separate tickets and a joint 藍白 ticket in the
      same survey;
   5. records in exports_needed.csv what happened to the last six TVBS releases.
 It stops if a row it expects is missing or was already changed, so running it twice does no harm.
 Every figure was read on 31 December 2026. "worked back" means the release printed the new figure and the change.

RUN: python3 update_01_conv2_inputs.py   then build_03, fit_02 and fit_04 again."""
import csv, os
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
def load(f): return list(csv.reader(open(os.path.join(D, f), encoding="utf-8-sig", newline="")))
def save(f, r):
    with open(os.path.join(D, f), "w", encoding="utf-8-sig", newline="") as h: csv.writer(h, lineterminator="\n").writerows(r)

# ---------------------------------------------------------------- 1 and 2. presidential polls
r = load("polls_input.csv"); H = r[0]; c = {k: i for i, k in enumerate(H)}; by = {x[0]: x for x in r[1:]}
assert "P199" in by and "P200" not in by, "polls_input.csv is not the conversation 1 version: nothing changed"
def edit(pid, **kw):
    for k, v in kw.items(): by[pid][c[k]] = v
edit("P187", source="https://www.kmt.org.tw/2016/01/108.html (the party's own release, 4 January 2016) ; https://newtalk.tw/news/view/2016-01-04/68766")
edit("P189", published="2019-12-16", source=by["P189"][c["source"]] + " ; https://tw.news.yahoo.com/他解讀最新民調-小英贏韓300萬票-040009208.html", note="figures from 風傳媒's table of final polls; a report of 17 December 2019 says the paper published them the day before, so this final is 26 days old on polling day")
edit("P190", published="2019-12-26", undecided_pct="24.18", source=by["P190"][c["source"]] + " ; https://www.chinatimes.com/realtimenews/20191226001648-260407", note="figures from 風傳媒's table; 中時新聞網 of 26 December 2019 gives the same figures and the undecided share")
edit("P193", source="https://www.ettoday.net/news/20191230/1612825.htm (the house's own release) ; https://newtalk.tw/news/view/2019-12-30/347524")
edit("P198", house="綠黨/展欣民調", executor="展欣民調", mode="dual", mode_basis="stated", field_start="2019-12-29", field_end="2019-12-30", n="1044", undecided_pct="19.0", evidence="search extract", source="https://news.ltn.com.tw/news/politics/breakingnews/3025502 ; " + by["P198"][c["source"]], note="party-paid. Fieldwork, sample and undecided from 自由時報電子報, 31 December 2019; same figures as 風傳媒's table")
B = "all or voting-intention sample"
def add(pid, year, house, cls, sponsor, mode, basis, f0, f1, pub, n, g, b, o, u, ev, src, note, ex=None): r.append([pid, str(year), "president", "全國", "green_v_nongreen", house, ex or house, cls, sponsor, mode, basis, f0, f1, pub, n, g, b, o, u, B, "", ev, src, note])
T, NS = "telephone_unspecified", "not stated"
add("P200", 2016, "兩岸政策協會", "association", "兩岸政策協會", T, NS, "", "", "2016-01-05", "", "45.2", "16.3", "16.1", "", "search extract", "https://www.chinatimes.com/realtimenews/20160105003153-260509", "the association's last wave, released 5 January 2016; replaces its late-December wave in the fit")
add("P201", 2016, "壹電視", "media", "壹電視", T, NS, "", "", "2016-01-05", "", "38.7", "16.4", "", "", "search extract", "https://www.chinatimes.com/realtimenews/20160105000867-260514", "final poll as reported by 旺報 on 5 January 2016; 宋楚瑜 and method not shown")
add("P202", 2016, "EZchoice/典通", "association", "EZchoice", "mixed", "stated", "", "", "2016-01-05", "", "38.4", "16.8", "13.6", "", "search extract", "https://www.ettoday.net/news/20160105/625279.htm", "telephone and mobile-app sample; a survey platform paying for its own poll", "典通民調中心")
add("P203", 2024, "聯合報", "media", "聯合報", T, NS, "", "", "2023-05-21", "", "28.0", "24.0", "22.0", "", "search extract", "https://www.storm.mg/article/4875548", "date and figures as quoted by 風傳媒 on 27 September 2023")
add("P204", 2024, "美麗島電子報", "media", "美麗島電子報", T, NS, "", "", "2023-05-04", "", "35.4", "26.0", "22.0", "", "search extract", "https://www.ettoday.net/news/20230504/2492421.htm", "also asked the joint ticket and a two-way race: see joint_ticket_pairs_input.csv")
add("P205", 2024, "美麗島電子報", "media", "美麗島電子報", T, NS, "", "", "2023-06-30", "", "35.9", "17.1", "28.6", "", "search extract", "https://www.ettoday.net/news/20230630/2530410.htm", "also asked the joint ticket")
add("P206", 2024, "聯合報", "media", "聯合報", T, NS, "2023-09-22", "2023-09-25", "2023-09-26", "", "30.0", "20.0", "21.0", "", "search extract", "https://www.nownews.com/news/6269430 ; https://www.storm.mg/article/4875548", "also asked the joint ticket")
add("P207", 2024, "鏡新聞", "media", "鏡電視", T, NS, "", "", "2023-09-27", "", "33.3", "16.4", "28.0", "", "search extract", "https://news.tvbs.com.tw/politics/2255628", "quoted in TVBS新聞網's report of 27 September 2023")
add("P208", 2024, "ETtoday", "media", "ETtoday", "online", "stated", "2023-10-15", "2023-10-16", "2023-10-18", "1582", "34.7", "27.4", "25.5", "", "page read", "https://www.ettoday.net/news/20231018/2604670.htm", "the house's own release; also asked the joint ticket")
add("P209", 2024, "鏡新聞", "media", "鏡電視", T, NS, "", "", "2023-10-18", "", "32.1", "18.7", "24.8", "", "search extract", "https://www.storm.mg/article/4885743", "")
add("P210", 2024, "美麗島電子報", "media", "美麗島電子報", "landline", "stated", "2023-10-24", "2023-10-25", "", "1070", "33.7", "24.6", "23.9", "11.9", "page read", "https://www.nownews.com/news/6291647 ; https://tw.news.yahoo.com/最新民調-藍白合-可打敗賴清德-若-柯郭配-103007490.html", "monthly national poll, not the tracking series; also asked the joint ticket")
add("P211", 2024, "ETtoday", "media", "ETtoday", "online", "stated", "2023-10-27", "2023-10-28", "2023-10-30", "", "33.8", "28.3", "26.1", "", "search extract", "https://www.storm.mg/article/4890967 ; https://news.tvbs.com.tw/politics/2299441", "three-way figures as restated in the next wave's report")
add("P212", 2024, "鏡新聞", "media", "鏡電視", "dual", "stated", "2023-10-29", "2023-10-30", "2023-11-01", "1080", "30.8", "20.7", "26.1", "", "search extract", "https://www.chinatimes.com/realtimenews/20231101002595-260407", "")
add("P213", 2024, "ETtoday", "media", "ETtoday", "online", "stated", "2023-11-07", "2023-11-07", "2023-11-09", "1163", "34.9", "27.3", "26.0", "", "page read", "https://news.tvbs.com.tw/politics/2299441 ; https://chinatimes.com/realtimenews/20231110000438-263101", "also asked the joint ticket")
add("P214", 2024, "ETtoday", "media", "ETtoday", "online", "stated", "2023-11-13", "2023-11-14", "2023-11-14", "1198", "34.2", "28.0", "27.4", "", "page read", "https://www.ettoday.net/news/20231114/2623008.htm ; https://www.ettoday.net/news/20231114/2623011.htm", "the house's own release; also asked the joint ticket")
assert {len(x) for x in r} == {len(H)}; save("polls_input.csv", r)

# ---------------------------------------------------------------- 3. party-list polls
q = load("list_polls_input.csv"); h = {k: i for i, k in enumerate(q[0])}; g = [x for x in q if x[h["house"]] == "綠黨 (執行單位不詳)"]; assert len(g) == 1; g = g[0]
g[h["house"]], g[h["mode"]], g[h["field_start"]], g[h["field_end"]], g[h["n"]] = "綠黨/展欣民調", "dual", "2019-12-29", "2019-12-30", "1044"; g[h["source"]] = "https://news.ltn.com.tw/news/politics/breakingnews/3025502 (method) ; " + g[h["source"]]
n = [""] * len(q[0])
for k, v in dict(year="2024", house="鏡新聞", mode="dual", field_start="2023-11-15", field_end="2023-11-16", n="1112", sponsor_class="media", sponsor="鏡電視", source="https://www.mnews.tw/story/20231117nm002 (the house's own release)").items(): n[h[k]] = v
n[h["民主進步黨"]], n[h["中國國民黨"]], n[h["台灣民眾黨"]] = "28.1", "34.6", "17.8"; i = next(i for i, x in enumerate(q) if x[h["house"]] == "鏡新聞"); q.insert(i, n); save("list_polls_input.csv", q)

# ---------------------------------------------------------------- 4. joint-ticket pairs
P = ["pair_id", "house", "sponsor_class", "field_start", "field_end", "published", "n", "ballot_alone", "scenario", "dpp_alone", "kmt_alone", "tpp_alone", "kuo_alone", "joint_pct", "dpp_joint", "kuo_joint", "used", "why_not", "basis", "source"]
M5, M6, M10, U9, U11, E10, E7, E14 = "https://www.ettoday.net/news/20230504/2492421.htm", "https://www.ettoday.net/news/20230630/2530410.htm", "https://tw.news.yahoo.com/最新民調-藍白合-可打敗賴清德-若-柯郭配-103007490.html ; https://www.nownews.com/news/6291647", "https://www.nownews.com/news/6269430", "https://news.tvbs.com.tw/politics/2304069 ; https://www.chinatimes.com/realtimenews/20231114000952-260407", "https://www.ettoday.net/news/20231018/2604670.htm", "https://chinatimes.com/realtimenews/20231110000438-263101", "https://www.ettoday.net/news/20231114/2623008.htm"
W = "https://news.tvbs.com.tw/politics/2269517"; ML, UD, ET = "美麗島電子報", "聯合報", "ETtoday"; K, L, Z = "KMT-led", "TPP-led", "either order"
rows = [
 ["J01", ML, "media", "", "", "2023-05-04", "", "three-way", K, 35.4, 26.0, 22.0, "", 46.6, 40.7, "", 1, "", "printed", M5],
 ["J02", ML, "media", "", "", "2023-06-30", "", "three-way", L, 35.9, 17.1, 28.6, "", 44.4, 38.3, "", 1, "", "printed", M6],
 ["J03", ML, "media", "", "", "2023-09", "", "three-way", K, 40.0, 22.4, 21.6, "", 41.8, 43.4, "", 1, "", "worked back from the change stated in the October release", M10],
 ["J04", ML, "media", "", "", "2023-09", "", "three-way", L, 40.0, 22.4, 21.6, "", 43.2, 41.5, "", 1, "", "worked back from the change stated in the October release", M10],
 ["J05", ML, "media", "2023-10-24", "2023-10-25", "", 1070, "three-way", K, 33.7, 24.6, 23.9, "", 46.1, 36.8, "", 1, "", "printed", M10],
 ["J06", ML, "media", "2023-10-24", "2023-10-25", "", 1070, "three-way", L, 33.7, 24.6, 23.9, "", 47.4, 35.3, "", 1, "", "printed", M10],
 ["J07", "TVBS", "media", "", "2023-09-26", "2023-09-27", "", "three-way", Z, 36, 26, 28, "", 50, 40, "", 1, "", "printed", "https://news.tvbs.com.tw/politics/2255628"],
 ["J08", UD, "media", "2023-09-22", "2023-09-25", "2023-09-26", "", "three-way", Z, 30, 20, 21, "", 47, 32, "", 1, "", "printed", U9],
 ["J09", UD, "media", "2023-09-22", "2023-09-25", "2023-09-26", "", "four-way with 郭台銘", Z, 28, 18, 20, 10, 36, 28, 12, 1, "", "printed", U9],
 ["J10", UD, "media", "2023-11-08", "2023-11-11", "2023-11-14", 1149, "four-way with 郭台銘", K, 26, 18, 21, 7, 35, 30, 11, 1, "", "printed", U11],
 ["J11", UD, "media", "2023-11-08", "2023-11-11", "2023-11-14", 1149, "four-way with 郭台銘", L, 26, 18, 21, 7, 36, 31, 9, 1, "", "printed", U11],
 ["J12", ET, "media", "2023-10-15", "2023-10-16", "2023-10-18", 1582, "three-way", K, 34.7, 27.4, 25.5, "", 42.6, 37.4, "", 1, "", "printed", E10],
 ["J13", ET, "media", "2023-10-15", "2023-10-16", "2023-10-18", 1582, "three-way", L, 34.7, 27.4, 25.5, "", 43.5, 35.6, "", 1, "", "printed", E10],
 ["J14", ET, "media", "2023-10-15", "2023-10-16", "2023-10-18", 1582, "four-way with 郭台銘", K, 33.6, 26.7, 22.1, 9.7, 38.3, 35.1, 10.3, 1, "", "printed", E10],
 ["J15", ET, "media", "2023-10-15", "2023-10-16", "2023-10-18", 1582, "four-way with 郭台銘", L, 33.6, 26.7, 22.1, 9.7, 39.0, 34.0, 8.8, 1, "", "printed", E10],
 ["J16", ET, "media", "2023-11-07", "2023-11-07", "2023-11-09", 1163, "three-way", K, 34.9, 27.3, 26.0, "", 40.4, 37.0, "", 1, "", "printed", E7],
 ["J17", ET, "media", "2023-11-07", "2023-11-07", "2023-11-09", 1163, "three-way", L, 34.9, 27.3, 26.0, "", 42.2, 36.2, "", 1, "", "printed", E7],
 ["J18", ET, "media", "2023-11-13", "2023-11-14", "2023-11-14", 1198, "three-way", K, 34.2, 28.0, 27.4, "", 41.6, 37.1, "", 1, "", "printed", E14],
 ["J19", ET, "media", "2023-11-13", "2023-11-14", "2023-11-14", 1198, "three-way", L, 34.2, 28.0, 27.4, "", 39.6, 36.2, "", 1, "", "printed", E14],
 ["J20", "世界城市發展交流協會/趨勢民調", "association", "", "", "2023-10-11", "", "three-way", K, 32.2, 22.6, 30.4, "", 46.4, 40.2, "", 0, "paid for by an association", "printed", W],
 ["J21", "世界城市發展交流協會/趨勢民調", "association", "", "", "2023-10-11", "", "three-way", L, 32.2, 22.6, 30.4, "", 49.8, 38.0, "", 0, "paid for by an association", "printed", W],
 ["J22", "鏡新聞", "media", "2023-11-15", "2023-11-16", "2023-11-17", 1112, "none", K, "", "", "", "", 46.5, 34.9, "", 0, "the survey did not ask about separate tickets", "printed", "https://www.mnews.tw/story/20231117nm002"],
 ["J23", "匯流CNEWS", "media", "2023-10-13", "2023-10-14", "2023-10-16", 2062, "none", K, "", "", "", "", 46.0, 43.3, "", 0, "no separate-ticket figure in the report I could read", "printed", "https://news.tvbs.com.tw/politics/2274422"],
 ["J24", ET, "media", "2023-10-27", "2023-10-28", "2023-10-30", "", "three-way", K, 33.8, 28.3, 26.1, "", 41.1, 35.3, 8.8, 0, "separate tickets without 郭台銘, joint ticket with him: not like for like", "printed", "https://www.storm.mg/article/4890967"],
 ["N01", ML, "media", "", "", "2023-05-04", "", "three-way", "no TPP ticket", 35.4, 26.0, 22.0, "", 39.3, 45.0, "", 0, "a different question: 侯友宜 against 賴清德 with no TPP candidate. The only evidence I have for that state", "printed", M5]]
assert {len(x) for x in rows} == {len(P)}; save("joint_ticket_pairs_input.csv", [P] + rows)

# ---------------------------------------------------------------- 5. the last six TVBS releases
e = load("exports_needed.csv"); k = {a: i for i, a in enumerate(e[0])}
S = {"12": ("cannot be read", "error at both addresses, 31 December 2026"), "23": ("read 31 December 2026", "satisfaction with the parties only (DPP 40, TPP 31, KMT 29; 971 interviews, 30 November to 7 December 2026). No vote or party-support question, so it gives no starting point for the TPP"),
     "29": ("not read", "the first address answers but only as a download, so I did not open it. 36 days before the vote, so it cannot enter the fit"), "30": ("not read", "43 days before the vote, so it cannot enter the fit"), "31": ("not read", "47 days before the vote, so it cannot enter the fit"), "32": ("cannot be read", "error at both addresses, 31 December 2026")}
for x in e[1:]:
    if x[k["no"]] in S: assert x[k["status"]] == "still to read", x; x[k["status"]], x[k["what_it_showed"]] = S[x[k["no"]]]; S.pop(x[k["no"]])
assert not S, S; save("exports_needed.csv", e); print("polls", len(r) - 1, "| list polls", len(q) - 1, "| joint-ticket lines", len(rows), "| TVBS releases updated")
