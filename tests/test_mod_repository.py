import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


TOOL = Path(__file__).resolve().parents[1] / "tools" / "mod_repository.py"


class ModRepositoryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "--quiet")
        for mod in ("alpha", "bravo"):
            self.write(f"mods/{mod}/VERSION", "1.2.3\n")
            self.write(f"mods/{mod}/Build-AndInstall.ps1")
        self.write("mods/incomplete/VERSION", "1.2.3\n")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Tests", "-c", "user.email=tests@example.test",
             "-c", "commit.gpgsign=false", *args],
            cwd=self.root, text=True,
        ).strip()

    def write(self, name, content=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def commit(self):
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Fixture")
        return self.git("rev-parse", "HEAD")

    def affected(self, base, head):
        result = subprocess.run(
            [sys.executable, "-B", str(TOOL), "--root", str(self.root),
             "affected", base, head],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_change_selects_only_its_mod(self):
        self.write("mods/bravo/src/file.py")
        self.assertEqual(self.affected(self.base, self.commit()), ["bravo"])

    def test_shared_change_selects_all_discovered_mods(self):
        self.write(".github/workflows/checks.yml")
        self.assertEqual(self.affected(self.base, self.commit()), ["alpha", "bravo"])

    def test_root_docs_do_not_select_any_mod(self):
        self.write("README.md", "Instructions")
        self.write("docs/design.md")
        self.assertEqual(self.affected(self.base, self.commit()), [])

    def test_change_outside_a_discovered_mod_selects_all_mods(self):
        self.write("mods/shared/helper.ps1")
        self.assertEqual(self.affected(self.base, self.commit()), ["alpha", "bravo"])

    def test_moves_select_both_affected_mods(self):
        self.write("mods/alpha/file.py", "contents")
        base = self.commit()
        (self.root / "mods/alpha/file.py").rename(self.root / "mods/bravo/file.py")
        self.assertEqual(self.affected(base, self.commit()), ["alpha", "bravo"])

    def test_missing_base_selects_all_discovered_mods(self):
        for base in ("0" * 40, "1" * 40):
            with self.subTest(base=base):
                self.assertEqual(self.affected(base, self.base), ["alpha", "bravo"])

    def test_release_bump_updates_only_the_selected_mod(self):
        result = subprocess.run(
            [sys.executable, "-B", str(TOOL), "--root", str(self.root),
             "bump", "bravo", "patch"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "1.2.4")
        self.assertEqual((self.root / "mods/alpha/VERSION").read_text(), "1.2.3\n")
        self.assertEqual((self.root / "mods/bravo/VERSION").read_text(), "1.2.4\n")
