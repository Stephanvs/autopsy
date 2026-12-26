"""Verify snapshot isolation and command outcomes without Git writes or a Blood install."""

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

import check_snapshot

COMMIT = "4bc1405f" * 5


def add(archive, name, data=b"", kind=tarfile.REGTYPE):
    member = tarfile.TarInfo(name)
    member.type = kind
    member.size = len(data)
    archive.addfile(member, BytesIO(data))


class SnapshotTests(unittest.TestCase):
    def invoke(self, *args, fail=None, rewrite=None, overlap=False):
        self.runs = []
        self.folders = {}
        archives = []
        rendezvous = Barrier(2, timeout=5) if overlap else None

        def revision(command, **kwargs):
            self.revision = command[-1]
            return COMMIT + "\n"

        def command(argv, cwd, check, stdout=None):
            if argv[0] == "git":
                self.assertEqual(argv[1:], ["archive", "--format=tar", COMMIT])
                archives.append(argv[-1])
                with tarfile.open(fileobj=stdout, mode="w") as archive:
                    add(archive, "package.lock", b"locked")
                    add(archive, "core/tests.blood", b"committed")
                    add(archive, "tools/check_cli.py", b"workflow from the commit")
                return
            self.folders.setdefault(cwd, []).append(list(map(str, argv)))
            self.runs.append(argv[1:])
            self.assertEqual((cwd / "core/tests.blood").read_bytes(), b"committed")
            self.assertEqual((cwd / "package.lock").read_bytes(), b"locked")
            self.assertFalse((cwd / ".git").exists())
            owner = cwd / ".blood/owner"
            if argv[1] == "pkg":
                self.assertFalse((cwd / ".blood").exists())
                (cwd / ".blood").mkdir()
                owner.write_text(str(cwd), encoding="utf-8")
            else:
                self.assertEqual(owner.read_text(encoding="utf-8"), str(cwd))
            if rendezvous and argv[1] in ("test", "check"):
                rendezvous.wait()
            if argv[1] == fail:
                raise subprocess.CalledProcessError(17, argv)
            if argv[1] == "build":
                (cwd / argv[-1]).write_bytes(b"built here")
            if argv[1] == "-B":
                self.assertEqual((cwd / argv[2]).read_bytes(), b"workflow from the commit")
                self.assertEqual((cwd / argv[3]).read_bytes(), b"built here")
            if argv[1] == rewrite:
                (cwd / "package.lock").write_bytes(b"changed")

        output = StringIO()
        with patch("check_snapshot.subprocess.check_output", side_effect=revision) as resolve, \
                patch("check_snapshot.subprocess.run", side_effect=command), \
                patch("check_snapshot.shutil.which", return_value=sys.executable), \
                redirect_stdout(output), redirect_stderr(output):
            status = check_snapshot.main(args)
        self.assertEqual(resolve.call_count, 1)
        self.assertEqual(archives, [COMMIT])
        for folder in self.folders:
            self.assertFalse(folder.exists(), folder)
        return status, output.getvalue()

    def test_one_commit_and_forwarded_test_selection(self):
        status, output = self.invoke("--rev", "HEAD~2", "--", "-k", "call sites", "-k", "metrics")
        self.assertEqual(status, 0, output)
        self.assertEqual(self.revision, "HEAD~2^{commit}")
        self.assertEqual(self.runs, [["pkg", "fetch"], ["test", "-k", "call sites", "-k", "metrics"]])
        self.assertIn(f"Passed snapshot check for {COMMIT}", output)

    def test_default_revision_and_native_suite(self):
        status, output = self.invoke()
        self.assertEqual(status, 0, output)
        self.assertEqual(self.revision, "HEAD^{commit}")
        self.assertEqual(self.runs, [["pkg", "fetch"], ["test"]])

    def test_exit_status_and_cleanup_on_failure(self):
        for stage in ("pkg", "test"):
            with self.subTest(stage=stage):
                status, output = self.invoke("--", "-k", "one", fail=stage)
                self.assertEqual(status, 17)
                self.assertEqual(self.runs[-1][0], stage)
                self.assertIn(f"Testing commit {COMMIT}", output)
                self.assertIn("Snapshot check failed", output)

    def test_changed_lock_fails_before_success_or_further_commands(self):
        for stage in ("pkg", "test"):
            with self.subTest(stage=stage):
                status, output = self.invoke(rewrite=stage)
                self.assertEqual(status, 1)
                self.assertIn("changed package.lock", output)
                self.assertEqual(self.runs[-1][0], stage)

    def test_isolated_native_and_workflow_commands_can_overlap(self):
        browser = Path(__file__).resolve()
        relative = os.path.relpath(browser) if browser.drive == Path.cwd().drive else str(browser)
        status, output = self.invoke("--rev", "HEAD~3", "--workflows", "--browser", relative, "--jobs", "3",
                                     "--only", "dump", "reading", "--only", "navigation", "--", "-k", "call sites",
                                     overlap=True)
        self.assertEqual(status, 0, output)
        self.assertEqual(self.revision, "HEAD~3^{commit}")
        self.assertIn(f"Passed snapshot check for {COMMIT}", output)
        self.assertEqual(len(self.folders), 2)
        native, workflows = sorted(self.folders.values(), key=len)
        self.assertEqual([cmd[1:] for cmd in native], [["pkg", "fetch"], ["test", "-k", "call sites"]])
        self.assertEqual([cmd[1:] for cmd in workflows[:-1]], [
            ["pkg", "fetch"], ["check"], ["lint"], ["build", "gutted.cli.main", "-o", "build/gut.exe"],
        ])
        cli = workflows[-1]
        self.assertEqual(cli[:4], [sys.executable, "-B", "tools/check_cli.py", "build/gut.exe"])
        self.assertCountEqual(cli[4:], ["--browser", str(browser), "--jobs", "3", "--only", "dump", "reading", "navigation"])
        self.assertEqual(cli[cli.index("--browser") + 1], str(browser))
        self.assertEqual(cli[cli.index("--jobs") + 1], "3")
        start = cli.index("--only") + 1
        self.assertEqual(cli[start:start + 3], ["dump", "reading", "navigation"])

    def test_workflows_only_uses_one_store_and_selects_browser_probes(self):
        browser = str(Path(__file__).resolve())
        with patch("check_snapshot.shutil.copytree") as copy:
            status, output = self.invoke("--workflows-only", "--browser", browser, "--only", "entry_evidence",
                                         "--report-only", "coverage-view", "--report-only", "coverage-entry-limits")
        self.assertEqual(status, 0, output)
        copy.assert_not_called()
        self.assertEqual(len(self.folders), 1)
        self.assertEqual([cmd[0] for cmd in self.runs], ["pkg", "check", "lint", "build", "-B"])
        self.assertEqual(self.runs[-1][3:], ["--browser", browser, "--only", "entry_evidence",
                                             "--report-only", "coverage-view", "coverage-entry-limits"])

    def test_workflows_only_propagates_failures_and_checks_the_lock(self):
        status, output = self.invoke("--workflows-only", fail="-B")
        self.assertEqual(status, 17, output)
        self.assertNotIn("Passed snapshot check", output)
        status, output = self.invoke("--workflows-only", rewrite="lint")
        self.assertEqual(status, 1, output)
        self.assertIn("changed package.lock", output)
        self.assertEqual(self.runs[-1], ["lint"])

    def test_workflows_without_filters_runs_all_checks(self):
        status, output = self.invoke("--workflows")
        self.assertEqual(status, 0, output)
        self.assertIn(["test"], self.runs)
        self.assertIn(["-B", "tools/check_cli.py", "build/gut.exe"], self.runs)

    def test_workflow_options_are_validated_before_resolving_a_commit(self):
        missing = str(Path(__file__).with_name("absent-test-browser"))
        for args in [
            ["--browser", sys.executable], ["--jobs", "1"], ["--only", "dump"],
            ["--workflows", "--jobs", "0"], ["--workflows", "--jobs", "-2"],
            ["--workflows", "--browser", missing],
            ["--workflows", "--workflows-only"], ["--workflows-only", "--", "-k", "entry"],
            ["--report-only", "coverage-view"], ["--workflows", "--report-only", "coverage-view"],
            ["--workflows-only", "--report-only", "coverage-view"],
        ]:
            with self.subTest(args=args), redirect_stderr(StringIO()) as errors, \
                    patch("check_snapshot.subprocess.check_output", side_effect=AssertionError("unexpected Git call")):
                with self.assertRaises(SystemExit) as refused:
                    check_snapshot.main(args)
                self.assertEqual(refused.exception.code, 2)
                self.assertIn("error:", errors.getvalue())

    def test_parallel_command_failures_stop_the_failed_suite_and_clean_up(self):
        for stage in ("test", "check", "lint", "build", "-B"):
            with self.subTest(stage=stage):
                status, output = self.invoke("--workflows", fail=stage)
                self.assertEqual(status, 17, output)
                self.assertIn(stage, [commands[-1][1] for commands in self.folders.values()])
                self.assertNotIn("Passed snapshot check", output)

    def test_workflow_lock_drift_prevents_running_later_stages(self):
        for stage in ("test", "check", "lint", "build", "-B"):
            with self.subTest(stage=stage):
                status, output = self.invoke("--workflows", rewrite=stage)
                self.assertEqual(status, 1, output)
                self.assertIn("changed package.lock", output)
                self.assertIn(stage, [commands[-1][1] for commands in self.folders.values()])

    def test_reject_unsafe_paths_links_and_special_files(self):
        paths = ["../outside", "dir/../outside", "/absolute", "C:/file", r"dir\file",
                 "file:stream", ".GiT/config", ".blood/store", "build/gut", "tools/__pycache__/file"]
        cases = [(name, tarfile.REGTYPE) for name in paths]
        cases += [("link", kind) for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.CHRTYPE)]
        for name, kind in cases:
            with self.subTest(name=name, kind=kind), TemporaryDirectory() as temp:
                data = BytesIO()
                with tarfile.open(fileobj=data, mode="w") as archive:
                    add(archive, name, kind=kind)
                data.seek(0)
                with tarfile.open(fileobj=data) as archive, self.assertRaises(ValueError):
                    check_snapshot.unpack(archive, Path(temp) / "tree")


if __name__ == "__main__":
    unittest.main()
