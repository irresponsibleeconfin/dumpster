# China trade essay, second edition: data, tables and number checks

Three scripts that carry an essay on China's trade from one month's customs data to the next. They read three Excel workbooks built from China's customs statistics (GACC) and Hong Kong's trade statistics (C&SD), and the first edition of the essay. Neither the workbooks nor the essay is in this folder, so the scripts show the method; they do not run by themselves.

## The three scripts

| Script | What it does |
|---|---|
| `essay_data_chinatrade_v2.py` | Reads the workbooks and last year's figures for the same months, adds them up by country, region and goods, and writes one small file per table and chart. It stops if totals do not agree with each other or with the published figures |
| `make_tables_chinatrade_v2.py` | Turns those files into the essay's tables, so that no cell is typed by hand. With `--check-v1` it rebuilds the first edition's tables and compares them cell by cell |
| `scan_stale_chinatrade_v2.py` | Lists every number in the text that still belongs to the old period. With `--map` it shows, for each number of the first edition, where it came from and what it is now |

## Use them

```
python essay_data_chinatrade_v2.py base
python essay_data_chinatrade_v2.py tables
python make_tables_chinatrade_v2.py
python scan_stale_chinatrade_v2.py essay.md --list
```

Python 3.10 with `pandas`, `numpy` and `openpyxl`. The second and third scripts need nothing beyond Python itself.

## Limits

- The data script handles one to eleven months of a year. It stops on a full year.
- The scan proves that a number is old. It does not prove that a number stands in the right sentence.
- Goods sent through Hong Kong are moved to their final destination with an assumed re-export margin of 23%. That is an estimate.

## Licence

MIT, copyright 2026 不負責任 Research (irresponsibleeconfin@gmail.com). The terms are in the LICENSE file at the top of this repository.
