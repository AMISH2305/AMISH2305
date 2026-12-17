# SPDX-License-Identifier: Apache-2.0
"""Compare table cells with the words in a digital PDF's text layer.

The caller supplies words from a single table region. Exact matches take
priority, then a second pass proposes corrections from unused source numbers.
The report keeps the original strings and page coordinates for human review.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from heapq import nsmallest
from typing import Iterable, Mapping, Sequence

NUMBER = re.compile(r"[-+]?\d[\d,]*\.?\d*")

Cell = tuple[str, int, int]  # text, column span, row span
Box = tuple[float, float, float, float]  # left, top, right, bottom
Located = tuple[int, int, str, Box]


@dataclass
class PdfNumber:
    """One occurrence of a source number, including its reading order."""

    raw: str
    order: int
    bbox: tuple = ()
    used: bool = False
    sup: bool = False  # Superscript footnotes may match but need not appear.


@dataclass
class Report:
    """Evidence for each decision. Row and column indices start at zero.

    A verified or corrected value can also appear in misplaced. Position
    warnings are independent of the text match and never move a value.
    """

    verified: int = 0
    corrected: list[tuple[int, int, str, str]] = field(default_factory=list)
    doubtful: list[tuple[int, int, str]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    located: list[Located] = field(default_factory=list)
    misplaced: list[tuple[int, int, str, str]] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        """Return counts suitable for a review screen or a JSON export."""
        return {
            "verified": self.verified,
            "corrected": len(self.corrected),
            "doubtful": len(self.doubtful),
            "missing": len(self.missing),
            "misplaced": len(self.misplaced),
        }


def norm(text: str) -> str:
    """Ignore thousands separators and leading plus signs during comparison."""
    return text.replace(",", "").lstrip("+")


def edit_distance(a: str, b: str) -> int:
    """Compute Levenshtein distance using two rows of the distance matrix."""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        current = [i]
        for j, right in enumerate(b, 1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (left != right),
                )
            )
        previous = current
    return previous[-1]


def pdf_numbers(words: Iterable[Mapping]) -> list[PdfNumber]:
    """Read pdfplumber-style words in page order, including superscript digits."""
    ordered = sorted(words, key=lambda word: (round(word["top"]), word["x0"]))
    found = []
    for word in ordered:
        text = unicodedata.normalize("NFKC", word["text"])
        for match in NUMBER.finditer(text):
            box = tuple(round(word[key], 1) for key in ("x0", "top", "x1", "bottom"))
            found.append(PdfNumber(match.group(), len(found), box, sup=bool(word.get("sup"))))
    return found


def _median(values):
    """Use the upper middle observation when the sample size is even."""
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def is_label(text: str) -> bool:
    """Exclude numbers embedded in labels such as 'Children under 5 years'."""
    letters = sum(ch.isalpha() for ch in text)
    return letters >= 4 and letters >= sum(ch.isdigit() for ch in text)


def _overlap(a: Box, b: Box) -> bool:
    return a[0] < b[2] and a[2] > b[0]


def _subtotal_groups(items, neighbours):
    """Allow two right-aligned groups when a column contains offset subtotals.

    Each group needs at least two supporting cells. If the apparent subtotal
    overlaps a neighbouring column, keep checking it as a possible misplacement.
    """
    if len(items) < 4:
        return None
    width = _median(box[2] - box[0] for _, _, box in items)
    groups = []
    for item in sorted(items, key=lambda entry: entry[2][2]):
        right = item[2][2]
        if groups and right - groups[-1][-1][2][2] <= 0.5 * width:
            groups[-1].append(item)
        else:
            groups.append([item])

    supported = [group for group in groups if len(group) >= 2]
    if len(supported) != 2:
        return None
    figures, subtotals = supported
    subtotal_edge = _median(box[2] for _, _, box in subtotals)
    figure_edge = _median(box[2] for _, _, box in figures)
    if subtotal_edge - figure_edge < 0.8 * width:
        return None
    if any(_overlap(box, other) for _, _, box in subtotals for other in neighbours):
        return None

    # A lone header can sit above either group.
    for group in groups:
        if len(group) == 1:
            item = group[0]
            if any(_overlap(item[2], other) for _, _, other in subtotals):
                subtotals.append(item)
            else:
                figures.append(item)
    return [figures, subtotals]


def check_positions(rows, located: Iterable[Located]) -> list[tuple[int, int, str, str]]:
    """Flag values that fall outside the usual alignment of a row or column."""
    # Combine all tokens in a cell so a spaced number gets one bounding box.
    boxes = {}
    tokens = defaultdict(list)
    for r, c, raw, box in located:
        if r < len(rows) and c < len(rows[r]) and is_label(rows[r][c][0]):
            continue
        previous = boxes.get((r, c))
        if previous is not None:
            box = (
                min(previous[0], box[0]),
                min(previous[1], box[1]),
                max(previous[2], box[2]),
                max(previous[3], box[3]),
            )
        boxes[r, c] = box
        tokens[r, c].append(raw)

    by_row = defaultdict(list)
    by_col = defaultdict(list)
    for (r, c), box in boxes.items():
        raw = " ".join(tokens[r, c])
        by_row[r].append((c, raw, box))
        by_col[c].append((r, raw, box))

    flagged = []
    for r, items in by_row.items():
        if len(items) < 2:
            continue
        middle = _median((box[1] + box[3]) / 2 for _, _, box in items)
        height = _median(box[3] - box[1] for _, _, box in items)
        for c, raw, box in items:
            if abs((box[1] + box[3]) / 2 - middle) > 0.7 * height:
                flagged.append((r, c, raw, "row"))

    # Column indices can shift between rows when cells span multiple columns.
    if any(span != 1 for row in rows for _, span, _ in row):
        return flagged
    for c, items in by_col.items():
        if len(items) < 3:
            continue
        neighbours = [
            box for col in (c - 1, c + 1) for _, _, box in by_col.get(col, ())
        ]
        for group in _subtotal_groups(items, neighbours) or [items]:
            left = _median(box[0] for _, _, box in group)
            right = _median(box[2] for _, _, box in group)
            slack = 0.5 * (right - left)
            for r, raw, box in group:
                if box[2] < left - slack or box[0] > right + slack:
                    flagged.append((r, c, raw, "column"))
    return flagged


def _correction(written: str, pdf: list[PdfNumber], expected: float, max_edits: int):
    """Pick a unique best unused source value by edit distance, then position."""
    digits = sum(ch.isdigit() for ch in written)

    def candidates():
        for number in pdf:
            if number.used:
                continue
            value = norm(number.raw)
            if abs(len(value) - len(written)) > max_edits:
                continue
            # A value with two or more digits missing may be a fragment.
            if sum(ch.isdigit() for ch in value) < digits - 1:
                continue
            distance = edit_distance(written, value)
            if distance <= max_edits:
                yield (distance, abs(number.order - expected)), number

    best = nsmallest(2, candidates(), key=lambda pair: pair[0])
    if not best or (len(best) == 2 and best[0][0] == best[1][0]):
        return None
    return best[0][1]


def verify(
    rows: Sequence[Sequence[Cell]], words: Iterable[Mapping], max_edits: int = 2
) -> tuple[list[list[Cell]], Report]:
    """Return a corrected table and its verification report.

    Cells are (text, colspan, rowspan) tuples. Each source word supplies text,
    x0, top, x1, bottom and optionally sup for superscript footnotes. Provide
    only words within the table to avoid matches elsewhere on the page.

    Each source occurrence can support one match. Set max_edits to zero to
    disable approximate corrections. Ambiguous matches remain doubtful.
    """
    if isinstance(max_edits, bool) or not isinstance(max_edits, int) or max_edits < 0:
        raise ValueError("max_edits must be a non-negative integer")

    pdf = pdf_numbers(words)
    spots = [
        (r, c, match)
        for r, row in enumerate(rows)
        for c, (text, _, _) in enumerate(row)
        for match in NUMBER.finditer(text)
    ]
    report = Report()
    fixed = [list(row) for row in rows]
    by_value = defaultdict(list)
    for number in pdf:
        by_value[norm(number.raw)].append(number)

    # Reserve exact matches before any correction can consume their evidence.
    unmatched = []
    for i, (r, c, match) in enumerate(spots):
        expected = i * (len(pdf) - 1) / max(1, len(spots) - 1) if pdf else 0
        value = norm(match.group())
        best = min(
            (n for n in by_value.get(value, ()) if not n.used),
            key=lambda n: abs(n.order - expected),
            default=None,
        )
        if best is None:
            unmatched.append((r, c, match, expected))
            continue
        best.used = True
        report.verified += 1
        report.located.append((r, c, best.raw, best.bbox))

    replacements = []
    for r, c, match, expected in unmatched:
        raw = match.group()
        best = _correction(norm(raw), pdf, expected, max_edits) if max_edits else None
        if best is None:
            report.doubtful.append((r, c, raw))
            continue
        best.used = True
        report.corrected.append((r, c, raw, best.raw))
        report.located.append((r, c, best.raw, best.bbox))
        replacements.append((r, c, match, best.raw))

    report.missing = [n.raw for n in pdf if not n.used and not n.sup]
    report.misplaced = check_positions(rows, report.located)

    # Apply edits right to left so earlier offsets in the same cell stay valid.
    for r, c, match, value in reversed(replacements):
        text, colspan, rowspan = fixed[r][c]
        fixed[r][c] = (text[: match.start()] + value + text[match.end() :], colspan, rowspan)
    return fixed, report
