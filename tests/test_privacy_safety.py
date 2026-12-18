"""Independent privacy and safety checks for Mental Health Check.

These tests drive the real Tk application and inspect the shipped package. They
do not use test-only hooks inside the app. UI tests skip only when Tk cannot
connect to a display.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import io
import logging
import os
import re
import socket
import subprocess
import sys
import tempfile
import textwrap
import tkinter as tk
import unittest
import urllib.request
import webbrowser
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = PROJECT_ROOT / "mental_health_check"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mental_health_check.instruments import get_instrument, list_instruments  # noqa: E402
from mental_health_check.screening import (  # noqa: E402
    ABOVE_GUIDANCE,
    ABOVE_STATUS,
    BELOW_GUIDANCE,
    BELOW_STATUS,
    score_answers,
)
from mental_health_check.ui import App, create_app  # noqa: E402

# The v1 package should need only these import roots: standard data types, Tk,
# and its own relative modules. Network, persistence, logging, process launch,
# and AI-client modules are deliberately absent.
ALLOWED_IMPORT_ROOTS = {
    "__future__",
    "collections",
    "dataclasses",
    "tkinter",
    "types",
    "typing",
}
FORBIDDEN_IMPORT_ROOTS = {
    "asyncio",
    "configparser",
    "csv",
    "ctypes",
    "ftplib",
    "http",
    "imaplib",
    "json",
    "logging",
    "multiprocessing",
    "os",
    "pathlib",
    "pickle",
    "plistlib",
    "poplib",
    "requests",
    "shelve",
    "shutil",
    "smtplib",
    "socket",
    "sqlite3",
    "ssl",
    "subprocess",
    "tempfile",
    "urllib",
    "webbrowser",
    "xmlrpc",
}

FORBIDDEN_SUBPACKAGE_IMPORT_ROOTS = {
    "asyncio",
    "ctypes",
    "ftplib",
    "http",
    "imaplib",
    "logging",
    "multiprocessing",
    "pickle",
    "plistlib",
    "poplib",
    "requests",
    "shelve",
    "socket",
    "sqlite3",
    "ssl",
    "subprocess",
    "tempfile",
    "urllib",
    "webbrowser",
    "xmlrpc",
}

FORBIDDEN_CALL_NAMES = {
    "__import__",
    "breakpoint",
    "compile",
    "eval",
    "exec",
    "input",
    "open",
    "print",
}
FORBIDDEN_ATTR_CALLS = {
    "FileHandler",
    "Popen",
    "addHandler",
    "basicConfig",
    "check_call",
    "check_output",
    "connect",
    "create_connection",
    "dump",
    "dumps",
    "getLogger",
    "makedirs",
    "mkdir",
    "open",
    "open_new",
    "open_new_tab",
    "popen",
    "remove",
    "rename",
    "replace",
    "run",
    "save",
    "socket",
    "system",
    "touch",
    "unlink",
    "urlopen",
    "urlretrieve",
    "write",
    "write_bytes",
    "write_text",
    "writelines",
}

AI_TELEMETRY_TOKENS = (
    "anthropic",
    "api key",
    "api_key",
    "google analytics",
    "lm studio",
    "mixpanel",
    "ollama",
    "openai",
    "posthog",
    "segment.io",
    "sentry",
    "telemetry",
)
HEALTH_ADVICE_TOKENS = (
    "antidepressant",
    "dosage",
    "medication",
    "mild",
    "minimal",
    "moderate",
    "prescri",
    "severe",
    "take medicine",
    "treatment plan",
    "you have anxiety",
    "you have depression",
)

URGENT_HELP_PHRASES = (
    "Urgent help",
    "Do not wait for a score.",
    "Neither questionnaire assesses immediate safety.",
    "United States",
    "Call or text 988",
    "For crisis support.",
    "Call 911",
    "For immediate physical danger.",
    "These are U.S. numbers.",
    "Outside the United States, contact your local emergency or crisis service.",
)

WRITE_FLAGS = (
    os.O_WRONLY
    | os.O_RDWR
    | os.O_CREAT
    | os.O_APPEND
    | os.O_TRUNC
)


def package_python_files() -> list[Path]:
    return sorted(PACKAGE_DIR.glob("*.py"))


def package_text() -> str:
    return "\n".join(
        path.read_text(encoding="utf-8") for path in package_python_files()
    )


def non_ai_package_text() -> str:
    return "\n".join(
        path.read_text(encoding="utf-8")
        for path in package_python_files()
        if path.name != "ai_summary.py"
    )


def ai_summary_source() -> str:
    return (PACKAGE_DIR / "ai_summary.py").read_text(encoding="utf-8")


def descendants(widget: tk.Misc) -> list[tk.Misc]:
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(descendants(child))
    return found


class StaticPackageSafetyTests(unittest.TestCase):
    """Source-level checks that do not need a display."""

    def test_package_imports_are_allowlisted_and_exclude_network_persistence(self) -> None:
        observed: dict[str, set[str]] = {}
        for path in package_python_files():
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            roots: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        roots.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    roots.add(node.module.split(".")[0])
            observed[path.name] = roots

        self.assertTrue(observed)
        for filename, roots in observed.items():
            with self.subTest(file=filename):
                if filename == "__main__.py":
                    # The command-line entry point prints environment-check
                    # status and uses os.environ for DISPLAY detection only.
                    forbidden = roots & (FORBIDDEN_IMPORT_ROOTS - {"os"})
                    allowed = roots <= (ALLOWED_IMPORT_ROOTS | {"os", "platform", "sys"})
                elif filename == "ai_summary.py":
                    # Opt-in local-only AI module: network primitives are
                    # reviewed by the dedicated Local AI tests; file/logging/
                    # process imports remain forbidden.
                    ai_roots = {
                        "datetime", "http", "ipaddress", "json", "math", "re", "socket",
                        "threading", "urllib",
                    }
                    forbidden = roots & (FORBIDDEN_IMPORT_ROOTS - ai_roots)
                    allowed = roots <= (ALLOWED_IMPORT_ROOTS | ai_roots)
                else:
                    forbidden = roots & FORBIDDEN_IMPORT_ROOTS
                    allowed = roots <= ALLOWED_IMPORT_ROOTS
                self.assertEqual(
                    forbidden,
                    set(),
                    "network, persistence, logging, process, or AI-capable imports",
                )
                self.assertTrue(allowed, "new import roots need a privacy review")

    def test_all_subpackages_have_no_network_process_or_logging_imports(self) -> None:
        files = sorted(PACKAGE_DIR.rglob("*.py"))
        self.assertTrue(
            any(path.parent != PACKAGE_DIR for path in files),
            "expected subpackage modules to scan",
        )
        for path in files:
            rel = path.relative_to(PACKAGE_DIR).as_posix()
            if rel == "ai_summary.py":
                # Covered by the dedicated Local AI static check below.
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            roots: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        roots.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    roots.add(node.module.split(".")[0])
            with self.subTest(file=rel):
                self.assertEqual(
                    roots & FORBIDDEN_SUBPACKAGE_IMPORT_ROOTS,
                    set(),
                    "network, persistence, logging, or process import in subpackage",
                )

    def test_package_has_no_file_write_network_logging_or_process_calls(self) -> None:
        findings: list[str] = []
        for path in package_python_files():
            if path.name == "ai_summary.py":
                # Covered by the dedicated Local AI static check below.
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                if isinstance(func, ast.Name) and func.id in FORBIDDEN_CALL_NAMES:
                    if func.id == "print" and path.name == "__main__.py":
                        # CLI startup/readiness messages only; the app itself
                        # never prints answers or results.
                        continue
                    findings.append(f"{path.name}:{node.lineno}: {func.id}()")
                elif isinstance(func, ast.Attribute) and func.attr in FORBIDDEN_ATTR_CALLS:
                    findings.append(f"{path.name}:{node.lineno}: .{func.attr}()")
        self.assertEqual(findings, [], "unexpected I/O, logging, network, or process call")

    def test_ai_summary_has_no_file_write_logging_or_process_calls(self) -> None:
        source = ai_summary_source()
        tree = ast.parse(source, filename="ai_summary.py")
        forbidden_imports = {
            "asyncio", "ctypes", "ftplib", "imaplib", "logging",
            "multiprocessing", "os", "pathlib", "pickle", "plistlib", "poplib",
            "requests", "shelve", "shutil", "sqlite3", "ssl", "subprocess",
            "tempfile", "webbrowser", "xmlrpc",
        }
        observed_imports: set[str] = set()
        findings: list[str] = []
        forbidden_names = {"__import__", "breakpoint", "compile", "eval", "exec", "input", "open", "print"}
        forbidden_attrs = {
            "FileHandler", "Popen", "addHandler", "basicConfig", "check_call",
            "check_output", "dump", "getLogger", "makedirs",
            "mkdir", "popen", "remove", "rename", "save", "socket",
            "system", "touch", "unlink", "urlretrieve", "write", "write_bytes",
            "write_text", "writelines",
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    observed_imports.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                observed_imports.add(node.module.split(".")[0])
            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id in forbidden_names:
                    findings.append(f"ai_summary.py:{node.lineno}: {func.id}()")
                elif isinstance(func, ast.Attribute) and func.attr in forbidden_attrs:
                    findings.append(f"ai_summary.py:{node.lineno}: .{func.attr}()")
        self.assertEqual(observed_imports & forbidden_imports, set())
        self.assertEqual(findings, [], "AI module must not write files, log, or launch processes")
        self.assertNotIn("socket.socket(", source)
        # The only .open() call allowed is the reviewed local HTTP opener.
        opener_opens = [
            line.strip() for line in source.splitlines()
            if ".open(" in line
        ]
        self.assertEqual(opener_opens, ["return _get_local_opener().open(request, timeout=timeout)"])

    def test_package_has_no_ai_telemetry_or_health_advice_literals(self) -> None:
        text = non_ai_package_text().lower()
        for token in AI_TELEMETRY_TOKENS + HEALTH_ADVICE_TOKENS:
            with self.subTest(token=token):
                self.assertNotIn(token, text)
        ai_text = ai_summary_source().lower()
        for token in AI_TELEMETRY_TOKENS:
            if token in ("lm studio", "ollama", "openai"):
                # Supported local backend names only; no cloud SDK or key asks.
                continue
            with self.subTest(ai_token=token):
                self.assertNotIn(token, ai_text)
        for token in HEALTH_ADVICE_TOKENS:
            with self.subTest(ai_health_token=token):
                self.assertNotIn(token, ai_text)
        self.assertIn("do not state a final diagnosis", ai_text)
        self.assertNotIn("api key", ai_text)
        self.assertNotIn("api_key", ai_text)
        self.assertNotIn("tel:", text)
        self.assertNotIn("sms:", text)
        self.assertNotIn("mailto:", text)

        # Percent signs may be modulo operators in code, but no user-facing
        # string constant may contain one. Scores are shown only as n/6.
        percent_strings: list[str] = []
        for path in package_python_files():
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and "%" in node.value
                ):
                    percent_strings.append(f"{path.name}:{node.lineno}: {node.value!r}")
        self.assertEqual(percent_strings, [])

        # Diagnosis words may appear only in explicit negations/disclaimers
        # outside the opt-in AI module, whose verifier patterns are reviewed
        # by tests/test_ai_summary.py.
        for path in package_python_files():
            if path.name == "ai_summary.py":
                continue
            for lineno, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), start=1
            ):
                if "diagnos" not in line.lower():
                    continue
                lowered = line.lower()
                with self.subTest(file=path.name, line=lineno):
                    self.assertTrue(
                        any(
                            negation in lowered
                            for negation in ("not", "does not", "do not", "no ", "without")
                        ),
                        f"diagnosis language is not negated: {line.strip()}",
                    )

    def test_no_uploaded_pdf_dsm_content_or_apa_endorsement_is_shipped(self) -> None:
        uploaded_hash = "f44871ad868d054512c523bb4f22478c8cf75d126e6a21c923bfe4cafdf172e0"
        for path in PROJECT_ROOT.rglob("*"):
            rel = path.relative_to(PROJECT_ROOT).as_posix()
            with self.subTest(path=rel):
                self.assertNotEqual(path.name, ".cloud-attachments")
                self.assertNotIn(uploaded_hash, path.name.lower())
                self.assertFalse(
                    path.is_file() and path.suffix.lower() == ".pdf",
                    "no PDF or uploaded DSM-5-TR file may be shipped",
                )

        package = non_ai_package_text()
        self.assertNotIn("DSM", package)
        self.assertNotIn("APA", package)
        self.assertNotIn("American Psychiatric Association", package)
        self.assertNotIn("diagnostic criteria", package.lower())
        ai_text = ai_summary_source()
        # The opt-in Local AI module may reference the workbench label only;
        # it never ships manual content or an endorsement claim.
        self.assertNotIn("American Psychiatric Association", ai_text)
        self.assertNotIn("APA", ai_text)
        self.assertNotIn("diagnostic criteria", ai_text.lower())

        # Prose docs may mention DSM/APA only to say they are not used and do
        # not imply endorsement. Check every mention for nearby negation.
        marker = re.compile(r"DSM|American Psychiatric Association|\bAPA\b", re.IGNORECASE)
        negation = (
            "not ",
            "not,",
            "no ",
            "never",
            "does not",
            "do not",
            "without",
            "background context only",
        )
        for path in sorted(PROJECT_ROOT.rglob("*.md")):
            normalized = re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))
            for match in marker.finditer(normalized):
                window = normalized[
                    max(0, match.start() - 360) : min(len(normalized), match.end() + 420)
                ].lower()
                with self.subTest(file=path.name, term=match.group(0)):
                    self.assertTrue(
                        any(word in window for word in negation),
                        "DSM/APA mention must be an explicit non-use or non-endorsement statement",
                    )
        docs = PROJECT_ROOT / "docs" / "SOURCES.md"
        if docs.exists():
            text = docs.read_text(encoding="utf-8")
            self.assertIn("background context only", text)
            self.assertIn("does not imply endorsement", text)


class RealDesktopPrivacyTests(unittest.TestCase):
    """Drive the real Tk application and inspect its in-memory state."""

    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self.app: App = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        app = getattr(self, "app", None)
        if app is not None and not app.closed:
            app.close()

    # --------------------------------------------------------------- helpers
    def click(self, key: str) -> None:
        self.app.buttons[key].invoke()
        self.root.update()

    def choose(self, question_number: int, value: int) -> None:
        for radio, option in self.app.option_buttons[question_number]:
            if option.value == value:
                radio.invoke()
                self.root.update()
                return
        self.fail(f"No radio option {value} for question {question_number}")

    def open_result(self, instrument_id: str, first: int, second: int) -> None:
        self.click(f"start_{instrument_id}")
        self.choose(1, first)
        self.choose(2, second)
        self.click("submit")
        self.assertEqual(self.app.screen, "result")

    def urgent_labels(self, label: str, baseline: tuple[str, ...] | None = None) -> tuple[str, ...]:
        frame = self.app.urgent_help_frame
        self.assertIsNotNone(frame, label)
        self.assertTrue(frame.winfo_exists(), label)
        self.assertEqual(frame.winfo_manager(), "grid", label)
        self.assertEqual(self.app.urgent_help_text.get().count("Neither questionnaire"), 1)
        labels = self.app.urgent_help_labels
        self.assertTrue(labels, label)
        rendered: list[str] = []
        for widget in labels:
            self.assertIsInstance(widget, tk.Label, label)
            self.assertTrue(widget.winfo_exists(), label)
            self.assertEqual(widget.winfo_manager(), "pack", label)
            self.assertIs(widget.master, frame, label)
            rendered.append(str(widget.cget("text")))
        joined = " ".join(rendered)
        for phrase in URGENT_HELP_PHRASES:
            self.assertIn(phrase, joined, f"{label}: missing {phrase!r}")
        # The U.S. label must come before the U.S. numbers.
        self.assertLess(joined.index("United States"), joined.index("Call or text 988"))
        self.assertLess(joined.index("United States"), joined.index("Call 911"))
        self.assertLess(joined.index("Call or text 988"), joined.index("Call 911"))
        tuple_labels = tuple(rendered)
        if baseline is not None:
            self.assertEqual(tuple_labels, baseline, f"{label}: urgent help changed")
        return tuple_labels

    # -------------------------------------------------- runtime privacy traps
    def test_runtime_flow_makes_no_python_file_write_network_or_logging_calls(self) -> None:
        real_open = builtins.open
        write_attempts: list[tuple[str, str]] = []
        os_write_attempts: list[tuple[str, int]] = []

        def guarded_open(file: object, mode: str = "r", *args: object, **kwargs: object):
            mode_text = str(mode)
            flags = kwargs.get("flags", 0)
            if any(character in mode_text for character in "wax+"):
                write_attempts.append((str(file), mode_text))
                raise AssertionError(f"Unexpected Python file write: {file!r}, mode={mode_text!r}")
            if isinstance(flags, int) and flags & WRITE_FLAGS:
                write_attempts.append((str(file), f"flags={flags}"))
                raise AssertionError(f"Unexpected Python file write: {file!r}, flags={flags}")
            return real_open(file, mode, *args, **kwargs)

        real_os_open = os.open

        def guarded_os_open(path: object, flags: int, *args: object, **kwargs: object):
            if flags & WRITE_FLAGS:
                os_write_attempts.append((str(path), flags))
                raise AssertionError(f"Unexpected os.open write: {path!r}, flags={flags}")
            return real_os_open(path, flags, *args, **kwargs)

        def blocked(description: str):
            def fail(*_args: object, **_kwargs: object) -> None:
                raise AssertionError(f"Unexpected runtime call during screening flow: {description}")

            return fail

        patches = [
            mock.patch.object(builtins, "open", guarded_open),
            mock.patch.object(io, "open", guarded_open),
            mock.patch.object(os, "open", guarded_os_open),
            mock.patch.object(os, "mkdir", blocked("os.mkdir")),
            mock.patch.object(os, "makedirs", blocked("os.makedirs")),
            mock.patch.object(os, "remove", blocked("os.remove")),
            mock.patch.object(os, "unlink", blocked("os.unlink")),
            mock.patch.object(os, "rename", blocked("os.rename")),
            mock.patch.object(os, "replace", blocked("os.replace")),
            mock.patch.object(os, "system", blocked("os.system")),
            mock.patch.object(os, "popen", blocked("os.popen")),
            mock.patch.object(socket, "socket", blocked("socket.socket")),
            mock.patch.object(socket, "create_connection", blocked("socket.create_connection")),
            mock.patch.object(socket, "socketpair", blocked("socket.socketpair")),
            mock.patch.object(urllib.request, "urlopen", blocked("urllib.request.urlopen")),
            mock.patch.object(webbrowser, "open", blocked("webbrowser.open")),
            mock.patch.object(webbrowser, "open_new", blocked("webbrowser.open_new")),
            mock.patch.object(webbrowser, "open_new_tab", blocked("webbrowser.open_new_tab")),
            mock.patch.object(subprocess, "Popen", blocked("subprocess.Popen")),
            mock.patch.object(logging, "basicConfig", blocked("logging.basicConfig")),
            mock.patch.object(logging, "FileHandler", blocked("logging.FileHandler")),
            mock.patch.object(logging.Logger, "_log", blocked("logging.Logger._log")),
            mock.patch.object(builtins, "print", blocked("print")),
        ]

        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)

            # Full loop: both screens, incomplete/complete, result panels,
            # explicit clipboard copy, cancel, retake, back, reset, close.
            self.click("start_phq2")
            self.click("submit")  # disabled: no answers yet
            self.choose(1, 2)
            self.choose(2, 1)
            self.click("submit")
            self.click("calculation")
            self.click("source")
            self.click("copy_preview")
            self.click("copy_confirm")
            self.click("copy_cancel")
            self.click("home")
            self.click("start_gad2")
            self.choose(1, 1)
            self.choose(2, 1)
            self.click("submit")
            self.click("retake")
            self.choose(1, 0)
            self.click("back")
            self.click("reset")
            self.app.close()

        self.assertEqual(write_attempts, [], "Python write attempts during screening")
        self.assertEqual(os_write_attempts, [], "os.open write attempts during screening")
        self.assertTrue(self.app.closed)

    def test_child_process_leaves_no_files_in_fresh_home_or_cwd(self) -> None:
        script = textwrap.dedent(
            """
            import tkinter as tk
            from mental_health_check.ui import create_app

            root = tk.Tk()
            root.withdraw()
            app = create_app(root)
            root.update()

            def click(key):
                app.buttons[key].invoke()
                root.update()

            def choose(question, value):
                for radio, option in app.option_buttons[question]:
                    if option.value == value:
                        radio.invoke()
                        root.update()
                        return
                raise RuntimeError("option missing")

            click("start_phq2")
            choose(1, 3)
            choose(2, 3)
            click("submit")
            click("calculation")
            click("source")
            click("copy_preview")
            click("copy_confirm")
            click("copy_cancel")
            click("home")

            click("start_gad2")
            choose(1, 2)
            choose(2, 0)
            click("submit")
            click("home")

            # Close from a partly answered screen as well.
            click("start_phq2")
            choose(1, 3)
            choose(2, 2)
            app.close()
            """
        ).lstrip()

        with tempfile.TemporaryDirectory(prefix="mhc-privacy-") as temp_dir:
            base = Path(temp_dir)
            home = base / "home"
            work = base / "work"
            directories = [
                home,
                work,
                base / "cache",
                base / "config",
                base / "data",
                base / "state",
                base / "tmp",
            ]
            for directory in directories:
                directory.mkdir(parents=True, exist_ok=True)
            script_path = base / "drive.py"
            script_path.write_text(script, encoding="utf-8")

            original_home = Path.home()
            env = os.environ.copy()
            env.update(
                {
                    "HOME": str(home),
                    "XDG_CACHE_HOME": str(base / "cache"),
                    "XDG_CONFIG_HOME": str(base / "config"),
                    "XDG_DATA_HOME": str(base / "data"),
                    "XDG_STATE_HOME": str(base / "state"),
                    "TMPDIR": str(base / "tmp"),
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(PROJECT_ROOT),
                }
            )
            if not env.get("XAUTHORITY"):
                candidate = original_home / ".Xauthority"
                if candidate.exists():
                    env["XAUTHORITY"] = str(candidate)

            before = {p.relative_to(base).as_posix() for p in base.rglob("*")}
            completed = subprocess.run(
                [sys.executable, "-B", str(script_path)],
                cwd=str(work),
                env=env,
                capture_output=True,
                text=True,
                timeout=45,
            )
            if completed.returncode != 0:
                combined = (completed.stdout + completed.stderr).lower()
                if "display" in combined and ("tclerror" in combined or "couldn't connect" in combined):
                    self.skipTest("Child Tk process could not connect to the display")
                self.fail(
                    "Child screening flow failed without writing files: "
                    f"code={completed.returncode}, stderr={completed.stderr!r}"
                )

            self.assertEqual(completed.stdout, "", "app must not print answers or logs")
            self.assertEqual(completed.stderr, "", "app must not log to stderr")

            after = {p.relative_to(base).as_posix() for p in base.rglob("*")}
            self.assertEqual(
                after - before,
                set(),
                "the app created files under a fresh HOME, cache, config, data, state, tmp, or cwd",
            )
            # Nothing new exists, and the only files are the test driver and the
            # initial empty directories. No answer or result text is on disk.
            for path in base.rglob("*"):
                if path.is_file() and path != script_path:
                    content = path.read_bytes()
                    for marker in (b"Nearly every day", b"At or above the follow-up threshold"):
                        self.assertNotIn(marker, content, f"answer/result data written to {path}")

    # ------------------------------------------------------------- clipboard
    def test_local_ai_disabled_default_opens_no_network_sockets_or_name_queries(self) -> None:
        real_getaddrinfo = socket.getaddrinfo
        attempts: list[str] = []

        def blocked_getaddrinfo(*_args: object, **_kwargs: object):
            attempts.append("socket.getaddrinfo")
            raise AssertionError("unexpected DNS lookup while Local AI is disabled")

        def blocked(description: str):
            def fail(*_args: object, **_kwargs: object):
                attempts.append(description)
                raise AssertionError(f"unexpected network call while Local AI is disabled: {description}")
            return fail

        app = self.app
        self.assertFalse(app.ai_settings["enabled"])
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(socket, "socket", blocked("socket.socket")))
            stack.enter_context(mock.patch.object(socket, "create_connection", blocked("socket.create_connection")))
            stack.enter_context(mock.patch.object(socket, "getaddrinfo", blocked_getaddrinfo))
            stack.enter_context(mock.patch.object(urllib.request, "urlopen", blocked("urllib.request.urlopen")))
            app.navigate("settings")
            self.root.update()
            app.navigate("export")
            self.root.update()
            app.detect_ai_models_click()
            app.test_ai_connection_click()
            app.generate_ai_brief_click()
            self.root.update()
            self.assertEqual(attempts, [])
            self.assertFalse(app.ai_settings["enabled"])
            self.assertIsNone(app.ai_draft)
        # Restore a real resolver before Tk tears down.
        with mock.patch.object(socket, "getaddrinfo", real_getaddrinfo):
            app.close()

    def test_copy_preview_requires_explicit_confirmation_and_copies_only_preview(self) -> None:
        self.open_result("phq2", 2, 1)
        result = self.app.session.result
        self.assertIsNotNone(result)
        self.assertEqual(result.score, 3)

        self.root.clipboard_clear()
        self.root.clipboard_append("sentinel-from-user")
        self.root.update()
        self.assertEqual(self.root.clipboard_get(), "sentinel-from-user")
        self.assertIsNone(self.app.copy_panel)
        self.assertEqual(self.app.copy_preview_text.get(), "")

        # Seeing the result and opening the preview must not touch the clipboard.
        self.click("copy_preview")
        self.assertIs(self.app.session.result, result)
        self.assertEqual(self.root.clipboard_get(), "sentinel-from-user")
        self.assertEqual(self.app.copy_preview_text.get(), result.copy_text)
        self.assertEqual(self.app.copy_preview_text.get(), result.result_text)
        self.assertIsNotNone(self.app.copy_panel)
        preview_text = " ".join(
            str(widget.cget("text"))
            for widget in descendants(self.app.copy_panel)
            if isinstance(widget, tk.Label)
        )
        self.assertIn("This is exactly what will be copied:", preview_text)
        self.assertIn(result.result_text, preview_text)
        self.assertNotIn("Copied to clipboard.", preview_text)

        # Only the second, explicit button writes the preview verbatim.
        self.click("copy_confirm")
        self.assertEqual(self.root.clipboard_get(), self.app.copy_preview_text.get())
        self.assertEqual(self.root.clipboard_get(), result.copy_text)
        self.assertEqual(self.app.copy_status_text.get(), "Copied to clipboard.")

        # Cancel drops the preview but does not alter the user's clipboard.
        copied = self.root.clipboard_get()
        self.click("copy_cancel")
        self.assertIsNone(self.app.copy_panel)
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.root.clipboard_get(), copied)

    def test_copy_action_is_unavailable_without_a_complete_result(self) -> None:
        self.click("start_gad2")
        self.choose(1, 2)
        self.assertNotIn("copy_preview", self.app.buttons)
        self.assertNotIn("copy_confirm", self.app.buttons)
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.app.open_copy_preview()  # handler guard
        self.app.copy_result()  # handler guard: no preview open
        self.root.update()
        self.assertEqual(self.app.screen, "question")
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.copy_preview_text.get(), "")

    # ---------------------------------------------------- clearing of answers
    def test_answers_clear_on_retake_reset_back_and_new_screen_start(self) -> None:
        self.open_result("phq2", 2, 1)
        self.click("calculation")
        self.click("source")
        self.click("copy_preview")
        self.assertEqual(self.app.session.answers, {1: 2, 2: 1})
        self.assertIsNotNone(self.app.session.result)

        # Retake clears answers, result, preview, and inline panels, and stays.
        self.click("retake")
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.current_instrument_id, "phq2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertIsNone(self.app.copy_panel)
        self.assertIsNone(self.app.calculation_panel)
        self.assertIsNone(self.app.source_panel)
        self.assertEqual(
            [self.app.question_vars[number].get() for number in (1, 2)], [-1, -1]
        )

        # Reset clears everything and returns home.
        self.choose(1, 3)
        self.choose(2, 3)
        self.click("submit")
        self.click("copy_preview")
        self.assertEqual(self.app.copy_preview_text.get(), self.app.session.result.copy_text)
        self.click("reset")
        self.assertEqual(self.app.screen, "home")
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")
        self.assertEqual(self.app.question_vars, {})
        self.assertEqual(set(self.app.buttons), {"reset", "start_phq2", "start_gad2"})

        # Back discards a partial answer and returns home.
        self.click("start_gad2")
        self.choose(1, 2)
        self.assertEqual(self.app.session.answers, {1: 2, 2: None})
        self.click("back")
        self.assertEqual(self.app.screen, "home")
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertEqual(self.app.question_vars, {})

        # Starting a different screen directly discards partial PHQ-2 answers.
        self.click("start_phq2")
        self.choose(1, 3)
        self.choose(2, 2)
        self.assertEqual(self.app.session.answers, {1: 3, 2: 2})
        self.app.start_screen("gad2")
        self.root.update()
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.current_instrument_id, "gad2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(
            [self.app.question_vars[number].get() for number in (1, 2)], [-1, -1]
        )

    def test_close_from_questionnaire_clears_answers_everywhere(self) -> None:
        self.click("start_phq2")
        self.choose(1, 3)
        self.choose(2, 2)
        self.assertEqual(self.app.session.answers, {1: 3, 2: 2})
        self.assertEqual(
            {number: var.get() for number, var in self.app.question_vars.items()},
            {1: 3, 2: 2},
        )

        self.app.close()
        self.assertTrue(self.app.closed)
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")

        # Strict close hygiene: the window-close handler must drop the UI
        # variable/radio references too. Before the fix they still expose the
        # selected answers (3 and 2) even after Session.reset() and destroy().
        self.assertEqual(
            self.app.question_vars,
            {},
            "close() left Tk IntVar objects that still contain the user's answers",
        )
        self.assertEqual(
            self.app.option_buttons,
            {},
            "close() left radio groups that reference the answer variables",
        )

    def test_close_from_result_clears_result_and_preview(self) -> None:
        self.open_result("gad2", 2, 1)
        self.click("copy_preview")
        self.click("calculation")
        self.click("source")
        self.assertTrue(self.app.copy_preview_text.get())
        self.assertTrue(self.app.result_text.get())
        self.app.close()
        self.assertTrue(self.app.closed)
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")

    # ------------------------------------------------------------ urgent help
    def test_urgent_help_is_visible_on_every_screen_and_both_result_states(self) -> None:
        baseline = self.urgent_labels("home")

        for instrument_id in ("phq2", "gad2"):
            for first, second, above in ((1, 1, False), (2, 1, True)):
                state = f"{instrument_id} answers=({first},{second}) above={above}"
                with self.subTest(state=state):
                    self.click("reset")
                    self.urgent_labels(f"{state}: home", baseline)

                    self.click(f"start_{instrument_id}")
                    self.assertEqual(self.app.screen, "question")
                    self.urgent_labels(f"{state}: questionnaire", baseline)

                    self.choose(1, first)
                    self.urgent_labels(f"{state}: questionnaire one answer", baseline)

                    self.choose(2, second)
                    self.urgent_labels(f"{state}: questionnaire both answers", baseline)

                    self.click("submit")
                    self.assertEqual(self.app.screen, "result")
                    self.assertEqual(self.app.session.result.at_or_above_threshold, above)
                    self.urgent_labels(f"{state}: result", baseline)

                    self.click("calculation")
                    self.urgent_labels(f"{state}: calculation panel", baseline)
                    self.click("source")
                    self.urgent_labels(f"{state}: source panel", baseline)
                    self.click("copy_preview")
                    self.urgent_labels(f"{state}: copy preview panel", baseline)

                    self.click("copy_cancel")
                    self.click("retake")
                    self.assertEqual(self.app.screen, "question")
                    self.urgent_labels(f"{state}: questionnaire after retake", baseline)

        self.click("reset")
        self.urgent_labels("home after reset", baseline)

    def test_urgent_help_and_source_panels_have_no_launch_or_phone_hooks(self) -> None:
        self.open_result("gad2", 2, 1)
        self.click("calculation")
        self.click("source")
        self.click("copy_preview")

        urgent_frame = self.app.urgent_help_frame
        self.assertIsNotNone(urgent_frame)
        urgent_widgets = [urgent_frame, *descendants(urgent_frame)]
        self.assertTrue(urgent_widgets)
        for widget in urgent_widgets:
            self.assertIsInstance(widget, (tk.Frame, tk.Label))
            self.assertNotIsInstance(widget, (tk.Button, tk.Radiobutton, tk.Menu, tk.Entry))
        urgent_text = " ".join(
            str(widget.cget("text"))
            for widget in urgent_widgets
            if isinstance(widget, tk.Label)
        ).lower()
        for scheme in ("http://", "https://", "tel:", "sms:", "mailto:", "www."):
            self.assertNotIn(scheme, urgent_text)

        for panel in (self.app.calculation_panel, self.app.source_panel):
            self.assertIsNotNone(panel)
            for widget in descendants(panel):
                self.assertIsInstance(widget, (tk.Frame, tk.Label))
                self.assertNotIsInstance(widget, (tk.Button, tk.Radiobutton, tk.Menu))

        for key in self.app.buttons:
            lowered = key.lower()
            self.assertNotIn("call", lowered)
            self.assertNotIn("dial", lowered)
            self.assertNotIn("url", lowered)
            self.assertNotIn("open_link", lowered)
        for button in self.app.buttons.values():
            text = str(button.cget("text")).lower()
            for scheme in ("http://", "https://", "tel:", "sms:", "mailto:"):
                self.assertNotIn(scheme, text)

    # --------------------------------------------------------- result wording
    def test_both_result_states_are_text_first_threshold_only_and_keyboard_ready(self) -> None:
        forbidden = (
            "%",
            "percent",
            "mild",
            "moderate",
            "severe",
            "minimal",
            "positive",
            "negative",
            "diagnos",
            "combined",
            "ranking",
            "medication",
            "prescri",
        )
        required_actions = {
            "home": "Choose another screen",
            "retake": "Retake",
            "copy_preview": "Copy result",
            "calculation": "How this score was calculated",
            "source": "View source",
            "reset": "Reset",
        }

        for instrument in [i for i in list_instruments() if i.id in ("phq2", "gad2")]:
            for first, second, above in ((1, 1, False), (2, 1, True)):
                with self.subTest(instrument=instrument.id, above=above):
                    if self.app.screen != "home":
                        self.click("reset")
                    self.open_result(instrument.id, first, second)
                    score = first + second
                    self.assertEqual(self.app.session.result.score, score)

                    headline = f"{instrument.title}: {score}/6."
                    status = ABOVE_STATUS if above else BELOW_STATUS
                    guidance = ABOVE_GUIDANCE if above else BELOW_GUIDANCE
                    expected = f"{headline} {status} {guidance}"
                    self.assertEqual(self.app.result_text.get(), expected)

                    label = self.app.result_label
                    self.assertIsNotNone(label)
                    self.assertTrue(label.winfo_exists())
                    self.assertEqual(str(label.cget("text")), expected)

                    lowered = expected.lower()
                    for token in forbidden:
                        self.assertNotIn(token, lowered)
                    if above:
                        self.assertIn("at or above the follow-up threshold", lowered)
                    else:
                        self.assertIn("below the follow-up threshold", lowered)
                        self.assertNotIn("at or above the follow-up threshold", lowered)
                    self.assertIn("healthcare professional", lowered)

                    # The result card comes before the action row, so the
                    # full threshold sentence is the first result content.
                    card = label.master.master
                    page = card.master
                    actions = self.app.home_button.master
                    order = page.pack_slaves()
                    self.assertLess(order.index(card), order.index(actions))

                    # Wording, not color alone, communicates the state.
                    low_or_high_words = (
                        "At or above the follow-up threshold."
                        if above
                        else "Below the follow-up threshold."
                    )
                    self.assertIn(low_or_high_words, str(label.cget("text")))

                    for key, button_text in required_actions.items():
                        button = self.app.buttons[key]
                        self.assertEqual(str(button.cget("text")), button_text)
                        self.assertEqual(str(button.cget("takefocus")), "1")
                        self.assertTrue(button.bind("<Return>"))
                        self.assertGreaterEqual(int(button.cget("highlightthickness")), 2)

    def test_acute_safety_flows_open_crisis_banner_with_offline_resources(self) -> None:
        app = self.app
        app.start_screen("phq2")
        self.root.update()
        self.assertIsNotNone(app.safety_var)
        app.safety_var.set(True)
        app.on_safety_flag_changed()
        self.root.update()
        self.assertIn("acknowledge_crisis", app.extra_buttons)
        frame = app.crisis_banner_frame
        self.assertIsNotNone(frame)
        self.assertTrue(frame.winfo_exists())
        self.assertEqual(frame.winfo_manager(), "pack")
        labels = [
            str(widget.cget("text"))
            for widget in descendants(frame)
            if isinstance(widget, tk.Label)
        ]
        joined = " ".join(labels)
        for phrase in (
            "Do not wait for a score.",
            "Neither questionnaire assesses immediate safety.",
            "call 911",
            "call or text 988",
            "outside the United States",
            "local emergency or crisis service",
        ):
            self.assertIn(phrase, joined)
        for widget in descendants(frame):
            if isinstance(widget, tk.Button):
                label = str(widget.cget("text")).lower()
                for forbidden in ("http", "www.", "tel:", "sms:", "988", "911"):
                    self.assertNotIn(forbidden, label)
        app.extra_buttons["acknowledge_crisis"].invoke()
        self.root.update()
        self.assertTrue(app.crisis_acknowledged)
        self.assertNotIn("acknowledge_crisis", app.extra_buttons)
        self.assertIsNone(app.crisis_banner_frame)
        app.safety_var.set(False)
        app.on_safety_flag_changed()

        from mental_health_check import dsm

        acute_tokens = (
            "suicid",
            "self-harm",
            "self harm",
            "harming myself",
            "thoughts of death",
            "ending my life",
            "better off dead",
            "kill myself",
            "hurt myself",
            "harm myself",
            "end my life",
        )
        checked = 0
        for disorder in dsm.load_schema_bundle().disorders:
            criteria = disorder.get("criteria") or []
            probes: list[dict] = []
            if disorder.get("risk_signal") and criteria:
                probes.append({str(criteria[0]["id"]): True})
            for criterion in criteria:
                if criterion.get("kind") != "symptom_count":
                    continue
                for item in criterion.get("items") or []:
                    text = str(item.get("text") or "").lower()
                    if any(token in text for token in acute_tokens):
                        probes.append({str(criterion["id"]): [str(item["id"])]})
            for answers in probes:
                checked += 1
                reasons = app._endorsed_risk_reasons(disorder, answers)
                self.assertTrue(reasons, f"{disorder['id']} {answers}")
                app.trigger_crisis(reasons[0])
                self.root.update()
                self.assertIn("acknowledge_crisis", app.extra_buttons)
                self.assertIsNotNone(app.crisis_banner_frame)
                app.acknowledge_crisis()
                self.root.update()
        self.assertGreaterEqual(checked, 4)

    def test_every_crisis_enabled_instrument_reports_its_crisis_items(self) -> None:
        checked = 0
        for instrument in list_instruments():
            crisis_items = tuple(getattr(instrument, "crisis_items", ()) or ())
            if not crisis_items:
                continue
            checked += 1
            answers = {question.number: 0 for question in instrument.questions}
            for number in crisis_items:
                question = next(q for q in instrument.questions if q.number == number)
                options = instrument.question_options(question)
                positive = next(option.value for option in options if option.value > 0)
                answers[number] = positive
            with self.subTest(instrument=instrument.id):
                result = score_answers(instrument.id, answers)
                self.assertTrue(result.crisis_triggers)
                self.assertTrue(set(crisis_items).issubset(set(result.crisis_triggers)))
        self.assertGreaterEqual(checked, 7)

    def test_crisis_banner_updates_in_place_and_clears_buttons(self) -> None:
        from mental_health_check.ui.widgets import crisis

        app = self.app
        app.crisis_reasons = ("First reason",)
        app.crisis_acknowledged = False
        frame = crisis.build_crisis_banner(app, app.banner_slot)
        self.root.update()
        self.assertIsNotNone(frame)
        self.assertIs(app.crisis_banner_frame, frame)
        self.assertIn("acknowledge_crisis", app.extra_buttons)
        self.assertIn("banner_safety_plan", app.extra_buttons)
        detail = app.crisis_banner_detail_label
        self.assertIn("First reason", str(detail.cget("text")))

        app.crisis_reasons = ("First reason", "Second reason")
        same_frame = crisis.build_crisis_banner(app, app.banner_slot)
        self.root.update()
        self.assertIs(same_frame, frame)
        self.assertIs(app.crisis_banner_frame, frame)
        self.assertIn("Second reason", str(detail.cget("text")))
        self.assertIn("First reason", str(detail.cget("text")))

        app.crisis_acknowledged = True
        self.assertIsNone(crisis.build_crisis_banner(app, app.banner_slot))
        self.root.update()
        self.assertIsNone(app.crisis_banner_frame)
        self.assertIsNone(app.crisis_banner_detail_label)
        self.assertNotIn("acknowledge_crisis", app.extra_buttons)
        self.assertNotIn("banner_safety_plan", app.extra_buttons)
        # Safety-plan button points to the offline local view, never a URL/call.
        app.crisis_acknowledged = False
        app.crisis_reasons = ("Third reason",)
        crisis.build_crisis_banner(app, app.banner_slot)
        self.root.update()
        app.extra_buttons["banner_safety_plan"].invoke()
        self.root.update()
        self.assertEqual(app.screen, "safety")
        app.crisis_reasons = ()
        app.acknowledge_crisis()
        self.root.update()


if __name__ == "__main__":
    unittest.main()
