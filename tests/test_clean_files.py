import errno
import os
import pathlib
import pty
import subprocess
import tempfile
import unittest


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "clean_files.sh"


class CleanFilesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.work = self.root / "work"
        self.bin = self.root / "bin"
        self.work.mkdir()
        self.bin.mkdir()
        self.candidate = self.work / "- candidate.txt"
        self.candidate.write_text("example text\n")
        self.outside = self.root / "outside.txt"
        self.outside.write_text("outside\n")
        self.env = os.environ.copy()
        self.env.update(PATH=f"{self.bin}:/usr/bin:/bin", OUTSIDE=str(self.outside))
        self.make_command(
            "file",
            '#!/bin/sh\n[ "${FAIL_MIME:-0}" = 0 ] || exit 1\n'
            "printf 'text/plain\\n'\n",
        )
        self.make_command(
            "batcat",
            """#!/bin/sh
[ "${FAIL_PREVIEW:-0}" = 0 ] || exit 1
for arg do last=$arg; done
if [ "${SWAP_PREVIEW:-0}" = 1 ]; then
    mv -- "$last" "$last.saved"
    ln -s -- "$OUTSIDE" "$last"
fi
printf 'preview\\n'
""",
        )
        self.make_command("less", '#!/bin/sh\nexit "${FAIL_LESS:-0}"\n')

    def make_command(self, name, content):
        path = self.bin / name
        path.write_text(content)
        path.chmod(0o755)

    def run_interactive(self, response, **env):
        master, slave = pty.openpty()
        process = subprocess.Popen(
            [str(SCRIPT)],
            cwd=self.work,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env={**self.env, **env},
        )
        os.close(slave)
        try:
            if response:
                os.write(master, response)
            code = process.wait(timeout=10)
            output = bytearray()
            while True:
                try:
                    chunk = os.read(master, 65536)
                except OSError as error:
                    if error.errno == errno.EIO:
                        break
                    raise
                if not chunk:
                    break
                output.extend(chunk)
            return code, output.decode(errors="replace")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            os.close(master)

    def test_confirmed_deletion_skips_symlinks(self):
        link = self.work / "link.txt"
        link.symlink_to(self.outside)
        code, output = self.run_interactive(b"d\n")
        self.assertEqual(code, 0, output)
        self.assertFalse(self.candidate.exists())
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.outside.read_text(), "outside\n")
        self.assertIn("Deleted.", output)

    def test_keep_and_quit_preserve_file(self):
        for choice in (b"k\n", b"q\n"):
            with self.subTest(choice=choice):
                code, output = self.run_interactive(choice)
                self.assertEqual(code, 0, output)
                self.assertTrue(self.candidate.exists())

    def test_more_requires_confirmation(self):
        code, output = self.run_interactive(b"m\nn\n")
        self.assertEqual(code, 0, output)
        self.assertTrue(self.candidate.exists())

    def test_more_then_confirm_deletes(self):
        code, output = self.run_interactive(b"m\ny\n")
        self.assertEqual(code, 0, output)
        self.assertFalse(self.candidate.exists())

    def test_failed_delete_is_not_reported_as_success(self):
        self.make_command("rm", "#!/bin/sh\nexit 1\n")
        code, output = self.run_interactive(b"d\n")
        self.assertNotEqual(code, 0)
        self.assertTrue(self.candidate.exists())
        self.assertIn("Could not delete:", output)
        self.assertNotIn("Deleted.", output)

    def test_failed_preview_or_pager_never_deletes(self):
        for response, env in (
            (b"", {"FAIL_MIME": "1"}),
            (b"", {"FAIL_PREVIEW": "1"}),
            (b"m\n", {"FAIL_LESS": "1"}),
        ):
            with self.subTest(env=env):
                code, output = self.run_interactive(response, **env)
                self.assertNotEqual(code, 0, output)
                self.assertTrue(self.candidate.exists())

    def test_file_replaced_by_symlink_is_not_deleted(self):
        code, output = self.run_interactive(b"d\n", SWAP_PREVIEW="1")
        self.assertNotEqual(code, 0, output)
        self.assertTrue(self.candidate.is_symlink())
        self.assertEqual(self.outside.read_text(), "outside\n")

    def test_noninteractive_input_is_refused(self):
        result = subprocess.run(
            [str(SCRIPT)],
            cwd=self.work,
            input="d\n",
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.candidate.exists())
        self.assertIn("interactive terminal", result.stderr)

    def test_end_of_input_preserves_file(self):
        code, output = self.run_interactive(b"\x04")
        self.assertNotEqual(code, 0)
        self.assertTrue(self.candidate.exists())
        self.assertIn("Input ended", output)


if __name__ == "__main__":
    unittest.main()
