"""Repository integrity checks: markdown links, lean AGENTS.md, and dev-light CLI."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


class RepoIntegrityTests(unittest.TestCase):
    def test_agents_md_stays_lean(self):
        lines = (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 25, f"AGENTS.md grew to {len(lines)} lines")

    def test_all_relative_markdown_links_resolve(self):
        broken = []
        for md in sorted(ROOT.rglob("*.md")):
            if ".git" in md.parts:
                continue
            text = md.read_text(encoding="utf-8")
            for target in LINK_RE.findall(text):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                rel_path = target.split("#", 1)[0]
                if not rel_path:
                    continue
                resolved = (md.parent / rel_path).resolve()
                if not resolved.exists():
                    broken.append(f"{md.relative_to(ROOT)} -> {target}")
        self.assertEqual(broken, [], f"Broken relative links: {broken}")

    def test_dev_light_help(self):
        res = subprocess.run(
            [str(ROOT / "tools" / "dev-light"), "--help"],
            text=True,
            capture_output=True,
            check=True,
            timeout=10,
        )
        self.assertIn("Usage: dev-light", res.stdout)


if __name__ == "__main__":
    unittest.main()
