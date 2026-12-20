import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.tmp = self.root / "tmp"
        self.tmp.mkdir()
        self.release = self.root / "os-release"
        self.release.write_text('ID=ubuntu\nID_LIKE=debian\n')
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        self.script = self.scripts / "update.sh"
        self.script.write_text(
            (ROOT / "bash/scripts/update.sh")
            .read_text()
            .replace("/etc/os-release", str(self.release))
        )
        (self.scripts / "discordUpdate.sh").write_bytes(
            (ROOT / "bash/scripts/discordUpdate.sh").read_bytes()
        )
        self.log = self.root / "commands"
        for name in ("bash", "dirname", "mktemp", "rm"):
            (self.bin / name).symlink_to(
                subprocess.run(
                    ["/bin/sh", "-c", 'command -v "$1"', "sh", name],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip()
            )
        self.make_script(
            "sudo",
            '#!/bin/sh\nprintf "sudo %s\\n" "$*" >> "$TEST_LOG"\nexec "$@"\n',
        )
        self.make_command("apt-get")
        self.make_command("dnf")

    def make_script(self, name, content):
        path = self.bin / name
        path.write_text(content)
        path.chmod(0o755)

    def make_command(self, name):
        self.make_script(
            name,
            f"""#!/bin/sh
printf '{name} %s\\n' "$*" >> "$TEST_LOG"
if [ "${{FAIL_COMMAND:-}}" = "{name} $*" ]; then exit 9; fi
""",
        )

    def add_dpkg_query(self):
        self.make_script(
            "dpkg-query",
            """#!/bin/sh
printf 'dpkg-query %s\\n' "$*" >> "$TEST_LOG"
if [ "${TEST_QUERY_EXIT:-0}" -ne 0 ]; then exit "$TEST_QUERY_EXIT"; fi
printf '%s' "${TEST_DISCORD_STATUS:-installed}"
""",
        )

    def add_flatpak(self):
        self.make_script(
            "flatpak",
            """#!/bin/sh
printf 'flatpak %s\\n' "$*" >> "$TEST_LOG"
if [ "${FAIL_COMMAND:-}" = "flatpak $*" ]; then exit 9; fi
if [ "$1" = list ] && [ "${TEST_DISCORD_FLATPAK:-0}" = 1 ]; then
    printf '%s\\n' com.discordapp.Discord
fi
""",
        )

    def run_update(self, **env):
        return subprocess.run(
            ["/bin/sh", str(self.script)],
            env={
                **os.environ,
                "HOME": str(self.home),
                "PATH": str(self.bin),
                "TMPDIR": str(self.tmp),
                "TEST_LOG": str(self.log),
                **env,
            },
            capture_output=True,
            text=True,
            check=False,
        )

    def commands(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_ubuntu_uses_apt_and_skips_missing_optional_tools(self):
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("apt-get update", self.commands())
        self.assertIn("apt-get dist-upgrade", self.commands())
        self.assertFalse(any(line.startswith("dnf ") for line in self.commands()))
        self.assertIn("Skipping Rust toolchain", result.stdout)
        self.assertIn("Skipping Discord Debian package", result.stdout)

    def test_fedora_uses_dnf_even_when_apt_exists(self):
        self.release.write_text('ID=fedora\nID_LIKE="rhel debian"\n')
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dnf upgrade --refresh", self.commands())
        self.assertFalse(any(line.startswith("apt-get ") for line in self.commands()))
        self.assertIn("Discord RPM updates", result.stdout)

    def test_rust_cargo_and_installed_debian_discord_are_updated(self):
        self.add_dpkg_query()
        for name in ("rustup", "cargo", "cargo-install-update", "curl", "dpkg"):
            self.make_command(name)
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stderr)
        commands = self.commands()
        self.assertIn("rustup update stable", commands)
        self.assertIn("cargo install-update -ag", commands)
        self.assertTrue(any(line.startswith("curl ") for line in commands))
        self.assertTrue(any(line.startswith("dpkg -i -- ") for line in commands))
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_absent_discord_does_not_run_downloader(self):
        self.add_dpkg_query()
        self.make_command("curl")
        self.make_command("dpkg")
        result = self.run_update(TEST_QUERY_EXIT="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not installed", result.stdout)
        self.assertFalse(any(line.startswith("curl ") for line in self.commands()))

    def test_installed_discord_requires_downloader_dependencies(self):
        self.add_dpkg_query()
        result = self.run_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("curl is unavailable", result.stderr)

    def test_discord_download_failure_stops_before_install(self):
        self.add_dpkg_query()
        self.make_command("curl")
        self.make_command("dpkg")
        self.make_script(
            "curl", '#!/bin/sh\nprintf "curl failed\\n" >> "$TEST_LOG"\nexit 9\n'
        )
        result = self.run_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Failed: Updating the Discord Debian package", result.stderr)
        self.assertFalse(any(line.startswith("dpkg ") for line in self.commands()))
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_discord_query_failure_is_reported(self):
        self.add_dpkg_query()
        result = self.run_update(TEST_QUERY_EXIT="2")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Failed to inspect the Discord Debian package", result.stderr)

    def test_discord_flatpak_is_updated_only_if_installed(self):
        self.release.write_text("ID=fedora\n")
        self.add_flatpak()
        result = self.run_update(TEST_DISCORD_FLATPAK="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("flatpak update com.discordapp.Discord", self.commands())

    def test_flatpak_query_failure_is_reported(self):
        self.release.write_text("ID=fedora\n")
        self.add_flatpak()
        result = self.run_update(FAIL_COMMAND="flatpak list --app --columns=application")
        self.assertEqual(result.returncode, 9)
        self.assertIn("Failed to inspect installed Flatpak applications", result.stderr)

    def test_flatpak_update_failure_is_reported(self):
        self.release.write_text("ID=fedora\n")
        self.add_flatpak()
        result = self.run_update(
            TEST_DISCORD_FLATPAK="1", FAIL_COMMAND="flatpak update com.discordapp.Discord"
        )
        self.assertEqual(result.returncode, 9)
        self.assertIn("Failed: Updating the Discord Flatpak", result.stderr)

    def test_rust_failure_stops_later_steps(self):
        self.make_command("rustup")
        self.add_dpkg_query()
        result = self.run_update(FAIL_COMMAND="rustup update stable")
        self.assertEqual(result.returncode, 9)
        self.assertIn("Failed: Updating the stable Rust toolchain", result.stderr)
        self.assertFalse(any(line.startswith("dpkg-query ") for line in self.commands()))

    def test_system_update_failure_stops_later_steps(self):
        self.make_command("rustup")
        result = self.run_update(FAIL_COMMAND="apt-get update")
        self.assertEqual(result.returncode, 9)
        self.assertIn("Failed: Refreshing apt package lists", result.stderr)
        self.assertNotIn("apt-get dist-upgrade", self.commands())
        self.assertFalse(any(line.startswith("rustup ") for line in self.commands()))

    def test_missing_selected_manager_or_sudo_fails(self):
        (self.bin / "apt-get").unlink()
        result = self.run_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("apt-get is unavailable", result.stderr)
        self.assertEqual(self.commands(), [])
        (self.bin / "sudo").unlink()
        result = self.run_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sudo is unavailable", result.stderr)

    def test_ambiguous_unknown_distribution_fails_safely(self):
        self.release.write_text("ID=unknown\n")
        result = self.run_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot choose between apt and dnf", result.stderr)
        self.assertEqual(self.commands(), [])

    def test_derivative_uses_id_like(self):
        self.release.write_text('ID=other\nID_LIKE="rhel fedora"\n')
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dnf upgrade --refresh", self.commands())

    def test_unrecognized_distribution_uses_only_available_manager(self):
        self.release.write_text("ID=unknown\n")
        (self.bin / "dnf").unlink()
        result = self.run_update()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("apt-get dist-upgrade", self.commands())

    def test_missing_os_release_fails_before_updates(self):
        self.release.unlink()
        result = self.run_update()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot determine the operating system", result.stderr)
        self.assertEqual(self.commands(), [])


if __name__ == "__main__":
    unittest.main()
