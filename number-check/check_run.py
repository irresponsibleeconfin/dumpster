#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (c) 2026 不負責任 Research (irresponsibleeconfin@gmail.com). MIT License: keep this line when you copy the file.
"""
check_run.py -- checks the numbers of a research run against its ledger and against the sources.
Version 2, 31 December 2026: adds like with like (S11), editions that move together, gaps to try again, and rows below a blank line.

Plain-language walkthrough
  A run folder holds a ledger (ledger.md: one row per figure, each with an ID) and a tagged draft, in which every figure
  is followed by the ID of its row:   CPI inflation was 3.7{L1}% in November.
  This script reads both and does what a careful junior would do with a ruler and a calculator:

    S1  Sourcing      every figure in the draft has a tag, the tag exists, and the row holds that figure
    S2  Freshness     each row with a Series ID is compared with the source again; revised or misread figures show up here.
                      Rows left on an older edition of a publication that another row has already moved on from are named
    S3  Arithmetic    every derived figure (K rows) is worked out again from its formula; ratios of different dates are named
    S4  Consistency   one series and period never appears with two values
    S10 Records       every "record", "peak" or "highest since" names where its series starts and how often it is read; where
                      the series is at hand, the script looks for a higher or lower reading
    S11 Like with like  two figures that are compared cover the same period; a limit in the row (domestic, excluding, expected)
                      is carried by the sentence; a part of a total is not set outside that total

  It cannot tell whether a sentence is true. For that it writes claims_to_check.md, the work list of the claim checker
  (references/claim-checker.md). That list also holds every gap ("could not be confirmed"), to be tried again on the last day.
  It never changes the draft, the ledger or the data.

What a tag can say
    3.7{L1}%           the figure in ledger row L1          3.7%{L1} works too
    0.9{K4}            the figure in derived row K4
    {L1,L2}            two rows that both hold the figure
    {-}                a number that needs no source (an example, an age); listed for one look
    {old}              a figure quoted from an earlier edition
    Table: ... {K12-K41}   a caption tag: the cells of the table, read row by row, are K12 to K41 in that order
  Older drafts that tag at the end of a sentence ("... 116.3% and 72.0% [K1]") are read as well, but less strictly.

Run
    python check_run.py RUN_FOLDER                     finds the newest ledger and tagged draft by itself
    python check_run.py RUN_FOLDER --plant 120         also plants 120 small errors in memory and reports how many it catches
    python check_run.py RUN_FOLDER --clean essay.md    also writes the draft without its tags, if nothing is wrong
  On Windows: drag the run folder onto check_run.bat, which sits beside this file.
  Other options: --draft FILE  --ledger FILE  --calc FILE  --run-date 2026-12-31  --offline  --out FOLDER
  Needs Python 3.8 or later and nothing else.
"""
import bisect, argparse, ast, csv, datetime as dt, json, math, os, random, re, sys, urllib.request
from pathlib import Path

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

VERSION = "2.1"
# ================================================================= words the script looks for (plain lists, safe to edit)
RECORD_WORDS = ["record high", "record low", "record highs", "record lows", "a record", "records", "all-time", "all time high",
                "peak", "peaks", "peaked", "trough", "highest", "lowest", "unprecedented", "first time", "never before",
                "紀錄", "歷史新高", "歷史新低", "歷史高位", "歷史低位", "史上", "有史以來", "新高", "新低", "最高", "最低", "見頂", "見底", "首次", "前所未有"]
RECORD_PATTERNS = [r"\brecord(?=\s+(?:close|closes|level|balance|margin|US\$|NT\$|HK\$|[\d¥£€$]))", r"\b\w+-year (?:high|low)\b",
                   r"\b(?:highest|lowest|largest|smallest|biggest|fastest|slowest|strongest|weakest|best|worst|first|most|least)\b[^.;]{0,40}?\bsince\b",
                   r"\d+\s*年(?:來|以來)?(?:新)?[高低]"]
WORD_FIGURES = [r"\b(?:halv(?:e|es|ed|ing)|(?<!first )(?<!second )(?<!first-)(?<!second-)half|two-thirds|one-third|(?:a|one) (?:third|quarter|fifth|tenth|twelfth)|three-quarters|doubl(?:e|es|ed|ing)|twice|tripl(?:e|es|ed|ing)|trebl(?:e|es|ed|ing)|quadrupl\w+|\w+fold)\b(?! (?:year|month|hour|day))",
                r"一半|減半|翻倍|翻一番|[兩三四五六七八九十]倍|[兩三四五六七八九十]分之"]
NOT_A_RECORD = r"track record|on record as|record date|record-keeping|for the record|peak-cycle|peak hours?|off-peak"
SWEEPING_WORDS = ["only", "every", "none", "always", "never", "all of", "in all", "still falling", "still rising",
                  "has stopped", "have stopped", "no other", "nowhere", "everywhere", "entirely", "唯一", "所有", "全部", "從未", "從來", "一直", "每一"]
SWEEPING_PATTERNS = [r"\bthe first\b(?! (?:quarter|half|week|month|year|day|round|draft|estimate|print|release|edition|section|part|two|three|four|five|six|nine|\d+)\b)"]
DOWN_WORDS = (r"\b(?:fell|falls?|fallen|falling|down|drop\w*|declin\w*|lower\w*|lost|loss\w*|los(?:e|es|ing)|shr[aiu]nk\w*|contract\w*|deficits?|outflows?|net sold|"
              r"minus|negative|slid|slump\w*|below|less|weak\w*|retreat\w*|slipp\w*|eas\w+|sold|cuts?|cutting|reduc\w*|discount|short(?:fall)?s?|gave up|narrow\w*|subtract\w*|"
              r"fewer|remov\w*|took|taken|takes|owe[sd]?|spare|slack|wiped|eras\w*|behind|under\w*|smaller|worse\w*|shed|trimm\w*|decreas\w*|tumbl\w*|plung\w*|collaps\w*|dip\w*|off)\b"
              r"|[跌減降縮負蝕輸少]|流出|赤字|逆差|回落")
COMPARING = (r"\b(?:larger|smaller|bigger|greater|compares? with|compared (?:with|to)|relative to|as (?:large|big|high|low|much|many|fast|deep) as|times as|far (?:below|above|more|less)|"
             r"(?:less|more|fewer|higher|lower|faster|slower) (?:\w+ ){0,3}than(?! (?:an? (?:year|month|quarter|week|decade|third|quarter)|in|last|it|they|expected|before|usual|ever|(?:about |around |US|NT|HK)?[£$€¥]?\d))|less (?!(?:than|so|to|of|and|or|through|by|in|on|than)\b)\w+|fewer (?!than\b)\w+|"
             r"versus|vs\.?|exceeds?|dwarf\w*|outpac\w*|outweigh\w*|overt(?:ake|akes|ook)|outnumber\w*)\b|[高低大細多少快慢]過|相比|對比|比起")
OUTSIDE = (r"\boutside\b|\bbeyond\b|\bnot (?:captured|counted|included|covered) (?:in|by)\b|\b(?:do|does|did) not (?:capture|count|include|cover)\b|\b(?:leaves?|left|leaving) out\b|\bexcluded from\b|"
           r"\boff the page\b|\bon top of\b|\bin addition to\b|\bnot in (?:it|them)\b|之外|以外|不包括|未計|未包括")
SCOPE = {  # a limit that a row states -> how it looks in the row, and what will do in the text around the figure
    "domestic only": (r"(?<!gross )\bdomestic\b(?! (?:product|demand))", r"domestic|resident|\bhome\b|onshore|local|本地|本土|國內"),
    "foreign only": (r"\bforeign\b(?!(?: |-)exchange)|\boverseas\b|\bnon-?residents?\b", r"foreign|overseas|abroad|non-?resident|external|offshore|海外|外資|外國|境外"),
    "less than the whole": (r"\bexclud\w*|\bexcept\b|\bex(?:cl)?\b[ .-]|\bexcl\.|\bnot including\b", r"exclud|except|\bex\b|excl\.|without|not including|outside|apart from|other than|\bleav\w+|less\b|core|撇除|扣除|不包括|不計|剔除"),
    "what is expected": (r"\bexpected\b|\bforecast\w*|\bprojected\b|\bprojections?\b|\bguidance\b|\bconsensus\b", r"expect|forecast|project|guid|consensus|estimat|target|plan|would|will\b|should|likely|impl|outlook|see[sn]?\b|by 20\d\d|預|料|估|目標|指引|展望"),
    "first estimates": (r"\bpreliminary\b|\bflash\b|\badvance estimate\b|\bprovisional\b", r"prelim|flash|advance|provisional|estimat|first|initial|初|快|預估")}
EDITIONS = r"\b(?:insights?|reports?|outlook|survey|bulletin|review|monitor|forecasts?|projections?|tracker|barometer|chartbook)\b|月報|季報|週報|周報|展望|報告"
GAPS = (r"\b(?:could|can|did|was|were|is|are|has|have|had)(?: not|n't)(?: \w+){0,2}? (?:confirmed|verified|retrieved|found|re-?opened|opened|located|identified|obtained|published|released|checked)\b|\bc(?:ould not|annot) be (?:confirm|verif|check|reach|open|traced)\w*|"
        r"\bno (?:[\w'-]+ ){0,7}?(?:was|were|is|are|has been|have been|could be) (?:found|retrieved|identified|published|located|available|confirmed)\b|\bnot (?:yet )?(?:available|reachable|published|released|confirmed|retrieved|re-?opened|found|verified|located|identified)\b|"
        r"\b(?:still )?(?:unconfirmed|unverified)\b|\b(?:to be|needs? to be|awaiting) confirm\w*|\bremains? to be (?:confirmed|seen in the data)\b|\[UNSOURCED\]|\bnot (?:a )?(?:full|complete|daily|weekly|monthly)(?: series)?\b(?= *(?:[.,;)]|$|series))|(?:未能|無法|未有|冇得|搵唔到|未)(?:獲)?(?:確認|證實|核實|公布|取得|搵到)|有待(?:確認|證實|公布)")
BANNED_SOURCES = r"wikipedia|wikimedia|wikiwand|baike\.baidu|fandom\.com|quora\.com|reddit\.com"

# ================================================================= numbers, units, dates
NUM = r"\d[\d,]*(?:\.\d+)?[½¼¾]?"
FRAC = {"½": .5, "¼": .25, "¾": .75}
UNIT = (r"%|per cent\b|percent\b|percentage points?\b|ppts?\b|pp\b|bps?\b|basis points?\b|萬億|万亿|兆|億|亿|萬|万|trillions?\b|trn\b|tn\b|billions?\b|bn\b|"
        r"millions?\b|mn\b|m\b|thousands?\b|k\b|x\b|times\b|(?:st|nd|rd|th) percentile\b|倍|厘|點子|個百分點|百分點")
SCALES = [(r"萬億|万亿|兆|trillion|\btrn\b|\btn\b", 1e12), (r"億|亿|billion|\bbn\b", 1e9), (r"million|\bmn\b|(?:^|[\s£$€¥])m\b", 1e6),
          (r"萬|万", 1e4), (r"thousand|\bk\b", 1e3)]
MON = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
ID = r"[A-Z]{1,2}\d{1,4}"

def number(s):
    """'1,502.1' -> (1502.1, how far it may differ after rounding)"""
    s = s.replace(",", ""); f = FRAC.get(s[-1], 0); s = s.rstrip("½¼¾")
    return float(s or 0) + f, (0.13 if f else 0.5 * 10 ** -(len(s.split(".")[1]) if "." in s else 0))

def unit_of(s):
    """what a unit says: ('pct', 1), ('pct', 0.01) for basis points, ('abs', 1e9) for billions, ('', 1) if it says nothing"""
    s = (s or "").strip()
    if not s: return "", 1.0
    if re.search(r"億|亿", s) and not re.search(r"萬億|万亿|兆", s): return "abs", 1e8
    if re.search(r"\bbps?\b|basis point|點子", s, re.I | re.A): return "pct", 0.01
    if re.search(r"%|per ?cent|\bpp\b|ppt|百分|厘", s, re.I | re.A): return "pct", 1.0
    for pat, k in SCALES:
        if re.search(pat, s, re.I | re.A): return "abs", k
    return "", 1.0

def dates_in(s):
    """every date in a cell, as dates; a month alone counts as its last day"""
    out = []; s = s or ""
    for m in re.finditer(r"(\d{4})-(\d{2})(?:-(\d{2}))?", s):
        try: out.append(dt.date(int(m[1]), int(m[2]), int(m[3])) if m[3] else month_end(int(m[1]), int(m[2])))
        except ValueError: pass
    years = [int(y) for y in re.findall(r"\b(20\d\d|19\d\d)\b", s)]
    for m in re.finditer(rf"(?:(\d{{1,2}})\s+)?({MON})\.?(?:\s+(\d{{4}}))?", s):
        y = int(m[3]) if m[3] else (years[-1] if years else None)
        if y is None: continue
        mo = MONTHS[m[2][:3].lower()]
        try: out.append(dt.date(y, mo, int(m[1])) if m[1] else month_end(y, mo))
        except ValueError: pass
    return out

def month_end(y, m): return dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)

STEP = {"A": 1, "Q": 4, "M": 12}
def period(s):
    """'2026-11', 'Nov 2026', '2026-Q3', '3Q26', '2026', '2026-11-20' -> (how often, position); None if it is not one of these"""
    s = (s or "").strip().rstrip(".")
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m: return "D", dt.date(int(m[1]), int(m[2]), int(m[3])).toordinal()
    m = re.fullmatch(rf"(\d{{1,2}})\s+({MON})\.?\s+(\d{{4}})", s)
    if m: return "D", dt.date(int(m[3]), MONTHS[m[2][:3].lower()], int(m[1])).toordinal()
    m = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", s)                                 # 2029-30 is a financial year, not a month
    if m: return "M", int(m[1]) * 12 + int(m[2]) - 1
    m = re.fullmatch(rf"({MON})\.?\s+(\d{{4}})", s)
    if m: return "M", int(m[2]) * 12 + MONTHS[m[1][:3].lower()] - 1
    m = re.fullmatch(r"(\d{4})[-\s]?Q([1-4])", s) or re.fullmatch(r"Q([1-4])\s+(\d{4})", s) or re.fullmatch(r"([1-4])Q(\d{2,4})", s)
    if m:
        a, b = int(m[1]), int(m[2]); y, q = (a, b) if a > 4 else (b, a)
        return "Q", (y + 2000 if y < 100 else y) * 4 + q - 1
    m = re.fullmatch(r"\d{4}", s)
    return ("A", int(s)) if m else None

def show(p):
    f, i = p
    return {"D": lambda: dt.date.fromordinal(i).isoformat(), "M": lambda: f"{i // 12}-{i % 12 + 1:02d}", "Q": lambda: f"{i // 4}-Q{i % 4 + 1}", "A": lambda: str(i)}[f]()

def place(d, f): return {"D": d.toordinal(), "M": d.year * 12 + d.month - 1, "Q": d.year * 4 + (d.month - 1) // 3, "A": d.year}[f]

# ================================================================= hiding the numbers that are not figures (dates, names, headings)
CURRENCY = r"RMB|CNY|CNH|USD|EUR|JPY|KRW|TWD|HKD|GBP|SGD|THB|INR|IDR|VND|MYR|PHP|BRL|AUD|CAD|CHF|Rs|Rp|RM"
NAMES = (r"(?:標普|日經|滬深|中證|羅素|富時|納指|納斯達克|東證|歐洲斯托克|財富)\s*\d+|S&P\s*(?:500|400|600|100)|Nikkei(?:\s+Stock Average)?\s*(?:225|400|500)|KOSPI\s*(?:200|100|50)|CSI\s*\d+|Russell\s*\d+|FTSE\s*(?:100|250|350)|(?:Euro\s*)?STOXX\s*(?:50|600)|"
         r"TOPIX\s*(?:Core\s*30|\d+)|Nasdaq[- ]?100|Fortune\s*\d+|TW50|Basel\s*3")
LABELS = r"\b(?:Tier|Level|Type|Phase|Article|Rule|Title|Stage|Group|Cap\.)\s*\d+\b(?![.,]?\d|\s*(?:%|per cent))"
HIDE = [(p, f) for p, f in (
    (r"!\[[^\]]*\]\([^)]*\)", 0), (r"(?<=\])\([^)\s]*\)", 0), (r"https?://\S+", 0), (r"`[^`\n]*`", 0), (r"\[\[[^\]]*\]\]", 0), (r"\[\^\d+\]", 0), (r"<!--.*?-->", re.S),
    (r"^#+\s*\d+(?:\.\d+)*\.?(?=\s)", re.M), (r"^\s*(?:[-*]\s+)?(?:\*\*)?\d+[.)]\s", re.M),
    (r"\b(?:Tables?|Figures?|Fig\.|Charts?|Exhibits?|Sections?|Appendix|Appendices|Chapters?|Parts?|Boxes|Box|Steps?|Scenarios?|Essays?|Notes?|Views?|Judg(?:e)?ments?)\s+\d+(?:\.\d+)*[A-Z]?(?:\s*(?:,|and|to|-|–)\s*\d+(?:\.\d+)*[A-Z]?)*", 0),
    (r"第\s*\d+\s*[章節部分季回期屆條]", 0), (r"[圖表]\s*\d+", 0),
    (NAMES, re.I), (LABELS, 0), (r"\bpp?\.\s*\d+(?:\s*[-–]\s*\d+)?", 0),
    (rf"\b\d{{1,2}}(?:\s*(?:-|–|to|and|or)\s*\d{{1,2}})?\s+{MON}\b(?:\s+\d{{4}})?", 0), (rf"\b{MON}\.?\s+\d{{1,2}}(?:\s*[-–]\s*\d{{1,2}})?(?:,\s*\d{{4}})?\b(?!\s*(?:%|per cent))", 0), (rf"\b{MON}\.?\s+\d{{4}}\b", 0),
    (r"\b\d{4}-\d{2}(?:-\d{2})?\b", 0), (r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", 0), (r"\d{2,4}\s*年(?:\s*\d{1,2}\s*月)?(?:\s*\d{1,2}\s*[日號])?", 0), (r"\d{1,2}\s*月(?:\s*\d{1,2}\s*[日號])?", 0),
    (r"(?<![$£€¥\d.,])\b(?:19|20)\d\d\s*[-–/]\s*(?:\d{4}|\d{2})\b(?!\.\d)", 0), (r"(?<![$£€¥\d.,])\b(?:19|20)\d\d[a-z]?\b(?![,.]\d|\s*(?:%|million|billion|thousand|trillion|companies|people))", 0), (r"\b(?:19|20)\d0s\b", 0),
    (r"\b[1-4]Q\s?\d{2,4}\b|\bQ[1-4]\b(?:\s*\d{4})?|\b[12]H\s?\d{2,4}\b|\bH[12]\b(?:\s*\d{4})?|\bFY\s?\d{2,4}(?:\s*[-/]\s*\d{2,4})?\b|\b\d{1,2}M\b(?:\s*\d{4})?", 0),
    (r"\b\d{1,2}[:.]\d{2}\s*(?:am|pm|a\.m\.|p\.m\.)|\b\d{1,2}:\d{2}\b", 0), (r"\b\d+(?:st|nd|rd|th)\b(?!\s+percentile)", 0),
    (r"\b\d+(?:\.\d+)?(?:-|–|\s(?=(?:year|month|week|day|hour|nm|nanometre)s?\b))(?:to-\d+-)?(?:year|month|week|day|hour|minute|quarter|page|nanometre|nm)s?\b(?:-old)?", 0),
    (rf"\b(?!(?:{CURRENCY})\d)[A-Za-z][A-Za-z.]*[-–]?\d+[A-Za-z\d-]*\b", 0))]
STOP_AT = r"^#+\s*(?:References|Bibliography|Works cited|Sources|參考|資料來源|文獻).*$"
CURLY, SQUARE = rf"\{{(?:-|old|\s*{ID}(?:\s*[-–,;]\s*{ID})*\s*)\}}", rf"\[\s*{ID}(?:\s*[-–,;]\s*{ID})*\s*\]"

def hidden(text, keep_units=True):
    """the text with dates, names, headings and tags blanked out; every character keeps its place"""
    t = re.sub(rf"{CURLY}|{SQUARE}", lambda m: "\x01" * len(m[0]), text)
    stop = re.search(STOP_AT, t, re.M)
    if stop: t = t[:stop.start()] + re.sub(r"[^\n]", "\x00", t[stop.start():])
    for pat, fl in HIDE: t = re.sub(pat, lambda m: re.sub(r"[^\n\x01]", "\x00", m[0]), t, flags=fl | re.A)
    return t

def figures(text):
    """every figure: text, place, sign, unit written after it"""
    t = hidden(text); out = []
    for m in re.finditer(NUM, t):
        s = m[0].rstrip(","); a = m.start(); b = a + len(s)
        if a and re.match(r"[A-Za-z.]", t[a - 1]) and not re.search(rf"(?:^|[^A-Za-z])(?:{CURRENCY})$", t[max(0, a - 5):a]): continue
        after = re.match(rf"(?:\x01+)?\s?({UNIT})?", t[b:], re.I | re.A); before = t[max(0, a - 5):a]
        neg = bool(re.search(r"(?:^|[\s(|~約])[−-](?:US|NT|HK|A|C|S)?[$£€¥]?$", before)) or before.endswith("−")
        money = bool(re.search(rf"(?:[$£€¥]|{CURRENCY})\s?$", before))
        plus = bool(re.search(r"\+(?:US|NT|HK|A|C|S)?[$£€¥]?$", before)); out.append({"s": s, "a": a, "b": b, "neg": neg, "plus": plus, "unit": (after[1] or "") if after else "", "money": money})
    return out

def soft(f):
    """a small count or a plain length of time: needs no tag"""
    return not f["unit"] and not f["money"] and "." not in f["s"] and "," not in f["s"] and float(f["s"].rstrip("½¼¾") or 0) <= 12

# ================================================================= reading the ledger and the calculations
def tables(text):
    """every markdown table: its caption line, heading cells and rows"""
    lines = text.split("\n"); i = 0
    while i < len(lines) - 1:
        if lines[i].lstrip().startswith("|") and re.fullmatch(r"\s*\|?[\s:|-]*-[\s:|-]*\|?\s*", lines[i + 1]):
            head = cells(lines[i]); rows = []; j = i + 2
            while j < len(lines):
                if lines[j].lstrip().startswith("|"): rows.append((j, cells(lines[j]))); j += 1; continue
                k = j                                                              # rows added below a blank line still belong to the table
                while k < len(lines) and not lines[k].strip(): k += 1
                if j < k < len(lines) and k - j <= 2 and lines[k].lstrip().startswith("|") and len(cells(lines[k])) == len(head) and not (k + 1 < len(lines) and re.fullmatch(r"\s*\|?[\s:|-]*-[\s:|-]*\|?\s*", lines[k + 1])): j = k; continue
                break
            yield i, head, rows; i = j
        else: i += 1

def cells(line): return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]

def column(head, *names):
    norm = [re.sub(r"[^a-z]", "", h.lower()) for h in head]
    for n in names:
        for i, h in enumerate(norm):
            if h == n: return i
    for n in names:
        for i, h in enumerate(norm):
            if h.startswith(n): return i
    return None

def values_in(cell):
    """the figures of one ledger cell"""
    out = []
    for f in figures(cell):
        x, tol = number(f["s"]); out.append({"v": -x if f["neg"] else x, "tol": tol, "unit": f["unit"]})
    return out

class Row(dict):
    __getattr__ = dict.get

def read_ledger(text):
    rows, repeated = {}, []
    want = {"claim": ("claim", "fact", "what", "measure"), "value": ("value", "result"), "unit": ("unit",), "period": ("period",), "series": ("seriesid", "series"),
            "basis": ("basis",), "vintage": ("vintage",), "coverage": ("coverage",), "source": ("source",), "tier": ("tier",), "published": ("published", "released"),
            "url": ("url", "address"), "formula": ("formula",), "dates": ("dates",)}
    seen = set()
    for _, head, body in tables(text):
        ic = column(head, "id")
        if ic is None or column(head, "value", "result") is None: continue
        ix = {k: column(head, *v) for k, v in want.items()}; seen |= {k for k, v in ix.items() if v is not None}
        for ln, c in body:
            rid = c[ic].strip("* ") if ic < len(c) else ""
            if not re.fullmatch(ID, rid): continue
            r = Row({k: (c[v] if v is not None and v < len(c) else "") for k, v in ix.items()}); r["id"] = rid; r["line"] = ln + 1
            r["vals"] = values_in(r["value"]); r["derived"] = ix["formula"] is not None; r["new"] = ix["series"] is not None or ix["basis"] is not None
            if rid in rows: repeated.append(rid)
            rows[rid] = r
    return rows, repeated, seen

def unread(text, rows):
    """lines that look like ledger rows but were not taken in"""
    out = {}
    for n, ln in enumerate(text.split("\n"), 1):
        m = re.match(rf"\s*\|\s*\**({ID})\**\s*\|", ln)
        if m and m[1] not in rows and re.match(r"[LK]\d", m[1]): out.setdefault(m[1], n)
    return out

def read_calc(text, rows):
    """an older calc.md: every number under the heading '## K1 ...' belongs to K1"""
    parts = re.split(rf"^#+\s+(K\d+)\b", text, flags=re.M)
    for rid, body in zip(parts[1::2], parts[2::2]):
        if rid not in rows:
            vals = [{"v": -number(f["s"])[0] if f["neg"] else number(f["s"])[0], "tol": number(f["s"])[1], "unit": f["unit"]} for f in figures(re.sub(rf"\b{ID}\b", " ", body))]
            rows[rid] = Row(id=rid, vals=vals, derived=True, block=True, claim=body.strip().split("\n")[0][:80], unit="", formula="", value="")

# ================================================================= the report
class Report:
    def __init__(self): self.fail, self.look, self.note, self.count, self.compared = [], [], [], {}, set()
    def bad(self, check, msg): self.fail.append((check, msg))
    def see(self, check, msg): self.look.append((check, msg))
    def say(self, check, msg): self.note.append((check, msg))
    def tally(self, key, n=1): self.count[key] = self.count.get(key, 0) + n

# ================================================================= S1: the draft against the ledger
def tag_ids(tag):
    """'{L1,L2}' -> [L1, L2];  '{K12-K15}' -> [K12, K13, K14, K15]"""
    out = []
    for part in re.split(r"[,;]", tag.strip("{}[] ")):
        m = re.fullmatch(rf"\s*([A-Z]{{1,2}})(\d+)\s*[-–]\s*([A-Z]{{1,2}})(\d+)\s*", part)
        if m and m[1] == m[3]: out += [f"{m[1]}{i}" for i in range(int(m[2]), int(m[4]) + 1)]
        elif part.strip(): out.append(part.strip())
    return out

def fits(f, val, row_unit):
    """does a figure in the text say what the ledger value says? -> 'yes', 'no', or 'unit' when only the unit is off"""
    x, tol = number(f["s"]); kt, st = unit_of(f["unit"]); kv, sv = unit_of(val["unit"] or row_unit); v = abs(val["v"])
    near = lambda p, q, t: abs(p - q) <= t + 1e-9 * max(1.0, abs(q))
    if kt and kv:
        if kt != kv: return "unit" if near(x, v, tol) else "no"
        if near(x * st, v * sv, tol * st): return "yes"
        return "unit" if near(x, v, tol) and st != sv else "no"
    if near(x, v, tol): return "yes"
    if not kt and kv == "abs" and x >= 1000 and "." not in f["s"]:                 # 182,000 written out; the ledger says 182 thousand
        zeros = len(f["s"].replace(",", "")) - len(f["s"].replace(",", "").rstrip("0")); return "yes" if near(x, round(v * sv, -zeros), 0.5) else "no"
    return "no"

def sentence(text, a, b):
    """the sentence around a figure"""
    lo = max([m.end() for m in re.finditer(r"(?<=[.!?;])\s+(?=[A-Z\"“‘(\[*])|[。！？；]|\n", text[:a])] or [0])
    m = re.search(r"[.!?](?=\s|$|\[|\*)|[。！？]|\n", text[b:]); hi = b + m.end() if m else len(text)
    return text[lo:hi].strip()

def plain(s): return re.sub(r"\s+", " ", re.sub(rf"{CURLY}|\*\*", "", s)).strip()
def short(s, n=170): s = plain(s); return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " ..."

def direction(f, val, row, sent):
    """the sign: a fall must read as a fall"""
    v = val["v"]
    if v < 0 and not f["neg"] and not re.search(DOWN_WORDS, sent, re.I): return f"{row.id} is negative ({row.value or v:}), but the sentence does not say that anything fell"
    lead = re.search(r"\b(?:fell|fallen|dropped|declined|down|shrank|contracted|slid|slumped)\s+(?:by\s+)?(?:about |around |some |nearly |almost |roughly |more than |a further )?$", sent[:sent.find(f["s"])], re.I)
    if v > 0 and lead and unit_of(f["unit"])[0] == "pct" and row.claim and not re.search(DOWN_WORDS, row.claim, re.I):
        return f"the sentence says a fall; {row.id} is positive ({row.value}) and its claim does not say fall"
    return ""

def wrong_sign(f, val): return (f["neg"] and val["v"] > 0) or (f["plus"] and val["v"] < 0)

ORDINAL = {"first": 1, "second": 2, "third": 3, "fourth": 4, "last": 4, "一": 1, "二": 2, "三": 3, "四": 4, "1": 1, "2": 2, "3": 3, "4": 4}
def when(sent):
    """the months, quarters and years a sentence names"""
    t = re.sub(rf"{CURLY}|{SQUARE}", " ", sent); months, quarters = [], []
    for m in re.finditer(rf"\b({MON})\b\.?(?:\s+(\d{{4}}))?", t, re.A): months.append((MONTHS[m[1][:3].lower()], int(m[2]) if m[2] else None))
    for m in re.finditer(r"(?:(\d{4})\s*年\s*)?(\d{1,2})\s*月", t): months.append((int(m[2]), int(m[1]) if m[1] else None))
    for m in re.finditer(r"\b(\d{4})-(\d{2})(?:-\d{2})?\b", t): months.append((int(m[2]), int(m[1])))
    for m in re.finditer(r"\b(first|second|third|fourth|last)[- ]quarter\b(?:\s+of\s+(\d{4}))?|第?([一二三四1-4])季|\bQ([1-4])\b(?:\s*(\d{4}))?|\b([1-4])Q(\d{2,4})\b", t, re.I):
        q = ORDINAL[(m[1] or m[3] or m[4] or m[6]).lower()]; y = m[2] or m[5] or m[7]; quarters.append((q, (int(y) + 2000 if len(y) == 2 else int(y)) if y else None))
    return months, quarters, [int(y) for y in re.findall(r"(?<![\d-])((?:19|20)\d\d)(?!\d|-\d\d-)", t)]

ANOTHER_TIME = r"\b(?:earlier|ago|before|since|same|turn|last year|previous|decade)\b|[前後]|以來|至今|同期|去年|上月"
def wrong_date(row, sent):
    """the right figure on the wrong date: the sentence names months or quarters and none is the row's. Comparisons are left to the claim checker"""
    p = period(row.period); months, quarters, _ = when(sent)
    if not p or p[0] == "A" or not months + quarters or re.search(ANOTHER_TIME, sent, re.I): return ""
    f, i = p; d = dt.date.fromordinal(i) if f == "D" else dt.date(i // 12, i % 12 + 1, 1) if f == "M" else dt.date(i // 4, i % 4 * 3 + 1, 1)
    q = (d.month - 1) // 3 + 1; same = lambda y: y in (None, d.year)
    ok = any(((n - 1) // 3 + 1 == q if f == "Q" else n == d.month) and same(y) for n, y in months) or any(n == q and same(y) for n, y in quarters)
    return "" if ok else f"{row.id} is for {row.period}, but the sentence names another date"

def above_of(text, a):
    """the caption lines of the table a place is in"""
    lines = text[:a].split("\n"); k = len(lines) - 1
    while k > 0 and lines[k].lstrip().startswith("|"): k -= 1
    return " ".join(lines[max(0, k - 2):k + 1])

def check_draft(text, rows, rep):
    strict = bool(re.search(CURLY, text)); figs = figures(text); matched = []; tick = lambda k: rep.tally(k)
    mixed = strict and any(i in rows for m in re.finditer(SQUARE, text) for i in tag_ids(m[0]))
    ranges = {}                                                                    # tables whose caption carries a tag
    lines = text.split("\n"); start = [0]
    for ln in lines: start.append(start[-1] + len(ln) + 1)
    newer = [strict and not mixed] * len(lines)                                    # does a line follow the newer style, with a tag on every figure?
    if mixed:                                                                      # an older text with newer pieces: settled for each table row, list item and paragraph
        k = 0
        while k < len(lines):
            e = k + 1
            if lines[k].strip() and not lines[k].lstrip().startswith("|"):
                while e < len(lines) and lines[e].strip() and not re.match(r"\s*(?:\||[-*+•]\s|\d+[.)]\s|#)", lines[e]): e += 1
            newer[k:e] = [bool(re.search(CURLY, "\n".join(lines[k:e])))] * (e - k); k = e
    for i, head, body in tables(text):
        above = " ".join(lines[max(0, i - 3):i]); tag = (re.findall(CURLY, above) if strict else []) or (re.findall(SQUARE, above) if mixed or not strict else [])
        if tag and (body and re.search(r"(?:^|\n)\s*(?:\*\*)?Tables?\b|^\s*表", "\n".join(lines[max(0, i - 3):i]), re.M)):
            ids = [x for t in tag for x in tag_ids(t)]
            ranges[(start[body[0][0]], start[body[-1][0] + 1])] = (ids, [0])
            ranges[(start[i], start[i + 1])] = ([], None)                          # the heading row holds labels
        else: ranges[(start[i], start[i + 1])] = ([], None)
    group = [(m.start(), m.end(), tag_ids(m[0])) for m in re.finditer(SQUARE, text)]; loose_ends = []
    for f in figs:
        sent = sentence(text, f["a"], f["b"]); after = text[f["b"]:]; where = short(sent)
        tab = next((v for (lo, hi), v in ranges.items() if lo <= f["a"] < hi), None)
        if tab is not None and tab[1] is None: continue
        own = newer[bisect.bisect_right(start, f["a"]) - 1]; t = re.match(rf"\s?(?:{UNIT})?\s?({CURLY})", after, re.I | re.A)
        if t:
            if tab is not None and tab[1] is not None: tab[1][0] += 1
            tag = t[1].strip("{} ")
            if tag == "-": tick("free"); rep.say("free", f"{f['s']}{f['unit']}  in: {where}"); continue
            if tag == "old": tick("old"); continue
            for rid in tag_ids(tag):
                r = rows.get(rid)
                if r is None: rep.bad("S1", f"{f['s']}: the ledger has no row {rid}. {where}"); continue
                if not r.vals: rep.bad("S1", f"{f['s']}: row {rid} holds no figure. {where}"); continue
                got = [fits(f, v, r.unit) for v in r.vals]
                if "yes" in got:
                    v = r.vals[got.index("yes")]; tick("figures"); matched.append((f, [rid]))
                    if wrong_sign(f, v): rep.bad("S1", f"the draft says {'−' if f['neg'] else '+'}{f['s']}{f['unit']}; {rid} holds {r.value}. {where}"); continue
                    d = direction(f, v, r, sent) if tab is None else ""; w = wrong_date(r, sent) if tab is None and not sent.startswith("|") else ""
                    if w: rep.see("S1", f"Date: {w}. {f['s']}{f['unit']} in: {where}")
                    if len(r.vals) > 1: tick("wide")
                    if d: rep.see("S1", f"Direction: {d}. {where}")
                elif "unit" in got: rep.bad("S1", f"{f['s']}{(' ' + f['unit']) if f['unit'] else ''}: the figure is right but the unit is not; {rid} is in {r.unit or 'no stated unit'}. {where}")
                else: rep.bad("S1", f"the draft says {f['s']}{f['unit']}; {rid} holds {r.value or 'other figures'}{(' ' + r.unit) if r.unit else ''}. {where}")
            continue
        if tab is not None and tab[0]:
            ids, pos = tab
            if "|" not in text[text.rfind("\n", 0, f["a"]) + 1:f["a"]].lstrip().lstrip("|"): continue      # the label column
            if strict and not (mixed and not re.search(CURLY, above_of(text, f["a"]))) and not any(rows.get(i, Row()).block for i in ids):          # cell by cell, in order
                rid = ids[pos[0]] if pos[0] < len(ids) else None; pos[0] += 1; r = rows.get(rid) if rid else None
                line = text[text.rfind("\n", 0, f["a"]) + 1:].split("\n")[0]
                if soft(f) and rid is None: continue
                if r is None or not r.vals: rep.bad("S1", f"table cell {f['s']}: {'the caption tag has no row left for it' if rid is None else f'the ledger has no figure in {rid}'}. {short(line, 120)}")
                elif "yes" in [fits(f, v, r.unit) for v in r.vals]:
                    tick("figures"); matched.append((f, [rid]))
                    if wrong_sign(f, r.vals[0]): rep.bad("S1", f"table cell {'−' if f['neg'] else '+'}{f['s']}: {rid} holds {r.value}. {short(line, 120)}")
                else: rep.bad("S1", f"table cell {f['s']}: {rid} holds {r.value} {r.unit}. {short(line, 120)}")
            else:
                hit = next((i for i in ids if any(fits(f, v, rows[i].unit) == "yes" for v in rows.get(i, Row(vals=[])).vals)), None)
                if hit: tick("loose"); matched.append((f, ids))
                elif not soft(f): rep.see("S1", f"table figure {f['s']} is not in {', '.join(ids)}. {short(text[text.rfind(chr(10), 0, f['a']) + 1:].split(chr(10))[0], 120)}")
            continue
        if soft(f): tick("small"); continue
        if own and re.match(r"\s*(?:#|Tables?\b|Figures?\b|Charts?\b|\*\*?(?:Table|Figure|Chart)|[圖表])", text[text.rfind("\n", 0, f["a"]) + 1:]):
            loose_ends.append((f, where)); continue
        if own: rep.bad("S1", f"no tag on {f['s']}{f['unit']}. {where}"); continue
        # an older draft: the tags at the end of the clause cover the figures before them
        para_end = text.find("\n\n", f["b"]); para_end = len(text) if para_end < 0 else para_end; para_start = text.rfind("\n\n", 0, f["a"]) + 1
        nxt = [g for g in group if f["b"] <= g[0] < para_end]; run = []
        for k, g in enumerate(nxt):
            if k and re.search(r"\w", text[nxt[k - 1][1]:g[0]]): break
            run += g[2]
        near = run or [x for g in group if para_start <= g[0] < para_end for x in g[2]]
        look = lambda ids: next((i for i in ids if any(fits(f, v, rows[i].unit) == "yes" for v in rows.get(i, Row(vals=[])).vals)), None)
        every = list(dict.fromkeys(near + [x for g in group if para_start <= g[0] < para_end for x in g[2]]))
        if look(every): tick("loose"); matched.append((f, every)); continue
        if not near: rep.see("S1", f"no tag near {f['s']}{f['unit']}. {where}")
        else: rep.see("S1", f"{f['s']}{f['unit']} is not in {', '.join(dict.fromkeys(near))}. {where}")
    said = {(f["s"], unit_of(f["unit"])) for f, _ in matched}
    for f, where in loose_ends:                                                    # a heading or caption repeats a figure of the text, or needs a tag
        if (f["s"], unit_of(f["unit"])) in said: tick("repeats")
        else: rep.bad("S1", f"no tag on {f['s']}{f['unit']} in a heading or caption, and the text does not hold it. {where}")
    return strict, mixed, matched

def plant(text, rows, matched, n, seed=7):
    """small errors, one at a time and only in memory: how many would the check above have caught?"""
    rnd = random.Random(seed); caught = 0; missed = []; tried = 0
    if not matched: return 0, 0, []
    while tried < n:
        f, ids = rnd.choice(matched); s = f["s"]; k = [i for i, c in enumerate(s) if c.isdigit()]
        if rnd.random() < .2 and len(k) > 1:
            i = rnd.randrange(len(k) - 1); c = list(s); c[k[i]], c[k[i + 1]] = c[k[i + 1]], c[k[i]]; new = "".join(c)
        else: i = rnd.choice(k); new = s[:i] + rnd.choice([d for d in "0123456789" if d != s[i]]) + s[i + 1:]
        if number(new)[0] == number(s)[0]: continue
        tried += 1; g = dict(f, s=new)
        if any(fits(g, v, rows[i].unit) == "yes" for i in ids if i in rows for v in rows[i].vals): missed.append(f"{s} -> {new} ({', '.join(ids[:3])}{' ...' if len(ids) > 3 else ''})")
        else: caught += 1
    return caught, tried, missed

# ================================================================= the ledger itself, S3 and S4
def check_ledger(rows, repeated, seen, rep, run_date):
    for rid in dict.fromkeys(repeated): rep.bad("S1", f"ledger: the ID {rid} is used twice")
    for r in rows.values():
        if r.derived: continue
        if re.search(BANNED_SOURCES, f"{r.source} {r.url}", re.I) or re.match(r"\s*3", r.tier or ""): rep.bad("S1", f"{r.id} rests on a banned source: {short(r.source, 60)}")
        if not r.vals: rep.tally("text rows"); continue
        rep.tally("ledger figures")
        if len(r.vals) > 1: rep.tally("wide rows"); (rep.see if r.new else rep.say)("S1", f"{r.id} holds {len(r.vals)} figures. One figure per row makes the check exact")
        if r.new:
            gap = [n for n, k in (("unit", "unit"), ("period", "period"), ("source", "source"), ("release date", "published")) if not r[k]]
            if gap: rep.bad("S1", f"{r.id} has no {', no '.join(gap)}")
            if not r.basis and unit_of(r.unit)[0] == "pct": rep.see("S4", f"{r.id} ({short(r.claim, 60)}) has no basis: on a year earlier, annualised, seasonally adjusted?")
        cadence = re.search(r"\b(daily|weekly|monthly|quarterly|annual)\b", r.vintage or "", re.I); d = dates_in(r.published)
        if cadence and d:
            age, limit = (run_date - max(d)).days, {"daily": 5, "weekly": 10, "monthly": 45, "quarterly": 130, "annual": 400}[cadence[1].lower()]
            if age > limit: rep.see("S2", f"{r.id} comes from a {cadence[1].lower()} source and is {age} days old ({max(d)}). Look for a newer edition: {short(r.source, 70)}")
    seen_at = {}
    for r in rows.values():
        if r.series and r.period and len(r.vals) == 1:
            k = (re.sub(r"\s+", " ", r.series.strip()), r.period.strip(), re.sub(r"[^a-z]", "", (r.vintage or "").lower())[:6])
            if k in seen_at and abs(seen_at[k].vals[0]["v"] - r.vals[0]["v"]) > max(seen_at[k].vals[0]["tol"], r.vals[0]["tol"]):
                rep.bad("S4", f"{seen_at[k].id} and {r.id} are the same series and period but hold {seen_at[k].value} and {r.value}")
            seen_at[k] = r

OVER_TIME = {"pct": lambda new, old: (new / old - 1) * 100, "cagr": lambda new, old, years: ((new / old) ** (1 / years) - 1) * 100, "diff": lambda new, old: new - old}
SAME_DATE = {"share": lambda part, whole: part / whole * 100, "real": lambda nominal, infl: ((1 + nominal / 100) / (1 + infl / 100) - 1) * 100}
NEUTRAL = {"annualise": lambda q, n=4: ((1 + q / 100) ** n - 1) * 100, "deannualise": lambda a, n=4: ((1 + a / 100) ** (1 / n) - 1) * 100,
           "avg": lambda *x: sum(x) / len(x), "total": lambda *x: sum(x), "max": max, "min": min, "abs": abs}
def work_out(formula, val):
    """a safe calculator: row IDs, numbers, + - * / ** and the named functions above, nothing else"""
    fn = {**OVER_TIME, **SAME_DATE, **NEUTRAL}; ops = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: a ** b}
    def go(n):
        if isinstance(n, ast.Expression): return go(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.Name): return val(n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub): return -go(n.operand)
        if isinstance(n, ast.BinOp) and type(n.op) in ops: return ops[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in fn and not n.keywords: return fn[n.func.id](*[go(a) for a in n.args])
        raise ValueError("this formula uses something the calculator does not know")
    return go(ast.parse(formula.replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**").strip("` "), mode="eval"))

def check_derived(rows, rep):
    for r in rows.values():
        if not r.derived or r.block: continue
        f = (r.formula or "").strip()
        if not f: rep.bad("S3", f"{r.id} has no formula"); continue
        if not re.search(rf"\b{ID}\b", f) or re.search(r"\.py|\.xlsx|\.csv", f): rep.tally("by script"); rep.say("S3", f"{r.id} is not recomputed here: {short(f, 80)}"); continue
        if len(r.vals) != 1: rep.bad("S3", f"{r.id} needs exactly one figure in its Value cell"); continue
        ids = list(dict.fromkeys(re.findall(rf"\b{ID}\b", f))); lost = [i for i in ids if i not in rows or len(rows[i].vals) != 1]
        if lost: rep.bad("S3", f"{r.id}: {', '.join(lost)} {'is missing or holds' if len(lost) == 1 else 'are missing or hold'} more than one figure"); continue
        get = lambda i, bump=None: rows[i].vals[0]["v"] + (rows[i].vals[0]["tol"] if i == bump else 0)
        try:
            x = work_out(f, get); room = sum(abs(work_out(f, lambda i, b=b: get(i, b)) - x) for b in ids)
        except (ValueError, SyntaxError, ZeroDivisionError, TypeError, OverflowError) as e: rep.bad("S3", f"{r.id}: the formula cannot be worked out ({e}): {f}"); continue
        v = r.vals[0]; rep.tally("derived")
        if abs(x - v["v"]) > v["tol"] + room + 1e-9: rep.bad("S3", f"{r.id} says {r.value}; {f} gives {x:,.4g}")
        used = {i: rows[i].period for i in ids if rows[i].period}
        if len(set(used.values())) > 1 and len({span(rows[i]) or used[i] for i in used}) > 1 and not (r.dates or "").strip():
            over = re.fullmatch(rf"\s*(?:pct|cagr|diff)\([^()]*\)\s*", f)
            if not over: rep.see("S3", f"{r.id} ({short(r.claim or '', 60)}) mixes dates: " + ", ".join(f"{i} is {p}" for i, p in used.items()) + ". Use one date, or say in the Dates column why not")

# ================================================================= S2 and S10: going back to the source
def data_lines(p):
    """the lines of a data file without its comment lines (those that start with #)"""
    return [ln for ln in Path(p).read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.lstrip().startswith("#")]

class Source:
    """raw pulls saved in the run folder first; the publisher's own service second"""
    def __init__(self, folder, offline, run_date):
        self.dir, self.offline, self.day, self.have, self.down, self.names = folder, offline, run_date, {}, {}, {}
        for sub in ("pulls", "pull"):
            for p in sorted((folder / sub).glob("*")) if (folder / sub).is_dir() else []:
                try: self.load(p)
                except Exception as e: self.down[p.name] = f"could not be read ({e})"

    def load(self, p):
        if p.suffix.lower() == ".csv":
            rows = [r for r in csv.reader(data_lines(p)) if r]
            if rows and re.fullmatch(r"(?i)date|observation_date", rows[0][0].strip()):
                for k, name in enumerate(rows[0][1:], 1): self.keep(f"FRED:{name.strip()}", [(r[0], r[k]) for r in rows[1:] if k < len(r)], p.name)
            return
        t = p.read_text(encoding="utf-8-sig", errors="replace"); i = t.find("{")
        if i < 0: return
        d = json.JSONDecoder().raw_decode(t[i:])[0]
        if "series_id" in d and "observations" in d:
            self.names[f"FRED:{d['series_id']}".upper()] = d.get("title") or ""
            obs = [(o["date"], o["value"]) if isinstance(o, dict) else (o[0], o[1]) for o in d["observations"]]
            self.keep(f"FRED:{d['series_id']}", obs, p.name, updated=(d.get("last_updated") or "")[:10], done=d.get("units_transformation"), taken=d.get("realtime_end"))
        elif "symbol" in d and "series" in d: self.keep(f"TV:{d['symbol']}", [(o["date"], o["value"]) for o in d["series"]], p.name)
        elif "id" in d and "observations" in d: self.keep(d["id"], [(o[0], o[1]) for o in d["observations"]], p.name, updated=(d.get("last_updated") or "")[:10])

    def title(self, cell):
        """what the source calls the series: the title in a saved FRED pull, or the comment line of a data file that names the column"""
        sp = spec_of(cell)
        if not sp: return ""
        m = re.fullmatch(r"(?i)FILE:([^#]+)#([^\[]+)(?:\[.*\])?", sp[0])
        if not m: return self.names.get(sp[0].upper(), "")
        p = self.dir / m[1]
        if not p.is_file(): return ""
        return " ".join(ln for ln in p.read_text(encoding="utf-8-sig", errors="replace").splitlines() if ln.lstrip().startswith("#") and re.search(rf"\b{re.escape(m[2])}\b\s*[=:]", ln))

    def keep(self, key, obs, name, updated="", done=None, taken=""):
        out = []; gaps = []; m = re.search(r"(20\d\d)-?([01]\d)-?([0-3]\d)(?=\D*$)", name)
        try: taken = dt.date.fromisoformat(taken) if taken else dt.date(int(m[1]), int(m[2]), int(m[3])) if m else None
        except ValueError: taken = None
        for d, v in obs:
            try: day = dt.date.fromisoformat(str(d)[:10])
            except ValueError: continue
            try: out.append((day, float(str(v).replace(",", ""))))
            except ValueError: gaps.append(day)
        if out: self.have[key.upper()] = {"obs": sorted(out), "gaps": gaps, "file": name, "updated": updated, "done": (done or "").lower(), "taken": taken}

    def file_series(self, spec):
        """FILE:data/margin.csv#balance[market=TW]"""
        m = re.fullmatch(r"(?i)FILE:([^#]+)#([^\[]+)(?:\[([^=\]]+)=([^\]]+)\])?", spec)
        if not m: return "the FILE entry is not in the form FILE:folder/name.csv#column"
        p = self.dir / m[1]
        if not p.is_file(): return f"{m[1]} is not in the run folder"
        rows = list(csv.DictReader(data_lines(p))); cols = list(rows[0]) if rows else []
        if m[2] not in cols or (m[3] and m[3] not in cols): return f"{m[1]} has no column {m[2] if m[2] not in cols else m[3]}"
        dc = next((c for c in cols if re.search(r"date|month|period|quarter|year|day|week", c, re.I)), cols[0]); obs = []
        for r in rows:
            if m[3] and (r[m[3]] or "").strip() != m[4].strip(): continue
            q = period((r[dc] or "").strip())
            if q: f, i = q; obs.append(({"D": lambda: dt.date.fromordinal(i), "M": lambda: dt.date(i // 12, i % 12 + 1, 1), "Q": lambda: dt.date(i // 4, i % 4 * 3 + 1, 1), "A": lambda: dt.date(i, 1, 1)}[f]().isoformat(), r[m[2]]))
        self.keep(spec, obs, m[1]); return "" if spec.upper() in self.have else f"no dates could be read in {m[1]}"

    def get(self, key, years):
        """-> the series, or a sentence saying why not"""
        k = key.upper()
        if k in self.have: return self.have[k]
        src = k.split(":")[0]
        if src == "FILE": why = self.file_series(key); return self.have.get(k) or why
        if src == "TV": return "save the TradingView result in the pulls folder"
        if src not in ("FRED", "BLS"): return f"{src} is not a source this script can open; save the raw data and use FILE:"
        if self.offline: return "not in the pulls folder, and the script was told to stay offline"
        if src in self.down: return self.down[src]
        try: import truststore; truststore.inject_into_ssl()                       # on Windows: trust the certificates that Windows trusts
        except Exception: pass
        try: (self.fred if src == "FRED" else self.bls)(key.split(":", 1)[1], years)
        except Exception as e:
            self.down[src] = (f"BLS refused the request ({str(e)[7:]}); use the FRED copy of the series, or set a free BLS_API_KEY" if str(e).startswith("refused") else
                              f"{'fred.stlouisfed.org' if src == 'FRED' else 'api.bls.gov'} could not be reached from here; save the {src} result in the pulls folder and run again")
        return self.have.get(k) or self.down.get(src) or "the source returned nothing for this series"

    def fred(self, sid, years):
        t = urllib.request.urlopen(urllib.request.Request(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", headers={"User-Agent": "Mozilla/5.0 (check_run)"}), timeout=30).read().decode("utf-8-sig")
        self.save(f"FRED_{sid}", ".csv", t)
        rows = [r for r in csv.reader(t.splitlines()) if len(r) > 1]; self.keep(f"FRED:{sid}", [(r[0], r[1]) for r in rows[1:]], "fred.stlouisfed.org")

    def bls(self, sid, years):
        lo, hi = min(years) - 1, max(max(years), self.day.year); key = os.environ.get("BLS_API_KEY"); step = 20 if key else 10; obs = []
        if (hi - lo) // step > 3: raise ValueError("too many years")
        for y in range(lo, hi + 1, step):
            ask = {"seriesid": [sid], "startyear": str(y), "endyear": str(min(y + step - 1, hi))}
            if key: ask["registrationkey"] = key
            d = json.load(urllib.request.urlopen(urllib.request.Request("https://api.bls.gov/publicAPI/v2/timeseries/data/", data=json.dumps(ask).encode(), headers={"Content-Type": "application/json"}), timeout=40))
            if d.get("status") != "REQUEST_SUCCEEDED": raise ValueError("refused" + ("the daily limit is used up" if "threshold" in str(d.get("message")) else str(d.get("message"))[:90]))
            for o in (d.get("Results", {}).get("series") or [{}])[0].get("data", []):
                if re.fullmatch(r"M(?:0\d|1[0-2])", o["period"]): obs.append((f"{o['year']}-{o['period'][1:]}-01", o["value"]))
                elif re.fullmatch(r"Q0[1-4]", o["period"]): obs.append((f"{o['year']}-{int(o['period'][2]) * 3 - 2:02d}-01", o["value"]))
        self.keep(f"BLS:{sid}", obs, "api.bls.gov")
        if obs: self.save(f"BLS_{sid}", ".json", json.dumps({"id": f"BLS:{sid}", "observations": sorted(obs)}))

    def save(self, name, ext, text):
        """keep what was downloaded, as evidence; never over an older file"""
        (self.dir / "pulls").mkdir(exist_ok=True); unused(self.dir / "pulls" / f"{name}_{self.day:%Y%m%d}{ext}").write_text(text, encoding="utf-8")

def how_often(s):
    days = sorted([d for d, _ in s["obs"]] + s["gaps"])
    if len(days) < 2: return "?"
    gap = sorted((b - a).days for a, b in zip(days, days[1:]))[(len(days) - 1) // 2]
    return "D" if gap <= 4 else "W" if gap <= 10 else "M" if gap <= 45 else "Q" if gap <= 120 else "A"

EVERY = {"D": "daily", "W": "weekly", "M": "monthly", "Q": "quarterly", "A": "annual", "?": "single"}
CHANGE = {"pc1": "percent change from year ago", "ch1": "change from year ago", "pch": "percent change", "chg": "change", "pca": "compounded annual rate of change", "lin": ""}
def reading(s, how, agg, p):
    """one reading from a series, worked out the way the ledger says -> (value, why not)"""
    f, i = p; own = how_often(s); order = "DWMQA"
    if f == "D":
        hit = [v for d, v in s["obs"] if d.toordinal() == i]
        if how != "lin": return None, "a change needs a month, a quarter or a year as its period"
        if hit: return hit[0], ""
        near = [d for d, _ in s["obs"] if d.toordinal() < i]; return None, f"the source has no reading on {show(p)}" + (f"; the one before is {max(near)}" if near else "")
    box = {}
    for d, v in s["obs"]: box.setdefault(place(d, f), []).append(v)
    if own != "?" and order.index(own) < order.index(f):
        if not agg: return None, f"the series is {EVERY[own]}; add avg, sum or eop to the Series ID"
        need = {("M", "Q"): 3, ("M", "A"): 12, ("Q", "A"): 4}.get((own, f), 1)
        if agg != "eop" and len(box.get(i, [])) < need and i in box: return None, f"{show(p)} is incomplete at the source: {len(box[i])} of {need} readings"
        box = {k: (sum(v) / len(v) if agg == "avg" else sum(v) if agg == "sum" else v[-1]) for k, v in box.items() if agg == "eop" or len(v) >= need}
    elif own != "?" and order.index(own) > order.index(f): return None, f"the series is {EVERY[own]}, but the period is {EVERY[f]}"
    else: box = {k: v[-1] for k, v in box.items()}
    if s["done"]:
        if s["done"] != CHANGE.get(how, "?"): return None, f"the saved pull is already in '{s['done']}'; pull the plain series"
        how = "lin"
    if i not in box: return None, f"the source has no figure for {show(p)}"
    if how == "lin": return box[i], ""
    back = i - (STEP[f] if how in ("pc1", "ch1") else 1)
    if back not in box: return None, f"it cannot be calculated: the source has no figure for {show((f, back))}"
    a, b = box[i], box[back]
    return {"pc1": lambda: (a / b - 1) * 100, "pch": lambda: (a / b - 1) * 100, "ch1": lambda: a - b, "chg": lambda: a - b, "pca": lambda: ((a / b) ** STEP[f] - 1) * 100}[how](), ""

def spec_of(cell):
    """'FRED:CPIAUCNS pc1' -> key, change, how to combine, scale"""
    m = re.fullmatch(r"`?((?:FRED|BLS|TV|FILE|[A-Z]{2,6}):\S+)((?:\s+\S+)*)`?", (cell or "").strip())
    if not m: return None
    how, agg, k = "lin", "", 1.0
    for w in m[2].split():
        if w.lower() in CHANGE: how = w.lower()
        elif w.lower() in ("avg", "sum", "eop"): agg = w.lower()
        elif re.fullmatch(r"x[\d.]+(?:e-?\d+)?", w): k = float(w[1:])
        else: return None
    return m[1], how, agg, k

COVER = re.compile(r"\b(high|max|peak|low|min|trough|first)\w*\b.*?\b(?:since|from)\s+(\d{4}(?:-\d{2}(?:-\d{2})?)?)", re.I)
def check_sources(rows, src, rep):
    old = set()
    named = [r for r in rows.values() if r.series and not re.fullmatch(r"(?i)[\s\-–—]*|n/?a|none|nil|無", r.series.strip()) and not r.derived]
    span = {}
    for r in named:
        sp = spec_of(r.series)
        if sp: span.setdefault(sp[0].upper(), []).extend([int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", f"{r.period} {(COVER.search(r.coverage or '') or ['', '', ''])[2]}")])
    for r in named:
        sp = spec_of(r.series)
        if not sp: rep.bad("S2", f"{r.id}: the Series ID cannot be read: {short(r.series, 60)}"); continue
        key, how, agg, k = sp; p = period(r.period)
        if len(r.vals) != 1: rep.see("S2", f"{r.id} is not compared with {key}: its row holds {len(r.vals)} figures"); rep.tally("not re-pulled"); continue
        if not p: rep.see("S2", f"{r.id} is not compared with {key}: the period '{r.period}' is not one date, month, quarter or year"); rep.tally("not re-pulled"); continue
        s = src.get(key, span.get(key.upper()) or [src.day.year])
        if isinstance(s, str): rep.see("S2", f"{r.id} is not compared with {key}: {s}"); rep.tally("not re-pulled"); continue
        if s["taken"] and (src.day - s["taken"]).days > 7 and key not in old and not key.upper().startswith("FILE:"):
            old.add(key); rep.see("S2", f"the saved copy of {key} was taken on {s['taken']}, {(src.day - s['taken']).days} days before this check. Pull it again, in case it was revised")
        x, why = reading(s, how, agg, p); v = r.vals[0]; last = s["obs"][-1][0]
        if x is None: rep.bad("S2", f"{r.id} says {r.value} for {r.period}, but {key}: {why}"); rep.tally("re-pulled"); continue
        rep.tally("re-pulled"); rep.compared.add(r.id); x *= k; same = abs(x - v["v"]) <= v["tol"] + 1e-9 * max(1, abs(x)); vint = (r.vintage or "").lower()
        if re.search(r"first|as of|print|original", vint):
            if not same: rep.see("S2", f"{r.id} is a first print ({r.value}); the source now shows {x:,.6g}. The sentence has to say that it is the first print")
        elif not same:
            pub = dates_in(r.published); later = s["updated"] and pub and s["updated"] > max(pub).isoformat()
            rep.bad("S2", f"{r.id} says {r.value} for {r.period}; {key} now shows {x:,.6g}. " + ("The source was updated after the ledger's release date, so this looks like a revision" if later else "Either it was revised or it was taken down wrongly"))
        if key.upper().startswith("TV:ECONOMICS:") and place(last, p[0]) > p[1] and not re.search(r"first|print|as of", vint):
            rep.see("S2", f"{r.id} takes an older reading from TradingView, which does not appear to carry later revisions. Confirm it with FRED or the agency")
        if re.search(r"\b(?:latest|current|now|newest)\b", f"{r.claim}", re.I) and p[0] in "MQA" and place(last, p[0]) > p[1]:
            rep.see("S2", f"{r.id} is called the latest, but {key} already runs to {last}")
        c = COVER.search(r.coverage or "")
        if c and how in ("lin",) + (("pc1", "pch", "pca", "ch1", "chg") if p[0] in "MQA" else ()): extreme(r, s, how, agg, p, c, k, key, rep)

def extreme(r, s, how, agg, p, c, k, key, rep):
    """is the record really the record, in the series at hand?"""
    begin = dates_in(c[2]) or [dt.date(int(c[2][:4]), 12, 31)]; begin = begin[0].replace(day=1) if len(c[2]) == 7 else dt.date(int(c[2][:4]), 1, 1) if len(c[2]) == 4 else begin[0]
    first = s["obs"][0][0]; own = how_often(s); said = re.search(r"\b(daily|weekly|monthly|month-end|quarterly|annual)\b", r.coverage, re.I)
    if (first - begin).days > 366: rep.bad("S10", f"{r.id} claims coverage from {c[2]}, but {key} here starts on {first}")
    if said and EVERY[own] != said[1].lower().replace("month-end", "monthly") and own != "?": rep.bad("S10", f"{r.id} says {said[1].lower()} readings; {key} is {EVERY[own]}")
    if p[0] == "D" or how == "lin" and not agg: got = [(v * k, d.isoformat()) for d, v in s["obs"] if d >= begin]
    else: got = [(x * k, show((p[0], i))) for i in range(place(begin, p[0]), place(s["obs"][-1][0], p[0]) + 1) for x in [reading(s, how, agg, (p[0], i))[0]] if x is not None]
    if not got: return
    low = c[1].lower() in ("low", "min", "trough"); top, when = (min if low else max)(got); rep.tally("records tested")
    if (top < r.vals[0]["v"] - r.vals[0]["tol"]) if low else (top > r.vals[0]["v"] + r.vals[0]["tol"]):
        rep.bad("S10", f"{r.id} is not the {'low' if low else 'high'} since {c[2]}: {key} shows {top:,.6g} on {when}")

# ================================================================= S2 again: one publication, one edition
def editions(rows, used, rep):
    """when one figure has moved to a newer edition of a publication, the figures of the draft left on an older one are named"""
    groups = {}
    for r in rows.values():
        if r.derived or not (r.source or "").strip() or re.search(r"first|print|as of|original|earlier|older", r.vintage or "", re.I): continue
        name = re.sub(rf"\([^)]*\)|\b(?:citing|via|through|carried by)\b.*|;.*|\b(?:{MON}|[1-4]Q\d*|Q[1-4]|\d[\d/-]*)\b\.?", " ", r.source, flags=re.I)
        name = re.sub(r"[^\w ]", " ", name.lower()); name = re.sub(r"\s+", " ", name).strip(); d = dates_in(r.published)
        if name and d and (re.search(EDITIONS, name, re.I) or re.search(r"daily|weekly|monthly|quarterly|annual", r.vintage or "", re.I)): groups.setdefault(name, []).append((max(d), r))
    for g in groups.values():
        last = max(d for d, _ in g); old = sorted({(d, r.id) for d, r in g if (last - d).days > 2 and r.id in used})
        if old: rep.see("S2", f"{', '.join(f'{i} ({d})' for d, i in old)} {'comes' if len(old) == 1 else 'come'} from an older edition of {short(g[0][1].source, 60)} than {', '.join(r.id for d, r in g if d == last)} ({last}). Move every figure to the same edition, or say in the text which one it is from")

# ================================================================= S11: like with like
def span(r):
    """the last day a row covers and how many months it adds up (0 for a balance or a level) -> (day, months), or None"""
    t = (r.period or "").strip(); b = f"{r.basis} {r.unit} {r.claim}"; p = period(t); point = re.search(r"\b(?:month|quarter|year)-?end\b|\bend of (?:the )?(?:month|quarter|year|period)\b|\bend-|\bbalances?\b|\boutstanding\b|\bclos(?:e|ing)\b|\bstock\b|\blevel\b", b, re.I)
    if p:
        f, i = p; day = dt.date.fromordinal(i) if f == "D" else month_end(i // 12, i % 12 + 1) if f == "M" else month_end(i // 4, i % 4 * 3 + 3) if f == "Q" else dt.date(i, 12, 31)
        n = {"D": 0, "M": 1, "Q": 3, "A": 12}[f]
        if n in (1, 3) and re.search(r"year to date|\bytd\b|cumulative|so far this year", b, re.I): n = day.month
        return day, 0 if point else n
    m = re.search(rf"(?:(\d{{4}})\s+)?({MON})\.?(?:\s+(\d{{4}}))?\s*(?:-|–|to|until)\s*({MON})\.?(?:\s+(\d{{4}}))?", t)
    if m and (m[5] or m[3] or m[1]):
        y2 = int(m[5] or m[3] or m[1]); y1 = int(m[3] or m[1] or y2); a, z = MONTHS[m[2][:3].lower()], MONTHS[m[4][:3].lower()]; return month_end(y2, z), 0 if point else (y2 - y1) * 12 + z - a + 1
    m = re.fullmatch(r"(\d{4})-(\d{2})\s*(?:-|–|/|to)\s*(\d{4})-(\d{2})", t)
    if m: return month_end(int(m[3]), int(m[4])), 0 if point else (int(m[3]) - int(m[1])) * 12 + int(m[4]) - int(m[2]) + 1
    m = re.fullmatch(r"(?:(\d{1,2})M\s?(\d{2,4})|(?:first )?(?:H([12])\s*(\d{4})|([12])H\s?(\d{2,4})))", t)
    if m:
        y = int(m[2] or m[4] or m[6]); y += 2000 if y < 100 else 0; z = int(m[1]) if m[1] else 6 * int(m[3] or m[5]); return month_end(y, z), 0 if point else (z if m[1] else 6)
    return None

def sources_of(i, rows):
    """a ledger row stands for itself; a derived row for the rows in its formula"""
    r = rows.get(i)
    return [] if r is None or r.block else [r] if not r.derived else [x for j in dict.fromkeys(re.findall(rf"\b{ID}\b", r.formula or "")) if j != i for x in sources_of(j, rows)]

def covers(i, rows):
    """(day, months) of a row, or of a derived row whose inputs all cover the same time"""
    got = {span(r) for r in sources_of(i, rows)}; return got.pop() if len(got) == 1 else None

def declared(r, sent):
    """does the sentence itself name the time of this row?"""
    x = span(r); months, quarters, years = when(sent); p = period(r.period)
    if not x: return False
    d = x[0]; same = lambda y: y in (None, d.year)
    return any(n == d.month and same(y) for n, y in months) or any(n == (d.month - 1) // 3 + 1 and same(y) for n, y in quarters) or (d.year in years and (not p or p[0] == "A"))

def same_series(a, b):
    """do two rows measure the same thing at two dates?"""
    ka, kb = ((spec_of(x.series) or [""])[0].upper() for x in (a, b))
    if ka and kb: return ka == kb
    w = lambda r: {x for x in re.findall(r"[^\W\d_]{2,}", re.sub(rf"\b{MON}\b", " ", (r.claim or "").lower(), flags=re.I)) if x not in ("the", "of", "in", "to", "and", "for", "at", "on", "end", "record", "peak", "high", "low", "latest", "previous", "year", "month", "quarter", "first", "second", "third", "fourth")}
    x, y = w(a), w(b); return bool(x and y) and len(x & y) / len(x | y) >= 0.5

def parts_of_totals(rows):
    """figures that add up, to the last digit, to another figure of the same source and date -> {row: (total row, how)}"""
    boxes, out = {}, {}
    for r in rows.values():
        if r.derived: continue
        for v in r.vals:
            unit = v["unit"] or r.unit or ""; deci = max(0, round(-math.log10(2 * v["tol"]))) if v["tol"] else 0; n = round(abs(v["v"]) * 10 ** deci)
            if len(str(n).rstrip("0")) >= 3 and v["tol"] < 0.6: boxes.setdefault((r.id,) if len(r.vals) > 1 else (re.sub(r"\W+", " ", (r.source or "").lower()).strip(), (r.period or "").strip()), []).append((r.id, n, deci, unit_of(unit), unit))
    for box in boxes.values():
        for d, u in {(x[2], x[3]) for x in box}:
            g = [x for x in box if x[2] == d and x[3] == u][:40]; at = {}
            for i, x in enumerate(g): at.setdefault(x[1], []).append(i)
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    two = g[i][1] + g[j][1]
                    for take in [(i, j)] + [(i, j, k) for k in range(j + 1, len(g))]:
                        total = two if len(take) == 2 else two + g[take[2]][1]; hit = [h for h in at.get(total, []) if h not in take]
                        if hit and len(str(total).rstrip("0")) >= (5 if len(take) == 2 else 6):
                            f = lambda n: f"{n / 10 ** d:,.{d}f}"
                            for t in take: out.setdefault((g[t][0], g[t][1] / 10 ** d), (g[hit[0]][0], f"{' + '.join(f(g[x][1]) for x in take)} = {f(total)}"))
    return out

def block_at(text, a):
    """the paragraph around a place; for a table, the caption and the notes as well"""
    lo = text.rfind("\n\n", 0, a) + 1; hi = text.find("\n\n", a); hi = len(text) if hi < 0 else hi
    if text[lo:hi].lstrip().startswith("|"): lo = max(0, text.rfind("\n\n", 0, max(0, lo - 1))); hi2 = text.find("\n\n", hi + 2); hi = hi2 if hi2 > 0 else len(text)
    return text[lo:hi]

def like_with_like(text, rows, matched, src, rep):
    """S11: the same period on both sides, no limit lost on the way, no part set against its own total -> the comparisons, for the claim checker"""
    for word, s, _ in spots(text, [], [COMPARING, r"\bagainst\b"]):                # 1. the periods of the two sides
        ids = [i for i in tags_of(s) if i in rows and len(rows[i].vals) == 1 and covers(i, rows)]
        if re.search(ANOTHER_TIME, s, re.I) or len(ids) < 2: continue
        for n, i in enumerate(ids):
            for j in ids[n + 1:]:
                (d1, m1), (d2, m2) = covers(i, rows), covers(j, rows); a, b = sources_of(i, rows)[0], sources_of(j, rows)[0]; same = same_series(a, b); yearly = re.search(r"annualis|annualiz|\b12-month|\btrailing|on a year earlier|year[- ]on[- ]year|\by/?o?/?y\b", f"{a.basis} {b.basis}", re.I)
                if declared(a, s) and declared(b, s): continue
                if (m1 and m2 and m1 != m2 and not yearly) or (not same and abs((d1 - d2).days) > 62):
                    rep.see("S11", f"{i} is for {a.period}, {j} for {b.period}, and the sentence does not say so. Compare the same period, or say why not. {short(s)}"); break
            else: continue
            break
    told, drops, sets = set(), {}, {}                                              # 2. a limit in the row that the text drops
    for f, ids in matched:
        if len(ids) != 1: continue
        around = re.sub(CURLY, " ", block_at(text, f["a"]))
        for r, (name, (in_row, in_text)) in ((r, x) for r in sources_of(ids[0], rows) if len(r.vals) == 1 for x in SCOPE.items()):
            m = re.search(in_row, f"{r.claim} {r.unit} {r.basis} {r.coverage} {src.title(r.series)}", re.I)
            if m and (r.id, name) not in told and not re.search(in_text, around, re.I):
                told.add((r.id, name)); drops.setdefault((name, m[0].strip().lower(), short(sentence(text, f["a"], f["b"]))), []).append(r.id)
    for (name, word, where), ids in drops.items(): rep.see("S11", f"{', '.join(ids)} {'covers' if len(ids) == 1 else 'cover'} {name} ('{word}' in the row or in the name of the series), and the text does not say so. {where}")
    inside = parts_of_totals(rows); rep.count["parts"] = len(inside)               # 3. a part of a total that the text sets outside it
    for (rid, v), (total, how) in inside.items(): rep.say("S11", f"{rid} is part of {total}: {how}")
    hold = {}
    for (rid, v), x in inside.items(): hold.setdefault(rid, x)
    def outside(ids, where):
        for j in dict.fromkeys(r.id for i in ids for r in sources_of(i, rows)):
            if j in hold and j not in sets.setdefault((where, hold[j]), []): sets[(where, hold[j])].append(j)
    for word, s, para in spots(text, [], [OUTSIDE]):
        line = next((ln for ln in para.split("\n") if s[:40] in ln), ""); lead = bool(line) and not re.search(r"[^\s*#\d.()\-]", line[:line.find(s[:40])])
        outside(tags_of(s) or (tags_of(line) if lead else []), short(s))
    lines = text.split("\n")
    for i, head, body in tables(text):
        cap = " ".join(lines[max(0, i - 3):i]) + " " + lines[i]; ids = tags_of(cap) + [x for ln, _ in body for x in tags_of(lines[ln])]
        if re.search(OUTSIDE, cap, re.I): outside(dict.fromkeys(ids), short(" ".join(x for x in lines[max(0, i - 3):i] if x.strip())))
    for (where, (total, how)), ids in sets.items():
        rep.see("S11", f"the text sets something outside a total, but " + (f"a figure of {total} is already inside another one of the same row" if ids == [total] else f"{', '.join(ids)} {'is' if len(ids) == 1 else 'are'} already inside {total}") + f": {how}. {where}")
    seen_s, out = set(), []
    for word, s, _ in spots(text, [], [COMPARING, OUTSIDE]):
        if plain(s) not in seen_s: seen_s.add(plain(s)); out.append((word, s))
    return out

# ================================================================= gaps: what could not be found the first time
def gaps(text, rows, state):
    """every 'could not be confirmed', in the draft, the ledger and the run's own list of open points"""
    out = [("draft", s) for _, s, _ in spots(text, [], [GAPS])]
    for r in rows.values():
        cell = " ".join(str(r[k] or "") for k in ("claim", "value", "basis", "vintage", "coverage", "source") if k in r)
        if not r.block and re.search(GAPS, cell, re.I): out.append((r.id, cell))
    if state and state.is_file():
        for ln in state.read_text(encoding="utf-8-sig", errors="replace").split("\n"):
            if re.search(GAPS, ln, re.I) and not re.search(r"\bpass\b.*\|", ln): out.append((state.name, re.sub(r"\s*\|\s*", " ", ln.strip("|- "))))
    done, keep = set(), []
    for w, x in out:
        if plain(x) not in done: done.add(plain(x)); keep.append((w, x))
    return keep

# ================================================================= the work list for the claim checker
def spots(text, words, patterns=()):
    out = []; stop = re.search(STOP_AT, text, re.M); t = text[:stop.start()] if stop else text
    t = re.sub(r"^#.*$|^\s*\|.*$|!\[[^\]]*\]\([^)]*\)", lambda m: " " * len(m[0]), t, flags=re.M)
    latin = [re.escape(w) for w in words if re.match(r"[A-Za-z]", w)]; cjk = [re.escape(w) for w in words if not re.match(r"[A-Za-z]", w)]
    pat = "|".join(list(patterns) + ([rf"\b(?:{'|'.join(sorted(latin, key=len, reverse=True))})\b"] if latin else []) + (["|".join(cjk)] if cjk else []))
    for m in re.finditer(pat, t, re.I | re.A):
        near = t[max(0, m.start() - 12):m.end() + 14]
        if re.search(NOT_A_RECORD, near, re.I) and words is RECORD_WORDS: continue
        lo, hi = text.rfind("\n\n", 0, m.start()) + 1, text.find("\n\n", m.end()); out.append((m[0], sentence(text, m.start(), m.end()), text[lo:hi if hi > 0 else len(text)]))
    return out

def tags_of(s): return list(dict.fromkeys(x for t in re.findall(rf"{CURLY}|{SQUARE}", s) for x in tag_ids(t) if re.fullmatch(ID, x)))

def check_records(text, rows, seen, rep):
    """a record needs a start date and a reading interval"""
    seen_s, list_ = set(), []
    for word, s, para in spots(text, RECORD_WORDS, RECORD_PATTERNS):
        key = plain(s)
        if key in seen_s: continue
        seen_s.add(key); own = [i for i in tags_of(s) if i in rows]; ids = own or [i for i in tags_of(para) if i in rows]; cov = {i: rows[i].coverage for i in ids if (rows[i].coverage or "").strip()}
        flag = ""
        if not ids: flag = "no row is tagged in this paragraph"
        elif not cov: flag = "no row states where the series starts or how often it is read"
        else:
            often = {m[0].lower().replace("month-end", "monthly") for c in cov.values() for m in [re.search(r"daily|weekly|monthly|month-end|quarterly|annual", c, re.I)] if m}
            if len(often) > 1: flag = "compares readings taken at different intervals: " + ", ".join(f"{i} {c}" for i, c in cov.items())
            if any(re.search(r"sample|readings|hand", c, re.I) for c in cov.values()): flag = "rests on a sample, not on a full series"
            if re.search(r"all-time|ever\b|歷史|史上|有史以來", s, re.I): flag = (flag + "; " if flag else "") + "says all-time: confirm that nothing before the start date was higher or lower"
        if not own and flag.startswith("compares"): flag = ""                      # the tagged sentence of the same paragraph reports this
        if own and not cov and "coverage" in seen and all(rows[i].new and not rows[i].derived for i in own): rep.bad("S10", f"'{word}' without coverage in {', '.join(ids)}. {short(s)}")
        elif flag: rep.see("S10", f"'{word}': {flag}. {short(s, 120)}")
        list_.append((word, s, ids, "; ".join(f"{i}: {c}" for i, c in cov.items()) or "not stated", flag))
    rep.count["record claims"] = len(list_); return list_

def worklist(text, rows, records, compared, holes, rep):
    L = ["# Claims to check", "", "Written by check_run.py for the claim checker (references/claim-checker.md). Fill in the last two columns. Verdicts: supported, overstated, wrong, unsupported, cannot check.", ""]
    esc = lambda s: s.replace("|", "\\|")
    L += [f"## A. Records, peaks and firsts ({len(records)})", "", "| # | Sentence | Rows | Coverage in the ledger | What the script saw | Verdict | What the source says |", "|---|---|---|---|---|---|---|"]
    L += [f"| A{n} | {esc(short(s, 260))} | {', '.join(ids) or 'none'} | {esc(c)} | {esc(fl) or 'nothing wrong'} |  |  |" for n, (_, s, ids, c, fl) in enumerate(records, 1)]
    done = {plain(r[1]) for r in records}; sweep = []
    for w, s, _ in spots(text, SWEEPING_WORDS, SWEEPING_PATTERNS + WORD_FIGURES):
        if plain(s) not in done: done.add(plain(s)); sweep.append((w, s))
    L += ["", f"## B. Sweeping words, and figures written as words ({len(sweep)})", "", "Test a sweeping word against the full series, not against one comparison. Work out a half, a third or a doubling from the rows.", "", "| # | Word | Sentence | Rows | Verdict | What the source says |", "|---|---|---|---|---|---|"]
    L += [f"| B{n} | {w} | {esc(short(s, 260))} | {', '.join(tags_of(s)) or 'none'} |  |  |" for n, (w, s) in enumerate(sweep, 1)]
    head = re.search(r"^##+\s*(?:\d+\.\s*)?(?:Key Judg|Executive|Summary|重點|撮要).*?(?=^##? |\Z)", text, re.M | re.S | re.I); thin = []
    for para in (head[0].split("\n\n") if head else []):
        ids = [i for i in tags_of(para) if i in rows and not rows[i].derived]
        if ids and all((rows[i].tier or "").strip().startswith("2") for i in ids): thin.append((para, ids))
    L += ["", f"## C. Headline paragraphs that rest on secondary sources alone ({len(thin)})", "", "| # | Paragraph | Rows | Verdict | What the source says |", "|---|---|---|---|---|"]
    L += [f"| C{n} | {esc(short(p, 200))} | {', '.join(i)} |  |  |" for n, (p, i) in enumerate(thin, 1)]
    rest = [m for k, m in rep.look if k in ("S11", "S2", "S3", "S1", "S4") and not m.startswith("table figure")]
    L += ["", f"## D. Points the script could not settle ({len(rest)})", "", "| # | Point | Verdict | What the source says |", "|---|---|---|---|"] + [f"| D{n} | {esc(m)} |  |  |" for n, m in enumerate(rest, 1)]
    top = set(tags_of(head[0])) if head else set(); used = tags_of(text); feeds = {i for k in used if k in rows and rows[k].derived for i in re.findall(rf"\b{ID}\b", rows[k].formula or "")}
    todo = [rows[i] for i in rows if (i in used or i in feeds) and not rows[i].derived and i not in rep.compared]; pickd = random.Random(5); sample = {r.id for r in todo if r.id in top or pickd.random() < .2}
    L += ["", f"## E. Rows to open at the source ({len(todo)})", "", "The script could not compare these with their source. Full mode: open every one. Spot mode: open those marked yes (headline rows and a fixed sample of one in five).", "",
          "| Row | Spot | Claim | Value | Period | Source | Address | Verdict | What the source says |", "|---|---|---|---|---|---|---|---|---|"]
    L += [f"| {r.id} | {'yes' if r.id in sample else ''} | {esc(short(r.claim or '', 90))} | {esc(r.value)} {esc(r.unit or '')} | {esc(r.period or '')} | {esc(short(r.source or '', 60))} | {esc(r.url or '')} |  |  |" for r in todo]
    pairs = [(w, s) for w, s in compared if plain(s) not in done]; about = lambda i: (lambda r: f"{i}: {r.period or 'no period'}" + (f", {short(r.basis, 40)}" if r.basis else ""))((sources_of(i, rows) or [rows[i]])[0])
    L += ["", f"## F. Comparisons ({len(pairs)})", "", "For each: do both sides cover the same period and the same scope, and is neither already inside the other? Ask the same of the comparisons in parts A and B.", "",
          "| # | Word | Sentence | Rows, with their period and basis | Verdict | What the source says |", "|---|---|---|---|---|---|"]
    L += [f"| F{n} | {w} | {esc(short(s, 260))} | {esc('; '.join(about(i) for i in tags_of(s) if i in rows and not rows[i].block)) or ', '.join(tags_of(s)) or 'none'} |  |  |" for n, (w, s) in enumerate(pairs, 1)]
    L += ["", f"## G. Gaps to try again ({len(holes)})", "", "Search for each one again, up to the date of the piece. A gap that has closed since is an error in the text. Do the same for every list of measures or events: look for later steps up to that date.", "",
          "| # | Where | What was missing | Verdict | What a new search found |", "|---|---|---|---|---|"]
    L += [f"| G{n} | {w} | {esc(short(x, 260))} |  |  |" for n, (w, x) in enumerate(holes, 1)]
    L += ["", "## H. The rest of the text", "", "Read every other sentence that carries a tag or a cause (because, led to, driven by). Add a row here for each one that the source does not support as written.", "",
          "| # | Sentence | Rows | Verdict | What the source says |", "|---|---|---|---|---|", ""]
    rep.count.update({"sweeping": len(sweep), "thin": len(thin), "comparisons": len(pairs), "gaps": len(holes)}); return "\n".join(L)

# ================================================================= putting it together
def unused(p):
    """a file name that is free: name.md, name_v2.md, name_v3.md ..."""
    p = Path(p); q = p; n = 2
    while q.exists(): q = p.with_name(f"{p.stem}_v{n}{p.suffix}"); n += 1
    return q

def newest(folder, pattern, reject=""):
    def rank(p): m = re.search(r"_v(\d+)(?:\.(\d+))?", p.stem, re.I); return (int(m[1]), int(m[2] or 0)) if m else (1, 0)
    c = [p for p in folder.glob("*.md") if re.search(pattern, p.name, re.I) and not (reject and re.search(reject, p.name, re.I))]
    return max(c, key=lambda p: (rank(p), p.stat().st_mtime)) if c else None

NAMES_OF = {"S1": "Sourcing", "S2": "Freshness", "S3": "Arithmetic", "S4": "Consistency", "S10": "Records and peaks", "S11": "Like with like"}
def main():
    ap = argparse.ArgumentParser(description="Checks the numbers of a research run."); ap.add_argument("folder"); ap.add_argument("--draft"); ap.add_argument("--ledger"); ap.add_argument("--calc")
    ap.add_argument("--run-date"); ap.add_argument("--offline", action="store_true"); ap.add_argument("--plant", type=int, default=0); ap.add_argument("--clean"); ap.add_argument("--out"); ap.add_argument("--open", action="store_true")
    a = ap.parse_args(); folder = Path(a.folder)
    if not folder.is_dir(): sys.exit(f"There is no folder {folder}")
    pick = lambda name, pat, rej="": (Path(name) if Path(name).is_file() else folder / name) if name else newest(folder, pat, rej)
    ledger, draft = pick(a.ledger, r"^ledger"), pick(a.draft, r"tagged|draft", r"report|claims|runlog|prompt|state"); calc = pick(a.calc, r"^calc")
    if not ledger or not ledger.is_file(): sys.exit(f"No ledger found in {folder} (a file named ledger.md)")
    if not draft or not draft.is_file(): sys.exit(f"No tagged draft found in {folder} (a file with 'draft' or 'tagged' in its name)")
    day = dt.date.fromisoformat(a.run_date) if a.run_date else dt.date.today(); out = Path(a.out) if a.out else folder; out.mkdir(parents=True, exist_ok=True)
    text = draft.read_text(encoding="utf-8-sig").replace("\r\n", "\n"); book = ledger.read_text(encoding="utf-8-sig").replace("\r\n", "\n"); rows, repeated, seen = read_ledger(book)
    if calc and calc.is_file():
        t = calc.read_text(encoding="utf-8-sig").replace("\r\n", "\n"); more, rep2, s2 = read_ledger(t); rows.update({k: v for k, v in more.items() if k not in rows}); repeated += rep2; seen |= s2; read_calc(t, rows)
    if not rows: sys.exit(f"{ledger.name} holds no table with an ID column and a Value column")
    rep = Report(); lost = unread(book, rows)
    if lost: rep.bad("S1", f"ledger: {', '.join(f'{i} (line {n})' for i, n in lost.items())} could not be read. A row has to stand in a table with an ID and a Value column, and with as many cells as the heading")
    check_ledger(rows, repeated, seen, rep, day); strict, mixed, matched = check_draft(text, rows, rep); check_derived(rows, rep)
    src = Source(folder, a.offline, day); check_sources(rows, src, rep); editions(rows, {r.id for i in tags_of(text) for r in sources_of(i, rows)}, rep); compared = like_with_like(text, rows, matched, src, rep); records = check_records(text, rows, seen, rep)
    holes = gaps(text, rows, newest(folder, r"^run_?state")); work = worklist(text, rows, records, compared, holes, rep)
    c = rep.count; g = lambda k: c.get(k, 0); used = set(tags_of(text)); idle = [i for i, r in rows.items() if i not in used and not any(re.search(rf"\b{i}\b", x.formula or "") for x in rows.values())]
    planted = plant(text, rows, matched, a.plant) if a.plant else None

    n_led = sum(1 for r in rows.values() if not r.derived and r.vals); fails = {k: sum(1 for x, _ in rep.fail if x == k) for k in NAMES_OF}; looks = {k: sum(1 for x, _ in rep.look if x == k) for k in NAMES_OF}
    did = {"S1": f"figures in the draft that match their row: {g('figures') + g('loose')}" + (f" ({g('loose')} of them loosely, because the tag covers a whole sentence or table)" if g("loose") else ""),
           "S2": f"ledger figures compared with the source: {g('re-pulled')} of {n_led}", "S3": f"derived figures worked out again: {g('derived')}" + (f"; from a script and not recomputed: {g('by script')}" if g("by script") else ""),
           "S4": "no series and period with two values" if not fails["S4"] else "the same series and period with two values", "S10": f"record claims found: {g('record claims')}; tested against the series: {g('records tested')}",
           "S11": f"comparisons listed for the claim checker: {g('comparisons')}; figures found to be part of a total: {g('parts')}"}
    if any(r.block for r in rows.values()): did["S3"] += "; the older calc.md holds results without formulas, so they are not recomputed"
    L = [f"# Check report", "", f"Draft: {draft.name}. Ledger: {ledger.name} ({len(rows)} rows). Checked {day} with check_run {VERSION}.", "", "| Check | Result | What was done |", "|---|---|---|"]
    for k, nm in NAMES_OF.items():
        res = "**fail**: " + str(fails[k]) if fails[k] else (f"look: {looks[k]}" if looks[k] else ("pass" if not (k == "S2" and not g("re-pulled")) and not (k == "S3" and not g("derived")) else "not tested"))
        L.append(f"| {k} {nm} | {res}{f' (and {looks[k]} to look at)' if fails[k] and looks[k] else ''} | {did[k]} |")
    L += ["", "**How much this covers.** " + (f"Of {n_led} ledger figures, {g('re-pulled')} were compared with the source by this script. The other {n_led - g('re-pulled')} need the claim checker or a look at the page. " if n_led > g("re-pulled") else "Every ledger figure was compared with its source. ")
          + (f"In a test on this draft, {planted[1]} small errors were planted in memory and {planted[0]} were caught." if planted else "Run it with --plant 120 to measure how many small errors it would catch in this draft.")]
    if planted and planted[2]: L += ["", "Missed in that test: " + "; ".join(planted[2][:12]) + (" ..." if len(planted[2]) > 12 else "") + "."]
    many = [x for x in rep.look if x[0] == "S10"]; shown = rep.look if len(many) <= 5 else [x for x in rep.look if x[0] != "S10"] + [("S10", f"{len(many)} claims of a record, a peak or a first need a look. They are listed in part A of the claims file")]
    for title, items in ((f"## To correct ({len(rep.fail)})", rep.fail), (f"## To look at ({len(shown)})", shown)):
        L += ["", title, ""] + ([f"{n}. **{k}** {m}" for n, (k, m) in enumerate(items, 1)] or ["Nothing."])
    if holes: L += ["", f"**Gaps to try again: {len(holes)}.** They are in part G of the claims file. Search for each one again on the last day."]
    free = [m for k, m in rep.note if k == "free"]; rest = [f"{k}: {m}" for k, m in rep.note if k != "free"]
    if free: L += ["", f"## Marked as needing no source ({len(free)})", "", "Read these once.", ""] + [f"- {m}" for m in free]
    if rest or idle: L += ["", "## For information", ""] + [f"- {m}" for m in rest] + ([f"- Rows that no sentence uses: {', '.join(idle)}"] if idle else [])
    if g("small"): L += ["", f"{g('small')} small counts of 12 or less carry no tag and were not checked."]
    p1 = unused(out / "check_report.md"); p1.write_text("\n".join(L) + "\n", encoding="utf-8"); p2 = unused(out / "claims_to_check.md"); p2.write_text(work, encoding="utf-8")

    print(f"{draft.name} against {ledger.name}" + ("" if strict and not mixed else "  (older tag style: read less strictly)" if not strict else "  (two tag styles: the older paragraphs are read less strictly)"))
    for ln in L[6:6 + len(NAMES_OF)]: print("  " + "  |  ".join(x.strip().replace("**", "") for x in ln.strip("|").split("|")))
    if planted: print(f"  planted errors caught: {planted[0]} of {planted[1]}")
    print(f"  to correct: {len(rep.fail)}   to look at: {len(rep.look)}   for the claim checker: {len(records)} records, {g('sweeping')} sweeping words, {g('comparisons')} comparisons, {g('gaps')} gaps, {g('thin')} thin headlines")
    print(f"  written: {p1.name}, {p2.name}")
    if a.clean:
        if rep.fail: print("  clean copy not written: correct the failures first")
        else:
            q = unused(Path(a.clean) if Path(a.clean).parent != Path(".") else out / a.clean); bare = re.sub(CURLY, "", re.sub(rf"[ \t]+{CURLY}(?=[ \t]*$)", "", text, flags=re.M)) if strict else text; q.write_text(re.sub(rf"\s?{SQUARE}", "", bare) if mixed or not strict else bare, encoding="utf-8"); print(f"  clean copy: {q.name}")
    if a.open and os.name == "nt": import subprocess; subprocess.Popen(["notepad", str(p1)])
    sys.exit(1 if rep.fail else 0)

if __name__ == "__main__": main()
