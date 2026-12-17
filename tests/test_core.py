"""Exercise the public table verifier with synthetic cells and PDF word boxes."""

import unittest

from docai_verify.core import verify


def grid(*rows):
    """Give each cell a column span and row span of one."""
    return [[(value, 1, 1) for value in row] for row in rows]


def word(text, x=0, y=0, *, sup=False):
    return {"text": text, "x0": x, "top": y, "x1": x + 30, "bottom": y + 10, "sup": sup}


class NumberMatchingTests(unittest.TestCase):
    def test_normalized_match_preserves_extracted_format(self):
        rows = grid(["+1,200", "-5.5"])
        fixed, report = verify(rows, [word("1200"), word("-5.5", 100)])
        self.assertEqual(fixed, rows)
        self.assertEqual(report.verified, 2)
        self.assertEqual(report.corrected, [])

    def test_repeated_amounts_use_distinct_boxes_in_reading_order(self):
        words = [word("50", 100), word("50", 0)]
        _, report = verify(grid(["50", "50", "50"]), words)
        self.assertEqual(report.verified, 2)
        self.assertEqual([box[0] for _, _, _, box in report.located], [0, 100])
        self.assertEqual(report.doubtful, [(0, 2, "50")])
        self.assertEqual(report.missing, [])

    def test_extra_copy_in_source_is_missing(self):
        _, report = verify(grid(["50"]), [word("50"), word("50", 100)])
        self.assertEqual(report.verified, 1)
        self.assertEqual(report.missing, ["50"])

    def test_exact_match_takes_priority_over_earlier_near_match(self):
        fixed, report = verify(grid(["129", "128"]), [word("128")])
        self.assertEqual(fixed, grid(["129", "128"]))
        self.assertEqual(report.located, [(0, 1, "128", (0, 0, 30, 10))])
        self.assertEqual(report.doubtful, [(0, 0, "129")])

    def test_two_corrections_in_one_cell_preserve_offsets_and_spans(self):
        rows = [[("1.2 / 97", 2, 1)]]
        fixed, report = verify(rows, [word("1.25"), word("9,007", 100)])
        self.assertEqual(fixed, [[("1.25 / 9,007", 2, 1)]])
        self.assertEqual(rows, [[("1.2 / 97", 2, 1)]])
        self.assertEqual(report.corrected, [(0, 0, "1.2", "1.25"), (0, 0, "97", "9,007")])

    def test_equally_plausible_corrections_are_left_for_review(self):
        # The middle extraction is equally close to 110 and 112 in both text and position.
        rows = grid(["7", "111", "9"])
        words = [word("7"), word("110", 50), word("112", 100), word("9", 150)]
        fixed, report = verify(rows, words)
        self.assertEqual(fixed, rows)
        self.assertEqual(report.doubtful, [(0, 1, "111")])
        self.assertEqual(report.missing, ["110", "112"])
        self.assertEqual(report.corrected, [])

    def test_max_edits_can_disable_fuzzy_matching(self):
        for limit, expected in [(0, "127"), (1, "128")]:
            with self.subTest(limit=limit):
                fixed, report = verify(grid(["127"]), [word("128")], max_edits=limit)
                self.assertEqual(fixed, grid([expected]))
                self.assertEqual(len(report.corrected), limit)

    def test_short_fragment_cannot_replace_an_amount(self):
        fixed, report = verify(grid(["1234"]), [word("12")])
        self.assertEqual(fixed, grid(["1234"]))
        self.assertEqual(report.doubtful, [(0, 0, "1234")])
        self.assertEqual(report.missing, ["12"])

    def test_no_source_words_leaves_amounts_unconfirmed(self):
        rows = grid(["100", "204"])
        fixed, report = verify(rows, [])
        self.assertEqual(fixed, rows)
        self.assertEqual(report.doubtful, [(0, 0, "100"), (0, 1, "204")])
        self.assertEqual(report.missing, [])

    def test_no_extracted_numbers_ignores_unmatched_footnotes(self):
        for rows in [[], grid(["Revenue"])]:
            with self.subTest(rows=rows):
                fixed, report = verify(rows, [word("750"), word("²", 40, sup=True)])
                self.assertEqual(fixed, rows)
                self.assertEqual(report.missing, ["750"])

    def test_superscript_can_still_match_a_digit(self):
        _, report = verify(grid(["2"]), [word("²", sup=True)])
        self.assertEqual(report.verified, 1)


class PositionTests(unittest.TestCase):
    def test_swapped_columns_keep_all_six_matches_but_raise_two_flags(self):
        source = [["82,000", "96,000"], ["42,000", "57,000"], ["40,000", "39,000"]]
        words = [word(value, c * 100, r * 20)
                 for r, row in enumerate(source) for c, value in enumerate(row)]
        _, control = verify(grid(*source), words)
        self.assertEqual(control.misplaced, [])
        swapped = grid(source[0], source[1][::-1], source[2])
        fixed, report = verify(swapped, words)
        self.assertEqual(fixed, swapped)
        self.assertEqual(report.verified, 6)
        self.assertCountEqual(report.misplaced, [
            (1, 0, "57,000", "column"),
            (1, 1, "42,000", "column"),
        ])

    def test_number_from_a_different_row_is_flagged(self):
        words = [word("10"), word("20", 100), word("30", 200, 30)]
        _, report = verify(grid(["10", "20", "30"]), words)
        self.assertEqual(report.misplaced, [(0, 2, "30", "row")])

    def test_numeric_label_is_excluded_from_alignment_checks(self):
        words = [word("5"), word("200", 100, 30), word("300", 200, 30)]
        _, report = verify(grid(["Under 5 years", "200", "300"]), words)
        self.assertEqual(report.verified, 3)
        self.assertEqual(report.misplaced, [])

    def test_horizontal_span_disables_column_comparison(self):
        rows = [[("100", 2, 1)], [("200", 1, 1)], [("300", 1, 1)]]
        words = [word("100", 100), word("200", 0, 20), word("300", 0, 40)]
        _, report = verify(rows, words)
        self.assertEqual(report.verified, 3)
        self.assertEqual(report.misplaced, [])

    def test_consistently_indented_subtotals_are_allowed(self):
        words = [word("10"), word("20", 0, 20), word("30", 80, 40), word("60", 80, 60)]
        _, report = verify(grid(["10"], ["20"], ["30"], ["60"]), words)
        self.assertEqual(report.verified, 4)
        self.assertEqual(report.misplaced, [])


if __name__ == "__main__":
    unittest.main()
