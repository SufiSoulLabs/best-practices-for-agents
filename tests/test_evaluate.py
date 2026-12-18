import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluate import prepare, score
from toolkit import load


class Replay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)/"run"
        self.runs = load(ROOT/"examples/replay.json")

    def graded(self):
        prepare(self.runs, self.out)
        packet = load(self.out/"packet.json")
        ballot = load(self.out/"ballot.json")
        for name, task in packet.items():
            for label, row in task["responses"].items():
                self.assertEqual(set(row), {"answer","trace"})
                ballot["cases"][name][label] = {
                    "outcome": ["order ID" in row["answer"], "both adjacent" in row["answer"]],
                    "trajectory": ["verification" in row["trace"]]
                }
        return ballot

    def test_cheaper_incomplete_answer_fails(self):
        report = score(self.out, self.graded())
        self.assertEqual(report["arms"]["complete"]["verified"], 1)
        self.assertIsNone(report["arms"]["short"]["cost_per_verified"])
        self.assertEqual(len(report["regressions"]), 2)

    def test_unknown_cost_propagates(self):
        self.runs["cases"][0]["runs"]["complete"]["cost"] = None
        self.assertIsNone(score(self.out, self.graded())["arms"]["complete"]["cost_per_verified"])

    def test_reject_blank_or_wrong_ballot(self):
        prepare(self.runs, self.out)
        ballot = load(self.out/"ballot.json")
        with self.assertRaisesRegex(ValueError, "every criterion"):
            score(self.out, ballot)
        ballot["packet"] = "wrong"
        with self.assertRaisesRegex(ValueError, "packet mismatch"):
            score(self.out, ballot)

    def test_reject_missing_arm(self):
        del self.runs["cases"][0]["runs"]["short"]
        with self.assertRaises(ValueError):
            prepare(self.runs, self.out)

    def test_runs_cannot_overwrite_each_other(self):
        self.graded()
        with self.assertRaises(FileExistsError):
            prepare(self.runs, self.out)

    def test_cost_counts_failures(self):
        second = json.loads(json.dumps(self.runs["cases"][0]))
        second["id"] = "again"
        second["runs"]["short"] = second["runs"]["complete"]
        self.runs["cases"].append(second)
        totals = score(self.out, self.graded())["arms"]["short"]
        self.assertEqual(totals["cost_per_verified"], 86)
