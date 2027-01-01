"""Class discovery must never import the repository being scanned."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from repository_intake.classes import methods, notebook


class ClassTests(unittest.TestCase):
    def test_explicit_methods_only(self):
        text = """raise RuntimeError('must never run')
class Marker: pass
class Rule:
    def __init__(self, n=12): self.n=n
    def generate_signals(self,bars):return bars.shift(1)
class Alias(Rule): pass"""
        result = list(methods(text, "generate_signals"))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["class"], "Rule")
        self.assertEqual(result[0]["constructor"], "self, n=12")
        self.assertEqual(result[0]["lines"], [3, 5])
        self.assertIn("unverified", result[0]["review"])

    def test_temporal_warnings(self):
        for expression, issue in [
            ("bars.shift(-1)", "future"),
            ("bars.rolling(2,center=True)", "centered"),
        ]:
            (row,) = methods("class A:\n def target(self,bars):return " + expression, "target")
            self.assertIn(issue, row["review"])

    def test_notebook_is_static_and_cell_local(self):
        code = "raise AssertionError()\nclass Weight:\n def weights(self):return 0"
        cells = [
            {"cell_type": "markdown", "source": code},
            {"cell_type": "code", "source": ["%magic"]},
            {"cell_type": "code", "source": code, "outputs": [{"text": "not a strategy"}]},
        ]
        bad, record = notebook(json.dumps({"cells": cells}), "weights")
        self.assertEqual(bad["cell"], 1)
        self.assertEqual((record["cell"], record["class"], record["lines"]), (2, "Weight", [2, 3]))
        self.assertNotIn("outputs", record)
