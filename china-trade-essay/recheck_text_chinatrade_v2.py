"""Recompute the figures in the essay's sentences from the data behind them.

    python3 recheck_text_chinatrade_v2.py            run in the essay folder; about one minute

The writer's own check, so not an independent one: it reads the same data pack as the tables. Use it again after any
change of wording. Every line below names the line of the joined essay, the number as printed there, and the sum that
gives it. Two tests: the number stands in that line, and the sum gives it to the last printed digit. Sums are taken
from unrounded data. Reads datapack_v2 (January-November), datapack (January-October, for November alone), the two
files from outside (US Census, gold price) and the US Trade Monitor (BEA). Changes nothing.
Not covered: figures that come from a release or an article, the Federal Reserve rate and the oil price.
"""
import collections, csv, gzip, os, re, sys

ESSAY = "ChinaTrade_Essay_V2_20270102.md"
TRADE_MONITOR = os.path.join("..", "..", "US Trade Data", "US Trade Monitor.xlsx")
TEXT = open(ESSAY, encoding="utf-8").read().splitlines()
NUM = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
wrong, absent, done = [], [], 0


def ck(line, printed, value, what=""):
    """Compare one printed number with its recomputed value, and make sure that the line holds it."""
    global done
    done += 1
    s = printed.replace(",", "").replace("+", "")
    decimals = len(s.split(".")[1]) if "." in s else 0
    if abs(float(s) - value) > 0.5 * 10 ** -decimals + 1e-9:
        wrong.append((line, printed, round(value, 4), what))
    if s.lstrip("-") not in {m.group(0).replace(",", "") for m in NUM.finditer(TEXT[line - 1])}:
        absent.append((line, printed, what))


# ------------------------------------------------------------------ data: sums by partner, region, group and chapter
T = collections.defaultdict(float)
for pack in ("datapack_v2", "datapack"):
    with gzip.open(f"{pack}/base/hs_long.csv.gz", "rt", encoding="utf-8-sig") as h:
        for r in csv.DictReader(h):
            p, f, v = r["period"], r["flow"][0], float(r["usd"]) / 1e9
            if pack == "datapack":
                if p not in ("2025JO", "2026JO", "2025YTD", "2026YTD"):
                    continue
                p = p[:4] + "ten"
            pa, re_, ch, g = r["partner"], r["region"], r["chapter"], r["group"]
            for k in (("w",), ("p", pa), ("r", re_), ("g", g), ("c", ch), ("pg", pa, g), ("rg", re_, g), ("pc", pa, ch), ("rc", re_, ch)):
                T[(p, f) + k] += v
A, B, FULL = "2025YTD", "2026YTD", "2025"                           # eleven months of 2025 and of 2026; all of 2025
V = lambda p, f, *k: T[(p, f) + k]
bal = lambda p, *k: V(p, "E", *k) - V(p, "I", *k)
pct = lambda a, b: (b / a - 1) * 100
like = lambda f, *k: pct(V(A, f, *k), V(B, f, *k))                  # growth on the same eleven months
nov = lambda f, *k: (V(A, f, *k) - V("2025ten", f, *k), V(B, f, *k) - V("2026ten", f, *k))     # November alone
change = lambda f, g: V(B, f, "g", g) - V(A, f, "g", g)
pack = lambda name: {r[0]: r for r in csv.reader(open(f"datapack_v2/{name}.csv", encoding="utf-8-sig"))}

ELEC, MACH, EV, VEH = "Electrical & electronics", "Machinery & instruments", "Electric cars (BEV & PHEV)", "Other vehicles & transport equipment"
CHEM, FURN, TEXT_, METAL, NODETAIL = "Chemicals, plastics & rubber", "Furniture, toys & other manufactures", "Textiles, apparel, footwear & leather", "Metals & metal products", "Unclassified & e-commerce"
GOLD, ENERGY, ORES, FOOD = "Gold (HS 7108)", "Energy", "Ores, minerals & other precious metals", "Agri-food"
US, HK, KOREA, REIMP = "United States", "Hong Kong SAR", "South Korea", "China (re-imports)"
ME, RCA, LAT, CAN, JK, EU = "Middle East", "Russia & Central Asia", "Latin America & Caribbean", "Canada & Oceania", "Japan & South Korea", "EU-27"
x5, x6, m5, m6 = V(A, "E", "w"), V(B, "E", "w"), V(A, "I", "w"), V(B, "I", "w")
dx, dm = x6 - x5, m6 - m5
exgold = lambda p: bal(p, "w") - bal(p, "g", GOLD)

# ------------------------------------------------------------------ section 0, Key Judgments
ck(5, "8.6", pct(x5 - m5, x6 - m6)); ck(5, "1,160.1", x6 - m6); ck(5, "19.7", pct(exgold(A), exgold(B))); ck(5, "1,365.6", exgold(B))
ck(7, "23.4", pct(x5, x6))
ck(9, "68.1", (change("E", ELEC) + change("E", MACH)) / dx * 100); ck(9, "56.9", (change("I", ELEC) + change("I", MACH)) / dm * 100)
ck(9, "362.7", change("E", ELEC)); ck(9, "275.9", change("I", ELEC)); ck(9, "142.2", change("E", ELEC) + change("E", MACH) - change("I", ELEC) - change("I", MACH)); ck(9, "91.9", dx - dm)
ck(9, "89", (V(B, "I", "pg", KOREA, ELEC) - V(A, "I", "pg", KOREA, ELEC)) / (V(B, "I", "p", KOREA) - V(A, "I", "p", KOREA)) * 100)
adjusted = pack("F03_shares_reported_vs_adjusted")                  # the American share after the Hong Kong adjustment
ck(11, "20.4", float(adjusted["United States HK-adjusted 23%"][list(adjusted.values())[0].index("2018")])); ck(11, "10.8", float(adjusted["United States HK-adjusted 23%"][-1]))
made = [CHEM, EV, ELEC, FURN, MACH, METAL, VEH, TEXT_, NODETAIL]
shift = lambda g: bal(FULL, "g", g) - bal("2018", "g", g)
ck(15, "829.2", bal(FULL, "w") - bal("2018", "w")); ck(15, "1,122", sum(shift(g) for g in made)); ck(15, "293", -sum(shift(g) for g in (ENERGY, ORES, FOOD, GOLD)))
ck(15, "8.9", -bal("2018", "g", CHEM)); ck(15, "131.3", bal(FULL, "g", CHEM)); ck(15, "1,264.5", V(B, "I", "g", ELEC) + V(B, "I", "g", MACH))
for r, a, b, c in (("ASEAN", "91.8", "336.4", "37.5"), (EU, "79.0", "345.5", "29.7")):
    ck(17, a, bal(B, "r", r) - bal(A, "r", r), r); ck(17, b, bal(B, "r", r), r); ck(17, c, pct(bal(A, "r", r), bal(B, "r", r)), r)
ck(17, "102.4", bal("2018", "r", EU))
share = lambda p, r: V(p, "I", "rg", r, ENERGY) / V(p, "I", "g", ENERGY) * 100
ck(19, "36.1", share(A, ME)); ck(19, "27.3", share(B, ME)); ck(19, "22.0", share(A, RCA)); ck(19, "26.7", share(B, RCA)); ck(19, "24.9", like("E", "r", RCA))
gulf, fuel = nov("I", "rg", ME, ENERGY), nov("I", "g", ENERGY)
ck(19, "38.8", gulf[1] / fuel[1] * 100)
H = {k: [float(x) if x else None for x in r[1:]] for k, r in pack("T15b_hk_anatomy_like_for_like").items() if k}
onward, trips, own, gap, line = (H[k] for k in ("onward_to_third_countries_23pct", "round_trips_to_Mainland_23pct", "hk_own_use", "hk_gap", "reported_exports_to_HK"))
ck(21, "448.1", V(B, "E", "p", HK)); ck(21, "148.8", V(B, "E", "p", HK) - V(A, "E", "p", HK)); ck(21, "140.2", trips[1]); ck(21, "122.2", gap[1]); ck(21, "51.3", trips[2]); ck(21, "34.5", trips[4]); ck(21, "65.7", gap[2]); ck(21, "44.2", gap[4]); ck(21, "17.3", onward[3]); ck(21, "122.9", onward[1])
ck(25, "1,068.2", x5 - m5)

# ------------------------------------------------------------------ sections 1 and 2
ck(33, "1,160.1", x6 - m6); ck(33, "23.4", pct(x5, x6)); ck(33, "30.2", pct(m5, m6)); ck(39, "8.6", pct(x5 - m5, x6 - m6))
ck(86, "4,212.5", x6); ck(86, "3,052.4", m6); ck(86, "27.5", (x6 - m6) / x6 * 100); ck(86, "31.3", (x5 - m5) / x5 * 100)
ck(117, "225.8", V(FULL, "E", "w") - V("2022", "E", "w")); ck(117, "342.2", bal(FULL, "w") - bal("2022", "w")); ck(133, "1,045.0", V("2022", "E", "w") - V("2019", "E", "w"))
ck(139, "83.2", like("E", "g", EV)); ck(139, "18", 100 - (1 + like("E", "g", EV) / 100) / 2.23 * 100)
ck(143, "1.234", x6 / x5); ck(145, "20.0", bal(FULL, "w") - (x6 - m6)); ck(145, "111.9", bal(FULL, "w") - (x5 - m5))

# ------------------------------------------------------------------ section 3
amer, world = nov("E", "p", US), nov("E", "w")
ck(157, "14.5", like("E", "p", US)); ck(157, "11.3", V(A, "E", "p", US) / x5 * 100); ck(157, "10.5", V(B, "E", "p", US) / x6 * 100); ck(157, "40.3", pct(*amer)); ck(157, "30.2", pct(*world))
F = pack("F03_shares_reported_vs_adjusted")
ck(184, "11.6", float(F["United States HK-adjusted 23%"][-2])); ck(184, "10.8", float(F["United States HK-adjusted 23%"][-1])); ck(184, "19.6", float(F["ASEAN HK-adjusted 23%"][-1])); ck(184, "14.6", float(F["EU-27 HK-adjusted 23%"][-1]))


def spread(p, f, leave=()):
    """Herfindahl index and the share of the ten largest partners."""
    v = sorted(x for k, x in list(T.items()) if k[:3] == (p, f, "p") and k[3] not in leave)
    return sum((x / sum(v) * 100) ** 2 for x in v), sum(v[-10:]) / sum(v) * 100


for p, a, b in (("2018", "662.6", "58.4"), (FULL, "372.3", "48.2"), (B, "399.3", "51.0")):
    ck(188, a, spread(p, "E")[0], p); ck(188, b, spread(p, "E")[1], p)
ck(188, "374.3", spread(A, "E")[0])
C = {r[0]: [float(x) if x else None for x in r[1:]] for r in list(csv.reader(open("datapack_v2/O_census_us_imports_monthly.csv")))[1:]}
CHINA, VIETNAM, MEXICO, THAILAND, MALAYSIA, INDIA = range(6)        # columns of the Census file
census = lambda y, c, last=10: sum(C[f"{y}-{i:02d}"][c] for i in range(1, last + 1)) / 1000
month = lambda c, i: pct(C[f"2025-{i:02d}"][c], C[f"2026-{i:02d}"][c])
ck(192, "308.7", census(2025, CHINA, 12)); ck(192, "247.8", census(2026, CHINA)); ck(192, "7.2", -pct(census(2025, CHINA), census(2026, CHINA))); ck(192, "49.6", -month(CHINA, 1)); ck(192, "21.9", -month(CHINA, 4)); ck(192, "36.4", month(CHINA, 10))
ck(194, "146.8", V("2026ten", "E", "p", US) - census(2026, CHINA)); ck(194, "85.2", V("2025ten", "E", "p", US) - census(2025, CHINA)); ck(194, "111.3", round(V(FULL, "E", "p", US), 1) - round(census(2025, CHINA, 12), 1), "from the two printed figures")
for g, a, b in ((ELEC, "119.4", "96.3"), (MACH, "114.4", "81.9"), (FURN, "74.2", "65.3"), (TEXT_, "69.6", "61.5")):
    ck(198, a, V("2018", "E", "pg", US, g), g); ck(198, b, V(FULL, "E", "pg", US, g), g)
ck(204, "442.0", V(B, "E", "p", US)); ck(204, "49.7", like("E", "p", HK)); ck(204, "47.4", amer[1]); ck(204, "44.6", nov("E", "p", HK)[1]); ck(204, "237.9", V(B, "E", "p", "Vietnam")); ck(204, "46.3", like("E", "p", KOREA))
ck(231, "104.7", onward[0]); ck(231, "122.9", onward[1]); ck(231, "79", trips[4] + gap[4])
for c, v in (("Philippines", "30.5"), ("India", "25.7"), ("Brazil", "24.1"), ("Indonesia", "20.1"), ("Japan", "8.7"), ("Netherlands", "11.6"), ("Mexico", "11.7"), (US, "14.5")):
    ck(233, v, like("E", "p", c), c)
ck(233, "19.6", -like("E", "p", "United Arab Emirates")); ck(237, "11.0", amer[1] / world[1] * 100); ck(237, "10.2", amer[0] / world[0] * 100)

# ------------------------------------------------------------------ section 4: BEA, balance-of-payments basis
try:
    import openpyxl
    wb = openpyxl.load_workbook(TRADE_MONITOR, read_only=True, data_only=True)
    sheets = [[list(r) for r in wb[s].iter_rows(values_only=True)] for s in ("Data Country Goods Exp", "Data Country Goods Imp")]

    def usa(country, year, last=4):
        """American goods balance with one country over the first quarters of a year, US$ bn."""
        out = []
        for s in sheets:
            c = [str(x).strip() for x in s[4]].index(country)
            out.append(sum(float(r[c]) for r in s if r[0] and str(r[0]) in {f"{year}Q{q}" for q in range(1, last + 1)}) / 1000)
        return out[0] - out[1]

    five = lambda y, last=4: sum(usa(c, y, last) for c in ("Vietnam", "Mexico", "Thailand", "Malaysia", "India"))
    for v, a in (("215.2", usa("China", 2025) - usa("China", 2018)), ("352.3", five(2018) - five(2025)), ("131.8", usa("Taiwan", 2018) - usa("Taiwan", 2025))):
        ck(13, v, a); ck(247, v, a); ck(342, v, a)
    for v, a in (("417.3", usa("China", 2018)), ("202.0", usa("China", 2025)), ("189.9", five(2018)), ("542.2", five(2025)), ("14.6", usa("Taiwan", 2018)), ("146.4", usa("Taiwan", 2025)), ("130.7", usa("China", 2026, 3)),
                 ("160.6", usa("China", 2025, 3)), ("538.8", five(2026, 3)), ("398.5", five(2025, 3)), ("170.7", usa("Taiwan", 2026, 3)), ("94.2", usa("Taiwan", 2025, 3))):
        ck(247, v, -a)
except (ImportError, FileNotFoundError, KeyError) as e:
    print("BEA figures not checked:", e)
for c, v in ((VIETNAM, "52.6"), (THAILAND, "67.8"), (MALAYSIA, "52.4")):
    ck(290, v, pct(census(2025, c), census(2026, c)))
for c, v in (("Vietnam", "32.8"), ("Thailand", "40.3"), ("Malaysia", "43.7")):
    ck(290, v, like("E", "p", c), c)
ck(290, "241.5", census(2026, VIETNAM)); ck(290, "36.7", C["2026-10"][VIETNAM] / 1000); ck(290, "32.8", C["2026-10"][CHINA] / 1000); ck(336, "1.7", -pct(census(2025, INDIA), census(2026, INDIA))); ck(336, "25.7", like("E", "p", "India"))

# ------------------------------------------------------------------ section 5
ck(350, "39.6", like("E", "g", ELEC)); ck(350, "1,279.5", V(B, "E", "g", ELEC)); ck(350, "45.4", change("E", ELEC) / dx * 100); ck(350, "799.5", dx); ck(350, "29.3", like("E", "g", MACH)); ck(350, "22.8", change("E", MACH) / dx * 100)
ck(350, "21.0", like("E", "g", CHEM)); ck(350, "1.0", like("E", "g", FURN)); ck(350, "5.2", like("E", "g", TEXT_)); ck(350, "6.5", -like("E", "g", NODETAIL))
ck(371, "52.9", pct(V("2018", "E", "g", ELEC), V(FULL, "E", "g", ELEC))); ck(371, "35.6", pct(V("2018", "E", "g", MACH), V(FULL, "E", "g", MACH))); ck(375, "376.6", V("2015", "E", "g", TEXT_)); ck(375, "438.7", V("2022", "E", "g", TEXT_)); ck(375, "250.0", V("2015", "E", "g", FURN)); ck(375, "331.5", V(FULL, "E", "g", FURN))
plug = lambda p, *k: T[(p, "E") + k + ("870360",)] + T[(p, "E") + k + ("870370",)]
ck(379, "53.7", V(B, "E", "c", "870380")); ck(379, "64.1", like("E", "c", "870380")); ck(379, "40.8", plug(B, "c")); ck(379, "116.3", pct(plug(A, "c"), plug(B, "c"))); ck(379, "22.4", plug(FULL, "c")); ck(379, "83.2", like("E", "g", EV))
for r, v in ((EU, "26.5"), (LAT, "12.5"), ("UK & other Europe", "10.0"), (US, "0.2")):
    ck(404, v, V(B, "E", "rg", r, EV), r)
for c, a, b in (("Belgium", "20.4", "29.1"), ("Germany", "29.3", "34.4"), ("Spain", "53.2", "54.7"), ("Italy", "63.7", "73.8")):
    for p, v in ((A, a), (B, b)):
        ck(408, v, plug(p, "pc", c) / V(p, "E", "pg", c, EV) * 100, c)
ck(410, "1.9", nov("E", "rc", EU, "870360")[1]); ck(410, "0.4", nov("E", "rc", EU, "870360")[0]); ck(410, "63.3", -like("E", "pg", "Mexico", EV)); ck(410, "1.0", V(B, "E", "pg", "Mexico", EV)); ck(410, "3.7", V(B, "E", "pg", "Thailand", EV))
ck(416, "104.6", V(A, "E", "c", "98")); ck(416, "94.8", V(B, "E", "c", "98")); ck(416, "25.4", V(A, "E", "rg", EU, NODETAIL)); ck(416, "15.2", V(B, "E", "rg", EU, NODETAIL)); ck(416, "40", -like("E", "rg", EU, NODETAIL)); ck(416, "38.5", pct(*nov("E", "pc", US, "98")))
for c, a, b in ((US, "14.9", "12.8"), ("France", "3.5", "1.2"), ("Russia", "3.0", "9.3")):
    ck(416, a, V(A, "E", "pc", c, "98"), c); ck(416, b, V(B, "E", "pc", c, "98"), c)

# ------------------------------------------------------------------ section 6
grew = lambda f, g: V(FULL, f, "g", g) - V("2018", f, "g", g)
bill = V(FULL, "I", "w") - V("2018", "I", "w")
ck(424, "53.3", -grew("I", VEH)); ck(424, "20.2", -grew("I", FURN) - grew("I", TEXT_)); ck(424, "140.3", shift(CHEM)); ck(424, "92", sum(grew("I", g) for g in (ENERGY, ORES, FOOD, ELEC)) / bill * 100)
ck(424, "454.3", bill); ck(424, "1,283.5", V(FULL, "E", "w") - V("2018", "E", "w")); ck(424, "51.6", pct(V("2018", "E", "w"), V(FULL, "E", "w"))); ck(424, "181", bal("2018", "w") * (V(FULL, "E", "w") / V("2018", "E", "w") - 1)); ck(424, "829.2", bal(FULL, "w") - bal("2018", "w"))
for c, a, b in (("87", "79.9", "40.4"), ("88", "30.5", "18.0")):
    ck(428, a, V("2018", "I", "c", c), c); ck(428, b, V(FULL, "I", "c", c), c)
ck(428, "20.8", -like("I", "g", VEH)); ck(428, "43.7", V(B, "I", "g", VEH)); ck(449, "535.7", V("2022", "I", "g", ENERGY)); ck(449, "222.8", V("2022", "I", "g", FOOD))
ck(455, "273.8", shift(VEH) + shift(EV)); ck(455, "54.1", -grew("I", VEH) - grew("I", EV)); ck(455, "12.5", V("2018", "I", "c", "88") - V(FULL, "I", "c", "88"))
for g, v in ((ORES, "139.8"), (ENERGY, "90.1"), (FOOD, "48.4"), (GOLD, "14.7")):
    ck(455, v, -shift(g), g)
ck(476, "276.8", bal(FULL, "g", VEH) + bal(FULL, "g", EV)); ck(476, "131.3", bal(FULL, "g", CHEM)); ck(480, "145.0", grew("E", CHEM)); ck(480, "4.7", grew("I", CHEM)); ck(480, "120.0", bal(A, "g", CHEM)); ck(480, "178.8", bal(B, "g", CHEM))
fell = lambda r: V("2018", "I", "rg", r, VEH) - V(FULL, "I", "rg", r, VEH)
ck(480, "49.8", V("2018", "I", "rg", EU, VEH)); ck(480, "28.5", V(FULL, "I", "rg", EU, VEH)); ck(480, "25.9", V(A, "I", "rg", EU, VEH)); ck(480, "20.9", V(B, "I", "rg", EU, VEH)); ck(480, "15.0", fell(US)); ck(480, "10.4", fell(JK)); ck(480, "129.5", -bal("2018", "r", JK)); ck(480, "50.5", -bal(FULL, "r", JK)); ck(480, "144.2", -bal(B, "r", JK))
inputs = lambda p: sum(V(p, "I", "g", g) for g in (ENERGY, ORES, FOOD))
other = lambda p: sum(V(p, "I", "g", g) for g in (VEH, EV, CHEM, TEXT_, FURN, NODETAIL))
for p, a, b in (("2018", "635.4", "500.9"), (FULL, "949.9", "426.6"), (A, "859.6", "387.6"), (B, "984.3", "397.3")):
    ck(484, a, inputs(p), p); ck(484, b, other(p), p)
ck(488, "42.7", like("I", "g", MACH)); ck(490, "74.3", other("2018") - other(FULL))

# ------------------------------------------------------------------ section 7
ck(494, "76.1", (change("I", ELEC) + change("I", GOLD) + change("I", MACH)) / dm * 100); ck(498, "135.6", change("I", GOLD)); ck(498, "126.7", change("I", MACH)); ck(498, "169.3", dm - change("I", ELEC) - change("I", GOLD) - change("I", MACH))
origin = lambda c: (V(B, "I", "p", c) - V(A, "I", "p", c)) / dm * 100
ck(498, "19.4", origin(KOREA)); ck(498, "13.2", origin(REIMP)); ck(498, "9.0", origin("Switzerland")); ck(498, "6.8", origin("Australia"))
core = lambda p: V(p, "I", "w") - V(p, "I", "g", GOLD) - V(p, "I", "p", REIMP) + V(p, "I", "pg", REIMP, GOLD)
ck(535, "22.8", pct(core(A), core(B))); ck(535, "2,138.8", core(A)); ck(535, "2,626.3", core(B)); ck(535, "0.9", like("I", "g", FURN)); ck(535, "7.5", like("I", "g", FOOD))
P = {r[0]: sum(float(x) for x in r[1:4]) / 3 for r in list(csv.reader(open("datapack_v2/O_gold_spot_monthly.csv")))[1:]}     # mean of high, low and close
price = lambda y: sum(P[f"{y}-{i:02d}"] for i in range(1, 12)) / 11
tonnes = lambda usd, per_ounce: usd * 1e9 / per_ounce / 32150.7
g5, g6 = V(A, "I", "g", GOLD), V(B, "I", "g", GOLD)
ck(539, "94.6", g5); ck(539, "230.2", g6); ck(539, "3,378", price(2025)); ck(539, "4,409", price(2026)); ck(539, "30.5", pct(price(2025), price(2026))); ck(539, "871", tonnes(g5, price(2025))); ck(539, "1,624", tonnes(g6, price(2026))); ck(539, "86", pct(tonnes(g5, price(2025)), tonnes(g6, price(2026)))); ck(539, "28.9", g5 * (price(2026) / price(2025) - 1))
for c, a, b in (("Switzerland", "87.6", "25.2"), (HK, "51.5", "23.2"), ("Australia", "38.2", "8.2"), (REIMP, "9.7", "0.7")):
    ck(539, a, V(B, "I", "pg", c, GOLD), c); ck(539, b, V(A, "I", "pg", c, GOLD), c)
bars = nov("I", "g", GOLD)
ck(543, "21.0", bars[1]); ck(543, "3,734", P["2026-11"]); ck(543, "4,936", P["2026-01"]); ck(543, "175", tonnes(bars[1], P["2026-11"])); ck(543, "61", tonnes(bars[0], P["2025-11"]))
ck(571, "225.0", exgold(B) - exgold(A))
for p, v in (("2022", "4.0"), (FULL, "26.0"), (B, "22.3")):
    ck(573, v, V(p, "I", "pg", HK, GOLD) / V(p, "I", "g", GOLD) * 100, p)

# ------------------------------------------------------------------ section 8
ck(589, "48.9", like("I", "g", ELEC)); ck(589, "916.8", V(A, "E", "g", ELEC)); ck(589, "564.7", V(A, "I", "g", ELEC)); ck(589, "840.7", V(B, "I", "g", ELEC)); ck(589, "352.1", bal(A, "g", ELEC)); ck(589, "438.8", bal(B, "g", ELEC))
both = lambda p, k, n: [sum(V(p, f, k, n, g) for g in (ELEC, MACH)) for f in "EI"]
ck(611, "123.0", both(A, "pg", KOREA)[1]); ck(611, "258.1", both(B, "pg", KOREA)[1]); ck(611, "61.4", both(A, "pg", KOREA)[1] - both(A, "pg", KOREA)[0]); ck(611, "147.1", both(B, "pg", KOREA)[1] - both(B, "pg", KOREA)[0])
ck(611, "305.8", V(B, "I", "p", KOREA)); ck(611, "187.1", V(FULL, "I", "p", KOREA)); ck(611, "270.6", V(B, "I", "p", "Taiwan")); ck(611, "37.6", -bal(A, "p", KOREA)); ck(611, "114.6", -bal(B, "p", KOREA)); ck(611, "35.1", nov("I", "p", KOREA)[1])
surplus = lambda p, r: both(p, "rg", r)[0] - both(p, "rg", r)[1]
ck(613, "5.4", -surplus("2018", "ASEAN")); ck(613, "142.4", surplus(FULL, "ASEAN")); ck(613, "209.7", surplus(B, "ASEAN")); ck(613, "64.8", -surplus("2023", JK)); ck(613, "191.8", -surplus(B, JK))
for row, a, b, c, d in ((gap, "56.5", "122.2", None, "44.2"), (trips, "88.8", "140.2", "57.8", "34.5"), (onward, "104.7", "122.9", "17.3", "12.2"), (own, "49.3", "62.8", "27.5", "9.1")):
    ck(623, a, row[0]); ck(623, b, row[1]); ck(623, d, row[4])
    if c:
        ck(623, c, row[3])
ck(643, "262.4", trips[1] + gap[1]); ck(643, "58.6", (trips[1] + gap[1]) / line[1] * 100)
moved = collections.defaultdict(float)
for r in csv.DictReader(open("datapack_v2/base/hk_partners.csv", encoding="utf-8-sig")):
    moved[r["period"], r["region"]] += float(r["moved"])
more = lambda r: moved[B, r] - moved[A, r]
ck(647, "18.1", onward[2]); ck(647, "8.7", more("ASEAN")); ck(647, "3.8", more("Taiwan")); ck(647, "2.2", more(ME)); ck(647, "10.9", moved[B, US]); ck(647, "28.7", moved["2018", US]); ck(647, "17.7", moved[B, EU])
yearly = pack("T15_hk_anatomy")
ck(647, "114.8", float(yearly["2025"][4])); ck(647, "137.4", float(yearly["2018"][4]))
ck(649, "3,324.1", x5 - trips[0]); ck(649, "4,072.3", x6 - trips[1]); ck(649, "22.5", pct(x5 - trips[0], x6 - trips[1])); ck(651, "35.8", H["hk_gap_ex_gold"][0]); ck(651, "97.9", H["hk_gap_ex_gold"][1]); ck(653, "31.7", onward[2] + own[2])
again = pack("X_reimports_by_chapter")["85"]
ck(653, "42", pct(float(again[6]), float(again[7])))

# ------------------------------------------------------------------ section 9
fuel_r = lambda p, r: V(p, "I", "rg", r, ENERGY)
fuel_p = lambda p, c: V(p, "I", "pg", c, ENERGY)
ck(659, "36.1", share(A, ME)); ck(659, "27.3", share(B, ME)); ck(659, "38.8", gulf[1] / fuel[1] * 100); ck(665, "61.3", fuel[1]); ck(665, "65.5", pct(*fuel)); ck(665, "447.5", V(B, "I", "g", ENERGY)); ck(665, "401.6", V(A, "I", "g", ENERGY)); ck(665, "11.4", like("I", "g", ENERGY))
ck(669, "42.3", share("2022", ME)); ck(669, "15.9", -pct(fuel_r(A, ME), fuel_r(B, ME))); ck(669, "35.4", pct(fuel_r(A, RCA), fuel_r(B, RCA))); ck(669, "2.5", fuel_r(B, ME) - fuel_r(B, RCA))
for r, a, b in ((ME, "145.2", "122.1"), (RCA, "88.3", "119.6"), (LAT, "33.2", "49.4"), (CAN, "27.2", "40.7")):
    ck(669, a, fuel_r(A, r), r); ck(669, b, fuel_r(B, r), r)
ck(691, "226.9", fuel_r("2022", ME)); ck(691, "57.8", fuel_r("2018", RCA)); ck(691, "15", share("2022", ME) - share(B, ME))
for c, a, b, g in (("Russia", "71.5", "99.5", "39.2"), ("Brazil", "22.7", "37.5", "65.5"), ("Indonesia", "20.1", "33.9", "68.5")):
    ck(695, a, fuel_p(A, c), c); ck(695, b, fuel_p(B, c), c); ck(695, g, pct(fuel_p(A, c), fuel_p(B, c)), c)
for c, g in (("Qatar", "46.9"), ("Iraq", "33.5"), ("Malaysia", "32.0"), ("Oman", "23.9"), ("Kuwait", "20.7"), ("United Arab Emirates", "14.9")):
    ck(695, g, -pct(fuel_p(A, c), fuel_p(B, c)), c)
ck(695, "12.7", pct(fuel_p(A, "Saudi Arabia"), fuel_p(B, "Saudi Arabia")))
ck(697, "23.8", gulf[1]); ck(697, "34.2", gulf[0] / fuel[0] * 100); ck(697, "91.7", pct(*nov("I", "pg", "Russia", ENERGY))); ck(697, "32.1", -pct(*nov("I", "rg", "ASEAN", ENERGY)))
for c, a, b in (("Saudi Arabia", "10.4", "4.0"), ("Iraq", "5.6", "2.2"), ("United Arab Emirates", "3.6", "2.1")):
    ck(697, a, nov("I", "pg", c, ENERGY)[1], c); ck(697, b, nov("I", "pg", c, ENERGY)[0], c)
ck(699, "36.0", (fuel_r(FULL, ME) - fuel_r(A, ME)) / (V(FULL, "I", "g", ENERGY) - V(A, "I", "g", ENERGY)) * 100)
ck(701, "35.4", fuel_p(A, "Malaysia")); ck(701, "24.1", fuel_p(B, "Malaysia")); ck(701, "0.9", V(B, "I", "p", "Iran"))
ck(703, "7.5", like("I", "g", FOOD)); ck(703, "195.1", V(B, "I", "g", FOOD)); ck(703, "68.8", V(B, "I", "rg", LAT, FOOD)); ck(703, "41.1", V(B, "I", "rg", "ASEAN", FOOD)); ck(703, "13.5", V(B, "I", "rg", US, FOOD)); ck(703, "14.7", V(A, "I", "rg", US, FOOD))
ck(707, "24.9", like("E", "r", RCA)); ck(707, "32.5", like("E", "p", "Russia")); ck(707, "172.4", V(A, "E", "r", RCA)); ck(707, "215.3", V(B, "E", "r", RCA))
for p, v in (("2023", "185.7"), ("2024", "195.8"), (FULL, "192.9")):
    ck(707, v, V(p, "E", "r", RCA), p)
ck(709, "62.4", pct(*nov("I", "r", ME))); ck(709, "5.1", nov("I", "r", ME)[1] - nov("E", "r", ME)[1]); ck(715, "48.9", pct(fuel_r(A, LAT), fuel_r(B, LAT)))

# ------------------------------------------------------------------ sections 10, 11 and Appendix A
ck(745, "15.7", -bal("2023", "r", JK)); ck(786, "28.8", -bal("2018", "p", "Germany")); ck(786, "25.4", bal(FULL, "p", "Germany")); ck(786, "47.0", bal(B, "p", "Germany")); ck(786, "106.3", V("2018", "I", "p", "Germany")); ck(786, "92.8", V(FULL, "I", "p", "Germany")); ck(786, "83.9", V(A, "I", "p", "Germany")); ck(786, "83.8", V(B, "I", "p", "Germany")); ck(786, "21.9", like("E", "p", "Germany"))
ck(786, "17.9", like("E", "r", EU)); ck(786, "4.9", like("I", "r", EU)); ck(786, "241.4", V(A, "I", "r", EU)); ck(786, "253.2", V(B, "I", "r", EU)); ck(794, "37.5", pct(bal(A, "r", "ASEAN"), bal(B, "r", "ASEAN"))); ck(794, "29.7", pct(bal(A, "r", EU), bal(B, "r", EU)))
ck(827, "536.5", sum(shift(g) for g in (VEH, EV, CHEM, FURN, TEXT_))); ck(832, "205.6", V(B, "I", "p", REIMP)); ck(832, "83.5", like("I", "p", REIMP)); ck(836, "299.5", bal(B, "r", US)); ck(836, "280.3", bal(FULL, "r", US)); ck(838, "0.5", V("2015", "E", "c", "98")); ck(838, "114.3", V(FULL, "E", "c", "98")); ck(838, "9.3", -like("E", "c", "98"))
ck(839, "80.4", -bal("2022", "r", ME)); ck(839, "44.9", bal(B, "r", ME)); ck(841, "395.4", spread(A, "I", {REIMP})[0]); ck(841, "453.0", spread(B, "I", {REIMP})[0]); ck(851, "11.0", amer[1] / world[1] * 100); ck(851, "10.2", amer[0] / world[0] * 100)
for r, v in ((US, "14.2"), (EU, "17.4"), ("ASEAN", "32.0")):
    ck(1026, v, pct(V(A, "E", "r", r) + moved[A, r], V(B, "E", "r", r) + moved[B, r]), r)

print(f"{done} figures recomputed; wrong {len(wrong)}; not in the named line {len(absent)}")
for x in wrong:
    print("  WRONG line %d: printed %s, data give %s %s" % x)
for x in absent:
    print("  NOT THERE line %d: %s %s" % x)
sys.exit(1 if wrong or absent else 0)
