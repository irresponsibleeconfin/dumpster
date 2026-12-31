# -*- coding: utf-8 -*-
"""build_01_results.py - turns the CEC's official files into the results datasets.

PLAIN-LANGUAGE WALKTHROUGH
 1. CHIEF RACES. Reads every county and city chief election from 2005 to 2022 from the CEC files and adds the 2026
    result from the CEC notices of 4 and 18 December 2026. For each race it finds the green-side candidate (the DPP
    nominee, or the candidate the DPP stood aside for) and the strongest candidate on the other side, and records the
    margin: strongest non-green share minus green share. Positive = blue side ahead, negative = DPP side ahead.
 2. INCUMBENCY. The CEC marks sitting office-holders on the ballot. The script turns that into two flags, both signed
    from the blue side's point of view: INC (+1 a non-green incumbent is running, -1 a green one is) and OPEN
    (+1 the seat is open and was held by the blue side, -1 open and held by the DPP).
 3. LEGISLATIVE DISTRICTS. The same for all 73 districts in 2012, 2016, 2020 and 2024. A person counts as the district
    incumbent only if he or she actually won a district seat in that county at the last election or a by-election
    since; the CEC flag alone also marks party-list legislators, which is not the same thing.
 4. PRESIDENTIAL VOTE BY DISTRICT. The CEC prints presidential votes by village. The script adds the villages up into
    legislative districts, so each district gets its own presidential result. When boundaries changed (2020), the 2016
    vote is re-cut to the new map by village name, falling back to the township where a village no longer exists.
 5. CHECKS. Candidate votes must equal the CEC's valid-vote totals in every race, or the script stops.

RUN: python3 build_01_results.py   (reads CEC_ROOT, writes CSV files into ../data)"""
import os, re, sys, warnings
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cec_reader import *
warnings.filterwarnings("ignore")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data"); os.makedirs(OUT, exist_ok=True)
DPP, KMT, TPP = "民主進步黨", "中國國民黨", "台灣民眾黨"
J = lambda *a: os.path.join(ROOT, *a)

# ------------------------------------------------------------------ hand-coded facts (each with its source)
# green-side candidate where the DPP had no nominee. type "yield" = the DPP stood aside for / backed this person.
# 2014 Taipei, Hsinchu Co.: DPP backed 柯文哲 and 鄭永金; 2018 Miaoli: 徐定禎. 2016 list: 風傳媒 2015-06-17 (storm.mg/article/53678)
# 2020: 鏡週刊 2019-07-31 (mirrormedia 20190731inv012), 台灣英文新聞 2019-08-01 (3756461). 2024: see data dictionary.
GREEN_CHIEF = {(2014, "臺北市"): "柯文哲", (2014, "新竹縣"): "鄭永金", (2018, "苗栗縣"): "徐定禎", (2005, "基隆市"): "陳建銘"}
GREEN_LY = {(2016, "臺北市3"): "潘建志", (2016, "臺北市4"): "黃珊珊", (2016, "臺北市5"): "林昶佐", (2016, "臺北市6"): "范雲",
            (2016, "臺北市7"): "楊實秋", (2016, "臺北市8"): "李慶元", (2016, "新北市9"): "李幸長", (2016, "新北市12"): "黃國昌",
            (2016, "臺中市3"): "洪慈庸", (2016, "臺中市5"): "劉國隆", (2016, "桃園市6"): "趙正宇", (2016, "新竹縣"): "鄭永金",
            (2020, "臺北市5"): "林昶佐", (2020, "臺中市2"): "陳柏惟", (2020, "臺中市3"): "洪慈庸", (2020, "桃園市6"): "趙正宇",
            (2020, "屏東縣2"): "蘇震清", (2024, "臺北市6"): "苗博雅", (2024, "苗栗縣2"): "曾玟學", (2024, "桃園市6"): "趙正宇",
            (2012, "臺北市7"): "潘翰聲", (2012, "桃園縣6"): "胡鎮埔"}
EDATE = {2005: "2005-12-03", 2006: "2006-12-09", 2009: "2009-12-05", 2010: "2010-11-27", 2014: "2014-11-29", 2018: "2018-11-24",
         2022: "2022-11-26", 2026: "2026-11-28"}
PRES_PARTY = {2005: "DPP", 2006: "DPP", 2009: "KMT", 2010: "KMT", 2014: "KMT", 2018: "DPP", 2022: "DPP", 2026: "DPP",
              2008: "DPP", 2012: "KMT", 2016: "KMT", 2020: "DPP", 2024: "DPP"}

# ------------------------------------------------------------------ 1-2. chief races
F = {2005: ["2005縣市長"], 2006: ["2006直轄市長"], 2009: ["20091205-縣市長縣市議員及鄉鎮長/縣市長"], 2010: ["20101127-五都市長議員及里長/市長"],
     2014: ["2014-103年地方公職人員選舉/直轄市市長", "2014-103年地方公職人員選舉/縣市市長"],
     2018: ["2018-107年地方公職人員選舉/直轄市市長", "2018-107年地方公職人員選舉/縣市市長"],
     2022: ["2022-111年地方公職人員選舉/C1/prv", "2022-111年地方公職人員選舉/C1/city"]}
cand = []
for y, fs in F.items():
    for f in fs:
        fo = J(f); b = read_base(fo)
        nm = {(r.prv, r.city): r["name"] for _, r in b[(b.dept == "000") & (b.li == "0000")].iterrows()}
        t, q, chk = tally(fo, by=("prv", "city"))
        assert (chk.gap.abs() == 0).all(), (y, f)
        t = t.merge(read_cand(fo)[["prv", "city", "no", "name", "party", "current", "win"]], on=["prv", "city", "no"]).merge(q, on=["prv", "city"])
        t["race"] = [nm[(a, c)] for a, c in zip(t.prv, t.city)]; t["year"] = y; cand.append(t)
# 2022 Chiayi City, postponed to 18 Dec 2022 after a candidate's death
f = J("2022年_嘉義市長重行選舉"); c = pd.read_csv(os.path.join(f, "cand.csv"), encoding="utf-8-sig"); p = pd.read_csv(os.path.join(f, "prof.csv"), encoding="utf-8-sig")
num = lambda s: pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce").fillna(0)
p = p[num(p.iloc[:, 2]) > 0]
votes = [int(num(p[f"號次{i}"]).sum()) for i in range(1, 6)]; valid = int(num(p.filter(like="有效票數A").iloc[:, 0]).sum())
assert sum(votes) == valid
row = dict(prv="10", city="020", valid=valid, invalid=int(num(p.filter(like="無效票數B").iloc[:, 0]).sum()), cast=int(num(p.filter(like="投票數C").iloc[:, 0]).sum()),
           electors=int(num(p.filter(like="選舉人數").iloc[:, 0]).sum()), race="嘉義市", year=2022)
cand.append(pd.DataFrame([dict(row, no=int(r.號次), name=r.名字, party=r.政黨名稱 if r.政黨名稱 != "無" else "無黨籍及未經政黨推薦", votes=votes[i],
                               current="Y" if r.名字 == "黃敏惠" else "N", win="*" if r.名字 == "黃敏惠" else "") for i, r in enumerate(c.itertuples(index=False))]))
# 2026: CEC notices of 4 Dec (中選務字第1153150417號) and 18 Dec 2026 (recount corrections); all 81 candidates in official_2026_chief.csv
o = pd.read_csv(os.path.join(OUT, "official_2026_chief.csv")); o["year"] = 2026
tv = o.groupby("race").votes.sum(); o["valid"] = o.race.map(tv); cand.append(o)
cand = pd.concat(cand, ignore_index=True)
cand["party"] = cand.party.replace({"無": "無黨籍及未經政黨推薦"}); cand["share"] = 100 * cand.votes / cand.valid
cand["elected"] = (cand.win == "*").astype(int); cand["incumbent_cec"] = (cand.current == "Y").astype(int)
cand[["year", "race", "no", "name", "party", "votes", "share", "elected", "incumbent_cec", "valid", "invalid", "cast", "electors"]].round({"share": 4}).to_csv(os.path.join(OUT, "chief_candidates.csv"), index=False, encoding="utf-8-sig")

CONT = {"臺北縣": "新北市", "桃園縣": "桃園市"}          # same territory, later renamed
rows = []; holder = {}
for y in sorted(cand.year.unique()):
    for r, h in cand[cand.year == y].groupby("race", sort=False):
        h = h.sort_values("votes", ascending=False); w = h[h.elected == 1].iloc[0]
        g = h[h.name.eq(GREEN_CHIEF[(y, r)])] if (y, r) in GREEN_CHIEF else h[h.party == DPP]
        gtype = "yield" if (y, r) in GREEN_CHIEF else ("nominee" if len(g) else "none")
        n = h[~h.name.isin(g.name)].iloc[0]; key = CONT.get(r, r)
        inc = h[h.incumbent_cec == 1]; iname = inc.iloc[0]["name"] if len(inc) else ""
        iside = 0 if not len(inc) else (-1 if (len(g) and iname in set(g.name)) or inc.iloc[0].party == DPP else 1)
        prev = holder.get(key)                             # who won it last time: 'G' or 'B'
        rows.append(dict(year=y, election_date="2022-12-18" if (y, r) == (2022, "嘉義市") else EDATE[y], race=r, series=key, president_party=PRES_PARTY[y],
                         green_name=g.iloc[0]["name"] if len(g) else "", green_party=g.iloc[0].party if len(g) else "", green_type=gtype,
                         green_votes=int(g.iloc[0].votes) if len(g) else 0, green_share=round(g.iloc[0].share, 4) if len(g) else None,
                         nongreen_name=n["name"], nongreen_party=n.party, nongreen_votes=int(n.votes), nongreen_share=round(n.share, 4),
                         margin=round(n.share - g.iloc[0].share, 4) if len(g) else None, other_share=round(100 - n.share - (g.iloc[0].share if len(g) else 0), 4),
                         winner=w["name"], winner_party=w.party, green_won=int(len(g) > 0 and w["name"] == g.iloc[0]["name"]),
                         incumbent_name=iname, INC=iside, prev_holder=prev or "", OPEN=0 if iside else (1 if prev == "B" else -1 if prev == "G" else None),
                         valid=int(h.valid.iloc[0]), electors=h.electors.iloc[0] if "electors" in h else None))
        holder[key] = "G" if rows[-1]["green_won"] else "B"
ch = pd.DataFrame(rows)
# seats whose holder changed between elections without an election: none in 2014-2026 (acting appointees keep the elected side)
ch.to_csv(os.path.join(OUT, "chief_races.csv"), index=False, encoding="utf-8-sig")

# ------------------------------------------------------------------ 3-4. legislative districts and presidential vote by district
D = {2008: "2008立委/區域", 2012: "20120114-總統及立委/區域立委", 2016: "2016總統立委/區域立委", 2020: "2020總統立委/區域立委", 2024: "2024總統立委/區域立委"}
P = {2008: "20080322-總統", 2012: "20120114-總統及立委/總統", 2016: "2016總統立委/總統", 2020: "2020總統立委/總統", 2024: "2024總統立委/總統"}
L = {2008: "2008立委/不分區政黨", 2012: "20120114-總統及立委/不分區政黨", 2016: "2016總統立委/不分區政黨", 2020: "2020總統立委/不分區政黨", 2024: "2024總統立委/不分區政黨"}
PRES = {2008: {"green": ["謝長廷"], "blue": ["馬英九"], "third": []}, 2012: {"green": ["蔡英文"], "blue": ["馬英九"], "third": ["宋楚瑜"]},
        2016: {"green": ["蔡英文"], "blue": ["朱立倫"], "third": ["宋楚瑜"]}, 2020: {"green": ["蔡英文"], "blue": ["韓國瑜"], "third": ["宋楚瑜"]},
        2024: {"green": ["賴清德"], "blue": ["侯友宜"], "third": ["柯文哲"]}}
K = ["prv", "city", "dept", "li"]

def names(fo):
    b = read_base(fo); b = b[b.name.str.len() > 0]
    county = {}; town = {}; vil = {}
    for r in b.itertuples(index=False):
        if r.dept == "000" and r.li == "0000":
            if r.area == "00": county[(r.prv, r.city)] = r.name          # rows with an area code are district labels, not counties
        elif r.li == "0000": town[(r.prv, r.city, r.dept)] = r.name
        else: vil[(r.prv, r.city, r.dept, r.li)] = r.name
    return county, town, vil

def pres_by_village(y):
    fo = J(P[y]); v = leaf(read_votes(fo)); c = read_cand(fo); c = c[c.vice.str.strip() != "Y"].drop_duplicates("no").set_index("no").name
    v["who"] = v.no.map(c); side = {n: s for s, ns in PRES[y].items() for n in ns}; v["side"] = v.who.map(side)
    t = v.pivot_table(index=K, columns="side", values="votes", aggfunc="sum", fill_value=0).reset_index()
    for s in ("green", "blue", "third"):
        if s not in t: t[s] = 0
    return t

def list_by_village(y):
    fo = J(L[y]); v = leaf(read_votes(fo)); c = read_cand(fo).drop_duplicates("no").set_index("no").party
    v["p"] = v.no.map(c); v["side"] = v.p.map({DPP: "list_dpp", KMT: "list_kmt", TPP: "list_tpp"}).fillna("list_other")
    t = v.pivot_table(index=K, columns="side", values="votes", aggfunc="sum", fill_value=0).reset_index()
    for s in ("list_dpp", "list_kmt", "list_tpp", "list_other"):
        if s not in t: t[s] = 0
    return t

ly = []; dist_of = {}; lyname = {}
for y, f in D.items():
    fo = J(f); county, town, vil = names(fo)
    if y == 2024:                                         # county names are absent from the misspelt 2024 place file: take them from the presidential file
        county2, town2, vil2 = names(J(P[2024])); county = {**county2, **county}; town = {**town2, **town}; vil = {**vil2, **vil}
    t, q, chk = tally(fo); assert (chk.gap.abs() == 0).all(), y
    t = t.merge(read_cand(fo)[["prv", "city", "area", "no", "name", "party", "current", "win"]], on=["prv", "city", "area", "no"]).merge(q, on=["prv", "city", "area"])
    k = t.groupby(["prv", "city"]).area.nunique()
    t["county"] = [county.get((a, c)) or county.get((a, "000")) for a, c in zip(t.prv, t.city)]
    t["district"] = [cn + (str(int(ar)) if k[(a, c)] > 1 else "") for cn, a, c, ar in zip(t.county, t.prv, t.city, t.area)]
    t["year"] = y; t["share"] = 100 * t.votes / t.valid; ly.append(t)
    v = leaf(read_votes(fo))[["prv", "city", "area", "dept", "li"]].drop_duplicates()
    dn = {(r.prv, r.city, r.area): r.district for r in t.itertuples(index=False)}
    v["district"] = [dn[(r.prv, r.city, r.area)] for r in v.itertuples(index=False)]
    dist_of[y] = v; lyname[y] = (county, town, vil)
ly = pd.concat(ly, ignore_index=True)

# by-elections since 2008: winners become the sitting member
by = []
for base in ("立委補選", "立委補選(2019年後)"):
    for d in sorted(os.listdir(J(base))):
        fo = J(base, d)
        if os.path.exists(os.path.join(fo, "cand.csv")):                 # newer layout: one table of stations by candidate number
            import csv as _csv
            def text(p_):                                          # most files are UTF-8, one is Big5
                b_ = open(p_, "rb").read()
                try: return b_.decode("utf-8-sig")
                except UnicodeDecodeError: return b_.decode("cp950", errors="replace")
            import io
            c = pd.read_csv(io.StringIO(text(os.path.join(fo, "cand.csv"))))
            raw = list(_csv.reader(io.StringIO(text(os.path.join(fo, "prof.csv")))))
            n = sum(h.strip().startswith("號次") for h in raw[0]); z = lambda v_: int(float(str(v_).replace(",", "").strip() or 0))
            rowsx = [r_ for r_ in raw[1:] if len(r_) > 3 + n and r_[2].strip().isdigit() and z(r_[2]) > 0]   # read by position: one file has a short header row
            tot = {i + 1: sum(z(r_[3 + i]) for r_ in rowsx) for i in range(n)}; valid = sum(z(r_[3 + n]) for r_ in rowsx); assert sum(tot.values()) == valid, d
            t = pd.DataFrame([dict(no=int(a_), name=str(b_).strip(), party="無黨籍及未經政黨推薦" if str(pp).strip() == "無" else str(pp).strip(), votes=tot[int(a_)]) for a_, b_, pp in c.itertuples(index=False)])
            t["win"] = ""; t["current"] = "N"; t["valid"] = valid; t["invalid"] = sum(z(r_[4 + n]) for r_ in rowsx); t["cast"] = sum(z(r_[5 + n]) for r_ in rowsx); t["electors"] = sum(z(r_[9 + n]) for r_ in rowsx)
            t["folder"] = d; t["share"] = 100 * t.votes / t.valid; by.append(t); continue
        t, q, chk = tally(fo); assert (chk.gap.abs() == 0).all(), d
        t = t.merge(read_cand(fo)[["prv", "city", "area", "no", "name", "party", "current", "win"]], on=["prv", "city", "area", "no"]).merge(q, on=["prv", "city", "area"])
        t["folder"] = d; t["share"] = 100 * t.votes / t.valid; by.append(t)
by = pd.concat(by, ignore_index=True)
by["win"] = ["*" if v_ == m_ else "" for v_, m_ in zip(by.votes, by.groupby("folder").votes.transform("max"))]   # most votes wins; the CEC file for Taitung 2010 flags the runner-up by mistake
def bycounty(d):
    d = re.sub(r"^20\d\d", "", d); m = re.search(r"立法委員(.{2}[縣市])", d); c_ = m.group(1) if m else re.match(r"(.{2}[縣市])", d).group(1)
    return c_.replace("台", "臺")
by["county"] = by.folder.map(bycounty)
by.to_csv(os.path.join(OUT, "ly_byelection_candidates.csv"), index=False, encoding="utf-8-sig")
BYDATE = {"2009苗栗縣1": 2009, "台北市6": 2009, "雲林縣2": 2009, "南投縣1": 2009, "2010桃園縣2": 2010, "2010台中縣3": 2010, "臺東縣": 2010, "2010桃園縣3": 2010, "2010新竹縣": 2010,
          "嘉義縣2": 2010, "花蓮縣": 2010, "台南市4": 2011, "高雄市4": 2011, "台中市2": 2013}
def byyear(d):
    if d in BYDATE: return BYDATE[d]
    m = re.match(r"(20\d\d)", d); return int(m.group(1)) if m else None
by["byyear"] = by.folder.map(byyear)

rows = []
for y in (2012, 2016, 2020, 2024):
    prevw = ly[(ly.year == y - 4) & (ly.win == "*")][["name", "party", "district", "county"]]
    bw = by[(by.win == "*") & (by.byyear > y - 4) & (by.byyear < y + 0.5)][["name", "party", "county"]]
    REN = {"臺北縣": "新北市", "臺中縣": "臺中市", "臺南縣": "臺南市", "高雄縣": "高雄市", "桃園縣": "桃園市"}
    sitting = {(a_, REN.get(c_, c_)) for a_, c_ in list(zip(prevw.name, prevw.county)) + list(zip(bw.name, bw.county))}   # name + county, so namesakes are not confused
    pw = dict(zip(prevw.district, prevw.party)); pwn = dict(zip(prevw.district, prevw.name))
    pw_ren = {k.replace("臺北縣", "新北市").replace("臺中縣", "臺中市").replace("臺南縣", "臺南市").replace("高雄縣", "高雄市").replace("桃園縣", "桃園市"): v for k, v in pw.items()}
    for r, h in ly[ly.year == y].groupby("district", sort=False):
        h = h.sort_values("votes", ascending=False); w = h[h.win == "*"].iloc[0]
        if (y, r) in GREEN_LY: g = h[h.name == GREEN_LY[(y, r)]]; gt = "yield"
        else: g = h[h.party == DPP]; gt = "nominee" if len(g) else "none"
        n = h[~h.name.isin(g.name)].iloc[0]
        inc = h[[(nm_, REN.get(h.county.iloc[0], h.county.iloc[0])) in sitting for nm_ in h.name]]
        ins = [(-1 if (len(g) and x["name"] in set(g.name)) else 1, x["name"], x.party) for _, x in inc.iterrows()]
        INC = 0 if not ins else (ins[0][0] if len(ins) == 1 else sum(i[0] for i in ins))
        rows.append(dict(year=y, county=h.county.iloc[0], district=r, president_party=PRES_PARTY[y], green_name=g.iloc[0]["name"] if len(g) else "", green_party=g.iloc[0].party if len(g) else "",
                         green_type=gt, green_share=round(g.iloc[0].share, 4) if len(g) else None, nongreen_name=n["name"], nongreen_party=n.party, nongreen_share=round(n.share, 4),
                         margin=round(n.share - g.iloc[0].share, 4) if len(g) else None, kmt_share=round(h[h.party == KMT].share.sum(), 4), tpp_share=round(h[h.party == TPP].share.sum(), 4),
                         other_share=round(100 - n.share - (g.iloc[0].share if len(g) else 0), 4), winner=w["name"], winner_party=w.party,
                         green_won=int(len(g) > 0 and w["name"] == g.iloc[0]["name"]), incumbents="; ".join(f"{a[1]}({'green' if a[0] < 0 else 'nongreen'})" for a in ins), n_incumbents=len(ins), INC=INC,
                         valid=int(h.valid.iloc[0]), electors=int(h.electors.iloc[0])))
ld = pd.DataFrame(rows)

# presidential and party-list vote in each district, same year
def agg(y_votes, y_map, table, by_name=False):
    m = dist_of[y_map]; t = table.merge(m, on=K, how="left") if (y_votes == y_map and not by_name) else None
    if t is None:                                         # re-cut an earlier vote to a later map by names
        c1, tn1, v1 = names(J(P[y_votes])); c2, tn2, v2 = lyname[y_map]
        MERGE = {"桃園縣": "桃園市", "台北縣": "新北市", "台中縣": "台中市", "台南縣": "台南市", "高雄縣": "高雄市"}   # 2010 and 2014 upgrades and mergers
        fix = lambda s: (lambda q_: MERGE.get(q_, q_))((s or "").replace("臺", "台"))
        tw = lambda s: re.sub(r"[鄉鎮市區]$", "", s or "")
        mm = m.copy(); mm["c"] = [fix(c2.get((r.prv, r.city)) or c2.get((r.prv, "000"))) for r in mm.itertuples()]; mm["t"] = [tw(tn2.get((r.prv, r.city, r.dept))) for r in mm.itertuples()]; mm["v"] = [v2.get((r.prv, r.city, r.dept, r.li), "") for r in mm.itertuples()]
        vm = mm.drop_duplicates(["c", "t", "v"]).set_index(["c", "t", "v"]).district.to_dict()
        tm = mm.groupby(["c", "t"]).district.agg(lambda s: s.value_counts().index[0]).to_dict()
        t = table.copy(); cc = [fix(c1.get((r.prv, r.city)) or c1.get((r.prv, "000"))) for r in t.itertuples()]; tt = [tw(tn1.get((r.prv, r.city, r.dept))) for r in t.itertuples()]; vv = [v1.get((r.prv, r.city, r.dept, r.li), "") for r in t.itertuples()]
        t["district"] = [vm.get((a, b_, c_)) or tm.get((a, b_)) for a, b_, c_ in zip(cc, tt, vv)]
        t["exact"] = [(a, b_, c_) in vm for a, b_, c_ in zip(cc, tt, vv)]
    return t

out = []
for y in (2012, 2016, 2020, 2024):
    pv = agg(y, y, pres_by_village(y)); lv = agg(y, y, list_by_village(y))
    tot = pv[["green", "blue", "third"]].sum().sum(); miss = pv[pv.district.isna()][["green", "blue", "third"]].sum().sum()
    print(f"{y}: presidential votes placed in a district {100*(1-miss/tot):.3f}%")
    a = pv.groupby("district")[["green", "blue", "third"]].sum(); b = lv.groupby("district")[["list_dpp", "list_kmt", "list_tpp", "list_other"]].sum()
    x = a.join(b); s = x[["green", "blue", "third"]].sum(axis=1); sl = x[["list_dpp", "list_kmt", "list_tpp", "list_other"]].sum(axis=1)
    e = pd.DataFrame({"pres_dpp": 100 * x.green / s, "pres_kmt": 100 * x.blue / s, "pres_third": 100 * x.third / s, "list_dpp": 100 * x.list_dpp / sl, "list_kmt": 100 * x.list_kmt / sl, "list_tpp": 100 * x.list_tpp / sl})
    if y > 2008:                                          # the previous presidential election on this map
        yp = y - 4; pp = pres_by_village(yp); z = agg(yp, y, pp); ex = z.green + z.blue + z.third
        print(f"      {yp} vote re-cut to the {y} map: exact village match {100*ex[z.exact].sum()/ex.sum():.1f}%, placed {100*ex[z.district.notna()].sum()/ex.sum():.2f}%")
        q = z.groupby("district")[["green", "blue", "third"]].sum(); e["prev_pres_dpp"] = 100 * q.green / q.sum(axis=1)
    nat = 100 * pv.green.sum() / tot; e["nat_pres_dpp"] = nat
    if y > 2008: e["nat_prev_pres_dpp"] = 100 * pp.green.sum() / pp[["green", "blue", "third"]].sum().sum()
    e["year"] = y; out.append(e.reset_index())
e = pd.concat(out, ignore_index=True)
ld = ld.merge(e, on=["year", "district"], how="left")
# WHO HELD THE SEAT, AND THE LAST MARGIN THERE. District numbers changed in 2012 (mergers) and 2020 (boundary review), so the
# script does not match on names. It looks at which old district supplied most of the new district's voters.
def side_margin(y, r):
    h = ly[(ly.year == y) & (ly.district == r)].sort_values("votes", ascending=False)
    g = h[h.name == GREEN_LY[(y, r)]] if (y, r) in GREEN_LY else h[h.party == DPP]
    w = h[h.win == "*"].iloc[0]; hold = "G" if len(g) and w["name"] == g.iloc[0]["name"] else "B"
    n = h[~h.name.isin(g.name)].iloc[0]
    return hold, (n.share - g.iloc[0].share if len(g) else None)
def bydistrict(d):                                            # by-election folder name -> district name on the map of that term
    m = re.search(r"立法委員(.{2}[縣市])(?:第(\d+))?選舉區", d)
    if m: return m.group(1).replace("台", "臺") + (m.group(2) or "")
    m = re.match(r"(?:20\d\d)?(.{2}[縣市])(\d*)$", d); return m.group(1).replace("台", "臺") + m.group(2)
bwin = {(r.byyear, bydistrict(r.folder)): ("G" if r.party == DPP else "B") for r in by[by.win == "*"].itertuples()}
ph = {}; pm = {}; po = {}
for y in (2012, 2016, 2020, 2024):
    pv = pres_by_village(y - 4); old = agg(y - 4, y - 4, pv, by_name=True).rename(columns={"district": "old"})[K + ["old"]]   # by name: 2008 codes differ between files
    z = agg(y - 4, y, pv).merge(old, on=K, how="left"); z["w"] = z.green + z.blue + z.third
    ov = z.groupby(["district", "old"]).w.sum().reset_index()
    for r, h in ov.groupby("district"):
        h = h.sort_values("w", ascending=False); top = h.iloc[0]; share = top.w / h.w.sum()
        hold, _ = side_margin(y - 4, top.old)
        for (yy, dd), sd in bwin.items():
            if dd == top.old and y - 4 < yy < y + 0.5: hold = sd    # a by-election winner replaces the general-election winner
        ms = [(side_margin(y - 4, o)[1], w_) for o, w_ in zip(h.old, h.w)]; ok = [(m_, w_) for m_, w_ in ms if m_ is not None]
        ph[(y, r)] = hold; po[(y, r)] = round(100 * share, 1)
        pm[(y, r)] = sum(m_ * w_ for m_, w_ in ok) / sum(w_ for _, w_ in ok) if ok and sum(w_ for _, w_ in ok) > .5 * h.w.sum() else None
ld["prev_holder"] = [ph[(r.year, r.district)] for r in ld.itertuples()]
ld["prev_district_overlap_pct"] = [po[(r.year, r.district)] for r in ld.itertuples()]
ld["prev_margin"] = [pm[(r.year, r.district)] for r in ld.itertuples()]
ld["OPEN"] = [0 if r.n_incumbents else (1 if r.prev_holder == "B" else -1) for r in ld.itertuples()]
ld.round(4).to_csv(os.path.join(OUT, "ly_districts.csv"), index=False, encoding="utf-8-sig")
lc = ly[ly.year >= 2008][["year", "county", "district", "no", "name", "party", "votes", "share", "win", "current", "valid", "electors"]].copy()
lc["elected"] = (lc.win == "*").astype(int); lc["cec_sitting_flag"] = (lc.current == "Y").astype(int)
lc.drop(columns=["win", "current"]).round({"share": 4}).to_csv(os.path.join(OUT, "ly_candidates.csv"), index=False, encoding="utf-8-sig")

# presidential vote by county and nationally; party-list vote nationally
rows = []; nat = []
for y in P:
    t = pres_by_village(y); county, _, _ = names(J(P[y]))
    t["county"] = [county.get((a, c)) or county.get((a, "000")) for a, c in zip(t.prv, t.city)]
    for c, h in t.groupby("county"):
        s = h[["green", "blue", "third"]].sum(); rows.append(dict(year=y, county=c, dpp_votes=int(s.green), kmt_votes=int(s.blue), third_votes=int(s.third), dpp_share=100 * s.green / s.sum(), kmt_share=100 * s.blue / s.sum(), third_share=100 * s.third / s.sum()))
    s = t[["green", "blue", "third"]].sum(); q = leaf(read_prof(J(P[y])))
    lv = list_by_village(y); ls = lv[["list_dpp", "list_kmt", "list_tpp", "list_other"]].sum()
    nat.append(dict(year=y, dpp_votes=int(s.green), kmt_votes=int(s.blue), third_votes=int(s.third), valid=int(s.sum()), dpp_share=100 * s.green / s.sum(), kmt_share=100 * s.blue / s.sum(), third_share=100 * s.third / s.sum(),
                    turnout=100 * q.cast.sum() / q.electors.sum(), electors=int(q.electors.sum()), list_valid=int(ls.sum()), list_dpp=100 * ls.list_dpp / ls.sum(), list_kmt=100 * ls.list_kmt / ls.sum(), list_tpp=100 * ls.list_tpp / ls.sum(), list_other=100 * ls.list_other / ls.sum()))
pd.DataFrame(rows).round(4).to_csv(os.path.join(OUT, "president_by_county.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(nat).round(4).to_csv(os.path.join(OUT, "president_national.csv"), index=False, encoding="utf-8-sig")
# party list by party, all parties
rows = []
for y in L:
    fo = J(L[y]); v = leaf(read_votes(fo)); c = read_cand(fo).drop_duplicates("no").set_index("no").party; n = v.groupby("no").votes.sum(); tot = n.sum()
    rows += [dict(year=y, party=c.get(k), votes=int(x), share=round(100 * x / tot, 4), over_5pct=int(x / tot >= .05)) for k, x in n.items()]
pd.DataFrame(rows).to_csv(os.path.join(OUT, "party_list.csv"), index=False, encoding="utf-8-sig")
print("chief races", len(ch), "| with a green candidate", ch.margin.notna().sum(), "| districts", len(ld), "with margin", ld.margin.notna().sum())
