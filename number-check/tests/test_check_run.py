# -*- coding: utf-8 -*-
# Copyright (c) 2026 不負責任 Research (irresponsibleeconfin@gmail.com). MIT License: keep this line when you copy the file.
"""
Tests of check_run.py. Run them after every change to the script:

    python tests/test_check_run.py

Plain-language walkthrough: each line that starts with t(...) gives the script a small piece of text or a few ledger
rows, and says what the answer has to be. At the end the file prints how many answers were right. Anything other than
"0 wrong" means that a change has broken something that worked before. No internet connection is needed.
"""
import datetime as dt, importlib.util, io, re, sys, tempfile, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sp = importlib.util.spec_from_file_location("check_run", ROOT / "check_run.py")
c = importlib.util.module_from_spec(sp); sp.loader.exec_module(c)
ok = bad = 0
def t(name, got, want):
    global ok, bad
    if got == want: ok += 1
    else: bad += 1; print("WRONG", name, "| got", got, "| want", want)

# ---- 1. figures, tags, periods, formulas and sources ----
# what counts as a figure, and what does not
F=lambda s:[(("-" if f["neg"] else "")+f["s"]+f["unit"]) for f in c.figures(s)]
t("dates",F("On 26 November 2026, in Nov 2026, 2026-11-20, by 2030, in 2016-2026, end-2025, FY2026-27, 3Q26, Q3 2026, 1H26, 9M 2026 and the 1990s."),[])
t("names",F("The S&P 500, Nikkei 225, KOSPI 200, CSI 300, STOXX 600, Topix 500, G7, COVID-19, HBM4, A320, GPT-5 and Basel 3."),[])
t("structure",F("## 4.3 Heading\n1. First\n**2. Second** See Table 4, Figures 5 and 6, Section 4.1 and [[FIG:3]]."),[])
t("time",F("The 10-year yield, a 3-month average, 24-hour trading and a 2 nm chip."),[])
t("money",F("US$1,502 bn, NT$838bn, HK$5, £14.5bn, RMB5bn, 38.6 tn won, ¥7.02tn and 25 basis points"),["1,502bn","838bn","5","14.5bn","5bn","38.6tn","7.02tn","25basis points"])
t("signs",F("It fell −3.6% and -4.2%, a range of 2.1-2.5% (–1.0%)"),["-3.6%","-4.2%","2.1","2.5%","1.0%"])
t("percentile",F("the 90th percentile on the 26th floor"),["90th percentile"])
t("chinese",F("2026年11月通脹3.7%，標普500升2.5厘，市值95.3兆，第3季賣出838億，12月16日加息25點子"),["3.7%","2.5厘","95.3兆","838億","25點子"])
t("references",F("Text 5.5%.\n\n## References\n\n- A. (2026). 99.9% of it."),["5.5%"])
t("urls",F("[link](https://x.com/a?b=12345) and https://y.org/9876 but 4.4% stays"),["4.4%"])
t("year-like money",F("a price of $2026 and 2,026 units"),["2026","2,026"])
# units
U=lambda f,v,u:c.fits(dict(zip(("s","unit"),f)),{"v":v,"unit":""},u)
t("tn/bn",U(("1.5","trillion"),1502.1,"US$ bn"),"yes"); t("bn slip",U(("1.5","bn"),1502.1,"US$ bn"),"no"); t("億",U(("8,381","億"),838.1,"NT$ bn"),"yes"); t("bp",U(("25","basis points"),0.25,"pp"),"yes")
t("rounded",U(("30","%"),30.1,"%"),"yes"); t("too coarse",U(("31","%"),30.4,"%"),"no"); t("thousand",U(("34,000",""),-34.2,"thousand"),"yes"); t("thousand wrong",U(("35,000",""),-34.2,"thousand"),"no"); t("kind",U(("3.7","%"),3.7,"index"),"yes")
# periods
P=c.period
t("P1",P("2026-Q3"),("Q",2026*4+2)); t("P2",P("3Q26"),("Q",2026*4+2)); t("P3",P("Q3 2026"),("Q",2026*4+2)); t("P4",P("Nov 2026"),("M",2026*12+10)); t("P5",P("2029-30"),None); t("P6",P("26 Nov 2026"),("D",dt.date(2026,11,26).toordinal())); t("P7",P("Aug-Oct 2026"),None)
# formulas
G={"L1":4.3,"L2":2.5,"L3":503.34,"L4":828.8}
t("f1",round(c.work_out("deannualise(L1)",G.get),2),1.06); t("f2",round(c.work_out("share(L3, L4)",G.get),1),60.7); t("f3",round(c.work_out("(L1 − L2) × 2",G.get),1),3.6)
for evil in ("__import__('os').system('echo x')","L1.__class__","open('x')","[L1 for x in 1]"):
    try: c.work_out(evil,G.get); t("evil "+evil,"ran","refused")
    except (ValueError,SyntaxError,TypeError): t("evil","refused","refused")
# the direct FRED route, with a stand-in for the website
class R(io.BytesIO):
    def __enter__(s): return s
    def __exit__(s,*a): pass
real=urllib.request.urlopen; urllib.request.urlopen=lambda *a,**k:R(b"observation_date,UNRATE\n2026-09-01,4.2\n2026-10-01,.\n2026-11-01,4.0\n")
d=Path(tempfile.mkdtemp()); s=c.Source(d,False,dt.date(2026,12,31)); r=s.get("FRED:UNRATE",[2026]); urllib.request.urlopen=real
t("fred obs",[(str(a),b) for a,b in r["obs"]],[("2026-09-01",4.2),("2026-11-01",4.0)]); t("fred saved",[p.name for p in (d/"pulls").iterdir()],["FRED_UNRATE_20261231.csv"])
s2=c.Source(d,True,dt.date(2026,12,31)); t("reread",len(s2.have["FRED:UNRATE"]["obs"]),2)
t("gap",c.reading(r,"lin","",("M",2026*12+9)),(None,"the source has no figure for 2026-10"))

# ---- 2. the three rules of version 2: gaps, editions, like with like ----
R=lambda **k: c.Row(dict(dict(id="L1",claim="",value="",unit="",period="",series="",basis="",vintage="",coverage="",source="",published="",formula="",derived=False,vals=[{"v":1,"tol":0.5,"unit":""}]),**k))
S=lambda p,b="",u="",cl="": c.span(R(period=p,basis=b,unit=u,claim=cl))
D=dt.date
# what a period covers
t("month flow",S("2026-10"),(D(2026,10,31),1)); t("month-end balance",S("2026-10","month-end"),(D(2026,10,31),0)); t("quarter",S("2026-Q3"),(D(2026,9,30),3)); t("quarter-end",S("2026-Q1","end of quarter"),(D(2026,3,31),0))
t("year",S("2020"),(D(2020,12,31),12)); t("day",S("2026-11-20"),(D(2026,11,20),0)); t("range",S("Jan-Sep 2026"),(D(2026,9,30),9)); t("range 2",S("2026 Jan-Sep"),(D(2026,9,30),9)); t("range 3",S("Nov 2025 to Jan 2026"),(D(2026,1,31),3))
t("range 4",S("2026-04 to 2026-11"),(D(2026,11,30),8)); t("9M",S("9M 2026"),(D(2026,9,30),9)); t("1H",S("1H26"),(D(2026,6,30),6)); t("ytd",S("2026-09","year to date"),(D(2026,9,30),9)); t("FY",S("FY2026-27"),None); t("text",S("early 2020s"),None)
# the same thing at two dates, or two things
t("same",c.same_series(R(claim="Turnover ratio, Korea, 2020"),R(claim="Turnover ratio, Korea, 2026 to September")),True); t("different",c.same_series(R(claim="Hedge funds, borrowing through prime brokers"),R(claim="US margin debt, October")),False)
t("by id",c.same_series(R(claim="a b",series="FRED:UNRATE"),R(claim="x y",series="FRED:UNRATE")),True); t("by id 2",c.same_series(R(claim="a b",series="FRED:UNRATE"),R(claim="a b",series="FRED:CPIAUCNS pc1")),False)
# has the sentence named the date?
t("named",c.declared(R(period="2026-03",basis="month-end"),"It was US$1,221 bn at the end of March."),True); t("not named",c.declared(R(period="2026-10"),"It was US$1,448 bn."),False); t("named quarter",c.declared(R(period="2026-Q1"),"in the first quarter of 2026"),True); t("wrong year",c.declared(R(period="2026-03"),"in March 2025"),False); t("年",c.declared(R(period="2026-10"),"2026年10月嘅數字"),True)
# comparisons
def hit(p,s): return bool(re.search(p,s,re.I))
for s in ("the larger, quieter pool","US$903 bn compares with US$1,448 bn","built with less trading","far below 2020-21","grew more slowly than the other 493","twice as large as last time","relative to the market","margin debt outweighs it","比起美國","高過預期"): t("compares: "+s,hit(c.COMPARING,s),True)
for s in ("more than 5% of GDP","more than 98% of trading","16% fewer than a year earlier","lower than in the same months","higher than expected","at least three more months","more or less","nonetheless important","it rose further"): t("no comparison: "+s,hit(c.COMPARING,s),False)
for s in ("sat outside the margin statistics","series does not capture","It leaves out a pool","is not in them","on top of margin debt","孖展以外"): t("outside: "+s,hit(c.OUTSIDE,s),True)
for s in ("one of the outsiders","a leaver","included in the total"): t("not outside: "+s,hit(c.OUTSIDE,s),False)
# gaps
for s in ("could not be confirmed and are excluded","was not reachable on 27 November","no market-wide count was retrieved","no harmonised exchange-level margin series was identified","still unconfirmed, still excluded","whether a series exists needs to be confirmed","data not yet published","[UNSOURCED]","未能確認","有待公布"): t("gap: "+s,hit(c.GAPS,s),True)
for s in ("the good news has not reached households","the rule was confirmed on 24 November","it did not rise","no change was made","is not expected to rise","It was published on 11 December"): t("no gap: "+s,hit(c.GAPS,s),False)
# limits
def lim(row,text): return [n for n,(a,b) in c.SCOPE.items() if re.search(a,row,re.I) and not re.search(b,text,re.I)]
t("domestic",lim("Hedge Funds (Domestic); secured borrowing","Hedge-fund borrowing was US$903 bn"),["domestic only"]); t("domestic said",lim("Hedge Funds (Domestic); secured borrowing","Domestic hedge funds owed US$903 bn"),[]); t("GDP",lim("Gross domestic product, real","GDP grew 2.5%"),[])
t("excluding",lim("Pre-tax profit, listed companies excluding financial holding companies","Listed companies' profit rose 82.69%"),["less than the whole"]); t("expected",lim("Share of index earnings, expected","while producing about 32% of index earnings"),["what is expected"]); t("flash",lim("CPI, flash","Inflation was 2.1%"),["first estimates"]); t("foreign exchange",lim("Foreign exchange reserves","Reserves were US$3.4 tn"),[])
# parts of a total
P=lambda *v: {f"L{n}":R(id=f"L{n}",period="2026-11-20",source="JPX",unit="JPY mn",vals=[{"v":x,"tol":0.5,"unit":""}]) for n,x in enumerate(v,1)}
t("three parts",sorted({k[0] for k in c.parts_of_totals(P(5632962,3066263,2563780,2919))}),["L2","L3","L4"]); t("two parts",sorted({k[0] for k in c.parts_of_totals(P(34505,30104,4401))}),["L2","L3"]); t("no parts",c.parts_of_totals(P(5632963,3066263,2563780,2919)),{}); t("too coarse",c.parts_of_totals(P(500,300,200)),{})
q=P(5632962,3066263,2563780,2919); q["L4"]["period"]="2026-11-13"; t("another date",c.parts_of_totals(q),{})
# editions
def ed(*x,used=None):
    rep=c.Report(); rows={f"L{n}":R(id=f"L{n}",source=s,published=p,vintage=v) for n,(s,p,v) in enumerate(x,1)}; c.editions(rows,set(used or rows),rep); return [m.split(" come")[0] for _,m in rep.look]
t("older edition",ed(("FactSet, Earnings Insight","2026-10-30",""),("FactSet, Earnings Insight (John Butters)","2026-11-20","")),["L1 (2026-10-30)"]); t("newspaper",ed(("Liberty Times","2026-11-04",""),("Liberty Times","2026-11-20","")),[]); t("marked as of",ed(("FactSet, Earnings Insight","2026-10-30","as of 2026-10-30"),("FactSet, Earnings Insight","2026-11-20","latest")),[])
t("unused",ed(("FactSet, Earnings Insight","2026-10-30",""),("FactSet, Earnings Insight","2026-11-20",""),used=["L2"]),[]); t("weekly by vintage",ed(("AAA, gasoline prices","2026-11-06","latest (weekly)"),("AAA, gasoline prices","2026-11-20","latest (weekly)")),["L1 (2026-11-06)"])
# the ledger: rows below a blank line, and rows outside a table
h="| ID | Claim | Value | Unit |\n|--|--|--|--|\n| L1 | a | 1.5 | % |\n\n| L2 | b | 2.5 | % |\n"; rows,_,_=c.read_ledger(h); t("below a blank line",sorted(rows),["L1","L2"])
x=h+"\nText in between.\n\n| L3 | c | 3.5 | % |\n"; rows,_,_=c.read_ledger(x); t("outside a table",list(c.unread(x,rows)),["L3"]); y=h+"\n| ID | Status | Note |\n|--|--|--|\n| L1 | C | ok |\n"; rows,_,_=c.read_ledger(y); t("status table",(sorted(rows),c.unread(y,rows),rows["L1"].value),(["L1","L2"],{},"1.5"))

# ---- 3. version 2.1: an older text with newer passages ----
# an older text (square tags after a sentence) with newer pieces (curly tags on every figure)
L="""| ID | Claim | Value | Unit | Period | Source | Tier | Published | URL | Used in |
|--|--|--|--|--|--|--|--|--|--|
| L1 | a and b | 15.5; 27.25 | % | 2026-10 | X | 1 | 2026-11-01 | u | 1 |
| L2 | c | 38.75 | % | 2026-10 | X | 1 | 2026-11-01 | u | 1 |

| ID | Claim | Value | Unit | Period | Series ID | Basis | Vintage | Coverage | Source | Tier | Published | URL | Used in |
|--|--|--|--|--|--|--|--|--|--|--|--|--|--|
| L3 | d | 44.25 | % | 2026-10 |  | on a year earlier | latest |  | X | 1 | 2026-11-01 | u | 1 |
| L4 | e | 56.5 | % | 2026-10 |  | on a year earlier | latest |  | X | 1 | 2026-11-01 | u | 1 |
"""
rows,_,_=c.read_ledger(L); assert sorted(rows)==["L1","L2","L3","L4"]
def run(text):
    rep=c.Report(); s,m,_=c.check_draft(text,rows,rep); return s,m,[x for _,x in rep.fail],[x for _,x in rep.look if not x.startswith("Date")]
OLD="The first rose 15.5% and the second 27.25% [L1]."
s,m,f,l=run(OLD); t("old only",(s,m,f,l),(False,False,[],[]))
s,m,f,l=run("The third rose 44.25{L3}%."); t("new only",(s,m,f,l),(True,False,[],[]))
s,m,f,l=run(OLD+"\n\nThe third rose 44.25{L3}%."); t("both",(s,m,f,l),(True,True,[],[]))
s,m,f,l=run(OLD+"\n\nThe third rose 44.25{L3}% and the fourth 56.5%."); t("both, new figure untagged",(len(f),len(l),"no tag on 56.5" in f[0]),(1,0,True))
s,m,f,l=run(OLD+"\n\nThe third rose 45.25{L3}%."); t("both, new figure wrong",(len(f),"45.25" in f[0]),(1,True))
s,m,f,l=run("The first rose 16.5% and the second 27.25% [L1].\n\nThe third rose 44.25{L3}%."); t("both, old figure wrong: a look",(f,len(l)),([],1))
s,m,f,l=run("The first rose 15.5% and the second 27.25%.\n\nThe fourth rose 38.75% [L2].\n\nThe third rose 44.25{L3}%."); t("both, old paragraph without a tag",(f,len(l)),([],2))
B="- The first rose 15.5% [L1].\n- The third rose 44.25{L3}%.\n- The second rose 27.25% [L1]."
s,m,f,l=run(B); t("list with one new item",(f,l),([],[]))
s,m,f,l=run(B.replace("44.25{L3}","44.25")+"\n- The fourth rose 56.5{L4}%."); t("list, an untagged item reads as old",(f,len(l)),([],1))
s,m,f,l=run("1. The first rose 15.5% [L1].\n2. The third rose 44.25{L3}% and 56.5%.\n3. The second rose 27.25% [L1]."); t("numbered list, one new item with a hole",(len(f),l),(1,[]))
T="**Table 1. Rates**\n\n| Rate | Value | Source |\n|---|---|---|\n| first | 15.5% | X [L1] |\n| third | 44.25{L3}% | X |\n| second | 27.25% | X [L1] |\n"
s,m,f,l=run(T); t("table, tags in the source cells, one new row",(f,l),([],[]))
s,m,f,l=run(T.replace("44.25{L3}","45.25{L3}")); t("the same, new row wrong",(len(f),l),(1,[]))
T="**Table 1. Rates [L1][L2]**\n\n| Rate | Value |\n|---|---|\n| first | 15.5% |\n| third | 44.25{L3}% |\n| fourth | 38.75% |\n"
s,m,f,l=run(T); t("table with an old caption tag, one new row",(f,l),([],[]))
s,m,f,l=run(T.replace("38.75","39.75")); t("the same, old row wrong: a look",(f,len(l)),([],1))
T="**Table 1. Rates** {L3,L4}\n\n| Rate | Value |\n|---|---|\n| third | 44.25% |\n| fourth | 56.5% |\n"
s,m,f,l=run(OLD+"\n\n"+T); t("new table in an old text",(f,l),([],[]))
s,m,f,l=run(OLD+"\n\n"+T.replace("56.5%","57.5%")); t("the same, wrong cell",(len(f),l),(1,[]))
s,m,f,l=run("The third rose 44.25{L3}%\nand the fourth rose\n56.5%.\n\n"+OLD); t("a paragraph over several lines",(len(f),l),(1,[]))
s,m,f,l=run("The third rose 44.25{L3}% [see note].\n\nThe fourth rose 56.5%."); t("a bracket that is no tag",(m,len(f)),(False,1))

# ---- 4. the example: three mistakes put in on purpose ----
import subprocess
with tempfile.TemporaryDirectory() as tmp:
    run = subprocess.run([sys.executable, str(ROOT / "check_run.py"), str(ROOT / "Example run"), "--offline",
                          "--run-date", "2026-12-31", "--out", tmp], capture_output=True, text=True, encoding="utf-8", errors="replace")
    t("the example has 3 mistakes", "to correct: 3" in run.stdout, True)

print(f"{ok} right, {bad} wrong")
sys.exit(bad > 0)
