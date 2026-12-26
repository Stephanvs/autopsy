"""Exercise the local report overlay without a compiler, browser or Git checkout."""

from pathlib import Path
import unittest
from unittest.mock import patch

from overlay_report import OverlayError, anchor, literals, prepare_overlay, replace_literals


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
NEW = MODULE.replace("CALLS", "NOTES").replace("Calls", "Notes").replace("#calls", "#notes")
BODY = '</style>\n<script id="data" type="application/json">'
END = "\nstart();\n</script>"
BASE = PAGE.removesuffix("</script>") + END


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

    def prepare_new(self, files="", module=NEW):
        blobs = [b"1" * 40, files.encode(), f'priv const REPORT_BODY: str = r#"{BODY}"#'.encode(),
                 f'priv const REPORT_END: str = r#"{END}"#'.encode(), MODULE.encode()]
        local = [MODULE.replace("red", "green").encode(), module.encode()]
        with patch("overlay_report.subprocess.check_output", side_effect=blobs), \
                patch.object(Path, "read_bytes", side_effect=local):
            return prepare_overlay(Path("."), ["calls"], "HEAD", ["notes"])

    def test_combine_edits_and_insertions_without_touching_data(self):
        page = BASE.replace('"enableCalls();"', '"enableNotes();"')
        expected = page.replace("red", "green").replace(BODY, "\n#notes { color:red }\n" + BODY)
        expected = expected.replace(END, "\nenableNotes();\n" + END)
        self.assertEqual(self.prepare_new()("functions", page), expected)

    def test_new_modules_are_inserted_in_argument_order(self):
        first = literals("notes", NEW)
        second = {"JS": "z();\n", "CSS": "z {}\n"}
        page = replace_literals("functions", BASE, [], [("z", second), ("notes", first)], (BODY, END))
        self.assertIn(second["JS"] + first["JS"] + END, page)
        self.assertIn(second["CSS"] + first["CSS"] + BODY, page)

    def test_reject_duplicate_requests_existing_modules_and_blood_changes(self):
        for edits, additions in ((["calls"], ["calls"]), ([], ["notes", "notes"])):
            with self.assertRaises(OverlayError):
                prepare_overlay(Path("."), edits, "HEAD", additions)
        with self.assertRaisesRegex(OverlayError, "exists in"):
            self.prepare_new("core/requests/report/notes.blood\n")
        with self.assertRaisesRegex(OverlayError, "Extra code"):
            self.prepare_new(module=NEW + "fn extra() {}")
        parts = literals("notes", NEW)
        with self.assertRaises(OverlayError):
            replace_literals("functions", BASE, [], [("notes", parts), ("clone", parts)], (BODY, END))

    def test_reject_stale_layout_startup_or_partly_built_modules(self):
        apply = self.prepare_new()
        for stale in (
            BASE.replace(BODY, "</style>\n<div></div>" + BODY[len("</style>"):]),
            BASE.replace("start();", "boot();"),
            BASE.replace("start();", "start();\nstart();"),
            BASE + "more",
            BASE.replace(BODY, "#notes { color:red }" + BODY),
            BASE.replace(END, "enableNotes();" + END),
        ):
            with self.subTest(stale=stale), self.assertRaises(OverlayError):
                apply("functions", stale)

    def test_base_anchor_is_a_single_complete_raw_literal(self):
        end = f'priv const REPORT_END: str = r#"{END}"#'
        for text in ("", end[:-2], end + end):
            with self.subTest(text=text), self.assertRaises(OverlayError):
                anchor(text, "END")
        notes = [("notes", literals("notes", NEW))]
        with self.assertRaises(OverlayError):
            replace_literals("functions", BASE, [], notes)
        with self.assertRaises(OverlayError):
            replace_literals("functions", BASE, [("other", "JS", "start();", "boot();")], notes, (BODY, END))


if __name__ == "__main__":
    unittest.main()
