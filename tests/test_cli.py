"""Exercise the sample inputs, command-line interface and error handling."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from docai_verify.cli import evaluate, main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def sample():
    return json.loads((EXAMPLES / "swapped.json").read_text(encoding="utf-8"))


def run_example(name, *args):
    with redirect_stdout(io.StringIO()) as output:
        status = main([str(EXAMPLES / name), *args])
    return status, output.getvalue()


class CommandTests(unittest.TestCase):
    def test_clean_control(self):
        status, text = run_example("control.json", "--strict")
        self.assertEqual(status, 0)
        self.assertIn("Exact matches 6", text)
        self.assertIn("Placement flags 0", text)

    def test_swapped_years(self):
        status, text = run_example("swapped.json", "--strict", "--json")
        info = json.loads(text)
        self.assertEqual(status, 1)
        self.assertEqual(info["summary"]["verified"], 6)
        self.assertEqual({(c["row"], c["column"]) for c in info["misplaced"]}, {(1, 1), (1, 2)})
        self.assertEqual(info["rows"], sample()["rows"])

    def test_one_based_terminal(self):
        status, text = run_example("swapped.json")
        self.assertEqual(status, 0)
        self.assertIn("Row 2, column 2  |  57,000 may be in the wrong column", text)

    def test_suggestions_opt_in(self):
        exact = evaluate(json.loads((EXAMPLES / "typo.json").read_text(encoding="utf-8")))
        self.assertEqual(len(exact["doubtful"]), 1)
        status, text = run_example("typo.json", "--max-edits", "1", "--json", "--strict")
        self.assertEqual(status, 1)
        result = json.loads(text)
        self.assertEqual(result["corrected"][0]["suggested"], "42,000")
        self.assertEqual(result["rows"][1][1], "42,000")

    def test_rejects_invalid_geometry(self):
        for key, value in [("x1", 1), ("bottom", 0), ("top", float("nan")), ("x0", False)]:
            with self.subTest(key=key, value=value):
                payload = sample()
                payload["words"][0][key] = value
                with self.assertRaises(ValueError):
                    evaluate(payload)

    def test_rejects_bad_inputs(self):
        for bad in (None, [], {}, {"rows": [[1]]}, {"rows": [["X"], ["A", "B"]]},
                    {"rows": [["10"]], "words": []}, {"rows": [["X"]], "words": [None]}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    evaluate(bad)

    def test_bad_path_and_negative_threshold(self):
        for args in (["nonexistent-file.json"], [str(EXAMPLES / "control.json"), "--max-edits", "-1"]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
                main(args)
            self.assertEqual(cm.exception.code, 2)
