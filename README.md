# fund-report-extractor

**Turns fund managers' quarterly PDF reports into a checked table of numbers, using Claude, and measures how much you can trust the result.**

Investors in private equity and venture capital funds receive a quarterly report from every fund they are in. Each fund manager (the "GP", general partner) uses their own layout, wording and sometimes language. Someone then copies the key figures by hand into a spreadsheet or portfolio system. That is slow, boring and error-prone.

This project automates that step and answers the question that matters before anyone relies on it: **how often is the AI actually right?**

## What it does, in five steps

1. **Creates realistic test reports.** 16 fictional reports for 8 fictional funds, in three different layouts: a clean English table, an English letter with the numbers written into sentences, and a German report with German number format (1.234,5). A few reports contain a deliberate mistake, as real reports sometimes do.
2. **Reads the reports.** Either with Claude, which receives each PDF and returns the figures in a fixed format with the page each figure came from, or with a simple rule-based script for comparison ("how we would have done it before AI").
3. **Checks the numbers.** Do they add up? For example, the multiple an investor has earned must equal what they got back plus what is left, divided by what they paid in. Anything that does not add up is flagged for a person to look at.
4. **Stores everything** in a small database and shows a portfolio overview: one line per fund with its latest figures and any open checks.
5. **Measures accuracy and compares methods.** Every extracted figure is compared with the answer key. When two methods are compared, a statistical test says whether the difference is real or could just be luck.

All data is synthetic. No real fund or investor data is used anywhere.

## Try it in two minutes (no API key needed)

```sh
git clone https://github.com/mrnh/fund-report-extractor
cd fund-report-extractor
pip install -e .
fundreport demo
```

The demo runs the whole pipeline with the rule-based reader. Shortened output:

```
rules: 48 of 128 figures right (38%)
  german     0 of 32
  narrative  0 of 48
  table      48 of 48

Warnings: the numbers contradict each other, a person should look (12)
  R02  tvpi_mismatch    TVPI should be (distributions + NAV) / paid-in = 1.56, report says 1.85
  R03  nothing_found    No figures found: wrong document, or the extraction failed
  ...
The test reports contain 4 planted mistakes; the warnings flagged 2 of them.
```

The rule-based reader is perfect on the one layout it was written for and useless on the other two. That is the typical weakness of classic automation, and the reason to try an AI model.

You can open the generated PDFs in [`samples/reports/`](samples/reports/) to see what the reports look like.

## Run it with Claude

You need an [Anthropic API key](https://console.anthropic.com/). Reading all 16 reports should cost around a dollar or less (a rough estimate; check your usage in the Anthropic Console).

```sh
export ANTHROPIC_API_KEY=...
fundreport generate
fundreport extract claude-v2        # read all reports with Claude
fundreport score claude-v2          # how many figures are right?
fundreport checks claude-v2         # which numbers don't add up?
fundreport portfolio claude-v2      # one line per fund
fundreport extract rules
fundreport compare rules claude-v2  # is Claude reliably better?
```

There are two prompt versions: `claude-v1` is a one-line instruction, `claude-v2` explains the rules (German number format, copy what is printed, never guess). `fundreport compare claude-v1 claude-v2` shows whether the extra instructions make a measurable difference.

## Errors at a glance

Every figure falls into exactly one row. "Printed" means the value appears in the report; "not printed" means the only right answer is "not found".

| Outcome | Claude, real reports | Rule-based, real reports | Claude, synthetic | Rule-based, synthetic |
|---|---|---|---|---|
| Printed, read correctly | **107 of 107** | 0 of 107 | **128 of 128** | 48 of 128 |
| Printed, but missed ("not found") | 0 | 107 | 0 | 80 |
| Printed, but wrong value | 0 | 0 | 0 | 0 |
| Not printed, correctly left empty | **29 of 29** | 29 of 29 | (none in this set) | (none in this set) |
| Not printed, but a value was invented | 0 | 0 | (none in this set) | (none in this set) |

In statistics terms, an invented value is a false positive (a "type I error") and a missed value is a false negative (a "type II error"); see [Type I and type II errors](https://en.wikipedia.org/wiki/Type_I_and_type_II_errors). A wrong value is both at once, since the right value is missed and a wrong one reported, so it gets its own row. The rule-based script's 29 "correctly left empty" mean little: it finds nothing in these reports at all.

**Zero errors does not mean an error rate of zero.** With 0 errors in 107 printed figures, a standard rule of thumb ([rule of three](https://en.wikipedia.org/wiki/Rule_of_three_(statistics))) puts the true error rate below about 3 in 107, roughly 2.8%, with 95% confidence. For invented values (0 in 29) the bound is about 10%. More test cases would narrow both.

`fundreport score <extractor>` prints this breakdown for any run.

## Results so far

First live run, 28 November 2026, `claude-opus-5-5` with prompt v2, on the 16 synthetic reports:

| Method | Figures right | English table | English letter | German |
|---|---|---|---|---|
| Rule-based script | 48 of 128 (38%) | 48 of 48 | 0 of 48 | 0 of 32 |
| Claude (prompt v2) | 128 of 128 (100%) | 48 of 48 | 48 of 48 | 32 of 32 |

```
Only rules right: 0   Only claude-v2 right: 80
Could this difference be luck? ... less than 0.1% (McNemar's exact test, p = 1.65e-24).
```

Claude also copied the four deliberately wrong numbers as printed instead of silently "fixing" them, so the checks can still flag them.

**What this does and does not show.** It shows that Claude handles different layouts, wording and number formats where a fixed script fails completely. It does not show that Claude is 100% accurate on real reports. These test reports are clean, computer-generated PDFs with one fund each and no distracting numbers. Real reports are much harder: scanned pages, several funds and share classes per document, prior-quarter columns next to current ones, footnotes and restatements. A realistic accuracy figure needs a harder test set, ideally real reports checked by hand. Until then, every extracted number should be reviewed by a person before it is used.

## Test on real, public reports

Synthetic reports are too easy, so there is a second test set made of real documents that pension funds and an investment foundation publish:

| Source | Language | What makes it hard |
|---|---|---|
| Washington State Investment Board | English | 7 pages, hundreds of funds, full dollar amounts, negative numbers in brackets, "Fund XII" next to "Fund XIII" |
| Oregon Public Employees Retirement Fund | English | Many similar fund names (Apollo VI, VII, VIII, IX), "n.m." instead of a number, blank cells |
| Suffolk County Council Pension Fund | English | Unusual column order, a negative NAV, printed multiples that do not match the printed amounts |
| Zürich Anlagestiftung (3 factsheets) | German | German number format, current quarter printed right next to the previous quarter |

There are 17 test cases (one fund each) with 136 figures. 107 of them are printed in the reports. For the other 29 (for example DPI, which most of these reports don't show), the only correct answer is "not found". Inventing or calculating a value counts as wrong.

The answer key is in [public/ANSWER_KEY.md](public/ANSWER_KEY.md). Every value was read from the report and then checked by a script against the PDF text. The PDFs themselves are not stored here. [public/fetch.sh](public/fetch.sh) downloads them from the publishers.

```sh
public/fetch.sh
fundreport --data public extract claude-v2
fundreport --data public score claude-v2
fundreport --data public checks claude-v2
```

I also looked for press articles that quote these figures, as an independent cross-check. I found none: newspapers rarely report figures for individual funds from these tables. The answer key therefore relies on the documents alone.

### Results on real reports

First run, 28 November 2026, `claude-opus-5-5` with prompt v2:

| Source | Figures right |
|---|---|
| Washington State (English) | 40 of 40 |
| Oregon (English) | 40 of 40 |
| Suffolk (English) | 32 of 32 |
| Zürich Anlagestiftung (German) | 24 of 24 |
| **Total** | **136 of 136** |

That includes all 29 figures the reports don't print: Claude left every one of them empty instead of guessing or calculating. It picked the right row among near-identical fund names, the current quarter rather than the previous one, and read "-" and "n.m." correctly.

**The checks needed tuning.** On the first real run they raised 31 flags, and most were false alarms:

- Missing figures (for example DPI) are normal, because many reports just don't show them.
- A fund that called slightly more than the commitment is common in practice (fees, re-invested distributions).
- "1.5x" in a report can mean anything from 1.45 to 1.55, so a recalculated 1.53 is rounding, not an error.

The checks now separate **warnings** (numbers that contradict each other) from **notes** (worth knowing, usually harmless). On the same data that leaves 4 warnings, and all 4 are real:

| Case | Warning |
|---|---|
| S1, S2 (Suffolk) | The printed TVPI does not match the printed amounts (2.60 vs 2.49, 1.57 vs 1.53). |
| S2 (Suffolk) | The NAV is negative (-0.031). |
| W4 (Washington State) | Unfunded is 34.0 while commitment minus paid-in is 14.0, probably because of distributions the fund may call again. |

On the synthetic set, the tuned checks still catch all 4 planted mistakes and raise no false alarms.

**How to read this.** Claude's 100% on 17 funds is a strong sign, not proof: the set is small, all PDFs are digital rather than scanned, and every case asks for one clearly named fund. The useful lesson is the second one. The AI part was right first time, while the rule-based checks needed domain knowledge to stop crying wolf. In a real setup, those checks decide what a person has to look at.

## How to read the results

**Accuracy** is simply the share of figures read correctly. There are 16 reports with 8 figures each, so 128 figures in total. A figure counts as correct only if it was found and matches the printed number (allowing for rounding).

**"Is the difference real?"** Suppose method A gets 120 of 128 right and method B gets 115. Is A better, or did it just get lucky on this particular set of reports? To answer this, the tool looks only at the figures where the two methods disagree, where exactly one of them is right:

- If both methods were equally good, those disagreements should split roughly evenly, like flipping a coin.
- If one method wins almost all of them, that is very unlikely to be chance.

The tool reports this as a probability. "Less than 0.1%" means a split this uneven would almost never happen between two equally good methods, so the difference is real. Above 5%, the test set is too small to tell, and more reports would be needed.

The statistical method is called [McNemar's test](https://en.wikipedia.org/wiki/McNemar%27s_test). It is computed by [rigor](https://github.com/mrnh/rigor), a separate open-source library I wrote so that AI agents use calculated statistics instead of numbers recalled from memory.

## The checks, in plain words

| Check | What it means |
|---|---|
| Unfunded = commitment minus paid-in | What the fund can still ask for must equal what was promised minus what was already paid. |
| TVPI = (distributions + NAV) / paid-in | TVPI says how much value the investor has per euro paid in: cash already received plus the current value of what is left. |
| DPI = distributions / paid-in | DPI says how much cash has actually come back per euro paid in. |
| Paid-in not above commitment | Normally a fund cannot call more than was promised. Recorded as a note, because fees and re-invested distributions make it common in practice. |
| Cumulative figures never fall | Paid-in and distributions are running totals, so they can only go up from one quarter to the next. |
| Missing figures | Recorded as a note, because many reports don't print every figure. If nothing at all was found, it is a warning. |

Multiples are compared with the precision they are printed with: a report that says "1.5x" is not contradicted by a calculated 1.53.

A failed check does not tell you who made the mistake, the extractor or the fund manager. It tells you where a person should look, and the stored page number tells them where.

## Glossary

| Term | Meaning |
|---|---|
| GP (general partner) | The firm that manages the fund and writes the report |
| LP (limited partner) | The investor who receives the report |
| Commitment | The total amount the investor promised to invest over the fund's life |
| Paid-in capital | The part of the commitment the fund has already called |
| Distributions | Cash the fund has paid back to the investor |
| NAV (net asset value) | The current value of the investor's remaining stake |
| TVPI, DPI | Multiples of paid-in capital (total value, and cash returned) |
| Net IRR | The yearly return after fees, in percent |

## How it is built

```
fundreport/
  generate.py         synthetic reports and answer key
  extractors/claude.py  Claude API: PDF in, fixed JSON out (structured outputs)
  extractors/rules.py   rule-based baseline
  validate.py         plausibility checks
  store.py            SQLite database and portfolio view
  evaluate.py         accuracy and the McNemar comparison (via rigor)
  cli.py              the fundreport command
tests/                runs without an API key (Claude is replaced by a fake client)
```

Design choices worth knowing:

- **Fixed output format.** Claude must answer in a predefined JSON structure, so results never need text parsing and every report yields the same eight fields.
- **"Found" instead of guessing.** For each figure Claude states whether it found it. Missing figures stay empty rather than being invented.
- **Copy, don't correct.** The prompt tells Claude to copy printed numbers even if they look wrong. Correcting is the job of the checks, where it is visible and traceable.
- **Page references** for every figure, so a reviewer can verify a number in seconds.
- **Model:** `claude-opus-5-5` with adaptive thinking; refused requests fall back to another model automatically.

## Limitations

- The synthetic test set is small (16 reports) and easy. A perfect score on it says little about real reports (see Results so far).
- The real-data test set is also small (17 funds from 6 documents) and contains only digital PDFs, no scanned pages.
- The 128 figures are not fully independent, since figures from the same report tend to be right or wrong together. The significance test treats them as independent, so its result is somewhat optimistic.
- The rule-based baseline is deliberately simple.

## Using this with real data

Real investor data is confidential. Before using a setup like this on real reports: check the data processing terms with the AI provider, keep a person in the loop for every flagged number, and log what was extracted from which document.

## Built with Claude Code

This project was built with [Claude Code](https://claude.com/claude-code). Commits made with Claude are marked as co-authored.

## License

[MIT](LICENSE)
