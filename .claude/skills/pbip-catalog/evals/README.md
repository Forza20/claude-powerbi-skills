# Evals for pbip-catalog

Four cases that check whether Claude reaches the right catalog, with the skill and without it. All data is made up.
The unit tests in `tests/` check the scripts; these check the finished files after a real Claude run.

| Case | What it tests |
|---|---|
| `first-run-csv` | New catalog from CSV sources with renamed columns, a calculated column and one personal data field |
| `sql-layers` | Every column followed from gold through silver to its bronze column |
| `rerun-keeps-edits` | The model changed and the user edited the workbook: edits kept, new fields added, removed text not lost |
| `large-model` | 25 tables, 148 columns, 40 measures, SQL in three layers and a short prompt that names no sheets or headers |

```
python run_evals.py                                     # all cases, both arms, one run each
python run_evals.py --case sql-layers --arm with        # one case, skill only
python run_evals.py --grade <folder>                    # grade finished runs again, no model calls
```

Needs Claude Code (signed in) and `openpyxl`. Each run is a real model call. `expected.json` is the answer key.
For `large-model` both the files and the key are written by `large-model/make_case.py`, and the grader accepts any layout.

## Baseline of the three small cases, 2027-01-01

Claude Sonnet 5.5, one run per arm, before the fix in PR #19.

| Case | With skill | Without skill |
|---|---|---|
| `first-run-csv` | 15/15, 68 s, $0.14 | 15/15, 47 s, $0.07 |
| `sql-layers` | 14/14, 79 s, $0.12 | 14/14, 53 s, $0.06 |
| `rerun-keeps-edits` | 13/13, 61 s, $0.13 | 12/13, 53 s, $0.12 |

- The only difference in score: without the skill, the user's text on a removed measure was deleted from the workbook.
- One run per arm is too little to call that difference reliable. Use `--runs 3` or more before drawing conclusions.
- The prompts state the wanted files and columns, and the models are small (7 to 13 columns). That favours the arm without
  the skill. No case measures dashboard slots, DBML or write-back.
- With the skill, Claude corrected the wrong upstream text of a calculated column by hand, so the score hid a script
  error. It was fixed in PR #19, and a new run of `first-run-csv` with the skill scored 15/15 without the manual correction.

## Large model, 2027-01-01

Claude Sonnet 5.5, three runs per arm, 410 checks per run. The case and the key were fixed before the first run.

| Arm | Checks passed | Mean time | Mean cost |
|---|---|---|---|
| With skill, before the fix in PR #21 | 282, 282, 282 | 72 s | $0.14 |
| Without skill | 409, 410, 409 | 103 s | $0.27 |
| With skill, after the fix in PR #21 | 410, 410, 410 | 64 s | $0.16 |

- Before the fix the skill made the result worse. The parser lost the source of every column when the server name was in a
  Power Query parameter, and Claude reported the lineage as filled for 170 of 173 fields without noticing the wrong text.
- The one check missed without the skill is a row for the measure table itself.
- The parser error was found while building this case, so the last row shows that the fix works. It is not independent
  evidence that the skill is more accurate. The gain measured here is time and cost, not correctness.

The skill now reports columns without a real source (`upstream.untraced`). With that check and the faulty parser from
before PR #21 put back, Claude found the 128 wrong sources, repaired them and scored 410/410 in four of four runs.
