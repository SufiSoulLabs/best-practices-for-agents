"""Repository integrity checks: lean AGENTS.md, CLAUDE.md bridge, plugin.json, SKILL.md, links, and dev-light."""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
ALLOWED_PLUGIN_KEYS = {
    "$schema",
    "name",
    "version",
    "displayName",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "privacyPolicyUrl",
    "termsOfServiceUrl",
    "keywords",
    "extensions",
}


def find_broken_relative_links(md_path: Path, text: str) -> list[str]:
    broken = []
    for target in LINK_RE.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        rel_path = target.split("#", 1)[0]
        if not rel_path:
            continue
        resolved = (md_path.parent / rel_path).resolve()
        if not resolved.exists():
            broken.append(f"{md_path.name} -> {target}")
    return broken


class RepoIntegrityTests(unittest.TestCase):
    def test_agents_md_stays_lean(self):
        text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        words = len(text.split())
        self.assertLessEqual(len(lines), 25, f"AGENTS.md grew to {len(lines)} lines")
        self.assertLessEqual(words, 260, f"AGENTS.md grew to {words} words")

    def test_license_matches_plugin_json(self):
        self.assertTrue((ROOT / "LICENSE").exists(), "Missing LICENSE file")
        data = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("license"), "MIT")

    def test_claude_md_bridges_agents_md(self):
        text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip()
        self.assertEqual(text, "@AGENTS.md")

    def test_plugin_json_matches_agent_plugins_1_1_0(self):
        data = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("$schema"), "https://agent-plugins.org/schemas/1.1.0/plugin.schema.json")
        name = data.get("name", "")
        self.assertRegex(name, r"^[a-z0-9][a-z0-9.-]{0,63}$")
        self.assertNotIn("--", name)
        self.assertNotIn("..", name)
        unknown = set(data.keys()) - ALLOWED_PLUGIN_KEYS
        self.assertEqual(unknown, set(), f"Unknown top-level plugin.json keys: {unknown}")

    def test_skills_frontmatter_and_negative_triggers(self):
        skill_files = sorted((ROOT / "skills").rglob("SKILL.md"))
        self.assertGreaterEqual(len(skill_files), 1)
        for sf in skill_files:
            text = sf.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"{sf} missing YAML frontmatter")
            fm = text.split("---\n", 2)[1]
            name_m = re.search(r"^name:\s*(\S+)", fm, re.MULTILINE)
            desc_m = re.search(r"^description:\s*(.+)", fm, re.MULTILINE)
            self.assertIsNotNone(name_m, f"{sf} missing name")
            self.assertEqual(name_m.group(1), sf.parent.name)
            self.assertIsNotNone(desc_m, f"{sf} missing description")
            self.assertRegex(
                fm.lower(),
                r"\b(skip|do not use|don't use|not for)\b",
                f"{sf} frontmatter should include an explicit negative trigger/skip boundary",
            )

    def test_all_relative_markdown_links_resolve(self):
        broken = []
        for md in sorted(ROOT.rglob("*.md")):
            if ".git" in md.parts:
                continue
            text = md.read_text(encoding="utf-8")
            broken.extend(find_broken_relative_links(md, text))
        self.assertEqual(broken, [], f"Broken relative links: {broken}")

    def test_link_checker_self_test_catches_broken_link(self):
        # A checker that silently stops matching reports green forever.
        bad = find_broken_relative_links(ROOT / "README.md", "See [missing](does-not-exist-xyz.md).")
        self.assertEqual(len(bad), 1)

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
