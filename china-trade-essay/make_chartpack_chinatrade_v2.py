"""Chart pack for the R3 gate: an index page, then one page per chart with its Word caption.

    python3 make_chartpack_chinatrade_v2.py ChinaTrade_essay_config_V2.json OUT.pdf [FONT_DIR]

Reads the charts and captions.json from the config's fig_dir and the section of each chart from the essay, so the pack
shows what the Word generator will place. It changes none of them.
"""
import json, os, re, sys
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak, KeepTogether
from xml.sax.saxutils import escape

cfg = json.load(open(sys.argv[1], encoding="utf-8"))
out = sys.argv[2]
fd = sys.argv[3] if len(sys.argv) > 3 else "/usr/share/fonts/truetype/liberation"
pdfmetrics.registerFont(TTFont("LS", os.path.join(fd, "LiberationSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("LSB", os.path.join(fd, "LiberationSans-Bold.ttf")))
caps = json.load(open(os.path.join(cfg["fig_dir"], "captions.json"), encoding="utf-8"))
essay = open(cfg["md_path"], encoding="utf-8").read()
where, sec = {}, ""
for line in essay.splitlines():
    if line.startswith("## "):
        sec = line[3:].strip()
    m = re.match(r"\[\[FIG:(\d+)\]\]$", line)
    if m:
        where[m.group(1)] = sec
H = ParagraphStyle("h", fontName="LSB", fontSize=15, leading=19, textColor=HexColor("#1F3864"), spaceAfter=6)
B = ParagraphStyle("b", fontName="LS", fontSize=9.5, leading=13, spaceAfter=10)
I = ParagraphStyle("i", fontName="LS", fontSize=8.8, leading=12, leftIndent=12)
L = ParagraphStyle("l", fontName="LS", fontSize=9, leading=12, textColor=HexColor("#2E75B6"), spaceAfter=3)
C = ParagraphStyle("c", fontName="LS", fontSize=9.2, leading=12.6, spaceBefore=6)
doc = SimpleDocTemplate(out, pagesize=landscape(letter), leftMargin=36, rightMargin=36, topMargin=34, bottomMargin=30,
                        title=f"{cfg['title']} — V2 chart pack", author="不負責任 Research")
S = [Paragraph(escape(f"{cfg['title']} — V2 chart pack"), H),
     Paragraph(escape("R3 gate, 2 January 2027. Sixteen charts as drawn by make_charts_chinatrade_v2.py with its checks on "
                      "(checks OK). The captions are those of captions.json, which the generator places under each chart in "
                      "Word. January–November periods are hatched, with hollow points. Figure 16 covers 2018–2025 and is "
                      "unchanged from V1 apart from its retrieval date."), B)]
for n in sorted(caps, key=int):
    first = re.match(r"(Figure \d+\. .*?)(?:\. |$)", caps[n]["cap"]).group(1)
    S.append(Paragraph(f"{escape(first)} <font color='#777777'>— Section {escape(where[n])}</font>", I))
W = landscape(letter)[0] - 72
for n in sorted(caps, key=int):
    S += [PageBreak(), Paragraph(escape(f"Figure {n} · Section {where[n]}"), L),
          Image(os.path.join(cfg["fig_dir"], caps[n]["file"]), width=W, height=W * 7 / 15), Paragraph(escape(caps[n]["cap"]), C)]
doc.build(S)
print("chart pack:", out, len(caps), "charts")
