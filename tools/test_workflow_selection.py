"""Check workflow and browser selection without a gut build or installed browser."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import runpy
import sys
import unittest
from unittest.mock import patch

import check_cli
import check_report


def invoke(module, *args):
    output = StringIO()
    with patch.object(sys, "argv", [module.__file__, *args]), redirect_stdout(output), redirect_stderr(output):
        try:
            module.main()
        except SystemExit as error:
            return error.code, output.getvalue()
    return 0, output.getvalue()


def workflow(script, executable, options):
    return 0, f"{script.name} {' '.join(map(str, options))}\n", 0


class SelectionTests(unittest.TestCase):
    def test_combine_cli_and_report_groups_once(self):
        with patch.object(check_cli, "run", workflow):
            status, log = invoke(check_cli, sys.executable, "--jobs", "1",
                                 "--only", "compare", "dump", "--only", "dump", "reading",
                                 "--browser", sys.executable, "--report-only", "commands", "calculator",
                                 "--report-only", "commands", "calculator-narrow")
        self.assertEqual(status, 0, log)
        self.assertIn("5/5 checks passed", log)
        self.assertIn("--jobs 1 --only commands calculator calculator-narrow\n", log)
        self.assertIn("check_compare.py --arch linux-x86_64", log)
        self.assertIn("check_compare.py --arch macos-aarch64", log)
        self.assertEqual(log.count("[dump] passed"), 1)
        self.assertIn("[reading] passed", log)

    def test_no_selector_keeps_all_workflows_and_all_probes(self):
        with patch.object(check_cli, "run", workflow):
            status, log = invoke(check_cli, sys.executable, "--jobs", "5", "--browser", sys.executable)
        self.assertEqual(status, 0, log)
        self.assertIn("--jobs 3\n", log)
        self.assertIn("[dump] passed", log)
        self.assertIn("[navigation] passed", log)
        self.assertIn("[compare/linux-x86_64] passed", log)

    def test_selecting_reports_alone_preserves_cli_workflows(self):
        with patch.object(check_cli, "run", workflow):
            status, log = invoke(check_cli, sys.executable, "--browser", sys.executable,
                                 "--report-only", "commands")
        self.assertEqual(status, 0, log)
        self.assertIn("--only commands\n", log)
        self.assertIn("[dump] passed", log)
        self.assertIn("[compare/macos-aarch64] passed", log)

    def test_cli_only_and_listing_need_no_report_import(self):
        output = StringIO()
        with patch.dict(sys.modules, {"check_report": None}):
            with patch.object(sys, "argv", ["check_cli.py", "--list"]), redirect_stdout(output):
                runpy.run_path(check_cli.__file__, run_name="__main__")
            with patch.object(check_cli, "run", workflow):
                status, log = invoke(check_cli, sys.executable, "--only", "reading", "--only", "dump")
        self.assertIn("reading", output.getvalue().splitlines())
        self.assertEqual(status, 0, log)
        self.assertIn("2/2 checks passed", log)

    def test_bad_groups_fail_before_launch(self):
        for args, reason in [
            (["--report-only", "commands"], "--report-only requires --browser"),
            (["--browser", sys.executable, "--report-only", "missing-probe"], "unknown --report-only probe"),
            (["--list", "--report-only", "commands"], "cannot be combined with --list"),
            (["--only", "dump", "--only", "missing-workflow"], "missing-workflow"),
        ]:
            with self.subTest(args=args), patch.object(check_cli, "run", workflow):
                status, log = invoke(check_cli, sys.executable, *args)
                self.assertEqual(status, 2, log)
                self.assertIn(reason, log)
                self.assertNotIn("checks passed", log)

    def test_report_list_and_unfiltered_selection(self):
        status, names = invoke(check_report, "--list")
        self.assertEqual(status, 0, names)
        self.assertIn("commands-narrow", names.splitlines())
        with patch.object(check_report, "verify") as verify:
            status, log = invoke(check_report, sys.executable, sys.executable, "--jobs", "2")
        self.assertEqual(status, 0, log)
        self.assertEqual(verify.call_args.args[3:], (2, None))

    def test_report_groups_combine_and_override_overlay_defaults(self):
        def verify(folder, executable, browser, jobs, only, overlay=None):
            print(*only)

        with patch.object(check_report, "verify", verify), patch("overlay_report.prepare_overlay"):
            for overlay in ([], ["--overlay", "calls"]):
                with self.subTest(overlay=overlay):
                    status, log = invoke(check_report, sys.executable, sys.executable, *overlay,
                                         "--only", "commands", "calculator", "--only", "calculator", "narrow")
                    self.assertEqual(status, 0, log)
                    self.assertEqual(log, "commands calculator narrow\n")


if __name__ == "__main__":
    unittest.main()
