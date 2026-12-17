# Doc AI · Number verification

**Python 3.10+ · Standard library · Apache 2.0**

A table can contain every number from a PDF and still put last year’s costs under this year’s heading. This package checks both the extracted values and their positions on the source page.

![Synthetic statement with the costs for 2024 and 2025 reversed. All six numbers match and two cells are flagged.](examples/column-check.svg)

This is the number verifier from my [Doc AI project](https://github.com/AMISH2305/AMISH2305/tree/main/doc-ai). It takes an extracted table and a list of words with bounding boxes from the same region of a digital PDF. Run it locally without a model, account or API key. The full extraction application remains private.

## Try a swapped column

From the root of this repository, run the two examples with Python 3.10 or newer. No installation is required.

```sh
python3 -m docai_verify examples/control.json
python3 -m docai_verify examples/swapped.json
```

The control has six exact matches and zero placement flags. In the second example, two costs have traded places. The command prints the following result.

```text
Exact matches 6  |  Placement flags 2  |  Suggested changes 0  |  Unmatched 0  |  Missing 0
Row 2, column 2  |  57,000 may be in the wrong column
Row 2, column 3  |  42,000 may be in the wrong column
```

The verifier leaves both values in place for review. A source layout can be irregular, so an alignment warning alone is insufficient evidence to move a number.

## How it works

1. **Reserve exact matches.** The verifier normalizes thousands separators and leading plus signs. It matches each occurrence once, preferring the closest reading position when amounts repeat.
2. **Report uncertain values.** Unmatched values in the extraction are doubtful. Unused numbers in the source are missing from the output. Optional edit-distance matching can propose a correction when there is a unique best candidate.
3. **Check placement.** The verifier groups source boxes by the extracted row and column. It compares vertical centres within a row and horizontal bounds within a column. Median positions limit the influence of outliers.

The [matching and placement logic](docai_verify/core.py) and [synthetic tests](tests/test_core.py) cover repeated amounts, ambiguous matches, superscripts, missing values and indented subtotals.

## Input format

Use one table region per file. The [sample JSON](examples/swapped.json) contains two fields.

| Field | Contents |
| --- | --- |
| `rows` | A rectangular list of rows. Each cell is a string. Use `""` for a blank. |
| `words` | PDF words with `text`, `x0`, `top`, `x1` and `bottom`. Use the same top-left origin and units throughout. Optional `sup: true` marks superscript footnotes. |

For a digital PDF, you can pass word records from a cropped region returned by a library such as pdfplumber. Supplying the whole page can introduce unrelated numbers. The package handles verification only. It requires extracted data and does not read PDF files or perform OCR.

## Command-line options

```sh
python3 -m docai_verify examples/swapped.json --json
python3 -m docai_verify examples/typo.json --max-edits 1
python3 -m docai_verify examples/control.json --strict
```

- **`--json`** returns the grid, counts and per-cell findings. JSON and Python use zero-based indices. The terminal display counts from one.
- **`--max-edits`** defaults to zero in the CLI. In the typo example, a limit of one proposes changing `42,009` to `42,000`. The JSON result includes the revised grid and the original value. The input file stays untouched.
- **`--strict`** returns exit code 1 when review is needed, including suggested corrections. A successful clean check returns 0. Invalid inputs return 2.

## Use from Python

Install the package from this checkout with `python3 -m pip install .` to use it outside the repository. This also provides the `docai-verify` command.

```python
import json
from pathlib import Path
from docai_verify import verify

example = json.loads(Path("examples/swapped.json").read_text())
rows = [[(text, 1, 1) for text in row] for row in example["rows"]]
checked_rows, report = verify(rows, example["words"], max_edits=0)

assert report.verified == 6
assert len(report.misplaced) == 2
print(report.summary())
```

The Python API takes cells as `(text, column_span, row_span)`. Pass `max_edits=0` for exact matching. The original `verify` function defaults to two edits. Review proposed replacements before using them. A digit or sign change can materially affect an amount.

## Limits

- The number format assumes comma thousands separators and a decimal point. Preserve minus signs explicitly. Parenthesized negatives and decimal commas need preprocessing.
- Column checks require at least three located cells in a column. The verifier skips column comparisons if any cell spans multiple columns. Rows need at least two located cells for the row check.
- Placement is a heuristic. A consistently shifted column, repeated values or an unusual layout can lead to missed errors or false positives. The verifier cannot establish that the source itself is accurate.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

All sample data is synthetic. The code in this repository is released under the [Apache License 2.0](LICENSE).
