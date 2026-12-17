"""A local, JSON-in verifier for one cropped table at a time."""

import argparse
import json
import math
import sys
from pathlib import Path

from .core import verify

COORDS = ("x0", "top", "x1", "bottom")


def parse_table(payload):
    """Validate the interchange format and expand each cell to (text, 1, 1)."""
    if not isinstance(payload, dict):
        raise ValueError("expected a JSON object containing rows and words")
    rows, words = payload.get("rows"), payload.get("words")
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a nonempty list of rows")
    cells = []
    for index, row in enumerate(rows):
        if not isinstance(row, list) or not row or not all(isinstance(v, str) for v in row):
            raise ValueError(f"rows[{index}] must be a nonempty list of strings")
        if len(row) != len(rows[0]):
            raise ValueError("rows must have the same number of cells")
        cells.append([(v, 1, 1) for v in row])
    if not isinstance(words, list) or not words:
        raise ValueError("words must be a nonempty list of PDF words with coordinates")
    for index, word in enumerate(words):
        label = f"words[{index}]"
        if not isinstance(word, dict) or not isinstance(word.get("text"), str):
            raise ValueError(f"{label} needs a text string")
        for key in COORDS:
            v = word.get(key)
            if type(v) not in (float, int) or not math.isfinite(v):
                raise ValueError(f"{label}.{key} must be a finite number")
        if word["x0"] >= word["x1"] or word["top"] >= word["bottom"]:
            raise ValueError(f"{label} must have positive width and height")
        if "sup" in word and not isinstance(word["sup"], bool):
            raise ValueError(f"{label}.sup must be a boolean")
    return cells, words


def evaluate(payload, max_edits=0):
    """Return a JSON-friendly report. Coordinates in the output use zero-based indices."""
    cells, words = parse_table(payload)
    fixed, report = verify(cells, words, max_edits=max_edits)
    return {
        "summary": report.summary(),
        "rows": [[cell[0] for cell in row] for row in fixed],
        "corrected": [
            dict(row=r, column=c, original=old, suggested=new)
            for r, c, old, new in report.corrected
        ],
        "doubtful": [dict(row=r, column=c, value=v) for r, c, v in report.doubtful],
        "missing": report.missing,
        "misplaced": [
            dict(row=r, column=c, value=v, axis=axis)
            for r, c, v, axis in report.misplaced
        ],
    }


def format_result(result):
    """Render a compact terminal view with one-based row and column numbers."""
    s = result["summary"]
    lines = [
        f"Exact matches {s['verified']}  |  Placement flags {s['misplaced']}  |  "
        f"Suggested changes {s['corrected']}  |  Unmatched {s['doubtful']}  |  Missing {s['missing']}"
    ]
    for key in ("misplaced", "corrected", "doubtful"):
        for item in result[key]:
            label = f"Row {item['row'] + 1}, column {item['column'] + 1}"
            if key == "misplaced":
                detail = f"{item['value']} may be in the wrong {item['axis']}"
            elif key == "corrected":
                detail = f"check suggested change from {item['original']} to {item['suggested']}"
            else:
                detail = f"{item['value']} has no confident match"
            lines.append(f"{label}  |  {detail}")
    for value in result["missing"]:
        lines.append(f"Absent from the extracted table  |  {value}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="JSON containing extracted rows and PDF words")
    parser.add_argument("--json", action="store_true", help="emit JSON with zero-based indices")
    parser.add_argument("--max-edits", type=int, default=0, help="edit distance for suggestions (default 0)")
    parser.add_argument("--strict", action="store_true", help="exit 1 if any item needs review")
    args = parser.parse_args(argv)
    if args.max_edits < 0:
        parser.error("--max-edits must be nonnegative")
    try:
        data = json.loads(args.file.read_text(encoding="utf-8"))
        result = evaluate(data, args.max_edits)
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else format_result(result))
    review = any(result["summary"][k] for k in ("corrected", "missing", "doubtful", "misplaced"))
    return int(args.strict and review)
