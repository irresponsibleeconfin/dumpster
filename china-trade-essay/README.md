# China trade essay, second edition: data, tables, charts and checks

Scripts that carry an essay on China's trade from one month's customs data to the next. They read three Excel workbooks built from China's customs statistics (GACC) and Hong Kong's trade statistics (C&SD), and the first edition of the essay. Neither the workbooks nor the essay is in this folder, so the scripts show the method; they do not run by themselves.

## From workbooks to tables

| Script | What it does |
|---|---|
| `essay_data_chinatrade_v2.py` | Reads the workbooks and last year's figures for the same months, adds them up by country, region and goods, and writes one small file per table and chart. It stops if totals do not agree with each other or with the published figures |
| `make_tables_chinatrade_v2.py` | Turns those files into the essay's tables, so that no cell is typed by hand. With `--check-v1` it rebuilds the first edition's tables and compares them cell by cell |
| `scan_stale_chinatrade_v2.py` | Lists every number in the text that still belongs to the old period. With `--map` it shows, for each number of the first edition, where it came from and what it is now |

## From text to a finished draft

| Script | What it does |
|---|---|
| `patch_blocks_chinatrade_v2.py` | Changes a section of the first edition into the second, paragraph by paragraph. Each change names the exact old words and stops if they are not there |
| `assemble_chinatrade_v2.py` | Joins the section files into one essay, in order, and counts words, tables, charts and key judgments |
| `make_charts_chinatrade_v2.py` | Draws the 16 charts. It first checks that the numbers it plots are the numbers in the text, and draws nothing if one differs |
| `make_chartpack_chinatrade_v2.py` | Puts the 16 charts and their captions into one PDF for review |
| `check_refs_chinatrade_v2.py` | Checks that every source in the reference list is cited in the text, and counts sources by type |
| `audit_text_chinatrade_v2.sh` | Counts what the house rules forbid in a text, such as vague words and tables without a source |
| `list_numbers_chinatrade_v2.py` | Lists every number in the sentences of the essay, with the tables and evidence files that hold the same number. A number found in neither is checked first |
| `recheck_text_chinatrade_v2.py` | Works out 439 numbers of the text again from the data, and stops if one differs in its last digit |
| `check_numbers_chinatrade_v2.py` | The independent check. Works out the numbers of the finished essay again, straight from the workbooks: tables, sentences, chart captions and the values behind the charts. A number that comes from an article or a release is compared with the note taken from it. With `--plant 50` it also puts 50 wrong numbers into a copy of the essay and counts how many it finds |

## Use them

```
python essay_data_chinatrade_v2.py base
python essay_data_chinatrade_v2.py tables
python make_tables_chinatrade_v2.py
python scan_stale_chinatrade_v2.py essay.md --list
python assemble_chinatrade_v2.py config.json
python make_charts_chinatrade_v2.py config.json
python make_chartpack_chinatrade_v2.py config.json charts.pdf
python check_refs_chinatrade_v2.py references.md section1.md section2.md
bash audit_text_chinatrade_v2.sh essay.md
python list_numbers_chinatrade_v2.py essay.md numbers.csv evidence1.md evidence2.md
python recheck_text_chinatrade_v2.py
python check_numbers_chinatrade_v2.py --plant 50
```

Python 3.10 with `pandas`, `numpy` and `openpyxl` for the data, `matplotlib` and `Pillow` for the charts, and `reportlab` for the chart PDF. The other scripts need nothing beyond Python itself.

## Limits

- The data script handles one to eleven months of a year. It stops on a full year.
- The scan proves that a number is old. It does not prove that a number stands in the right sentence.
- The chart script checks about sixty numbers against the text, not all of them.
- The recheck reads the same data files as the tables, so it is not an independent check. It leaves out figures that come from a release or an article.
- The number check shares no sums with the other scripts. It proves that a number follows from the workbooks or stands in the notes. It does not prove that a note was read correctly from its source, or that a sentence claims no more than its numbers show: a second reader checks that.
- The number check and the recheck name the lines of this edition of the essay. The next edition needs new lists of sums; the part that reads the workbooks can stay.
- Goods sent through Hong Kong are moved to their final destination with an assumed re-export margin of 23%. That is an estimate.

## Licence

MIT, copyright 2026 不負責任 Research (irresponsibleeconfin@gmail.com). The terms are in the LICENSE file at the top of this repository.
