---
name: "research-run"
description: "Use for \"/research-run\" or \"run this essay/report end to end\" - takes a research deliverable from one intake to a verified draft with source ledger, checks, parked decisions and retro."
---

# Research Run

Takes one research deliverable (macro essay, equity analysis, earnings-call summary, country assessment, literary analysis) from brief to a verified, delivery-ready result with minimal interruption. The owner answers one intake message at the start and reads one closing message with every parked decision at the end.

Adapted from an engineering "ticket to verified merge" pattern: the ticket is the brief, the checks are research standards, and the merge is the delivered file.

## Vocabulary

- **Owner**: the person whose piece it is. The owner answers the intake, approves the argument table and rules on everything that is parked.
- **Run**: one deliverable, with one work ID `<project-slug>-<YYYYMMDD>` (e.g. `pharma-e4-20261105`).
- **Check**: a pass/fail test written at intake, numbered C1, C2...
- **Ledger**: the table of every sourced fact, IDs L1, L2... One figure per row.
- **Derived figure**: a figure worked out from ledger rows, IDs K1, K2..., each with its formula.
- **Number check**: `scripts/check_run.py`. It compares the draft with the ledger and the ledger with the sources.
- **Claim check**: an independent reading of the sentences against their sources, to the brief in `references/claim-checker.md`.
- **Argument table**: one row for each Key Judgment and each section's main conclusion, saying what it claims, what it does not claim and what would prove it wrong. Approved by the owner.
- **Logic check** ([deep] only): an independent reading of the whole argument against that table, to the brief in `references/logic-checker.md`. What it finds are **objections**, and the owner rules on each one.
- **Blind rebuild** ([deep] only): conclusions drawn from the evidence by an agent that has not read the text, to the brief in `references/blind-rebuild.md`.
- **Parked item**: a decision reserved for the owner, numbered P1, P2...
- **Chain**: one independently researchable part of a large goal (one essay in a series, one country in a comparison).

## Hard limits (apply at every step)

1. Done means every check passes on the final deliverable, not that a draft exists.
2. No figure, quote or date without a ledger entry. If something cannot be sourced, mark it `[UNSOURCED]` and park it. Never invent or silently estimate.
3. No Wikipedia, wikis or aggregator sources at any stage, including as a lead.
4. Never truncate a [deep] deliverable, narrow its scope, or substitute a summary for full analysis. If a narrower scope looks better, park it as a question.
5. Never overwrite an existing file. New versions get `_v2`, `_v3`.
6. docx generator: Part A (toolbox) and Part C (oven) are never modified. Only Part B content and `pickWidths()` change.
7. Quotations from sources are short, attributed and rare. Paraphrase by default.
8. Patch, don't regenerate: a failed check reopens only the section it touches.
9. The checks report; they never change the draft, the argument table, the ledger or the data. A mismatch is settled by opening the source, not by making one side fit the other.

## Phase 1 - Intake (one message, then work)

Before any research:

1. **Pushback check.** If the framing would waste the deliverable (wrong scope, source material that should be attached, an unstated decision that changes the structure, a sequence that should be one pass), say so in at most three sentences with the concrete alternative, and wait. If the issue is marginal, proceed and flag it in one closing line.
2. **Send one intake message** containing:
   - Work ID, deliverable type, depth tag, language (English / 粵語白話文 / bilingual), output chain (markdown, charts, docx, Drive).
   - Checklist C1...Cn: one check per explicit requirement in the brief, plus the standing checks below. Each check must be testable by someone who did not write the draft.
   - Assumptions taken for anything unstated.
   - Grants: what Claude decides alone versus what gets parked (defaults below).
   - Verification mode: Full or Spot (default Full for subscriber-facing work).
   - Session plan: whether the run needs splitting across conversations, and where.
   - Questions, only where the answer changes the structure. Maximum three. If the owner is not present, take the stated assumptions and proceed.
3. **Record state.** Claude Code: write `RUN_STATE.md` in the project folder (work ID, checklist with status, current phase, file list). claude.ai: keep the checklist at the top of the conversation and restate it when the phase changes.

**Lite mode** for [normal]-depth pieces: standing checks S1-S4, S10 and S11 only (the number check covers most of them), Spot verification, no logic check, no session split, no run log.

### Standing checks (added to every run)

- **S1 Sourcing**: every figure, date and quote maps to a ledger ID; zero Tier 3 sources.
- **S2 Freshness**: each data series uses the latest release available on the run date, with the release date recorded, and its latest revision unless the text says that it quotes a first print. For a weekly or monthly publication, the newest edition is used, and every figure taken from it moves together. Every gap is searched for again on the last day.
- **S3 Arithmetic**: every derived number (growth rates, ratios, shares, sums, currency conversions) is recomputed in code, not mentally. The parts of a ratio carry the same date, or the reason why not.
- **S4 Consistency**: the same figure carries the same value, unit, period and basis everywhere (text, tables, charts, summary).
- **S5 Counter-case**: the strongest opposing argument is stated fairly and answered.
- **S6 Charts**: every chart follows the chart spec below and its numbers match the ledger.
- **S7 Completeness**: every section of the agreed outline is delivered in full.
- **S8 Titles** (macro essays): four title options, each with a subtitle, offered after research and write-up.
- **S9 Style** (Cantonese output): follows the owner's style instruction set (lexicon, puns, code-switching). If the set is not attached, ask for it at intake.
- **S10 Records and peaks**: every record, peak, high, low or first names in the ledger where its series starts and how often it is read, and the wording claims no more than that. Peaks that are compared are read at the same interval.
- **S11 Like with like**: two figures that are compared cover the same period and the same scope. The wording keeps every limit of the source (domestic, excluding, expected). Neither figure already includes the other.
- **S12 Argument** ([deep] only): every passage keeps to its row in the approved argument table, and every objection of the logic check has a ruling.

### Default grants

Claude decides: research path, section order within the agreed outline, chart selection, source choice within Tiers 1-2, wording.

Parked for the owner:
- The thesis or headline conclusion when evidence is genuinely split.
- Title choice.
- Any scope change.
- Conflicts between Tier 1 sources that cannot be reconciled.
- Load-bearing claims resting only on Tier 2 sources.
- Forecasts and probability calls.
- Anything legally or politically sensitive about named individuals.

## Phase 2 - Split (large goals only)

If the goal has several independently researchable parts (a series, a multi-country or multi-company comparison):

- Write one brief per chain: scope, inherited and chain-specific checks, inputs, output file name.
- **Claude Code**: run chains in parallel, one subagent per chain. The coordinator never drafts; it assigns chains, batches parked items, and assembles.
- **claude.ai**: run chains sequentially, one conversation per chain (or per two short chains), carrying the brief and ledger forward as files.
- Ask for every grant once, at intake, never per chain.

## Phase 3 - Research loop

Source tiers:

- **Tier 1 (primary)**: statistical agencies, central banks, finance ministries, IMF / World Bank / BIS / OECD datasets, company filings, earnings-call transcripts, regulator and court documents, legislation.
- **Tier 2 (secondary)**: reputable financial press, named-author sell-side or think-tank research, academic papers.
- **Tier 3 (banned)**: Wikipedia and other wikis, content farms, unattributed aggregators, AI-generated summaries, social media posts without primary backing.

Use connected data sources first where available (a transcripts/filings connector for company work, Google Drive for the owner's prior research), then the web. Take prices and release-day figures from TradingView if needed, but the history of any revised series from FRED or the agency: in a test on 31 December 2026, TradingView's US GDP growth differed from FRED in 19 of 23 quarters.

Ledger format (`ledger.md`):

| ID | Claim / figure | Value | Unit | Period | Series ID | Basis | Vintage | Coverage | Source | Tier | Published | URL | Used in |
|----|----------------|-------|------|--------|-----------|-------|---------|----------|--------|------|-----------|-----|---------|

Every fact enters the ledger when it is found, not at the end.

**Read `references/checker-guide.md` before opening a ledger.** It explains the columns, with examples. In short:

- One figure per row. A row with five figures lets a wrong one match its neighbour.
- **Series ID** says where a script can fetch the figure again (`FRED:CPIAUCNS pc1`). **Basis** says what kind of number it is (on a year earlier, annualised, month-end). **Vintage** says latest or first print. **Coverage** is for records and peaks only (`high since 2002-08 (weekly)`).
- Save each raw result in `pulls/` as it came from the connector, and downloaded data files in `data/`. Do not retype them: a check against a retyped copy proves nothing.
- Where a project keeps its numbers in a data sheet with its own checker (the country outlooks do), those replace `ledger.md` and the number check. The claim check still applies.

Loop: search, record, note gaps, then shape the next search by what was found. Stop when every outline section has the evidence it needs. Record remaining gaps as parked items, never as guesses, in the words "could not be confirmed" or "not found": the number check looks for them and lists them for the last day.

## Phase 4 - Draft

- Markdown first, following the agreed outline.
- Tag each figure with its row, straight after the figure: `CPI rose 3.1{L14}% on a year earlier`. A tag at the end of a sentence covers too much: with one tag per sentence the number check caught 877 of 1,000 planted errors, with one per figure all of them. Tags are stripped only at final export, with `--clean`. When an older draft is corrected, only the rewritten passages take the newer tags.
- Compute derived numbers in code and keep the working: a K row with its formula for each one, in `ledger.md` or `calc.md`, tagged `{K3}` in the text.
- Build charts from ledger values only, to the chart spec.

## Phase 5 - Pre-delivery review (fitted to the draft)

Every run, on the last day:

- **Try the gaps again.** Search once more for everything marked as not confirmed or not found, up to the date of the piece. A rule change once stayed in "could not be confirmed" four days after the exchange had published it.
- **Finish the lists.** For each list of measures or events, look for later steps up to that date.
- **Move editions together.** When one figure moves to a newer edition, move every figure from that publication, in the text, the tables and the charts.

Then only what the draft needs:

- Numbers-heavy: run the number check first and correct what it finds.
- Argument-heavy: counter-case and logic gaps. Does each conclusion follow from the cited evidence? For a [deep] piece, draft the argument table now (6c) and send it to the owner.
- Time-sensitive topic: re-check the freshness of anything released in the last 30 days, and look for a newer edition of every weekly or monthly publication.
- Long piece: duplication and drift between sections.

Fix findings by patching the affected section only.

## Phase 6 - Verify (independent where possible)

Verification has two parts, and a third for [deep] pieces. Code tests the numbers. An independent reader tests the sentences, because code cannot tell that a record is false. Another one tests the argument, because true sentences can still add up to a wrong conclusion.

**6a. Number check.** Run `python <this skill's folder>/scripts/check_run.py <run folder> --plant 120`. It writes `check_report.md` and `claims_to_check.md`. Correct every fail at its source and run it again until none is left. Record how many ledger figures went back to a source and how many planted errors it caught. "Not tested" is not a pass. A piece without figures, such as most literary analysis, skips this part.

**6b. Claim check.** Hand the draft, the ledger, `pulls/`, `data/` and the two files from 6a to an independent checker with `references/claim-checker.md` as its brief. It returns `claim_check_<work-id>.md`.

**6c. Logic check** ([deep] pieces only). A conclusion has no right answer to compare it with. Four parts make the result trustworthy.

1. *Argument table.* Write `argument_table.md` from the finished draft before the check, in the form that `references/logic-checker.md` gives. Where the text says two things, two rows disagree or no test is named, choose one and tell the owner outside the table. **The owner approves it before the check starts.** This is the one stop between intake and close, so send the table as soon as the draft is ready and run 6a and 6b meanwhile.
2. *Check.* Hand the clean draft (`--clean`), the approved table and `references/logic-checker.md` to a separate agent. It returns `logic_check_<work-id>.md` and `logic_worklist.md`. Search the draft for every quote; an objection whose quote is not there is dropped.
3. *Blind rebuild.* Give another agent `references/blind-rebuild.md`, a `question.md` and an `evidence.md`. The questions are the ones that the rows answer, in neutral words: "What separates the banks that raised from the others?", not "Why does X separate them?". The evidence is the ledger and `calc.md` without the column Used in, and the draft's tables without verdicts. No title, heading, Key Judgment, conclusion or confidence tag. Compare its answers with the rows: same, more cautious, bolder, different or not reached. A difference is not an objection; it shows the owner where the evidence can be read another way.
4. *Ruling.* The owner gets the objections, strongest first, each with its quotes and a suggestion, the number dropped, and the rows that the rebuild reached differently. Expect 60 to 70 for a long essay, so they go in a document or page of their own and not in the closing message. The owner accepts or rejects each one. The run log keeps the rulings.

**6d. Settle.** The writer corrects what the reports show and what the owner accepted, section by section, and holds the new wording to the same tests (one date, one scope). Then 6a runs again on the whole draft, 6b on the changed sentences, and 6c, part 2, on the changed passages with the rows they touch. Conflicts between primary sources and headline claims that the evidence does not decide are parked for the owner.

Prove each check with evidence in a checks table:

| Check | Result (pass / fail / parked) | Evidence |
|-------|-------------------------------|----------|

Figure verification modes, for the ledger entries that the number check could not compare with their source:

- **Full**: re-open the source for every ledger entry used and confirm value, unit, period and basis.
- **Spot**: every figure in the summary, headline claims and charts, plus a random sample of at least one in five of the rest (part E of `claims_to_check.md` marks them). Any failure in the sample escalates to Full.

Independence. The claim check, the logic check and the blind rebuild each work alone. None sees the drafting conversation, past chats or another one's result.

An agent that is started from a claude.ai conversation can be given the owner's latest messages as background, without anyone sending them. Ask each one, when it has finished, what it was given besides its files, and put the answer in the run log. Before the blind rebuild, put that question to an agent that does nothing else. If the background holds the title or a conclusion, run the rebuild in a fresh conversation.

- **Claude Code**, or a claude.ai conversation that can start agents: a separate subagent for each, which receives only the files named in its step; the claim check also gets the checklist.
- **claude.ai** without agents: a fresh conversation for each, with the same files attached.

A failed check sends only the affected section back to Phase 4, then only that check is re-verified.

## Phase 7 - Close

One closing message:

1. Deliverable(s) and file names.
2. Checks summary (n pass, n parked), with the ledger figures compared with a source (n of n) and the planted errors caught (n of n). For a [deep] piece, also the objections by strength and the number dropped. Any fail is a blocker, not a close.
3. Parked items P1...Pn, each with options and a recommendation. With them the objections of the logic check, for a ruling on each.
4. Shelf life: data points likely to be superseded soon, with their next release dates.
5. One closing line on any marginal inefficiency in the brief.
6. For macro essays, the S8 title options if not yet offered.

Then write `runlog_<work-id>.md`: brief summary, check results, ledger statistics (count of sources by tier), what failed verification on the first pass and why, parked items, friction notes (tool failures, dead links, paywalls, stale datasets). Retro reads these logs.

For a [deep] piece the run log also lists every objection, one per row, and below it the number dropped, by kind:

| No. | Kind | Strength | Row | Objection in one line | Ruling | The owner's reason |
|-----|------|----------|-----|-----------------------|--------|-----------------|

Kind is one of: contradiction, promise, term, too strong, missing step. Ruling is one of: accepted, rejected, open. The line below the table reads `Dropped: contradiction 5, promise 2, term 2, too strong 10, missing step 6.`, so that the retro can count it.

## Production chain (after the owner clears parked items)

Final markdown, then charts (PNG), then docx via the JS generator (Part B and `pickWidths()` only), then save to the project folder. In claude.ai, deliver the files for download instead.

## Retro (`/research-run retro`)

Triggered separately. Reads the last N run logs (default 5) and reports:

- Recurring verification failures (the same kind of error twice or more).
- Recurring parked items that could become default grants or standing checks.
- Sources that repeatedly failed (dead links, paywalls, stale data).
- Phases that repeatedly caused rework.
- **Track record of the logic check**: from every run log that lists objections, not only the last five, because the numbers are small. Count in code, by kind: objections, accepted, rejected, open, dropped. A kind that the owner has rejected more often than accepted, after ten rulings or more, gets a proposed change to its test in `references/logic-checker.md`.

Output: a short report with concrete proposed edits to this SKILL.md or the briefs, quoted as before and after. Never apply edits without the owner's approval.

## Session plan

For [deep] work in claude.ai, split by default:

1. Conversation 1: intake, research, ledger.
2. Conversation 2: draft and charts.
3. Conversation 3: verify and close (the fresh context doubles as the independent claim check). Run the number check at the end of conversation 2, so that this one starts from a draft whose figures already match. The logic check and the blind rebuild need an agent each, or a fresh conversation each.
4. Conversation 4, if needed: production chain to docx.

Carry state between conversations as files: checklist, `ledger.md`, `pulls/`, `data/`, latest draft, argument table, check reports, run log. In Claude Code, keep the same files in the project folder; a new session resumes by reading `RUN_STATE.md` first.

## Chart spec (dark theme, matplotlib)

- PNG at 180 dpi, figsize (15, 7), `tight_layout()`, `savefig(bbox_inches="tight")`.
- Backgrounds: figure #0f1117, axes #161b22, spines #30363d.
- Grid: y #2d333b lw 0.8; x #2d333b lw 0.5 dotted.
- Rate series: blue #3b82f6, step-post, lw 2.5, fill alpha 0.08.
- Secondary / inflation series: amber #f59e0b, lw 2.5, marker "o", ms 4.
- Target / reference lines: green #22c55e, dashed, lw 0.9-1.1, alpha 0.6.
- Event lines: cut #93c5fd, hike #fca5a5, lw 0.8 dashed, alpha 0.55, staggered bbox labels (facecolor #161b22, edgecolor = line colour, lw 0.7, alpha 0.9, fontsize 7.2).
- Hold periods: #6b7280 axvspan alpha 0.04, centred italic label #9ca3af fontsize 8.
- Text: ticks and labels #c9d1d9 (9-9.5; y-label 11); title #e6edf3, 14, bold, pad 14; footnote #8b949e, 7.8, centred at axes (0.5, -0.17).
- Legend: facecolor #0f1117, edgecolor #30363d, labelcolor #c9d1d9, fontsize 9.2, upper-right or lower-left per data.
- CJK text: Noto Sans CJK.
- The footnote always names the source and its release date.