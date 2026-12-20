import os
import pathlib
import subprocess
import tempfile
import unittest


SYNC = pathlib.Path(__file__).resolve().parents[1] / ".bin" / "sync-dotfiles.sh"
LINK = SYNC.with_name("link-dotfiles.sh")


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        (self.root / ".bin").mkdir()
        (self.root / "bin").mkdir()
        (self.root / "home").mkdir()
        self.script = self.root / ".bin" / "sync-dotfiles.sh"
        self.script.write_bytes(SYNC.read_bytes())
        (self.root / ".bin" / "link-dotfiles.sh").write_bytes(LINK.read_bytes())
        for name in ("bash/.bashrc", "zed/.config/zed/settings.json"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("test settings")
        self.log = self.root / "commands"
        self.env = os.environ.copy()
        self.env.update(
            HOME=str(self.root / "home"),
            PATH=f"{self.root / 'bin'}:{os.environ['PATH']}",
            TEST_LOG=str(self.log),
        )
        self.make_command(
            "git",
            """#!/bin/sh
printf 'git %s\\n' "$*" >> "$TEST_LOG"
case "$1" in
    symbolic-ref) echo master ;;
    status) printf '%s' "${TEST_STATUS:-}" ;;
    pull) exit "${TEST_PULL_EXIT:-0}" ;;
    *) exit 99 ;;
esac
""",
        )
    def make_command(self, name, content):
        path = self.root / "bin" / name
        path.write_text(content)
        path.chmod(0o755)

    def run_sync(self, *args, **env):
        return subprocess.run(
            ["sh", str(self.script), *args],
            env={**self.env, **env},
            text=True,
            capture_output=True,
            check=False,
        )

    def commands(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_pull_only_preserves_links(self):
        target = self.root / "target"
        target.write_text("data")
        link = self.root / "home" / ".bashrc"
        link.symlink_to(target)
        result = self.run_sync("--pull-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(link), str(target))
        self.assertIn("git pull --ff-only origin master", self.commands())
        self.assertFalse((self.root / "home" / ".config").exists())

    def test_dirty_checkout_stops_before_pull(self):
        result = self.run_sync("--pull-only", TEST_STATUS="?? personal-file")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("git pull --ff-only origin master", self.commands())

    def test_pull_only_rejects_package_arguments(self):
        result = self.run_sync("--pull-only", "bash")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.commands(), [])

    def test_default_links_bash(self):
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.root / "home" / ".bashrc").resolve(), self.root / "bash" / ".bashrc"
        )
        self.assertFalse((self.root / "home" / ".config").exists())

    def test_explicit_bash_and_zed_packages(self):
        result = self.run_sync("bash", "zed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.root / "home" / ".bashrc").resolve(), self.root / "bash" / ".bashrc"
        )
        self.assertEqual(
            (self.root / "home" / ".config" / "zed" / "settings.json").resolve(),
            self.root / "zed" / ".config" / "zed" / "settings.json",
        )

    def test_removed_sublime_package_is_rejected_before_sync(self):
        result = self.run_sync("sublime")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown package: sublime (choose bash or zed)", result.stderr)
        self.assertEqual(self.commands(), [])

    def test_failed_pull_does_not_link(self):
        result = self.run_sync(TEST_PULL_EXIT="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "home" / ".bashrc").exists())


if __name__ == "__main__":
    unittest.main()
