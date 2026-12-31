# Taiwan 2028 engine

A Monte Carlo model of Taiwan's January 2028 elections. It plays the presidential race and all 113 seats of the Legislative Yuan together, 1,200,000 times. It reports who wins the presidency, who controls the chamber, and how often each pair of outcomes comes up.

**There is no forecast here.** The poll files are empty, and the odds in the settings are placeholders. The polls in `test_inputs` are made up.

## Try it

1. Download this folder.
2. On Windows, open `engine` and double-click `Test the engine.bat`. It finds Python, installs numpy, pandas and openpyxl if they are missing, and runs for a minute or two. It needs about 3 GB of free memory.
3. A page of results appears, stamped "TEST RUN. NOT A FORECAST."

From a command line, inside `engine`:

```
python tw2028_engine.py --inputs test_inputs --results results_test
```

## Use it with real polls

Everything you may want to change is in `engine/inputs`, in five files that open in Excel:

| File | What it holds |
|---|---|
| `settings_2028.csv` | Every number the model uses, each with its uncertainty and one plain sentence |
| `presidential_polls_2028.csv` | One line per poll question. Starts empty |
| `list_polls_2028.csv` | One line per party-list poll. Starts empty |
| `ly_baseline_2028.csv` | The 2024 district results, from the open data of 中央選舉委員會 |
| `house_record_2028.csv` | Each polling house's lean and record since 2022, worked out from its published polls and the official results |

Fill in the odds, the forecast date and the polls. Then double-click `Run Taiwan 2028.bat`. If something is missing, it calculates nothing and says what it needs.

## What to know before you trust it

- **A joint KMT–TPP ticket has never been on a ballot.** Everything about that state is judgement.
- **Early polls say little.** Until six months before the vote, the page prints a version with no polls at all beside the headline.
- **No district is named.** Districts appear only as counts.
- Turnout, a withdrawal, a court ruling or a crisis in the Strait are not priced.

## What is not in this copy

The back-test data is not here: the official results since 2005 and a log of polls. Without it, `Check the engine.bat`, `validate_engine.py` and most of `scripts` will not run. They are here to show how each number was estimated and tested. `scripts/check_01_engine_arithmetic.py` works without the data. Two scripts, `score_01` and `step1`, also need an earlier model of the 2026 local elections.

## Versions

| Version | Date | What changed |
|---|---|---|
| 6.0.1 | 1 January 2027 | First copy here. 1,200,000 simulated elections instead of 200,000, and less memory |

## Licence

MIT, copyright 2026 不負責任 Research (irresponsibleeconfin@gmail.com). You may use, change and share the code. Keep the copyright line with every copy.
