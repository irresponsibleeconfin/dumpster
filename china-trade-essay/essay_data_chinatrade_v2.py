#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
essay_data_chinatrade_v2.py - strand DATA for the ChinaTrade essay, V2 (PIS v10, rapid track).

The same tables and chart series as v1, for whatever year-to-date period the three workbooks carry. What differs from v1:
  1. The months are read from the main workbook ('Months covered'), not typed in, and the prior-year files are taken from
     _comparators_<year>_Jan<Mon> for those months. A full year (12 months) stops the script with a message.
  2. Hong Kong has its like-for-like comparator: China_Exports_HK_Adjusted.xlsx, sheet YTD_Compare, both periods. Tables 4,
     13, 15 and 22 and Figures 3 and 13 therefore carry the prior-year months too, and the stand-in of v1 (GACC re-imports
     from all routes) is no longer needed.
  3. The output goes to datapack_v2/ (v1's datapack/ stays as the record of the January-October essay), with an extra file,
     X_latest_month, for the newest month alone against the same month one year earlier (this period less the ten months
     kept in datapack/base), and T15b, the parts of the rise in exports to Hong Kong.
Run on the January-October workbooks (_build/_previous/*_2026JanOct.xlsx) it reproduces v1's data pack: 29,636 cells compared
on 2 January 2027, none different; only the Hong Kong cells that v1 left empty are new.
  4. Period labels are 2025YTD and 2026YTD (v1 used 2025JO and 2026JO); file and column names follow.
Nothing is typed in except the published figures the checks compare with (REPORTED below).

    python3 -I -B essay_data_chinatrade_v2.py base            # workbooks + comparator CSVs -> datapack_v2/base/
    python3 -I -B essay_data_chinatrade_v2.py tables          # datapack_v2/*.csv, INDEX.csv, checks.txt, key_numbers.json
    python3 -I -B essay_data_chinatrade_v2.py show NAME [N]   # print one data-pack CSV (first N rows), 1 decimal
    python3 -I -B essay_data_chinatrade_v2.py index           # list the data-pack files

Values are USD bn unless a column name says otherwise (pct, sh_, sim_). Periods: 2015..2025 are full years; 2025YTD and
2026YTD are the same months of each year. Hong Kong figures use the workbook's margin (23%) unless stated.
"""
import sys, os, csv, io, json, time, warnings
from collections import defaultdict
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PACK = os.path.join(HERE, "datapack_v2"); BASE = os.path.join(PACK, "base")
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
WB_MAIN = os.path.join(ROOT, "China_Trade_by_Partner_GACC.xlsx")
WB_HS = os.path.join(ROOT, "China_Trade_by_Partner_HS2_GACC.xlsx")
WB_HK = os.path.join(ROOT, "China_Exports_HK_Adjusted.xlsx")
FY = [str(y) for y in range(2015, 2026)]; P25, P26 = "2025YTD", "2026YTD"
PERIODS = FY + [P25, P26]; HKW = FY + [P26]; HKP = FY + [P25, P26]
SEL = ["2015", "2018", "2022", "2025", P25, P26]; S4 = ["2018", "2025", P25, P26]
EE, MI = "Electrical & electronics", "Machinery & instruments"
VEH, EVG = "Other vehicles & transport equipment", "Electric cars (BEV & PHEV)"
METALS, GOLD = "Metals & metal products", "Gold (HS 7108)"
TEX, FUR = "Textiles, apparel, footwear & leather", "Furniture, toys & other manufactures"
AGRI, CHEM, ENERGY = "Agri-food", "Chemicals, plastics & rubber", "Energy"
ORES, UNC = "Ores, minerals & other precious metals", "Unclassified & e-commerce"
REIMP = "China re-imports & n.e.s."
EVC = ["870360", "870370", "870380"]; FOLD = {"7108": "71", "870360": "87", "870370": "87", "870380": "87"}
# Published figures the checks compare with, by months covered: USD bn, source in the label.
REPORTED = {10: [("surplus", 1042.6, 0.1, "GACC, as reported 10 Nov 2026 (US$1.04tn)"), ("EU-27", 310.7, 0.05, "AFP, 10 Nov 2026"),
                 ("United States", 266.5, 0.1, "AP, 10 Nov 2026")],
            11: [("surplus", 1160.1, 0.1, "GACC, as reported 8 Dec 2026 (US$1.16tn; the ten-month 1,042.6 plus November's 117.5)"),
                 ("EU-27", 345.5, 0.1, "the ten-month 310.7 plus November's 34.84, Reuters, 8 Dec 2026"),
                 ("United States", 299.5, 0.1, "the ten-month 266.5 plus November's 33, Reuters, 8 Dec 2026")]}
MONTHS = 0                                  # months covered by the latest year-to-date period; set from the workbook
EMERGING = ["ASEAN", "South & other Asia", "Middle East", "Africa", "Latin America & Caribbean", "Russia & Central Asia"]


def norm_ch(ch):
    if isinstance(ch, (int, float)):
        ch = str(int(ch))
    s = str(ch).strip()
    return s.zfill(2) if len(s) < 2 else s


def num(s):
    return int(str(s).replace(",", "").strip() or 0)


def fnum(v):
    return float(v) if isinstance(v, (int, float)) else 0.0


def period_of(y, m):
    y, m = int(y), int(m)
    if m == 12:
        return str(y)
    if MONTHS and m != MONTHS:
        raise SystemExit(f"unexpected months covered: {y} / {m} (the main workbook's latest period has {MONTHS})")
    return f"{y}YTD"


def read_sheet(path, sheet, header_row, max_col):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    it = wb[sheet].iter_rows(min_row=header_row, max_col=max_col, values_only=True)
    hdr = next(it)
    rows = [r for r in it if any(v is not None for v in r)]
    wb.close()
    return hdr, rows


def read_gacc(path):
    rows = list(csv.reader(io.StringIO(open(path, "rb").read().decode("gb18030"))))
    return rows[0], [r for r in rows[1:] if r and r[0].strip()]


def load_comparator(mapping, hsmap):
    pre = "数据导出 - 2025YTD "
    COMP = os.path.join(ROOT, f"_comparators_2025_Jan{MON[MONTHS - 1]}")
    if not os.path.isdir(COMP):
        raise SystemExit(f"no comparator folder {COMP}")
    out_p, out_h, notes = [], [], []
    for flow in ("Export", "Import"):
        _, body = read_gacc(os.path.join(COMP, f"{pre}{flow} by country USD.csv"))
        ctry = {int(r[0]): num(r[2]) for r in body}
        goods, dup = {}, 0
        parts = sorted(f for f in os.listdir(COMP) if f.startswith(f"{pre}{flow} by country by goods USD"))
        for fn in parts:
            _, body = read_gacc(os.path.join(COMP, fn))
            for r in body:
                k, v = (int(r[0]), norm_ch(r[2])), num(r[4])
                if k in goods:
                    if goods[k] != v:
                        raise SystemExit(f"comparator {flow}: {k} differs between parts")
                    dup += 1
                goods[k] = v
        bp = defaultdict(int)
        for (c, ch), v in goods.items():
            bp[c] += v
        bad = [(c, ctry.get(c, 0), bp.get(c, 0)) for c in set(ctry) | set(bp) if ctry.get(c, 0) != bp.get(c, 0)]
        if bad:
            raise SystemExit(f"comparator {flow}: by-goods and by-country differ for {len(bad)} partners, e.g. {bad[:5]}")
        carved = {}
        for label, parent in (("7108", "71"), ("EV", "87")):
            _, body = read_gacc(os.path.join(COMP, f"{pre}{flow} by country by goods {label} USD.csv"))
            tot = 0
            for r in body:
                c, code, v = int(r[0]), r[2].strip(), num(r[4])
                if goods.get((c, parent), 0) < v:
                    raise SystemExit(f"comparator {flow}: {label} exceeds chapter {parent} for partner {c}")
                goods[(c, parent)] -= v
                goods[(c, code)] = goods.get((c, code), 0) + v
                tot += v
            carved[label] = tot
        missing = sorted(c for c in ctry if c not in mapping)
        if missing:
            raise SystemExit(f"comparator {flow}: partner codes missing from Mapping: {missing}")
        for c, v in ctry.items():
            out_p.append((P25, 2025, MONTHS, flow, c, mapping[c][0], mapping[c][1], float(v)))
        for (c, ch), v in goods.items():
            if v == 0:
                continue
            if ch not in hsmap:
                raise SystemExit(f"comparator {flow}: chapter {ch} missing from HS_Map")
            out_h.append((P25, 2025, MONTHS, flow, c, mapping[c][0], mapping[c][1], ch, hsmap[ch][0], hsmap[ch][1], float(v)))
        notes.append(f"comparator {flow}: {len(ctry)} partners, USD {sum(ctry.values())/1e9:,.3f}bn; {len(parts)} by-goods "
                     f"file(s), {dup} duplicated rows removed; every partner reconciles to the dollar; gold "
                     f"{carved['7108']/1e9:,.3f}bn and electric cars {carved['EV']/1e9:,.3f}bn carved out of chapters 71 and 87")
    return out_p, out_h, notes


def ytd_compare(reg_order, tests):
    """Hong Kong workbook, sheet YTD_Compare: {lines, reported, moved, inputs}, each value a pair (2025, 2026)."""
    _, rows = read_sheet(WB_HK, "YTD_Compare", 6, 5)
    hdr = next((r for r in rows if r[0] == "Measure"), None)
    want = [f"{y} Jan\u2013{MON[MONTHS - 1]}" for y in (2025, 2026)]
    if hdr is None or [hdr[3], hdr[4]] != want:
        raise SystemExit(f"YTD_Compare covers {hdr and list(hdr[3:5])}, the other workbooks {want}")
    _, top = read_sheet(WB_HK, "YTD_Compare", 1, 5)
    if not any(r[3] == "ALL OK" for r in top if isinstance(r[0], str) and r[0].startswith("Comparator checks")):
        raise SystemExit("YTD_Compare: its own checks are not ALL OK")
    out = {"lines": {}, "reported": {}, "moved": {}, "inputs": {}}; block = None
    inp = {"margin": "Re-export margin used", "csd": "C&SD rate of re-export margin", "fx": "HK$ per US$, average", "min": "Minimum margin implied"}
    for r in rows:
        lab, v = r[0], (r[3], r[4])
        if not isinstance(lab, str):
            continue
        if not isinstance(v[0], (int, float)):
            block = ("reported" if lab.startswith("Exports by region, reported") else "moved" if lab.startswith("Moved from Hong Kong") else
                     "lines" if lab.startswith("Hong Kong: China") else "inputs" if lab.startswith("Margin and exchange") else None)
            continue
        v = (fnum(v[0]), fnum(v[1]))
        if block in ("reported", "moved") and lab in reg_order:
            out[block][lab] = v
        elif block == "inputs":
            for key, start in inp.items():
                if lab.startswith(start):
                    out["inputs"][key] = v
        elif block == "lines":
            for key, test in tests:
                if key not in out["lines"] and test(lab):
                    out["lines"][key] = v
    miss = [k for k, _ in tests if k not in out["lines"]] + [k for k in inp if k not in out["inputs"]] + \
           [f"{b}: {g}" for b in ("reported", "moved") for g in reg_order if g not in out[b]]
    if miss:
        raise SystemExit(f"YTD_Compare rows not found: {miss}")
    return out


def base():
    import openpyxl
    global MONTHS
    t0 = time.time(); os.makedirs(BASE, exist_ok=True)
    _, rows = read_sheet(WB_MAIN, "Data", 3, 8)
    MONTHS = max((int(r[1]) for r in rows if isinstance(r[0], (int, float)) and int(r[0]) == 2026), default=0)
    if not 1 <= MONTHS <= 11:
        raise SystemExit(f"2026 covers {MONTHS} months in the main workbook: this script is for a year-to-date period")
    _, rows = read_sheet(WB_MAIN, "Mapping", 3, 5)
    mapping = {int(r[0]): (r[2], r[4]) for r in rows if isinstance(r[0], (int, float))}
    _, rows = read_sheet(WB_MAIN, "Regions", 4, 2)
    reg_order = [r[1] for r in rows if isinstance(r[0], (int, float))]
    _, rows = read_sheet(WB_MAIN, "Data", 3, 8)
    recs = [(period_of(y, m), int(y), int(m), f, int(code), en, reg, float(v))
            for y, m, f, code, cn, v, en, reg in rows if isinstance(y, (int, float)) and v is not None]
    pcols = ["period", "year", "months", "flow", "code", "partner", "region", "usd"]
    _, rows = read_sheet(WB_HS, "HS_Map", 3, 5)
    hsmap = {norm_ch(r[0]): (r[1], r[4] or r[3]) for r in rows if r[0] is not None}
    _, rows = read_sheet(WB_HS, "Groups", 4, 2)
    grp_order = [r[1] for r in rows if isinstance(r[0], (int, float))]
    wb = openpyxl.load_workbook(WB_HS, read_only=True, data_only=True)
    hrecs = []
    for r in wb["HS_Data"].iter_rows(min_row=4, max_col=10, values_only=True):
        if not isinstance(r[0], (int, float)):
            continue
        y, m, f, code, en, reg, ch, ch_en, grp, v = r
        hrecs.append((period_of(y, m), int(y), int(m), f, int(code), en, reg, norm_ch(ch), ch_en, grp, float(v)))
    wb.close()
    hcols = ["period", "year", "months", "flow", "code", "partner", "region", "chapter", "chapter_en", "group", "usd"]
    cp, ch_, notes = load_comparator(mapping, hsmap)
    pl = pd.DataFrame(recs + cp, columns=pcols); hs = pd.DataFrame(hrecs + ch_, columns=hcols)
    pl.to_csv(os.path.join(BASE, "partner_long.csv"), index=False, encoding="utf-8")
    hs.to_csv(os.path.join(BASE, "hs_long.csv.gz"), index=False, encoding="utf-8", compression="gzip")
    # Hong Kong workbook
    _, rows = read_sheet(WB_HK, "Adj_Partners", 6, 41)
    k = []
    for r in rows:
        if not isinstance(r[1], str) or not any(isinstance(v, (int, float)) for v in list(r[3:15]) + list(r[16:28])):
            continue
        for i, p in enumerate(HKW):
            k.append((r[0], r[1], r[2], p, fnum(r[3 + i]), fnum(r[16 + i])))
    tests = [("rt_hk_value", lambda s: s.startswith("Mainland-made goods Hong Kong re-exported back")),
             ("rt_cn_value", lambda s: s.startswith("Same goods at China")),
             ("reimports_gacc", lambda s: "imports of Chinese-origin goods, all routes" in s),
             ("exports_ex_rt", lambda s: s.startswith("World exports excluding round trips")),
             ("rt_gold_memo", lambda s: "gold (HS 7108) within" in s),
             ("hk_residual", lambda s: s.startswith("Hong Kong after adjustment")),
             ("hk_imports_mainland_hkd_bn", lambda s: "imports of Mainland-origin goods (HK$ bn)" in s),
             ("hk_own_use", lambda s: s.startswith("Hong Kong") and "own use of Mainland-made" in s),
             ("hk_gap", lambda s: "not re-allocated" in s),
             ("hk_gap_gold", lambda s: s.strip().startswith("of which gold")),
             ("hk_gap_ex_gold", lambda s: "same gap without gold" in s),
             ("csd_gold_memo", lambda s: "separate gold and specie" in s)]
    own = {"rt_hk_value": lambda s: s.startswith("Round trips at Hong Kong re-export value"),      # worded differently on YTD_Compare
           "rt_cn_value": lambda s: s.strip().startswith("of which back to the Mainland"),
           "hk_residual": lambda s: s.startswith("Stays on Hong Kong"),
           "hk_reported": lambda s: s.startswith("Reported exports to Hong Kong"), "hk_moved": lambda s: s.startswith("Moved out of Hong Kong")}
    ytests = [(key, own.get(key, test)) for key, test in tests] + [(key, own[key]) for key in ("hk_reported", "hk_moved")]
    _, rows = read_sheet(WB_HK, "Adj_Regions", 1, 15)
    lines = {}
    for r in rows:
        if isinstance(r[0], str):
            for key, test in tests:
                if key not in lines and test(r[0]):
                    lines[key] = [fnum(v) for v in r[3:15]]
    miss = [key for key, _ in tests if key not in lines]
    if miss:
        raise SystemExit(f"Adj_Regions lines not found: {miss}")
    # the same lines for the prior-year months, and the regions, from YTD_Compare (columns D and E: 2025 and 2026)
    yc = ytd_compare(reg_order, ytests)
    for key, _ in tests:
        if abs(yc["lines"][key][1] - lines[key][-1]) > 1e-6:
            raise SystemExit(f"YTD_Compare and Adj_Regions disagree for 2026 on {key}: {yc['lines'][key][1]} / {lines[key][-1]}")
    L = pd.DataFrame(lines, index=HKW).T
    L[P25] = pd.Series({key: yc["lines"][key][0] for key, _ in tests})
    L[HKP].to_csv(os.path.join(BASE, "hk_lines.csv"), encoding="utf-8")
    # one row per region for the prior-year months; Hong Kong itself (code 110) and the rest of its region kept apart
    hk_rep, hk_mov = yc["lines"]["hk_reported"][0], -yc["lines"]["hk_moved"][0]
    for reg in reg_order:
        rep_, mov_ = yc["reported"][reg][0], yc["moved"][reg][0]
        if reg == "Hong Kong & Macau":
            k.append((110, "Hong Kong SAR", reg, P25, hk_rep, hk_mov)); rep_, mov_ = rep_ - hk_rep, mov_ - hk_mov
        k.append((0, f"{reg}: all partners" if reg != "Hong Kong & Macau" else f"{reg}: other partners", reg, P25, rep_, mov_))
    pd.DataFrame(k, columns=["code", "partner", "region", "period", "reported", "moved"]).to_csv(
        os.path.join(BASE, "hk_partners.csv"), index=False, encoding="utf-8")
    _, rows = read_sheet(WB_HK, "Assumptions", 6, 11)
    a = [(period_of(r[1], r[2]), r[3], r[4], r[5], r[6], r[7]) for r in rows if isinstance(r[1], (int, float)) and r[1] > 2000]
    q = yc["inputs"]; a.append((P25, q["fx"][0], q["csd"][0], "as for 2025", q["margin"][0], q["min"][0]))
    pd.DataFrame(a, columns=["period", "hkd_per_usd", "csd_rate_all_origins", "csd_basis", "margin_used", "min_margin_implied"]
                 ).to_csv(os.path.join(BASE, "hk_assumptions.csv"), index=False, encoding="utf-8")
    _, rows = read_sheet(WB_HK, "Est_Region_Group", 6, 15)
    g = [(r[0], r[1], r[2], p, fnum(r[3 + i])) for r in rows if isinstance(r[2], str) for i, p in enumerate(HKW)]
    pd.DataFrame(g, columns=["region", "group", "measure", "period", "usd_bn"]).to_csv(
        os.path.join(BASE, "hk_region_group.csv"), index=False, encoding="utf-8")
    meta = {"reg_order": reg_order, "grp_order": grp_order, "names": {str(c): v[0] for c, v in mapping.items()},
            "notes": notes, "months": MONTHS, "label": f"Jan-{MON[MONTHS - 1]}", "built": time.strftime("%Y-%m-%d %H:%M"),
            "rows": {"partner_long": len(pl), "hs_long": len(hs), "hk_partners": len(k)}}
    json.dump(meta, open(os.path.join(BASE, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("base written:", meta["rows"], "| secs", round(time.time() - t0, 1))
    for n in notes:
        print("  ", n)


def load_base():
    pl = pd.read_csv(os.path.join(BASE, "partner_long.csv"), dtype={"period": str})
    hs = pd.read_csv(os.path.join(BASE, "hs_long.csv.gz"), dtype={"period": str, "chapter": str})
    hkp = pd.read_csv(os.path.join(BASE, "hk_partners.csv"), dtype={"period": str})
    hkl = pd.read_csv(os.path.join(BASE, "hk_lines.csv"), index_col=0)
    hka = pd.read_csv(os.path.join(BASE, "hk_assumptions.csv"), dtype={"period": str}).set_index("period")
    meta = json.load(open(os.path.join(BASE, "meta.json"), encoding="utf-8"))
    return pl, hs, hkp, hkl, hka, meta


def piv(df, idx):
    t = df.pivot_table(index=idx, columns="period", values="usd", aggfunc="sum")
    return t.reindex(columns=PERIODS).fillna(0.0) / 1e9


def jo(t, total_change=None):
    t = t.copy()
    t["d_YTD"] = t[P26] - t[P25]
    t["yoy_YTD_pct"] = np.where(t[P25].abs() > 1e-9, (t[P26] / t[P25].replace(0, np.nan) - 1) * 100, np.nan)
    if total_change is not None:
        t["contrib_pct_of_YTD_change"] = t["d_YTD"] / total_change * 100
    return t


def tables():
    pl, hs, hkp, hkl, hka, meta = load_base()
    RO, GO, LAB = meta["reg_order"], meta["grp_order"], meta["label"]
    NAME = {int(c): n for c, n in meta["names"].items()}
    INDEX, CHECKS = [], []

    def save(name, df, desc, index=True):
        d = df.copy()
        cols = d.select_dtypes(include=[np.number]).columns
        d[cols] = d[cols].round(3)
        d.to_csv(os.path.join(PACK, name + ".csv"), encoding="utf-8-sig", index=index)
        INDEX.append((name, len(d), desc))

    def chk(label, ok, detail=""):
        CHECKS.append(f"{'OK  ' if ok else 'FAIL'} | {label} | {detail}")

    E, I = pl[pl.flow == "Export"], pl[pl.flow == "Import"]
    hE, hI = hs[hs.flow == "Export"], hs[hs.flow == "Import"]
    Xr = piv(E, "region").reindex(RO).fillna(0); Mr = piv(I, "region").reindex(RO).fillna(0); Br = Xr - Mr
    Xt, Mt = Xr.sum(), Mr.sum(); Bt = Xt - Mt
    Xg = piv(hE, "group").reindex(GO).fillna(0); Mg = piv(hI, "group").reindex(GO).fillna(0); Bg = Xg - Mg
    Xp = piv(E, ["partner", "region"]); Mp = piv(I, ["partner", "region"])
    allp = Xp.index.union(Mp.index); Xp = Xp.reindex(allp).fillna(0); Mp = Mp.reindex(allp).fillna(0); Bp = Xp - Mp
    Xrg = piv(hE, ["region", "group"]); Mrg = piv(hI, ["region", "group"])
    rg = Xrg.index.union(Mrg.index); Xrg = Xrg.reindex(rg).fillna(0); Mrg = Mrg.reindex(rg).fillna(0)
    US, HK, CN142 = NAME[502], NAME[110], NAME[142]

    chk("periods: the base tables carry both year-to-date periods", {P25, P26} <= set(pl.period) and {P25, P26} <= set(hkp.period), f"{LAB}")
    for p in PERIODS:
        chk(f"{p}: HS-chapter exports = by-partner exports", abs(Xg[p].sum() - Xt[p]) < 1e-6, f"{Xg[p].sum():.3f} vs {Xt[p]:.3f}")
        chk(f"{p}: HS-chapter imports = by-partner imports", abs(Mg[p].sum() - Mt[p]) < 1e-6, f"{Mg[p].sum():.3f} vs {Mt[p]:.3f}")
    got = {"surplus": Bt[P26], "EU-27": Br.loc["EU-27", P26], "United States": Br.loc["United States", P26]}
    for what, val, tol, src in REPORTED.get(meta["months"], []):
        chk(f"2026YTD {what} against published figure: {src}", abs(got[what] - val) < tol, f"{got[what]:.2f} vs {val}")
    chk("2025YTD surplus on the platform's revised data", True, f"{Bt[P25]:.2f}")

    # ---- T02 / T13 / F01 / F10
    gm, gx = Mg.loc[GOLD], Xg.loc[GOLD]
    reimp = piv(I[I.code == 142], "flow").iloc[0]
    g142 = piv(hI[(hI.code == 142) & (hI.chapter == "7108")], "flow")
    g142 = g142.iloc[0] if len(g142) else pd.Series(0.0, index=PERIODS)
    prev = {p: (FY[i - 1] if i else None) for i, p in enumerate(FY)}; prev[P25] = None; prev[P26] = P25
    t = pd.DataFrame({"exports": Xt, "imports": Mt, "balance": Bt})
    for c in ("exports", "imports"):
        t[c + "_yoy_pct"] = [np.nan if prev[p] is None else (t.loc[p, c] / t.loc[prev[p], c] - 1) * 100 for p in t.index]
    t["balance_change"] = [np.nan if prev[p] is None else t.loc[p, "balance"] - t.loc[prev[p], "balance"] for p in t.index]
    t["surplus_pct_of_exports"] = t.balance / t.exports * 100
    t["gold_imports"], t["gold_exports"] = gm, gx
    t["gold_balance"] = gx - gm
    t["balance_ex_gold"] = t.balance - t.gold_balance
    t["gold_pct_of_imports"] = gm / Mt * 100
    t["reimports_code142"] = reimp
    t["imports_ex_gold"] = Mt - gm
    t["imports_ex_gold_ex_reimports"] = Mt - gm - (reimp - g142)
    rt23 = hkl.loc["rt_cn_value"].reindex(PERIODS); rthk = hkl.loc["rt_hk_value"].reindex(PERIODS)
    csd = hka["csd_rate_all_origins"].reindex(PERIODS)
    t["round_trips_via_HK_at_23pct"] = rt23
    t["round_trips_via_HK_at_CSD_rate"] = rthk * (1 - csd)
    t["exports_ex_round_trips_23pct"] = Xt - rt23
    t["exports_ex_round_trips_yoy_pct"] = [np.nan if prev[p] is None or pd.isna(t.loc[prev[p], "exports_ex_round_trips_23pct"]) else
                                           (t.loc[p, "exports_ex_round_trips_23pct"] / t.loc[prev[p], "exports_ex_round_trips_23pct"] - 1) * 100 for p in t.index]
    T02 = t
    save("T02_aggregate", T02, "T2/T13/F1/F10: exports, imports, balance, growth, gold, re-imports, round trips, by period")

    # ---- T03 phases
    ph = [("2015-16 downturn", "2015", "2016", 1), ("2016-19 recovery and first tariff war", "2016", "2019", 3),
          ("2019-22 pandemic super-cycle", "2019", "2022", 3), ("2022-25 deflation, diversion and second tariff war", "2022", "2025", 3),
          (f"2026 {LAB} against 2025 {LAB}", P25, P26, 1)]
    rows = []
    for name, a, b, n in ph:
        dxr = (Xr[b] - Xr[a]).drop(REIMP).sort_values(ascending=False); dxg = (Xg[b] - Xg[a]).sort_values(ascending=False)
        dmg = (Mg[b] - Mg[a]).sort_values(ascending=False)
        top = lambda s, k=3: "; ".join(f"{i} {v:+.0f}" for i, v in s.head(k).items())
        bot = lambda s, k=2: "; ".join(f"{i} {v:+.0f}" for i, v in s.tail(k).items())
        rows.append({"phase": name, "from": a, "to": b, "exports_cagr_pct": ((Xt[b] / Xt[a]) ** (1 / n) - 1) * 100,
                     "imports_cagr_pct": ((Mt[b] / Mt[a]) ** (1 / n) - 1) * 100, "d_exports": Xt[b] - Xt[a], "d_imports": Mt[b] - Mt[a],
                     "d_balance": Bt[b] - Bt[a], "balance_end": Bt[b], "export_regions_up": top(dxr), "export_regions_down": bot(dxr),
                     "export_groups_up": top(dxg), "export_groups_down": bot(dxg), "import_groups_up": top(dmg), "import_groups_down": bot(dmg)})
    save("T03_phases", pd.DataFrame(rows), "T3: five phases, CAGR and the largest movers (USD bn changes)", index=False)

    # ---- T04 / F02 / F03 exports by region, with the Hong Kong adjustment
    hk_reg = hkp.groupby(["region", "period"])[["reported", "moved"]].sum().unstack("period")
    for p in HKP:
        chk(f"{p}: HK workbook reported world = GACC exports", abs(hk_reg["reported"][p].sum() - Xt[p]) < 0.05, f"{hk_reg['reported'][p].sum():.2f} vs {Xt[p]:.2f}")
    t4 = pd.DataFrame(index=RO)
    for c in SEL:
        t4["x_" + c] = Xr[c]
    for c in SEL:
        t4["sh_" + c] = Xr[c] / Xt[c] * 100
    t4["yoy_YTD_pct"] = (Xr[P26] / Xr[P25].replace(0, np.nan) - 1) * 100
    t4["d_YTD"] = Xr[P26] - Xr[P25]
    for p in ("2018", "2025", P25, P26):
        adj = (hk_reg["reported"][p] + hk_reg["moved"][p]).reindex(RO).fillna(0)
        t4["adj23_" + p] = adj; t4["adj23_sh_" + p] = adj / adj.sum() * 100
        t4["adj23_sh_ex_round_trips_" + p] = np.where(t4.index == REIMP, np.nan, adj / (adj.sum() - adj[REIMP]) * 100)
    t4["adj23_yoy_YTD_pct"] = (t4["adj23_" + P26] / t4["adj23_" + P25].replace(0, np.nan) - 1) * 100
    t4.loc["Total"] = t4.sum(numeric_only=True)
    t4.loc["Total", [c for c in t4.columns if "yoy" in c]] = (Xt[P26] / Xt[P25] - 1) * 100
    t4.loc["Six emerging regions"] = t4.loc[EMERGING].sum(numeric_only=True)
    t4.loc["Six emerging regions", "yoy_YTD_pct"] = (Xr.loc[EMERGING, P26].sum() / Xr.loc[EMERGING, P25].sum() - 1) * 100
    t4.loc["Six emerging regions", "adj23_yoy_YTD_pct"] = (t4.loc["Six emerging regions", "adj23_" + P26] / t4.loc["Six emerging regions", "adj23_" + P25] - 1) * 100
    save("T04_exports_by_region", t4, "T4: exports by region, value and share, year-to-date growth, Hong Kong-adjusted at 23%")
    save("F02_export_shares_by_region", (Xr / Xt * 100), "F2: export shares by region, pct, all periods")
    f3 = {}
    for r in ("United States", "ASEAN", "EU-27", "Hong Kong & Macau"):
        f3[r + " reported"] = (Xr.loc[r] / Xt * 100)
        f3[r + " HK-adjusted 23%"] = ((hk_reg["reported"].loc[r] + hk_reg["moved"].loc[r]) / hk_reg["reported"].sum() * 100).reindex(PERIODS)
        m_csd = hk_reg["moved"].loc[r] * (1 - hka["csd_rate_all_origins"].reindex(HKP)) / (1 - hka["margin_used"].reindex(HKP))
        f3[r + " HK-adjusted CSD rate"] = ((hk_reg["reported"].loc[r] + m_csd) / hk_reg["reported"].sum() * 100).reindex(PERIODS)
    save("F03_shares_reported_vs_adjusted", pd.DataFrame(f3).T, "F3: US, ASEAN, EU-27, HK shares of exports, reported and adjusted")

    # ---- T05 top destinations; partner files
    rk = Xp.rank(ascending=False, method="min")
    t5 = Xp.sort_values(P26, ascending=False).head(25)[["2015", "2018", "2025", P25, P26]].copy()
    for c in ("2015", "2018", "2025", P26):
        t5["rank_" + c] = rk.loc[t5.index, c]
    t5["yoy_YTD_pct"] = (t5[P26] / t5[P25] - 1) * 100
    t5["sh_2026YTD"] = t5[P26] / Xt[P26] * 100; t5["sh_2018"] = t5["2018"] / Xt["2018"] * 100
    save("T05_top_destinations", t5, "T5: top 25 export destinations by 2026YTD, values, ranks, growth")
    pt = pd.concat({"x": Xp[SEL], "m": Mp[SEL], "b": Bp[SEL]}, axis=1); pt.columns = [f"{a}_{b}" for a, b in pt.columns]
    pt["x_yoy_YTD_pct"] = (Xp[P26] / Xp[P25].replace(0, np.nan) - 1) * 100; pt["m_yoy_YTD_pct"] = (Mp[P26] / Mp[P25].replace(0, np.nan) - 1) * 100
    pt["x_d_YTD"] = Xp[P26] - Xp[P25]; pt["m_d_YTD"] = Mp[P26] - Mp[P25]
    save("X_partner_trade", pt.sort_values("x_" + P26, ascending=False), "all partners: exports, imports, balance for selected periods, year-to-date changes")

    # ---- T07 / F04 similarity with the US basket (HS chapters; gold and electric cars folded back)
    h2 = hE.assign(ch2=hE.chapter.map(lambda c: FOLD.get(c, c)))
    Cr = h2.pivot_table(index=["region", "ch2"], columns="period", values="usd", aggfunc="sum").reindex(columns=PERIODS).fillna(0) / 1e9
    Cp = h2.pivot_table(index=["partner", "ch2"], columns="period", values="usd", aggfunc="sum").reindex(columns=PERIODS).fillna(0) / 1e9
    chn = hs.drop_duplicates("chapter").set_index("chapter")["chapter_en"].to_dict()
    usv = Cr.loc["United States"]

    def sim(a, b):
        if a.sum() <= 0 or b.sum() <= 0:
            return np.nan
        ix = a.index.union(b.index)
        return float(np.minimum((a / a.sum()).reindex(ix).fillna(0), (b / b.sum()).reindex(ix).fillna(0)).sum() * 100)
    simr = pd.DataFrame({p: {r: sim(Cr.loc[r][p], usv[p]) for r in RO if r not in ("United States", REIMP)} for p in PERIODS})
    wx = Cr.drop("United States", level=0).groupby(level="ch2").sum()
    simr.loc["World excluding the United States"] = [sim(wx[p], usv[p]) for p in PERIODS]
    conn = [NAME[c] for c in (141, 136, 122, 112, 107, 129, 132, 111, 429, 137, 138, 327, 321, 410, 344)]
    simp = pd.DataFrame({p: {n: sim(Cp.loc[n][p], usv[p]) for n in conn} for p in PERIODS})
    save("T07_similarity_by_region", simr, "T7/F4: Finger-Kreinin similarity (0-100) of each region's export basket to the US basket, HS chapters")
    save("T07b_similarity_by_partner", simp, "T7: same index for connector and comparison partners")
    d = pd.DataFrame({"chapter_en": pd.Series(chn), "US_2018": usv["2018"], "US_2025": usv["2025"], "d_US": usv["2025"] - usv["2018"],
                      "d_ASEAN": Cr.loc["ASEAN"]["2025"] - Cr.loc["ASEAN"]["2018"], "d_Mexico": Cp.loc[NAME[429]]["2025"] - Cp.loc[NAME[429]]["2018"],
                      "d_EU27": Cr.loc["EU-27"]["2025"] - Cr.loc["EU-27"]["2018"], "d_World_ex_US": wx["2025"] - wx["2018"],
                      "d_US_YTD": usv[P26] - usv[P25]}).dropna(subset=["US_2018"]).fillna(0)
    d = d[d.index.isin(usv.index)].sort_values("d_US")
    save("X_displacement_by_chapter", d, "chapter-level change in exports 2018 to 2025: US against ASEAN, Mexico, EU-27, world ex-US")
    fall = d[d.d_US < 0]
    DISP = {"us_fall_chapters": int(len(fall)), "us_fall_sum": float(fall.d_US.sum()), "asean_rise_same_chapters": float(fall.d_ASEAN.sum()),
            "mexico_rise_same_chapters": float(fall.d_Mexico.sum()), "world_ex_us_rise_same_chapters": float(fall.d_World_ex_US.sum()),
            "corr_dUS_dASEAN": float(d.d_US.corr(d.d_ASEAN)), "corr_dUS_dMexico": float(d.d_US.corr(d.d_Mexico)),
            "us_rise_sum": float(d[d.d_US > 0].d_US.sum())}

    # ---- T06 connectors
    rows = []
    for n in conn:
        r = {"partner": n}
        for c in S4:
            r["x_" + c] = Xp.xs(n, level="partner")[c].sum(); r["m_" + c] = Mp.xs(n, level="partner")[c].sum()
        r["b_2018"], r["b_2025"], r["b_" + P26] = r["x_2018"] - r["m_2018"], r["x_2025"] - r["m_2025"], r["x_" + P26] - r["m_" + P26]
        r["x_multiple_2018_2025"] = r["x_2025"] / r["x_2018"] if r["x_2018"] else np.nan
        r["x_yoy_YTD_pct"] = (r["x_" + P26] / r["x_" + P25] - 1) * 100
        gx_ = hE[hE.partner == n].pivot_table(index="group", columns="period", values="usd", aggfunc="sum").reindex(columns=PERIODS).fillna(0)
        for c in ("2018", "2025", P26):
            for gname, tag in ((EE, "elec"), (MI, "mach"), (METALS, "metals"), (CHEM, "chem"), (TEX, "textiles"), (FUR, "furn_toys"), (VEH, "vehicles"), (EVG, "ev")):
                r[f"sh_{tag}_{c}"] = (gx_.loc[gname, c] / gx_[c].sum() * 100) if gname in gx_.index and gx_[c].sum() else 0.0
        for c in ("2018", "2025", P26):
            r["sim_US_" + c] = simp.loc[n, c]
        rows.append(r)
    save("T06_connectors", pd.DataFrame(rows).set_index("partner"), "T6: connector economies and comparison partners: trade, export mix (pct), similarity with the US basket")

    # ---- T08 / T10 / T11 / F05 / F07 / F08 / F09 goods groups
    def gtab(G, T):
        t_ = pd.DataFrame(index=GO)
        for c in SEL:
            t_["v_" + c] = G[c]
        for c in SEL:
            t_["sh_" + c] = G[c] / T[c] * 100
        t_["d_YTD"] = G[P26] - G[P25]; t_["yoy_YTD_pct"] = (G[P26] / G[P25].replace(0, np.nan) - 1) * 100
        t_["contrib_pct_of_YTD_change"] = t_["d_YTD"] / (T[P26] - T[P25]) * 100
        t_.loc["Total"] = t_.sum(numeric_only=True); t_.loc["Total", "yoy_YTD_pct"] = (T[P26] / T[P25] - 1) * 100
        return t_
    save("T08_exports_by_group", gtab(Xg, Xt), "T8: exports by goods group, value, share, year-to-date change and contribution")
    save("T10_imports_by_group", gtab(Mg, Mt), "T10/T12: imports by goods group, value, share, year-to-date change and contribution")
    save("F05_exports_by_group", Xg, "F5: exports by goods group, all periods")
    save("F07_imports_by_group", Mg, "F7: imports by goods group, all periods")
    save("F08_balance_by_group", Bg, "F8: balance by goods group, all periods")
    cats = {"Commodities (energy, ores, agri-food)": [ENERGY, ORES, AGRI], METALS: [METALS], EE: [EE], MI: [MI], GOLD: [GOLD],
            "Other manufactures (vehicles, chemicals, textiles, furniture, unclassified)": [VEH, EVG, CHEM, TEX, FUR, UNC]}
    save("F09_imports_by_category", pd.DataFrame({k: Mg.loc[v].sum() for k, v in cats.items()}).T, "F9: imports by broad category, all periods")
    t11 = pd.DataFrame({"X_2018": Xg["2018"], "X_2025": Xg["2025"], "dX": Xg["2025"] - Xg["2018"], "M_2018": Mg["2018"], "M_2025": Mg["2025"],
                        "dM": Mg["2025"] - Mg["2018"], "B_2018": Bg["2018"], "B_2025": Bg["2025"], "dB": Bg["2025"] - Bg["2018"],
                        "dB_2015_2025": Bg["2025"] - Bg["2015"], "B_" + P25: Bg[P25], "B_" + P26: Bg[P26], "dB_YTD": Bg[P26] - Bg[P25]})
    t11.loc["Total"] = t11.sum()
    save("T11_balance_change_by_group", t11, "T11: change in the balance by goods group 2018 to 2025, split into exports and imports; year-to-date balances")

    # ---- T09 / F06 electric cars
    ev = hE[hE.chapter.isin(EVC)]
    evp = piv(ev, ["partner", "region"]); evr = piv(ev, "region").reindex(RO).fillna(0); evt = piv(ev, "chapter")
    evt.index = [{"870380": "BEV (870380)", "870360": "PHEV petrol (870360)", "870370": "PHEV diesel (870370)"}[i] for i in evt.index]
    t9 = evp.sort_values(P26, ascending=False).head(20)[["2021", "2022", "2023", "2024", "2025", P25, P26]].copy()
    t9["yoy_YTD_pct"] = (t9[P26] / t9[P25].replace(0, np.nan) - 1) * 100
    bt = ev.pivot_table(index=["partner", "region"], columns=["period", "chapter"], values="usd", aggfunc="sum").fillna(0) / 1e9
    for c in ("2025", P25, P26):
        t9["phev_sh_" + c] = [((bt.loc[i].get((c, "870360"), 0) + bt.loc[i].get((c, "870370"), 0)) / evp.loc[i, c] * 100) if evp.loc[i, c] else np.nan for i in t9.index]
    save("T09_ev_exports_by_destination", t9, "T9: electric-car exports, top 20 destinations, with the plug-in hybrid share (pct)")
    save("F06_ev_by_type", evt, "F6: electric-car exports by type, all periods")
    save("F06_ev_by_region", evr, "F6: electric-car exports by destination region, all periods")
    save("X_ev_imports_by_type", piv(hI[hI.chapter.isin(EVC)], "chapter"), "electric-car imports by HS code")

    # ---- T12 year-to-date changes: imports and exports
    dM, dX = Mt[P26] - Mt[P25], Xt[P26] - Xt[P25]
    mp = jo(Mp[[P25, P26]], dM).sort_values("d_YTD", ascending=False)
    save("T12b_imports_YTD_by_partner", pd.concat([mp.head(20), mp.tail(12)]), "T12: imports, 2026 against 2025, same months, top 20 and bottom 12 origins by change")
    Mc = piv(hI, ["chapter", "chapter_en", "group"]); Xc = piv(hE, ["chapter", "chapter_en", "group"])
    mc = jo(Mc[[P25, P26]], dM).sort_values("d_YTD", ascending=False)
    save("T12c_imports_YTD_by_chapter", pd.concat([mc.head(18), mc.tail(8)]), "T12: imports by HS chapter, largest year-to-date changes")
    save("X_imports_YTD_region_group", (Mrg[P26] - Mrg[P25]).unstack("group").reindex(index=RO, columns=GO).fillna(0), "imports: year-to-date change, region x goods group")
    xp_ = jo(Xp[[P25, P26]], dX).sort_values("d_YTD", ascending=False)
    save("X_exports_YTD_by_partner", pd.concat([xp_.head(25), xp_.tail(12)]), "exports, 2026 against 2025, same months, top 25 and bottom 12 destinations by change")
    xc = jo(Xc[[P25, P26]], dX).sort_values("d_YTD", ascending=False)
    save("X_exports_YTD_by_chapter", pd.concat([xc.head(18), xc.tail(8)]), "exports by HS chapter, largest year-to-date changes")
    save("X_exports_YTD_region_group", (Xrg[P26] - Xrg[P25]).unstack("group").reindex(index=RO, columns=GO).fillna(0), "exports: year-to-date change, region x goods group")
    wc = pd.concat({"x": Xc[SEL], "m": Mc.reindex(Xc.index.union(Mc.index)).fillna(0)[SEL]}, axis=1); wc.columns = [f"{a}_{b}" for a, b in wc.columns]
    save("X_world_chapters", wc.fillna(0), "world exports and imports by HS chapter, selected periods")
    save("X_exports_region_group", Xrg.reset_index().set_index(["region", "group"]), "exports, region x goods group, all periods")
    save("X_imports_region_group", Mrg.reset_index().set_index(["region", "group"]), "imports, region x goods group, all periods")

    # ---- T14 / F12 electronics and machinery
    def tri(groups, n):
        x = piv(hE[hE.group.isin(groups)], ["partner", "region"]); m = piv(hI[hI.group.isin(groups)], ["partner", "region"])
        ix = x.index.union(m.index); x, m = x.reindex(ix).fillna(0), m.reindex(ix).fillna(0)
        o = pd.concat({"x": x[S4], "m": m[S4], "b": (x - m)[S4]}, axis=1); o.columns = [f"{a}_{b}" for a, b in o.columns]
        o["two_way_" + P26] = x[P26] + m[P26]
        return o.sort_values("two_way_" + P26, ascending=False).head(n)
    save("T14a_elec_mach_by_partner", tri([EE, MI], 20), "T14: electronics plus machinery, exports, imports, balance by partner")
    save("T14b_electronics_by_partner", tri([EE], 16), "T14: electrical and electronics (HS 85) by partner")
    save("T14c_machinery_by_partner", tri([MI], 16), "T14: machinery and instruments (HS 84, 90-92) by partner")
    em = (Xrg - Mrg).reset_index(); em = em[em.group.isin([EE, MI])].groupby("region")[PERIODS].sum().reindex(RO).fillna(0)
    save("F12_elec_mach_balance_by_region", em, "F12: electronics plus machinery balance by region, all periods")
    save("X_reimports_by_chapter", piv(hI[hI.code == 142], ["chapter", "chapter_en"]).sort_values(P26, ascending=False).head(12)[SEL], "China's imports of Chinese-origin goods (code 142) by chapter")
    save("X_hk_exports_by_chapter", jo(piv(hE[hE.code == 110], ["chapter", "chapter_en"])[SEL]).sort_values(P26, ascending=False).head(14), "exports to Hong Kong by chapter")
    save("X_hk_imports_by_chapter", piv(hI[hI.code == 110], ["chapter", "chapter_en"]).sort_values(P26, ascending=False).head(8)[SEL], "imports from Hong Kong by chapter")

    # ---- T15 / F13 anatomy of exports to Hong Kong
    hk = hkp[hkp.code == 110].set_index("period")
    t15 = pd.DataFrame({"reported_exports_to_HK": hk.reported, "moved_out_total_23pct": -hk.moved, "round_trips_to_Mainland_23pct": hkl.loc["rt_cn_value"]})
    t15["onward_to_third_countries_23pct"] = t15.moved_out_total_23pct - t15.round_trips_to_Mainland_23pct
    t15["stays_on_HK_line"] = t15.reported_exports_to_HK - t15.moved_out_total_23pct
    for k_ in ("hk_own_use", "hk_gap", "hk_gap_gold", "hk_gap_ex_gold", "rt_hk_value", "reimports_gacc", "hk_imports_mainland_hkd_bn", "csd_gold_memo"):
        t15[k_] = hkl.loc[k_]
    t15["csd_rate_all_origins"] = hka["csd_rate_all_origins"]; t15["min_margin_implied"] = hka["min_margin_implied"]
    t15["hk_share_of_exports_pct"] = t15.reported_exports_to_HK / Xt.reindex(HKP) * 100
    t15 = t15.reindex(HKP)
    grow = lambda v: (v[P26] / v[P25] - 1) * 100 if v[P25] else np.nan
    t15b = pd.DataFrame({c: {"2025YTD": t15.loc[P25, c], "2026YTD": t15.loc[P26, c], "change": t15.loc[P26, c] - t15.loc[P25, c], "yoy_pct": grow(t15[c]),
                             "share_of_rise_pct": (t15.loc[P26, c] - t15.loc[P25, c]) / (t15.loc[P26, "reported_exports_to_HK"] - t15.loc[P25, "reported_exports_to_HK"]) * 100}
                         for c in ("reported_exports_to_HK", "onward_to_third_countries_23pct", "round_trips_to_Mainland_23pct", "hk_own_use", "hk_gap", "hk_gap_gold", "hk_gap_ex_gold", "reimports_gacc")}).T
    parts = t15b.loc[["onward_to_third_countries_23pct", "round_trips_to_Mainland_23pct", "hk_own_use", "hk_gap"]]
    chk("HK anatomy: the four parts add up to reported exports, both years", float((parts[["2025YTD", "2026YTD"]].sum() - t15b.loc["reported_exports_to_HK", ["2025YTD", "2026YTD"]]).abs().max()) < 0.01,
        f"{parts['2026YTD'].sum():.3f} vs {t15b.loc['reported_exports_to_HK', '2026YTD']:.3f}")
    save("T15b_hk_anatomy_like_for_like", t15b, "T15: exports to Hong Kong, like for like: each part's change, growth and share of the rise")
    chk("HK residual equals the workbook's line", float((t15.stays_on_HK_line - hkl.loc["hk_residual"]).abs().max()) < 0.06, f"max gap {float((t15.stays_on_HK_line - hkl.loc['hk_residual']).abs().max()):.3f}")
    save("T15_hk_anatomy", t15, "T15/F13: exports to Hong Kong: onward, round trips, what stays, own use, unexplained gap, gold")

    # ---- T22 sensitivity of the Hong Kong adjustment to the margin
    rows = []
    for p in ("2018", "2025", P25, P26):
        used, c_ = float(hka.loc[p, "margin_used"]), float(hka.loc[p, "csd_rate_all_origins"])
        rep, mov = hk_reg["reported"][p].reindex(RO).fillna(0), hk_reg["moved"][p].reindex(RO).fillna(0)
        for tag, m_ in (("0%", 0.0), (f"C&SD all-origins {c_*100:.1f}%", c_), ("23% (used)", used), ("25%", 0.25)):
            adj = rep + mov * (1 - m_) / (1 - used)
            r = {"period": p, "margin": tag}
            for reg in RO:
                r[reg] = adj[reg]
            r["US share pct"] = adj["United States"] / adj.sum() * 100
            r["ASEAN share pct"] = adj["ASEAN"] / adj.sum() * 100; r["EU-27 share pct"] = adj["EU-27"] / adj.sum() * 100
            rows.append(r)
        r = {"period": p, "margin": "reported (GACC)"}
        for reg in RO:
            r[reg] = rep[reg]
        r["US share pct"] = rep["United States"] / rep.sum() * 100; r["ASEAN share pct"] = rep["ASEAN"] / rep.sum() * 100; r["EU-27 share pct"] = rep["EU-27"] / rep.sum() * 100
        rows.append(r)
    save("T22_hk_sensitivity", pd.DataFrame(rows), "T22 (added by ruling D4): adjusted exports by region at four margins, 2018, 2025, 2025YTD, 2026YTD", index=False)

    # ---- T16 / F14 commodities
    for g_, tag in ((ENERGY, "energy"), (ORES, "ores"), (AGRI, "agri")):
        r_ = piv(hI[hI.group == g_], "region").reindex(RO).fillna(0); r_.loc["Total"] = r_.sum()
        save(f"T16_{tag}_imports_by_region", r_, f"T16{'/F14' if tag == 'energy' else ''}: {tag} imports by supplier region, all periods")
        p_ = jo(piv(hI[hI.group == g_], ["partner", "region"])[SEL]).sort_values("2025", ascending=False).head(18)
        save(f"T16_{tag}_imports_by_partner", p_, f"T16: {tag} imports, top 18 suppliers by 2025")

    # ---- T17 / T18 / F15 / F16 balances
    b = Br.copy(); b.loc["Total"] = b.sum(); save("T17_balance_by_region", b, "T17/F15: balance by region, all periods")
    x_ = Xr.copy(); x_.loc["Total"] = x_.sum(); save("X_exports_by_region", x_, "exports by region, all periods")
    m_ = Mr.copy(); m_.loc["Total"] = m_.sum(); save("X_imports_by_region", m_, "imports by region, all periods")
    bp = Bp.drop(index=[i for i in Bp.index if i[0] == CN142])
    o = pd.concat({"b": bp[S4], "x": Xp.loc[bp.index, ["2025", P26]], "m": Mp.loc[bp.index, ["2025", P26]]}, axis=1); o.columns = [f"{a}_{b}" for a, b in o.columns]
    o = o.sort_values("b_2025", ascending=False)
    save("T18_bilateral_balances", pd.concat([o.head(15), o.tail(15)]), "T18: 15 largest bilateral surpluses and deficits by 2025 (re-imports excluded)")
    f16 = pd.DataFrame({"B_2018": (Xrg - Mrg)["2018"], "B_2025": (Xrg - Mrg)["2025"], "d_2018_2025": (Xrg - Mrg)["2025"] - (Xrg - Mrg)["2018"],
                        "B_" + P25: (Xrg - Mrg)[P25], "B_" + P26: (Xrg - Mrg)[P26]})
    save("F16_balance_region_group", f16, "F16: balance by region x goods group, 2018, 2025, change, year to date")

    # ---- F11 gold by origin; other extras
    gp = piv(hI[hI.chapter == "7108"], ["partner", "region"]).sort_values(P26, ascending=False)
    extra = pd.DataFrame([gp.iloc[10:].sum(), gp.sum()], index=pd.MultiIndex.from_tuples([("Other origins", "-"), ("Total", "-")], names=gp.index.names))
    top = pd.concat([gp.head(10), extra])
    save("F11_gold_imports_by_origin", top, "F11/T12: gold (HS 7108) imports by origin, top 10 by 2026YTD, all periods")
    save("X_gold_exports_by_destination", piv(hE[hE.chapter == "7108"], ["partner", "region"]).sort_values(P26, ascending=False).head(6), "gold exports by destination")
    for reg, tag in (("United States", "us"), ("EU-27", "eu27"), ("ASEAN", "asean"), ("Middle East", "middle_east"), ("Africa", "africa"),
                     ("Russia & Central Asia", "russia_ca"), ("Japan & South Korea", "japan_korea"), ("Taiwan", "taiwan"), ("Latin America & Caribbean", "latam")):
        o = pd.concat({"x": Xrg.loc[reg].reindex(GO).fillna(0), "m": Mrg.loc[reg].reindex(GO).fillna(0)}, axis=1)
        o.columns = [f"{a}_{b}" for a, b in o.columns]
        save(f"X_region_{tag}_by_group", o, f"{reg}: exports and imports by goods group, all periods")
    ru = NAME[344]
    o = pd.concat({"x": piv(hE[hE.partner == ru], "group").reindex(GO).fillna(0), "m": piv(hI[hI.partner == ru], "group").reindex(GO).fillna(0)}, axis=1)
    o.columns = [f"{a}_{b}" for a, b in o.columns]; save("X_russia_by_group", o, "Russia: exports and imports by goods group, all periods")
    save("X_ch98_exports_by_destination", jo(piv(hE[hE.chapter == "98"], ["partner", "region"])[SEL]).sort_values("2025", ascending=False).head(15), "HS chapter 98 exports (no product detail) by destination")
    save("X_ships_ch89_by_destination", piv(hE[hE.chapter == "89"], ["partner", "region"]).sort_values("2025", ascending=False).head(10)[SEL], "ships (HS 89) exports by destination: flags of convenience")
    conc = {}
    for nm, P_ in (("exports", Xp), ("imports_ex_reimports", Mp.drop(index=[i for i in Mp.index if i[0] == CN142]))):
        s = P_ / P_.sum()
        conc[nm + "_HHI"] = (s ** 2).sum() * 10000
        conc[nm + "_top5_share_pct"] = pd.Series({p: s[p].nlargest(5).sum() * 100 for p in PERIODS})
        conc[nm + "_top10_share_pct"] = pd.Series({p: s[p].nlargest(10).sum() * 100 for p in PERIODS})
    save("X_concentration", pd.DataFrame(conc).T, "partner concentration: Herfindahl index and top-5 / top-10 shares")
    eu = pt[[i[1] == "EU-27" for i in pt.index]].sort_values("x_" + P26, ascending=False).head(14)
    save("X_eu_members", eu, "EU-27 members: exports, imports, balance")

    # ---- the newest month alone: this period less the period one month shorter, kept in v1's base (January-October only)
    OLD = os.path.join(HERE, "datapack", "base")
    if meta["months"] == 11 and os.path.exists(os.path.join(OLD, "hs_long.csv.gz")):
        po = pd.read_csv(os.path.join(OLD, "partner_long.csv"), dtype={"period": str}); ho = pd.read_csv(os.path.join(OLD, "hs_long.csv.gz"), dtype={"period": str, "chapter": str})
        ren = {"2025JO": P25, "2026JO": P26}
        po = po[po.period.isin(ren)].assign(period=lambda d_: d_.period.map(ren)); ho = ho[ho.period.isin(ren)].assign(period=lambda d_: d_.period.map(ren))
        out = []
        def month(new, old, key, kind, flow):
            n_ = new[new.flow == flow].pivot_table(index=key, columns="period", values="usd", aggfunc="sum"); o_ = old[old.flow == flow].pivot_table(index=key, columns="period", values="usd", aggfunc="sum")
            ix = n_.index.union(o_.index); m_ = (n_.reindex(index=ix, columns=[P25, P26]).fillna(0) - o_.reindex(index=ix, columns=[P25, P26]).fillna(0)) / 1e9
            for lab, r_ in m_.iterrows():
                out.append({"kind": kind, "item": lab, "flow": flow, "2025": r_[P25], "2026": r_[P26]})
        for fl in ("Export", "Import"):
            month(pl.assign(all="World"), po.assign(all="World"), "all", "world", fl); month(pl, po, "region", "region", fl); month(hs, ho, "group", "goods group", fl); month(pl, po, "partner", "partner", fl)
        lm = pd.DataFrame(out); lm["yoy_pct"] = np.where(lm["2025"].abs() > 1e-9, (lm["2026"] / lm["2025"].replace(0, np.nan) - 1) * 100, np.nan)
        lm = lm[(lm.kind != "partner") | (lm["2026"].abs() > 1) | (lm["2025"].abs() > 1)]
        w = lm[lm.kind == "world"].set_index("flow")
        chk(f"{MON[meta['months'] - 1]} 2026 alone: regions add up to the world, both flows", all(abs(lm[(lm.kind == "region") & (lm.flow == f)]["2026"].sum() - w.loc[f, "2026"]) < 1e-6 for f in ("Export", "Import")), f"exports {w.loc['Export', '2026']:.2f}, imports {w.loc['Import', '2026']:.2f}")
        save("X_latest_month", lm, f"{MON[meta['months'] - 1]} alone, 2026 against 2025: world, regions, goods groups, partners above US$1bn", index=False)

    # ---- key numbers, index, checks
    r1 = lambda df: json.loads(df.round(1).to_json())
    K = {"convention": "USD bn to one decimal; shares and growth in pct to one decimal; 2025YTD/2026YTD = " + f"{LAB} of each year ({meta['months']} months)",
         "T02": r1(T02.T), "exports_by_region": r1(Xr.T), "imports_by_region": r1(Mr.T), "balance_by_region": r1(Br.T),
         "exports_by_group": r1(Xg.T), "imports_by_group": r1(Mg.T), "balance_by_group": r1(Bg.T), "displacement_2018_2025": DISP,
         "months": meta["months"], "label": LAB, "emerging_six_share_pct": {p: round(float(Xr.loc[EMERGING, p].sum() / Xt[p] * 100), 1) for p in PERIODS}}
    json.dump(K, open(os.path.join(PACK, "key_numbers.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pd.DataFrame(INDEX, columns=["file", "rows", "what"]).to_csv(os.path.join(PACK, "INDEX.csv"), index=False, encoding="utf-8-sig")
    open(os.path.join(PACK, "checks.txt"), "w", encoding="utf-8").write("\n".join(CHECKS) + "\n")
    fails = [c for c in CHECKS if c.startswith("FAIL")]
    print(f"tables written: {len(INDEX)} files | checks: {len(CHECKS)} run, {len(fails)} failed")
    for c in fails + [c for c in CHECKS if "against" in c or "revised" in c or "residual" in c or "alone" in c or "anatomy" in c]:
        print("  ", c)


def show(name, n=None):
    d = pd.read_csv(os.path.join(PACK, name + ".csv"), encoding="utf-8-sig")
    if n:
        d = d.head(int(n))
    with pd.option_context("display.width", 260, "display.max_columns", 60, "display.max_rows", 400, "display.max_colwidth", 46,
                           "display.float_format", lambda v: f"{v:,.1f}"):
        print(f"== {name}"); print(d.to_string(index=False))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "base":
        base()
    elif cmd == "tables":
        tables()
    elif cmd == "show":
        for nm in sys.argv[2].split(","):
            show(nm, sys.argv[3] if len(sys.argv) > 3 else None)
    elif cmd == "index":
        print(pd.read_csv(os.path.join(PACK, "INDEX.csv"), encoding="utf-8-sig").to_string(index=False))
    else:
        print(__doc__)
