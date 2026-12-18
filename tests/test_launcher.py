"""Tests for the Linux launcher and its environment check."""

from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_SH = PROJECT_ROOT / "run.sh"


class LauncherTests(unittest.TestCase):
    def make_clean_env(self, temp_dir: Path, with_display: bool = True) -> dict[str, str]:
        """Build a small environment with temporary home/config directories."""

        for name in ("home", "config", "cache", "data", "state", "runtime", "tmp", "work"):
            directory = temp_dir / name
            directory.mkdir()
        os.chmod(temp_dir / "runtime", 0o700)
        env = {
            "HOME": str(temp_dir / "home"),
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "XDG_CONFIG_HOME": str(temp_dir / "config"),
            "XDG_CACHE_HOME": str(temp_dir / "cache"),
            "XDG_DATA_HOME": str(temp_dir / "data"),
            "XDG_STATE_HOME": str(temp_dir / "state"),
            "XDG_RUNTIME_DIR": str(temp_dir / "runtime"),
            "TMPDIR": str(temp_dir / "tmp"),
        }
        if with_display:
            if os.environ.get("DISPLAY"):
                env["DISPLAY"] = os.environ["DISPLAY"]
            # This host's X display needs its authority file. Preserve only the
            # credentials needed to use the requested test display.
            if os.environ.get("XAUTHORITY"):
                env["XAUTHORITY"] = os.environ["XAUTHORITY"]
        return env

    @staticmethod
    def files_under(directory: Path) -> list[str]:
        return sorted(
            str(path.relative_to(directory))
            for path in directory.rglob("*")
            if path.is_file() or path.is_symlink()
        )

    def run_launcher(
        self, args: list[str], cwd: Path, env: dict[str, str], timeout: int = 30
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(RUN_SH), *args],
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def test_launcher_is_executable_and_valid_shell(self) -> None:
        self.assertTrue(RUN_SH.is_file(), f"Missing launcher: {RUN_SH}")
        mode = RUN_SH.stat().st_mode
        self.assertTrue(mode & stat.S_IXUSR, "run.sh is not executable")
        self.assertTrue(mode & stat.S_IXGRP, "run.sh is not executable by group")
        self.assertTrue(mode & stat.S_IXOTH, "run.sh is not executable by others")
        with RUN_SH.open(encoding="utf-8") as handle:
            self.assertEqual(handle.readline().strip(), "#!/bin/sh")
        syntax = subprocess.run(
            ["sh", "-n", str(RUN_SH)], capture_output=True, text=True, check=False
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        self.assertEqual(syntax.stderr, "")

    def test_check_succeeds_in_clean_environment_from_another_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-launcher-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            if not env.get("DISPLAY"):
                self.skipTest("No DISPLAY is available for the launcher check")

            result = self.run_launcher(["--check"], temp_dir / "work", env)
            self.assertEqual(
                result.returncode,
                0,
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
            )
            self.assertIn("Python: OK (", result.stdout)
            self.assertIn("Tkinter: OK (Tk ", result.stdout)
            self.assertIn("Display: OK (", result.stdout)
            self.assertIn("Result: ready", result.stdout)
            self.assertEqual(result.stderr, "")
            self.assertEqual(
                self.files_under(temp_dir),
                [],
                "Environment check wrote files into the temporary home/config dirs",
            )

    def test_check_fails_clearly_when_display_is_unset(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-launcher-nodisplay-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir, with_display=False)
            self.assertNotIn("DISPLAY", env)

            result = self.run_launcher(["--check"], temp_dir / "work", env)
            combined = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, combined)
            self.assertIn("Python: OK", result.stdout)
            self.assertIn("Tkinter: OK", result.stdout)
            self.assertIn("Display: not available", result.stdout)
            self.assertIn("DISPLAY is not set", result.stdout)
            self.assertIn("Result: not ready", result.stdout)
            self.assertEqual(self.files_under(temp_dir), [])

    def test_normal_launch_without_display_shows_clear_message(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-launcher-nodisplay-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir, with_display=False)

            result = self.run_launcher([], temp_dir / "work", env, timeout=15)
            combined = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, combined)
            self.assertIn(
                "Mental Health Check needs a graphical display. "
                "Start it from your desktop session.",
                combined,
            )
            self.assertNotIn("Traceback", combined)
            self.assertEqual(self.files_under(temp_dir), [])

    def test_normal_launch_stays_running_under_available_display(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-launcher-run-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            if not env.get("DISPLAY"):
                self.skipTest("No DISPLAY is available for the launcher smoke test")

            check = self.run_launcher(["--check"], temp_dir / "work", env)
            if check.returncode != 0:
                self.skipTest(
                    "Tk display is not usable for the launcher smoke test: "
                    f"{(check.stdout + check.stderr).strip()}"
                )

            process = subprocess.Popen(
                [str(RUN_SH)],
                cwd=str(temp_dir / "work"),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            output = ""
            error = ""
            try:
                # Let the Tk main loop start. A healthy launch keeps running
                # until we terminate it; a crash would exit early with a traceback.
                time.sleep(1.5)
                if process.poll() is not None:
                    output, error = process.communicate(timeout=5)
                    self.fail(
                        f"Launcher exited early with code {process.returncode}.\n"
                        f"stdout:\n{output}\nstderr:\n{error}"
                    )
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        output, error = process.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        output, error = process.communicate(timeout=5)

            self.assertNotIn("Traceback", output + error)
            self.assertNotIn("Exception", output + error)
            self.assertNotIn("Error", output + error)


if __name__ == "__main__":
    unittest.main()
