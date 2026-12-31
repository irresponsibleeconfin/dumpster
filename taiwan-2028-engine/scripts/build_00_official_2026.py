# -*- coding: utf-8 -*-
"""build_00_official_2026.py - writes the certified 2026 county and city chief result as a table.

PLAIN-LANGUAGE WALKTHROUGH
 The CEC's downloadable data package for 28 November 2026 was not reachable from the workspace, so the 81 candidates'
 votes are entered here by hand and checked. Each line reads: race | candidate | party | votes | W if elected | Y if
 the sitting chief.
 SOURCES
   - Winners and their votes: CEC notice of 4 December 2026, 中選務字第1153150417號
     (https://web.cec.gov.tw/api/file/75e342d7-567e-48b9-bf11-bf9bf690df09.pdf).
   - Yunlin and Hualien after the recounts: CEC re-certification of 18 December 2026, as reported by 中央社
     (https://www.cna.com.tw/news/aipl/202612180218.aspx; CEC list https://web.cec.gov.tw/central/article/list/144).
   - Losing candidates' votes: https://twtools.cc/elections/tw/2026-local/, a copy of the CEC count site. This is the
     one second-hand step in the file; replace it with the CEC package when you export it (see the inventory).
 CHECKS. One winner per race; the winner has the most votes; the national totals match the brief's 48.04% and 46.86%.

RUN: python3 build_00_official_2026.py"""
import collections, csv, os
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "official_2026_chief.csv"); os.makedirs(os.path.dirname(OUT), exist_ok=True)
T = """臺北市|郭璽|台灣麻將最大黨|2547
臺北市|林志成|無黨籍及未經政黨推薦|1035
臺北市|沈伯洋|民主進步黨|664586
臺北市|蕭文乾|臺灣SoR無法黨|1664
臺北市|蔣萬安|中國國民黨|781665|W|Y
臺北市|唐新民|三勢團結促進聯盟|2911
新北市|蘇巧慧|民主進步黨|1055630
新北市|蘇輝湟|無黨籍及未經政黨推薦|11833
新北市|李四川|中國國民黨|1120555|W
桃園市|黃世杰|民主進步黨|515453
桃園市|張善政|中國國民黨|647498|W|Y
臺中市|何欣純|民主進步黨|776310|W
臺中市|洪麗華|司法正義黨|14113
臺中市|江啟臣|中國國民黨|741231
臺南市|蕭燐洪|臺灣SoR無法黨|5260
臺南市|謝龍介|中國國民黨|444098
臺南市|陳亭妃|民主進步黨|521419|W
臺南市|葉人文|無黨籍及未經政黨推薦|22664
高雄市|張靜|司法改革黨|7245
高雄市|王肇民|無黨籍及未經政黨推薦|5564
高雄市|柯志恩|中國國民黨|670728
高雄市|洪方隆|無黨籍及未經政黨推薦|6452
高雄市|賴瑞隆|民主進步黨|774882|W
新竹縣|鄭朝方|民主進步黨|174384|W
新竹縣|徐欣瑩|中國國民黨|122785
新竹縣|朱定瑀|無黨籍及未經政黨推薦|6888
苗栗縣|陳品安|民主進步黨|107461
苗栗縣|鍾東錦|中國國民黨|176917|W|Y
彰化縣|陳素月|民主進步黨|300929|W
彰化縣|魏平政|中國國民黨|265486
彰化縣|邱建富|無黨籍及未經政黨推薦|75633
彰化縣|陳重嘉|無黨籍及未經政黨推薦|8785
南投縣|許淑華|中國國民黨|169905|W|Y
南投縣|温世政|民主進步黨|101958
雲林縣|吳炳輝|無黨籍及未經政黨推薦|3110
雲林縣|張嘉郡|中國國民黨|178188
雲林縣|劉建國|民主進步黨|178338|W
雲林縣|林佳瑜|無黨籍及未經政黨推薦|2814
嘉義縣|吳品叡|無黨籍及未經政黨推薦|117743
嘉義縣|蔡易餘|民主進步黨|149040|W
屏東縣|蘇清泉|中國國民黨|169953
屏東縣|周春米|民主進步黨|271019|W|Y
宜蘭縣|林國漳|民主進步黨|131828|W
宜蘭縣|陳宏毅|無黨籍及未經政黨推薦|1570
宜蘭縣|吳宗憲|中國國民黨|108735
宜蘭縣|劉燦輝|無黨籍及未經政黨推薦|877
宜蘭縣|楊鉯婷|無黨籍及未經政黨推薦|2278
花蓮縣|魏嘉賢|無黨籍及未經政黨推薦|41006
花蓮縣|張峻|無黨籍及未經政黨推薦|62548
花蓮縣|游淑貞|中國國民黨|62786|W
花蓮縣|羅佩秦|台灣工黨|621
臺東縣|李吳穎智|無黨籍及未經政黨推薦|1374
臺東縣|陳瑩|民主進步黨|40832
臺東縣|王志偉|無黨籍及未經政黨推薦|1162
臺東縣|吳秀華|中國國民黨|68845|W
澎湖縣|許智富|無黨籍及未經政黨推薦|2106
澎湖縣|周倪安|台聯黨|790
澎湖縣|葉竹林|無黨籍及未經政黨推薦|10313
澎湖縣|吳淑瑾|民主進步黨|16198
澎湖縣|陳振中|中國國民黨|21832|W
澎湖縣|陳盡川|無黨籍及未經政黨推薦|449
金門縣|張國威|無黨籍及未經政黨推薦|1040
金門縣|李文良|無黨籍及未經政黨推薦|13253
金門縣|洪和成|無黨籍及未經政黨推薦|606
金門縣|張火木|無黨籍及未經政黨推薦|145
金門縣|陳玉珍|中國國民黨|28750|W
金門縣|梁文韜|無黨籍及未經政黨推薦|763
金門縣|黃世團|無黨籍及未經政黨推薦|720
連江縣|王忠銘|中國國民黨|4494|W|Y
連江縣|曹爾元|無黨籍及未經政黨推薦|3211
基隆市|童子瑋|民主進步黨|92790
基隆市|魏造文|無黨籍及未經政黨推薦|2200
基隆市|謝國樑|中國國民黨|99915|W|Y
新竹市|高虹安|無黨籍及未經政黨推薦|129159|W|Y
新竹市|何志勇|無黨籍及未經政黨推薦|6422
新竹市|莊競程|民主進步黨|89261
嘉義市|王義成|無黨籍及未經政黨推薦|440
嘉義市|陳愷璜|無黨籍及未經政黨推薦|2240
嘉義市|張啓楷|台灣民眾黨|55364
嘉義市|王美惠|民主進步黨|69815|W
嘉義市|黃宏成台灣阿成世界偉人財神總統|無黨籍及未經政黨推薦|3175"""
rows, n = [], collections.Counter()
for line in T.split("\n"):
    p = line.split("|"); n[p[0]] += 1; rows.append([p[0], n[p[0]], p[1], p[2], int(p[3]), "*" if len(p) > 4 and p[4] == "W" else "", "Y" if len(p) > 5 and p[5] == "Y" else "N"])
for r in n:
    s = [x for x in rows if x[0] == r]; w = [x for x in s if x[5]]; assert len(w) == 1 and w[0][4] == max(x[4] for x in s), r
tot = sum(x[4] for x in rows); sh = {k: 100 * sum(x[4] for x in rows if x[3] == k) / tot for k in ("民主進步黨", "中國國民黨")}
assert len(n) == 22 and round(sh["民主進步黨"], 2) == 48.04 and round(sh["中國國民黨"], 2) == 46.86
with open(OUT, "w", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow(["race", "no", "name", "party", "votes", "win", "current"]); w.writerows(rows)
print("races", len(n), "candidates", len(rows), "valid votes", tot, {k: round(v, 2) for k, v in sh.items()})
