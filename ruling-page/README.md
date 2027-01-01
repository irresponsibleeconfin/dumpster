# Ruling page

Makes a page on which every objection to a text can be accepted or rejected with a tap, on a phone or a computer. It was written for the logic check of an essay, which returns 60 to 70 objections at a time.

## What it does

1. You list the objections in a text file. Each one has a title, its kind, its strength (A, B or C), the quotes, the reason and a suggestion. `example.json` shows the form.
2. The script puts the list into the empty page, `page.html`, and writes a finished page.
3. On the page, each tap is saved at once. The ticks at the top show how many are done. "Next open" jumps to the next one without a ruling, and "Copy" puts all rulings into the clipboard as text.

## Use it

Keep the script and `page.html` in one folder, then type:

```
python build_ruling_page.py example.json index.html
```

Open `index.html` in a browser. The script needs Python 3.8 or later and no other package.

## Where the rulings are kept

Published as a Claude artifact with a database (`{"db": {}}`), the page saves them online, so they are there on every device and Claude can read them back. Opened as a plain file, it keeps them in that browser only. Use "Copy" to take them out.

## Limits

- The list has to run from A to C. The script stops if it does not.
- Nothing checks whether a quote stands in the text. Do that before you build the page.

## Licence

MIT, copyright 2026 不負責任 Research (irresponsibleeconfin@gmail.com). The terms are in the LICENSE file at the top of this repository.
