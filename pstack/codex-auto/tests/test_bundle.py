"""Exercise the actual checkout and its references in a disposable Codex home."""

from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install


class BundleTests(unittest.TestCase):
    def test_upstream_and_routing(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            guide = home / "AGENTS.md"
            original = "已有规则\r\n".encode()
            guide.write_bytes(original)
            install.apply(home, install.plan(home, install.ROOT, False))
            self.assertEqual(install.plan(home, install.ROOT, False), [])
            self.assertTrue(guide.read_bytes().startswith(original))
            self.assertEqual(guide.read_bytes().count(install.START), 1)

            skills = home / "skills/pstack/skills"
            self.assertEqual(len(list(skills.glob("*/SKILL.md"))), 60)
            router = (home / "skills/pstack-auto/SKILL.md").read_text(encoding="utf-8")
            references = re.findall(r"`([a-z0-9-]+/(?:playbooks/)?[^/`]+\.md)`", router)
            self.assertIn("poteto-mode/playbooks/bug-fix.md", references)
            for path in references:
                self.assertTrue((skills / path).is_file(), path)
            for role in install.ROLES:
                self.assertTrue((home / role).is_file())

            install.apply(home, install.plan(home, install.ROOT, True))
            self.assertEqual(guide.read_bytes(), original)
            self.assertEqual([p for p in home.rglob("*") if p.is_file()], [guide])
