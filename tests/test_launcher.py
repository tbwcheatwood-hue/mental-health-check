"""Tests for the Linux launcher and its environment check."""

from __future__ import annotations

import os
import shlex
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUN_SH = PROJECT_ROOT / "run.sh"
INSTALL_SH = PROJECT_ROOT / "install.sh"


class LauncherTests(unittest.TestCase):
    def make_clean_env(self, temp_dir: Path, with_display: bool = True) -> dict[str, str]:
        """Build a small environment with temporary home/config directories."""

        for name in ("home", "config", "cache", "data", "state", "runtime", "tmp", "work"):
            directory = temp_dir / name
            directory.mkdir(exist_ok=True)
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

    def run_module(
        self, args: list[str], env: dict[str, str], timeout: int = 30
    ) -> subprocess.CompletedProcess[str]:
        module_env = dict(env)
        module_env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, "-m", "mental_health_check", *args],
            cwd=str(PROJECT_ROOT),
            env=module_env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def test_launcher_is_executable_and_valid_shell(self) -> None:
        for script in (RUN_SH, INSTALL_SH):
            with self.subTest(script=script.name):
                self.assertTrue(script.is_file(), f"Missing script: {script}")
                mode = script.stat().st_mode
                self.assertTrue(mode & stat.S_IXUSR, f"{script.name} is not executable")
                self.assertTrue(mode & stat.S_IXGRP, f"{script.name} is not executable by group")
                self.assertTrue(mode & stat.S_IXOTH, f"{script.name} is not executable by others")
                with script.open(encoding="utf-8") as handle:
                    self.assertEqual(handle.readline().strip(), "#!/usr/bin/env bash")
                syntax = subprocess.run(
                    ["bash", "-n", str(script)], capture_output=True, text=True, check=False
                )
                self.assertEqual(syntax.returncode, 0, syntax.stderr)
                self.assertEqual(syntax.stderr, "")
                self.assertIn("set -euo pipefail", script.read_text(encoding="utf-8").splitlines())

    def test_help_and_invalid_options_exit_with_usage(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-launcher-args-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            help_result = self.run_launcher(["--help"], temp_dir / "work", env)
            self.assertEqual(help_result.returncode, 0, help_result.stderr)
            self.assertIn("Usage:", help_result.stdout)

            bad_option = self.run_launcher(["--bogus"], temp_dir / "work", env)
            self.assertEqual(bad_option.returncode, 2)
            self.assertIn("Usage:", bad_option.stderr)

            extra_arg = self.run_launcher(["--check", "extra"], temp_dir / "work", env)
            self.assertEqual(extra_arg.returncode, 2)
            self.assertIn("Usage:", extra_arg.stderr)

            module_help = self.run_module(["--help"], env)
            self.assertEqual(module_help.returncode, 0, module_help.stderr)
            self.assertIn("Usage:", module_help.stdout)
            module_bad = self.run_module(["--bogus"], env)
            self.assertEqual(module_bad.returncode, 2)
            self.assertIn("Usage:", module_bad.stderr)
            self.assertEqual(self.files_under(temp_dir), [])

    def test_module_check_matches_launcher_and_reports_wrong_display(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-module-check-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir, with_display=False)
            no_display = self.run_module(["--check"], env)
            combined = no_display.stdout + no_display.stderr
            self.assertNotEqual(no_display.returncode, 0, combined)
            self.assertIn("Python: OK", no_display.stdout)
            self.assertIn("Tkinter: OK", no_display.stdout)
            self.assertIn("Display: not available", no_display.stdout)
            self.assertIn("DISPLAY is not set", no_display.stdout)
            self.assertIn("Result: not ready", no_display.stdout)
            self.assertNotIn("Traceback", combined)

            wayland_env = dict(env)
            wayland_env["WAYLAND_DISPLAY"] = "wayland-0"
            wayland = self.run_module(["--check"], wayland_env)
            self.assertNotEqual(wayland.returncode, 0)
            self.assertIn("WAYLAND_DISPLAY is set", wayland.stdout)
            self.assertIn("X11 or XWayland", wayland.stdout)

            broken_env = dict(env)
            broken_env["DISPLAY"] = ":98765"
            broken = self.run_module(["--check"], broken_env)
            self.assertNotEqual(broken.returncode, 0)
            self.assertIn("Display: not available", broken.stdout)
            self.assertIn("Result: not ready", broken.stdout)
            self.assertNotIn("Traceback", broken.stdout + broken.stderr)

            good_env = self.make_clean_env(temp_dir, with_display=True)
            if good_env.get("DISPLAY"):
                ready = self.run_module(["--check"], good_env)
                if ready.returncode == 0:
                    self.assertIn("Display: OK", ready.stdout)
                    self.assertIn("Result: ready", ready.stdout)
                    self.assertEqual(ready.stderr, "")
            self.assertEqual(self.files_under(temp_dir), [])

    def test_module_launch_without_display_has_clear_error(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-module-nodisplay-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir, with_display=False)
            result = self.run_module([], env, timeout=15)
            combined = result.stdout + result.stderr
            self.assertNotEqual(result.returncode, 0, combined)
            self.assertIn(
                "Mental Health Check needs a graphical display. "
                "Start it from your desktop session.",
                combined,
            )
            self.assertIn("DISPLAY is not set", combined)
            self.assertNotIn("Traceback", combined)
            self.assertEqual(self.files_under(temp_dir), [])

            wayland_env = dict(env)
            wayland_env["WAYLAND_DISPLAY"] = "wayland-0"
            wayland_result = self.run_module([], wayland_env, timeout=15)
            wayland_combined = wayland_result.stdout + wayland_result.stderr
            self.assertNotEqual(wayland_result.returncode, 0, wayland_combined)
            self.assertIn("Mental Health Check needs a graphical display", wayland_combined)
            self.assertIn("WAYLAND_DISPLAY is set", wayland_combined)
            self.assertIn("X11 or XWayland", wayland_combined)
            self.assertNotIn("Traceback", wayland_combined)
            self.assertEqual(self.files_under(temp_dir), [])

    def test_missing_python_unsupported_version_and_missing_tkinter_are_clear(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-launcher-prereqs-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            missing_env = dict(env)
            missing_env["PYTHON"] = str(temp_dir / "definitely-not-python")
            missing = self.run_launcher(["--check"], temp_dir / "work", missing_env)
            self.assertEqual(missing.returncode, 1)
            self.assertIn("python3 was not found", missing.stderr)
            self.assertNotIn("Traceback", missing.stdout + missing.stderr)

            old_python = temp_dir / "work" / "old-python"
            old_python.write_text(
                "#!/bin/sh\n"
                "if [ \"${1:-}\" = \"-c\" ]; then\n"
                "  case \"${2:-}\" in\n"
                "    *version_info*) exit 1 ;;\n"
                "    *platform.python_version*) printf '3.9.18\\n'; exit 0 ;;\n"
                "  esac\n"
                "fi\n"
                "exit 1\n",
                encoding="utf-8",
            )
            old_python.chmod(0o755)
            old_env = dict(env)
            old_env["PYTHON"] = str(old_python)
            old = self.run_launcher(["--check"], temp_dir / "work", old_env)
            self.assertEqual(old.returncode, 1)
            self.assertIn("Python 3.10 or newer is required", old.stderr)
            self.assertIn("3.9.18", old.stderr)
            self.assertNotIn("Traceback", old.stdout + old.stderr)

            no_tk = temp_dir / "work" / "no-tk-python"
            no_tk.write_text(
                "#!/bin/sh\n"
                "if [ \"${1:-}\" = \"-c\" ]; then\n"
                "  case \"${2:-}\" in\n"
                "    *tkinter*) exit 1 ;;\n"
                "    *version_info*) exit 0 ;;\n"
                "  esac\n"
                "fi\n"
                "exit 1\n",
                encoding="utf-8",
            )
            no_tk.chmod(0o755)
            no_tk_env = dict(env)
            no_tk_env["PYTHON"] = str(no_tk)
            no_tk_result = self.run_launcher(["--check"], temp_dir / "work", no_tk_env)
            self.assertEqual(no_tk_result.returncode, 1)
            self.assertIn("tkinter is not available", no_tk_result.stderr)
            self.assertNotIn("Traceback", no_tk_result.stdout + no_tk_result.stderr)
            self.assertEqual(set(self.files_under(temp_dir)), {"work/old-python", "work/no-tk-python"})

    def test_installer_rejects_missing_source_files(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-install-missing-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            fake_source = temp_dir / "work" / "source"
            fake_source.mkdir()
            copied = fake_source / "install.sh"
            copied.write_bytes(INSTALL_SH.read_bytes())
            copied.chmod(0o755)
            env["PREFIX"] = str(temp_dir / "prefix")
            result = subprocess.run(
                [str(copied)],
                cwd=str(temp_dir / "work"),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("missing install file", result.stderr)
            self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_installer_handles_quoted_prefix_and_wrapper_runs_check(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-install-quote-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            prefix = temp_dir / "prefix 'quoted' space"
            env["PREFIX"] = str(prefix)
            install = subprocess.run(
                [str(INSTALL_SH)],
                cwd=str(temp_dir / "work"),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
            wrapper = prefix / "bin" / "mental-health-check"
            self.assertTrue(wrapper.is_file())
            check = subprocess.run(
                [str(wrapper), "--check"],
                cwd=str(temp_dir / "work"),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            combined = check.stdout + check.stderr
            self.assertNotIn("Traceback", combined)
            if check.returncode == 0:
                self.assertIn("Result: ready", check.stdout)
            else:
                self.assertIn("Display: not available", check.stdout)
            self.assertTrue((prefix / "share" / "applications" / "mental-health-check.desktop").is_file())

    def test_relative_python_override_still_works_from_another_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-relative-python-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            relative_python = temp_dir / "work" / "rel-python"
            relative_python.write_text(
                "#!/bin/sh\nexec " + shlex.quote(sys.executable) + ' "$@"\n',
                encoding="utf-8",
            )
            relative_python.chmod(0o755)
            env["PYTHON"] = "./rel-python"
            result = self.run_launcher(["--check"], temp_dir / "work", env)
            combined = result.stdout + result.stderr
            self.assertNotIn("python3 was not found", combined)
            self.assertIn("Python: OK", result.stdout)
            self.assertNotIn("Traceback", combined)

    def test_installer_resolves_relative_prefix_to_an_absolute_desktop_path(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-relative-prefix-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            env["PREFIX"] = "relative prefix"
            work = temp_dir / "work"
            install = subprocess.run(
                [str(INSTALL_SH)],
                cwd=str(work),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
            prefix = work / "relative prefix"
            self.assertTrue((prefix / "bin" / "mental-health-check").is_file())
            desktop = (prefix / "share" / "applications" / "mental-health-check.desktop").read_text(encoding="utf-8")
            path_line = next(line for line in desktop.splitlines() if line.startswith("Path="))
            expected_dir = prefix.resolve() / "share" / "mental-health-check"
            self.assertEqual(path_line, f"Path={expected_dir}")
            self.assertNotIn("Path=relative", desktop)

    def test_installer_copies_modular_app_without_forbidden_files(self) -> None:
        with tempfile.TemporaryDirectory(prefix="mhc-install-") as raw:
            temp_dir = Path(raw)
            env = self.make_clean_env(temp_dir)
            prefix = temp_dir / "prefix with space"
            env["PREFIX"] = str(prefix)
            install = subprocess.run(
                [str(INSTALL_SH)],
                cwd=str(temp_dir / "work"),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
            data_dir = prefix / "share" / "mental-health-check"
            for relative in (
                "run.sh",
                "README.md",
                "mental_health_check/__main__.py",
                "mental_health_check/ui/__init__.py",
                "mental_health_check/data/dsm_schemas.json",
                "mental_health_check/data/cross_cutting.json",
                "docs/SOURCES.md",
                "docs/PRIVACY_REVIEW.md",
            ):
                self.assertTrue((data_dir / relative).is_file(), f"Missing installed file: {relative}")
            installed_files = list(prefix.rglob("*"))
            self.assertFalse(any(p.suffix.lower() == ".pdf" for p in installed_files))
            self.assertFalse(any(p.name == ".cloud-attachments" for p in installed_files))
            self.assertFalse(any(p.name == "__pycache__" for p in installed_files))
            self.assertFalse(any(p.suffix in (".pyc", ".pyo") for p in installed_files))
            self.assertFalse((data_dir / "tests").exists())

            wrapper = prefix / "bin" / "mental-health-check"
            self.assertTrue(wrapper.is_file())
            self.assertTrue(wrapper.stat().st_mode & stat.S_IXUSR)
            menu_entry = prefix / "share" / "applications" / "mental-health-check.desktop"
            desktop_text = menu_entry.read_text(encoding="utf-8")
            self.assertIn(f'Exec="{wrapper}"', desktop_text)
            self.assertIn(f"Path={data_dir}", desktop_text)

            check = subprocess.run(
                [str(wrapper), "--check"],
                cwd=str(temp_dir / "work"),
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if check.returncode == 0:
                self.assertIn("Result: ready", check.stdout)
            else:
                self.assertIn("Display:", check.stdout + check.stderr)
            self.assertNotIn("Traceback", check.stdout + check.stderr)
            self.assertFalse(any(data_dir.rglob("__pycache__")))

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
