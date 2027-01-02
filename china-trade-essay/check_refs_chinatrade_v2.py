"""Check that every source in the reference list is cited in the text, and count the sources by tier.

    python3 check_refs_chinatrade_v2.py REFERENCES.md SECTION.md [SECTION.md ...]

Reads entries of the form "- Author. (2026a, date). ..." under the bold headings **Tier 1 ...**, **Tier 2 ...**,
**Tier 3 ...** and **Internal series sources**. Prints entries that no section cites and the share of Tier 1.
It changes nothing. An entry with many authors is looked for as "First author et al."
"""
import re, sys

ref = open(sys.argv[1], encoding="utf-8").read()
body = "\n".join(open(f, encoding="utf-8").read() for f in sys.argv[2:])
entries = [l[2:] for l in ref.splitlines() if l.startswith("- ")]


def patterns(who):
    """The ways the text can name the author of an entry."""
    s = re.sub(r"\[.*?\]", "", who).strip()
    if "et al" in s:
        return [s.split(",")[0] + " et al."]
    if not re.search(r", [A-Z]\b", s):
        return [s]                                                  # an institution or an outlet
    surnames = re.findall(r"(?:^|, |& )((?:de |Van |Le )?[A-ZÀ-Ž][\w’'-]+(?: [A-Z][\w-]+)?), [A-Z]", s)
    if len(surnames) == 1:
        return surnames
    if len(surnames) == 2:
        return [f"{surnames[0]} and {surnames[1]}", f"{surnames[0]} & {surnames[1]}"]
    return [surnames[0] + " et al."]


uncited = []
for e in entries:
    m = re.match(r"^(SemiSEA|TrumpXi) —", e)                        # the house's own earlier essays
    if m:
        ok = re.search(m.group(1) + r" v\d", body)
    else:
        m = re.match(r"^(.*?)\. ?\((20\d\d[a-z]?)", e)
        if not m:
            sys.exit(f"STOP: entry not understood: {e[:80]}")
        ok = any(m.group(2) in hit.group(1).split(", ")
                 for p in patterns(m.group(1))
                 for hit in re.finditer(re.escape(p) + r",? \(?(20\d\d[a-z]?(?:, 20\d\d[a-z]?)*)", body))
    if not ok:
        uncited.append(e[:90])

part = re.split(r"\*\*(?:Tier [123]|Internal)[^\n]*\*\*", ref)
t = [p.count("\n- ") for p in part[1:4]]
print(f"entries {len(entries)}; external {sum(t)}: Tier 1 {t[0]} ({t[0] / sum(t) * 100:.1f}%), Tier 2 {t[1]}, Tier 3 {t[2]}")
print("not cited:", uncited or "none")
