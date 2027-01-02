#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_tables_chinatrade_v2.py - writes the essay's GACC and C&SD tables from the data pack, so that no table cell is typed by hand.

    python3 -I -B make_tables_chinatrade_v2.py              # datapack_v2 -> ChinaTrade_TABLES_V2.md (January-November)
    python3 -I -B make_tables_chinatrade_v2.py --check-v1   # datapack -> V1's tables, compared cell by cell with the V1 essay

Tables 2 to 18 and 22 (in Table 6, Block B comes from datapack_v2/O_census_us_imports_monthly.csv and Block C from the US Trade Data folder;
in Table 12 the gold price comes from datapack_v2/O_gold_spot_monthly.csv), in V1's layout, row order rules and number
format. Tables 1, 19, 20 and 21 are text and are not written here. New against V1, because Hong Kong now has its 2025 comparator:
the Jan-Nov 2025 values in Table 13, a Jan-Nov 2025 row in Table 15 and a Jan-Nov 2025 block in Table 22. Table 4 keeps V1's ten
columns: an eleventh, for growth after the Hong Kong adjustment, fails the width checker (T04_exports_by_region has the figures,
column adj23_yoy_YTD_pct, for the text). Anything the pack cannot supply is printed between the marks ‹ and ›: replace it, then
check that no ‹ is left. Checked on 2 January 2027: from V1's pack it writes V1's tables, with three differences of 0.1 that are
rounding slips in V1 (plug-in share of electric cars 42.3, unrounded 42.4; Latin America's change −5.6, unrounded −5.7; gold price
effect 30.7, unrounded 30.8).
"""
import csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
V1 = "--check-v1" in sys.argv
PACK = os.path.join(HERE, "datapack" if V1 else "datapack_v2")
W, LONG = ("Jan–Oct", "January–October") if V1 else ("Jan–Nov", "January–November")
ESSAY1 = os.path.join(HERE, "ChinaTrade_Essay_V1_20261207.md")
BEA = os.path.join(HERE, "..", "..", "US Trade Data", "data", "trade_by_country_nsa_quarterly.csv")
OUT = os.path.join(HERE, "datapack_v2")          # the two files from outside GACC and C&SD, O_*.csv, are kept here for both runs
Y5, Y6 = "2025YTD", "2026YTD"; MONTHS = 10 if V1 else 11
NAMES = {"Electrical & electronics": "Electrical and electronics", "Machinery & instruments": "Machinery and instruments",
         "Gold (HS 7108)": "Gold, HS 7108", "Electric cars (BEV & PHEV)": "Electric cars, plug-in hybrid and battery-electric",
         "China (re-imports)": "China, re-imports", "Congo, Dem. Rep.": "DR Congo", "World ex US": "World excluding the United States",
         "World excl. US": "World excluding the United States"}
SHORT = {"Electrical & electronics": "electronics", "Machinery & instruments": "machinery", "Gold (HS 7108)": "gold",
         "Chemicals, plastics & rubber": "chemicals", "Textiles, apparel, footwear & leather": "textiles", "Energy": "energy"}


def norm(s):
    return s.replace("JO26", "2026YTD").replace("2025JO", Y5).replace("2026JO", Y6).replace("_JO", "_YTD")


def lab(s):
    return NAMES.get(s, s).replace(" & ", " and ")


def load(name):
    """{row label: {column: value}} in file order; the row label is the first column."""
    fn = name if os.path.exists(os.path.join(PACK, name + ".csv")) else name.replace("_YTD", "_JO")
    rows = list(csv.reader(open(os.path.join(PACK, fn + ".csv"), encoding="utf-8-sig", newline="")))
    hdr = [norm(h) for h in rows[0]]; out = {}
    for r in rows[1:]:
        d = {}
        for h, c in zip(hdr[1:], r[1:]):
            try:
                d[h] = float(c)
            except ValueError:
                d[h] = None if c == "" else norm(c)
        out[norm(r[0])] = d
    return out


def v1_table(no):
    """The lines of V1's table: title, rows, source line."""
    md = open(ESSAY1, encoding="utf-8").read().split("\n"); i = [k for k, l in enumerate(md) if l.startswith("Table:")][no - 1]; j = i
    while not md[j].startswith("Source:"):
        j += 1
    return md[i:j + 1]


def src(no):
    """V1's source line with the months changed and nothing else."""
    return v1_table(no)[-1][len("Source:"):].strip().replace("January–October", LONG).replace("Jan–Oct", W)


def n(v, plus=False, dec=1):
    if v is None:
        return "—"
    s = f"{abs(v):,.{dec}f}"
    zero = not s.strip("0.,")
    return ("−" if v < 0 and not zero else "+" if plus and not zero else "") + s


def row(*c):
    return "| " + " | ".join(str(x) for x in c) + " |"


def block(no, title, hdr, body, source):
    return no, [f"Table: {title}", row(*hdr), "|" + "---|" * len(hdr)] + body + [f"Source: {source}"]


def bold(t, k):
    return f"| **{t}** |" + " |" * (k - 1)


def moves(up, down, k=None):
    """'ASEAN +191; ...' from the phases file: the largest rises, then the largest fall if there is one."""
    short = lambda s: re.sub(r"^(.*?) ([+-]\d+)$", lambda m: f"{SHORT.get(m.group(1), lab(m.group(1)))} {m.group(2).replace('-', '−')}", s)
    items = [short(x) for x in up.split("; ")]
    if k:
        items += [short(x) for x in down.split("; ") if re.search(r" -[1-9]", x)][-k:]
    s = "; ".join(items)
    return s[0].upper() + s[1:]


def tables():
    out = []
    G = "GACC (2026a), through the folder workbooks"; CALC = "this essay's calculations"
    t2, t15 = load("T02_aggregate"), load("T15_hk_anatomy")
    years = [str(y) for y in range(2015, 2026)]; per = years + [Y5, Y6]
    pl = lambda p: {Y5: f"{W} 2025", Y6: f"{W} 2026"}.get(p, p)
    # 2
    note = {"2018": "Trough of the balance", "2025": "Record full year", Y5: "Revised; first release 964.8" if V1 else "Revised; first release 1,076",
            Y6: f"Like-for-like; balance {n((t2[Y6]['balance'] / t2[Y5]['balance'] - 1) * 100, True)}%"}
    b = [bold(f"Panel A. Annual and {LONG} totals", 8)]
    for p in per:
        r = t2[p]; yo = (None, None) if p in ("2015", Y5) else (r["exports_yoy_pct"], r["imports_yoy_pct"])
        b.append(row(pl(p), n(r["exports"]), n(r["imports"]), n(r["balance"]), n(yo[0]), n(yo[1]), n(r["surplus_pct_of_exports"]), note.get(p, "")).replace("|  |", "| |"))
    b += [bold(f"Panel B. {LONG} 2026 export growth, split", 8), row("Growth in US dollars", "", "", "", n(t2[Y6]["exports_yoy_pct"]), "", "", "GACC, like-for-like").replace("  ", " ")]
    srcb = src(2)
    if not V1:
        yuan, price = 18.1, 9.4; tot = t2[Y6]["exports"] / t2[Y5]["exports"]; fx = tot / (1 + yuan / 100); vol = tot / fx / (1 + price / 100)
        srcb = re.sub(r"Panel B: .*$", f"Panel B: currency × price × volume = {fx:.4f} × {1 + price / 100:.3f} × {vol:.3f} = {tot:.3f}.", srcb)
        b += [row("Growth in yuan", "", "", "", n(yuan), "", "", "GACC release of 8 December 2026").replace("  ", " "),
              row("Currency", "", "", "", f"{(fx - 1) * 100:.2f}", "", "", f"GACC dollar-to-yuan ratio {fx:.4f}; spot appreciation 6.0%").replace("  ", " "),
              row("Price of manufactured exports", "", "", "", f"‹{price}: V1's figure; look for a later one›", "", "", "Global Trade Alert, twelve months to September 2026").replace("  ", " "),
              row("Volume, residual", "", "", "", f"‹{(vol - 1) * 100:.1f}: follows from the line above›", "", "", "Estimate; Global Trade Alert volume index 7.9").replace("  ", " ")]
    out.append(block(2, "China's Merchandise Trade, 2015–2026: Exports, Imports, Balance and Ratios",
                     ["Period", "Exports, US$ bn", "Imports, US$ bn", "Balance, US$ bn", "Exports, y/y %", "Imports, y/y %", "Balance, % of exports", "Note"], b, srcb))
    # 3: the last row only
    t3 = load("T03_phases"); r = t3[[k for k in t3 if k.startswith("2026")][0]]
    b = [l for l in v1_table(3) if l.startswith("|")][2:6] + [row("2026 surge", f"{W} 2026 on {W} 2025", n(r["exports_cagr_pct"]), n(r["imports_cagr_pct"]), n(r["d_balance"], True), n(r["balance_end"]),
         moves(r["export_regions_up"], r["export_regions_down"], 1), moves(r["export_groups_up"], ""), moves(r["import_groups_up"], ""))]
    out.append(block(3, "Five Phases of the Trade Cycle, 2015–2026", ["Phase", "Window", "Exports, % a year", "Imports, % a year", "Change in balance, US$ bn", "Balance at end, US$ bn",
                     "Export regions: largest moves", "Export goods: largest moves", "Import goods: largest moves"], b, src(3)))
    # 4
    t4 = load("T04_exports_by_region"); b = []
    order = ["United States", "EU-27", "UK & other Europe", "ASEAN", "South & other Asia", "Middle East", "Africa", "Japan & South Korea", "Taiwan", "Latin America & Caribbean",
             "Canada & Oceania", "Russia & Central Asia", "Hong Kong & Macau", "RT", "SIX", "Total"]
    key = {"RT": [k for k in t4 if k.startswith("China re-imports")][0], "SIX": [k for k in t4 if "merging" in k][0]}
    for g in order:
        r = t4[key.get(g, g)]; name = {"RT": "Round trips to the Mainland (adjusted only)", "SIX": "Six emerging regions"}.get(g, lab(g))
        c = [None] * 7 if g == "RT" else [r["x_2018"], r["x_2025"], r["x_" + Y6], r["yoy_YTD_pct"], r["sh_2018"], r["sh_2025"], r["sh_" + Y6]]
        c += [r["adj23_sh_2018"], r["adj23_sh_" + Y6]]
        b.append(row(name, *[n(x) for x in c]))
    h = ["Region", "2018, US$ bn", "2025, US$ bn", f"{W} 2026, US$ bn", f"{W} growth, %", "Share 2018, %", "Share 2025, %", f"Share {W} 2026, %", "Adjusted share 2018, %", f"Adjusted share {W} 2026, %"]
    out.append(block(4, "Exports by Destination Region: Value and Share, Selected Years, with the Hong Kong Adjustment", h, b,
                     f"{G}; C&SD (2026), re-exports of Mainland-origin goods by destination; {CALC} at a 23% re-export margin (Section 3; Appendix A)."))
    # 5
    t5 = sorted(load("T05_top_destinations").items(), key=lambda x: x[1]["rank_" + Y6])[:20]
    b = [row(int(r["rank_" + Y6]), lab(p), n(r["2015"]), n(r["2018"]), n(r["2025"]), n(r[Y6]), n(r["yoy_YTD_pct"]), n(r["sh_" + Y6]), int(r["rank_2018"])) for p, r in t5]
    out.append(block(5, f"Top 20 Export Destinations, 2015, 2018, 2025 and {LONG} 2026", [f"Rank, {W} 2026", "Partner", "2015, US$ bn", "2018, US$ bn", "2025, US$ bn", f"{W} 2026, US$ bn",
                     f"{W} growth, %", f"Share {W} 2026, %", "Rank 2018"], b, f"{G}; {CALC} (Section 3). Growth is {LONG} 2026 on {LONG} 2025."))
    # 6
    t6 = load("T06_connectors"); b = [bold(f"Block A. China's side, GACC, US$ bn unless stated; same months are {LONG}", 6)]
    for p in ["Vietnam", "Thailand", "Malaysia", "India", "Mexico"]:
        r = t6[p]
        b += [row(p, "China's exports", *[n(r["x_" + q]) for q in ("2018", "2025", Y5, Y6)]), row(p, "China's imports", *[n(r["m_" + q]) for q in ("2018", "2025", Y5, Y6)]),
              row(p, "Electronics share of China's exports, %", n(r["sh_elec_2018"]), n(r["sh_elec_2025"]), "—", n(r["sh_elec_" + Y6]))]
    if not V1:
        b += blockb(t6) + blockc()
    out.append(block(6, "Connector Economies and the United States Mirror: China's Exports, Imports and Export Mix, 2018 against 2025", ["Partner", "Series", "2018", "2025", "Same months, 2025", "Same months, 2026"], b,
                     f"{G}; US Census Bureau (2026), via FRED; BEA (2026), international transactions by country, quarterly and not seasonally adjusted, to the third quarter of 2026; {CALC} (Section 4)." if not V1 else src(6)))
    # 7
    t7, t7b = load("T07_similarity_by_region"), load("T07b_similarity_by_partner"); cols = ["2015", "2018", "2022", "2024", "2025", Y5, Y6]
    wx = [k for k in t7 if k.lower().startswith("world")][0]
    b = [bold("Regions", 8)] + [row(lab(g) if g != wx else "World excluding the United States", *[n(t7[g][c]) for c in cols]) for g in ["EU-27", "UK & other Europe", "Canada & Oceania", "Japan & South Korea",
         "Middle East", "Latin America & Caribbean", "ASEAN", "Russia & Central Asia", "South & other Asia", "Africa", "Taiwan", "Hong Kong & Macau", wx]]
    b += [bold("Connector economies", 8)] + [row(p, *[n(t7b[p][c]) for c in cols]) for p in ["Vietnam", "Thailand", "Malaysia", "Indonesia", "Philippines", "Cambodia", "India", "Mexico"]]
    out.append(block(7, "Export-Basket Similarity with the United States Basket, by Region", ["Region or partner", "2015", "2018", "2022", "2024", "2025", f"{W} 2025", f"{W} 2026"], b, src(7)))
    # 8 and 10
    gh = ["Goods group", "2018, US$ bn", "2025, US$ bn", f"{W} 2025, US$ bn", f"{W} 2026, US$ bn", f"{W} growth, %", "Share of growth, %", "Share 2018, %", "Share 2025, %", f"Share {W} 2026, %"]
    for no, f, title, sline in ((8, "T08_exports_by_group", "Exports by Goods Group: Value and Share, Selected Years", src(8)), (10, "T10_imports_by_group", "Imports by Goods Group: Value and Share, Selected Years", src(10))):
        t = load(f); g = sorted([k for k in t if k != "Total"], key=lambda k: -t[k]["d_YTD"]) + ["Total"]
        b = [row(lab(k), *[n(t[k][c]) for c in ("v_2018", "v_2025", "v_" + Y5, "v_" + Y6, "yoy_YTD_pct", "contrib_pct_of_YTD_change", "sh_2018", "sh_2025", "sh_" + Y6)]) for k in g]
        out.append(block(no, title, gh, b, sline))
    # 9
    t9, ty, rg = load("T09_ev_exports_by_destination"), load("F06_ev_by_type"), load("F06_ev_by_region"); cols = ["2021", "2022", "2023", "2024", "2025", Y5, Y6]
    gr = lambda r: (r[Y6] / r[Y5] - 1) * 100
    allc = {c: sum(ty[k][c] for k in ty) for c in cols}; ph, be = ty["PHEV petrol (870360)"], ty["BEV (870380)"]
    b = [bold("By type", 10), row("Plug-in hybrid, HS 870360", *[n(ph[c]) for c in cols], n(gr(ph)), "—"), row("Battery-electric, HS 870380", *[n(be[c]) for c in cols], n(gr(be)), "—"),
         row("All electric cars", *[n(allc[c]) for c in cols], n(gr(allc)), n(ph[Y6] / allc[Y6] * 100)), row("EU-27", *[n(rg["EU-27"][c]) for c in cols], n(gr(rg["EU-27"])), "—"), bold("Twelve largest destinations", 10)]
    for p, r in sorted([x for x in t9.items() if x[0] != "Total"], key=lambda x: -x[1][Y6])[:12]:
        b.append(row(lab(p), *[n(r[c]) for c in cols], n(r["yoy_YTD_pct"]), n(r["phev_sh_" + Y6])))
    out.append(block(9, "Electric-Car Exports by Destination and Type, 2021–2026", ["Destination or type"] + [f"{y}, US$ bn" for y in range(2021, 2026)] + [f"{W} 2025, US$ bn", f"{W} 2026, US$ bn", f"{W} growth, %",
                     f"Plug-in hybrid share, {W} 2026, %"], b, src(9)))
    # 11
    t = load("T11_balance_change_by_group")
    b = [row(lab(k), *[n(t[k][c]) for c in ("B_2018", "B_2025", "dB", "dX", "dM", "B_" + Y5, "B_" + Y6, "dB_YTD")]) for k in ["Electrical & electronics", "Other vehicles & transport equipment", "Machinery & instruments",
         "Chemicals, plastics & rubber", "Unclassified & e-commerce", "Furniture, toys & other manufactures", "Metals & metal products", "Electric cars (BEV & PHEV)", "Textiles, apparel, footwear & leather", "Gold (HS 7108)",
         "Agri-food", "Energy", "Ores, minerals & other precious metals", "Total"]]
    out.append(block(11, "Change in the Trade Balance by Goods Group, 2018 to 2025", ["Goods group", "Balance 2018, US$ bn", "Balance 2025, US$ bn", "Change, 2018–2025", "Change in exports", "Change in imports",
                     f"Balance {W} 2025", f"Balance {W} 2026", f"Change, {W}"], b, src(11)))
    # 12
    t = load("T10_imports_by_group"); po = load("T12b_imports_YTD_by_partner"); five = lambda r, a, z: [n(r[a]), n(r[z]), n(r["d_YTD"]), n(r["yoy_YTD_pct"]), n(r["contrib_pct_of_YTD_change"])]
    g = sorted([k for k in t if k != "Total"], key=lambda k: -t[k]["d_YTD"]); b = [bold("By goods group", 8)]
    for k in g:
        extra = ("—", "—")
        if k.startswith("Gold"):
            p5, p6 = gold(); oz = lambda v, p_: f"{v * 1e9 / (p_ * 32150.7):,.0f}"
            extra = (n(t[k]["v_" + Y5] * (p6 / p5 - 1)), f"About {oz(t[k]['v_' + Y5], p5)} to about {oz(t[k]['v_' + Y6], p6)}"); goldnote = f"US${p5:,.0f} to US${p6:,.0f} an ounce, {n((p6 / p5 - 1) * 100, True)}%"
        b.append(row("Electric cars" if k.startswith("Electric cars") else lab(k), *five(t[k], "v_" + Y5, "v_" + Y6), *extra))
    b += [row("All imports", *five(t["Total"], "v_" + Y5, "v_" + Y6), "—", "—"), bold("By origin: largest increases", 8)]
    s = sorted([x for x in po.items() if x[0] != "Total"], key=lambda x: -x[1]["d_YTD"])
    b += [row(lab(p), *five(r, Y5, Y6), "—", "—") for p, r in s[:9]] + [bold("By origin: largest falls", 8)] + [row(lab(p), *five(r, Y5, Y6), "—", "—") for p, r in s[::-1][:4]]
    out.append(block(12, f"Imports in {LONG} 2026: Where the Increase Came From", ["Item", f"{W} 2025, US$ bn", f"{W} 2026, US$ bn", "Change, US$ bn", "Growth, %", "Share of increase, %", "Price effect, US$ bn", "Implied tonnes"], b,
                     f"{G}; TradingView (2026b), spot gold monthly bars; {CALC} (Section 7). Gold price effect: {LONG} 2025 value × the rise in the average spot price ({goldnote}). Implied tonnes: import value ÷ "
                     "(average spot price × 32,150.7 ounces a tonne) [estimate][MEDIUM][ignores local premia, product mix within HS 7108 and shipment timing]."))
    # 13
    b = []
    for p in per:
        r = t2[p]; rt = t15.get(p); ok = rt is not None
        b.append(row(pl(p), n(r["balance"]), n(r["gold_balance"]), n(r["balance_ex_gold"]), n(r["gold_pct_of_imports"]), n(r["reimports_code142"]),
                     n(rt["round_trips_to_Mainland_23pct"]) if ok else "—", n(r["exports"] - rt["round_trips_to_Mainland_23pct"]) if ok else "—"))
    out.append(block(13, "The Surplus With and Without Gold and Round Trips, 2015–2026", ["Period", "Recorded balance, US$ bn", "Gold balance, US$ bn", "Balance excluding gold, US$ bn", "Gold, % of imports",
                     "Re-imports, all routes, US$ bn", "Round trips through Hong Kong, US$ bn", "Exports excluding round trips, US$ bn"], b,
                     f"{G}; C&SD (2026), re-exports of Mainland-origin goods to the Mainland; {CALC} at a 23% re-export margin (Section 7)."))
    # 14
    t = sorted(load("T14a_elec_mach_by_partner").items(), key=lambda x: -x[1]["two_way_" + Y6]); t = [x for x in t if x[0] != "Total"][:15]
    b = [row(lab(p), *[n(r[f"{f}_{q}"]) for f in "xmb" for q in ("2018", "2025", Y6)]) for p, r in t]
    out.append(block(14, f"Electronics and Machinery Trade by Partner, 2018, 2025 and {LONG} 2026", ["Partner"] + [f"{a} {q}, US$ bn" for a in ("Exp.", "Imp.", "Bal.") for q in ("2018", "2025", f"{W} 2026")], b,
                     f"GACC (2026a), HS chapters 84, 85 and 90–92 by partner, through the folder workbooks; {CALC} (Section 8). Exp. = exports, Imp. = imports, Bal. = balance; partners ordered by two-way trade in {LONG} 2026."))
    # 15
    b = [row(pl(p), *[n(t15[p][c]) for c in ("reported_exports_to_HK", "onward_to_third_countries_23pct", "round_trips_to_Mainland_23pct", "hk_own_use", "hk_gap", "hk_gap_ex_gold", "reimports_gacc", "hk_share_of_exports_pct")]) for p in per if p in t15]
    out.append(block(15, "Anatomy of China's Exports to Hong Kong, 2015–2026", ["Period", "Reported exports to Hong Kong, US$ bn", "Onward to third countries, US$ bn", "Round trips to the Mainland, US$ bn", "Hong Kong's own use, US$ bn",
                     "Gap not recorded by C&SD, US$ bn", "Gap excluding gold, US$ bn", "GACC re-imports, all routes, US$ bn", "Hong Kong share of exports, %"], b,
                     f"{G}; C&SD (2026), imports from the Mainland and re-exports of Mainland-origin goods by destination; {CALC} at a 23% re-export margin (Section 8; Appendix A)."))
    # 16
    e, o, a = (load(f"T16_{x}_imports_by_region") for x in ("energy", "ores", "agri")); rk = [k for k in e if k.startswith("China")][0]
    g = sorted([k for k in e if k not in ("Total", rk)], key=lambda k: -e[k][Y6]) + [rk, "Total"]
    b = [row("China, re-imports" if k == rk else lab(k), *[n(x[k][c]) for x in (e, o, a) for c in ("2018", Y5, Y6)]) for k in g]
    out.append(block(16, "Energy, Ore and Agri-Food Imports by Supplier Region, Selected Years", ["Supplier region"] + [f"{x} {q}, US$ bn" for x in ("Energy", "Ores", "Agri-food") for q in ("2018", f"{W} 2025", f"{W} 2026")], b, src(16)))
    # 17
    t = load("T17_balance_by_region"); rk = [k for k in t if k.startswith("China")][0]; g = sorted([k for k in t if k not in ("Total", rk)], key=lambda k: -t[k][Y6]) + [rk, "Total"]
    b = [row("China, re-imports and not elsewhere specified" if k == rk else lab(k), *[n(t[k][c]) for c in ("2015", "2018", "2022", "2025", Y5, Y6)], n(t[k][Y6] - t[k][Y5])) for k in g]
    out.append(block(17, "Trade Balance by Region, Selected Years", ["Region", "2015, US$ bn", "2018, US$ bn", "2022, US$ bn", "2025, US$ bn", f"{W} 2025, US$ bn", f"{W} 2026, US$ bn", f"Change, {W}, US$ bn"], b, src(17)))
    # 18
    t = load("T18_bilateral_balances"); s = sorted(t.items(), key=lambda x: -x[1]["b_2025"]); c8 = lambda p, r: row(lab(p), lab(r["region"]), *[n(r[c]) for c in ("b_2018", "b_2025", "b_" + Y5, "b_" + Y6, "x_" + Y6, "m_" + Y6)])
    b = [bold("Ten largest surpluses in 2025", 8)] + [c8(*x) for x in s[:10]] + [bold("Ten largest deficits in 2025", 8)] + [c8(*x) for x in s[::-1][:10]]
    out.append(block(18, f"Largest Bilateral Surpluses and Deficits, 2018, 2025 and {LONG} 2026", ["Partner", "Region", "Balance 2018, US$ bn", "Balance 2025, US$ bn", f"Balance {W} 2025, US$ bn", f"Balance {W} 2026, US$ bn",
                     f"Exports {W} 2026, US$ bn", f"Imports {W} 2026, US$ bn"], b, src(18)))
    # 22
    rows = list(csv.DictReader(open(os.path.join(PACK, "T22_hk_sensitivity.csv"), encoding="utf-8-sig", newline=""))); b = []
    for r in rows:
        m = re.sub(r"C&SD all-origins ([\d.]+%)", r"C&SD all-origins, \1", r["margin"]).replace("23% (used)", "23%, used").replace("reported (GACC)", "Reported, GACC")
        b.append(row(pl(norm(r["period"])), m, *[n(float(r[c])) for c in ("United States", "EU-27", "ASEAN", "Hong Kong & Macau", "China re-imports & n.e.s.", "US share pct", "ASEAN share pct", "EU-27 share pct")]))
    out.append(block(22, "Sensitivity of the Hong Kong Adjustment to the Re-Export Margin", ["Period", "Margin", "United States, US$ bn", "EU-27, US$ bn", "ASEAN, US$ bn", "Hong Kong and Macau, US$ bn",
                     "Round trips and not elsewhere specified, US$ bn", "US share, %", "ASEAN share, %", "EU-27 share, %"], b, src(22)))
    return out


def outside(name):
    rows = list(csv.reader(open(os.path.join(OUT, name), encoding="utf-8-sig", newline="")))
    return rows[0], {r[0]: [float(x) for x in r[1:]] for r in rows[1:] if r}


def gold():
    """Mean spot price of the covered months of 2025 and 2026, US$ an ounce: V1's rule, (high + low + close) / 3 for each month."""
    _, d = outside("O_gold_spot_monthly.csv")
    return [sum(sum(d[f"{y}-{m:02d}"]) / 3 for m in range(1, MONTHS + 1)) / MONTHS for y in (2025, 2026)]


def blockb(t6):
    """Block B of Table 6: Census imports for the months both years have; GACC's exports to the United States for January-October from V1's pack."""
    hdr, d = outside("O_census_us_imports_monthly.csv"); last = max(int(k[5:]) for k in d if k.startswith("2026"))
    mon = "January February March April May June July August September October November December".split()[last - 1]
    s = {h.split(" ")[0]: [sum(d[f"{y}-{m:02d}"][i] for m in range(1, n_ + 1)) / 1000 for y, n_ in ((2025, 12), (2025, last), (2026, last))] for i, h in enumerate(hdr[1:])}
    v18 = {"China": 538.5, "Vietnam": 49.1, "Thailand": 31.9, "Malaysia": 39.3, "India": 54.2, "Mexico": 343.7}        # 2018, as in V1
    now = load("X_partner_trade")["United States"]; was = None
    if last == 10:
        rows = list(csv.DictReader(open(os.path.join(HERE, "datapack", "X_partner_trade.csv"), encoding="utf-8-sig", newline="")))
        was = [x for x in rows if x["partner"] == "United States"][0]
    g = [now["x_2018"], now["x_2025"]] + ([float(was["x_2025JO"]), float(was["x_2026JO"])] if was else [now["x_" + Y5], now["x_" + Y6]])
    c = [v18["China"]] + s["China"]
    return [bold(f"Block B. United States mirror, Census customs basis, US$ bn; same months are January–{mon}", 6), row("China", "GACC exports to the United States", *[n(x) for x in g]),
            row("China", "US imports from China", *[n(x) for x in c]), row("China", "Mirror gap, GACC less Census", *[n(round(a, 1) - round(b, 1)) for a, b in zip(g, c)])] + \
           [row(p, f"US imports from {p}", *[n(x) for x in [v18[p]] + s[p]]) for p in ("Vietnam", "Thailand", "Malaysia", "India", "Mexico")]


def blockc():
    """Block C of Table 6: US goods balances by partner, BEA, from the US Trade Data folder; same months = the quarters both years have."""
    if not os.path.exists(BEA):
        return ["‹Block C: the file US Trade Data/data/trade_by_country_nsa_quarterly.csv is not reachable›"]
    rows = {r["quarter"]: r for r in csv.DictReader(open(BEA, encoding="utf-8-sig", newline=""))}; hdr = list(next(iter(rows.values())))
    def bal(code, qs):
        x, m = ([h for h in hdr if h.startswith(f"{k} {code} ")][0] for k in ("ExpGds", "ImpGds"))
        return sum(float(rows[q][x]) - float(rows[q][m]) for q in qs) / 1000
    done = [k for k in range(1, 5) if f"2026Q{k}" in rows and rows[f"2026Q{k}"][hdr[1]]]
    words = {1: "first quarter", 2: "first half", 3: "first three quarters", 4: "full year"}[len(done)]
    per = [[f"2018Q{k}" for k in range(1, 5)], [f"2025Q{k}" for k in range(1, 5)], [f"2025Q{k}" for k in done], [f"2026Q{k}" for k in done]]
    v = {c: [bal(c, q) for q in per] for c in ("China", "Vietnam", "Thailand", "Malaysia", "India", "Mexico", "Taiwan")}
    five = [sum(v[c][i] for c in ("Vietnam", "Thailand", "Malaysia", "India", "Mexico")) for i in range(4)]
    return [bold(f"Block C. US goods balance, BEA balance-of-payments basis, US$ bn; same months are the {words}", 6)] + \
           [row(c, "US balance", *[n(x) for x in v[c]]) for c in ("China", "Vietnam", "Thailand", "Malaysia", "India", "Mexico")] + \
           [row("Five connector economies", "US balance", *[n(x) for x in five]), row("Memo: Taiwan", "US balance", *[n(x) for x in v["Taiwan"]])]


def main():
    res = tables()
    if V1:
        md = open(ESSAY1, encoding="utf-8").read().split("\n"); starts = [i for i, l in enumerate(md) if l.startswith("Table:")]; tot = bad = 0
        for no, lines in res:
            i = starts[no - 1]; j = i
            while not md[j].startswith("Source:"):
                j += 1
            v1 = [l for l in md[i + 1:j] if l.startswith("|")]; mine = [l for l in lines if l.startswith("|")]; c = d = 0
            if md[i].strip() != lines[0].strip():
                print(f"  Table {no}: title differs: {md[i]} / {lines[0]}")
            key = lambda l: re.sub(r"\s+", "", l)
            for l in mine:
                c += l.count("|") - 1
                if key(l) not in {key(x) for x in v1}:
                    d += 1; near = [x for x in v1 if key(x)[:12] == key(l)[:12]]
                    print(f"  Table {no}: not in V1: {l}\n{'':12}V1 has: {near[0] if near else '-'}")
            order = [key(l) for l in mine if key(l) in {key(x) for x in v1}]; inv1 = [key(x) for x in v1 if key(x) in set(order)]
            print(f"Table {no}: {len(mine)} rows, {c} cells, rows that differ from V1: {d}; order {'same' if order == inv1 else 'DIFFERENT'}; V1 rows not written here: {len(v1) - len(order)}")
            tot += c; bad += d
        print(f"checked against V1: {tot} cells, {bad} rows differ")
    else:
        p = os.path.join(HERE, "ChinaTrade_TABLES_V2.md")
        txt = "\n\n".join(f"<!-- Table {no} -->\n" + "\n".join(l) for no, l in res) + "\n"
        open(p, "w", encoding="utf-8").write(txt)
        print(f"written {os.path.basename(p)}: {len(res)} tables, {txt.count(chr(8249))} marks ‹ › to fill by hand")


if __name__ == "__main__":
    main()
