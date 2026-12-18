"""Counterexamples from the adversarial review. No provider credentials or live data."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import toolkit as t


class RetrievalIntegrity(unittest.TestCase):
    def setUp(self):
        self.notes = t.notes_at(ROOT / "examples/notes.json")
        self.cases = t.load(ROOT / "examples/questions.json")

    def evaluate(self):
        return t.benchmark(self.notes, self.cases, len, "characters")

    def test_two_required_topics_or_no_win(self):
        for record in self.notes.values():
            record["aliases"] += " payment settlement"
        self.cases["train"] = [self.cases["test"][1]]
        self.cases["test"] = [{"query": "payment settlement",
                               "expected": self.cases["train"][0]["expected"]}]
        result = self.evaluate()
        self.assertTrue(result["valid"])
        for row in result["training"]:
            if row["limit"] == 1:
                self.assertEqual(row["passed"], 0)
                self.assertEqual(row["errors"][0]["missing"], 1)
        self.assertGreaterEqual(result["candidate"]["limit"], 2)

    def test_holdout_failure_blocks_improvement(self):
        self.notes["exports"]["fact"] = "Different rule"
        self.cases["train"][0]["expected"]["exports"] = "Different rule"
        report = self.evaluate()
        self.assertFalse(report["improved"])
        self.assertFalse(report["valid"])
        self.assertEqual(report["candidate"]["errors"][0]["changed"], 1)

    def test_incomplete_label_or_unexpected_hit_fails(self):
        del self.cases["test"][1]["expected"]["verification"]
        self.assertEqual(self.evaluate()["candidate"]["errors"][0]["extra"], 1)
        self.cases["test"][1]["expected"] = {}
        self.assertFalse(self.evaluate()["valid"])

    def test_bad_training_split_never_selects_candidate(self):
        self.cases["train"][0]["expected"]["exports"] = "unavailable"
        result = self.evaluate()
        self.assertIsNone(result["candidate"])
        self.assertFalse(result["improved"])

    def test_source_or_negation_cannot_approve(self):
        for fact, source in [("undecided", "approved.md"), ("not approved", "v1")]:
            self.notes = {"policy": dict(fact=fact, source=source, aliases="policy state")}
            self.cases = {s: [dict(query=q, expected={"policy": "approved"})]
                          for s, q in zip(("train", "test"), ("policy", "state"))}
            self.assertFalse(self.evaluate()["valid"])

    def test_normalised_leakage(self):
        self.cases["test"][0]["query"] = "BOUNDARIES, Monthly monthly!"
        with self.assertRaisesRegex(ValueError, "duplicate normalised"):
            self.evaluate()

    def test_legacy_label_fails_closed(self):
        self.cases["train"][0] = dict(query="orders", topic="exports", contains="ID")
        with self.assertRaisesRegex(ValueError, "Legacy"):
            self.evaluate()

    def test_hidden_match_even_if_label_is_too_narrow(self):
        self.cases["train"][0]["expected"] = {"exports": self.notes["exports"]["fact"]}
        self.notes["verification"]["aliases"] += " orders"
        self.assertFalse(self.evaluate()["valid"])


class Coverage(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.cwd = Path(d.name)
        (self.cwd/"rules").write_text("Refunds allowed\nRefunds monthly\nRefunds exclude gifts\n")

    def run_search(self, status, *args):
        p = subprocess.run([sys.executable, "-S", str(ROOT/"toolkit.py"), "search",
                            "rules", "-q", "refunds", *args], cwd=self.cwd,
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, status, p.stderr)
        return p.stdout

    def test_truncation_and_recovery(self):
        self.assertIn("matches=3 shown=2 omitted=1", self.run_search(2))
        out = self.run_search(0, "--limit", "3")
        self.assertIn("Refunds exclude gifts", out)
        self.assertIn("COMPLETE", out)

    def test_invalid_input_does_not_hide_valid_matches(self):
        (self.cwd/"bad").write_bytes(b'\xff')
        p = subprocess.run([sys.executable, "-S", str(ROOT/"toolkit.py"), "search",
                            "missing", "bad", "rules", "-q", "refunds"], cwd=self.cwd,
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout.count("UNREADABLE"), 2)
        self.assertIn("PARTIAL files=1/3", p.stdout)

    def test_unicode_clip_and_limits_per_query(self):
        (self.cwd/"rules").write_text("Refunds " + "é"*50000, encoding="utf-8")
        out = self.run_search(2, "--max-line-bytes", "11", "-q", "never")
        self.assertIn("clipped=1", out)
        self.assertIn("Q2 COMPLETE", out)
        self.assertNotIn("\ufffd", out)
        self.assertLess(len(out), 500)

    def test_lookup_limit(self):
        p = subprocess.run([sys.executable, "-S", str(ROOT/"toolkit.py"), "lookup",
                            "--notes", str(ROOT/"examples/notes.json"), "--limit", "1",
                            "refunds"], capture_output=True, text=True, timeout=10)
        self.assertEqual(p.returncode, 2)
        self.assertIn("PARTIAL: 1", p.stdout)
