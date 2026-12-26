"""Exercise the local report overlay without a compiler, browser or Git checkout."""

from pathlib import Path
import unittest
from unittest.mock import patch

from overlay_report import OverlayError, literals, prepare_overlay, replace_literals


MODULE = '''namespace gutted

priv const REPORT_CALLS_CSS: str = r#"
#calls { color:red }
"#

priv const REPORT_CALLS_JS: str = r#"
enableCalls();
"#
'''
PAGE = '''<style>
#calls { color:red }
</style>
<script id="data" type="application/json">{"label":"enableCalls();"}</script>
<script>
enableCalls();
</script>'''


class ReportOverlayTests(unittest.TestCase):
    def prepare(self, local):
        with patch("overlay_report.subprocess.check_output", side_effect=[b"1" * 40, MODULE.encode()]), \
                patch.object(Path, "read_bytes", return_value=local.encode()):
            return prepare_overlay(Path("."), ["calls"], "HEAD")

    def test_only_the_two_literals_change(self):
        apply = self.prepare(MODULE.replace("red", "green").replace("enableCalls", "loadCalls"))
        expected = PAGE.replace("red", "green").replace("\nenableCalls();", "\nloadCalls();")
        self.assertEqual(apply("functions", PAGE), expected)

    def test_both_original_literals_must_be_present_once_in_the_right_section(self):
        apply = self.prepare(MODULE.replace("red", "green"))
        for stale in (
            PAGE.replace("red", "blue"),
            PAGE.replace("\nenableCalls();", ""),
            PAGE.replace("\nenableCalls();", "\nenableCalls();\nenableCalls();"),
            PAGE.replace("\nenableCalls();", "") + "\nenableCalls();\n",
            PAGE + "<script></script>",
        ):
            with self.subTest(stale=stale), self.assertRaises(OverlayError):
                apply("functions", stale)

    def test_no_op_or_already_appended_changes_are_rejected(self):
        with self.assertRaises(OverlayError):
            self.prepare(MODULE)
        apply = self.prepare(MODULE.replace("enableCalls();", "enableCalls();\nnewCode();"))
        with self.assertRaises(OverlayError):
            apply("functions", PAGE.replace("\nenableCalls();", "\nenableCalls();\nnewCode();"))

    def test_reject_unsafe_boundaries_or_mixed_blood_code(self):
        for source in (MODULE.replace("red", "</StYle>"), MODULE.replace("enableCalls", "</ScRiPt>"),
                       MODULE.replace("CALLS_JS", "OTHER_JS"), MODULE + "priv const COUNT: u64 = 2"):
            with self.subTest(source=source), self.assertRaises(OverlayError):
                literals("calls", source)

    def test_overlay_offsets_come_from_original_contents(self):
        page = PAGE.replace("enableCalls();\n", "enableCalls();\nfinish();\n")
        edits = [("calls", "JS", "enableCalls();", "finish();"), ("other", "JS", "finish();", "end();")]
        self.assertIn("\nfinish();\nend();\n", replace_literals("functions", page, edits))
        with self.assertRaises(OverlayError):
            replace_literals("functions", page, edits + [("third", "JS", "Calls();", "")])


if __name__ == "__main__":
    unittest.main()
