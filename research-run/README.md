# research-run

A skill for Claude. It takes a research piece (an essay, a company or country report, an earnings-call summary) from one brief to a draft that has been checked, and says what is still open.

## What is in it

| File | What it is |
|---|---|
| `SKILL.md` | The procedure, from the brief to the closing message |
| `references/checker-guide.md` | How to feed and read the number check, and how well each check did in tests |
| `references/claim-checker.md` | The brief for the agent that tests the sentences |
| `references/logic-checker.md` | The brief for the agent that tests the argument |
| `references/blind-rebuild.md` | The brief for the agent that draws its own conclusions |
| `scripts/check_run.py` | The number check. `check_run.bat` starts it on Windows |

## The checks

1. **Number check.** A script compares every figure with its row in the source ledger, and the ledger with the source.
2. **Claim check.** An agent opens the sources and asks whether each sentence is true as written.
3. **Logic check**, for long pieces. An agent reads the whole argument and returns objections. Each one comes with its quotes and a case in which the evidence is true and the conclusion still false. The owner of the piece accepts or rejects each one.
4. **Blind rebuild**, for long pieces. Another agent gets the question and the evidence, but no title and no conclusion, and draws its own. The differences show where the evidence can be read another way.

In a test on a finished essay the logic check found 15 of 20 planted faults. It is good at what stands in the text and weak at steps that are missing. Section 8 of the guide has the details.

## Install it

- **Claude Code:** copy this folder to `.claude/skills/research-run` in your home folder.
- **claude.ai:** zip this folder and upload it as a skill.

Then type `/research-run` and your brief. The logic check and the blind rebuild run only when the brief carries the tag `[deep]`.

## Related folders

- [`number-check`](../number-check): the script by itself, with its tests and an example.
- [`ruling-page`](../ruling-page): a page on which the objections are accepted or rejected with a tap.

## Licence

MIT, copyright 2026 不負責任 Research (irresponsibleeconfin@gmail.com). The terms are in the LICENSE file at the top of this repository.
