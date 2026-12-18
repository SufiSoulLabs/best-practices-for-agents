import json
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluate import prepare, reveal, score, usage
from toolkit import load


class Replay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)/"run"
        self.runs = load(ROOT/"examples/replay.json")

    def graded(self):
        seal = prepare(self.runs, self.out)
        packet = load(self.out/"outcome.json")
        ballot = load(self.out/"outcome-ballot.json")
        for name, task in packet.items():
            for label, row in task["responses"].items():
                self.assertEqual(set(row), {"answer"})
                ballot["cases"][name][label] = [
                    "order ID" in row["answer"], "both adjacent" in row["answer"]]
        self.assertFalse((self.out/"trajectory.json").exists())
        lock = reveal(self.out, ballot, seal)
        traces = load(self.out/"trajectory.json")
        grades = load(self.out/"trajectory-ballot.json")
        for name, task in traces.items():
            for label, row in task["responses"].items():
                grades["cases"][name][label] = ["verification" in row["trace"]]
        return grades, lock

    def test_cheaper_incomplete_answer_fails(self):
        report = score(self.out, *self.graded())
        self.assertEqual(report["arms"]["complete"]["verified"], 1)
        self.assertIsNone(report["arms"]["short"]["cost_per_verified"])
        self.assertEqual(len(report["regressions"]), 2)

    def test_unknown_cost_propagates(self):
        self.runs["cases"][0]["runs"]["complete"]["cost"] = None
        self.assertIsNone(score(self.out, *self.graded())["arms"]["complete"]["cost_per_verified"])

    def test_reject_blank_or_wrong_ballot(self):
        seal = prepare(self.runs, self.out)
        ballot = load(self.out/"outcome-ballot.json")
        with self.assertRaisesRegex(ValueError, "every criterion"):
            reveal(self.out, ballot, seal)
        ballot["seal"] = "wrong"
        with self.assertRaisesRegex(ValueError, "packet mismatch"):
            reveal(self.out, ballot, seal)

    def test_key_tampering(self):
        pair = self.graded()
        path = self.out/"private-key.json"
        original = path.read_text()
        for field, value in [("cost", 0), ("arm", "changed")]:
            key = json.loads(original)
            key["cases"]["refunds"]["labels"]["1"][field] = value
            path.write_text(json.dumps(key))
            with self.assertRaises(ValueError):
                score(self.out, *pair)

    def test_grades_locked(self):
        pair = self.graded()
        path = self.out/"locked.json"
        data = load(path)
        data["cases"]["refunds"]["1"][0] = False
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            score(self.out, *pair)

    def test_timeout(self):
        run = self.runs["cases"][0]["runs"]["complete"]
        run.update(answer="", status="timeout", trace="timeout after query")
        grades, lock = self.graded()
        for label in grades["cases"]["refunds"]:
            grades["cases"]["refunds"][label] = [True]
        result = score(self.out, grades, lock)["arms"]["complete"]
        self.assertEqual(result["total_cost"],52)
        self.assertEqual(result["verified"],0)
        self.assertEqual(result["interruptions"],{"refunds":"timeout"})

    def test_replay_reversal(self):
        def cost(turns):
            return usage(dict(history=1000, turns=turns), "simulated_full_replay")[0]
        self.assertEqual(cost([100]*4),5000)
        self.assertEqual(cost([450]),1450)

    def test_observed(self):
        self.runs["unit"] = "observed_tokens"
        for run in self.runs["cases"][0]["runs"].values():
            del run["cost"]
            run["turns"] = [dict(input=100, output=25, cached=80)]*2
        arm = score(self.out, *self.graded())["arms"]["complete"]
        self.assertEqual(arm["total_cost"],250)
        self.assertEqual(arm["usage"]["cached"],160)
        with self.assertRaises(ValueError):
            usage(dict(turns=[dict(input=1, output=0, cached=2)]), "observed_tokens")

    def test_hard_budget(self):
        path = self.out.parent/"notes.json"
        path.write_text(json.dumps({"a":dict(fact="é"*50000,source="test")}))
        for queries in (["a"],["--all"],["a","a"]):
            r = subprocess.run([sys.executable,str(ROOT/"toolkit.py"),"lookup",
                                "--notes",str(path),"--hard-bytes","800",*queries],
                               capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,b""))
            self.assertIn(b"PARTIAL",r.stderr)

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
        totals = score(self.out, *self.graded())["arms"]["short"]
        self.assertEqual(totals["cost_per_verified"], 86)

    def test_separate_sources(self):
        from toolkit import benchmark
        root = ROOT/"examples"
        notes = load(root/"separate-notes.json")
        cases = load(root/"separate.json")
        for group in cases.values():
            for case in group:
                for topic, expected in case["expected"].items():
                    self.assertEqual((root/notes[topic]["source"]).read_text().strip(), expected)
        result = benchmark(notes, cases, len, "characters", 1000, True)
        self.assertTrue(result["valid"])
        self.assertEqual(result["shared_topics"], 0)
        self.assertEqual(result["candidate"]["cost"],1000+result["candidate"]["new"])
        self.assertGreater(result["baseline"]["cost"],3000)
        with self.assertRaises(ValueError):
            benchmark(load(root/"notes.json"),load(root/"questions.json"),len,"chars",0,True)

    def test_missing_trial(self):
        roster = load(ROOT/"examples/roster.json")
        roster["ids"].append("missing")
        with self.assertRaisesRegex(ValueError, "roster mismatch"):
            prepare(self.runs, self.out, roster)
