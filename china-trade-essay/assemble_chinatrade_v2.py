"""Assemble ChinaTrade V2 from its section files, read fresh from disk.

Build order (PIS v10 OPERATIVE §3.4): the title line from the config, then
Key Judgments (SECTION0A up to Appendix A), SECTION1, SECTION2, SECTION2B,
SECTION3, SECTION4, SECTION5, SECTION6, References (SECTIONREF), Appendix A
(the rest of SECTION0A) and Appendix B (VERSION_APPENDIX). Run from the
_ChinaTrade_Essay folder:

    python3 assemble_chinatrade_v2.py ChinaTrade_essay_config_V2.json
"""
import hashlib, json, re, sys

cfg = json.load(open(sys.argv[1], encoding="utf-8"))
STAMP = "V2_20270102"
read = lambda part: open(f"ChinaTrade_{part}_{STAMP}.md", encoding="utf-8").read().strip("\n")

front = read("SECTION0A")
cut = front.index("## Appendix A.")
parts = [f"# {cfg['title']}", front[:cut].strip("\n")]
for part in ["SECTION1", "SECTION2", "SECTION2B", "SECTION3", "SECTION4",
             "SECTION5", "SECTION6", "SECTIONREF"]:
    parts.append(read(part))
parts.append(front[cut:].strip("\n"))
appendix_b = read("VERSION_APPENDIX")
if not appendix_b.startswith("## Appendix B. "):
    sys.exit("STOP: the version appendix does not open with its heading")
parts.append(appendix_b)

text = "\n\n".join(parts) + "\n"
with open(cfg["md_path"], "w", encoding="utf-8") as f:
    f.write(text)
figs = [int(n) for n in re.findall(r"^\[\[FIG:(\d+)\]\]$", text, re.M)]
n_b = len(appendix_b.split())
print(f"assembled {cfg['md_path']}: {len(text.split())} words (wc -w basis), "
      f"{len(text.split()) - n_b} without Appendix B, "
      f"sha256 {hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]}")
print(f"tables {len(re.findall(r'^Table: ', text, re.M))}, figure markers {len(figs)} "
      f"({'in order' if figs == list(range(1, len(figs) + 1)) else 'OUT OF ORDER'}), "
      f"Key Judgments {len(re.findall(r'^[0-9]+[.] [*][*]', front[:cut], re.M))}")
