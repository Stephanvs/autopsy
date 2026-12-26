"""Verify snapshot isolation and command outcomes without Git writes or a Blood install."""

from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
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
    def invoke(self, *args, fail=None, rewrite=None):
        self.runs = []
        self.folders = []

        def revision(command, **kwargs):
            self.revision = command[-1]
            return COMMIT + "\n"

        def command(argv, cwd, check, stdout=None):
            if argv[0] == "git":
                self.assertEqual(argv[1:], ["archive", "--format=tar", COMMIT])
                with tarfile.open(fileobj=stdout, mode="w") as archive:
                    add(archive, "package.lock", b"locked")
                    add(archive, "core/tests.blood", b"committed")
                return
            self.folders.append(cwd)
            self.runs.append(argv[1:])
            self.assertEqual((cwd / "core/tests.blood").read_bytes(), b"committed")
            self.assertEqual((cwd / "package.lock").read_bytes(), b"locked")
            self.assertFalse((cwd / ".git").exists())
            if argv[1] == "pkg":
                self.assertFalse((cwd / ".blood").exists())
                (cwd / ".blood").mkdir()
            else:
                self.assertTrue((cwd / ".blood").is_dir())
            if argv[1] == fail:
                raise subprocess.CalledProcessError(17, argv)
            if argv[1] == rewrite:
                (cwd / "package.lock").write_bytes(b"changed")

        output = StringIO()
        with patch("check_snapshot.subprocess.check_output", side_effect=revision) as resolve, \
                patch("check_snapshot.subprocess.run", side_effect=command), \
                patch("check_snapshot.shutil.which", return_value=sys.executable), \
                redirect_stdout(output), redirect_stderr(output):
            status = check_snapshot.main(args)
        self.assertEqual(resolve.call_count, 1)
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
