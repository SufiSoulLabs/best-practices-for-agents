import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"


class ToolkitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-S", str(ROOT / "toolkit.py"), *args],
                             cwd=self.cwd, text=True, capture_output=True, timeout=20)
        self.assertEqual(run.returncode, code, run.stderr + run.stdout)
        return run.stdout

    def test_doctor_no_writes(self):
        self.assertFalse(json.loads(self.cli("doctor"))["project_notes"])
        self.assertFalse(list(self.cwd.iterdir()))

    def test_notes_lifecycle(self):
        self.cli("init")
        p = self.cwd / ".token-local/notes.json"
        p.write_bytes((EX / "notes.json").read_bytes())
        self.cli("init", code=1)
        self.assertIn("order ID", self.cli("lookup", "orders"))
        p.write_text(p.read_text().replace("order ID", "invoice ID"))
        self.assertIn("invoice ID", self.cli("lookup", "orders"))
        self.assertNotIn("order ID", self.cli("lookup", "--all"))
        p.write_text("{}")
        self.assertIn("No matching", self.cli("lookup", "orders"))

    def test_no_cross_project_recall(self):
        self.cli("init")
        p = self.cwd / ".token-local/notes.json"
        p.write_bytes((EX / "notes.json").read_bytes())
        self.cwd = self.cwd / "other"
        self.cwd.mkdir()
        self.cli("init")
        self.assertIn("No matching", self.cli("lookup", "orders"))

    def test_soft_budget(self):
        notes = {k: {"fact":"Common fact.", "source":"demo"} for k in ("A","B")}
        (self.cwd/"n.json").write_text(json.dumps(notes))
        output = self.cli("lookup", "--notes", "n.json", "--bytes", "1", "common", code=2)
        self.assertEqual(output.splitlines()[0], "Q1 [A] Common fact. (demo)")
        self.assertIn("PARTIAL", output)

    def test_duplicate_keys(self):
        (self.cwd/"n.json").write_text('{"a": {}, "a": {}}')
        self.cli("lookup", "--notes", "n.json", "test", code=1)

    def test_search(self):
        (self.cwd/"facts").write_text("context\nRefund at midnight\nexception\n")
        out = self.cli("search", "facts", "-q", "midnight refund", "-q", "no refund", "--radius", "1")
        self.assertIn("facts:3 exception", out)
        self.assertIn("Q2 no matching", out)

    def test_batch_preview_failure_and_continuation(self):
        jobs = [["{python}", "-c", "raise SystemExit(7)"],
                ["{python}", "-c", "print('a'*100+'DONE')"]]
        (self.cwd/"jobs.json").write_text(json.dumps(jobs))
        self.assertIn("Preview only", self.cli("batch", "jobs.json"))
        self.assertFalse((self.cwd/".token-local").exists())
        out = self.cli("batch", "jobs.json", "--run", "--tail", "8", code=1)
        for key in ("exit=7","omitted","DONE"):
            self.assertIn(key,out)
        self.assertIn("a"*100,next(self.cwd.glob(".token-local/run-*/2.log")).read_text())

    def test_benchmark(self):
        result = json.loads(self.cli("benchmark", EX/"questions.json", "--notes", EX/"notes.json"))
        self.assertEqual(len(result["training"]),12)
        self.assertEqual(result["candidate"]["passed"],4)
        self.assertLess(result["candidate"]["returns"],result["baseline"]["returns"])

    def test_benchmark_rejects_failure(self):
        data = json.loads((EX/"questions.json").read_text())
        data["test"][0]["expected"]["exports"] = "missing"
        (self.cwd/"bad.json").write_text(json.dumps(data))
        out = self.cli("benchmark", "bad.json", "--notes", EX/"notes.json", code=1)
        self.assertFalse(json.loads(out)["improved"])

    def test_semantic_flag_retains_exact_lookup(self):
        self.assertIn("order ID",self.cli("lookup","--semantic","--notes",EX/"notes.json","orders"))


if __name__ == "__main__":
    unittest.main()
