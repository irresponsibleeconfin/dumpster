"""List every number in an essay's sentences, and where else the same number stands.

    python3 list_numbers_chinatrade_v2.py ESSAY.md OUT.csv EVIDENCE.md [EVIDENCE.md ...]

Work sheet for the two checks before the Word file. One row per number: its line, section and sentence, the tables of
the essay that print the same number, and the evidence files that hold it. A number found in neither is marked
"nowhere": it is worked out in the text, or it has no support, and it is checked first. Years, dates, section and table
numbers, product codes and list numbers are left out. Single digits are listed as "small" and not looked up.
A match says only that the same digits stand there. It does not say that they mean the same thing.
"""
import csv, os, re, sys

essay, out, evidence = sys.argv[1], sys.argv[2], sys.argv[3:]
NUM = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)"
SKIP = [                                                            # what looks like a number and is a name or a date
    rf"\b\d{{1,2}}(?:[–-]\d{{1,2}})?(?: and \d{{1,2}})? {MONTH}\b(?: 20\d\d)?", rf"\b{MONTH} \d{{1,2}}\b(?!\d)",
    r"\b(?:19|20)\d\d(?:[–/-](?:(?:19|20)\d\d|\d\d))?[a-z]?\b(?![.,]\d)", r"§+ ?\d+(?:\.\d+)*(?:[–-]\d+(?:\.\d+)*)?",
    r"\b(?:Tables?|Figures?|Panels?|Sections?|chapters?|HS|Tier|C|KJ|Rules?|Article|Annex|Phase|Group|No\.|release|claims?) ?\d+(?:\.\d+)*(?:(?:, | and | or | to |[–-])C?\d+(?:\.\d+)*(?!\d|,\d{3}))*",
    r"\b(?:HS|H[12]|Q[1-4]|CO2|G7|G20|EU-?27|ASEAN-?\d+|USMCA|RCEP|BPM6|V[12]|A\d+|DDR\d)\b", r"^\s*\d+\.\s", r"https?://\S+",
]
skip = re.compile("|".join(f"(?:{s})" for s in SKIP))
plain = lambda s: s.replace(",", "")


def numbers(text):
    """The numbers of a text as plain strings, for looking up."""
    return {plain(m.group(0)) for m in NUM.finditer(text)}


# ---- the essay: sentences, and the numbers of its tables
rows, tables, section, n, ref = [], {}, "", 0, False
for k, line in enumerate(open(essay, encoding="utf-8").read().splitlines(), 1):
    if line.startswith("#"):
        section, ref = line.lstrip("# "), line.startswith("## References")
        continue
    if line.startswith("Table: "):
        n += 1; tables[n] = set()
        continue
    if line.startswith("|"):
        tables[n] |= numbers(line)
        continue
    if ref or not line.strip() or re.match(r"Sources?: |\[\[FIG", line):
        continue
    for s in re.split(r"(?<=[.;?!])\s+(?=[A-Z*“\"(])", line):
        masked = skip.sub(lambda m: " " * len(m.group(0)), s)
        for m in NUM.finditer(masked):
            a, b = max(0, m.start() - 4), m.end()
            unit = re.match(r" ?(?:%|per cent|percentage points?|points?|tn|bn|trillion|billion|million|thousand|mt|bcm|times|months?|years?)", s[b:])
            lead = re.search(r"(?:US\$|€|CNY ?|HK\$|[+−-])+$", s[a:m.start()])
            rows.append([k, section, (lead.group(0) if lead else "") + m.group(0) + (unit.group(0) if unit else ""), plain(m.group(0)), s])

# ---- the evidence files
ev = {re.sub(r"^ChinaTrade_|_20\d{6}|\.(md|csv)$", "", os.path.basename(f)): numbers(open(f, encoding="utf-8-sig").read()) for f in evidence}
count = {}
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["no", "line", "section", "number", "status", "tables_with_it", "evidence_with_it", "sentence"])
    for i, (k, sec, shown, v, s) in enumerate(rows, 1):
        t = [str(x) for x, c in tables.items() if v in c]
        e = [x for x, c in ev.items() if v in c]
        st = "small" if len(v) == 1 else "table" if t else "evidence" if e else "nowhere"
        count[st] = count.get(st, 0) + 1
        w.writerow([i, k, sec, shown, st, " ".join(t), " ".join(e), s])
print(f"{len(rows)} numbers in the text; {len(tables)} tables; {len(ev)} evidence files;", ", ".join(f"{a} {b}" for a, b in sorted(count.items())))
