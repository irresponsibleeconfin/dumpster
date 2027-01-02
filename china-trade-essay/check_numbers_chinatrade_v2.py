#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_numbers_chinatrade_v2.py - the independent number check of the China trade essay, second edition.

What it does
  1. Reads the customs workbooks themselves (not the essay's data pack) and rebuilds the totals.
  2. Stops if the control totals do not come out: then the reading of the workbooks is wrong.
  3. Recomputes every numeric cell of Tables 2 to 18 and 22.
  4. Recomputes, or matches to its evidence file, every number of the running text.
  5. Does the same for the 16 captions, the labels typed on the charts and every value that the charts plot.
  6. Goes through ChinaTrade_NUMBERLIST_V2.csv, the list of 1,221 figures made before the check, and names any it did not reach.
  7. Proves itself: plants wrong numbers in a copy of the essay and counts how many it catches.

It takes nothing from the scripts that wrote the essay. Of the data pack it reads two outside series only:
O_census_us_imports_monthly.csv and O_gold_spot_monthly.csv.

Rule: a printed number passes when the unrounded value lies within half of its last printed digit.

Use (from the essay folder):
  python3 check_numbers_chinatrade_v2.py                     check the essay named below
  python3 check_numbers_chinatrade_v2.py --essay FILE.md     check another copy
  python3 check_numbers_chinatrade_v2.py --plant 50          also plant 50 errors and count the catches
  python3 check_numbers_chinatrade_v2.py --load              only read the workbooks into the cache
Needs: openpyxl. The first run reads two large workbooks (about half a minute to two minutes) and keeps
what it read in a cache file outside the folder; later runs take seconds.
"""
import argparse, collections, csv, hashlib, json, os, pickle, random, re, sys, tempfile

# ------------------------------------------------------------------------------------------------ 1. paths
HERE = os.path.dirname(os.path.abspath(__file__))
ESSAY_DIR = os.environ.get("CT_ESSAY_DIR", HERE)
TRADE_DIR = os.environ.get("CT_TRADE_DIR", os.path.dirname(ESSAY_DIR))
US_DIR = os.environ.get("CT_US_DIR", os.path.join(os.path.dirname(TRADE_DIR), "US Trade Data"))
CACHE_DIR = os.environ.get("CT_CACHE_DIR", tempfile.gettempdir())
ESSAY = os.path.join(ESSAY_DIR, "ChinaTrade_Essay_V2_20270102.md")
CAPTIONS = os.path.join(ESSAY_DIR, "charts_v2", "captions.json")
CHARTS = os.path.join(ESSAY_DIR, "make_charts_chinatrade_v2.py")
NUMBERLIST = os.path.join(ESSAY_DIR, "ChinaTrade_NUMBERLIST_V2.csv")

P_NOV = os.path.join(TRADE_DIR, "China_Trade_by_Partner_GACC.xlsx")
H_NOV = os.path.join(TRADE_DIR, "China_Trade_by_Partner_HS2_GACC.xlsx")
K_NOV = os.path.join(TRADE_DIR, "China_Exports_HK_Adjusted.xlsx")
P_OCT = os.path.join(TRADE_DIR, "_build", "_previous", "China_Trade_by_Partner_GACC_2026JanOct.xlsx")
H_OCT = os.path.join(TRADE_DIR, "_build", "_previous", "China_Trade_by_Partner_HS2_GACC_2026JanOct.xlsx")
U_BEA = os.path.join(US_DIR, "US Trade Monitor.xlsx")
O_CENSUS = os.path.join(ESSAY_DIR, "datapack_v2", "O_census_us_imports_monthly.csv")
O_GOLD = os.path.join(ESSAY_DIR, "datapack_v2", "O_gold_spot_monthly.csv")
SOURCES = [P_NOV, H_NOV, K_NOV, P_OCT, H_OCT, U_BEA, O_CENSUS, O_GOLD]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------ 2. reading
def sheet_rows(path, sheet, ncol, first=3):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    it = wb[sheet].iter_rows(min_row=first, max_col=ncol, values_only=True)
    head = [str(x).strip() for x in next(it)]
    for r in it:
        if r[0] is not None:
            yield dict(zip(head, r))
    wb.close()


def period(year, months):
    """Names: '2018' a full year; '26' and '25' January-November; '26o' and '25o' January-October."""
    if int(months) == 12:
        return str(year)
    return {11: "%02d", 10: "%02do"}[int(months)] % (int(year) % 100)


def read_all():
    D = {"P": collections.defaultdict(float), "H": collections.defaultdict(float), "name": {}, "region": {},
         "group": {}, "n": collections.Counter(), "K": {}, "B": {}, "C": {}, "G": {}}
    # partners
    for path, sheets in ((P_NOV, ("Data", "YTD_Data")), (P_OCT, ("Data",))):
        for s in sheets:
            for r in sheet_rows(path, s, 9):
                per = period(r["Year"], r["Months covered"])
                if path == P_OCT and per != "26o":
                    continue
                code = str(r["Partner code"])
                D["P"][per, r["Flow"][0], code] += r["Value (USD)"]
                if path == P_NOV:
                    D["name"][code] = r["Partner (English)"]
                    D["region"][code] = r["Region"]
    D["ncodes"] = sum(1 for r in sheet_rows(P_NOV, "Mapping", 5) if r["Partner code"])
    D["hsmap"] = [str(r["Chapter"]) for r in sheet_rows(H_NOV, "HS_Map", 4)]
    # goods
    for path, sheets in ((H_NOV, ("HS_Data", "YTD_HS_Data")), (H_OCT, ("HS_Data",))):
        for s in sheets:
            for r in sheet_rows(path, s, 10):
                if path == H_NOV:
                    D["n"][s] += 1
                per = period(r["Year"], r["Months covered"])
                if path == H_OCT and per != "26o":
                    continue
                D["H"][per, r["Flow"][0], str(r["Partner code"]), str(r["Chapter"])] += r["Value (USD)"]
                D["group"][str(r["Chapter"])] = r["Goods group"]
    # Hong Kong: re-exports of Mainland-origin goods by destination (HK$ '000), rates, imports of Mainland origin
    import openpyxl
    wb = openpyxl.load_workbook(K_NOV, read_only=True, data_only=True)
    it = wb["HK_RX_byDest"].iter_rows(min_row=5, max_col=18, values_only=True)
    years = next(it)
    next(it)
    for r in it:
        if r[2] is None:
            continue
        for j in range(6, 18):
            per = str(years[j]) if int(years[j]) < 2026 else "26"
            D["K"]["rx", per, str(r[2])] = D["K"].get(("rx", per, str(r[2])), 0) + (r[j] or 0)
            D["K"]["rxreg", per, r[4]] = D["K"].get(("rxreg", per, r[4]), 0) + (r[j] or 0)
    for r in wb["Assumptions"].iter_rows(min_row=3, max_row=18, max_col=11, values_only=True):
        if isinstance(r[1], str) and r[1].startswith("Re-export margin for all years"):
            D["K"]["margin"] = [x for x in r[2:] if isinstance(x, (int, float))][0]
        if isinstance(r[1], int):
            per = str(r[1]) if r[1] < 2026 else "26"
            D["K"]["hkd", per] = r[3]
            D["K"]["cs", per] = r[4]
    for r in wb["Adj_Regions"].iter_rows(min_row=5, max_row=93, max_col=15, values_only=True):
        if isinstance(r[0], str) and r[0].startswith("C&SD: Hong Kong's imports of Mainland-origin goods (HK$ bn)"):
            for j in range(3, 15):
                per = str(2012 + j) if 2012 + j < 2026 else "26"
                D["K"]["hkimp", per] = r[j] * 1e6          # HK$ bn to HK$ '000
    sec = None
    for r in wb["YTD_Compare"].iter_rows(min_row=1, max_row=212, max_col=5, values_only=True):
        a = r[0] if isinstance(r[0], str) else ""
        if a.startswith("HK$ per US$, average"):
            D["K"]["hkd", "25"] = r[3]
        if a.startswith("C&SD rate of re-export margin"):
            D["K"]["cs", "25"] = r[3]
        if a.startswith("C&SD: Hong Kong's imports of Mainland-origin goods (HK$ '0"):
            D["K"]["hkimp", "25"] = r[3]
        if a.startswith("C&SD re-exports of Mainland-origin goods to the region's partners (HK$"):
            sec = "rx"
            continue
        if sec == "rx" and isinstance(r[3], (int, float)) and a:
            D["K"]["rxreg", "25", a] = r[3]
            if a.startswith("China re-imports"):
                sec = None
    wb.close()
    # BEA, goods by country, quarterly, US$ m, not seasonally adjusted
    wb = openpyxl.load_workbook(U_BEA, read_only=True, data_only=True)
    for s, f in (("Data Country Goods Exp", "X"), ("Data Country Goods Imp", "M")):
        it = wb[s].iter_rows(min_row=5, values_only=True)
        head = next(it)
        for r in it:
            if isinstance(r[0], str) and re.match(r"\d{4}Q[1-4]$", r[0]):
                for j in range(1, len(head)):
                    if head[j] and isinstance(r[j], (int, float)):
                        D["B"][f, r[0], head[j]] = r[j]
    wb.close()
    with open(O_CENSUS, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            for k, v in r.items():
                if k != "month" and v:
                    D["C"][r["month"], k.split(" (")[0]] = float(v)
    with open(O_GOLD, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            D["G"][r["month"]] = (float(r["high"]) + float(r["low"]) + float(r["close"])) / 3
    return D


def load():
    key = hashlib.sha256("".join(sha(p) for p in SOURCES).encode()).hexdigest()[:16]
    cache = os.path.join(CACHE_DIR, "check_numbers_chinatrade_%s.pkl" % key)
    if os.path.exists(cache):
        with open(cache, "rb") as f:
            return pickle.load(f)
    D = read_all()
    with open(cache, "wb") as f:
        pickle.dump(D, f)
    return D


# ------------------------------------------------------------------------------------------------ 3. accessors
D = None                       # filled by main()
YEARS = [str(y) for y in range(2015, 2026)]
REG = {"United States": "United States", "EU-27": "EU-27", "UK and other Europe": "UK & other Europe", "ASEAN": "ASEAN",
       "South and other Asia": "South & other Asia", "Middle East": "Middle East", "Africa": "Africa",
       "Japan and South Korea": "Japan & South Korea", "Taiwan": "Taiwan",
       "Latin America and Caribbean": "Latin America & Caribbean", "Canada and Oceania": "Canada & Oceania",
       "Russia and Central Asia": "Russia & Central Asia", "Hong Kong and Macau": "Hong Kong & Macau",
       "China, re-imports and not elsewhere specified": "China re-imports & n.e.s.", "China, re-imports": "China re-imports & n.e.s."}
SIX = ["ASEAN", "South & other Asia", "Middle East", "Africa", "Latin America & Caribbean", "Russia & Central Asia"]


def chs(*spans):
    out = []
    for s in spans:
        if isinstance(s, tuple):
            out += ["%02d" % i for i in range(s[0], s[1] + 1)]
        else:
            out.append(s)
    return out


GRP = {"elec": chs("85"), "mach": chs("84", (90, 92)), "veh": chs((86, 89)), "ev": ["870360", "870370", "870380"],
       "metal": chs((72, 76), (78, 83)), "gold": ["7108"], "text": chs((41, 43), (50, 67)),
       "furn": chs((44, 49), (68, 70), (93, 97)), "agri": chs((1, 24)), "chem": chs((28, 40)), "energy": ["27"],
       "ores": ["25", "26", "71"], "uncl": ["98", "99"]}
GNAME = {"Electrical and electronics": "elec", "Machinery and instruments": "mach", "Other vehicles and transport equipment": "veh",
         "Electric cars, plug-in hybrid and battery-electric": "ev", "Electric cars": "ev", "Metals and metal products": "metal",
         "Gold, HS 7108": "gold", "Textiles, apparel, footwear and leather": "text", "Furniture, toys and other manufactures": "furn",
         "Agri-food": "agri", "Chemicals, plastics and rubber": "chem", "Energy": "energy",
         "Ores, minerals and other precious metals": "ores", "Unclassified and e-commerce": "uncl"}
WBG = {"elec": "Electrical & electronics", "mach": "Machinery & instruments", "veh": "Other vehicles & transport equipment",
       "ev": "Electric cars (BEV & PHEV)", "metal": "Metals & metal products", "gold": "Gold (HS 7108)",
       "text": "Textiles, apparel, footwear & leather", "furn": "Furniture, toys & other manufactures", "agri": "Agri-food",
       "chem": "Chemicals, plastics & rubber", "energy": "Energy", "ores": "Ores, minerals & other precious metals",
       "uncl": "Unclassified & e-commerce"}
COMMOD = ["energy", "ores", "agri"]
MANUF = ["elec", "mach", "veh", "ev", "metal", "text", "furn", "chem", "uncl"]
EM = ["elec", "mach"]
IDX = {}
ALIAS = {"DR Congo": "Congo, Dem. Rep."}          # the essay's name: the workbook's name


def index():
    """Sums by period, flow, partner / region and chapter, in US$ bn; November alone and December 2025 by subtraction."""
    P, H = collections.defaultdict(float), collections.defaultdict(float)
    for (per, f, code), v in D["P"].items():
        v /= 1e9
        for who in (code, "R:" + D["region"].get(code, "?"), "W"):
            P[per, f, who] += v
    for (per, f, code, ch), v in D["H"].items():
        v /= 1e9
        for who in (code, "R:" + D["region"].get(code, "?"), "W"):
            H[per, f, who, ch] += v
    for X in (P, H):
        for k in list(X):
            if k[0] in ("26", "26o", "25", "25o", "2025"):
                rest = k[1:]
                X[("26n",) + rest] = X.get(("26",) + rest, 0.0) - X.get(("26o",) + rest, 0.0)
                X[("25n",) + rest] = X.get(("25",) + rest, 0.0) - X.get(("25o",) + rest, 0.0)
                X[("25d",) + rest] = X.get(("2025",) + rest, 0.0) - X.get(("25",) + rest, 0.0)
    IDX["P"], IDX["H"] = dict(P), dict(H)
    IDX["code"] = {}
    for c, n in D["name"].items():
        IDX["code"].setdefault(n, c)
    allch = sorted({k[3] for k in IDX["H"]})
    IDX["ch"] = allch


def who(x):
    if x is None:
        return "W"
    x = ALIAS.get(x, x)
    if x in IDX["code"]:
        return IDX["code"][x]
    if x in REG:
        return "R:" + REG[x]
    if x in REG.values():
        return "R:" + x
    raise KeyError(x)


def part(f, per, x=None, g=None):
    """US$ bn. x: partner, region, list of them or None for the world. g: group, chapter, list of them or None."""
    if isinstance(x, (list, tuple)):
        return sum(part(f, per, y, g) for y in x)
    # a name that is both a partner and a region (United States, Taiwan) is the same line in both
    w = who(x)
    if g is None:
        return IDX["P"].get((per, f, w), 0.0)
    gs = g if isinstance(g, (list, tuple)) else [g]
    cs = [c for h in gs for c in (GRP[h] if h in GRP else [h])]
    return sum(IDX["H"].get((per, f, w, c), 0.0) for c in cs)


def X(per, x=None, g=None):
    return part("E", per, x, g)


def M(per, x=None, g=None):
    return part("I", per, x, g)


def B(per, x=None, g=None):
    return X(per, x, g) - M(per, x, g)


def pc(a, b):
    return (a / b - 1) * 100


def sh(a, b):
    return a / b * 100


def yoy(fn, x=None, g=None, per="26"):
    """January-November 2026 on the same months of 2025 (or November on November), %."""
    return pc(fn(per, x, g), fn({"26": "25", "26n": "25n", "26o": "25o"}[per], x, g))


def xg(per):          # surplus without gold
    return B(per) - B(per, None, "gold")


CN = "China (re-imports)"
HK = "Hong Kong SAR"


def reimp(per, g=None):
    return M(per, CNAME(), g)


def CNAME():
    return [n for n, c in IDX["code"].items() if c == "142"][0]


# Hong Kong, at a margin m (None = the margin of the workbook's Assumptions sheet)
def net(per, m=None):
    m = D["K"]["margin"] if m is None else m
    return (1 - m) / D["K"]["hkd", per] / 1e6


def moved(per, region, m=None):
    """C&SD re-exports of Mainland-origin goods to a region's partners at China's export value, US$ bn."""
    return D["K"]["rxreg", per, region] * net(per, m)


REGS14 = list(dict.fromkeys(REG.values()))
NES = "China re-imports & n.e.s."
HKM = "Hong Kong & Macau"


def rt(per, m=None):
    """Round trips to the Mainland. For full years the destination 'Chinese Mainland' alone."""
    if ("rx", per, "142") in D["K"]:
        return D["K"]["rx", per, "142"] * net(per, m)
    return D["K"]["rxreg", per, NES] * net(per, m)


def allmoved(per, m=None):
    return sum(D["K"]["rxreg", per, r] for r in REGS14) * net(per, m)


def onward(per, m=None):
    return allmoved(per, m) - rt(per, m)


def own(per, m=None):
    return D["K"]["hkimp", per] / D["K"]["hkd", per] / 1e6 - allmoved(per, m)


def gap(per):
    return X(per, HK) - D["K"]["hkimp", per] / D["K"]["hkd", per] / 1e6


def gapxg(per):
    return gap(per) - X(per, HK, "gold")


def adj(per, region, m=None):
    """Adjusted exports to a region: recorded, plus what moves there from Hong Kong; Hong Kong gives it all up."""
    v = X(per, region) + moved(per, region, m)
    return v - allmoved(per, m) if region == HKM else v


def adjsh(per, region, m=None):
    return sh(adj(per, region, m), X(per))


def gold_price(per):
    yy, mm = {"26": (2026, range(1, 12)), "25": (2025, range(1, 12))}[per]
    return sum(D["G"]["%d-%02d" % (yy, k)] for k in mm) / 11


OZ = 32150.7


def census(country, year, upto=12):
    return sum(D["C"]["%d-%02d" % (year, k), country] for k in range(1, upto + 1)) / 1e3


def bea(country, year, q=4):
    return sum(D["B"]["X", "%dQ%d" % (year, k), country] - D["B"]["M", "%dQ%d" % (year, k), country] for k in range(1, q + 1)) / 1e3


def fk(per, x):
    """Finger-Kreinin index of the export basket to x with the basket to the United States, HS chapters,
    gold and electric cars folded back into chapters 71 and 87."""
    fold = {"7108": "71", "870360": "87", "870370": "87", "870380": "87"}

    def basket(w):
        b = collections.defaultdict(float)
        for c in IDX["ch"]:
            if isinstance(w, str):
                b[fold.get(c, c)] += IDX["H"].get((per, "E", w, c), 0.0)
            else:
                b[fold.get(c, c)] += IDX["H"].get((per, "E", "W", c), 0.0) - IDX["H"].get((per, "E", who("United States"), c), 0.0)
        t = sum(b.values())
        return {k: v / t for k, v in b.items()}
    a, u = basket(who(x)) if x else basket(None), basket(who("United States"))
    return 100 * sum(min(a.get(k, 0), u.get(k, 0)) for k in set(a) | set(u))


def partners(per, f):
    return {k[2]: v for k, v in IDX["P"].items() if k[0] == per and k[1] == f and k[2] != "W" and not k[2].startswith("R:")}


def hhi(per, f, drop=()):
    p = {k: v for k, v in partners(per, f).items() if k not in drop}
    t = sum(p.values())
    return sum((v / t * 100) ** 2 for v in p.values())


# ------------------------------------------------------------------------------------------------ 4. control totals
CONTROL = {"2018": (2486.7, 2135.8, 350.9, 412.4), "2025": (3770.2, 2590.1, 1180.2, 1256.3),
           "25": (3413.0, 2344.8, 1068.2, 1140.6), "26": (4212.5, 3052.4, 1160.1, 1365.6)}


def control():
    bad = []
    for per, want in CONTROL.items():
        got = (X(per), M(per), B(per), xg(per))
        for a, b in zip(want, got):
            if abs(a - b) > 0.05 + 1e-9:
                bad.append((per, a, b))
    # goods add up to partners, every period, both flows; the chapter map is the workbook's
    for per in YEARS + ["25", "25o", "26", "26o"]:
        for f in "EI":
            p = IDX["P"][per, f, "W"]
            h = sum(IDX["H"].get((per, f, "W", c), 0) for c in IDX["ch"])
            if abs(p - h) > 1e-6:
                bad.append((per, f, "goods against partners", p, h))
    for g, cs in GRP.items():
        for c in cs:
            if c in D["group"] and D["group"][c] != WBG[g]:
                bad.append((c, g, D["group"][c]))
    left = set(D["group"]) - {c for cs in GRP.values() for c in cs}
    if left:
        bad.append(("chapters without a group", sorted(left)))
    return bad


# ------------------------------------------------------------------------------------------------ 5. tables
NUM = re.compile(r"^[+−-]?\d[\d,]*(?:\.\d+)?$")


def tofloat(s):
    return float(s.replace(",", "").replace("−", "-").replace("+", ""))


def decimals(s):
    return len(s.split(".")[1]) if "." in s else 0


def ok(printed, value):
    """Within half of the last printed digit."""
    return abs(tofloat(printed) - value) <= 0.5 * 10 ** -decimals(printed) + 1e-9


def read_tables(lines):
    out, i = [], 0
    while i < len(lines):
        if lines[i].startswith("Table: "):
            t = {"n": len(out) + 1, "title": lines[i][7:].strip(), "line": i + 1}
            cells = lambda s: [c.strip() for c in s.strip().strip("|").split("|")] if False else [c.strip() for c in s.strip()[1:-1].split("|")]
            t["head"] = cells(lines[i + 1])
            t["rows"] = []
            j = i + 3
            while lines[j].startswith("|"):
                t["rows"].append((j + 1, cells(lines[j])))
                j += 1
            t["source"] = (j + 1, lines[j])
            out.append(t)
            i = j
        i += 1
    return out


def T2(t, res):
    prev = {y: str(int(y) - 1) for y in YEARS[1:]}
    for ln, r in t["rows"]:
        per = {"Jan–Nov 2025": "25", "Jan–Nov 2026": "26"}.get(r[0], r[0] if r[0] in YEARS else None)
        if per:
            res(ln, r, 1, X(per)); res(ln, r, 2, M(per)); res(ln, r, 3, B(per)); res(ln, r, 6, sh(B(per), X(per)))
            if per in prev:
                res(ln, r, 4, pc(X(per), X(prev[per]))); res(ln, r, 5, pc(M(per), M(prev[per])))
            if per == "26":
                res(ln, r, 4, yoy(X)); res(ln, r, 5, yoy(M))


CAGR = lambda a, b, n: ((b / a) ** (1 / n) - 1) * 100


def moves(ln, r, c, fn_change, names, res):
    """A cell such as 'ASEAN +103; EU-27 +83': the numbers, and that these are the largest moves with that sign."""
    shown = []
    for bit in r[c].split(";"):
        m = re.match(r"^\s*(.+?)\s([+−]\d+)\s*$", bit)
        if not m:
            res.bad(ln, r, c, "cannot read: " + bit); continue
        key = [k for k in names if k.lower().startswith(m.group(1).lower())]
        if len(key) != 1:
            res.bad(ln, r, c, "no such line: " + m.group(1)); continue
        res.value(ln, r, c, m.group(2), fn_change(names[key[0]]))
        shown.append((names[key[0]], m.group(2)[0]))
    allv = {v: fn_change(v) for v in set(names.values())}
    up = sorted((v for v in allv if allv[v] > 0), key=lambda v: -allv[v])
    dn = sorted((v for v in allv if allv[v] < 0), key=lambda v: allv[v])
    for sign, order in (("+", up), ("−", dn)):
        s = [k for k, g in shown if g == sign]
        if s and s != order[:len(s)]:
            res.note(ln, r, c, "listed %s; by size the order is %s" % (s, [(k, round(allv[k], 1)) for k in order[:len(s) + 1]]))


def T3(t, res):
    span = {"2015–2016": ("2015", "2016", 1), "2016–2019": ("2016", "2019", 3), "2019–2022": ("2019", "2022", 3),
            "2022–2025": ("2022", "2025", 3), "Jan–Nov 2026 on Jan–Nov 2025": ("25", "26", 1)}
    rn = {k: v for k, v in REG.items() if k not in ("China, re-imports",)}
    gx = {"Electronics": "elec", "textiles": "text", "machinery": "mach", "chemicals": "chem", "Other vehicles": "veh",
          "chapters 98–99": "uncl", "furniture and toys": "furn", "energy": "energy", "ores": "ores", "agri-food": "agri", "gold": "gold",
          "metals": "metal", "electric cars": "ev"}
    for ln, r in t["rows"]:
        a, b, n = span[r[1]]
        res(ln, r, 2, CAGR(X(a), X(b), n)); res(ln, r, 3, CAGR(M(a), M(b), n))
        res(ln, r, 4, B(b) - B(a)); res(ln, r, 5, B(b))
        moves(ln, r, 6, lambda k: X(b, k) - X(a, k), rn, res)
        moves(ln, r, 7, lambda k: X(b, None, k) - X(a, None, k), gx, res)
        moves(ln, r, 8, lambda k: M(b, None, k) - M(a, None, k), gx, res)


def T4(t, res):
    for ln, r in t["rows"]:
        if r[0].startswith("Round trips"):
            res(ln, r, 8, sh(adj("2018", NES), X("2018"))); res(ln, r, 9, sh(adj("26", NES), X("26"))); continue
        g = SIX if r[0].startswith("Six") else ([None] if r[0] == "Total" else [REG[r[0]]])
        x = lambda per: sum(X(per, k) for k in g)
        res(ln, r, 1, x("2018")); res(ln, r, 2, x("2025")); res(ln, r, 3, x("26")); res(ln, r, 4, pc(x("26"), x("25")))
        for c, per in ((5, "2018"), (6, "2025"), (7, "26")):
            res(ln, r, c, sh(x(per), X(per)))
        for c, per in ((8, "2018"), (9, "26")):
            res(ln, r, c, 100.0 if r[0] == "Total" else sum(adjsh(per, k) for k in g))


def ranks(per, f="E", drop=()):
    p = partners(per, f)
    return {D["name"][c]: i + 1 for i, c in enumerate(sorted((c for c in p if c not in drop), key=lambda c: -p[c]))}


def T5(t, res):
    r26, r18 = ranks("26"), ranks("2018")
    for ln, r in t["rows"]:
        n = r[1]
        res(ln, r, 0, r26[n])
        for c, per in ((2, "2015"), (3, "2018"), (4, "2025"), (5, "26")):
            res(ln, r, c, X(per, n))
        res(ln, r, 6, yoy(X, n)); res(ln, r, 7, sh(X("26", n), X("26"))); res(ln, r, 8, r18[n])
    if [r[1] for _, r in t["rows"]] != sorted(r26, key=r26.get)[:20]:
        res.bad(t["line"], ["", "the list of twenty"], 1, "not the twenty largest in order")


FIVE = ["Vietnam", "Mexico", "Thailand", "Malaysia", "India"]


def T6(t, res):
    for ln, r in t["rows"]:
        p, s = r[0], r[1] if len(r) > 1 else ""
        if s in ("China's exports", "China's imports"):
            fn = X if "exports" in s else M
            for c, per in ((2, "2018"), (3, "2025"), (4, "25"), (5, "26")):
                res(ln, r, c, fn(per, p))
        elif s.startswith("Electronics share"):
            for c, per in ((2, "2018"), (3, "2025"), (5, "26")):
                res(ln, r, c, sh(X(per, p, "elec"), X(per, p)))
        elif s == "GACC exports to the United States":
            for c, per in ((2, "2018"), (3, "2025"), (4, "25o"), (5, "26o")):
                res(ln, r, c, X(per, "United States"))
        elif s.startswith("US imports from"):
            res(ln, r, 2, F18[p]); res(ln, r, 3, census(p, 2025)); res(ln, r, 4, census(p, 2025, 10)); res(ln, r, 5, census(p, 2026, 10))
        elif s.startswith("Mirror gap"):
            res(ln, r, 2, X("2018", "United States") - F18["China"])
            res(ln, r, 3, X("2025", "United States") - census("China", 2025))
            res(ln, r, 4, X("25o", "United States") - census("China", 2025, 10))
            res(ln, r, 5, X("26o", "United States") - census("China", 2026, 10))
        elif s == "US balance":
            q = FIVE if p.startswith("Five") else [p.replace("Memo: ", "")]
            for c, (y, n) in ((2, (2018, 4)), (3, (2025, 4)), (4, (2025, 3)), (5, (2026, 3))):
                res(ln, r, c, sum(bea(k, y, n) for k in q))


PER7 = ["2015", "2018", "2022", "2024", "2025", "25", "26"]


def T7(t, res):
    for ln, r in t["rows"]:
        if r[0].startswith("**"):
            continue
        x = None if r[0].startswith("World") else r[0]
        for c, per in enumerate(PER7, 1):
            res(ln, r, c, fk(per, x))


def goods_table(fn):
    def T(t, res):
        for ln, r in t["rows"]:
            g = None if r[0] == "Total" else GNAME[r[0]]
            for c, per in ((1, "2018"), (2, "2025"), (3, "25"), (4, "26")):
                res(ln, r, c, fn(per, None, g))
            res(ln, r, 5, yoy(fn, None, g)); res(ln, r, 6, sh(fn("26", None, g) - fn("25", None, g), fn("26") - fn("25")))
            for c, per in ((7, "2018"), (8, "2025"), (9, "26")):
                res(ln, r, c, sh(fn(per, None, g), fn(per)))
    return T


def T9(t, res):
    EV = ["870360", "870380"]
    cols = ["2021", "2022", "2023", "2024", "2025", "25", "26"]
    rows = []
    for ln, r in t["rows"]:
        if r[0].startswith("**"):
            continue
        x, g = None, GRP["ev"]
        if r[0].startswith("Plug-in"):
            g = "870360"
        elif r[0].startswith("Battery"):
            g = "870380"
        elif r[0] == "EU-27":
            x = "EU-27"
        elif r[0] != "All electric cars":
            x = r[0]; rows.append(x)
        for c, per in enumerate(cols, 1):
            res(ln, r, c, X(per, x, g))
        res(ln, r, 8, yoy(X, x, g)); res(ln, r, 9, sh(X("26", x, "870360"), X("26", x, EV)))
    p = {D["name"][c]: X("26", D["name"][c], "ev") for c in partners("26", "E")}
    if rows != sorted(p, key=lambda k: -p[k])[:12]:
        res.bad(t["line"], ["", "twelve largest"], 1, "not the twelve largest in order: %s" % sorted(p, key=lambda k: -p[k])[:13])


def T11(t, res):
    for ln, r in t["rows"]:
        g = None if r[0] == "Total" else GNAME[r[0]]
        b = lambda per: B(per, None, g)
        for c, v in ((1, b("2018")), (2, b("2025")), (3, b("2025") - b("2018")), (4, X("2025", None, g) - X("2018", None, g)),
                     (5, M("2025", None, g) - M("2018", None, g)), (6, b("25")), (7, b("26")), (8, b("26") - b("25"))):
            res(ln, r, c, v)


def T12(t, res):
    inc = M("26") - M("25")
    up, dn = [], []
    sec = None
    for ln, r in t["rows"]:
        if r[0].startswith("**"):
            sec = r[0]; continue
        x = g = None
        if r[0] in GNAME:
            g = GNAME[r[0]]
        elif r[0] == "China, re-imports":
            x = CNAME(); up.append(x)
        elif r[0] != "All imports":
            x = r[0]
            (up if "increases" in sec else dn).append(x)
        a, b = M("25", x, g), M("26", x, g)
        for c, v in ((1, a), (2, b), (3, b - a), (4, pc(b, a)), (5, sh(b - a, inc))):
            res(ln, r, c, v)
        if g == "gold":
            p0, p1 = gold_price("25"), gold_price("26")
            res(ln, r, 6, a * (p1 / p0 - 1))
            m = re.match(r"About ([\d,]+) to about ([\d,]+)$", r[7])
            res.value(ln, r, 7, m.group(1), a * 1e9 / (p0 * OZ)); res.value(ln, r, 7, m.group(2), b * 1e9 / (p1 * OZ))
    ch = {D["name"][c]: M("26", D["name"][c]) - M("25", D["name"][c]) for c in set(partners("26", "I")) | set(partners("25", "I"))}
    o = sorted(ch, key=lambda k: -ch[k])
    if up != o[:len(up)]:
        res.bad(t["line"], ["", "largest increases"], 1, "order by size: %s" % [(k, round(ch[k], 1)) for k in o[:len(up) + 1]])
    if dn != o[::-1][:len(dn)]:
        res.bad(t["line"], ["", "largest falls"], 1, "order by size: %s" % [(k, round(ch[k], 1)) for k in o[::-1][:len(dn) + 1]])


def per_label(s):
    return {"Jan–Nov 2025": "25", "Jan–Nov 2026": "26"}.get(s, s)


def T13(t, res):
    for ln, r in t["rows"]:
        per = per_label(r[0])
        for c, v in ((1, B(per)), (2, B(per, None, "gold")), (3, xg(per)), (4, sh(M(per, None, "gold"), M(per))), (5, reimp(per)),
                     (6, rt(per)), (7, X(per) - rt(per))):
            res(ln, r, c, v)


def T14(t, res):
    two = []
    for ln, r in t["rows"]:
        x = CNAME() if r[0].startswith("China") else r[0]
        two.append(X("26", x, EM) + M("26", x, EM))
        for c, per in ((1, "2018"), (2, "2025"), (3, "26")):
            res(ln, r, c, X(per, x, EM)); res(ln, r, c + 3, M(per, x, EM)); res(ln, r, c + 6, B(per, x, EM))
    allp = sorted((X("26", D["name"][c], EM) + M("26", D["name"][c], EM) for c in set(partners("26", "E")) | set(partners("26", "I"))), reverse=True)
    if any(abs(a - b) > 1e-6 for a, b in zip(two, allp)):
        res.bad(t["line"], ["", "order of partners"], 1, "not the largest by two-way trade, in order")


def T15(t, res):
    for ln, r in t["rows"]:
        per = per_label(r[0])
        for c, v in ((1, X(per, HK)), (2, onward(per)), (3, rt(per)), (4, own(per)), (5, gap(per)), (6, gapxg(per)), (7, reimp(per)),
                     (8, sh(X(per, HK), X(per)))):
            res(ln, r, c, v)


def T16(t, res):
    for ln, r in t["rows"]:
        x = None if r[0] == "Total" else REG[r[0]]
        c = 1
        for g in COMMOD:
            for per in ("2018", "25", "26"):
                res(ln, r, c, M(per, x, g)); c += 1


def T17(t, res):
    for ln, r in t["rows"]:
        x = None if r[0] == "Total" else REG[r[0]]
        for c, per in enumerate(("2015", "2018", "2022", "2025", "25", "26"), 1):
            res(ln, r, c, B(per, x))
        res(ln, r, 7, B("26", x) - B("25", x))


def T18(t, res):
    lists, sec = {"s": [], "d": []}, None
    for ln, r in t["rows"]:
        if r[0].startswith("**"):
            sec = "s" if "surpluses" in r[0] else "d"; continue
        x = r[0]; lists[sec].append(ALIAS.get(x, x))
        if REG.get(r[1]) != D["region"][IDX["code"][ALIAS.get(x, x)]]:
            res.bad(ln, r, 1, "region in the workbook: " + D["region"][IDX["code"][ALIAS.get(x, x)]])
        for c, v in ((2, B("2018", x)), (3, B("2025", x)), (4, B("25", x)), (5, B("26", x)), (6, X("26", x)), (7, M("26", x))):
            res(ln, r, c, v)
    b = {D["name"][c]: B("2025", D["name"][c]) for c in set(partners("2025", "E")) | set(partners("2025", "I")) if c != "142"}
    o = sorted(b, key=lambda k: -b[k])
    for k, want in (("s", o[:10]), ("d", o[::-1][:10])):
        if lists[k] != want:
            res.bad(t["line"], ["", "ten largest"], 1, "by size in 2025: %s" % [(x, round(b[x], 1)) for x in want])


def T22(t, res):
    for ln, r in t["rows"]:
        per = per_label(r[0])
        rec = r[1].startswith("Reported")
        m = 0.0 if r[1] == "0%" else D["K"]["cs", per] if r[1].startswith("C&SD") else 0.23 if r[1].startswith("23%") else 0.25
        if r[1].startswith("C&SD"):
            res.value(ln, r, 1, re.search(r"([\d.]+)%", r[1]).group(1), D["K"]["cs", per] * 100)
        a = (lambda x: X(per, x)) if rec else (lambda x: adj(per, x, m))
        for c, x in ((2, "United States"), (3, "EU-27"), (4, "ASEAN"), (5, HKM), (6, NES)):
            res(ln, r, c, a(x))
        for c, x in ((7, "United States"), (8, "ASEAN"), (9, "EU-27")):
            res(ln, r, c, sh(a(x), X(per)))


TABLES = {2: T2, 3: T3, 4: T4, 5: T5, 6: T6, 7: T7, 8: goods_table(X), 9: T9, 10: goods_table(M), 11: T11, 12: T12, 13: T13, 14: T14,
          15: T15, 16: T16, 17: T17, 18: T18, 22: T22}


class Res:
    """Collects the comparisons of one table; knows which cells carry a number and were not reached."""

    def __init__(self, t):
        self.t, self.fail, self.notes, self.seen, self.n = t, [], [], set(), 0

    def __call__(self, ln, r, c, v):
        s = r[c].replace("**", "").strip()
        if s in ("—", ""):
            return
        if not NUM.match(s):
            self.bad(ln, r, c, "not a number: " + s); return
        self.value(ln, r, c, s, v)

    def value(self, ln, r, c, s, v):
        self.n += 1
        self.seen.add((ln, c))
        if not ok(s, v):
            self.fail.append((self.t["n"], ln, r[0], self.t["head"][c] if c < len(self.t["head"]) else "", s, v))

    def bad(self, ln, r, c, why):
        self.fail.append((self.t["n"], ln, r[0], self.t["head"][c] if c < len(self.t["head"]) else "", why, None))

    def note(self, ln, r, c, why):
        self.notes.append((self.t["n"], ln, r[0], self.t["head"][c], why))


def check_tables(lines):
    ts = read_tables(lines)
    fails, notes, n, unreached = [], [], 0, []
    for t in ts:
        if t["n"] not in TABLES:
            continue
        res = Res(t)
        try:
            TABLES[t["n"]](t, res)
        except Exception as e:                      # a row or a label that no longer reads: that is a finding too
            fails.append((t["n"], t["line"], "", "", "the table no longer reads: %r" % (e,), None))
        fails += res.fail; notes += res.notes; n += res.n
        for ln, r in t["rows"]:
            for c, s in enumerate(r):
                s2 = s.replace("**", "").strip()
                if NUM.match(s2) and (ln, c) not in res.seen and not (c == 0 and t["n"] in (2, 13, 15, 22)):
                    unreached.append((t["n"], ln, r[0], t["head"][c], s2))
    return ts, fails, notes, n, unreached


# ------------------------------------------------------------------------------------------------ 6. outside series
# Federal Reserve Bank of St. Louis (FRED), pulled by this check on 2 January 2027. The folder holds no copy of these.
# US Census imports, customs basis, sum of the twelve months of 2018, US$ bn: IMPCH, IMP5520, IMPMX, IMP5490, IMP5570, IMP5330.
F18 = {"China": 538.514, "Vietnam": 49.139, "Mexico": 343.681, "Thailand": 31.873, "Malaysia": 39.342, "India": 54.250}
# EXCHUS, yuan per US$: the Federal Reserve's own monthly means of the daily H.10 rate (DEXCHUS), January to November.
CNY = {2025: [7.2957, 7.2734, 7.2493, 7.2968, 7.2166, 7.1804, 7.1741, 7.1727, 7.1235, 7.12, 7.1069], 2026: [6.9692, 6.9064, 6.8921, 6.8371, 6.7996, 6.7758, 6.7757, 6.7361, 6.7084, 6.6844, 6.6669]}
# DCOILBRENTEU, US$ a barrel, mean of the daily prices of each month.
BRENT = {2022: [86.5052, 97.129, 117.2452, 104.5753, 113.3376, 122.711, 111.9257, 100.4464, 89.7648, 93.3319, 91.4155, 80.924], 2025: [79.2705, 75.438, 72.7329, 68.1345, 64.453, 71.4448, 71.0413, 67.87, 67.9855, 64.5435, 63.797, 62.5443], 2026: [66.6024, 70.887, 103.1345, 117.2875, 107.1395, 85.3991, 83.7587, 91.076, 114.1591, 123.9273, 95.6624, 92.2853]}


def cny(year, month=None):
    return CNY[year][month - 1] if month else sum(CNY[year][:11]) / 11


def brent(year, upto=12):
    return sum(BRENT[year][:upto]) / upto


def brentm(month):
    return BRENT[2026][month - 1]


# ------------------------------------------------------------------------------------------------ 7. terms used by the sentences
US, KR, TW = "United States", "South Korea", "Taiwan"
OTHERM = ["veh", "ev", "chem", "text", "furn", "uncl"]
ESSAY_LINES = []


def dX(x=None, g=None, a="25", b="26"):
    return X(b, x, g) - X(a, x, g)


def dM(x=None, g=None, a="25", b="26"):
    return M(b, x, g) - M(a, x, g)


def dB(x=None, g=None, a="25", b="26"):
    return B(b, x, g) - B(a, x, g)


def cur():                     # currency: dollar growth over GACC's own growth in yuan, +18.1%
    return ((1 + yoy(X) / 100) / 1.181 - 1) * 100


def vol():                     # volume, the residual after currency 1.0451 and price 1.094
    return ((1 + yoy(X) / 100) / 1.0451 / 1.094 - 1) * 100


def bea5(y, q=4):
    return sum(bea(k, y, q) for k in FIVE)


def mes(per):
    return sh(M(per, "Middle East", "energy"), M(per, None, "energy"))


def phev(per, x):
    return sh(X(per, x, "870360"), X(per, x, ["870360", "870380"]))


def mxgr(per):                 # imports without gold and without re-imports (re-imported gold counted once)
    return M(per) - M(per, None, "gold") - reimp(per) + reimp(per, "gold")


def xgr(per):                  # exports on the same basis: without gold and without the goods that came back
    return X(per) - X(per, None, "gold") - reimp(per) + reimp(per, "gold")


def tonnes(per):
    return M(per, None, "gold") * 1e9 / (gold_price(per) * OZ)


def spread(region, per):
    v = [adjsh(per, region, m / 100) for m in range(0, 26)]
    return max(v) - min(v)


def max_spread():
    return max(spread(r, p) for r in REGS14 if r not in (HKM, NES) for p in ("2018", "2025", "25", "26"))


def top(per, f):
    p = {c: v for c, v in partners(per, f).items() if c != "142"}
    return D["name"][max(p, key=p.get)]


def topn(per, n):
    return sh(sum(sorted(partners(per, "E").values(), reverse=True)[:n]), X(per))


def rank_dB():
    r = [k for k in REGS14 if k not in (HKM, NES)]
    return sorted(r, key=lambda k: -dB(k))[:2]


def rank_share(a, b):
    r = [k for k in REGS14 if k != NES]
    return sorted(r, key=lambda k: -(sh(X(b, k), X(b)) - sh(X(a, k), X(a))))


def slowest20():
    r = ranks("2025")
    t = [k for k in r if r[k] <= 20]
    g = sorted(t, key=lambda k: yoy(X, k))
    neg = [k for k in t if yoy(X, k) < 0]
    return neg == ["United Arab Emirates"] and g[1:5] == ["Japan", "Netherlands", "Mexico", US]


def fastest20(n):
    r = ranks("26")
    return set(sorted((k for k in r if r[k] <= 20), key=lambda k: -yoy(X, k))[:n])


def cm(month):                 # US Census imports from China, month of 2026 on month of 2025
    return pc(D["C"]["2026-%02d" % month, "China"], D["C"]["2025-%02d" % month, "China"])


def corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5


_disp = {}


def disp():
    """By HS chapter, gold and electric cars folded back: change of exports 2018 to 2025 to the United States, ASEAN, Mexico."""
    if not _disp:
        fold = {"7108": "71", "870360": "87", "870370": "87", "870380": "87"}
        ch = collections.defaultdict(list)
        for c in IDX["ch"]:
            ch[fold.get(c, c)].append(c)
        d = {c: [dX(k, cs, "2018", "2025") for k in (US, "ASEAN", "Mexico")] for c, cs in ch.items()}
        f = [v for v in d.values() if v[0] < 0]
        _disp.update(n=len(f), us=sum(v[0] for v in f), asean=sum(v[1] for v in f), mexico=sum(v[2] for v in f),
                     rose=[sum(v[i] > 0 for v in f) for i in (1, 2)],
                     r_asean=corr([v[0] for v in d.values()], [v[1] for v in d.values()]),
                     r_mexico=corr([v[0] for v in d.values()], [v[2] for v in d.values()]))
    return _disp


def fastest_group():
    g = {k: X("2025", None, k) / X("2018", None, k) for k in GRP if k not in ("veh", "ev")}
    v = X("2025", None, ["veh", "ev"]) / X("2018", None, ["veh", "ev"])
    return "vehicles" if v > max(g.values()) else max(g, key=g.get)


def fastest_em_region():
    r = {k: yoy(X, k, EM) for k in REGS14 if k != NES}
    return max(r, key=r.get) == "ASEAN"


def largest_veh_loss():
    return min((k for k in REGS14), key=lambda k: dM(k, "veh", "2018", "2025"))


def largest_em_change():
    a = {k: abs(dB(k, EM, "2018", "26")) for k in REGS14}
    b = {k: abs(dB(k, EM, "2018", "2025")) for k in REGS14}
    return max(a, key=a.get) == "ASEAN" and max(b, key=b.get) == "ASEAN"


def em_narrowing():
    n = {D["name"][c]: dB(D["name"][c], EM, "2018", "2025") for c in partners("2018", "E") if B("2018", D["name"][c], EM) > 0}
    return min(n, key=n.get)


def top_moves_balance():
    d = {c: abs(dB(None, c)) for c in IDX["ch"]}
    k = max(d, key=d.get)
    return "gold" if k == "7108" else k


def energy_movers():
    p = {D["name"][c]: dM(D["name"][c], "energy") for c in set(partners("26", "I")) | set(partners("25", "I"))}
    o = sorted(p, key=p.get)
    return o[:3], o[::-1][:3]


def big4():
    b = {D["name"][c]: B("26", D["name"][c]) for c in set(partners("26", "E")) | set(partners("26", "I")) if c != "142"}
    o = sorted(b, key=lambda k: -b[k])
    return o[:4] == [HK, US, "India", "Vietnam"] and o[::-1][:4] == [TW, KR, "Switzerland", "Australia"]


def n_codes():
    return D["ncodes"]


def n_chapters():
    return len({c[:2] for c in D["hsmap"]})


def refs():
    out, tier = collections.Counter(), None
    on = False
    for s in ESSAY_LINES:
        if s.startswith("## "):
            on = s.startswith("## References")
        if on and s.startswith("**"):
            m = re.match(r"\*\*Tier (\d)", s)
            tier = int(m.group(1)) if m else None
        elif on and s.startswith("- ") and tier:
            out[tier] += 1
    return out


# ------------------------------------------------------------------------------------------------ 8. the sentences
EVID = {k: "ChinaTrade_VERIFY_%s_20261207.md" % k for k in "ABCDEFGHI"}
EVID.update(DATA="ChinaTrade_VERIFY_DATA_20261207.md", DATAV2="ChinaTrade_VERIFY_DATA_V2_20270102.md",
            GAPS="ChinaTrade_VERIFY_GAPS_V2_20270102.md")
_ev = {}
# Facts that no evidence file holds: read on the page itself on 2 January 2027, in this check's words.
OPENED = """
European Commission (2026d), Regulation (EU) 2026/2614, Tables 2, 4 and 15, Article 1(2) and Annex II: hybrid cars imported from China 46,001 (2023), 302,403 (2025),
486,582 (July 2025 to June 2026), 170,748 (second quarter of 2026); 27% of China's hybrid passenger-car exports went to the Union in 2025; quota for China
86,301 to 28 February 2027, 88,219 to 31 May and 17,260 to 18 June, 191,780 in all.
"""


def evidence(name):
    if not _ev:
        for k, f in EVID.items():
            with open(os.path.join(ESSAY_DIR, f), encoding="utf-8") as h:
                _ev[k] = h.read()
    return OPENED if name == "SRC" else "\n".join(_ev.values()) if name == "ANY" else _ev[name]


TEXT = r'''
# One block per line of the essay. TOKEN = formula (recomputed) | TOKEN ~ FILE /pattern/ (outside fact, matched to its evidence row)
# "words" ? low high = formula (a size written in words) | ! statement = formula that must be true | TOKEN # identifier, not a quantity
@5
8.6% = yoy(B)
US$1,160.1bn = B('26')
19.7% = pc(xg('26'), xg('25'))
US$1,365.6bn = xg('26')
US$1,256.3bn = xg('2025')
US$1.28 trillion = (B('26') + B('25d') * B('26') / B('25')) / 1000
@7
23.4% = yoy(X)
18.1% ~ GAPS /exports 28\.87tn \(\+18\.1%\)/
9.4% ~ D /\+9\.4%/
7.9% ~ D /\+7\.9%/
"about a quarter" ? 0.22 0.28 = 0.244
"roughly flat prices" ? 0.99 1.03 = 1.020
17% ~ D /117\.4/
! the index is in dollars: its September growth, 37.8%, is within 2 points of GACC's in dollars (36.3%) and 8 above GACC's in yuan (29.6%) = abs(37.8 - 36.3) < 2 and 37.8 - 29.6 > 8
@9
68.1% = sh(dX(None, EM), dX())
56.9% = sh(dM(None, EM), dM())
US$142.2bn = dB(None, EM)
US$91.9bn = dB()
US$362.7bn = dX(None, 'elec')
US$275.9bn = dM(None, 'elec')
US$305.8bn = M('26', KR)
89% = sh(dM(KR, 'elec'), dM(KR))
! South Korea is the largest source of imports in eleven months, re-imports apart = top('26', 'I') == KR
! and was not in the same months of 2025 = top('25', 'I') != KR
! electronics is the group with the largest gain in the surplus = max((k for k in GRP), key=lambda k: dB(None, k)) == 'elec'
@11
19.2% = sh(X('2018', US), X('2018'))
10.5% = sh(X('26', US), X('26'))
20.4% = adjsh('2018', US)
10.8% = adjsh('26', US)
0.4 point = max(spread(US, '2018'), spread(US, '26'))
42.7% = -pc(census('China', 2025), F18['China'])
12.2% = -pc(X('2025', US), X('2018', US))
US$146.8bn = X('26o', US) - census('China', 2026, 10)
! exports to the United States in eleven months exceed all of 2025 = X('26', US) > X('2025', US)
! the adjusted fall is larger than the recorded one = adjsh('2018', US) - adjsh('26', US) > sh(X('2018', US), X('2018')) - sh(X('26', US), X('26'))
@13
US$215.2bn = bea('China', 2025) - bea('China', 2018)
US$352.3bn = bea5(2018) - bea5(2025)
US$131.8bn = bea('Taiwan', 2018) - bea('Taiwan', 2025)
11% ~ C /about 11% \(2018/
25% ~ C /about 25% \(2020/
6.5% ~ C /6\.5% at province/
1.7% ~ C /1\.7% at firm level/
16.5% ~ C /16\.5% of Vietnam/
! the proposals of 25 November 2026 name Vietnam, India, Malaysia and Thailand and not Mexico = (lambda s: all(k in s for k in ('Vietnam', 'India', 'Malaysia', 'Thailand')) and 'Mexico' not in s)([x for x in evidence('C').split('\n') if x.startswith('| C18 ')][0])
@15
"grew by half" ? 0.48 0.53 = X('2025') / X('2018') - 1
"by a fifth" ? 0.19 0.22 = M('2025') / M('2018') - 1
US$829.2bn = B('2025') - B('2018')
US$1,122bn = dB(None, MANUF, '2018', '2025')
US$293bn = -dB(None, COMMOD + ['gold'], '2018', '2025')
"almost half" ? 0.44 0.50 = 1 - M('2025', None, 'veh') / M('2018', None, 'veh')
US$8.9bn = -B('2018', None, 'chem')
US$131.3bn = B('2025', None, 'chem')
US$1,264.5bn = M('26', None, EM)
! imports grew in electronics, machinery and metals = all(dM(None, k, '2018', '2025') > 20 for k in ('elec', 'mach', 'metal'))
@17
US$91.8bn = dB('ASEAN')
US$336.4bn = B('26', 'ASEAN')
+37.5% = yoy(B, 'ASEAN')
US$102.4bn = B('2018', 'EU-27')
US$79.0bn = dB('EU-27')
US$345.5bn = B('26', 'EU-27')
+29.7% = yoy(B, 'EU-27')
US$28.8bn = -B('2018', 'Germany')
US$47.0bn = B('26', 'Germany')
"about half" ? 0.45 0.55 = (191780 / 200 * 30) / (170748 / 3)
! ASEAN and the EU have the two largest increases among regions other than Hong Kong = rank_dB() == ['ASEAN', 'EU-27']
! the surplus rose more with ASEAN and with the EU than with the United States, to 2025 and in 2026 = all(min(f('ASEAN'), f('EU-27')) > f(US) for f in (lambda k: B('2025', k) - B('2018', k), lambda k: dB(k)))
@19
36.1% = mes('25')
27.3% = mes('26')
22.0% = sh(M('25', 'Russia & Central Asia', 'energy'), M('25', None, 'energy'))
26.7% = sh(M('26', 'Russia & Central Asia', 'energy'), M('26', None, 'energy'))
38.8% = mes('26n')
24.9% = yoy(X, 'Russia & Central Asia')
! above its share a year earlier = mes('26n') > mes('25n')
@21
US$448.1bn = X('26', HK)
US$148.8bn = dX(HK)
US$51.3bn = rt('26') - rt('25')
US$140.2bn = rt('26')
34.5% = sh(rt('26') - rt('25'), dX(HK))
US$65.7bn = gap('26') - gap('25')
US$122.2bn = gap('26')
44.2% = sh(gap('26') - gap('25'), dX(HK))
17.3% = pc(onward('26'), onward('25'))
US$122.9bn = onward('26')
23% = D['K']['margin'] * 100
! Hong Kong is the largest recorded destination = top('26', 'E') == HK
! onward shipments grew more slowly than exports = pc(onward('26'), onward('25')) < yoy(X)
@23
10.1% = 100 - sh(1060.6, B('2025'))
6.5% = 100 - sh(876.4, 937.5)
US$9bn = 1344 - 1335
@25
US$1,068.2bn = B('25')
@33
273 = n_codes()
14 = len(REGS14)
98 = n_chapters()
13 = len(GRP)
US$1,160.1bn = B('26')
US$1.16 trillion = B('26') / 1000
13 = len(YEARS) + 2
+18.1% ~ GAPS /\+18\.1%/
+24.6% ~ GAPS /\+24\.6%/
+23.4% = yoy(X)
+30.2% = yoy(M)
1.045 = (1 + yoy(X) / 100) / 1.181
! the same ratio for imports to three decimals = round((1 + yoy(M) / 100) / 1.246, 3) == 1.045
@35
142 #
23% = D['K']['margin'] * 100
22.6% ~ G /22\.6%/
@37
US$205.6bn = reimp('26')
US$112.0bn = reimp('25')
+83.5% = pc(reimp('26'), reimp('25'))
US$230.2bn = M('26', None, 'gold')
7.5% = sh(M('26', None, 'gold'), M('26'))
US$205.5bn = -B('26', None, 'gold')
98 #
US$0.5bn = X('2015', None, '98')
US$114.3bn = X('2025', None, '98')
3.0% = sh(X('2025', None, '98'), X('2025'))
@39
US$958.4bn = B('25o')
US$964.8bn ~ ANY /964\.8/
+8.6% = yoy(B)
US$1,068.2bn = B('25')
@45
23% = 23
@46
US$205.6bn = reimp('26')
US$112.0bn = reimp('25')
@47
US$230.2bn = M('26', None, 'gold')
7.5% = sh(M('26', None, 'gold'), M('26'))
@49
US$114.3bn = X('2025', None, '98')
3.0% = sh(X('2025', None, '98'), X('2025'))
@50
1.0451 = (1 + yoy(X) / 100) / 1.181
23.4% = yoy(X)
18.1% ~ GAPS /\+18\.1%/
6.0% = (cny(2025) / cny(2026) - 1) * 100
@51
US$1,068.2bn = B('25')
@55
US$1,180.2bn = B('2025')
US$1,189bn ~ I /1,189/
@56
US$1,335bn ~ I /1,335/
1.06 ~ I /1\.06/
@57
US$1,060.6bn ~ B /1,060\.6/
@58
US$1,563bn ~ I /1,563/
US$1,777bn ~ I /1,777/
@59
US$1,344bn ~ I /1,344/
@60
US$119.6bn = B('2025') - 1060.6
10.1% = 100 - sh(1060.6, B('2025'))
96.6% ~ I /96\.6%/
@61
US$61.1bn = 937.5 - 876.4
6.5% = 100 - sh(876.4, 937.5)
@64
! gold moved the balance by more than any other single chapter or product in 2026 = top_moves_balance() == 'gold'
@68
US$1,060.6bn ~ B /1,060\.6/
89.9% = sh(1060.6, B('2025'))
US$1,180.2bn = B('2025')
US$119.6bn = B('2025') - 1060.6
US$876.4bn ~ B /876\.4/
US$937.5bn ~ B /937\.5/
93.5% = sh(876.4, 937.5)
US$61.1bn = 937.5 - 876.4
95.6% = sh(247.4, 258.8)
88.7% = sh(278.9, 314.5)
96.1% = sh(350.1, 364.3)
@70
13,000 ~ I /13,000/
US$120bn ~ I /US\$120bn at end-2025/
0.6% ~ I /0\.6% of GDP/
96.6% ~ I /96\.6%/
3.8% ~ I /3\.8% to about 4\.4%/
4.4% ~ I /3\.8% to about 4\.4%/
20% ~ I /20% to about 24\.3%/
24.3% ~ I /20% to about 24\.3%/
@72
US$1,335bn ~ I /1,335/
US$1,344bn ~ I /1,344/
US$9bn = 1344 - 1335
US$202bn ~ I /US\$202bn/
@74
3.8% ~ B /3\.8% of GDP/
US$735bn ~ B /US\$735bn/
US$462bn ~ B /US\$462bn/
3.0% ~ B /gap 3\.0% of GDP/
−21.3% ~ B /−21\.3%/
US$725bn ~ B /US\$725bn/
5.2% ~ B /5\.2% of GDP/
4.9% ~ B /4\.9%/
1.4% ~ GAPS /1\.4% of GDP/
2.3% ~ GAPS /2\.3% in 2024/
3.3% ~ B /3\.3% of GDP in 2025/
3.8% ~ B /3\.8% of GDP/
US$654.1bn ~ B /654\.1/
90% = sh(654.1, 725)
US$930bn ~ B /US\$930bn/
! third quarter's pace = abs(654.1 + 276.1 - 930) < 1
@76
"about a tenth" ? 9.5 10.5 = 100 - sh(1060.6, B('2025'))
6.5% = 100 - sh(876.4, 937.5)
@78
US$61.1bn = 937.5 - 876.4
6.5% = 100 - sh(876.4, 937.5)
US$119.6bn = B('2025') - 1060.6
10.1% = 100 - sh(1060.6, B('2025'))
@82
"more than tripled" ? 3.0001 3.5 = B('2025') / B('2018')
US$2,273.5bn = X('2015')
US$3,770.2bn = X('2025')
US$1,679.6bn = M('2015')
US$2,590.1bn = M('2025')
US$350.9bn = B('2018')
US$1,180.2bn = B('2025')
! rises every year but one after 2018 = sum(B(str(y)) < B(str(y - 1)) for y in range(2019, 2026)) == 1
! 2025 is the record of the series = max(YEARS, key=B) == '2025'
! of the five phases two widened the deficit side and three the surplus = [B('2016') > B('2015'), B('2019') > B('2016'), B('2022') > B('2019'), B('2025') > B('2022'), B('26') > B('25')] == [False, False, True, True, True]
@86
US$1,283.5bn = X('2025') - X('2018')
US$454.3bn = M('2025') - M('2018')
US$829.2bn = B('2025') - B('2018')
"little more than a third" ? 0.334 0.37 = (M('2025') - M('2018')) / (X('2025') - X('2018'))
14.1% = sh(B('2018'), X('2018'))
31.3% = sh(B('2025'), X('2025'))
69 = sh(M('2025'), X('2025'))
86 = sh(M('2018'), X('2018'))
30.2% = yoy(M)
US$3,052.4bn = M('26')
23.4% = yoy(X)
US$4,212.5bn = X('26')
8.6% = yoy(B)
US$1,160.1bn = B('26')
27.5% = sh(B('26'), X('26'))
31.3% = sh(B('25'), X('25'))
! imports flat or falling in 2019, 2020 and 2022 to 2025 (within 1.1%) = all(pc(M(y), M(str(int(y) - 1))) < 1.1 for y in ('2019', '2020', '2022', '2023', '2024', '2025'))
@103
1,076 ~ GAPS /US\$1,076bn/
@104
+8.6% = yoy(B)
@106
23.4 = yoy(X)
@107
18.1 ~ GAPS /\+18\.1%/
@108
4.51 = cur()
1.0451 = (1 + yoy(X) / 100) / 1.181
6.0% = (cny(2025) / cny(2026) - 1) * 100
@109
9.4 ~ D /prices \+9\.4%/
@110
7.9 ~ D /volume \+7\.9%/
+17.6% ~ D /\+17\.6%/
@111
1.181 = 1.181
1.0451 = (1 + yoy(X) / 100) / 1.181
1.234 = 1 + yoy(X) / 100
@117
16.1% = pc(M('2017'), M('2016'))
15.8% = pc(M('2018'), M('2017'))
7.9% = pc(X('2017'), X('2016'))
9.9% = pc(X('2018'), X('2017'))
US$243.0bn = B('2015') - B('2018')
US$2,590.1bn = M('2025')
US$2,706.5bn = M('2022')
US$225.8bn = X('2025') - X('2022')
US$342.2bn = B('2025') - B('2022')
2.1% = CAGR(X('2022'), X('2025'), 3)
"grew by half" ? 0.48 0.53 = X('2025') / X('2018') - 1
"by a fifth" ? 0.19 0.22 = M('2025') / M('2018') - 1
! imports fell in 2023 and then stood still: within 2% of 2023 = M('2023') < 0.97 * M('2022') and all(abs(M(y) / M('2023') - 1) < 0.02 for y in ('2024', '2025'))
@133
US$187.6bn = B('2025') - B('2024')
US$1,045.0bn = X('2022') - X('2019')
US$155bn = X('2022', US) - X('2025', US)
13.6% = pc(X('26') - X('26', None, EM), X('25') - X('25', None, EM))
@137
100 ~ D /first half 2023 = 100/
126.9 ~ D /126\.9/
102.0 ~ D /102\.0/
124.4 ~ D /124\.4/
120.6 ~ D /120\.6/
117.4 ~ D /117\.4/
102.7 ~ D /102\.7/
17% = 117.4 - 100
@139
9.4% ~ D /\+9\.4%/
7.9% ~ D /\+7\.9%/
37.8% ~ D /37\.8%/
22 points ~ D /about 22 points/
16 ~ D /about 16/
36.3% ~ A /September \| 36\.3/
29.6% ~ A /September \| 36\.3 \| 31\.0 \| 133\.5 \| 29\.6/
112.1% ~ GAPS /112\.1%/
3.1% ~ GAPS /3\.1%/
"more than doubled" ? 2.0001 2.2 = 2.121 / 1.031
123% ~ GAPS /about 123%/
83.2% = yoy(X, None, 'ev')
18% = -pc(1 + yoy(X, None, 'ev') / 100, 2.23)
1.5 points = 9.4 - 7.9
! less than the yuan's rise on a year earlier in any month of 2026 by GACC's two currencies = 1.5 < min([(1 + float(x.split('|')[2]) / 100) / (1 + float(x.split('|')[5]) / 100) * 100 - 100 for x in evidence('A').split('\n') if re.match(r'\| (January|February|March|April|May|June|July|August|September|October) \|', x) and x.count('|') == 9 and x.split('|')[2].strip() != 'due'] + [(1.302 / 1.234 - 1) * 100])
@141
4.5% = cur()
18.1% ~ GAPS /exports 28\.87tn \(\+18\.1%\)/
23.4% = yoy(X)
7.2009 = cny(2025)
6.7956 = cny(2026)
6.0% = (cny(2025) / cny(2026) - 1) * 100
4.7% = (cny(2025, 1) / cny(2026, 1) - 1) * 100
6.7% = (cny(2025, 4) / cny(2026, 4) - 1) * 100
6.6% = (cny(2025, 11) / cny(2026, 11) - 1) * 100
1.0451 = (1 + yoy(X) / 100) / 1.181
1.8% ~ A /January \| 9\.9 \| 26\.9 \| 119\.9 \| 8\.0 \| 24\.6 \| 1\.8/
5% ~ A /about 5% a month from May/
5.5% = (1.302 / 1.234 - 1) * 100
39.6% ~ A /February \| 39\.6/
2.5% ~ A /March \| 2\.5/
36.3% ~ A /September \| 36\.3/
30.2% = yoy(X, None, None, '26n')
@143
23.4% = yoy(X)
1.0451 = (1 + yoy(X) / 100) / 1.181
1.181 = 1.181
1.234 = 1 + yoy(X) / 100
9.4% ~ D /\+9\.4%/
@145
US$49.7bn ~ A /March \| 2\.5 \| 27\.8 \| 49\.7/
27.8% ~ A /March \| 2\.5 \| 27\.8 \| 49\.7/
2.5% ~ A /March \| 2\.5 \| 27\.8 \| 49\.7/
US$125.5bn ~ A /June \| 26\.8 \| 36\.0 \| 125\.5/
US$133.5bn ~ A /September \| 36\.3 \| 31\.0 \| 133\.5/
US$105.3bn ~ A /October \| 35\.2 \| 41\.6 \| 105\.3/
US$117.5bn = B('26n')
41.6% ~ A /October \| 35\.2 \| 41\.6/
41.8% = yoy(M, None, None, '26n')
30.2% = yoy(X, None, None, '26n')
US$1,160.3bn = 1042.8 + 117.5
US$1,160.1bn = B('26')
US$20.0bn = B('2025') - B('26')
US$111.9bn = B('25d')
! November faster than the ten months before it on both sides = yoy(X, None, None, '26n') > yoy(X, None, None, '26o') and yoy(M, None, None, '26n') > yoy(M, None, None, '26o')
@149
9.4% ~ D /\+9\.4%/
7.9% ~ D /\+7\.9%/
@153
19.2% = sh(X('2018', US), X('2018'))
10.5% = sh(X('26', US), X('26'))
12.8% = sh(X('2018', 'ASEAN'), X('2018'))
18.8% = sh(X('26', 'ASEAN'), X('26'))
35.5% = sh(X('2018', SIX), X('2018'))
48.1% = sh(X('2025', SIX), X('2025'))
! Hong Kong was not first before 2026 = all(top(y, 'E') != HK for y in YEARS)
@157
23% = 23
US$478.4bn = X('2018', US)
US$420.0bn = X('2025', US)
"more than doubled" ? 2.0001 2.3 = X('2025', 'ASEAN') / X('2018', 'ASEAN')
US$319.1bn = X('2018', 'ASEAN')
US$665.1bn = X('2025', 'ASEAN')
US$75.2bn = X('2018', 'Russia & Central Asia')
US$192.9bn = X('2025', 'Russia & Central Asia')
14.5% = yoy(X, US)
23.4% = yoy(X)
11.3% = sh(X('25', US), X('25'))
10.5% = sh(X('26', US), X('26'))
40.3% = yoy(X, US, None, '26n')
30.2% = yoy(X, None, None, '26n')
! largest loss and gain of share by region, 2018 to 2025 = (rank_share('2018', '2025')[-1], rank_share('2018', '2025')[0]) == (US, 'ASEAN')
@178
23% = D['K']['margin'] * 100
@180
6.3% = sh(X('2025', 'Middle East'), X('2025'))
4.8% = sh(X('26', 'Middle East'), X('26'))
5% = sh(X('26', 'Russia & Central Asia'), X('26'))
! Russia and Central Asia's share jumped in 2023 and has held near 5% = all(4.9 < sh(X(p, 'Russia & Central Asia'), X(p)) < 5.6 for p in ('2023', '2024', '2025', '26')) and sh(X('2022', 'Russia & Central Asia'), X('2022')) < 4
! the American share peaks in 2018, Hong Kong and Macau's is lowest in 2023 and rises in 2025 and 2026 = max(YEARS, key=lambda y: X(y, US) / X(y)) == '2018' and min(YEARS, key=lambda y: X(y, HKM) / X(y)) == '2023' and X('2024', HKM) / X('2024') < X('2025', HKM) / X('2025') < X('26', HKM) / X('26')
@184
1.2 points = adjsh('2018', US) - sh(X('2018', US), X('2018'))
0.3 point = adjsh('2025', US) - sh(X('2025', US), X('2025'))
0.9 point = (adjsh('2018', US) - adjsh('26', US)) - (sh(X('2018', US), X('2018')) - sh(X('26', US), X('26')))
20.4% = adjsh('2018', US)
11.4% = adjsh('2025', US)
10.8% = adjsh('26', US)
19.2% = sh(X('2018', US), X('2018'))
11.1% = sh(X('2025', US), X('2025'))
10.5% = sh(X('26', US), X('26'))
11.6% = adjsh('25', US)
10.8% = adjsh('26', US)
18.4% = adjsh('2025', 'ASEAN')
19.6% = adjsh('26', 'ASEAN')
15.3% = adjsh('2025', 'EU-27')
14.6% = adjsh('26', 'EU-27')
0% #
25% #
0.4 point = max_spread()
11.4% = adjsh('2025', US, 0.25)
11.5% = adjsh('2025', US, 0.0)
! and by 0.3 in 2026 = round(adjsh('26', US) - sh(X('26', US), X('26')), 1) == 0.3
@188
662.6 = hhi('2018', 'E')
372.3 = hhi('2025', 'E')
399.3 = hhi('26', 'E')
374.3 = hhi('25', 'E')
58.4% = topn('2018', 10)
48.2% = topn('2025', 10)
51.0% = topn('26', 10)
49.7% = yoy(X, HK)
46.3% = yoy(X, KR)
4.6% = -yoy(X, 'Middle East')
47.9% = sh(X('25', SIX), X('25'))
47.2% = sh(X('26', SIX), X('26'))
! concentration is lowest in 2025 among the full years = min(YEARS, key=lambda y: hhi(y, 'E')) == '2025'
@192
42.7% = -pc(census('China', 2025), F18['China'])
12.2% = -pc(X('2025', US), X('2018', US))
US$538.5bn = F18['China']
US$308.7bn = census('China', 2025)
US$247.8bn = census('China', 2026, 10)
7.2% = -pc(census('China', 2026, 10), census('China', 2025, 10))
49.6% = -cm(1)
21.9% = -cm(4)
36.4% = cm(10)
40.8% = -pc(D['B']['M', '2026Q1', 'China'], D['B']['M', '2025Q1', 'China'])
14.1% = pc(D['B']['M', '2026Q3', 'China'], D['B']['M', '2025Q3', 'China'])
22% ~ C /about 22% \(2017\)/
8% ~ C /about 8% \(2026\)/
20% ~ C /about 20% to about 10%/
10% ~ C /about 20% to about 10%/
5,300 ~ C /5,300 products/
! positive from May to October = all(cm(k) > 0 for k in range(5, 11)) and all(cm(k) < 0 for k in range(1, 5))
! on FRED's IMPCH January 2025 lay above January 2024 and April 2025 below April 2024 (US$ million) = D['C']['2025-01', 'China'] > 1.1 * 35770.8 and D['C']['2025-04', 'China'] < 0.9 * 31618.3
@194
US$60.1bn = F18['China'] - X('2018', US)
US$111.3bn = round(X('2025', US), 1) - round(census('China', 2025), 1)
−US$60.1bn = X('2018', US) - F18['China']
+US$111.3bn = round(X('2025', US), 1) - round(census('China', 2025), 1)
+US$146.8bn = X('26o', US) - census('China', 2026, 10)
+US$85.2bn = X('25o', US) - census('China', 2025, 10)
14% ~ C /about \+14% in 2010/
3.5% ~ C /−3\.5% from 2020/
4% ~ C /about 4% below/
26% ~ C /about 26% below/
@196
39% ~ C /about 39%/
34% ~ C /about 34%/
36.5% ~ C /about 36\.5%/
US$19 ~ C /US\$19–26bn/
26bn ~ C /US\$19–26bn/
@198
US$119.4bn = X('2018', US, 'elec')
US$96.3bn = X('2025', US, 'elec')
US$114.4bn = X('2018', US, 'mach')
US$81.9bn = X('2025', US, 'mach')
US$74.2bn = X('2018', US, 'furn')
US$65.3bn = X('2025', US, 'furn')
US$69.6bn = X('2018', US, 'text')
US$61.5bn = X('2025', US, 'text')
US$18.1bn = M('2024', US, 'elec')
US$34.6bn = M('2025', US, 'elec')
US$30.8bn = M('25', US, 'elec')
US$50.3bn = M('26', US, 'elec')
US$37.1bn = M('2022', US, 'agri')
US$15.3bn = M('2025', US, 'agri')
US$14.7bn = M('25', US, 'agri')
US$13.5bn = M('26', US, 'agri')
US$323.3bn = B('2018', US)
US$280.3bn = B('2025', US)
16.5% = yoy(B, US)
US$299.5bn = B('26', US)
! electronics and machinery weigh less in exports to the United States than in 2018 = all(sh(X(p, US, EM), X(p, US)) < sh(X('2018', US, EM), X('2018', US)) - 4 for p in ('2025', '26'))
@200
20% ~ C /fentanyl tariff 20% to 10%/
10% ~ C /fentanyl tariff 20% to 10%/
39% ~ C /about 39%/
10% ~ C /10% Section 122/
150 ~ C /150 days/
34% ~ C /about 34%/
12.5% ~ C /12\.5% Section 301/
36.5% ~ C /36\.5%/
31% ~ C /31%/
20% ~ C /China up to 20% net/
40% ~ C /up to 40%/
2.6% = cm(7)
6.9% = cm(8)
33.9% = cm(9)
36.4% = cm(10)
v2 #
! American imports from China rose on the year from May, and fastest from September, July and August being slow = cm(4) < 0 < cm(5) and min(cm(9), cm(10)) > max(cm(7), cm(8))
@204
US$448.1bn = X('26', HK)
US$442.0bn = X('26', US)
49.7% = yoy(X, HK)
US$47.4bn = X('26n', US)
US$44.6bn = X('26n', HK)
US$237.9bn = X('26', 'Vietnam')
46.3% = yoy(X, KR)
! Vietnam third in 2026 and sixth in 2015 = ranks('26')['Vietnam'] == 3 and ranks('2015')['Vietnam'] == 6
! Korea fourth; Malaysia, Thailand, Russia outside the ten of 2018, now 7th, 9th, 10th = ranks('26')[KR] == 4 and [ranks('26')[k] for k in ('Malaysia', 'Thailand', 'Russia')] == [7, 9, 10] and min(ranks('2018')[k] for k in ('Malaysia', 'Thailand', 'Russia')) > 10
@206
20 = sum(1 for ln, r in read_tables(ESSAY_LINES)[4]['rows'])
@231
"About a third" ? 0.32 0.36 = (rt('26') - rt('25')) / dX(HK)
44% = sh(gap('26') - gap('25'), dX(HK))
"about a fifth" ? 0.18 0.22 = (onward('26') - onward('25') + own('26') - own('25')) / dX(HK)
US$148.8bn = dX(HK)
US$133.8bn = dX(HK, EM)
79% = sh(rt('26') - rt('25') + gap('26') - gap('25'), dX(HK))
17.3% = pc(onward('26'), onward('25'))
US$104.7bn = onward('25')
US$122.9bn = onward('26')
23% = 23
@233
30.5% = yoy(X, 'Philippines')
25.7% = yoy(X, 'India')
24.1% = yoy(X, 'Brazil')
20.1% = yoy(X, 'Indonesia')
8.7% = yoy(X, 'Japan')
11.6% = yoy(X, 'Netherlands')
11.7% = yoy(X, 'Mexico')
14.5% = yoy(X, US)
20% ~ H /from 20% to 50%/
50% ~ H /from 20% to 50%/
45.3% ~ H /−45\.3%/
19.6% = -yoy(X, 'United Arab Emirates')
! the four slowest growing of the twenty largest of 2025, and the only fall = slowest20()
! the Emirates eighteenth in 2025 and outside the twenty in 2026 = ranks('2025')['United Arab Emirates'] == 18 and ranks('26')['United Arab Emirates'] > 20
@235
48.1% = sh(X('2025', SIX), X('2025'))
43.0% = sh(X('2025', [k for k in SIX if k != 'Russia & Central Asia']), X('2025'))
35.5% = sh(X('2018', SIX), X('2018'))
47.2% = sh(X('26', SIX), X('26'))
47.9% = sh(X('25', SIX), X('25'))
19.4% ~ GAPS /Belt and Road \+19\.4%/
20.8% ~ GAPS /\+20\.8%/
4.6% = -yoy(X, 'Middle East')
25.6% = yoy(X, [k for k in SIX if k != 'Middle East'])
41.6% = sh(X('25', [k for k in SIX if k != 'Middle East']), X('25'))
42.4% = sh(X('26', [k for k in SIX if k != 'Middle East']), X('26'))
22.8% = yoy(X, 'Africa')
24.9% = yoy(X, 'Russia & Central Asia')
! faster than all exports = yoy(X, [k for k in SIX if k != 'Middle East']) > yoy(X)
@237
"has almost halved" ? 0.44 0.50 = 1 - sh(X('26', US), X('26')) / sh(X('2018', US), X('2018'))
10-point #
US$442.0bn = X('26', US)
"about a tenth" ? 0.095 0.11 = X('26', US) / X('26')
"about a fifth" ? 0.18 0.22 = X('2018', US) / X('2018')
11.0% = sh(X('26n', US), X('26n'))
10.2% = sh(X('25n', US), X('25n'))
36.4% = cm(10)
@239
19.2% = sh(X('2018', US), X('2018'))
10.5% = sh(X('26', US), X('26'))
12.8% = sh(X('2018', 'ASEAN'), X('2018'))
18.8% = sh(X('26', 'ASEAN'), X('26'))
35.5% = sh(X('2018', SIX), X('2018'))
47.2% = sh(X('26', SIX), X('26'))
20.4% = adjsh('2018', US)
10.8% = adjsh('26', US)
−42.7% = pc(census('China', 2025), F18['China'])
−12.2% = pc(X('2025', US), X('2018', US))
US$146.8bn = X('26o', US) - census('China', 2026, 10)
7.2% = -pc(census('China', 2026, 10), census('China', 2025, 10))
! exports to the United States in eleven months exceed all of 2025 = X('26', US) > X('2025', US)
@243
US$83.9bn = X('2018', 'Vietnam')
US$198.1bn = X('2025', 'Vietnam')
US$44.0bn = X('2018', 'Mexico')
US$89.1bn = X('2025', 'Mexico')
US$335.4bn = census('Vietnam', 2025) - F18['Vietnam'] + census('Mexico', 2025) - F18['Mexico']
@247
US$215.2bn = bea('China', 2025) - bea('China', 2018)
US$352.3bn = bea5(2018) - bea5(2025)
US$131.8bn = bea('Taiwan', 2018) - bea('Taiwan', 2025)
US$417.3bn = -bea('China', 2018)
US$202.0bn = -bea('China', 2025)
US$189.9bn = -bea5(2018)
US$542.2bn = -bea5(2025)
US$14.6bn = -bea('Taiwan', 2018)
US$146.4bn = -bea('Taiwan', 2025)
US$130.7bn = -bea('China', 2026, 3)
US$160.6bn = -bea('China', 2025, 3)
US$538.8bn = -bea5(2026, 3)
US$398.5bn = -bea5(2025, 3)
US$170.7bn = -bea('Taiwan', 2026, 3)
US$94.2bn = -bea('Taiwan', 2025, 3)
@288
27.7% = sh(X('2018', 'Vietnam', 'elec'), X('2018', 'Vietnam'))
42.3% = sh(X('2025', 'Vietnam', 'elec'), X('2025', 'Vietnam'))
50.5% = sh(X('26', 'Vietnam', 'elec'), X('26', 'Vietnam'))
22.4% = sh(X('2018', 'Thailand', 'elec'), X('2018', 'Thailand'))
29.8% = sh(X('2025', 'Thailand', 'elec'), X('2025', 'Thailand'))
37.4% = sh(X('26', 'Thailand', 'elec'), X('26', 'Thailand'))
30.1% = sh(X('2018', 'India', 'elec'), X('2018', 'India'))
38.7% = sh(X('2025', 'India', 'elec'), X('2025', 'India'))
38.9% = sh(X('26', 'India', 'elec'), X('26', 'India'))
21.9% = sh(X('2018', 'Vietnam', 'text'), X('2018', 'Vietnam'))
8.3% = sh(X('26', 'Vietnam', 'text'), X('26', 'Vietnam'))
@290
US$144.7bn = census('Vietnam', 2025) - F18['Vietnam']
US$114.2bn = X('2025', 'Vietnam') - X('2018', 'Vietnam')
US$190.6bn = census('Mexico', 2025) - F18['Mexico']
US$45.1bn = X('2025', 'Mexico') - X('2018', 'Mexico')
52.6% = pc(census('Vietnam', 2026, 10), census('Vietnam', 2025, 10))
67.8% = pc(census('Thailand', 2026, 10), census('Thailand', 2025, 10))
52.4% = pc(census('Malaysia', 2026, 10), census('Malaysia', 2025, 10))
32.8% = yoy(X, 'Vietnam')
40.3% = yoy(X, 'Thailand')
43.7% = yoy(X, 'Malaysia')
US$241.5bn = census('Vietnam', 2026, 10)
US$247.8bn = census('China', 2026, 10)
US$36.7bn = D['C']['2026-10', 'Vietnam'] / 1e3
US$32.8bn = D['C']['2026-10', 'China'] / 1e3
US$30.5bn = census('Vietnam', 2025) - F18['Vietnam'] - (X('2025', 'Vietnam') - X('2018', 'Vietnam'))
US$145.5bn = census('Mexico', 2025) - F18['Mexico'] - (X('2025', 'Mexico') - X('2018', 'Mexico'))
! in dollars only Vietnam and Mexico sold more than they bought more = [k for k in FIVE if census(k, 2025) - F18[k] > X('2025', k) - X('2018', k)] == ['Vietnam', 'Mexico']
@294
0 #
100 #
71.2 = fk('2018', 'ASEAN')
77.3 = fk('2024', 'ASEAN')
75.3 = fk('2025', 'ASEAN')
70.4 = fk('26', 'ASEAN')
! Malaysia and Thailand rise to 2024 and fall after; Vietnam flat to 2024, then falls = all(fk('2018', k) < fk('2024', k) > fk('2025', k) > fk('26', k) for k in ('Malaysia', 'Thailand')) and abs(fk('2018', 'Vietnam') - fk('2024', 'Vietnam')) < 0.5 and fk('2024', 'Vietnam') > fk('2025', 'Vietnam') > fk('26', 'Vietnam')
@322
100 #
@324
81.7 = fk('2018', None)
79.0 = fk('2025', None)
75.5 = fk('26', None)
48.9% = sh(X('2018', US, EM), X('2018', US))
42.4% = sh(X('2025', US, EM), X('2025', US))
45.4% = sh(X('25', None, EM) - X('25', US, EM), X('25') - X('25', US))
50.1% = sh(X('26', None, EM) - X('26', US, EM), X('26') - X('26', US))
30.2% = sh(X('2025', US, ['furn', 'text']), X('2025', US))
30.1% = sh(X('2018', US, ['furn', 'text']), X('2018', US))
19.1% = sh(X('2025', None, ['furn', 'text']), X('2025'))
! the baskets of the EU, ASEAN, Japan and South Korea moved away = all(fk('26', k) < fk('25', k) for k in ('EU-27', 'ASEAN', 'Japan & South Korea'))
! these five and no other region moved closer on the same months, Latin America unmoved = {k for k in REGS14 if k not in (US, NES) and round(fk('26', k), 1) > round(fk('25', k), 1)} == {HKM, 'Middle East', 'Russia & Central Asia', 'Africa', 'South & other Asia'}
@328
51 = disp()['rose'][0]
57 = disp()['n']
46 = disp()['rose'][1]
57 = disp()['n']
US$92.8bn = -disp()['us']
US$251.3bn = disp()['asean']
US$35.4bn = disp()['mexico']
−0.67 = disp()['r_asean']
−0.62 = disp()['r_mexico']
2.7 = -disp()['asean'] / disp()['us']
! in most of the chapters exports to ASEAN and to Mexico rose = all(n > 0.75 * disp()['n'] for n in disp()['rose'])
@332
11% ~ C /about 11% \(2018/
25% ~ C /about 25% \(2020/
8-digit #
16.5% ~ C /16\.5% of Vietnam/
6.5% ~ C /6\.5% at province/
1.7% ~ C /1\.7% at firm/
9% ~ C /by about 9%/
US$104bn ~ C /US\$104bn below 2024/
@336
1.7% ~ C /1\.7% at firm/
6.5% ~ C /6\.5% at province/
11% ~ C /about 11% \(2018/
25% ~ C /about 25% \(2020/
1.7% = -pc(census('India', 2026, 10), census('India', 2025, 10))
25.7% = yoy(X, 'India')
! Vietnam's and Mexico's sales to the United States rose by more dollars than their purchases from China, those of Thailand, Malaysia and India by less = [k for k in FIVE if census(k, 2025) - F18[k] > X('2025', k) - X('2018', k)] == ['Vietnam', 'Mexico']
@338
14 ~ C /14 of 16/
16 ~ C /14 of 16/
35% ~ C /Vietnam 35% \(20%/
20% ~ C /Vietnam 35% \(20%/
25% ~ C /India 25% \(17%\)/
17% ~ C /India 25% \(17%\)/
20% ~ C /Singapore 20%/
18% ~ C /Bangladesh 18%/
15% ~ C /Taiwan 15%/
@340
31.9% = yoy(X, 'ASEAN')
67.5% = yoy(X, 'ASEAN', 'elec')
! among the fastest in electronics: none of the 14 regions is more than a point ahead = yoy(X, 'ASEAN', 'elec') > max(yoy(X, k, 'elec') for k in REGS14 if k != NES and X('25', k, 'elec') > 10) - 1
@342
US$215.2bn = bea('China', 2025) - bea('China', 2018)
US$352.3bn = bea5(2018) - bea5(2025)
US$131.8bn = bea('Taiwan', 2018) - bea('Taiwan', 2025)
US$2.7 = -disp()['asean'] / disp()['us']
1.7% ~ C /1\.7% at firm/
16.5% ~ C /16\.5% of Vietnam/
6.5% ~ C /6\.5% at province/
"about a quarter" ? 0.22 0.28 = float(re.search(r'about (\d+)% \(2020', evidence('C')).group(1)) / 100
@346
26.7% = sh(X('2018', None, 'elec'), X('2018'))
30.4% = sh(X('26', None, 'elec'), X('26'))
14.5% = sh(X('2018', None, 'text'), X('2018'))
8.9% = sh(X('26', None, 'text'), X('26'))
US$361.5bn = X('2018', None, 'text')
US$390.4bn = X('2025', None, 'text')
! fastest-growing major group, 2018 to 2025 = X('2025', None, ['veh', 'ev']) / X('2018', None, ['veh', 'ev']) > max(X('2025', None, k) / X('2018', None, k) for k in ('elec', 'mach', 'metal', 'text', 'furn', 'chem'))
! textiles and furniture sold more in 2025 than in 2018 = all(X('2025', None, k) > X('2018', None, k) for k in ('text', 'furn'))
@350
68.1% = sh(dX(None, EM), dX())
"most of the rest" ? 0.5 1.0 = dX(None, ['chem', 'veh', 'ev']) / (dX() - dX(None, EM))
39.6% = yoy(X, None, 'elec')
US$1,279.5bn = X('26', None, 'elec')
45.4% = sh(dX(None, 'elec'), dX())
US$799.5bn = dX()
29.3% = yoy(X, None, 'mach')
22.8% = sh(dX(None, 'mach'), dX())
21.0% = yoy(X, None, 'chem')
1.0% = yoy(X, None, 'furn')
5.2% = yoy(X, None, 'text')
6.5% = -yoy(X, None, 'uncl')
@371
US$117.7bn = X('2018', None, 'veh')
US$278.9bn = X('2025', None, 'veh')
2.4 times = X('2025', None, 'veh') / X('2018', None, 'veh')
US$0.3bn = X('2018', None, 'ev')
US$58.8bn = X('2025', None, 'ev')
52.9% = pc(X('2025', None, 'elec'), X('2018', None, 'elec'))
35.6% = pc(X('2025', None, 'mach'), X('2018', None, 'mach'))
60.8% = pc(X('2025', None, 'chem'), X('2018', None, 'chem'))
US$383.4bn = X('2025', None, 'chem')
46.5% ~ A /"new three" exports \+46\.5%/
! vehicles, electric cars included, rise every year from 2020 on = all(X(str(y), None, ['veh', 'ev']) > X(str(y - 1), None, ['veh', 'ev']) for y in range(2021, 2026)) and X('26', None, ['veh', 'ev']) > X('25', None, ['veh', 'ev'])
@375
US$376.6bn = X('2015', None, 'text')
US$361.5bn = X('2018', None, 'text')
US$438.7bn = X('2022', None, 'text')
US$390.4bn = X('2025', None, 'text')
"near US$400bn" ? 360 440 = sum(X(y, None, 'text') for y in YEARS) / 11
66% = pc(X('2025'), X('2015'))
US$250.0bn = X('2015', None, 'furn')
US$331.5bn = X('2025', None, 'furn')
5.2% = yoy(X, None, 'text')
1.0% = yoy(X, None, 'furn')
! both groups stood below 2022 and above 2018 in 2025 = all(X('2018', None, k) < X('2025', None, k) < X('2022', None, k) for k in ('text', 'furn'))
@379
US$0.3bn = X('2018', None, 'ev')
US$58.8bn = X('2025', None, 'ev')
83.2% = yoy(X, None, 'ev')
"more than doubled" ? 2.0001 3 = X('26', None, '870360') / X('25', None, '870360')
US$53.7bn = X('26', None, '870380')
+64.1% = yoy(X, None, '870380')
US$40.8bn = X('26', None, '870360')
+116.3% = yoy(X, None, '870360')
US$22.4bn = X('2025', None, '870360')
@402
US$0.4 million #
! diesel plug-in hybrids below US$0.4 million a year = max(X(y, None, '870370') for y in YEARS + ['26']) < 0.0004
@404
5.174 million ~ GAPS /5\.174 million/
123% ~ GAPS /about 123%/
83.2% = yoy(X, None, 'ev')
18% = -pc(1 + yoy(X, None, 'ev') / 100, 2.23)
"more than doubled" ? 2.0001 2.3 = X('26', 'EU-27', 'ev') / X('25', 'EU-27', 'ev')
US$26.5bn = X('26', 'EU-27', 'ev')
US$12.5bn = X('26', 'Latin America & Caribbean', 'ev')
US$10.0bn = X('26', 'UK & other Europe', 'ev')
US$0.2bn = X('26', US, 'ev')
@408
7.8% ~ D /7\.8% to 35\.3%/
35.3% ~ D /7\.8% to 35\.3%/
10% ~ D /10% tariff/
10% ~ D /10% tariff/
20.4% = phev('25', 'Belgium')
29.1% = phev('26', 'Belgium')
29.3% = phev('25', 'Germany')
34.4% = phev('26', 'Germany')
53.2% = phev('25', 'Spain')
54.7% = phev('26', 'Spain')
63.7% = phev('25', 'Italy')
73.8% = phev('26', 'Italy')
31.1% = phev('25', 'EU-27')
42.9% = phev('26', 'EU-27')
59.0% = phev('25', 'Middle East')
82.8% = phev('26', 'Middle East')
48.0% = phev('25', 'Africa')
62.9% = phev('26', 'Africa')
27.0% = phev('25', 'South & other Asia')
48.4% = phev('26', 'South & other Asia')
46,001 ~ SRC /46,001/
302,403 ~ SRC /302,403/
486,582 ~ SRC /486,582/
170,748 ~ SRC /170,748/
27% ~ SRC /27%/
! the plug-in share rose in the EU and more in the Middle East, Africa and South and other Asia = 0 < phev('26', 'EU-27') - phev('25', 'EU-27') < min(phev('26', k) - phev('25', k) for k in ('Middle East', 'Africa', 'South & other Asia'))
@410
"halves" ? 0.45 0.55 = (191780 / 200 * 30) / (170748 / 3)
2026/2614 #
200 ~ H /200 days/
191,780 ~ H /191,780/
170,889 ~ H /170,889/
126,320 ~ H /126,320/
29,000 ~ H /29,000 a month/
57,000 = round(170748 / 3, -3)
120,667 ~ GAPS /120,667/
272.1% ~ GAPS /272\.1%/
40% = (120667 / 86301 - 1) * 100
86,301 ~ GAPS /86,301/
US$1.9bn = X('26n', 'EU-27', '870360')
US$0.4bn = X('25n', 'EU-27', '870360')
20% ~ H /from 20% to 50%/
50% ~ H /from 20% to 50%/
63.3% = -yoy(X, 'Mexico', 'ev')
US$1.0bn = X('26', 'Mexico', 'ev')
10% ~ GAPS /35% on imported battery-electric cars, from 10%/
35% ~ GAPS /35% on imported battery-electric cars, from 10%/
"more than doubled" ? 2.0001 2.5 = X('26', 'Thailand', 'ev') / X('25', 'Thailand', 'ev')
US$3.7bn = X('26', 'Thailand', 'ev')
@412
123% ~ GAPS /about 123%/
83.2% = yoy(X, None, 'ev')
9.4% ~ GAPS /−9\.4%/
@416
US$0.5bn = X('2015', None, '98')
US$114.3bn = X('2025', None, '98')
98 #
3.0% = sh(X('2025', None, '98'), X('2025'))
US$104.6bn = X('25', None, '98')
US$94.8bn = X('26', None, '98')
US$14.9bn = X('25', US, '98')
US$12.8bn = X('26', US, '98')
US$3.5bn = X('25', 'France', '98')
US$1.2bn = X('26', 'France', '98')
US$25.4bn = X('25', 'EU-27', 'uncl')
US$15.2bn = X('26', 'EU-27', 'uncl')
−40% = yoy(X, 'EU-27', 'uncl')
US$3.0bn = X('25', 'Russia', '98')
US$9.3bn = X('26', 'Russia', '98')
38.5% = yoy(X, US, '98', '26n')
"more than half" ? 0.5001 0.8 = -yoy(X, 'EU-27', '98', '26n') / 100
€3 ~ D /€3 customs duty/
€150 ~ D /under €150/
4.6 billion ~ D /4\.6 billion/
91% ~ D /91% from China/
! larger than exports of ores or of energy = X('2025', None, '98') > max(X('2025', None, 'ores'), X('2025', None, 'energy'))
@418
US$114.3bn = X('2025', None, '98')
"up to three points" ? 2.9 3.1 = sh(X('2025', None, '98'), X('2025'))
@420
US$94.6bn = X('26', None, 'ev')
"more than doubled" ? 2.0001 3 = X('26', None, '870360') / X('25', None, '870360')
US$390.4bn = X('2025', None, 'text')
US$361.5bn = X('2018', None, 'text')
68.1% = sh(dX(None, EM), dX())
"about half" ? 0.45 0.55 = (191780 / 200 * 30) / (170748 / 3)
"half of the surge" ? 0.45 0.55 = (X('26', None, '870360') - X('25', None, '870360')) / dX(None, 'ev')
! less than in 2022 = X('2025', None, 'text') < X('2022', None, 'text') and X('2025', None, 'furn') < X('2022', None, 'furn')
@424
US$53.3bn = M('2018', None, 'veh') - M('2025', None, 'veh')
US$20.2bn = M('2018', None, ['furn', 'text']) - M('2025', None, ['furn', 'text'])
US$140.3bn = B('2025', None, 'chem') - B('2018', None, 'chem')
92% = sh(dM(None, ['energy', 'ores', 'agri', 'elec'], '2018', '2025'), M('2025') - M('2018'))
US$454.3bn = M('2025') - M('2018')
US$1,283.5bn = X('2025') - X('2018')
US$181bn = B('2018') * (X('2025') / X('2018') - 1)
US$829.2bn = B('2025') - B('2018')
51.6% = pc(X('2025'), X('2018'))
@428
US$113.2bn = M('2018', None, 'veh')
US$60.0bn = M('2025', None, 'veh')
US$79.9bn = M('2018', None, '87')
US$40.4bn = M('2025', None, '87')
US$30.5bn = M('2018', None, '88')
US$18.0bn = M('2025', None, '88')
20.8% = -yoy(M, None, 'veh')
US$43.7bn = M('26', None, 'veh')
US$247.3bn = M('2018', None, 'chem')
US$252.0bn = M('2025', None, 'chem')
US$292.2bn = M('2022', None, 'chem')
US$159.7bn = M('2018', None, 'ores')
US$307.9bn = M('2025', None, 'ores')
US$126.3bn = M('2018', None, 'agri')
US$199.1bn = M('2025', None, 'agri')
! manufactured imports outside electronics and machinery shrank = dM(None, [g for g in MANUF if g not in EM], '2018', '2025') < 0
! 2022 was the peak = max(YEARS, key=lambda y: M(y, None, 'chem')) == '2022'
@449
US$535.7bn = M('2022', None, 'energy')
US$442.9bn = M('2025', None, 'energy')
US$100.78 = brent(2022)
US$69.10 = brent(2025)
US$222.8bn = M('2022', None, 'agri')
US$113.2bn = M('2018', None, 'veh')
"almost halved" ? 0.44 0.50 = 1 - M('2025', None, 'veh') / M('2018', None, 'veh')
! energy imports peak in 2022; vehicle imports fall every year from 2021 = max(YEARS, key=lambda y: M(y, None, 'energy')) == '2022' and all(M(str(y), None, ['veh', 'ev']) < M(str(y - 1), None, ['veh', 'ev']) for y in range(2022, 2026))
! agri-food peaked in 2022 = max(YEARS, key=lambda y: M(y, None, 'agri')) == '2022'
@455
US$829.2bn = B('2025') - B('2018')
US$1,122bn = dB(None, MANUF, '2018', '2025')
US$293bn = -dB(None, COMMOD + ['gold'], '2018', '2025')
US$273.8bn = dB(None, ['veh', 'ev'], '2018', '2025')
US$214.5bn = dB(None, 'veh', '2018', '2025')
US$59.2bn = dB(None, 'ev', '2018', '2025')
US$54.1bn = -dM(None, ['veh', 'ev'], '2018', '2025')
US$12.5bn = -dM(None, '88', '2018', '2025')
US$140.3bn = dB(None, 'chem', '2018', '2025')
US$87.7bn = dB(None, 'furn', '2018', '2025')
US$14.2bn = -dM(None, 'furn', '2018', '2025')
US$139.8bn = -dB(None, 'ores', '2018', '2025')
US$90.1bn = -dB(None, 'energy', '2018', '2025')
US$48.4bn = -dB(None, 'agri', '2018', '2025')
US$14.7bn = -dB(None, 'gold', '2018', '2025')
@476
US$131.3bn = B('2025', None, 'chem')
US$276.8bn = B('2025', None, ['veh', 'ev'])
! chemicals cross zero in 2020 = B('2019', None, 'chem') < 0 < B('2020', None, 'chem')
@480
"almost halved" ? 0.44 0.50 = 1 - M('2025', None, 'veh') / M('2018', None, 'veh')
"more than doubled" ? 2.0001 3 = X('2025', None, 'veh') / X('2018', None, 'veh')
US$8.9bn = -B('2018', None, 'chem')
US$131.3bn = B('2025', None, 'chem')
US$145.0bn = dX(None, 'chem', '2018', '2025')
US$4.7bn = dM(None, 'chem', '2018', '2025')
US$120.0bn = B('25', None, 'chem')
US$178.8bn = B('26', None, 'chem')
US$49.8bn = M('2018', 'EU-27', 'veh')
US$28.5bn = M('2025', 'EU-27', 'veh')
US$25.9bn = M('25', 'EU-27', 'veh')
US$20.9bn = M('26', 'EU-27', 'veh')
US$15.0bn = M('2018', US, 'veh') - M('2025', US, 'veh')
US$10.4bn = M('2018', 'Japan & South Korea', 'veh') - M('2025', 'Japan & South Korea', 'veh')
US$129.5bn = -B('2018', 'Japan & South Korea')
US$50.5bn = -B('2025', 'Japan & South Korea')
US$144.2bn = -B('26', 'Japan & South Korea')
! the EU bore the largest part = largest_veh_loss() == 'EU-27'
@482
US$635.4bn = M('2018', None, COMMOD)
US$949.9bn = M('2025', None, COMMOD)
47% = -pc(M('2025', None, 'veh'), M('2018', None, 'veh'))
! imports fell or stalled (chemicals +2%) where exports rose = all(M('2025', None, g) < 1.03 * M('2018', None, g) and X('2025', None, g) > X('2018', None, g) for g in ('veh', 'chem', 'furn', 'text'))
@484
US$500.9bn = M('2018', None, OTHERM)
US$426.6bn = M('2025', None, OTHERM)
US$397.3bn = M('26', None, OTHERM)
US$387.6bn = M('25', None, OTHERM)
US$635.4bn = M('2018', None, COMMOD)
US$949.9bn = M('2025', None, COMMOD)
US$859.6bn = M('25', None, COMMOD)
US$984.3bn = M('26', None, COMMOD)
! the other lines all rose, 2018 to 2025 = all(M('2025', None, g) > M('2018', None, g) for g in (COMMOD, 'elec', 'mach', 'metal', 'gold'))
@488
"a flat one" ? 0.98 1.03 = M('2025', None, 'chem') / M('2018', None, 'chem')
US$1,264.5bn = M('26', None, EM)
42.7% = yoy(M, None, 'mach')
"a third of chapter" ? 0.32 0.38 = (reimp('26', '84') - reimp('25', '84')) / dM(None, '84')
84 #
! smaller markets for cars and consumer goods = all(M('2025', None, k) < M('2018', None, k) for k in ('veh', 'ev', 'furn', 'text'))
@490
"a sixth lower" ? 0.15 0.18 = 1 - M('2025', None, ['furn', 'text']) / M('2018', None, ['furn', 'text'])
6.6% = yoy(M, None, ['furn', 'text'])
US$1,122bn = dB(None, MANUF, '2018', '2025')
US$829.2bn = B('2025') - B('2018')
US$293bn = -dB(None, COMMOD + ['gold'], '2018', '2025')
US$74.3bn = M('2018', None, OTHERM) - M('2025', None, OTHERM)
US$467.0bn = dX(None, ['veh', 'ev', 'chem', 'furn', 'text'], '2018', '2025')
US$536.5bn = dB(None, ['veh', 'ev', 'chem', 'furn', 'text'], '2018', '2025')
US$21.3bn = M('2018', 'EU-27', 'veh') - M('2025', 'EU-27', 'veh')
! then the United States, then Japan and South Korea = M('2018', 'EU-27', 'veh') - M('2025', 'EU-27', 'veh') > M('2018', US, 'veh') - M('2025', US, 'veh') > M('2018', 'Japan & South Korea', 'veh') - M('2025', 'Japan & South Korea', 'veh')
@494
76.1% = sh(dM(None, ['elec', 'gold', 'mach']), dM())
19.7% = pc(xg('26'), xg('25'))
30.2% = yoy(M)
US$3,052.4bn = M('26')
23.4% = yoy(X)
41.8% = yoy(M, None, None, '26n')
30.2% = yoy(X, None, None, '26n')
@498
US$275.9bn = dM(None, 'elec')
US$135.6bn = dM(None, 'gold')
US$126.7bn = dM(None, 'mach')
US$169.3bn = dM() - dM(None, ['elec', 'gold', 'mach'])
US$65.3bn = dM(None, 'ores')
US$34.9bn = dM(None, 'metal')
US$45.9bn = dM(None, 'energy')
"more than half" ? 0.5001 0.6 = (M('26n', None, 'energy') - M('25n', None, 'energy')) / dM(None, 'energy')
US$11.5bn = -dM(None, 'veh')
19.4% = sh(dM(KR), dM())
13.2% = sh(reimp('26') - reimp('25'), dM())
6.8% = sh(min(dM(k) for k in ('Switzerland', TW, 'Vietnam', 'Australia')), dM())
9.0% = sh(max(dM(k) for k in ('Switzerland', TW, 'Vietnam', 'Australia')), dM())
@533
US$3,378 = gold_price('25')
US$4,409 = gold_price('26')
+30.5% = pc(gold_price('26'), gold_price('25'))
32,150.7 #
@535
22.8% = pc(mxgr('26'), mxgr('25'))
US$2,138.8bn = mxgr('25')
US$2,626.3bn = mxgr('26')
21.7% = pc(xgr('26'), xgr('25'))
85 #
US$275.9bn = dM(None, '85')
84 #
US$123.6bn = dM(None, '84')
0.9% = yoy(M, None, 'furn')
7.5% = yoy(M, None, 'agri')
15.0% = yoy(M, None, 'text')
! plastics, organic chemicals, aircraft and vehicles fell = all(M('26', None, c) < M('25', None, c) for c in ('39', '29', '88', '87'))
! imports slightly faster than exports on the same basis = 0 < pc(mxgr('26'), mxgr('25')) - pc(xgr('26'), xgr('25')) < 2
@539
US$94.6bn = M('25', None, 'gold')
US$230.2bn = M('26', None, 'gold')
86% = pc(M('26', None, 'gold') / gold_price('26'), M('25', None, 'gold') / gold_price('25'))
30.5% = pc(gold_price('26'), gold_price('25'))
US$3,378 = gold_price('25')
US$4,409 = gold_price('26')
871 = tonnes('25')
1,624 = tonnes('26')
US$28.9bn = M('25', None, 'gold') * (gold_price('26') / gold_price('25') - 1)
US$135.6bn = dM(None, 'gold')
4.0% = sh(M('25', None, 'gold'), M('25'))
7.5% = sh(M('26', None, 'gold'), M('26'))
US$87.6bn = M('26', 'Switzerland', 'gold')
US$25.2bn = M('25', 'Switzerland', 'gold')
US$51.5bn = M('26', HK, 'gold')
US$23.2bn = M('25', HK, 'gold')
US$38.2bn = M('26', 'Australia', 'gold')
US$8.2bn = M('25', 'Australia', 'gold')
US$0.7bn = reimp('25', 'gold')
US$9.7bn = reimp('26', 'gold')
@541
US$209bn = M('26o', None, 'gold')
8% = sh(M('26o', None, 'gold'), M('26o'))
20 tonnes ~ GAPS /bought 20 tonnes/
25th ~ GAPS /25th/
2,455 ~ GAPS /2,455 tonnes/
7.7% ~ GAPS /7\.7% of foreign-exchange/
149 ~ GAPS /149 tonnes in January–November/
"a fifth of the extra tonnage" ? 0.18 0.22 = 149 / (tonnes('26') - tonnes('25'))
@543
US$146bn ~ B /US\$146bn in 2026 to mid-year/
US$24.3bn = 146 / 6
US$15.8bn = (M('26o', None, 'gold') - 146) / 4
149 ~ GAPS /Net imports 149 tonnes in October, the most since June/
US$21.0bn = M('26n', None, 'gold')
US$3,734 = D['G']['2026-11']
US$4,936 = D['G']['2026-01']
175 = M('26n', None, 'gold') * 1e9 / (D['G']['2026-11'] * OZ)
61 = M('25n', None, 'gold') * 1e9 / (D['G']['2025-11'] * OZ)
71% ~ GAPS /\+71% on the year/
! November's price is the lowest of the eleven months = min(range(1, 12), key=lambda k: D['G']['2026-%02d' % k]) == 11
@547
19.7% = pc(xg('26'), xg('25'))
"more than twice" ? 2.0001 2.5 = pc(xg('26'), xg('25')) / yoy(B)
8.6% = yoy(B)
US$1,365.6bn = xg('26')
US$1,256.3bn = xg('2025')
US$61.5bn = -B('2018', None, 'gold')
US$76.2bn = -B('2025', None, 'gold')
US$205.5bn = -B('26', None, 'gold')
! no other single product moved the balance by as much in 2026 = top_moves_balance() == 'gold'
@565
23% = D['K']['margin'] * 100
@567
US$43bn = min(-B(y, None, 'gold') for y in YEARS if y != '2020')
US$89bn = max(-B(y, None, 'gold') for y in YEARS if y != '2020')
US$11.4bn = M('2020', None, 'gold')
US$205.5bn = -B('26', None, 'gold')
@571
US$146bn ~ B /US\$146bn/
US$100bn ~ B /nearly US\$100bn/
US$225.0bn = xg('26') - xg('25')
US$1 trillion ~ E /US\$1tn in September/
US$1.5 trillion ~ E /US\$1\.5tn excluding gold/
US$1.3 trillion ~ E /US\$1\.3tn as recorded/
@573
"more than three-quarters" ? 0.7501 0.8 = M('26', ['Switzerland', HK, 'Australia'], 'gold') / M('26', None, 'gold')
4.0% = sh(M('2022', HK, 'gold'), M('2022', None, 'gold'))
26.0% = sh(M('2025', HK, 'gold'), M('2025', None, 'gold'))
22.3% = sh(M('26', HK, 'gold'), M('26', None, 'gold'))
US$3.1bn = M('2022', HK, 'gold')
US$51.5bn = M('26', HK, 'gold')
US$87.6bn = M('26', 'Switzerland', 'gold')
US$4.5bn = min(M(y, 'Switzerland', 'gold') for y in YEARS)
US$39.8bn = max(M(y, 'Switzerland', 'gold') for y in YEARS)
@577
US$1.28 trillion = (B('26') + B('25d') * B('26') / B('25')) / 1000
US$111.9bn = B('25d')
8.6% = yoy(B)
US$1.28 trillion = (B('26') + B('25d') * B('26') / B('25')) / 1000
US$20.0bn = B('2025') - B('26')
US$1.2 trillion ~ B /above US\$1\.2tn/
@579
US$1,365.6bn = xg('26')
19.7% = pc(xg('26'), xg('25'))
US$15bn #
US$25bn #
"a fifth" ? 0.12 0.30 = M('26n', None, 'gold') / B('26n')
US$21.0bn = M('26n', None, 'gold')
! monthly gold imports of 2026 lie between 15 and 25 = all(15 <= v <= 25 for v in (146 / 6, (M('26o', None, 'gold') - 146) / 4, M('26n', None, 'gold')))
@581
+30.2% = yoy(M)
76.1% = sh(dM(None, ['elec', 'gold', 'mach']), dM())
22.8% = pc(mxgr('26'), mxgr('25'))
21.7% = pc(xgr('26'), xgr('25'))
8.6% = yoy(B)
19.7% = pc(xg('26'), xg('25'))
86% = pc(M('26', None, 'gold') / gold_price('26'), M('25', None, 'gold') / gold_price('25'))
30.5% = pc(gold_price('26'), gold_price('25'))
@585
"three dollars" ? 0.72 0.78 = dM(None, 'elec') / dX(None, 'elec')
US$362.7bn = dX(None, 'elec')
US$275.9bn = dM(None, 'elec')
US$86.7bn = dB(None, 'elec')
"less than a quarter" ? 0.2 0.2499 = dB(None, 'elec') / dX(None, 'elec')
$1 trillion #
@589
68.1% = sh(dX(None, EM), dX())
56.9% = sh(dM(None, EM), dM())
US$142.2bn = dB(None, EM)
"a quarter of their export gain" ? 0.23 0.28 = dB(None, EM) / dX(None, EM)
US$91.9bn = dB()
39.6% = yoy(X, None, 'elec')
US$916.8bn = X('25', None, 'elec')
US$1,279.5bn = X('26', None, 'elec')
48.9% = yoy(M, None, 'elec')
US$564.7bn = M('25', None, 'elec')
US$840.7bn = M('26', None, 'elec')
US$352.1bn = B('25', None, 'elec')
US$438.8bn = B('26', None, 'elec')
112.1% ~ GAPS /112\.1%/
3.1% ~ GAPS /3\.1%/
@611
89% = sh(dM(KR, 'elec'), dM(KR))
US$123.0bn = M('25', KR, EM)
US$258.1bn = M('26', KR, EM)
US$61.4bn = -B('25', KR, EM)
US$147.1bn = -B('26', KR, EM)
US$305.8bn = M('26', KR)
US$187.1bn = M('2025', KR)
US$270.6bn = M('26', TW)
US$37.6bn = -B('25', KR)
US$114.6bn = -B('26', KR)
"doubled in November" ? 1.95 2.1 = M('26n', KR) / M('25n', KR)
US$35.1bn = M('26n', KR)
+103.3% ~ GAPS /\+103\.3%/
13 ~ E /\+13–18%/
18% ~ E /\+13–18%/
3 ~ GAPS /DRAM \+3–8%/
8% ~ GAPS /DRAM \+3–8%/
3 ~ GAPS /NAND flash −3–8%/
8% ~ GAPS /NAND flash −3–8%/
v1 #
@613
US$5.4bn = -B('2018', 'ASEAN', EM)
US$142.4bn = B('2025', 'ASEAN', EM)
US$209.7bn = B('26', 'ASEAN', EM)
US$64.8bn = -B('2023', 'Japan & South Korea', EM)
US$191.8bn = -B('26', 'Japan & South Korea', EM)
! the largest regional change in the chart = largest_em_change()
! surpluses with Hong Kong, the United States, the EU and ASEAN = all(B('26', k, EM) > 0 for k in (HKM, US, 'EU-27', 'ASEAN')) and all(B('26', k, EM) < 0 for k in (TW, 'Japan', KR))
@617
US$30.8bn = M('25', US, 'elec')
US$50.3bn = M('26', US, 'elec')
US$193.0bn = X('26', US, EM)
US$233.7bn = X('2018', US, EM)
US$182.4bn = B('2018', US, EM)
US$114.2bn = B('2025', US, EM)
US$142.2bn = dB(None, EM)
! the largest narrowing among partners = em_narrowing() == US
@621
49.7% = yoy(X, HK)
US$448.1bn = X('26', HK)
"almost four-fifths" ? 0.75 0.80 = (rt('26') - rt('25') + gap('26') - gap('25')) / dX(HK)
34.5% = sh(rt('26') - rt('25'), dX(HK))
44.2% = sh(gap('26') - gap('25'), dX(HK))
85 #
US$160.6bn = X('25', HK, '85')
US$250.6bn = X('26', HK, '85')
84 #
US$37.9bn = X('25', HK, '84')
US$81.0bn = X('26', HK, '84')
US$20.8bn = X('25', HK, 'gold')
US$24.4bn = X('26', HK, 'gold')
47.0% ~ GAPS /\+47\.0%/
45.3% ~ GAPS /\+45\.3%/
157.3% ~ GAPS /\+157\.3%/
49.9% ~ GAPS /\+49\.9%/
US$239bn ~ G /US\$239bn/
US$124bn ~ G /US\$124bn/
52% ~ G /52%/
40% ~ G /40%/
@623
23% = 23
US$56.5bn = gap('25')
US$122.2bn = gap('26')
44.2% = sh(gap('26') - gap('25'), dX(HK))
57.8% = pc(rt('26'), rt('25'))
US$88.8bn = rt('25')
US$140.2bn = rt('26')
34.5% = sh(rt('26') - rt('25'), dX(HK))
17.3% = pc(onward('26'), onward('25'))
US$104.7bn = onward('25')
US$122.9bn = onward('26')
12.2% = sh(onward('26') - onward('25'), dX(HK))
27.5% = pc(own('26'), own('25'))
US$49.3bn = own('25')
US$62.8bn = own('26')
9.1% = sh(own('26') - own('25'), dX(HK))
@641
23% = D['K']['margin'] * 100
@643
US$262.4bn = rt('26') + gap('26')
58.6% = sh(rt('26') + gap('26'), X('26', HK))
! onward shipments the largest part in 2018 = onward('2018') > max(rt('2018'), own('2018'), gap('2018'))
@647
US$18.1bn = onward('26') - onward('25')
US$8.7bn = moved('26', 'ASEAN') - moved('25', 'ASEAN')
US$3.8bn = moved('26', TW) - moved('25', TW)
"two-thirds" ? 0.63 0.70 = (moved('26', 'ASEAN') - moved('25', 'ASEAN') + moved('26', TW) - moved('25', TW)) / (onward('26') - onward('25'))
US$2.2bn = moved('26', 'Middle East') - moved('25', 'Middle East')
US$10.9bn = moved('26', US)
US$28.7bn = moved('2018', US)
US$17.7bn = moved('26', 'EU-27')
US$114.8bn = onward('2025')
US$137.4bn = onward('2018')
! flat to the United States and almost so to the EU (within 4%) = abs(pc(moved('26', US), moved('25', US))) < 2 and abs(pc(moved('26', 'EU-27'), moved('25', 'EU-27'))) < 4
@649
"more than twice" ? 2.0001 3 = pc(rt('26'), rt('25')) / yoy(X)
22.5% = pc(X('26') - rt('26'), X('25') - rt('25'))
US$3,324.1bn = X('25') - rt('25')
US$4,072.3bn = X('26') - rt('26')
23.4% = yoy(X)
83.5% = pc(reimp('26'), reimp('25'))
US$112.0bn = reimp('25')
US$205.6bn = reimp('26')
85 #
US$81.0bn = reimp('25', '85')
US$115.4bn = reimp('26', '85')
84 #
US$18.8bn = reimp('25', '84')
US$62.6bn = reimp('26', '84')
76.3% = pc(reimp('26', EM), reimp('25', EM))
US$181.2bn = reimp('26', EM)
@651
"more than doubled" ? 2.0001 3 = gapxg('26') / gapxg('25')
US$35.8bn = gapxg('25')
US$97.9bn = gapxg('26')
@653
US$148.8bn = dX(HK)
US$31.7bn = onward('26') - onward('25') + own('26') - own('25')
42% = pc(reimp('26', '85'), reimp('25', '85'))
@655
68.1% = sh(dX(None, EM), dX())
56.9% = sh(dM(None, EM), dM())
"a quarter of the export gain" ? 0.23 0.28 = dB(None, EM) / dX(None, EM)
US$305.8bn = M('26', KR)
89% = sh(dM(KR, 'elec'), dM(KR))
34.5% = sh(rt('26') - rt('25'), dX(HK))
44.2% = sh(gap('26') - gap('25'), dX(HK))
17.3% = pc(onward('26'), onward('25'))
US$122.9bn = onward('26')
23% = 23
@659
36.1% = mes('25')
27.3% = mes('26')
38.8% = mes('26n')
@663
60 ~ F /60–70%/
70% ~ F /60–70%/
10.9 million ~ GAPS /10\.9 mb\/d/
1.8 million ~ GAPS /1\.8 mb\/d/
3.2 million ~ GAPS /3\.2 mb\/d/
US$96.3 = brent(2026, 11)
US$69.7 = brent(2025, 11)
+38.1% = pc(brent(2026, 11), brent(2025, 11))
US$117.3 = brentm(4)
US$123.9 = brentm(10)
US$83.8 = brentm(7)
US$95.7 = brentm(11)
@665
15.1% ~ F /−15\.1%/
399.9 million ~ F /399\.9 Mt/
8.1 million ~ F /8\.1 mb\/d/
32% ~ F /32% below/
9.88 million ~ F /9\.88 mb\/d/
12.24 million ~ GAPS /12\.24 mb\/d/
US$61.3bn = M('26n', None, 'energy')
65.5% = yoy(M, None, 'energy', '26n')
US$447.5bn = M('26', None, 'energy')
US$401.6bn = M('25', None, 'energy')
+11.4% = yoy(M, None, 'energy')
@669
42.3% = mes('2022')
36.1% = mes('25')
27.3% = mes('26')
US$145.2bn = M('25', 'Middle East', 'energy')
US$122.1bn = M('26', 'Middle East', 'energy')
−15.9% = yoy(M, 'Middle East', 'energy')
US$88.3bn = M('25', 'Russia & Central Asia', 'energy')
US$119.6bn = M('26', 'Russia & Central Asia', 'energy')
+35.4% = yoy(M, 'Russia & Central Asia', 'energy')
US$33.2bn = M('25', 'Latin America & Caribbean', 'energy')
US$49.4bn = M('26', 'Latin America & Caribbean', 'energy')
US$27.2bn = M('25', 'Canada & Oceania', 'energy')
US$40.7bn = M('26', 'Canada & Oceania', 'energy')
US$2.5bn = M('26', 'Middle East', 'energy') - M('26', 'Russia & Central Asia', 'energy')
! Russia and Central Asia first after ten months, the Middle East after eleven = M('26o', 'Russia & Central Asia', 'energy') > M('26o', 'Middle East', 'energy') and M('26', 'Middle East', 'energy') > M('26', 'Russia & Central Asia', 'energy')
@691
US$226.9bn = M('2022', 'Middle East', 'energy')
US$122.1bn = M('26', 'Middle East', 'energy')
US$119.6bn = M('26', 'Russia & Central Asia', 'energy')
US$57.8bn = M('2018', 'Russia & Central Asia', 'energy')
15 points = mes('2022') - mes('26')
@695
US$71.5bn = M('25', 'Russia', 'energy')
US$99.5bn = M('26', 'Russia', 'energy')
+39.2% = yoy(M, 'Russia', 'energy')
US$22.7bn = M('25', 'Brazil', 'energy')
US$37.5bn = M('26', 'Brazil', 'energy')
+65.5% = yoy(M, 'Brazil', 'energy')
US$20.1bn = M('25', 'Indonesia', 'energy')
US$33.9bn = M('26', 'Indonesia', 'energy')
+68.5% = yoy(M, 'Indonesia', 'energy')
46.9% = -yoy(M, 'Qatar', 'energy')
33.5% = -yoy(M, 'Iraq', 'energy')
32.0% = -yoy(M, 'Malaysia', 'energy')
23.9% = -yoy(M, 'Oman', 'energy')
20.7% = -yoy(M, 'Kuwait', 'energy')
14.9% = -yoy(M, 'United Arab Emirates', 'energy')
12.7% = yoy(M, 'Saudi Arabia', 'energy')
24.4% = sh(97.61, 399.9)
97.61 ~ F /97\.61 Mt/
399.9 million ~ F /399\.9/
! lost and gained most = energy_movers() == (['Malaysia', 'Iraq', 'Qatar'], ['Russia', 'Brazil', 'Indonesia'])
@697
US$23.8bn = M('26n', 'Middle East', 'energy')
US$61.3bn = M('26n', None, 'energy')
38.8% = mes('26n')
34.2% = mes('25n')
US$10.4bn = M('26n', 'Saudi Arabia', 'energy')
US$4.0bn = M('25n', 'Saudi Arabia', 'energy')
US$5.6bn = M('26n', 'Iraq', 'energy')
US$2.2bn = M('25n', 'Iraq', 'energy')
US$3.6bn = M('26n', 'United Arab Emirates', 'energy')
US$2.1bn = M('25n', 'United Arab Emirates', 'energy')
60% ~ GAPS /\+60%/
12.04 million ~ GAPS /12\.04 Mt/
91.7% = yoy(M, 'Russia', 'energy', '26n')
32.1% = -yoy(M, 'ASEAN', 'energy', '26n')
! Qatar and Oman supplied less than a year earlier = all(M('26n', k, 'energy') < M('25n', k, 'energy') for k in ('Qatar', 'Oman'))
! Canada and Australia more than doubled = all(M('26n', k, 'energy') > 2 * M('25n', k, 'energy') for k in ('Canada', 'Australia'))
@699
17.03 million ~ GAPS /17\.03 mb\/d/
6% #
17.98 million ~ GAPS /17\.98 mb\/d/
19.15 million ~ GAPS /19\.15 mb\/d/
35% ~ GAPS /At or above 35%/
30% ~ GAPS /below 30%/
36.0% = mes('25d')
! exports within 6% of their pre-war average = -pc(17.03, 17.98) <= 6
@701
1.3 million ~ F /1\.3 mb\/d/
"more than twice" ? 2.0001 2.6 = 1300 / 535
535,000 ~ F /535,000/
US$35.4bn = M('25', 'Malaysia', 'energy')
US$24.1bn = M('26', 'Malaysia', 'energy')
0.30 million ~ GAPS /0\.30 Mt/
93% ~ GAPS /−93%/
85% ~ GAPS /−85%/
0.39 million ~ GAPS /0\.39 Mt/
US$0.9bn = M('26', 'Iran')
@703
23.6% = yoy(M, None, 'ores')
US$341.7bn = M('26', None, 'ores')
US$115.2bn = M('26', 'Latin America & Caribbean', 'ores')
US$91.8bn = M('25', 'Latin America & Caribbean', 'ores')
US$92.2bn = M('26', 'Canada & Oceania', 'ores')
US$52.8bn = M('26', 'Africa', 'ores')
US$35.3bn = M('26', 'Russia & Central Asia', 'ores')
7.5% = yoy(M, None, 'agri')
US$195.1bn = M('26', None, 'agri')
US$68.8bn = M('26', 'Latin America & Caribbean', 'agri')
US$41.1bn = M('26', 'ASEAN', 'agri')
US$13.5bn = M('26', US, 'agri')
US$14.7bn = M('25', US, 'agri')
US$0.9bn = M('26', US, 'ores')
US$1.5bn = M('25', US, 'ores')
US$37.1bn = M('2022', US, 'agri')
@707
24.9% = yoy(X, 'Russia & Central Asia')
32.5% = yoy(X, 'Russia')
US$185.7bn = X('2023', 'Russia & Central Asia')
US$195.8bn = X('2024', 'Russia & Central Asia')
US$192.9bn = X('2025', 'Russia & Central Asia')
US$172.4bn = X('25', 'Russia & Central Asia')
US$215.3bn = X('26', 'Russia & Central Asia')
45% = -pc(X('2025', 'Russia', 'veh'), X('2023', 'Russia', 'veh'))
US$22.6bn = X('2023', 'Russia', 'veh')
US$12.4bn = X('2025', 'Russia', 'veh')
US$11.0bn = X('25', 'Russia', 'veh')
US$16.6bn = X('26', 'Russia', 'veh')
US$3.0bn = X('25', 'Russia', 'uncl')
US$9.3bn = X('26', 'Russia', 'uncl')
33.9% = yoy(M, 'Russia')
US$149.9bn = M('26', 'Russia')
! above any full year since 2015 = X('26', 'Russia & Central Asia') > max(X(y, 'Russia & Central Asia') for y in YEARS)
! in step with all exports: within two points = abs(yoy(X, 'Russia & Central Asia') - yoy(X)) < 2
@709
US$80.4bn = -B('2022', 'Middle East')
US$31.0bn = B('2025', 'Middle East')
US$44.9bn = B('26', 'Middle East')
4.6% = -yoy(X, 'Middle East')
US$214.2bn = X('25', 'Middle East')
US$204.3bn = X('26', 'Middle East')
19.6% = -yoy(X, 'United Arab Emirates')
5.1% = -yoy(X, 'Saudi Arabia')
62.4% = yoy(M, 'Middle East', None, '26n')
−US$5.1bn = B('26n', 'Middle East')
! in 2026 the swing came from imports = -dM('Middle East') > 2 * -dX('Middle East') > 0
@711
15.1% ~ F /−15\.1%/
37.1% = pc(brent(2026, 10), brent(2025, 10))
@713
39% = min(yoy(M, k, 'energy') for k in ('Russia', 'Brazil', 'Canada', 'Australia'))
30% = -pc(M('26n', 'Indonesia', 'energy'), M('25n', 'Indonesia', 'energy'))
32.0% = -yoy(M, 'Malaysia', 'energy')
! all four gained again in November = all(M('26n', k, 'energy') > M('25n', k, 'energy') for k in ('Russia', 'Brazil', 'Canada', 'Australia'))
@715
15.1% ~ F /−15\.1%/
36.1% = mes('25')
27.3% = mes('26')
+35.4% = yoy(M, 'Russia & Central Asia', 'energy')
+48.9% = yoy(M, 'Latin America & Caribbean', 'energy')
38.8% = mes('26n')
+24.9% = yoy(X, 'Russia & Central Asia')
US$44.9bn = B('26', 'Middle East')
@719
US$323.3bn = B('2018', US)
92% = sh(B('2018', US), B('2018'))
US$350.9bn = B('2018')
US$280.3bn = B('2025', US)
24% = sh(B('2025', US), B('2025'))
US$1,180.2bn = B('2025')
@723
"nearly tripled" ? 2.7 2.9999 = B('2025', 'EU-27') / B('2018', 'EU-27')
US$102.4bn = B('2018', 'EU-27')
US$291.4bn = B('2025', 'EU-27')
"more than fivefold" ? 5.0001 6 = B('2025', 'ASEAN') / B('2018', 'ASEAN')
US$50.5bn = B('2018', 'ASEAN')
US$275.0bn = B('2025', 'ASEAN')
US$5.6bn = B('2018', 'Africa')
US$101.2bn = B('2025', 'Africa')
US$244.6bn = B('25', 'ASEAN')
US$336.4bn = B('26', 'ASEAN')
+37.5% = yoy(B, 'ASEAN')
US$266.5bn = B('25', 'EU-27')
US$345.5bn = B('26', 'EU-27')
+29.7% = yoy(B, 'EU-27')
US$257.0bn = B('25', US)
US$299.5bn = B('26', US)
+16.5% = yoy(B, US)
US$162.5bn = -B('26', TW)
US$144.2bn = -B('26', 'Japan & South Korea')
US$78.2bn = -B('26', 'Canada & Oceania')
US$12.7bn = -B('26', 'UK & other Europe')
! without Switzerland's gold the UK and other Europe would be in surplus = B('26', 'UK & other Europe') + M('26', 'Switzerland', 'gold') > 0
@745
US$129.5bn = -B('2018', 'Japan & South Korea')
US$15.7bn = -B('2023', 'Japan & South Korea')
US$144.2bn = -B('26', 'Japan & South Korea')
! the American surplus peaks in 2022; the EU passes it in 2025 and ASEAN in 2026 = max(YEARS, key=lambda y: B(y, US)) == '2022' and B('2025', 'EU-27') > B('2025', US) > B('2024', 'EU-27') - 1e9 and B('2025', 'ASEAN') < B('2025', US) and B('26', 'ASEAN') > B('26', US)
! the American surplus peaks in 2022, is lower in 2025 and rises in 2026 = max(YEARS, key=lambda y: B(y, US)) == '2022' and B('2025', US) < B('2022', US) and B('26', US) > B('25', US)
@753
US$14.9bn = X('2025', 'Liberia', '89')
US$3.4bn = X('25', 'Marshall Islands', '89')
US$7.6bn = X('26', 'Marshall Islands', '89')
"about a seventh" ? 0.13 0.16 = X('2025', 'Liberia', '89') / B('2025', 'Africa')
@757
US$31.5bn = -B('25', 'Switzerland')
US$94.1bn = -B('26', 'Switzerland')
US$37.6bn = -B('25', KR)
US$114.6bn = -B('26', KR)
US$48.8bn = -B('25', 'Australia')
US$84.4bn = -B('26', 'Australia')
US$1.8bn = -B('2018', 'Thailand')
US$74.5bn = B('26', 'Thailand')
! the four largest surpluses and deficits of eleven months = big4()
! mostly on gold = dM('Australia', 'gold') / -dB('Australia') > 0.8
! the deficit with South Korea in electronics widened by more than the whole = (M('26', KR, 'elec') - X('26', KR, 'elec')) - (M('25', KR, 'elec') - X('25', KR, 'elec')) > -dB(KR)
@786
US$28.8bn = -B('2018', 'Germany')
US$25.4bn = B('2025', 'Germany')
US$47.0bn = B('26', 'Germany')
US$106.3bn = M('2018', 'Germany')
US$92.8bn = M('2025', 'Germany')
US$83.9bn = M('25', 'Germany')
US$83.8bn = M('26', 'Germany')
21.9% = yoy(X, 'Germany')
US$49.8bn = M('2018', 'EU-27', 'veh')
US$28.5bn = M('2025', 'EU-27', 'veh')
17.9% = yoy(X, 'EU-27')
4.9% = yoy(M, 'EU-27')
US$241.4bn = M('25', 'EU-27')
US$253.2bn = M('26', 'EU-27')
@790
2.0 #
2.0 #
"nearly tripled" ? 2.7 2.9999 = B('2025', 'EU-27') / B('2018', 'EU-27')
29.7% = yoy(B, 'EU-27')
17% = 117.4 - 100
2.0 #
US$410bn ~ B /US\$410bn/
US$1.1bn ~ B /US\$1\.1bn a day/
! from 2018 to 2025 the surplus rose with Europe and every emerging region and fell with the United States = all(B('2025', k) > B('2018', k) for k in ['EU-27', 'UK & other Europe'] + list(SIX)) and B('2025', US) < B('2018', US)
@792
US$207.9bn = dX('EU-27', None, '2018', '2025')
US$18.8bn = dM('EU-27', None, '2018', '2025')
US$21.3bn = M('2018', 'EU-27', 'veh') - M('2025', 'EU-27', 'veh')
! the EU surplus rose in six of the seven years 2019 to 2025 = sum(B(str(y), 'EU-27') > B(str(y - 1), 'EU-27') for y in range(2019, 2026)) == 6
@794
€3 ~ D /€3/
36.5% ~ C /36\.5%/
50% ~ H /50%/
35% ~ GAPS /35%/
+37.5% = yoy(B, 'ASEAN')
+29.7% = yoy(B, 'EU-27')
! Hong Kong and the Middle East apart, ASEAN and the EU grew fastest among the regions in surplus = [k for k in sorted((k for k in REGS14 if k not in (NES, HKM, 'Middle East') and B('25', k) > 0), key=lambda k: -yoy(B, k))][:2] == ['ASEAN', 'EU-27']
@798
US$345.5bn = B('26', 'EU-27')
+29.7% = yoy(B, 'EU-27')
US$336.4bn = B('26', 'ASEAN')
+37.5% = yoy(B, 'ASEAN')
US$393.9bn = B('26', HKM)
US$299.5bn = B('26', US)
+16.5% = yoy(B, US)
92% = sh(B('2018', US), B('2018'))
24% = sh(B('2025', US), B('2025'))
"a quarter" ? 0.22 0.28 = B('2025', US) / B('2025')
@811
US$1.2 trillion ~ B /above US\$1\.2tn/
US$1,160.1bn = B('26')
+8.6% = yoy(B)
US$1.28 trillion = (B('26') + B('25d') * B('26') / B('25')) / 1000
US$829.2bn = B('2025') - B('2018')
@812
+19.7% = pc(xg('26'), xg('25'))
US$1,365.6bn = xg('26')
+8.6% = yoy(B)
US$230.2bn = M('26', None, 'gold')
7.5% = sh(M('26', None, 'gold'), M('26'))
@813
+30.2% = yoy(M)
+23.4% = yoy(X)
76.1% = sh(dM(None, ['elec', 'gold', 'mach']), dM())
+22.8% = pc(mxgr('26'), mxgr('25'))
+21.7% = pc(xgr('26'), xgr('25'))
@814
US$362.7bn = dX(None, 'elec')
US$275.9bn = dM(None, 'elec')
US$86.7bn = dB(None, 'elec')
@815
19.2% = sh(X('2018', US), X('2018'))
10.5% = sh(X('26', US), X('26'))
14.5% = yoy(X, US)
−42.7% = pc(census('China', 2025), F18['China'])
US$146.8bn = X('26o', US) - census('China', 2026, 10)
@816
2.1 times = X('2025', 'ASEAN') / X('2018', 'ASEAN')
US$352.3bn = bea5(2018) - bea5(2025)
6.5% ~ C /6\.5% at province/
1.7% ~ C /1\.7% at firm/
16.5% ~ C /16\.5% of Vietnam/
@817
US$102.4bn = B('2018', 'EU-27')
US$291.4bn = B('2025', 'EU-27')
+29.7% = yoy(B, 'EU-27')
US$5.6bn = B('2018', 'Africa')
US$101.2bn = B('2025', 'Africa')
@818
US$94.6bn = X('26', None, 'ev')
+83.2% = yoy(X, None, 'ev')
US$361.5bn = X('2018', None, 'text')
US$438.7bn = X('2022', None, 'text')
US$390.4bn = X('2025', None, 'text')
14.5% = sh(X('2018', None, 'text'), X('2018'))
8.9% = sh(X('26', None, 'text'), X('26'))
@819
"almost halved" ? 0.44 0.50 = 1 - M('2025', None, 'veh') / M('2018', None, 'veh')
"down a sixth" ? 0.15 0.18 = 1 - M('2025', None, ['furn', 'text']) / M('2018', None, ['furn', 'text'])
+6.6% = yoy(M, None, ['furn', 'text'])
US$247.3bn = M('2018', None, 'chem')
US$252.0bn = M('2025', None, 'chem')
US$1,264.5bn = M('26', None, EM)
@820
−15.1% ~ F /−15\.1%/
36.1% = mes('25')
27.3% = mes('26')
22.0% = sh(M('25', 'Russia & Central Asia', 'energy'), M('25', None, 'energy'))
26.7% = sh(M('26', 'Russia & Central Asia', 'energy'), M('26', None, 'energy'))
38.8% = mes('26n')
@821
+24.9% = yoy(X, 'Russia & Central Asia')
+32.5% = yoy(X, 'Russia')
@822
35.5% = sh(X('2018', SIX), X('2018'))
48.1% = sh(X('2025', SIX), X('2025'))
47.2% = sh(X('26', SIX), X('26'))
47.9% = sh(X('25', SIX), X('25'))
+19.4% ~ GAPS /Belt and Road \+19\.4%/
+20.8% ~ GAPS /\+20\.8%/
@823
US$119.6bn = B('2025') - 1060.6
10.1% = 100 - sh(1060.6, B('2025'))
US$61.1bn = 937.5 - 876.4
6.5% = 100 - sh(876.4, 937.5)
US$9bn = 1344 - 1335
@824
+9.4% ~ D /\+9\.4%/
+7.9% ~ D /\+7\.9%/
+24.4% ~ D /124\.4/
+2.0% ~ D /102\.0/
+17.4% ~ D /117\.4/
@827
US$536.5bn = dB(None, ['veh', 'ev', 'chem', 'furn', 'text'], '2018', '2025')
US$829.2bn = B('2025') - B('2018')
US$467.0bn = dX(None, ['veh', 'ev', 'chem', 'furn', 'text'], '2018', '2025')
@831
US$448.1bn = X('26', HK)
US$442.0bn = X('26', US)
! in November the United States took more = X('26n', US) > X('26n', HK)
@832
US$140.2bn = rt('26')
US$205.6bn = reimp('26')
+83.5% = pc(reimp('26'), reimp('25'))
@833
US$122.2bn = gap('26')
US$97.9bn = gapxg('26')
@834
17.3% = pc(onward('26'), onward('25'))
"two-thirds" ? 0.63 0.70 = (moved('26', 'ASEAN') - moved('25', 'ASEAN') + moved('26', TW) - moved('25', TW)) / (onward('26') - onward('25'))
@835
US$305.8bn = M('26', KR)
"twice the year-earlier value" ? 1.95 2.1 = M('26n', KR) / M('25n', KR)
"tripled" ? 2.9 3.1 = B('26', KR) / B('25', KR)
US$114.6bn = -B('26', KR)
@836
40.3% = yoy(X, US, None, '26n')
US$299.5bn = B('26', US)
US$280.3bn = B('2025', US)
@837
US$241.5bn = census('Vietnam', 2026, 10)
US$247.8bn = census('China', 2026, 10)
US$36.7bn = D['C']['2026-10', 'Vietnam'] / 1e3
US$32.8bn = D['C']['2026-10', 'China'] / 1e3
@838
US$0.5bn = X('2015', None, '98')
US$114.3bn = X('2025', None, '98')
9.3% = -yoy(X, None, '98')
@839
−US$80.4bn = B('2022', 'Middle East')
+US$44.9bn = B('26', 'Middle East')
−US$5.1bn = B('26n', 'Middle East')
@840
US$14.9bn = X('2025', 'Liberia', '89')
@841
374.3 = hhi('25', 'E')
399.3 = hhi('26', 'E')
395.4 = hhi('25', 'I', ('142',))
453.0 = hhi('26', 'I', ('142',))
@842
16.3% = -yoy(M, 'Malaysia')
−32.0% = yoy(M, 'Malaysia', 'energy')
@843
US$41.8bn = -B('25', 'Japan & South Korea')
US$144.2bn = -B('26', 'Japan & South Korea')
@847
"more than half" ? 0.5001 0.6 = 1 - yoy(B) / pc(xg('26'), xg('25'))
8.6% = yoy(B)
19.7% = pc(xg('26'), xg('25'))
"about a tenth" ? 9.5 10.5 = 100 - sh(1060.6, B('2025'))
! Hong Kong and the Middle East apart, fastest with ASEAN and the EU = [k for k in sorted((k for k in REGS14 if k not in (NES, HKM, 'Middle East') and B('25', k) > 0), key=lambda k: -yoy(B, k))][:2] == ['ASEAN', 'EU-27']
@851
11.0% = sh(X('26n', US), X('26n'))
10.2% = sh(X('25n', US), X('25n'))
! above the year-earlier share in November = mes('26n') > mes('25n')
@860
US$1,160.1bn = B('26')
US$117.5bn = B('26n')
US$111.9bn = B('25d')
US$1.27 trillion = (B('26') + B('25d')) / 1000
US$1.28 trillion = (B('26') + B('25d') * B('26') / B('25')) / 1000
US$115bn = 1275 - B('26')
@861
US$21.0bn = M('26n', None, 'gold')
US$15.8bn = (M('26o', None, 'gold') - 146) / 4
US$20bn #
@862
+3 ~ GAPS /DRAM \+3–8%/
8% ~ GAPS /DRAM \+3–8%/
−3 ~ GAPS /NAND flash −3–8%/
8% ~ GAPS /NAND flash −3–8%/
@863
+81.8% = yoy(M, KR)
+104.9% = yoy(M, KR, None, '26n')
20% #
@864
+57.8% = pc(rt('26'), rt('25'))
+23.4% = yoy(X)
@865
−7.2% = pc(census('China', 2026, 10), census('China', 2025, 10))
+36.4% = cm(10)
US$170bn #
US$146.8bn = X('26o', US) - census('China', 2026, 10)
@866
40% ~ C /up to 40%/
@867
20% ~ C /up to 20% net/
18% ~ C /Bangladesh 18%/
35% ~ C /Vietnam 35%/
5 points #
@868
2026/2614 #
191,780 ~ H /191,780/
120,667 ~ GAPS /120,667/
86,301 ~ GAPS /86,301/
@869
26.7% = sh(M('26', 'Russia & Central Asia', 'energy'), M('26', None, 'energy'))
30% #
@870
27.3% = mes('26')
38.8% = mes('26n')
35% ~ GAPS /At or above 35%/
30% ~ GAPS /below 30%/
@871
35% ~ GAPS /35% on imported battery-electric/
10% ~ GAPS /from 10%/
US$3.7bn = X('26', 'Thailand', 'ev')
US$3.1bn #
@872
98 #
US$12.8bn = X('26', US, '98')
US$10bn #
@873
6.5% = 100 - sh(876.4, 937.5)
5% #
@876
8.6% = yoy(B)
19.7% = pc(xg('26'), xg('25'))
US$39.9bn = 1200 - B('26')
US$1.2 trillion = 1.2
@975
273 = n_codes()
14 = len(REGS14)
98 = n_chapters()
13 = len(GRP)
323,992 = D['n']['HS_Data']
88 ~ DATAV2 /88 rows duplicated/
47 ~ DATAV2 /47/
13 = len(YEARS) + 2
13 = len(YEARS) + 2
252 = len(partners('25', 'E'))
254 = len(partners('25', 'I'))
@977
6.0% = (cny(2025) / cny(2026) - 1) * 100
14 = len(REGS14)
@981
197 = 139 + 23 + 15 + 12 + 6 + 1 + 1
139 #
23 #
15 #
12 #
6 #
@986
40 = refs()[1]
51.9 = sh(refs()[1], sum(refs().values()))
@987
16 = refs()[2]
20.8 = sh(refs()[2], sum(refs().values()))
@988
21 = refs()[3]
27.3 = sh(refs()[3], sum(refs().values()))
@989
0 = refs()[4]
0.0 = sh(refs()[4], sum(refs().values()))
@990
77 = sum(refs().values())
100.0 = 100
2 #
@993
51.9% = sh(refs()[1], sum(refs().values()))
50% #
22 = extracts_only()
40 = refs()[1]
@997
23% = D['K']['margin'] * 100
22.6% ~ G /22\.6%/
@999
0% #
14.7% = D['K']['cs', '2018'] * 100
12.8% = D['K']['cs', '2025'] * 100
23% = 23
25% #
0.4 point = max_spread()
20.7% = adjsh('2018', US, 0.0)
0% #
20.4% = adjsh('2018', US, 0.25)
25% #
11.4% = adjsh('2025', US, 0.25)
11.5% = adjsh('2025', US, 0.0)
11.1% = sh(X('2025', US), X('2025'))
10.7% = adjsh('26', US, 0.25)
10.8% = adjsh('26', US, 0.0)
10.5% = sh(X('26', US), X('26'))
US$64.1bn = adj('2025', HKM, 0.0)
US$132.7bn = adj('2025', HKM, 0.25)
US$127.9bn = adj('2025', NES, 0.0)
US$95.9bn = adj('2025', NES, 0.25)
0% #
11% = sh(onward('26', 0.0) - onward('25', 0.0) + own('26', 0.0) - own('25', 0.0), dX(HK))
21% = sh(onward('26') - onward('25') + own('26') - own('25'), dX(HK))
@1024
23% = 23
US$98.5bn = adj('2025', NES)
US$98.4bn = rt('2025')
@1026
US$88.8bn = rt('25')
US$140.2bn = rt('26')
+57.8% = pc(rt('26'), rt('25'))
22.5% = pc(X('26') - rt('26'), X('25') - rt('25'))
23.4% = yoy(X)
14.2% = pc(adj('26', US), adj('25', US))
17.4% = pc(adj('26', 'EU-27'), adj('25', 'EU-27'))
32.0% = pc(adj('26', 'ASEAN'), adj('25', 'ASEAN'))
23% = 23
83.5% = pc(reimp('26'), reimp('25'))
! within half a point of the recorded rates = all(abs(pc(adj('26', k), adj('25', k)) - yoy(X, k)) < 0.5 for k in (US, 'EU-27', 'ASEAN'))
@1038
US$1,076bn ~ GAPS /US\$1,076bn/
@1042
85% ~ GAPS /−85%/
@1057
1 #
@1062
79% = sh(rt('26') - rt('25') + gap('26') - gap('25'), dX(HK))
21% = sh(onward('26') - onward('25') + own('26') - own('25'), dX(HK))
@1064
38.8% = mes('26n')
US$146.8bn = X('26o', US) - census('China', 2026, 10)
@1066
37.8% ~ D /37\.8%/
36.3% ~ A /September \| 36\.3/
29.6% ~ A /September \| 36\.3 \| 31\.0 \| 133\.5 \| 29\.6/
@1068
2 #
6 #
10 #
@1075
17.4% ~ DATAV2 /17\.4%/
@1076
+81.9% = pc(M('26o', CNAME()), M('25o', CNAME()))
57.4% ~ DATAV2 /57\.4%/
@1077
US$74.5bn = B('26o', 'ASEAN') - B('25o', 'ASEAN')
US$69.2bn = B('26o', 'EU-27') - B('25o', 'EU-27')
@1079
42.4% = pc(X('26o', 'Malaysia'), X('25o', 'Malaysia'))
39.7% = pc(X('26o', TW), X('25o', TW))
@1080
+124.1% = pc(B('26o', 'Middle East'), B('25o', 'Middle East'))
+43.8% = pc(B('26o', HKM), B('25o', HKM))
@1082
78% ~ E /about 78%/
35.5% ~ E /\+35\.5%/
@1083
US$54.1bn = -dM(None, ['veh', 'ev'], '2018', '2025')
US$273.8bn = dB(None, ['veh', 'ev'], '2018', '2025')
@1084
92% = sh(dM(None, ['energy', 'ores', 'agri', 'elec'], '2018', '2025'), M('2025') - M('2018'))
@1086
4.35 #
1.0435 #
@1087
US$21.3bn = M('2018', 'EU-27', 'veh') - M('2025', 'EU-27', 'veh')
US$53.3bn = M('2018', None, 'veh') - M('2025', None, 'veh')
US$15.0bn = M('2018', US, 'veh') - M('2025', US, 'veh')
US$10.4bn = M('2018', 'Japan & South Korea', 'veh') - M('2025', 'Japan & South Korea', 'veh')
@1088
US$293bn = -dB(None, COMMOD + ['gold'], '2018', '2025')
US$14.7bn = -dB(None, 'gold', '2018', '2025')
@1089
42.3% #
US$30.7bn #
US$5.6bn #
US$20.1bn #
US$273.7bn #
42.4% = sh(X('26o', None, '870360'), X('26o', None, ['870360', '870380']))
US$0.4 million = 0.4
US$30.8bn ~ DATAV2 /30\.8/
US$5.7bn = B('25o', 'Latin America & Caribbean') - B('26o', 'Latin America & Caribbean')
US$20.2bn = M('2018', None, ['furn', 'text']) - M('2025', None, ['furn', 'text'])
US$273.8bn = dB(None, ['veh', 'ev'], '2018', '2025')
@1090
25.5% = sh(M('26o', 'Middle East', 'energy'), M('26o', None, 'energy'))
27.3% = mes('26')
38.8% = mes('26n')
@1091
US$50.0bn = B('26o', 'Middle East')
US$44.9bn = B('26', 'Middle East')
−US$5.1bn = B('26n', 'Middle East')
@1092
US$40.9bn = B('25', 'Latin America & Caribbean')
US$41.1bn = B('26', 'Latin America & Caribbean')
@1094
+106.8% = yoy(X, 'EU-27', 'ev')
@1095
US$1,365.6bn = xg('26')
US$1,256.3bn = xg('2025')
@1096
75.4 = fk('26', 'Latin America & Caribbean')
! in both years = round(fk('25', 'Latin America & Caribbean'), 1) == 75.4
@1097
24.2% = min(pc(X('26o', k), X('25o', k)) for k in ('India', 'Brazil', 'Philippines'))
25.8% = max(pc(X('26o', k), X('25o', k)) for k in ('India', 'Brazil', 'Philippines'))
+25.7% = yoy(X, 'India')
+24.1% = yoy(X, 'Brazil')
+30.5% = yoy(X, 'Philippines')
@1098
4.35 ~ D /4\.35%/
9.4 ~ D /\+9\.4%/
7.5 = ((1 + yoy(X, per='26o') / 100) / 1.0435 / 1.094 - 1) * 100
@1099
US$467.0bn = dX(None, ['veh', 'ev', 'chem', 'furn', 'text'], '2018', '2025')
US$536.5bn = dB(None, ['veh', 'ev', 'chem', 'furn', 'text'], '2018', '2025')
@1100
0.4 point = max_spread()
9.6 points = adjsh('2018', US) - adjsh('26', US)
8.7 = sh(X('2018', US), X('2018')) - sh(X('26', US), X('26'))
0.4 point = max_spread()
@1101
US$187.6bn = B('2025') - B('2024')
US$201.3bn = B('2022') - B('2021')
@1102
! the Middle East's share fell and that of the other five rose = sh(X('26', 'Middle East'), X('26')) < sh(X('25', 'Middle East'), X('25')) and sh(X('26', [k for k in SIX if k != 'Middle East']), X('26')) > sh(X('25', [k for k in SIX if k != 'Middle East']), X('25'))
@1103
+90% = pc(sum(census(k, 2025) for k in FIVE), sum(F18[k] for k in FIVE))
+115% = pc(X('2025', FIVE), X('2018', FIVE))
! exports to Hong Kong, South Korea and Taiwan grew faster than to ASEAN = min(yoy(X, k) for k in (HK, KR, TW)) > yoy(X, 'ASEAN')
@1104
1.7% ~ C /1\.7% at firm/
16.5% ~ C /16\.5% of Vietnam/
@1105
30.1% = sh(X('2018', US, ['furn', 'text']), X('2018', US))
30.2% = sh(X('2025', US, ['furn', 'text']), X('2025', US))
@1106
21.0% = pc(xgr('26o'), xgr('25o'))
21.6% = pc(mxgr('26o'), mxgr('25o'))
@1107
! on v1's own months too = 0 < phev('26o', 'EU-27') - phev('25o', 'EU-27') < min(phev('26o', k) - phev('25o', k) for k in ('Middle East', 'Africa', 'South & other Asia'))
@1108
! higher in 2025 than in 2018 and lower than in 2022 = all(X('2018', None, k) < X('2025', None, k) < X('2022', None, k) for k in ('text', 'furn'))
@1109
! the balance is China's = B('2018', 'Germany') < 0 < B('26', 'Germany') and dB('ASEAN') > 0
@1110
US$144.8bn #
US$30.6bn #
US$144.7bn = census('Vietnam', 2025) - F18['Vietnam']
US$30.5bn = census('Vietnam', 2025) - F18['Vietnam'] - (X('2025', 'Vietnam') - X('2018', 'Vietnam'))
45% = -pc(X('2025', 'Russia', 'veh'), X('2023', 'Russia', 'veh'))
! the American share fell by the same = round(100 * (1 - sh(X('26', US), X('26')) / sh(X('2018', US), X('2018')))) == 45
'''

# A number left over after the specification has been read must be one of these: a year or date, a section, figure, table or
# appendix number, an HS code, the name of a series or a region, a citation.
SKIP = re.compile("|".join([
    r"https?://\S+", r"\b\d{1,2} and \d{1,2} (?:January|July|November|December)\b", r"\b(?:19|20)\d\d(?:–(?:19|20)?\d\d)?[a-es]?\b", r"\bTier \d\b", r"\bVersion \d\b", r"\b\d{1,2}(?:–\d{1,2})? (?:January|February|March|April|May|June|July|August|September|October|November|December)\b",
    r"\b(?:Section|Sections|Figure|Figures|Table|Tables|Appendix|Regulation|Judgments|Judgment|claim|claims|chapter|chapters|Chapter|Block|Panel|Turn|stage)s? \d[\d.]*(?:(?:–|, | and | or )\d[\d.]*)*", r"\bHS \d[\d-]*(?:-digit)?(?:(?:,| and|,? or) \d{6})*", r"\bHS \d-digit\b",
    r"\bC\d{1,2}\b", r"\bH\.10\b", r"\bG\.5\b", r"\bEU-27\b", r"^\d{1,2}\.(?=\s)", r"\b\d-digit\b", r"\(EU\) \d{4}/\d+", r"\bv\d\b", r"\bSection \d+", r"\bS\d\b"]))
NUMTOK = re.compile(r"(?<![\w.])[+−-]?(?:US\$|\$|€)?\d[\d,]*(?:\.\d+)?(?:–\d[\d,.]*)?")


def parse_spec(text=None):
    out, cur_line = collections.OrderedDict(), None
    for raw in (text or TEXT).strip("\n").split("\n"):
        s = raw.strip()
        if not s or (s.startswith("#") and cur_line is None) or s.startswith("# "):
            continue
        if re.match(r"^@\d+$", s):
            cur_line = int(s[1:]); out[cur_line] = []; continue
        if s.startswith("! "):
            a, e = s[2:].rsplit(" = ", 1) if s.count(" = ") == 1 else s[2:].split(" = ", 1)
            out[cur_line].append(("true", a, e)); continue
        if s.startswith('"'):
            m = re.match(r'^"(.+?)" \? ([\d.]+) ([\d.]+) = (.+)$', s)
            out[cur_line].append(("word", m.group(1), (float(m.group(2)), float(m.group(3)), m.group(4)))); continue
        if s.endswith(" #"):
            out[cur_line].append(("id", s[:-2].strip(), None)); continue
        m = re.match(r"^(.+?) ~ (\w+) /(.+)/$", s)
        if m:
            out[cur_line].append(("ev", m.group(1), (m.group(2), m.group(3)))); continue
        a, e = s.split(" = ", 1)
        out[cur_line].append(("num", a, e))
    return out


def parse_caps():
    return parse_spec(CAPTEXT)


def number_in(tok):
    m = re.search(r"\d[\d,]*(?:\.\d+)?", tok)
    s = m.group(0)
    neg = tok.startswith("−") or tok.startswith("-")
    return ("−" if neg else "") + s


def check_text(lines, spec=None, where="text", env=None):
    """Returns fails, counts, leftovers and the rows used. Every item is looked for in the order it stands in the line."""
    spec = spec or parse_spec()
    env = env or globals()
    fails, leftovers, rows = [], [], []
    n = collections.Counter()
    memo = {}

    def value(e):
        if e not in memo:
            memo[e] = eval(e, env)
        return memo[e]
    for ln, items in spec.items():
        s = lines[ln - 1] if ln <= len(lines) else ""
        pos, used = 0, []
        for kind, tok, arg in items:
            if kind == "true":
                n["true"] += 1
                v = value(arg)
                rows.append((ln, "statement", tok, bool(v)))
                if not v:
                    fails.append((where, ln, "statement", tok, "false"))
                continue
            if kind == "word":
                i = s.find(tok)
                lo, hi, e = arg
                v = value(e)
                n["word"] += 1
                rows.append((ln, "words", tok, v))
                if i >= 0:
                    used.append((i, i + len(tok)))
                if i < 0:
                    fails.append((where, ln, "words", tok, "not in the line"))
                elif not lo <= v <= hi:
                    fails.append((where, ln, "words", tok, v))
                continue
            i = find_token(s, tok, pos)
            if i < 0:
                fails.append((where, ln, "number", tok, "not found where expected: " + repr(s[pos:pos + 60])))
                continue
            used.append((i, i + len(tok))); pos = i + len(tok)
            if kind == "id":
                n["id"] += 1; continue
            if kind == "ev":
                f, pat = arg
                n["ev"] += 1
                hit = re.search(pat, evidence(f))
                rows.append((ln, "evidence " + f, tok, hit.group(0) if hit else None))
                if not hit:
                    fails.append((where, ln, "evidence " + f, tok, "pattern not in the file: " + pat))
                else:                        # the printed number must be one of the numbers of that row (an index of 117.4 also reads +17.4)
                    d = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", hit.group(0))]
                    w = float(number_in(tok).lstrip("−").replace(",", ""))
                    if d and not any(abs(x - w) < 1e-9 or abs(x - 100 - w) < 0.45 and x > 100 for x in d):
                        fails.append((where, ln, "evidence " + f, tok, "the row reads: " + hit.group(0)))
                continue
            n["num"] += 1
            v = value(arg)
            rows.append((ln, "recomputed", tok, v))
            p = number_in(tok)
            if not ok(p, v):
                fails.append((where, ln, "number", tok, v))
        t = list(s)
        for a, b in used:
            for k in range(a, b):
                t[k] = "·"
        rest = SKIP.sub(lambda m: "·" * len(m.group(0)), "".join(t))
        for m in NUMTOK.finditer(rest):
            leftovers.append((where, ln, m.group(0), s[max(0, m.start() - 50):m.end() + 30]))
    if where == "text":                       # lines that the specification does not name must hold no quantity
        skip, refs_on = set(), False
        for t in read_tables(lines):
            if t["n"] in TABLES:
                skip |= {r[0] for r in t["rows"]}
        for ln, s in enumerate(lines, 1):
            if s.startswith("## "):
                refs_on = s.startswith("## References")
            if ln in spec or ln in skip or refs_on or not s.strip() or s.startswith(("#", "[[FIG")):
                continue
            rest = SKIP.sub(lambda m: "·" * len(m.group(0)), s)
            for m in NUMTOK.finditer(rest):
                leftovers.append((where, ln, m.group(0), s[max(0, m.start() - 50):m.end() + 30]))
    return fails, n, leftovers, rows


def find_token(s, tok, pos):
    """The token as a whole: '8.0' does not match inside '28.0' or '8.05'."""
    i = s.find(tok, pos)
    while i >= 0:
        before, after = s[i - 1] if i else " ", s[i + len(tok)] if i + len(tok) < len(s) else " "
        a = not (before.isdigit() or before == "." and i > 1 and s[i - 2].isdigit() or before == "," and i > 1 and s[i - 2].isdigit() and tok[0].isdigit() and False)
        b = not (after.isdigit() and tok[-1].isdigit()) and not (tok[-1].isdigit() and after in ".," and i + len(tok) + 1 < len(s) and s[i + len(tok) + 1].isdigit())
        if a and b:
            return i
        i = s.find(tok, i + 1)
    return -1


# ------------------------------------------------------------------------------------------------ 9. captions and charts
CAPTEXT = r'''
@1
US$350.9bn = B('2018')
US$1,180.2bn = B('2025')
US$4,212.5bn = X('26')
+23.4% = yoy(X)
US$3,052.4bn = M('26')
+30.2% = yoy(M)
US$1,160.1bn = B('26')
+8.6% = yoy(B)
@2
19.2% = sh(X('2018', US), X('2018'))
10.5% = sh(X('26', US), X('26'))
12.8% = sh(X('2018', 'ASEAN'), X('2018'))
18.8% = sh(X('26', 'ASEAN'), X('26'))
9.0% = sh(X('2025', HKM), X('2025'))
10.7% = sh(X('26', HKM), X('26'))
@3
23% = 23
20.4% = adjsh('2018', US)
11.4% = adjsh('2025', US)
19.2% = sh(X('2018', US), X('2018'))
11.1% = sh(X('2025', US), X('2025'))
11.6% = adjsh('25', US)
10.8% = adjsh('26', US)
11.3% = sh(X('25', US), X('25'))
10.5% = sh(X('26', US), X('26'))
@4
0 #
100 #
71.2 = fk('2018', 'ASEAN')
77.3 = fk('2024', 'ASEAN')
70.4 = fk('26', 'ASEAN')
81.7 = fk('2018', None)
75.5 = fk('26', None)
@5
US$1,015.2bn = X('2025', None, 'elec')
US$1,279.5bn = X('26', None, 'elec')
US$361.5bn = X('2018', None, 'text')
US$438.7bn = X('2022', None, 'text')
US$390.4bn = X('2025', None, 'text')
@6
US$40.8bn = X('26', None, '870360')
+116.3% = yoy(X, None, '870360')
US$53.7bn = X('26', None, '870380')
+64.1% = yoy(X, None, '870380')
US$26.5bn = X('26', 'EU-27', 'ev')
@7
US$535.7bn = M('2022', None, 'energy')
! energy imports peaked in 2022 = max(YEARS, key=lambda y: M(y, None, 'energy')) == '2022'
US$113.2bn = M('2018', None, 'veh')
US$60.0bn = M('2025', None, 'veh')
"under US$4bn in every year" ? 0.5 4 = max(M(y, None, 'ev') for y in YEARS + ['26'])
US$840.7bn = M('26', None, 'elec')
! the line named in the caption leaves electric cars out = round(M('2018', None, 'veh'), 1) == 113.2 and round(M('2025', None, 'veh'), 1) == 60.0
@8
! chemicals cross zero in 2020 = B('2019', None, 'chem') < 0 < B('2020', None, 'chem')
US$131.3bn = B('2025', None, 'chem')
"more than US$270bn" ? 270 280 = B('2025', None, ['veh', 'ev'])
"near zero" ? 0 5 = B('2018', None, ['veh', 'ev'])
US$205.5bn = -B('26', None, 'gold')
@9
US$500.9bn = M('2018', None, OTHERM)
US$426.6bn = M('2025', None, OTHERM)
US$397.3bn = M('26', None, OTHERM)
US$949.9bn = M('2025', None, COMMOD)
@10
US$1,256.3bn = xg('2025')
US$1,140.6bn = xg('25')
US$1,365.6bn = xg('26')
+19.7% = pc(xg('26'), xg('25'))
8.6% = yoy(B)
US$205.5bn = -B('26', None, 'gold')
@11
US$230.2bn = M('26', None, 'gold')
US$87.6bn = M('26', 'Switzerland', 'gold')
US$51.5bn = M('26', HK, 'gold')
US$38.2bn = M('26', 'Australia', 'gold')
@12
HS 84, 85 and 90–92 #
US$5.4bn = -B('2018', 'ASEAN', EM)
US$142.4bn = B('2025', 'ASEAN', EM)
US$209.7bn = B('26', 'ASEAN', EM)
US$191.8bn = -B('26', 'Japan & South Korea', EM)
@13
US$299.4bn = X('25', HK)
US$448.1bn = X('26', HK)
US$88.8bn = rt('25')
US$140.2bn = rt('26')
US$56.5bn = gap('25')
US$122.2bn = gap('26')
US$104.7bn = onward('25')
US$122.9bn = onward('26')
23% = 23
@14
US$226.9bn = M('2022', 'Middle East', 'energy')
! and that is the peak of the series = max(YEARS, key=lambda y: M(y, 'Middle East', 'energy')) == '2022'
US$122.1bn = M('26', 'Middle East', 'energy')
US$119.6bn = M('26', 'Russia & Central Asia', 'energy')
@15
US$345.5bn = B('26', 'EU-27')
US$336.4bn = B('26', 'ASEAN')
US$299.5bn = B('26', US)
US$144.2bn = -B('26', 'Japan & South Korea')
@16
US$291.4bn = B('2025', 'EU-27')
US$275.0bn = B('2025', 'ASEAN')
US$101.2bn = B('2025', 'Africa')
±150 #
'''


def caption_lines():
    caps = json.load(open(CAPTIONS, encoding="utf-8"))
    return [caps[str(i)]["cap"] for i in range(1, len(caps) + 1)]


def chart_values():
    """Every value the charts draw, recomputed. The chart files are the object tested here, never a source.
    Returns (file, row, column, value of the chart, value recomputed)."""
    pers = YEARS + ["2025YTD", "2026YTD"]
    mine = lambda p: {"2025YTD": "25", "2026YTD": "26"}.get(p, p)
    wb = {v: k for k, v in WBG.items()}
    pack = os.path.join(ESSAY_DIR, "datapack_v2")
    out = []

    def read(name):
        with open(os.path.join(pack, name + ".csv"), encoding="utf-8-sig", newline="") as f:
            return list(csv.reader(f))

    def wide(name, fn):                       # first column a label, one column per period
        r = read(name)
        for row in r[1:]:
            for h, v in zip(r[0][1:], row[1:]):
                if h in pers and v not in ("", None):
                    w = fn(row[0], mine(h))
                    if w is not None:
                        out.append((name, row[0], h, float(v), w))

    def long(name, cols):                     # first column the period, one column per measure
        r = read(name)
        for row in r[1:]:
            for h, v in zip(r[0][1:], row[1:]):
                if row[0] in pers and h in cols and v not in ("", None):
                    out.append((name, row[0], h, float(v), cols[h](mine(row[0]))))
    long("T02_aggregate", {"exports": X, "imports": M, "balance": B, "gold_balance": lambda p: B(p, None, "gold"), "balance_ex_gold": xg})
    wide("F02_export_shares_by_region", lambda k, p: sh(X(p, k), X(p)) if k in REGS14 else None)

    def f03(k, p):
        for r in REGS14:
            if k == r + " reported":
                return sh(X(p, r), X(p))
            if k == r + " HK-adjusted 23%":
                return adjsh(p, r)
    wide("F03_shares_reported_vs_adjusted", f03)
    wide("T07_similarity_by_region", lambda k, p: fk(p, None) if k.startswith("World") else fk(p, k) if k in REGS14 and k not in (US, NES) else None)
    for name, fn in (("F05_exports_by_group", X), ("F07_imports_by_group", M), ("F08_balance_by_group", B)):
        wide(name, lambda k, p, fn=fn: fn(p, None, wb[k]) if k in wb else None)
    wide("F06_ev_by_type", lambda k, p: X(p, None, re.search(r"8703\d0", k).group(0)) if "8703" in k else None)
    wide("F06_ev_by_region", lambda k, p: X(p, k, "ev") if k in REGS14 else None)
    cat = {"Commodities": COMMOD, "Other manufactures": OTHERM}
    wide("F09_imports_by_category", lambda k, p: M(p, None, wb[k]) if k in wb else next((M(p, None, v) for a, v in cat.items() if k.startswith(a)), None))

    def f11(k, p):
        named = ["Switzerland", HK, "Australia", "Canada", "South Africa", CNAME(), "Singapore", "Japan", "Kazakhstan", "Germany"]
        if k == "Total":
            return M(p, None, "gold")
        if k == "Other origins":
            return M(p, None, "gold") - sum(M(p, x, "gold") for x in named)
        return M(p, k, "gold") if k in named else None
    wide("F11_gold_imports_by_origin", f11)
    wide("F12_elec_mach_balance_by_region", lambda k, p: B(p, k, EM) if k in REGS14 else None)
    long("T15_hk_anatomy", {"reported_exports_to_HK": lambda p: X(p, HK), "onward_to_third_countries_23pct": onward,
                            "round_trips_to_Mainland_23pct": rt, "hk_own_use": own, "hk_gap": gap, "hk_gap_ex_gold": gapxg,
                            "hk_gap_gold": lambda p: X(p, HK, "gold"), "reimports_gacc": reimp})
    wide("T16_energy_imports_by_region", lambda k, p: M(p, None, "energy") if k == "Total" else M(p, k, "energy") if k in REGS14 else None)
    wide("T17_balance_by_region", lambda k, p: B(p, k) if k in REGS14 else None)
    r = read("F16_balance_region_group")
    for row in r[1:]:
        for h, v in zip(r[0][2:], row[2:]):
            if row[0] in REGS14 and row[1] in wb and v not in ("", None):
                g = wb[row[1]]
                w = B(h[2:], row[0], g) if re.match(r"^B_\d{4}$", h) else dB(row[0], g, "2018", "2025") if h == "d_2018_2025" else None
                if w is not None:
                    out.append(("F16_balance_region_group", row[0] + " | " + row[1], h, float(v), w))
    return out


def check_charts(tol=0.0051):
    v = chart_values()
    return v, [x for x in v if abs(x[3] - x[4]) > tol]


# ------------------------------------------------------------------------------------------------ 10. coverage of the number list
# The list was made from the text as it stood before the corrections of 2 January 2027. They added two references and a paragraph,
# which moves the lines below, and took out or replaced the numbers of these rows.
SHIFT = ((932, 2), (1064, 2))
RETIRED = set("""10 12 62 139 193 202 206 208 210 211 213 228 229 230 232 393 394 395 430 444 603 705 778 897 898 1036 1172 1178""".split())


def coverage(lines, spec, tables):
    """Every row of the number list of conversation 1 must meet an item of this check in the same line."""
    have = {}
    for ln, items in spec.items():
        have[ln] = [re.sub(r"[^\d.]", "", number_in(t)) for k, t, _ in items if k in ("num", "ev", "id") and re.search(r"\d", t)]
        have[ln] += [re.sub(r"[^\d.]", "", x) for k, t, _ in items if k in ("word", "true") for x in re.findall(r"\d[\d,]*(?:\.\d+)?", t)]
    tab = {ln for t in tables if t["n"] in TABLES for ln, _ in t["rows"]}
    miss, count = [], collections.Counter()
    with open(NUMBERLIST, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            ln = int(r["line"]); count[r["status"]] += 1
            if r["no"] in RETIRED:
                continue                       # a number that the corrections took out of its line
            ln += sum(n for first, n in SHIFT if ln >= first)
            d = re.sub(r"[^\d.]", "", re.search(r"\d[\d,]*(?:\.\d+)?", r["number"]).group(0))
            ids = " ".join(m.group(0) for m in SKIP.finditer(lines[ln - 1]))
            if ln in tab or d in have.get(ln, []) or re.search(r"(?<!\d)" + re.escape(d) + r"(?!\d)", ids):
                continue                       # in a table, in the specification, or a date, heading or list number
            miss.append((r["no"], ln, r["status"], r["number"], r["sentence"][:120]))
    return count, miss


# ------------------------------------------------------------------------------------------------ 11. the proof: planted errors
def plant(lines, k, seed=2027):
    """Changes k numbers, one at a time, each in a fresh copy: half in the prose, half in the tables. In the prose the same
    wrong number is put into the specification too, as if it had stood there from the start, so that only the recomputation
    (or the evidence row) can catch it."""
    rnd = random.Random(seed)
    spec = parse_spec()
    ts = read_tables(lines)
    num_lines = {r[0] for t in ts if t["n"] in TABLES for r in t["rows"]}
    prose = [(ln, i) for ln, items in spec.items() for i, (kind, tok, _) in enumerate(items) if kind in ("num", "ev") and ln not in num_lines]
    cells = [(t["n"], ln, c, s) for t in ts if t["n"] in TABLES for ln, r in t["rows"] for c, s in enumerate(r)
             if NUM.match(s.strip()) and not (c == 0 and t["n"] in (2, 13, 15, 22)) and not (t["n"] == 2 and 106 <= ln <= 110)]
    log = []
    base = {f[:5] for f in check_tables(lines)[1]}

    def wrong(s):
        """A wrong number in the same form: one step of the last digit, two digits swapped, or ten per cent off."""
        m = re.search(r"\d[\d,]*(?:\.\d+)?", s)
        p = m.group(0); d = decimals(p); v = float(p.replace(",", ""))
        how = rnd.choice(["last digit", "ten per cent", "digits swapped", "last digit"])
        step = 10 ** -d
        if how == "digits swapped":
            q = p.replace(",", "")
            i = [j for j in range(len(q) - 1) if q[j].isdigit() and q[j + 1].isdigit() and q[j] != q[j + 1] and not (j == 0 and q[1] == "0")]
            if i:
                j = rnd.choice(i); w = float(q[:j] + q[j + 1] + q[j] + q[j + 2:])
            else:
                how, w = "last digit", v + step
        elif how == "ten per cent":
            w = round(v * rnd.choice([0.9, 1.1]), d)
            if abs(w - v) < step / 2:
                w = v + step
        else:
            w = v + rnd.choice([-1, 1]) * step
            if w < 0:
                w = v + step
        new = f"{w:,.{d}f}" if "," in p or w >= 1000 and "," in p else f"{w:.{d}f}"
        return s[:m.start()] + new + s[m.end():], how
    for ln, i in rnd.sample(prose, k - k // 2):
        kind, tok, arg = spec[ln][i]
        new, how = wrong(tok)
        L, S = list(lines), collections.OrderedDict(spec)
        at = -1
        for kk, tt, _ in spec[ln][:i + 1]:          # the same occurrence the specification means
            if kk in ("num", "ev", "id"):
                at = find_token(L[ln - 1], tt, at + 1 if at < 0 else at)
                end = at + len(tt)
                last, at = at, end
        L[ln - 1] = L[ln - 1][:last] + new + L[ln - 1][last + len(tok):]
        S[ln] = spec[ln][:i] + [(kind, new, arg)] + spec[ln][i + 1:]
        found = any(f[1] == ln and f[3] == new for f in check_text(L, OneLine(S, ln))[0])
        log.append(("line %d" % ln, tok, new, how, found))
    for n, ln, c, s in rnd.sample(cells, k // 2):
        new, how = wrong(s)
        L = list(lines)
        parts = L[ln - 1].split("|")
        parts[c + 1] = parts[c + 1].replace(s, new, 1)
        L[ln - 1] = "|".join(parts)
        found = any(f[1] == ln and f[4] == new.strip() for f in check_tables(L)[1] if f[:5] not in base)
        log.append(("table %d, line %d" % (n, ln), s, new, how, found))
    return log


def OneLine(spec, ln):
    return collections.OrderedDict([(ln, spec[ln])])


# ------------------------------------------------------------------------------------------------ 12. report
# Tier 1 sources read only in the extracts of a search: the budget lines of the VERIFY files name the pages opened, and these are
# not among them. Each name is the beginning of its entry in the References, then its year.
EXTRACTS = """Qiu, H. 2023|CBP 2026a|CBP 2026b|Council of the EU 2026b|CRS 2026|ECB 2025|ECB 2026|EIA 2026b|EIA 2026d|European Commission 2026a|
European Commission 2026b|European Commission 2026c|IMF 2025a|IMF 2025b|IMF 2026a|SAFE 2026b|SAFE 2026c|SAFE 2026d|TID 2026|USCC 2025|USTR 2026|White House 2026"""


def extracts_only():
    """How many of them stand in the essay's Tier 1 list."""
    tier, found = None, set()
    for s in ESSAY_LINES:
        m = re.match(r"\*\*Tier (\d)", s)
        tier = m.group(1) if m else tier
        for k in EXTRACTS.replace("\n", "").split("|"):
            name, year = k.rsplit(" ", 1)
            if tier == "1" and s.startswith("- " + name) and re.search(r"\(" + year + r"[,)]", s[:200]):
                found.add(k)
    return len(found)


# A difference that is meant to stand: (table, row, column, printed): why. It stays in the count and in the list, with its reason.
KNOWN = {(6, "China", "2025", "111.3"): "<- known: printed as 420.0 less 308.7, the two rounded cells above it; unrounded 111.35"}


def main():
    global D
    ap = argparse.ArgumentParser(description="Independent number check of the China trade essay, second edition")
    ap.add_argument("--essay", default=ESSAY)
    ap.add_argument("--plant", type=int, default=0)
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--rows", help="write every comparison to this CSV file")
    a = ap.parse_args()
    D = load()
    if a.load:
        print("workbooks read into the cache"); return 0
    index()
    bad = control()
    if bad:
        print("CONTROL TOTALS FAIL - stop:", bad); return 2
    print("control totals: 16 of 16; goods add up to partners in %d periods, both flows" % (len(YEARS) + 4))
    lines = open(a.essay, encoding="utf-8").read().split("\n")
    ESSAY_LINES[:] = lines
    spec = parse_spec()
    ts, f1, notes, n1, un = check_tables(lines)
    un = [u for u in un if u[1] not in spec]
    f2, n2, left, rows = check_text(lines, spec)
    num_lines = {ln for t in ts if t["n"] in TABLES for ln, _ in t["rows"]}
    left = [x for x in left if x[1] not in num_lines]
    caps = caption_lines()
    f3, n3, left3, rows3 = check_text(caps, parse_caps(), "caption")
    cv, f4 = check_charts()
    cnt, miss = coverage(lines, spec, ts)
    print("tables 2 to 18 and 22: %d comparisons, %d off, %d numeric cells not reached" % (n1, len(f1), len(un)))
    print("running text, text tables and notes: %d recomputed, %d matched to evidence, %d sizes in words, %d statements, %d identifiers; %d off; %d numbers left unread"
          % (n2["num"], n2["ev"], n2["word"], n2["true"], n2["id"], len(f2), len(left)))
    print("captions: %d recomputed, %d in words, %d statements; %d off; %d left unread" % (n3["num"], n3["word"], n3["true"], len(f3), len(left3)))
    print("charts: %d plotted values recomputed, %d off" % (len(cv), len(f4)))
    print("number list: %d rows (%s); %d without a counterpart" % (sum(cnt.values()), ", ".join("%s %d" % x for x in cnt.items()), len(miss)))
    for f in f1:
        print("  TABLE   ", f, KNOWN.get((f[0], f[2], f[3], f[4]), ""))
    for f in f2 + f3:
        print("  %-8s" % f[0].upper(), f[1:])
    for f in f4[:40]:
        print("  CHART   ", f)
    for f in notes:
        print("  NOTE    ", f)
    for f in un:
        print("  UNREACHED", f)
    for f in left + left3:
        print("  UNREAD  ", f)
    for f in miss:
        print("  LIST    ", f)
    if a.rows:
        with open(a.rows, "w", encoding="utf-8-sig", newline="") as h:
            w = csv.writer(h); w.writerow(["line", "kind", "printed", "recomputed or evidence"])
            w.writerows(rows); w.writerows([("caption %d" % r[0],) + r[1:] for r in rows3])
    if a.plant:
        log = plant(lines, a.plant)
        print("planted errors: %d of %d caught" % (sum(x[4] for x in log), len(log)))
        for x in log:
            print("  %-22s %-16s -> %-16s %-16s %s" % (x[0], x[1], x[2], x[3], "caught" if x[4] else "MISSED"))
    new = [f for f in f1 if (f[0], f[2], f[3], f[4]) not in KNOWN]
    return 1 if new or f2 or f3 or f4 or left or left3 or miss or un else 0


if __name__ == "__main__":
    sys.exit(main())
