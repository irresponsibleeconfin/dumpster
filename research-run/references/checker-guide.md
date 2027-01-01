# The number check: how to feed it, run it and read it

`scripts/check_run.py` compares a tagged draft with its ledger, and the ledger with the sources. It works like a junior with a ruler and a calculator: it reads every figure, finds its row, fetches the series again, and redoes each calculation. It does not know whether a sentence is true. That is the claim check (`claim-checker.md`).

Contents: 1 Ledger. 2 Series ID. 3 Raw data. 4 Derived figures. 5 Tags. 6 Running it. 7 Reading the report. 8 How far to trust it. 9 Changing it.

## 1. The ledger

**One figure per row.** When a row holds five closing prices, a wrong price can match one of the other four and pass.

| ID | Claim / figure | Value | Unit | Period | Series ID | Basis | Vintage | Coverage | Source | Tier | Published | URL | Used in |
|----|----------------|-------|------|--------|-----------|-------|---------|----------|--------|------|-----------|-----|---------|
| L1 | US CPI inflation, November | 3.7 | % | 2026-11 | FRED:CPIAUCNS pc1 | on a year earlier, NSA | latest |  | BLS, through FRED | 1 | 2026-12-10 | https://fred.stlouisfed.org/series/CPIAUCNS | s1 |
| L2 | US CPI inflation, June 2022 | 9.1 | % | 2022-06 | FRED:CPIAUCNS pc1 | on a year earlier, NSA | latest | high since 1982-01 (monthly) | BLS, through FRED | 1 | 2022-07-13 | https://fred.stlouisfed.org/series/CPIAUCNS | s1 |
| L3 | S&P 500 earnings growth, third quarter | 32.9 | % | 2026-Q3 |  | on a year earlier | latest (weekly) |  | FactSet Earnings Insight | 2 | 2026-11-20 | https://insight.factset.com | s3 |

The four newer columns:

- **Series ID** lets the script fetch the figure again. Leave it blank when the source is a page or a PDF; the claim checker opens those.
- **Basis** says what kind of number it is: on a year earlier, on the quarter, annualised, year to date, single month, month-end, average, NSA or SA, nominal or real, target or effective rate. Most wrong uses of a right figure are a basis mix-up.
- **Vintage** is `latest`, `first print`, or `as of 2026-06-25`. Add how often the source appears when it is a publication that is replaced: `latest (weekly)`. The script then warns when the edition is old.
- **Coverage** is filled only for a record, a peak, a low or a first: `high since 2002-08 (weekly)`. If the high comes from a handful of readings, write `(sample of 12 readings)`.

Two habits that help the script:

- **Put every limit in the claim**: domestic, foreign, excluding, expected, flash. The script then checks that the sentence carries it. It also reads the name of the series in a saved FRED pull and the comment lines of a data file.
- **Write a publication's name the same way each time.** That is how it notices that one figure has moved to a newer edition and another has not.

Write periods as `2026-11`, `2026-Q3`, `2026` or `2026-11-20`. Write a financial year as `FY2026-27`, because `2011-12` reads as December 2011. For part of a year write `Jan-Sep 2026`.

## 2. Series ID

`SOURCE:series`, then what was done to it.

| Entry | Meaning |
|---|---|
| `FRED:UNRATE` | the figure as published |
| `FRED:CPIAUCNS pc1` | per cent change on a year earlier |
| `FRED:CPIAUCNS pch` | per cent change on the period before |
| `FRED:GDPC1 pca` | the same, annualised |
| `FRED:PAYEMS chg` or `ch1` | change on the period before, or on a year earlier |
| `FRED:CPIAUCNS pc1 avg` | for a quarter or a year: the months are averaged first, then compared with a year earlier; `sum` and `eop` (end of period) also work |
| `FRED:BOPGSTB x0.001` | multiplied, here from millions to billions |
| `BLS:CUUR0000SA0 pc1` | from the BLS itself |
| `TV:ECONOMICS:USIRYY` | from a saved TradingView result |
| `FILE:data/jp_margin.csv#total_buy x0.000001` | from a data file in the run folder: column `total_buy` |
| `FILE:data/margin.csv#balance[market=TW]` | the same, keeping only the rows where `market` is TW |

## 3. Raw data goes into `pulls/`, untouched

The check is worth nothing if the same hand types the figure twice.

- When a connector returns a series, ask for its full history and have the result saved to a file, then copy that file into `pulls/` as it is. A short result stays in the chat and would have to be retyped; a long one is saved.
- Name it so that a person can find it: `FRED_CPIAUCNS_20261231.json`. The script reads the series name from inside the file, and says so when a saved copy is more than a week old.
- Files downloaded from an exchange or an agency go into `data/` and are read with `FILE:`. Lines that start with `#` are treated as comments.
- What is not in `pulls/` the script tries to fetch: FRED and BLS only. In the claude.ai workspace FRED is closed to scripts unless the site is on the allowed list, and BLS can refuse when its free daily allowance, which the workspace shares, is used up. Saved pulls avoid both problems.

**TradingView: prices and release-day figures, not history.** On 31 December 2026 its US GDP growth series differed from FRED in 19 of 23 quarters since 2021, twice with the opposite sign. It appears to keep each figure as first settled and to leave out later revisions. Take the history of any revised series from FRED or the agency.

## 4. Derived figures

Every figure that was worked out gets a K row with its formula, in `ledger.md` or `calc.md`.

| ID | What it is | Formula | Value | Unit | Dates | Used in |
|----|------------|---------|-------|------|-------|---------|
| K1 | Fall from the peak | pct(L8, L7) | -36.3 | % |  | s4 |
| K2 | Unrestricted loans as a share of margin | share(L9, L10) | 63.2 | % |  | s4 |
| K3 | Policy rate less inflation | L5 - L1 | 0.55 | pp | latest daily rate against latest monthly inflation | s1 |

- Over time: `pct(new, old)`, `diff(new, old)`, `cagr(new, old, years)`.
- At one date: `share(part, whole)`, `real(nominal, inflation)`.
- Others: `annualise(q)`, `deannualise(a)`, `avg(...)`, `total(...)`, `max(...)`, `min(...)`, `abs(...)`, and plain `+ - * /` with brackets.
- When the inputs of a share, a ratio or a difference have different dates, the script says so. If that is intended, give the reason in the Dates column.
- A figure that needs a script of its own (a percentile, a regression) names the script in the Formula column. It is listed as not recomputed.

## 5. Tags

| In the draft | Meaning |
|---|---|
| `3.7{L1}%` or `3.7%{L1}` | the figure in row L1. The tag comes straight after the figure |
| `36.3{K1}%` | a derived figure |
| `{L1,L2}` | two rows that both hold it |
| `**Table 2. Margin debt** {L40-L63}` | a table caption: its cells, read row by row, are L40 to L63 in that order |
| `{-}` | needs no source: an age, an example, a round number of years |
| `{old}` | quoted from an earlier edition |

Counts up to 12, dates, lengths of time and names such as S&P 500 need no tag. In a table with a caption tag, the first column is read as labels. The clean copy, without tags, is written with `--clean`.

**An older essay that gets new passages.** Drafts made before December 2026 have tags like `[L16]` at the end of a sentence. Leave those as they are and give a rewritten passage the newer tags. The script settles the style for each table row, list item and paragraph, so use one style within each. New ledger rows go into a table of their own below the old one, with all the columns of section 1. Check that the essay's export script removes both kinds of tag.

## 6. Running it

```
python <skill folder>/scripts/check_run.py <run folder> --plant 120
python <skill folder>/scripts/check_run.py <run folder> --clean essay_final.md
```

It finds the newest ledger and the newest file with `draft` or `tagged` in its name. `--plant 120` puts 120 small errors into a copy in memory and reports how many it would have caught, so each essay has its own measure of trust. It writes `check_report.md` and `claims_to_check.md` and never writes over a file or changes the draft, the ledger or the data.

**On a computer without Claude.** Keep `check_run.py` and `check_run.bat` in one folder and drag the run folder onto `check_run.bat`. It needs Python 3.8 or later and nothing else, and opens the report in Notepad. From a home connection it can fetch FRED and BLS series itself. TradingView figures still need a result that Claude has saved in `pulls/`.

The claim check cannot run this way. It is a brief for Claude, so it needs a Claude conversation, the Claude desktop app with the run folder added, or Claude Code.

## 7. Reading the report

| Word | Meaning | What to do |
|---|---|---|
| fail | certain: the draft, the ledger or the source disagree | Correct it. If the source was revised, update the ledger row first, then every sentence that uses it |
| look | a reason for doubt: a date, a sign, a mixed interval, an old edition, two sides that do not match | Settle it, or leave it to the claim checker |
| not tested | nothing could be compared | Say so in the checks table. It is not a pass |

The line "How much this covers" says how many ledger figures went back to a source. A clean report on few comparisons proves little.

`claims_to_check.md` is the work list for the claim checker:

| Part | What it holds |
|---|---|
| A | records, peaks and firsts |
| B | sweeping words, and figures written as words |
| C | headline paragraphs on secondary sources alone |
| D | points the script could not settle |
| E | rows to open at the source |
| F | comparisons, with the period and basis of each side |
| G | gaps: everything marked as not confirmed or not found, in the draft, the ledger and `RUN_STATE.md`. Try each again on the last day |
| H | the rest of the text |

Never settle a mismatch by changing the draft to fit the ledger, or the ledger to fit the draft, without opening the source.

## 8. How far to trust it

Measured on 31 December 2026, the logic check on 1 January 2027.

| Test | Result |
|---|---|
| A finished essay with 442 tagged figures, for which the script was not written: 1,000 small errors planted | 1,000 caught; 9 false alarms |
| An essay in the older layout (several figures per row, one tag per sentence): 1,000 planted | 877 caught |
| Errors planted in ledger rows that have a Series ID: 800 | 800 caught |
| Right figure, wrong month or quarter in the sentence | 48 of 115 caught |
| The logic check: 20 faults planted in two copies of a finished essay of 25,000 words, four of each kind, read by two agents that were not told | 15 found: contradiction 4, promise 4, term 3, too strong 4, missing step 0. Twenty are few: the true rate can be anywhere from about 53% to 89% |
| The same after its brief was improved for missing steps: four new ones | 2 found, one of them only in passing |
| Four runs of the logic check on the same essay | one run alone raised 57% to 73% of the objections that all four found |

The number check cannot see:

- a true figure used for the wrong point, or a cause that is not there;
- a comparison of two untagged statements, such as "turnover was far below 2020-21". It is listed in part F, not tested;
- charts. S6 still needs an eye on every chart, title and caption. Chart data can be tested by giving the plotted figures rows with a `FILE:` entry;
- figures written as words (a third, doubled). They are listed for the claim checker;
- a wrong figure that the agency itself published. FRED and TradingView often republish the same agency, so their agreement is one source, not two;
- anything behind a page, a PDF or a login. Those rows are listed for the claim checker;
- a figure marked `{-}` or `{old}`. Read that list once.

## 9. Changing it

The words that mark a record, a sweeping claim, a comparison, a gap, a limit, a fall or a banned source are plain lists at the top of the script. Add a word in quotes and a comma. Nothing else needs to change. When a run log shows a new kind of error twice, propose a new rule in the retro.
