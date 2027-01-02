#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scan_stale_chinatrade_v2.py - moves the text of the ChinaTrade essay from January-October to January-November 2026 without losing a number.

    python3 -I -B scan_stale_chinatrade_v2.py FILE.md [FILE2.md ...] [--list]      # what is still January-October in these files
    python3 -I -B scan_stale_chinatrade_v2.py --map OUT.csv FILE.md [FILE2.md ...]   # each number of V1's text with its new value

It reads two data packs, datapack/ (V1, January-October 2025 and 2026) and datapack_v2/ (V2, January-November), and every number
with one decimal in the files.

SCAN. For each file, text and tables, how many numbers are
  stale      a January-October value of V1 that is no January-November value and no full-year value: change it
  current    a January-November value, or a full-year value that did not move
  other      in neither pack: from outside GACC and C&SD, or worked out in the text; check by hand
and every line that still names the old period. --list prints them one by one. Exit code 1 if anything is stale.

MAP. One row per number in the text, captions and source lines (the tables are written by make_tables_chinatrade_v2.py).
  status     moves      most likely a January-October value: 'new' is what the same cell of the pack says for January-November
             fixed      most likely a full-year value: it stays
             check      the pack has the number, but no cell that fits the sentence: an outside figure, or arithmetic done in the text
             outside    in neither pack: an outside source, or arithmetic done in the text
  fit        0 to 1: how well the cell's words (country, goods, flow, %, period) agree with the words next to the number. Above 0.85
             the reading is close to certain; below 0.75 compare it with 'other_readings' and with the pack before use.
  Readings that end in _YTD_change or _yoy_YTD_pct are worked out here from the pack's two same-months columns.

Limits. A small number can match by chance: the scan can call a stale 5.1 current because another 5.1 is right, and the map can offer
a wrong cell. Both are aids. The check that counts is the independent recomputation of every figure before the build.
"""
import csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OLDP, NEWP = os.path.join(HERE, "datapack"), os.path.join(HERE, "datapack_v2")
NUM = re.compile(r"(?<![\d,.])\d{1,3}(?:,\d{3})+\.\d(?!\d)|(?<![\d,.])\d+\.\d(?!\d)")
WORDS = re.compile(r"January\s*[–-]\s*October|Jan\s*[–-]\s*Oct|\bten[ -]months?\b|\b10 months\b|10 November 2026|to October 2026|"
                   r"6[–-]7 December 2026|were not pulled|not pulled|stand-in|stands? in for|no like-for-like C&SD", re.I)
PER = re.compile(r"(2025|2026)(JO|YTD)")
STOP = {"and", "the", "other", "of", "to", "n", "e", "s", "sar", "hs", "all", "partners", "total", "goods", "central", "pct", "used"}
SYN = {"united states": "united states american us", "electrical & electronics": "electronics", "machinery & instruments": "machinery",
       "hong kong & macau": "hong kong", "hong kong sar": "hong kong", "electric cars (bev & phev)": "electric cars",
       "other vehicles & transport equipment": "vehicles", "gold (hs 7108)": "gold", "japan & south korea": "japan korea",
       "furniture, toys & other manufactures": "furniture toys", "textiles, apparel, footwear & leather": "textiles",
       "chemicals, plastics & rubber": "chemicals", "ores, minerals & other precious metals": "ores",
       "unclassified & e-commerce": "unclassified", "latin america & caribbean": "latin america", "metals & metal products": "metals",
       "china re-imports & n.e.s.": "re-imports", "russia & central asia": "russia central asia", "russian federation": "russia",
       "uk & other europe": "uk europe", "canada & oceania": "canada oceania", "south & other asia": "south asia"}
FILEHINT = {"T16_energy": "energy", "F14": "energy", "T16_ores": "ores", "T16_agri": "agri-food", "T09": "electric cars", "F06": "electric cars",
            "F11": "gold", "X_gold": "gold", "T07": "similarity", "T22": "margin", "T14a": "electronics machinery", "T14b": "electronics",
            "T14c": "machinery", "F12": "electronics machinery", "X_ch98": "chapter 98", "X_ships": "ships", "X_reimports": "re-imports",
            "T15": "hong kong", "X_hk_exports": "hong kong", "X_hk_imports": "hong kong", "X_region_us": "united states",
            "X_region_eu27": "eu", "X_region_asean": "asean", "X_region_africa": "africa", "X_region_middle_east": "middle east",
            "X_region_taiwan": "taiwan", "X_region_latam": "latin america", "X_region_russia": "russia", "X_russia": "russia",
            "X_region_japan": "japan korea", "X_ev_imports": "electric cars"}


def fmt(v):
    return f"{abs(v):,.1f}"


def norm(s):
    return s.replace("JO26", "2026YTD").replace("_JO", "_YTD").replace("2025JO", "2025YTD").replace("2026JO", "2026YTD")


def cells(pack):
    """{(file, row label, column): value}, names in V2's spelling; a row label joins every text column and the chapter number."""
    out = {}
    for fn in sorted(os.listdir(pack)):
        if not fn.endswith(".csv") or fn == "INDEX.csv" or fn.startswith(("X_latest", "O_")):
            continue
        rows = list(csv.reader(open(os.path.join(pack, fn), encoding="utf-8-sig", newline="")))
        hdr = [norm(h) for h in rows[0]]
        text = [i for i, h in enumerate(hdr) if i == 0 or h in ("partner", "region", "group", "chapter", "chapter_en", "margin", "phase")]
        for r in rows[1:]:
            lab = " | ".join(norm(r[i]) for i in text if r[i] not in ("",))
            if fn.startswith("T03"):
                lab = re.sub(r"\d{4}YTD.*?(?= |$)", "YTD", lab)
            for i, h in enumerate(hdr):
                if i in text:
                    continue
                try:
                    out[(norm(fn[:-4]), lab, h)] = float(r[i])
                except ValueError:
                    pass
    # growth and change of every same-months pair, which the text uses more often than the files carry them
    for (f, lab, col), v in list(out.items()):
        for a, b in (((f, lab, col), (f, lab, col.replace("2026YTD", "2025YTD"))), ((f, lab, col), (f, lab.replace("2026YTD", "2025YTD"), col))):
            if a == b or b not in out or "sh_" in col or "pct" in col or f.startswith(("F02", "F03", "T07", "T22", "X_conc")):
                continue
            o = out[b]; out.setdefault((f, lab.replace("2026YTD", "like-for-like"), col.replace("2026YTD", "") + "_YTD_change"), v - o)
            if abs(o) > 0.05 and (o > 0) == (v > 0):
                out.setdefault((f, lab.replace("2026YTD", "like-for-like"), col.replace("2026YTD", "") + "_yoy_YTD_pct"), (v / o - 1) * 100)
    return out


def moving(key):
    f, lab, col = key
    return bool(PER.search(col) or PER.search(lab) or "_YTD" in col or f.startswith("T15b") or (f.startswith("T03") and "2026" in lab))


def words_of(s):
    s = s.lower()
    for k, v in SYN.items():
        if k in s:
            s = s.replace(k, v)
    return [w for w in re.findall(r"[a-z][a-z-]+", s) if w not in STOP and len(w) > 1]


def fit(key, left, right, sent, pct, period=""):
    """0 to 1: do the cell's words stand next to the number, and do unit, flow and period agree with the sentence?"""
    f, lab, col = key
    both = f.startswith(("F16", "X_exports_region_group", "X_imports_region_group", "X_exports_YTD_region", "X_imports_YTD_region"))
    lw = words_of(lab if both else lab.split(" | ")[0]) + words_of(next((v for k, v in FILEHINT.items() if f.startswith(k)), ""))
    if f.startswith(("T22", "X_exports_YTD_region", "X_imports_YTD_region")):
        lw += words_of(col)
    if f.startswith(("T15", "T02")):
        lw += [w for w in words_of(col.replace("_", " ").replace("pct", "").replace("23", "")) if w not in ("hk", "code", "ytd", "yoy", "change")]
    if "chapter" in f or f.startswith("T12c"):
        m = re.match(r"(\d\d)\b", lab); near = f"chapter {m.group(1)}" if m else ""
        if near and near in (left + right).lower():
            lw = ["chapter"]
    L, R, S = left.lower(), right.lower(), sent.lower(); got = 0.0
    for w in lw:
        pat = r"\b" + re.escape(w[:-1] if len(w) > 5 else w)
        got += 1.0 if re.search(pat, L) else 0.7 if re.search(pat, R) else 0.45 if re.search(pat, S) else 0.0
    score, tests = (2 * got / len(lw) if lw else 1.0), 2.0
    ispct = "pct" in col or col.startswith(("sh_", "phev_sh")) or "_sh_" in col or f.startswith(("F02", "F03")) or " pct" in lab
    score += 1.0 if ispct == pct else 0.0; tests += 1.0
    flow = {"x": "export|sold|bought|sales", "m": "import|suppl", "b": "surplus|deficit|balance|gap"}.get(col.split("_")[0]) or \
           ("import|suppl" if "import" in f.lower() else "export|sold|sales" if "export" in f.lower() or f.startswith(("T05", "T09", "F06")) else "surplus|deficit|balance" if "balance" in f or f.startswith("T18") else None)
    if flow:
        score += 1.0 if re.search(flow, L) else 0.6 if re.search(flow, S) else 0.0; tests += 1.0
    tests += 1.0
    if moving(key):
        score += 1.0 if period == "moving" else 0.6 if not period and re.search(MOVE, sent) else 0.0
    else:
        y = (re.findall(r"20\d\d", lab + " " + col) or [""])[-1]
        score += 1.0 if period and period == y else 0.6 if not period and y and y in sent else 0.0
    if ("contrib" in col or "share_of" in col) and not re.search("increase|rise|contribut|share of|supplied|added", S):
        score -= 0.5
    if "change" in col and not re.search("rose by|fell by|increase|added|change|more|by US", S):
        score -= 0.5
    return max(0.0, score / tests)


MOVE = r"2026|ten[ -]months?|January–October|like-for-like|a year earlier"
NEARP = re.compile(r"(20(?:1[5-9]|2[0-6]))(?!\d)|(ten[ -]months?|January–October|like-for-like|a year earlier)")


def near_period(line, a, b, m):
    """The period a number belongs to, from the words next to it: 'US$291.4bn in 2025' gives 2025; '' if the words do not say."""
    after = line[m.end():min(b, m.end() + 60)]; nxt = NUM.search(after)
    after = after[:nxt.start()] if nxt else after
    hit = NEARP.search(after)
    if not hit:
        before = line[max(a, m.start() - 60):m.start()]; prev = list(NUM.finditer(before))
        hits = list(NEARP.finditer(before[prev[-1].end():] if prev else before)); hit = hits[-1] if hits else None
    if not hit:
        return ""
    return "moving" if hit.group(2) or hit.group(1) == "2026" else hit.group(1)


def sentences(line):
    out, start = [], 0
    for m in re.finditer(r"(?<=[.!?;])\s+(?=[A-Z*\[“\"(])", line):
        out.append((start, m.start())); start = m.end()
    out.append((start, len(line)))
    return out


def read(pack):
    ytd, full = {}, set()
    for k, v in cells(pack).items():
        if moving(k):
            ytd.setdefault(fmt(v), " ".join(k))
        elif not k[2].endswith("2026"):
            full.add(fmt(v))
    return ytd, full


def scan(files, show):
    old, f1 = read(OLDP); new, f2 = read(NEWP); full = f1 | f2; bad = 0
    for path in files:
        n = {"stale": 0, "current": 0, "other": 0}; hits, words = [], []
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            for m in NUM.finditer(line):
                t = m.group(0)
                ctx = line[max(0, m.start() - 45): m.end() + 25].strip().replace("\n", " ")
                if t in old and t not in new and t not in full:
                    n["stale"] += 1; hits.append((i, t, old[t], ctx))
                else:
                    n["current" if t in new or t in full else "other"] += 1
            words += [(i, m.group(0), line[max(0, m.start() - 40): m.end() + 40].strip().replace("\n", " ")) for m in WORDS.finditer(line)]
        print(f"{os.path.basename(path)}: {sum(n.values())} one-decimal numbers: stale {n['stale']}, current {n['current']}, other {n['other']}; "
              f"old-period wording {len(words)} times")
        if show:
            for i, t, src, ctx in hits:
                print(f"  line {i}: {t}  [{src}]  ...{ctx}...")
            for i, w, ctx in words:
                print(f"  line {i}: wording '{w}'  ...{ctx}...")
        bad += n["stale"] + len(words)
    return 1 if bad else 0


def nmap(out, files):
    co, cn = cells(OLDP), cells(NEWP)
    byval = {}
    for k, v in co.items():
        byval.setdefault(fmt(v), []).append(k)
    rows, tot = [], {}
    for path in files:
        head = ""
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            line = line.rstrip("\n")
            if line.startswith("#"):
                head = line.strip("# ")[:60]
            if line.startswith(("|", "#", "Table:")):
                continue
            for m in NUM.finditer(line):
                t = m.group(0)
                a, b = next(((a, b) for a, b in sentences(line) if a <= m.start() < b), (0, len(line)))
                left, right, sent = line[max(a, m.start() - 90):m.start()], line[m.end():min(b, m.end() + 45)], line[a:b]
                pct = bool(re.match(r"( to \d+\.\d| and \d+\.\d)?%", line[m.end():m.end() + 14])); per = near_period(line, a, b, m)
                ks = byval.get(t, []); mv = [k for k in ks if moving(k)]; fx = [k for k in ks if not moving(k) and not k[2].endswith("2026")]
                rank = lambda L: sorted(((round(fit(k, left, right, sent, pct, per), 2), k) for k in L), key=lambda x: (-x[0], x[1][0][0] != "T", len(x[1][1])))
                rm, rf = rank(mv), rank(fx); best = new = oth = ""; ft = ""
                st = "outside" if not ks else "moves" if mv and (not fx or rm[0][0] >= rf[0][0]) else "fixed"
                if st == "moves":
                    ft, k = rm[0]; best = " / ".join(k); new = fmt(cn[k]) if k in cn else "not in the new list"
                    if k in cn and (cn[k] < 0) != (co[k] < 0):
                        new += " (sign changes)"
                    seen, o = {new}, []
                    for f_, k_ in rm[1:]:
                        nv = fmt(cn[k_]) if k_ in cn else "n/a"
                        if nv not in seen and len(o) < 4:
                            seen.add(nv); o.append(f"{nv} [{f_}] {' / '.join(k_)}")
                    oth = " ; ".join(o) + (f" ; or fixed [{rf[0][0]}] {' / '.join(rf[0][1])}" if fx and rf[0][0] > ft - 0.2 else "")
                elif st == "fixed":
                    ft, k = rf[0]; best = " / ".join(k); oth = f"or moves to {fmt(cn[rm[0][1]]) if rm[0][1] in cn else 'n/a'} [{rm[0][0]}] {' / '.join(rm[0][1])}" if mv and rm[0][0] > ft - 0.2 else ""
                if st != "outside" and ft < 0.7:
                    oth = f"{new or t} [{ft}] {best}" + (" ; " + oth if oth else ""); st, new, best = "check", "", ""
                kind = "source line" if line.startswith("Source:") else "key judgment" if re.match(r"\d+\. \*\*|\*\*\d+\.", line) else "text"
                rows.append([os.path.basename(path), i, head, kind, t, st, new, ft, best, oth, line[max(0, m.start() - 70): m.end() + 40]])
                tot[st] = tot.get(st, 0) + 1
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow("file line section kind old status new fit reading other_readings context".split()); w.writerows(rows)
    print(f"{os.path.basename(out)}: {len(rows)} numbers outside tables: " + ", ".join(f"{k} {v}" for k, v in sorted(tot.items(), key=lambda x: -x[1])))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--map" and len(a) > 2:
        nmap(a[1], a[2:])
    elif [x for x in a if not x.startswith("--")]:
        sys.exit(scan([x for x in a if not x.startswith("--")], "--list" in a))
    else:
        raise SystemExit(__doc__)
