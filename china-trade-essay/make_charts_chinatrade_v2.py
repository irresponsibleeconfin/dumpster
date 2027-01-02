# -*- coding: utf-8 -*-
"""
make_charts_house_v10.py -- 不負責任 Research house chart template, v10.0.0 (PIS v10.0, 8 November 2026).
Lineage: the house helpers of make_charts_redistricting_v8.py as used in make_charts_dcsort_v1.py ("The Great
Re-Sort", 8 Nov 2026, 16 charts). Copy this file once per essay as make_charts_<code>_v<N>.py.

What changes per essay
  Sections 2, 4 and 5 below: ESSAY_TAG and N_FIGS; the DATA block; FOOT (chart footnotes) and CAPS (Word
  captions); one fig<n>() function per chart; KEY_NUMBERS; derived_checks(). Sections 1, 3 and 6 (house style,
  helpers, checks and main) never change.

Plain-language walkthrough
  1. DATA. Every number a chart plots sits in the DATA block with the source it came from. Approximate, estimated or
     reconstructed values are drawn hollow or hatched, and the caption says so. A line is never drawn across a gap
     with no published readings (dotted where a series continues).
  2. CAPTIONS. Each chart has two texts: a short ASCII footnote printed on the chart (FOOT) and the full Word caption
     (CAPS), written "Figure N. What is plotted, with the key values. Source: ... (dates). Caveats." The script
     writes all captions to captions.json, which the Word generator reads, so a chart and its caption always come
     from the same place.
  3. CHECKS (run before anything is drawn). The script opens the essay markdown and stops if: the [[FIG:n]] markers
     are not each present exactly once and in order 1..N; a key number plotted here does not appear in the essay
     text; a chart lacks a footnote or caption, a footnote is not ASCII, or a caption does not start "Figure N. ";
     or a derived value (shares, sums, weighted outcomes) no longer matches its inputs. It prints "checks OK" and
     only then draws. SKIP_CHECKS=1 draws drafts before the essay exists; never use it for a build.
  4. CHARTS. House dark theme: canvas 15 x 7 in at 180 dpi; figure #0f1117, axes #161b22, spines #30363d, grid
     #2d333b (y solid 0.8, x dotted 0.5); text #c9d1d9, titles #e6edf3, footnote #8b949e; palette blue #3b82f6,
     amber #f59e0b, green #22c55e, light blue #93c5fd, light red #fca5a5, red #ef4444, purple #a78bfa, grey #6b7280,
     light grey #9ca3af. Title 14 pt bold; panel titles 11.5 pt bold, left; legend 9.2 pt; ticks 9.5 pt; footnote
     7.8 pt, wrapped and centred at the foot. Chart text is ASCII only (the save step refuses anything else), except
     for figures listed in ALLOW_CJK (section 2), an exception ruled by the author, drawn with Noto Sans CJK. Every PNG is
     padded to exactly 15:7 so the Word generator places it at 624 x 291 px without distortion.
  5. OUTPUT. PNGs (fig<n>_<tag>.png) and captions.json go to the config's fig_dir; copies of the PNGs go to OUT_DIR.

How to run
      python make_charts_<code>_v<N>.py essay_config.json          -> all charts
      python make_charts_<code>_v<N>.py essay_config.json 4 9      -> only Figures 4 and 9 (checks always run in full)
  The config supplies the essay markdown (md_path) and the chart folder (fig_dir). Without a config, the
  environment variables ESSAY and CHART_DIR are used. OUT_DIR (environment) sets where copies go.

Worked example. Section 2 ships with one chart -- Figure 16 of "The Great Re-Sort" (scenario weights and the 2028
cohort), renumbered as Figure 1 -- so that the template runs as delivered. Replace it.
"""
import json
import os
import re
import shutil
import sys
import textwrap
from datetime import date, timedelta

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

plt.rcParams["text.parse_math"] = False
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["hatch.linewidth"] = 0.8


# =====================================================================================================
# 1. HOUSE STYLE  (PIS v10 Reference §23-EXT; never change)
# =====================================================================================================
FIG_BG, AX_BG, SPINE, GRID = "#0f1117", "#161b22", "#30363d", "#2d333b"
TXT, TITLE_C, FOOT_C = "#c9d1d9", "#e6edf3", "#8b949e"
BLUE, AMBER, GREEN, LBLUE, LRED, GREY, LGREY = "#3b82f6", "#f59e0b", "#22c55e", "#93c5fd", "#fca5a5", "#6b7280", "#9ca3af"
RED = "#ef4444"
PURPLE = "#a78bfa"
FIGSIZE, DPI = (15, 7), 180
CHART_DIR = os.environ.get("CHART_DIR", "/home/claude/charts/")
OUT_DIR = os.environ.get("OUT_DIR", "/mnt/user-data/outputs/charts/")
ESSAY = os.environ.get("ESSAY", "/home/claude/build/essay.md")
ARGS = sys.argv[1:]
if ARGS and ARGS[0].endswith(".json"):                  # the essay config: md_path and fig_dir govern
    _cfg = json.load(open(ARGS.pop(0), encoding="utf-8"))
    ESSAY, CHART_DIR = _cfg["md_path"], _cfg["fig_dir"]

# =====================================================================================================
# 2. DATA, FOOTNOTES AND CAPTIONS  (change for each essay)
# =====================================================================================================
ESSAY_TAG = "ct_v2"                         # file tag -> fig1_ct_v2.png
N_FIGS = 16
ALLOW_CJK = set()                           # no figure carries Chinese text
FIGFILES = {n: f"fig{n}_{ESSAY_TAG}.png" for n in range(1, N_FIGS + 1)}

# Every value below names its source. All series come from the essay's data pack (datapack_v2/*.csv), written by
# essay_data_chinatrade_v2.py from GACC's customs statistics online query platform through the three folder workbooks
# (retrieved 6 and 31 December 2026) and, for the Hong Kong adjustment, from C&SD data through China_Exports_HK_Adjusted.xlsx.
# January-November 2025 and 2026 cover eleven months: they sit on a hatched band, bars hatched and line points hollow.
import csv  # noqa: E402
from matplotlib.colors import TwoSlopeNorm, to_rgba  # noqa: E402

DATAPACK = os.environ.get("DATAPACK", os.path.join(os.path.dirname(os.path.abspath(ESSAY)), "datapack_v2"))
YEARS = [str(y) for y in range(2015, 2026)]
PERIODS = YEARS + ["2025YTD", "2026YTD"]
GOLD = "#facc15"                            # HS 7108 series only: one colour added to the house palette for gold


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def table(name):
    """A data-pack CSV keyed by its first column: {label: {column: value}}."""
    with open(os.path.join(DATAPACK, name + ".csv"), encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    hdr = rows[0]
    return {r[0]: {h: (_num(v) if _num(v) is not None else (v or None)) for h, v in zip(hdr, r)} for r in rows[1:]}


def ser(tab, label, periods=PERIODS):
    return [tab[label].get(p) for p in periods]


def col(tab, column, periods=PERIODS):
    return [tab[p].get(column) if p in tab else None for p in periods]


def add(*lists):
    return [sum((v or 0.0) for v in vals) for vals in zip(*lists)]


T02 = table("T02_aggregate")                      # GACC: exports, imports, balance, gold, re-imports, by period
F02 = table("F02_export_shares_by_region")        # GACC: export shares by destination region, %
F03 = table("F03_shares_reported_vs_adjusted")    # GACC and C&SD: shares as recorded and Hong Kong-adjusted (23%)
T07 = table("T07_similarity_by_region")           # this essay's Finger-Kreinin index on GACC HS 2-digit data
F05 = table("F05_exports_by_group")               # GACC: exports by goods group
F06T = table("F06_ev_by_type")                    # GACC: electric-car exports by HS code
F06R = table("F06_ev_by_region")                  # GACC: electric-car exports by destination region
F07 = table("F07_imports_by_group")               # GACC: imports by goods group
F08 = table("F08_balance_by_group")               # GACC: balance by goods group
F09 = table("F09_imports_by_category")            # GACC: imports by broad category
F11 = table("F11_gold_imports_by_origin")         # GACC: HS 7108 imports by origin
F12 = table("F12_elec_mach_balance_by_region")    # GACC: HS 84, 85 and 90-92 balance by region
T15 = table("T15_hk_anatomy")                     # GACC and C&SD: exports to Hong Kong decomposed at a 23% margin
T16E = table("T16_energy_imports_by_region")      # GACC: HS 27 imports by supplier region
T17 = table("T17_balance_by_region")              # GACC: balance by region
with open(os.path.join(DATAPACK, "F16_balance_region_group.csv"), encoding="utf-8-sig", newline="") as _fh:
    _rows16 = list(csv.reader(_fh))
F16 = {(r[0], r[1]): {h: _num(v) for h, v in zip(_rows16[0][2:], r[2:])} for r in _rows16[1:]}  # region x group

G = {   # goods-group labels as the data pack writes them
    "elec": "Electrical & electronics", "mach": "Machinery & instruments",
    "veh": "Other vehicles & transport equipment", "ev": "Electric cars (BEV & PHEV)",
    "met": "Metals & metal products", "gold": "Gold (HS 7108)", "tex": "Textiles, apparel, footwear & leather",
    "furn": "Furniture, toys & other manufactures", "agri": "Agri-food", "chem": "Chemicals, plastics & rubber",
    "en": "Energy", "ore": "Ores, minerals & other precious metals", "uncl": "Unclassified & e-commerce",
}
REGIONS = ["United States", "EU-27", "UK & other Europe", "ASEAN", "South & other Asia", "Middle East", "Africa",
           "Japan & South Korea", "Taiwan", "Latin America & Caribbean", "Canada & Oceania", "Russia & Central Asia",
           "Hong Kong & Macau", "China re-imports & n.e.s."]
OTHER_MFG = "Other manufactures (vehicles, chemicals, textiles, furniture, unclassified)"
COMMOD = "Commodities (energy, ores, agri-food)"

_JO = "Hatched band, hatched bars and hollow points: Jan-Nov 2025 and Jan-Nov 2026 (11 months)."
_SRC = "Source: GACC customs statistics platform via the folder workbooks (retrieved 6 and 31 Dec 2026)"

# ---- footnotes printed on the charts (ASCII only) ----
FOOT = {
    1: f"Bars: trade balance; lines: exports and imports. {_JO} {_SRC}; this essay's calculations.",
    2: f"Shares of China's exports by destination region as recorded by GACC. {_JO} {_SRC}.",
    3: (f"Solid: as recorded; dashed: Hong Kong-adjusted at a 23% re-export margin (estimate). {_JO} {_SRC}; C&SD; "
        f"this essay's calculations."),
    4: (f"Finger-Kreinin index (0-100) of China's export basket to each region against its basket to the United "
        f"States, HS 2-digit chapters; an upper bound. {_JO} Source: this essay's analysis of GACC data."),
    5: (f"Vehicles include electric cars; other = agri-food, energy, ores and gold. {_JO} {_SRC}; this essay's "
        f"chapter grouping."),
    6: f"HS 870360/70/80. Panel B 'other' covers the remaining regions. {_JO} {_SRC}.",
    7: (f"Ores and metals = HS 25-26, 71 (excl. gold) and metals; vehicles include electric cars; other manufactures: "
        f"textiles, furniture, toys, unclassified. {_JO} {_SRC}; this essay's chapter grouping."),
    8: (f"Stacked bars: balance by goods group (negative below zero); line: total balance. {_JO} {_SRC}; this essay's "
        f"grouping."),
    9: f"Other manufactures = vehicles, chemicals, textiles, furniture, toys and unclassified goods. {_JO} {_SRC}.",
    10: (f"Lines: surplus as recorded and excluding HS 7108 gold; bars: gold balance. {_JO} {_SRC}; this essay's "
         f"calculations."),
    11: f"HS 7108 imports by origin; other = Singapore, Japan, Kazakhstan, Germany and all other origins. {_JO} {_SRC}.",
    12: f"Electronics and machinery = HS 84, 85 and 90-92. {_JO} {_SRC}; this essay's calculations.",
    13: (f"Components estimated from C&SD data at a 23% re-export margin. {_JO} {_SRC}; C&SD; this essay's "
         f"calculations."),
    14: f"HS 27 imports by supplier region; other = all remaining regions. {_JO} {_SRC}.",
    15: f"Balance with each region as recorded by GACC. {_JO} {_SRC}.",
    16: ("Cells: balance (Panel A) and change in balance (Panel B), US$ bn, rounded; last column: region total to one "
         "decimal. Colours symmetric and clipped at +/-150. Vehicles include electric cars. Source: GACC customs "
         "statistics platform via the folder workbooks (retrieved 6 and 31 Dec 2026); this essay's grouping."),
}

_CSRC = ("Source: GACC (2026a), customs statistics online query platform, through the folder workbooks, retrieved 6 and "
         "31 December 2026")
_CJO = "January–November 2025 and 2026 are hatched because they cover eleven months."

# ---- Word captions: "Figure N. What is plotted, with the key values. Source: ... (dates). Caveats." ----
CAPS = {
    1: ("Figure 1. China's exports, imports and trade balance, 2015 to January–November 2026, US$ bn. The balance fell "
        "to US$350.9bn in 2018 and rose to a record US$1,180.2bn in 2025; in January–November 2026 exports were "
        "US$4,212.5bn (+23.4% like-for-like), imports US$3,052.4bn (+30.2%) and the balance US$1,160.1bn (+8.6%). "
        f"{_CSRC}; this essay's calculations. {_CJO}"),
    2: ("Figure 2. Shares of China's exports by destination region, 2015 to January–November 2026, % of the total. "
        "The United States fell from 19.2% in 2018 to 10.5% in January–November 2026 and ASEAN rose from 12.8% to "
        "18.8%; Hong Kong and Macau took 9.0% in 2025 and 10.7% in January–November 2026. "
        f"{_CSRC}; this essay's calculations. {_CJO}"),
    3: ("Figure 3. Shares of China's exports to the United States, ASEAN and the EU-27, as recorded and after the Hong "
        "Kong adjustment at a 23% re-export margin, 2015 to January–November 2026, %. The adjusted American share is "
        "20.4% in 2018 and 11.4% in 2025, against 19.2% and 11.1% as recorded; on the same months it fell from 11.6% "
        "to 10.8%, against 11.3% to 10.5%. "
        f"{_CSRC}; C&SD (2026); this essay's calculations (Appendix A). Adjusted values are estimates "
        f"[estimate][MEDIUM][C&SD re-exports; one assumed margin]. {_CJO}"),
    4: ("Figure 4. Similarity of China's export basket to each region with its basket to the United States, "
        "Finger–Kreinin index from 0 to 100 across HS chapters, 2015 to January–November 2026. ASEAN rose from 71.2 in "
        "2018 to 77.3 in 2024 and fell to 70.4 in January–November 2026; the world excluding the United States fell "
        "from 81.7 in 2018 to 75.5 in January–November 2026. Source: this essay's analysis of GACC (2026a) HS 2-digit data, retrieved 6 and "
        f"31 December 2026. The index is an upper bound at HS 2-digit. {_CJO}"),
    5: ("Figure 5. China's exports by goods group, 2015 to January–November 2026, US$ bn. Electronics rose from "
        "US$1,015.2bn in 2025 to US$1,279.5bn in eleven months of 2026; textiles and apparel rose from US$361.5bn in "
        "2018 to US$438.7bn in 2022 and were US$390.4bn in 2025. Vehicles include electric cars; other is agri-food, energy, ores and gold. "
        f"{_CSRC}; this essay's chapter grouping. {_CJO}"),
    6: ("Figure 6. Electric-car exports by type (Panel A) and by destination region (Panel B), 2015 to "
        "January–November 2026, US$ bn. In January–November 2026 plug-in hybrids earned US$40.8bn (+116.3%) and "
        "battery-electric cars US$53.7bn (+64.1%); the EU-27 bought US$26.5bn. HS 870360, 870370 and 870380. "
        f"{_CSRC}. {_CJO}"),
    7: ("Figure 7. China's imports by goods group, 2015 to January–November 2026, US$ bn. Energy imports peaked at "
        "US$535.7bn in 2022; imports of vehicles, aircraft and ships, electric cars apart, fell from US$113.2bn in 2018 to "
        "US$60.0bn in 2025 (the layer drawn adds electric cars, under US$4bn in every year); electronics reached "
        f"US$840.7bn in eleven months of 2026. {_CSRC}; this essay's chapter grouping. {_CJO}"),
    8: ("Figure 8. China's trade balance by goods group, 2015 to January–November 2026, US$ bn; the line is the total "
        "balance. The chemicals balance crossed zero in 2020 and reached US$131.3bn in 2025; vehicles, including "
        "electric cars, rose from near zero in 2018 to more than US$270bn in 2025; the gold deficit was US$205.5bn in "
        f"eleven months of 2026. {_CSRC}; this essay's grouping and calculations. {_CJO}"),
    9: ("Figure 9. China's imports by broad category, 2015 to January–November 2026, US$ bn. Other manufactures — "
        "vehicles, chemicals, textiles, furniture, toys and unclassified goods — fell from US$500.9bn in 2018 to "
        "US$426.6bn in 2025 and were US$397.3bn in eleven months of 2026; commodities reached US$949.9bn in 2025. "
        f"{_CSRC}; this essay's grouping. {_CJO}"),
    10: ("Figure 10. China's trade surplus as recorded and excluding gold (HS 7108), with the gold balance, 2015 to "
         "January–November 2026, US$ bn. Excluding gold, the surplus was US$1,256.3bn in 2025 and rose from "
         "US$1,140.6bn to US$1,365.6bn like-for-like (+19.7%), while the recorded surplus rose 8.6%; the gold deficit "
         f"was US$205.5bn in eleven months of 2026. {_CSRC}; this essay's calculations. {_CJO}"),
    11: ("Figure 11. China's gold imports (HS 7108) by origin, 2015 to January–November 2026, US$ bn. In "
         "January–November 2026 imports totalled US$230.2bn: Switzerland US$87.6bn, Hong Kong US$51.5bn and Australia "
         f"US$38.2bn. {_CSRC}. {_CJO}"),
    12: ("Figure 12. China's balance in electronics and machinery (HS 84, 85 and 90–92) by partner region, 2015 to "
         "January–November 2026, US$ bn. ASEAN moved from a deficit of US$5.4bn in 2018 to surpluses of US$142.4bn in "
         "2025 and US$209.7bn in eleven months of 2026; the deficit with Japan and South Korea reached US$191.8bn in "
         f"eleven months of 2026. {_CSRC}; this essay's calculations. {_CJO}"),
    13: ("Figure 13. China's recorded exports to Hong Kong divided into onward shipments to third countries, round "
         "trips to the Mainland, Hong Kong's own use and the gap C&SD does not record as imports of Mainland origin, "
         "2015 to January–November 2026, US$ bn; the dotted line is GACC's re-imports of Chinese-origin goods from all "
         "routes. Exports to Hong Kong rose from US$299.4bn in January–November 2025 to US$448.1bn a year later: round "
         "trips from US$88.8bn to US$140.2bn, the gap from US$56.5bn to US$122.2bn and onward shipments from "
         f"US$104.7bn to US$122.9bn. {_CSRC}; C&SD (2026); this essay's calculations (Section 8; Appendix A). "
         "Components are estimates at a 23% re-export margin [estimate][MEDIUM][C&SD re-exports; one assumed margin]. "
         f"{_CJO}"),
    14: ("Figure 14. China's energy imports (HS 27) by supplier region, 2015 to January–November 2026, US$ bn. "
         "Imports from the Middle East peaked at US$226.9bn in 2022; in eleven months of 2026 they were US$122.1bn, "
         f"level with Russia and Central Asia's US$119.6bn. {_CSRC}. {_CJO}"),
    15: ("Figure 15. China's trade balance with selected regions, 2015 to January–November 2026, US$ bn. In eleven "
         "months of 2026 the surplus with the EU-27 was US$345.5bn, with ASEAN US$336.4bn and with the United States "
         f"US$299.5bn; the deficit with Japan and South Korea was US$144.2bn. {_CSRC}. {_CJO}"),
    16: ("Figure 16. China's trade balance by region and goods group in 2025 (Panel A) and its change from 2018 to "
         "2025 (Panel B), US$ bn; the last column is each region's total. The 2025 surplus with the EU-27 was "
         "US$291.4bn, with ASEAN US$275.0bn and with Africa US$101.2bn. "
         f"{_CSRC}; this essay's grouping and calculations. Colours are scaled symmetrically and clipped at ±150; "
         "vehicles include electric cars."),
}


# =====================================================================================================
# 3. HELPERS  (house helpers; never change)
# =====================================================================================================


def style_axes(fig, ax, xgrid=False, ygrid=True):
    fig.patch.set_facecolor(FIG_BG)
    ax.set_facecolor(AX_BG)
    for s in ax.spines.values():
        s.set_color(SPINE)
    ax.tick_params(colors=TXT, labelsize=9.5)
    if ygrid:
        ax.yaxis.grid(True, color=GRID, lw=0.8)
    if xgrid:
        ax.xaxis.grid(True, color=GRID, lw=0.5, ls=":")
    ax.set_axisbelow(True)


def title(ax, s, size=14):
    ax.set_title(s, color=TITLE_C, fontsize=size, fontweight="bold", pad=14)


def ptitle(ax, s):
    ax.set_title(s, color=TITLE_C, fontsize=11.5, fontweight="bold", pad=10, loc="left")


def suptitle(fig, s):
    fig.suptitle(s, color=TITLE_C, fontsize=14, fontweight="bold", y=0.99)


def ylabel(ax, s):
    ax.set_ylabel(s, color=TXT, fontsize=11)


def xlabel(ax, s):
    ax.set_xlabel(s, color=TXT, fontsize=10.5)


def legend(ax, **kw):
    kw.setdefault("fontsize", 9.2)
    return ax.legend(facecolor=FIG_BG, edgecolor=SPINE, labelcolor=TXT, **kw)


def hatch_patch(colour, label):
    return Patch(facecolor="none", edgecolor=colour, hatch="///", label=label)


def note_box(ax, x, y, text, edge, **kw):
    return ax.text(x, y, text, color=TXT, fontsize=8.2, zorder=6,
                   bbox=dict(facecolor=AX_BG, edgecolor=edge, lw=0.7, alpha=0.9), **kw)


def footnote(fig, text, width=205):
    lines = textwrap.wrap(text, width=width)
    fig.text(0.5, 0.012, "\n".join(lines), ha="center", va="bottom", color=FOOT_C, fontsize=7.8)
    return 0.035 + 0.026 * len(lines)


def assert_ascii(fig):
    for t_ in fig.findobj(matplotlib.text.Text):
        s = t_.get_text()
        if any(ord(c) > 127 for c in s):
            raise ValueError(f"non-ASCII chart text: {s!r}")


def pad_to_ratio(path, ratio=15 / 7):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    if w / h > ratio:
        nw, nh = w, int(round(w / ratio))
    else:
        nw, nh = int(round(h * ratio)), h
    canvas = Image.new("RGB", (nw, nh), FIG_BG)
    canvas.paste(im, ((nw - w) // 2, (nh - h) // 2))
    canvas.save(path, dpi=(DPI, DPI))
    return nw, nh


def save(fig, n, band, top=1.0):
    fig.canvas.draw()
    if n not in ALLOW_CJK:
        assert_ascii(fig)
    fig.tight_layout(rect=[0, band, 1, top])
    path = os.path.join(CHART_DIR, FIGFILES[n])
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=FIG_BG)
    plt.close(fig)
    size = pad_to_ratio(path)
    shutil.copy(path, os.path.join(OUT_DIR, FIGFILES[n]))
    print(f"wrote {FIGFILES[n]} {size[0]}x{size[1]} (ratio {size[0] / size[1]:.4f})")


def D(s):
    return date(*(int(p) for p in s.split("-")))


def pct(ax, axis="y"):
    f = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(f)


def month_axis(ax, fmt="%b %Y"):
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter(fmt))
    for lab in ax.get_xticklabels():
        lab.set_rotation(0)



# =====================================================================================================
# 4. FIGURES  (one function per chart; change for each essay)
# =====================================================================================================


XY = list(range(11))                        # 2015 .. 2025
XJ = [11.8, 12.8]                           # Jan-Nov 2025, Jan-Nov 2026
XALL = XY + XJ
XLAB = YEARS + ["Jan-Nov\n2025", "Jan-Nov\n2026"]
USD = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}")


def yoy(vals):
    """Growth of January-November 2026 on January-November 2025, from the plotted series."""
    return f"{(vals[12] / vals[11] - 1) * 100:+.1f}%"


def period_axis(ax, xs=None, labels=None, small=False):
    xs, labels = xs or XALL, labels or XLAB
    ax.set_xticks(xs)
    ax.set_xticklabels(labels)
    ax.set_xlim(-0.7, xs[-1] + 0.7)
    lo = 11.25 if len(xs) == 13 else 11.3
    ax.axvspan(lo, xs[-1] + 0.55, facecolor="none", edgecolor=GREY, hatch="///", lw=0, alpha=0.35, zorder=0)
    ax.text((lo + xs[-1] + 0.55) / 2, 0.995, "Jan-Nov\n(11 months)", transform=ax.get_xaxis_transform(),
            ha="center", va="top", color=LGREY, fontsize=7.8)
    if small:
        ax.tick_params(axis="x", labelsize=8.2)


def plot_line(ax, vals, colour, label, lw=2.2, ls="-", ms=3.5, xs=None, jo_from=11):
    xs = xs or XALL
    ax.plot(xs[:jo_from], vals[:jo_from], color=colour, lw=lw, ls=ls, marker="o", ms=ms, label=label, zorder=3)
    jx = [x for x, v in zip(xs[jo_from:], vals[jo_from:]) if v is not None]
    jv = [v for v in vals[jo_from:] if v is not None]
    if jv:
        ax.plot(jx, jv, color=colour, lw=1.0, ls=":", marker="o", ms=6.5, mfc="none", mec=colour, mew=1.6, zorder=3)


def plot_stack(ax, layers, xs=None, jo_from=11, width=0.72):
    """layers: (values, colour, label); negative values stack below zero. Bars from jo_from on are hatched."""
    xs = xs or XALL
    pos, neg = [0.0] * len(xs), [0.0] * len(xs)
    for vals, colour, label in layers:
        for i, x in enumerate(xs):
            v = vals[i] or 0.0
            base = pos[i] if v >= 0 else neg[i]
            if i >= jo_from:
                ax.bar(x, v, width, bottom=base, facecolor=to_rgba(colour, 0.35), edgecolor=colour, hatch="///",
                       lw=0.6, zorder=2)
            else:
                ax.bar(x, v, width, bottom=base, color=colour, lw=0, zorder=2, label=label if i == 0 else None)
            if v >= 0:
                pos[i] += v
            else:
                neg[i] += v
    return pos, neg


def jo_handles(kind="both"):
    h = []
    if kind in ("both", "bar"):
        h.append(hatch_patch(LGREY, "Jan-Nov (11 months), hatched"))
    if kind in ("both", "line"):
        h.append(Line2D([], [], color=LGREY, ls=":", marker="o", mfc="none", mec=LGREY, ms=6, label="Jan-Nov (11 months), hollow"))
    return h


def legend_out(ax, extra=(), ncol=1):
    hs, ls = ax.get_legend_handles_labels()
    return legend(ax, handles=hs + list(extra), loc="upper left", bbox_to_anchor=(1.01, 1.0), borderaxespad=0.0,
                  ncol=ncol)


def tops(ax, pos, idx, vals, fmt="{:,.1f}", dy=0.012, xs=None):
    """Label bar tops with the official totals (vals), placed above the stacked height (pos)."""
    xs = xs or XALL
    ymax = ax.get_ylim()[1]
    for i in idx:
        ax.text(xs[i], pos[i] + dy * ymax, fmt.format(vals[i]), ha="center", va="bottom", color=TXT, fontsize=8.4)


def fig1():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    ex, im, bal = col(T02, "exports"), col(T02, "imports"), col(T02, "balance")
    plot_stack(ax, [(bal, GREEN, "Trade balance")], width=0.6)
    plot_line(ax, ex, BLUE, "Exports")
    plot_line(ax, im, AMBER, "Imports")
    period_axis(ax)
    ax.set_ylim(0, 4900)
    ax.yaxis.set_major_formatter(USD)
    ylabel(ax, "US$ bn")
    note_box(ax, 3, 700, f"2018 trough: {bal[3]:,.1f}", GREEN, ha="center")
    note_box(ax, 9.9, 1520, f"2025 record: {bal[10]:,.1f}", GREEN, ha="center")
    note_box(ax, 12.3, 1560, f"Jan-Nov 2026: {bal[12]:,.1f}\n({yoy(bal)} on Jan-Nov 2025)", GREEN, ha="center")
    note_box(ax, 9.0, 4480, f"Jan-Nov 2026: exports {ex[12]:,.1f} ({yoy(ex)}), imports {im[12]:,.1f} ({yoy(im)})", LGREY, ha="center")
    hs, ls = ax.get_legend_handles_labels()
    legend(ax, handles=hs + jo_handles(), loc="upper left", ncol=2)
    title(ax, "China's exports, imports and trade balance, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 1, footnote(fig, FOOT[1]))


def fig2():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=FIGSIZE)
    for a in (a1, a2):
        style_axes(fig, a)
        period_axis(a, small=True)
        pct(a)
        a.set_ylim(0, 23)
    for name, c in [("United States", BLUE), ("EU-27", PURPLE), ("Hong Kong & Macau", AMBER),
                    ("Japan & South Korea", LGREY)]:
        plot_line(a1, ser(F02, name), c, name)
    for name, c in [("ASEAN", GREEN), ("Latin America & Caribbean", LBLUE), ("Middle East", LRED), ("Africa", RED),
                    ("Russia & Central Asia", GREY), ("South & other Asia", AMBER)]:
        plot_line(a2, ser(F02, name), c, name)
    us = ser(F02, "United States")
    a1.annotate(f"{us[3]:.1f}%", (3, us[3]), xytext=(0, 9), textcoords="offset points", ha="center", color=BLUE, fontsize=8.6)
    a1.annotate(f"{us[12]:.1f}%", (12.8, us[12]), xytext=(8, -9), textcoords="offset points", ha="center", va="top", color=BLUE, fontsize=8.6)
    asean = ser(F02, "ASEAN")
    a2.annotate(f"{asean[3]:.1f}%", (3, asean[3]), xytext=(0, 9), textcoords="offset points", ha="center", color=GREEN, fontsize=8.6)
    a2.annotate(f"{asean[12]:.1f}%", (12.8, asean[12]), xytext=(0, 9), textcoords="offset points", ha="center", color=GREEN, fontsize=8.6)
    legend(a1, handles=a1.get_legend_handles_labels()[0] + jo_handles("line"), loc="lower left", ncol=2, fontsize=8.6)
    legend(a2, handles=a2.get_legend_handles_labels()[0], loc="upper left", ncol=2, fontsize=8.6)
    ylabel(a1, "% of China's exports")
    ptitle(a1, "A. United States, Europe, Japan-Korea and Hong Kong")
    ptitle(a2, "B. ASEAN and the emerging regions")
    suptitle(fig, "Where China's exports go: shares by destination region, 2015 to Jan-Nov 2026")
    save(fig, 2, footnote(fig, FOOT[2]), top=0.93)


def fig3():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    for name, c in [("United States", BLUE), ("ASEAN", GREEN), ("EU-27", PURPLE)]:
        plot_line(ax, ser(F03, f"{name} reported"), c, f"{name}, as recorded")
        plot_line(ax, ser(F03, f"{name} HK-adjusted 23%"), c, f"{name}, Hong Kong-adjusted (23% margin)", ls="--", lw=1.8)
    period_axis(ax)
    pct(ax)
    ax.set_ylim(0, 24)
    adj = ser(F03, "United States HK-adjusted 23%")
    for i, x, dx, dy in [(3, 3, 0, 9), (10, 10, 22, 4), (11, 11.8, 0, 9), (12, 12.8, 0, 9)]:
        ax.annotate(f"{adj[i]:.1f}%", (x, adj[i]), xytext=(dx, dy), textcoords="offset points", ha="center",
                    color=BLUE, fontsize=8.8)
    ylabel(ax, "% of China's exports")
    hs, ls = ax.get_legend_handles_labels()
    legend(ax, handles=hs + jo_handles("line"), loc="lower left", ncol=2)
    title(ax, "The Hong Kong adjustment deepens the US decline slightly (% of China's exports)")
    save(fig, 3, footnote(fig, FOOT[3]))


def fig4():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    plot_line(ax, ser(T07, "World excluding the United States"), TITLE_C, "World excluding the United States", lw=3.0)
    for name, c in [("EU-27", PURPLE), ("ASEAN", GREEN), ("Japan & South Korea", BLUE),
                    ("Latin America & Caribbean", LBLUE), ("Middle East", LRED), ("Africa", RED),
                    ("South & other Asia", AMBER), ("Hong Kong & Macau", GREY)]:
        plot_line(ax, ser(T07, name), c, name)
    period_axis(ax)
    ax.set_ylim(40, 95)
    a = ser(T07, "ASEAN")
    for i, x, dy in [(3, 3, 9), (12, 12.8, -15)]:
        ax.annotate(f"{a[i]:.1f}", (x, a[i]), xytext=(0, dy), textcoords="offset points", ha="center", color=GREEN,
                    fontsize=8.8)
    ylabel(ax, "Similarity with the US basket (0-100)")
    legend_out(ax, jo_handles("line"))
    title(ax, "How closely each region's basket from China matches its US basket (Finger-Kreinin, HS chapters)")
    save(fig, 4, footnote(fig, FOOT[4]))


def fig5():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    s = lambda k: ser(F05, G[k])  # noqa: E731
    layers = [(s("elec"), BLUE, "Electrical and electronics"), (s("mach"), LBLUE, "Machinery and instruments"),
              (add(s("veh"), s("ev")), GREEN, "Vehicles, incl. electric cars"), (s("chem"), PURPLE, "Chemicals"),
              (s("met"), GREY, "Metals"), (s("tex"), AMBER, "Textiles and apparel"),
              (s("furn"), LRED, "Furniture, toys and other"), (s("uncl"), RED, "Unclassified (chapters 98-99)"),
              (add(s("agri"), s("en"), s("ore"), s("gold")), LGREY, "Other: agri-food, energy, ores, gold")]
    pos, _ = plot_stack(ax, layers)
    period_axis(ax)
    ax.set_ylim(0, 4700)
    ax.yaxis.set_major_formatter(USD)
    tops(ax, pos, [0, 3, 7, 10, 11, 12], col(T02, "exports"))
    ylabel(ax, "US$ bn")
    legend_out(ax, jo_handles("bar"))
    title(ax, "What China sells: exports by goods group, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 5, footnote(fig, FOOT[5]))


def fig6():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=FIGSIZE)
    for a in (a1, a2):
        style_axes(fig, a)
    phev = add(ser(F06T, "PHEV petrol (870360)"), ser(F06T, "PHEV diesel (870370)"))
    bev = ser(F06T, "BEV (870380)")
    pos, _ = plot_stack(a1, [(bev, BLUE, "Battery-electric"), (phev, AMBER, "Plug-in hybrid")])
    named = [("EU-27", PURPLE), ("UK & other Europe", LBLUE), ("Latin America & Caribbean", GREEN), ("ASEAN", AMBER),
             ("Middle East", LRED), ("Russia & Central Asia", GREY), ("Canada & Oceania", BLUE)]
    rest = add(*[ser(F06R, r) for r in REGIONS if r not in dict(named)])
    pos2, _ = plot_stack(a2, [(ser(F06R, r), c, r) for r, c in named] + [(rest, LGREY, "Other regions")])
    for a, p in ((a1, pos), (a2, pos2)):
        period_axis(a, small=True)
        a.set_ylim(0, 112)
        tops(a, p, [10, 11, 12], ser(F05, G["ev"]))
    ylabel(a1, "US$ bn")
    legend(a1, handles=a1.get_legend_handles_labels()[0] + jo_handles("bar"), loc="upper left")
    legend(a2, handles=a2.get_legend_handles_labels()[0], loc="upper left", ncol=2, fontsize=8.4)
    ptitle(a1, "A. By type")
    ptitle(a2, "B. By destination region")
    suptitle(fig, "Electric-car exports by type and destination, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 6, footnote(fig, FOOT[6]), top=0.93)


def fig7():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    s = lambda k: ser(F07, G[k])  # noqa: E731
    layers = [(s("elec"), BLUE, "Electrical and electronics"), (s("mach"), LBLUE, "Machinery and instruments"),
              (s("en"), RED, "Energy"), (add(s("ore"), s("met")), GREY, "Ores and metals"),
              (s("agri"), GREEN, "Agri-food"), (s("chem"), PURPLE, "Chemicals"), (s("gold"), GOLD, "Gold (HS 7108)"),
              (add(s("veh"), s("ev")), LRED, "Vehicles, incl. electric cars"),
              (add(s("tex"), s("furn"), s("uncl")), LGREY, "Other manufactures")]
    pos, _ = plot_stack(ax, layers)
    period_axis(ax)
    ax.set_ylim(0, 3400)
    ax.yaxis.set_major_formatter(USD)
    tops(ax, pos, [0, 3, 7, 10, 11, 12], col(T02, "imports"))
    ylabel(ax, "US$ bn")
    legend_out(ax, jo_handles("bar"))
    title(ax, "What China buys: imports by goods group, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 7, footnote(fig, FOOT[7]))


def fig8():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    s = lambda k: ser(F08, G[k])  # noqa: E731
    layers = [(s("elec"), BLUE, "Electrical and electronics"), (s("mach"), LBLUE, "Machinery and instruments"),
              (add(s("veh"), s("ev")), LRED, "Vehicles, incl. electric cars"), (s("chem"), PURPLE, "Chemicals"),
              (add(s("tex"), s("furn")), AMBER, "Textiles, furniture and toys"),
              (add(s("met"), s("uncl")), LGREY, "Metals and unclassified"),
              (s("en"), RED, "Energy"), (s("ore"), GREY, "Ores"), (s("agri"), GREEN, "Agri-food"),
              (s("gold"), GOLD, "Gold (HS 7108)")]
    plot_stack(ax, layers)
    plot_line(ax, col(T02, "balance"), TITLE_C, "Total balance", lw=2.4)
    ax.axhline(0, color=LGREY, lw=0.9)
    period_axis(ax)
    ax.set_ylim(-1200, 2400)
    ax.yaxis.set_major_formatter(USD)
    ylabel(ax, "US$ bn")
    legend_out(ax, jo_handles())
    title(ax, "Where the surplus is made: trade balance by goods group, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 8, footnote(fig, FOOT[8]))


def fig9():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    for name, c, lab in [(COMMOD, RED, "Commodities: energy, ores, agri-food"),
                         ("Electrical & electronics", BLUE, "Electrical and electronics"),
                         (OTHER_MFG, AMBER, "Other manufactures"),
                         ("Machinery & instruments", LBLUE, "Machinery and instruments"),
                         ("Metals & metal products", LGREY, "Metals"), ("Gold (HS 7108)", GOLD, "Gold (HS 7108)")]:
        plot_line(ax, ser(F09, name), c, lab)
    period_axis(ax)
    ax.set_ylim(0, 1150)
    ax.yaxis.set_major_formatter(USD)
    om = ser(F09, OTHER_MFG)
    for i, x, dy in [(3, 3, -15), (10, 10, -15), (12, 12.8, -15)]:
        ax.annotate(f"{om[i]:,.1f}", (x, om[i]), xytext=(0, dy), textcoords="offset points", ha="center",
                    color=AMBER, fontsize=8.8)
    ylabel(ax, "US$ bn")
    hs, ls = ax.get_legend_handles_labels()
    legend(ax, handles=hs + jo_handles("line"), loc="upper left", ncol=2)
    title(ax, "The substitution line: imports by broad category, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 9, footnote(fig, FOOT[9]))


def fig10():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    plot_stack(ax, [(col(T02, "gold_balance"), GOLD, "Gold balance (HS 7108)")], width=0.6)
    bal, exg = col(T02, "balance"), col(T02, "balance_ex_gold")
    plot_line(ax, bal, BLUE, "Surplus as recorded")
    plot_line(ax, exg, AMBER, "Surplus excluding gold")
    ax.axhline(0, color=LGREY, lw=0.9)
    period_axis(ax)
    ax.set_ylim(-320, 1640)
    ax.yaxis.set_major_formatter(USD)
    note_box(ax, 7.6, 1440, f"2025 excl. gold: {exg[10]:,.1f}\nJan-Nov excl. gold: {exg[11]:,.1f} -> {exg[12]:,.1f} ({yoy(exg)})\n"
             f"Jan-Nov recorded: {bal[11]:,.1f} -> {bal[12]:,.1f} ({yoy(bal)})", AMBER, ha="center", va="center")
    gb = col(T02, "gold_balance")
    ax.annotate(f"{gb[12]:,.1f}", (12.8, gb[12]), xytext=(0, -13), textcoords="offset points", ha="center",
                color=GOLD, fontsize=8.8)
    ylabel(ax, "US$ bn")
    hs, ls = ax.get_legend_handles_labels()
    legend(ax, handles=hs + jo_handles(), loc="upper left")
    title(ax, "The surplus with and without gold, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 10, footnote(fig, FOOT[10]))


def fig11():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    named = [("Switzerland", LRED), ("Hong Kong SAR", AMBER), ("Australia", GREEN), ("Canada", LBLUE),
             ("South Africa", PURPLE), ("China (re-imports)", GREY)]
    other = add(*[ser(F11, k) for k in ("Singapore", "Japan", "Kazakhstan", "Germany", "Other origins")])
    pos, _ = plot_stack(ax, [(ser(F11, k), c, k) for k, c in named] + [(other, LGREY, "Other origins")])
    period_axis(ax)
    ax.set_ylim(0, 270)
    tops(ax, pos, [0, 3, 5, 10, 11, 12], ser(F11, "Total"))
    ylabel(ax, "US$ bn")
    hs, ls = ax.get_legend_handles_labels()
    legend(ax, handles=hs + jo_handles("bar"), loc="upper left", ncol=2)
    title(ax, "Where China's gold comes from: HS 7108 imports by origin, 2015 to Jan-Nov 2026 (US$ bn)")
    save(fig, 11, footnote(fig, FOOT[11]))


def fig12():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    for name, c in [("Hong Kong & Macau", AMBER), ("United States", BLUE), ("EU-27", PURPLE), ("ASEAN", GREEN),
                    ("Taiwan", RED), ("Japan & South Korea", LRED), ("China re-imports & n.e.s.", GREY)]:
        plot_line(ax, ser(F12, name), c, name if "re-imports" not in name else "China's re-imports")
    ax.axhline(0, color=LGREY, lw=0.9)
    period_axis(ax)
    ax.set_ylim(-240, 390)
    a = ser(F12, "ASEAN")
    ax.annotate(f"{a[12]:,.1f}", (12.8, a[12]), xytext=(0, 9), textcoords="offset points", ha="center", color=GREEN,
                fontsize=8.8)
    jk = ser(F12, "Japan & South Korea")
    ax.annotate(f"{jk[12]:,.1f}", (12.8, jk[12]), xytext=(0, -15), textcoords="offset points", ha="center",
                color=LRED, fontsize=8.8)
    ylabel(ax, "US$ bn")
    legend_out(ax, jo_handles("line"))
    title(ax, "The AI-hardware balance: electronics and machinery by partner region (US$ bn)")
    save(fig, 12, footnote(fig, FOOT[12]))


def fig13():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    c = lambda k: col(T15, k)  # noqa: E731
    layers = [(c("onward_to_third_countries_23pct"), BLUE, "Onward to third countries"),
              (c("round_trips_to_Mainland_23pct"), AMBER, "Round trips to the Mainland"),
              (c("hk_own_use"), GREEN, "Hong Kong's own use"),
              (c("hk_gap_ex_gold"), GREY, "Gap not recorded by C&SD, excl. gold"),
              (c("hk_gap_gold"), GOLD, "Gap: gold")]
    pos, _ = plot_stack(ax, layers)
    plot_line(ax, c("reimports_gacc"), TITLE_C, "GACC re-imports, all routes", lw=1.6, ls=":")
    period_axis(ax)
    ax.set_ylim(0, 530)
    tops(ax, pos, [0, 3, 10, 11, 12], c("reported_exports_to_HK"))
    ylabel(ax, "US$ bn")
    legend_out(ax, jo_handles())
    title(ax, "Exports to Hong Kong: onward trade, round trips, own use and the unexplained gap (US$ bn)")
    save(fig, 13, footnote(fig, FOOT[13]))


def fig14():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    named = [("Middle East", RED), ("Russia & Central Asia", PURPLE), ("ASEAN", GREEN), ("Africa", AMBER),
             ("Latin America & Caribbean", LBLUE), ("Canada & Oceania", BLUE), ("United States", GREY)]
    rest = add(*[ser(T16E, r) for r in REGIONS if r not in dict(named)])
    pos, _ = plot_stack(ax, [(ser(T16E, r), c, r) for r, c in named] + [(rest, LGREY, "Other regions")])
    period_axis(ax)
    ax.set_ylim(0, 640)
    tops(ax, pos, [0, 3, 7, 10, 11, 12], ser(T16E, "Total"))
    me, ru = ser(T16E, "Middle East"), ser(T16E, "Russia & Central Asia")
    note_box(ax, 3.2, 520, f"Middle East: {me[7]:,.1f} in 2022, {me[12]:,.1f} in Jan-Nov 2026\nRussia & Central Asia: "
             f"{ru[12]:,.1f} in Jan-Nov 2026", RED, ha="center")
    ylabel(ax, "US$ bn")
    legend_out(ax, jo_handles("bar"))
    title(ax, "Who supplies China's energy: HS 27 imports by supplier region (US$ bn)")
    save(fig, 14, footnote(fig, FOOT[14]))


def fig15():
    fig, ax = plt.subplots(figsize=FIGSIZE)
    style_axes(fig, ax)
    for name, c in [("United States", BLUE), ("EU-27", PURPLE), ("ASEAN", GREEN), ("Hong Kong & Macau", AMBER),
                    ("Africa", LBLUE), ("Middle East", LRED), ("Japan & South Korea", GREY), ("Taiwan", RED)]:
        plot_line(ax, ser(T17, name), c, name)
    ax.axhline(0, color=LGREY, lw=0.9)
    period_axis(ax)
    ax.set_ylim(-200, 450)
    for name, c, dy in [("EU-27", PURPLE, 9), ("ASEAN", GREEN, -15), ("United States", BLUE, -15),
                        ("Japan & South Korea", GREY, -15)]:
        v = ser(T17, name)[12]
        ax.annotate(f"{v:,.1f}", (12.8, v), xytext=(11, dy / 2), textcoords="offset points", ha="left", color=c,
                    fontsize=8.6)
    ylabel(ax, "US$ bn")
    legend_out(ax, jo_handles("line"))
    title(ax, "Who carries the surplus: China's balance with selected regions (US$ bn)")
    save(fig, 15, footnote(fig, FOOT[15]))


H16 = [("Elec.", ["elec"]), ("Mach.", ["mach"]), ("Vehicles", ["veh", "ev"]), ("Chem.", ["chem"]),
       ("Textiles,\nfurniture", ["tex", "furn"]), ("Metals,\nunclass.", ["met", "uncl"]), ("Energy", ["en"]),
       ("Ores", ["ore"]), ("Agri-food", ["agri"]), ("Gold", ["gold"])]


def grid16(field):
    m = []
    for r in REGIONS:
        row = [sum(F16[(r, G[k])][field] or 0.0 for k in keys) for _, keys in H16]
        m.append(row + [sum(F16[(r, G[k])][field] or 0.0 for k in G)])
    return np.array(m)


def fig16():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=FIGSIZE)
    norm = TwoSlopeNorm(vmin=-150, vcenter=0, vmax=150)
    for a, field, name in ((a1, "B_2025", "A. Balance in 2025"), (a2, "d_2018_2025", "B. Change, 2018 to 2025")):
        style_axes(fig, a, ygrid=False)
        m = grid16(field)
        a.imshow(np.clip(m, -150, 150), cmap="RdBu_r", norm=norm, aspect="auto")
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                v = m[i, j]
                txt = f"{v:,.1f}" if j == m.shape[1] - 1 else (f"{v:,.0f}" if abs(v) >= 0.5 else "0")
                a.text(j, i, txt, ha="center", va="center", fontsize=6.6,
                       color=FIG_BG if abs(v) < 95 else "#ffffff", fontweight="bold" if j == m.shape[1] - 1 else None)
        a.set_xticks(range(len(H16) + 1))
        a.set_xticklabels([h for h, _ in H16] + ["Total"], fontsize=7.4)
        a.set_yticks(range(len(REGIONS)))
        a.set_yticklabels([r.replace("China re-imports & n.e.s.", "China re-imports") for r in REGIONS] if a is a1 else [],
                          fontsize=8.0)
        a.axvline(len(H16) - 0.5, color=FIG_BG, lw=2.5)
        a.tick_params(length=0)
        ptitle(a, name + " (US$ bn)")
    suptitle(fig, "The surplus map: China's balance by region and goods group")
    save(fig, 16, footnote(fig, FOOT[16]), top=0.93)


FIGURES = {1: fig1, 2: fig2, 3: fig3, 4: fig4, 5: fig5, 6: fig6, 7: fig7, 8: fig8, 9: fig9, 10: fig10, 11: fig11,
           12: fig12, 13: fig13, 14: fig14, 15: fig15, 16: fig16}

# =====================================================================================================
# 5. KEY NUMBERS AND DERIVED CHECKS  (change for each essay)
# =====================================================================================================
# Strings that must appear in the essay text: each is a number a chart plots and the text states. KEY_EXPR computes the
# same number from the chart data, so derived_checks() fails if the data pack and the essay ever disagree.
KEY_EXPR = {
    "350.9": lambda: T02["2018"]["balance"], "1,180.2": lambda: T02["2025"]["balance"],
    "1,160.1": lambda: T02["2026YTD"]["balance"], "4,212.5": lambda: T02["2026YTD"]["exports"],
    "3,052.4": lambda: T02["2026YTD"]["imports"],
    "19.2%": lambda: F02["United States"]["2018"], "10.5%": lambda: F02["United States"]["2026YTD"],
    "12.8%": lambda: F02["ASEAN"]["2018"], "18.8%": lambda: F02["ASEAN"]["2026YTD"],
    "20.4%": lambda: F03["United States HK-adjusted 23%"]["2018"],
    "11.4%": lambda: F03["United States HK-adjusted 23%"]["2025"],
    "11.6%": lambda: F03["United States HK-adjusted 23%"]["2025YTD"],
    "10.8%": lambda: F03["United States HK-adjusted 23%"]["2026YTD"],
    "71.2": lambda: T07["ASEAN"]["2018"], "77.3": lambda: T07["ASEAN"]["2024"], "70.4": lambda: T07["ASEAN"]["2026YTD"],
    "81.7": lambda: T07["World excluding the United States"]["2018"],
    "75.5": lambda: T07["World excluding the United States"]["2026YTD"],
    "1,015.2": lambda: F05[G["elec"]]["2025"], "1,279.5": lambda: F05[G["elec"]]["2026YTD"],
    "390.4": lambda: F05[G["tex"]]["2025"],
    "40.8": lambda: F06T["PHEV petrol (870360)"]["2026YTD"], "53.7": lambda: F06T["BEV (870380)"]["2026YTD"],
    "26.5": lambda: F06R["EU-27"]["2026YTD"],
    "840.7": lambda: F07[G["elec"]]["2026YTD"], "535.7": lambda: F07[G["en"]]["2022"],
    "113.2": lambda: F07[G["veh"]]["2018"], "60.0": lambda: F07[G["veh"]]["2025"],
    "131.3": lambda: F08[G["chem"]]["2025"], "205.5": lambda: -F08[G["gold"]]["2026YTD"],
    "500.9": lambda: F09[OTHER_MFG]["2018"], "426.6": lambda: F09[OTHER_MFG]["2025"],
    "397.3": lambda: F09[OTHER_MFG]["2026YTD"], "949.9": lambda: F09[COMMOD]["2025"],
    "1,365.6": lambda: T02["2026YTD"]["balance_ex_gold"], "1,140.6": lambda: T02["2025YTD"]["balance_ex_gold"],
    "1,256.3": lambda: T02["2025"]["balance_ex_gold"],
    "230.2": lambda: F11["Total"]["2026YTD"], "87.6": lambda: F11["Switzerland"]["2026YTD"],
    "51.5": lambda: F11["Hong Kong SAR"]["2026YTD"], "38.2": lambda: F11["Australia"]["2026YTD"],
    "142.4": lambda: F12["ASEAN"]["2025"], "209.7": lambda: F12["ASEAN"]["2026YTD"],
    "191.8": lambda: -F12["Japan & South Korea"]["2026YTD"],
    "299.4": lambda: T15["2025YTD"]["reported_exports_to_HK"], "448.1": lambda: T15["2026YTD"]["reported_exports_to_HK"],
    "104.7": lambda: T15["2025YTD"]["onward_to_third_countries_23pct"],
    "122.9": lambda: T15["2026YTD"]["onward_to_third_countries_23pct"],
    "88.8": lambda: T15["2025YTD"]["round_trips_to_Mainland_23pct"],
    "140.2": lambda: T15["2026YTD"]["round_trips_to_Mainland_23pct"],
    "56.5": lambda: T15["2025YTD"]["hk_gap"], "122.2": lambda: T15["2026YTD"]["hk_gap"],
    "226.9": lambda: T16E["Middle East"]["2022"], "122.1": lambda: T16E["Middle East"]["2026YTD"],
    "119.6": lambda: T16E["Russia & Central Asia"]["2026YTD"],
    "345.5": lambda: T17["EU-27"]["2026YTD"], "336.4": lambda: T17["ASEAN"]["2026YTD"],
    "299.5": lambda: T17["United States"]["2026YTD"], "144.2": lambda: -T17["Japan & South Korea"]["2026YTD"],
    "291.4": lambda: grid16("B_2025")[REGIONS.index("EU-27"), -1],
    "275.0": lambda: grid16("B_2025")[REGIONS.index("ASEAN"), -1],
    "101.2": lambda: grid16("B_2025")[REGIONS.index("Africa"), -1],
}
KEY_NUMBERS = list(KEY_EXPR)


def derived_checks():
    """Derived values must match their inputs: one test per derived number; SystemExit on a mismatch."""
    bad = []
    for k, f in KEY_EXPR.items():
        got = f"{f():,.1f}" + ("%" if k.endswith("%") else "")
        if got != k:
            bad.append(f"{k} (data give {got})")
    for p in PERIODS:
        t = T02[p]
        if abs(t["exports"] - t["imports"] - t["balance"]) > 0.2:
            bad.append(f"T02 {p}: exports - imports != balance")
        if abs(t["balance"] - t["gold_balance"] - t["balance_ex_gold"]) > 0.2:
            bad.append(f"T02 {p}: balance excluding gold")
        if abs(sum(F05[g][p] for g in G.values()) - t["exports"]) > 0.5:
            bad.append(f"F05 {p}: groups do not sum to exports")
        if abs(sum(F07[g][p] for g in G.values()) - t["imports"]) > 0.5:
            bad.append(f"F07 {p}: groups do not sum to imports")
        if abs(sum(T17[r][p] for r in REGIONS) - t["balance"]) > 0.5:
            bad.append(f"T17 {p}: regions do not sum to the balance")
        if abs(sum(F11[k][p] for k in F11 if k != "Total") - F11["Total"][p]) > 0.3:
            bad.append(f"F11 {p}: origins do not sum to the total")
        if abs(sum(T16E[r][p] for r in REGIONS) - T16E["Total"][p]) > 0.3:
            bad.append(f"T16E {p}: regions do not sum to the total")
        if abs(sum(F06T[k][p] for k in F06T) - F05[G["ev"]][p]) > 0.2:
            bad.append(f"F06 {p}: electric-car types do not sum to the group")
        for g in G.values():
            if abs(F05[g][p] - F07[g][p] - F08[g][p]) > 0.2:
                bad.append(f"F08 {p}: {g} balance")
    for p in PERIODS:
        t = T15[p]
        parts = (t["onward_to_third_countries_23pct"] + t["round_trips_to_Mainland_23pct"] + t["hk_own_use"]
                 + t["hk_gap_ex_gold"] + t["hk_gap_gold"])
        if abs(parts - t["reported_exports_to_HK"]) > 0.3:
            bad.append(f"T15 {p}: parts do not sum to exports to Hong Kong")
    g25 = grid16("B_2025")
    for j, (_, keys) in enumerate(H16):
        if abs(g25[:, j].sum() - sum(F08[G[k]]["2025"] for k in keys)) > 0.5:
            bad.append(f"F16 column {j}: regions do not sum to the goods-group balance")
    if abs(g25[:, -1].sum() - T02["2025"]["balance"]) > 0.5:
        bad.append("F16: region totals do not sum to the 2025 balance")
    if bad:
        raise SystemExit("derived checks failed: " + "; ".join(bad))


# =====================================================================================================
# 6. CHECKS AND MAIN  (never change)
# =====================================================================================================
def run_checks():
    txt = open(ESSAY, encoding="utf-8").read()
    marks = [int(m) for m in re.findall(r"^\[\[FIG:(\d+)\]\]$", txt, flags=re.M)]
    if marks != list(range(1, N_FIGS + 1)):
        raise SystemExit(f"figure markers out of order or missing: {marks}")
    if sorted(FIGURES) != list(range(1, N_FIGS + 1)):
        raise SystemExit(f"FIGURES does not cover 1..{N_FIGS}: {sorted(FIGURES)}")
    missing = [k for k in KEY_NUMBERS if k not in txt]
    if missing:
        raise SystemExit(f"key numbers not found in essay text: {missing}")
    for n in range(1, N_FIGS + 1):
        if n not in FOOT or n not in CAPS:
            raise SystemExit(f"figure {n} lacks a footnote or caption")
        if n not in ALLOW_CJK and any(ord(c) > 127 for c in FOOT[n]):
            raise SystemExit(f"figure {n} footnote is not ASCII")
        if not CAPS[n].startswith(f"Figure {n}. "):
            raise SystemExit(f"caption {n} does not start 'Figure {n}. '")
        if "Source" not in CAPS[n]:
            raise SystemExit(f"caption {n} names no source")
    derived_checks()
    print("checks OK")


if __name__ == "__main__":
    print("make_charts house template v10.0.0 (PIS v10.0, 8 Nov 2026) | essay:", ESSAY)
    os.makedirs(CHART_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.environ.get("SKIP_CHECKS") != "1":
        run_checks()
    if ALLOW_CJK:                                       # Chinese glyphs fall back to Noto Sans CJK
        plt.rcParams["font.family"] = ["DejaVu Sans", "Noto Sans CJK TC", "Noto Sans CJK JP"]
    wanted = [int(a) for a in ARGS] or list(FIGURES)
    for n in wanted:
        FIGURES[n]()
    json.dump({str(n): {"file": FIGFILES[n], "cap": CAPS[n]} for n in FIGURES},
              open(os.path.join(CHART_DIR, "captions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("captions.json written")
