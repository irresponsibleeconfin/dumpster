# Number check

Checks the figures of a research draft before it is published. The script compares every figure in the draft with its row in the source ledger, and the ledger with the source (FRED, BLS or a saved data file). It works out every growth rate and ratio again. It never changes the draft, the ledger or the data.

It cannot tell whether a sentence is true. For that it writes a list of the statements that a second reader should test: records and peaks, comparisons, gaps and sweeping words.

## Try it

1. Download this folder.
2. On Windows, drag the folder `Example run` onto `check_run.bat`. The report opens in Notepad.
3. The example holds three mistakes, put in on purpose. The report names all three.

From a command line:

```
python check_run.py "Example run"
```

It needs Python 3.8 or later and no other package.

## Use it on your own text

A run folder holds two files:

- `ledger.md`: one row for each figure, with an ID, the value, the unit, the period and the source.
- A draft in which each figure carries its row: `CPI inflation was 3.7{L1}% in November.`

[The guide](checker-guide.md) explains the ledger, the tags and the report.

## After a change

```
python tests/test_check_run.py
```

It has to end with "0 wrong".

## Versions

| Version | Date | What changed |
|---|---|---|
| 2.1 | 31 December 2026 | Reads an older text with newer passages. Reads ledger rows below a blank line, which earlier versions skipped |
| 2 | 31 December 2026 | Three new rules: search gaps again, move all figures of a publication to the same edition, compare like with like |
| 1 | 31 December 2026 | First version |

## Licence

MIT, copyright 2026 不負責任 Research (irresponsibleeconfin@gmail.com). You may use, change and share the code. Keep the copyright line with every copy.
