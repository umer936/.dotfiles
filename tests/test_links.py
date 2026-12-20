import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest


LINK = pathlib.Path(__file__).resolve().parents[1] / ".bin" / "link-dotfiles.sh"


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.repo = self.root / "repo"
        self.home = self.root / "home"
        (self.repo / ".bin").mkdir(parents=True)
        self.home.mkdir()
        self.script = self.repo / ".bin" / "link-dotfiles.sh"
        self.script.write_bytes(LINK.read_bytes())
        for name in (
            "bash/.bash_aliases",
            "bash/.bashrc",
            "bash/scripts/a script.sh",
            "zed/.config/zed/settings.json",
        ):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)

    def run_link(self, *args):
        return subprocess.run(
            ["sh", str(self.script), *args],
            env={**os.environ, "HOME": str(self.home)},
            text=True,
            capture_output=True,
            check=False,
        )

    def test_install_both_packages_is_idempotent(self):
        for _ in range(2):
            result = self.run_link("bash", "zed")
            self.assertEqual(result.returncode, 0, result.stderr)
        for name in (
            ".bash_aliases",
            ".bashrc",
            "scripts/a script.sh",
            ".config/zed/settings.json",
        ):
            link = self.home / name
            package = "zed" if name.startswith(".config/") else "bash"
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), self.repo / package / name)

    def test_package_selection_does_not_link_other_package(self):
        result = self.run_link("zed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.home / ".config/zed/settings.json").is_symlink())
        self.assertFalse((self.home / ".bashrc").exists())

    def test_existing_directories_and_unrelated_files_are_preserved(self):
        config = self.home / ".config/zed"
        scripts = self.home / "scripts"
        config.mkdir(parents=True)
        scripts.mkdir()
        (config / "other.json").write_text("personal preferences")
        (scripts / "personal.sh").write_text("personal script")
        result = self.run_link("bash", "zed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((config / "other.json").read_text(), "personal preferences")
        self.assertEqual((scripts / "personal.sh").read_text(), "personal script")
        self.assertTrue((config / "settings.json").is_symlink())
        self.assertTrue((scripts / "a script.sh").is_symlink())

    def test_existing_relative_and_folded_stow_links_are_preserved(self):
        relative = os.path.relpath(self.repo / "bash/.bashrc", self.home)
        (self.home / ".bashrc").symlink_to(relative)
        (self.home / "scripts").symlink_to(self.repo / "bash/scripts")
        (self.home / ".config").symlink_to(self.repo / "zed/.config")
        result = self.run_link("bash", "zed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(self.home / ".bashrc"), relative)
        self.assertEqual(os.readlink(self.home / "scripts"), str(self.repo / "bash/scripts"))
        self.assertEqual(os.readlink(self.home / ".config"), str(self.repo / "zed/.config"))
        self.assertTrue((self.home / ".bash_aliases").is_symlink())

    @unittest.skipUnless(shutil.which("stow"), "GNU Stow is not installed")
    def test_real_stow_links_are_preserved(self):
        subprocess.run(
            ["stow", "--dir", str(self.repo), "--target", str(self.home), "bash", "zed"],
            check=True,
            capture_output=True,
            text=True,
        )
        links = {
            path: os.readlink(path)
            for path in (self.home / ".bashrc", self.home / "scripts", self.home / ".config")
        }
        result = self.run_link("bash", "zed")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({path: os.readlink(path) for path in links}, links)

    def test_file_conflict_stops_before_creating_any_links(self):
        target = self.home / ".bashrc"
        target.write_text("personal settings")
        result = self.run_link("bash", "zed")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Conflicting file:", result.stderr)
        self.assertEqual(target.read_text(), "personal settings")
        self.assertFalse((self.home / ".bash_aliases").exists())
        self.assertFalse((self.home / ".config").exists())

    def test_directory_conflict_is_preserved(self):
        target = self.home / ".config"
        target.write_text("personal data")
        result = self.run_link("bash", "zed")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected a directory:", result.stderr)
        self.assertEqual(target.read_text(), "personal data")
        self.assertFalse((self.home / ".bashrc").exists())

    def test_different_or_broken_symlink_is_preserved(self):
        for destination in (self.root / "elsewhere", self.root / "missing"):
            with self.subTest(destination=destination):
                if destination.name == "elsewhere":
                    destination.mkdir()
                target = self.home / ".config"
                target.symlink_to(destination)
                result = self.run_link("zed")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Conflicting symlink:", result.stderr)
                self.assertEqual(os.readlink(target), str(destination))
                if destination.exists():
                    self.assertEqual(list(destination.iterdir()), [])
                target.unlink()

    def test_unknown_package_is_rejected(self):
        result = self.run_link("sublime")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown package:", result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
