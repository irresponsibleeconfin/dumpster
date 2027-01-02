"""Patch a ChinaTrade V1 section file into its V2 file, block by block.

A block is a run of lines between blank lines, so a paragraph, a heading, a
list and a whole table block each count as one. Every replacement names the
block and the exact old text, and stops if that text is not there exactly the
stated number of times. Tables are taken whole from ChinaTrade_TABLES_V2.md.

    from patch_blocks_chinatrade_v2 import Section
    s = Section("SECTION1")
    s.show()                                  # numbered blocks, for reading
    s.sub(5, [("22.7%", "23.4%")])            # exact replacements in block 5
    s.new(7, "New paragraph text")            # replace block 7
    s.table(9, 2)                             # block 9 becomes Table 2, V2
    s.drop(12); s.after(12, "New block")      # remove, insert
    s.write()                                 # writes the V2 file, prints a report
"""
import re, sys

V1, V2 = "V1_20261207", "V2_20270102"
WORDS_MAX = 4890
STALE = re.compile(r"Oct|October|ten months|ten-month|January–September|2026", re.I)


def tables_v2(path="ChinaTrade_TABLES_V2.md"):
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"<!-- Table (\d+) -->\n", text)
    return {int(parts[i]): parts[i + 1].strip("\n") for i in range(1, len(parts), 2)}


class Section:
    def __init__(self, part, out_part=None):
        self.part, self.out_part = part, out_part or part
        raw = open(f"ChinaTrade_{part}_{V1}.md", encoding="utf-8").read().strip("\n")
        self.v1 = re.split(r"\n{2,}", raw)
        self.blocks = {i: [b] for i, b in enumerate(self.v1)}
        self.touched = set()
        self.T = tables_v2()

    def show(self, lo=0, hi=None, width=None):
        for i, b in enumerate(self.v1[lo:hi], start=lo):
            print(f"[{i}] {b if width is None else b[:width]}\n")

    def sub(self, i, pairs):
        t = self.blocks[i][0]
        for p in pairs:
            old, new = p[0], p[1]
            n = p[2] if len(p) > 2 else 1
            c = t.count(old)
            if c != n:
                sys.exit(f"STOP {self.part} block {i}: {c} of {old!r}, expected {n}")
            t = t.replace(old, new)
        self.blocks[i][0] = t
        self.touched.add(i)

    def new(self, i, text):
        self.blocks[i][0] = text.strip("\n")
        self.touched.add(i)

    def table(self, i, n):
        if not self.v1[i].startswith("Table: "):
            sys.exit(f"STOP {self.part} block {i} is not a table block")
        self.new(i, self.T[n])

    def drop(self, i):
        self.blocks[i][0] = None
        self.touched.add(i)

    def after(self, i, text):
        self.blocks[i].append(text.strip("\n"))

    def write(self, quiet=False):
        out = [b for i in sorted(self.blocks) for b in self.blocks[i] if b]
        text = "\n\n".join(out) + "\n"
        path = f"ChinaTrade_{self.out_part}_{V2}.md"
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        n = len(text.split())
        print(f"{path}: {n} words (V1 {sum(len(b.split()) for b in self.v1)}), "
              f"{'OVER THE CEILING' if n > WORDS_MAX else 'within ' + str(WORDS_MAX)}")
        for i, b in enumerate(self.v1):
            if i not in self.touched and STALE.search(b) and not quiet:
                hits = sorted({m.group(0) for m in STALE.finditer(b)})
                print(f"  untouched block {i} mentions {hits}: {b[:90]}")
        return text
