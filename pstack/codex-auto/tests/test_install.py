import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install


def write(path, content=b"fixture"):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(content)


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "package"
        self.home = Path(temp.name) / "home"
        self.guide = self.home / "AGENTS.md"
        self.upstream = self.root / "skills/pstack"
        for name in ("skills/poteto-mode/SKILL.md", "plugin.json", "LICENSE",
                     "docs/guide.md", "agents/worker.md", "assets/logo.png",
                     ".cursor-plugin/plugin.json", "README.md"):
            write(self.upstream / name)
        for name in (*install.ROLES, "skills/pstack-auto/SKILL.md"):
            write(self.root / name)
        write(self.root / "rules.md", "按需调用。\n".encode())

    def command(self, *args, ok=True):
        argv = ["install.py", "--codex-home", str(self.home), *args]
        messages = io.StringIO()
        with patch.object(install, "ROOT", self.root), patch.object(sys, "argv", argv), \
             contextlib.redirect_stdout(messages), contextlib.redirect_stderr(messages):
            result = install.main()
        self.assertEqual(result, 0 if ok else 1, messages.getvalue())

    def test_clean_home_and_repeat(self):
        self.command("--dry-run")
        self.command("--check", ok=False)
        self.assertFalse(self.home.exists())
        self.command()
        self.command("--check")
        self.assertEqual(install.plan(self.home, self.root, False), [])
        self.command()
        self.assertEqual(self.guide.read_bytes().count(install.START), 1)
        self.command("--uninstall", "--dry-run")
        self.command("--check")
        self.command("--uninstall")
        self.assertFalse(any(p.is_file() for p in self.home.rglob("*")))
        self.command("--uninstall")

    def test_preserve_original_bytes(self):
        for data in (b"", b"existing", b"hello\n", b"one\r\ntwo", b"\xef\xbb\xbftext\r\n\r\n"):
            with self.subTest(data=data):
                write(self.guide, data)
                self.command()
                self.command("--check")
                if b"\r\n" in data:
                    self.assertNotIn(b"\n", self.guide.read_bytes().replace(b"\r\n", b""))
                self.command("--uninstall")
                self.assertEqual(self.guide.read_bytes(), data)

    def test_external_edits_and_extra_files_survive(self):
        original = b"my rules\r\n"
        write(self.guide, original)
        self.command()
        note = self.home / "skills/pstack/notes.txt"
        write(note, b"my note")
        write(self.guide, self.guide.read_bytes() + b"more rules\r\n")
        self.command("--check")
        write(self.root / "rules.md", b"updated rules")
        self.command("--check", ok=False)
        self.command()
        self.command("--uninstall")
        self.assertEqual(self.guide.read_bytes(), original + b"more rules\r\n")
        self.assertEqual(note.read_bytes(), b"my note")

    def test_line_endings_changed_by_editor(self):
        for source, target in ((b"\n", b"\r\n"), (b"\r\n", b"\n")):
            with self.subTest(source=source):
                write(self.guide, b"before" + source)
                self.command()
                data = self.guide.read_bytes().replace(source, target)
                write(self.guide, data + b"after" + target)
                self.command("--uninstall")
                self.assertEqual(self.guide.read_bytes(), b"before" + target + b"after" + target)

    def test_existing_override_is_untouched(self):
        override = self.home / "AGENTS.override.md"
        write(override, b"custom instructions")
        messages = io.StringIO()
        with patch.object(install, "ROOT", self.root), patch.object(
            sys, "argv", ["install.py", "--codex-home", str(self.home)]
        ), contextlib.redirect_stderr(messages), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(install.main(), 0)
        self.assertIn("AGENTS.override.md", messages.getvalue())
        self.assertEqual(override.read_bytes(), b"custom instructions")

    def test_conflicts_are_detected_before_writing(self):
        for name in (*install.ROLES, "skills/pstack/LICENSE", "skills/pstack-auto/SKILL.md"):
            with self.subTest(name=name):
                path = self.home / name
                write(path, b"mine")
                self.command(ok=False)
                self.assertEqual(path.read_bytes(), b"mine")
                self.assertFalse(self.guide.exists())
                self.assertFalse((self.home / install.MANIFEST).exists())
                path.unlink()
                path.parent.rmdir()

    def test_local_modifications_are_protected(self):
        self.command()
        for path in (self.guide, self.home / install.ROLES[1], self.home / "skills/pstack/LICENSE"):
            old = path.read_bytes()
            write(path, b"modified")
            self.command(ok=False)
            self.command("--check", ok=False)
            self.command("--uninstall", ok=False)
            self.assertEqual(path.read_bytes(), b"modified")
            write(path, old)
        self.command("--check")

    def test_fork_omits_automations(self):
        adapter = self.upstream / "codex-auto"
        for name in (*install.ROLES, "skills/pstack-auto/SKILL.md", "rules.md"):
            write(adapter / name)
        write(self.upstream / "automations/benny/SKILL.md")
        self.root = adapter
        self.command()
        self.command("--check")
        self.assertTrue((self.home / "skills/pstack/skills/poteto-mode/SKILL.md").is_file())
        for folder in ("codex-auto", "automations"):
            self.assertFalse((self.home / "skills/pstack" / folder).exists())

    def test_rollback_after_external_edit(self):
        write(self.guide, b"original")
        changes = install.plan(self.home, self.root, False)
        write(self.guide, b"concurrent change")
        with self.assertRaises(ValueError):
            install.apply(self.home, changes)
        self.assertEqual(self.guide.read_bytes(), b"concurrent change")
        self.assertEqual(list(self.home.iterdir()), [self.guide])

    def test_manifest_cannot_reference_unrelated_paths(self):
        self.command()
        state = self.home / install.MANIFEST
        state.write_bytes(state.read_bytes().replace(b"skills/pstack/LICENSE",
                                                     b"skills/pstack/../../other"))
        self.command("--uninstall", ok=False)
        self.assertTrue((self.home / "skills/pstack/LICENSE").is_file())

    def test_link_guard(self):
        target = self.home.parent / "other"
        target.mkdir()
        self.home.mkdir()
        try:
            (self.home / "agents").symlink_to(target, target_is_directory=True)
        except OSError:
            # Windows may deny symlink creation. Simulate a junction's attributes.
            from types import SimpleNamespace
            link_info = SimpleNamespace(st_mode=0, st_file_attributes=0x400)
            with patch.object(Path, "lstat", return_value=link_info):
                with self.assertRaises(ValueError):
                    install.check_path(self.home / "agents")
            return
        self.command(ok=False)
        self.assertEqual(list(target.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
