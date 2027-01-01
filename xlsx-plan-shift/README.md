# Plan shift for Excel

Moves planned rows in an Excel schedule to other dates and leaves everything else as it was: what you have logged, the formatting and the formulas. It works on any dated plan kept one row per day.

## The two scripts

| Script | What it does |
|---|---|
| `xlsx_move_rows.py` | Copies chosen columns from one row to another, and sets single cells. It reads its instructions from a JSON file |
| `xlsx_refresh_values.py` | Works out every formula again with LibreOffice and stores the results, so that a preview or a phone app shows the right figures |

## Use it

```
python xlsx_move_rows.py plan.xlsx instructions.json moved.xlsx
python xlsx_refresh_values.py moved.xlsx final.xlsx
```

The first script needs Python 3.8 or later. The second also needs LibreOffice and the package `openpyxl`.

An example of `instructions.json`, which moves the plan in row 10 to row 24 and marks row 10 as a day off:

```json
{"Daily plan": {
  "copy": [{"from": 10, "to": 24, "cols": ["D", "E", "F"]}],
  "set": {"E10": "Day off", "F10": 0}}}
```

Make a copy of your workbook first. Neither script changes the file that it reads.

## Limits

- The workbook has to be one that Excel or LibreOffice saved. Open and save it there first if another program made it.
- Formulas are copied as they stand. A formula that points to its own row still points to the old row.
- A cell that shares its formula with its neighbours is refused, not copied.

## Licence

MIT, copyright 2026 不負責任 Research (irresponsibleeconfin@gmail.com). The terms are in the LICENSE file at the top of this repository.
