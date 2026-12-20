import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class SharedBashTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = pathlib.Path(self.temp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        (self.home / ".bash_aliases").write_bytes((ROOT / "bash/.bash_aliases").read_bytes())

    def shell(self):
        env = {**os.environ, "HOME": str(self.home), "PATH": str(self.bin)}
        env.pop("BASH_ENV", None)
        env.pop("ENV", None)
        return subprocess.run(
            [
                "/bin/bash",
                "--noprofile",
                "--norc",
                "-ic",
                'HISTSIZE=4242; source "$1"; alias update; alias e; '
                'declare -F _vim_with_fuzzy; printf "history=%s\\n" "$HISTSIZE"',
                "bash",
                str(ROOT / "bash/.bash_shared"),
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_shared_shell_works_without_fasd_and_preserves_history(self):
        result = self.shell()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('bash/scripts/update.sh', result.stdout)
        self.assertIn("alias e='zed'", result.stdout)
        self.assertIn("_vim_with_fuzzy", result.stdout)
        self.assertIn("history=4242", result.stdout)
        self.assertNotIn("fasd: command not found", result.stderr)

    def test_fasd_aliases_are_used_when_initialization_is_available(self):
        fasd = self.bin / "fasd"
        fasd.write_text("#!/bin/sh\nprintf 'f() { :; }\\na() { :; }\\n'\n")
        fasd.chmod(0o755)
        result = self.shell()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("alias e='f -e zed'", result.stdout)

    def test_existing_bashrc_loads_shared_config_without_optional_commands(self):
        (self.bin / "readlink").symlink_to("/usr/bin/readlink")
        (self.home / ".bashrc").symlink_to(ROOT / "bash/.bashrc")
        env = {**os.environ, "HOME": str(self.home), "PATH": str(self.bin), "TERM": "dumb"}
        env.pop("BASH_ENV", None)
        env.pop("ENV", None)
        result = subprocess.run(
            [
                "/bin/bash",
                "--noprofile",
                "--rcfile",
                str(self.home / ".bashrc"),
                "-ic",
                "alias update; alias e; declare -F _vim_with_fuzzy",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("bash/scripts/update.sh", result.stdout)
        self.assertIn("alias e='zed'", result.stdout)
        self.assertNotIn("command not found", result.stderr)

    def test_shared_shell_adds_existing_cargo_path_once(self):
        cargo = self.home / ".cargo/bin"
        cargo.mkdir(parents=True)
        env = {**os.environ, "HOME": str(self.home), "PATH": str(self.bin)}
        env.pop("BASH_ENV", None)
        env.pop("ENV", None)
        result = subprocess.run(
            [
                "/bin/bash",
                "--noprofile",
                "--norc",
                "-ic",
                'source "$1"; source "$1"; printf "%s\\n" "$PATH"',
                "bash",
                str(ROOT / "bash/.bash_shared"),
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip().split(":").count(str(cargo)), 1)

    def test_fuzzy_vim_keeps_normal_arguments(self):
        vim = self.bin / "vim"
        vim.write_text('#!/bin/sh\nprintf "%s\\n" "$#" "$@" > "$TEST_VIM_LOG"\n')
        vim.chmod(0o755)
        env = {
            **os.environ,
            "HOME": str(self.home),
            "PATH": str(self.bin),
            "TEST_VIM_LOG": str(self.home / "vim-log"),
        }
        env.pop("BASH_ENV", None)
        env.pop("ENV", None)
        for args in ([], ["one", "two"], ["-R"], ["+10"], [""]):
            with self.subTest(args=args):
                result = subprocess.run(
                    [
                        "/bin/bash",
                        "--noprofile",
                        "--norc",
                        "-ic",
                        'source "$1"; shift; _vim_with_fuzzy "$@"',
                        "bash",
                        str(ROOT / "bash/.bash_shared"),
                        *args,
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    (self.home / "vim-log").read_text().splitlines(),
                    [str(len(args)), *args],
                )


if __name__ == "__main__":
    unittest.main()
