# -*- coding: utf-8 -*-
"""cec_reader.py - shared reader for the Central Election Commission's open-data files ("voteData" package).

PLAIN WORDS. The CEC publishes each past election as five small tables: place names (elbase), candidates (elcand),
votes per polling station (elctks), party codes (elpaty) and turnout (elprof). The layout changed slightly over the
years (extra quote marks, one misspelt file name, some years with ready-made totals and some without). This file hides
those differences: give it a folder and it returns one clean table of candidates with their votes, checked against the
CEC's own count of valid votes."""
import csv, glob, os, re
import pandas as pd

ROOT = os.environ.get("CEC_ROOT", "/home/claude/v6/raw/cecmirror/voteData")


def _rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.reader(f):
            r = [c.strip().lstrip("'").strip() for c in r]
            if r and any(r):
                yield r


def _find(folder, stem):
    """Match elbase.csv, elbase_T1.csv, elbese.csv and similar."""
    pats = [stem + ".csv", stem + "_*.csv"]
    if stem == "elbase":
        pats += ["elbese.csv", "elbese_*.csv"]
    for p in pats:
        hit = sorted(glob.glob(os.path.join(folder, p)))
        if hit:
            return hit[0]
    return None


def read_base(folder):
    rows = [r[:6] for r in _rows(_find(folder, "elbase"))]
    return pd.DataFrame(rows, columns=["prv", "city", "area", "dept", "li", "name"])


def read_party(folder):
    return {r[0]: r[1] for r in _rows(_find(folder, "elpaty"))}


def read_cand(folder):
    cols = ["prv", "city", "area", "dept", "li", "no", "name", "pcode", "sex", "birth", "age", "born", "edu", "current", "win", "vice"]
    rows = [(r + [""] * 16)[:16] for r in _rows(_find(folder, "elcand"))]
    d = pd.DataFrame(rows, columns=cols)
    pt = read_party(folder)
    d["party"] = d.pcode.map(pt).fillna("無黨籍及未經政黨推薦")
    d["no"] = d.no.astype(int)
    return d


def read_votes(folder):
    """Village/station level rows only (no totals), plus the ready-made totals if the file has them."""
    rows = []
    for r in _rows(_find(folder, "elctks")):
        rows.append((r[0], r[1], r[2], r[3], r[4], r[5], int(r[6]), int(float(r[7]))))
    d = pd.DataFrame(rows, columns=["prv", "city", "area", "dept", "li", "stn", "no", "votes"])
    d["stn"] = d.stn.replace("", "0").map(lambda s: int(re.sub(r"\D", "", s) or 0))
    return d


def read_prof(folder):
    rows = []
    for r in _rows(_find(folder, "elprof")):
        rows.append((r[0], r[1], r[2], r[3], r[4], r[5], *[int(float(x or 0)) for x in r[6:10]]))
    d = pd.DataFrame(rows, columns=["prv", "city", "area", "dept", "li", "stn", "valid", "invalid", "cast", "electors"])
    d["stn"] = d.stn.replace("", "0").map(lambda s: int(re.sub(r"\D", "", s) or 0))
    return d


def leaf(d):
    """Keep only the finest rows (so totals already printed in the file are never double counted)."""
    s = d[d.stn > 0]
    if len(s):
        return s
    v = d[d.li != "0000"]
    if len(v):
        return v
    t = d[d.dept != "000"]
    if len(t):
        return t
    return d[(d.city != "000") | (d.prv != "00")]


def tally(folder, by=("prv", "city", "area")):
    """Candidate votes per race, with a check against the CEC's own valid-vote totals."""
    by = list(by)
    v = leaf(read_votes(folder)); p = leaf(read_prof(folder))
    t = v.groupby(by + ["no"], as_index=False).votes.sum()
    q = p.groupby(by, as_index=False)[["valid", "invalid", "cast", "electors"]].sum()
    chk = t.groupby(by, as_index=False).votes.sum().merge(q, on=by, how="outer")
    chk["gap"] = chk.votes - chk.valid
    return t, q, chk
