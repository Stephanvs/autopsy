"""Compare saved annotations on two copies of the control flow sample."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60).decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    def diff(*options):
        return json.loads(gut("--json", "--project", "later", "diff-notes", "earlier", *options))["DiffNotes"]["page"]

    for project, group in (("earlier", "Math"), ("later", "Arithmetic")):
        sample = folder / project
        shutil.copyfile(ROOT / "samples/bin/linux-x86_64/control_flow-O0", sample)
        gut("open", sample)
        gut("--project", project, "comment", "gcd", "Same note")
        gut("--project", project, "bookmark", "gcd", "Review", "--group", group)
    gut("--project", "earlier", "comment", "gcd", "Inputs", "--position", "before")
    gut("--project", "earlier", "comment", "gcd", "Euclid", "--position", "header")
    gut("--project", "earlier", "--suggest", "comment", "gcd+0x15", "Keep remainder")
    gut("--project", "later", "comment", "gcd", "Result", "--position", "after")
    gut("--project", "later", "comment", "gcd", "Greatest common divisor", "--position", "header")
    gut("--project", "later", "--suggest", "bookmark", "gcd+0x15", "Division")
    gut("--project", "later", "rename", "gcd", "divisor")
    before = files()
    check.assertEqual(len([p for p in before if p.suffix == ".jsonl"]), 4)

    page = diff()
    rows = page["rows"]
    check.assertEqual(page, dict(same=1, changed=2, removed=2, added=3, rows=rows, more=None))
    check.assertEqual([row["at"] for row in rows], ["0x1001f40"] * 5 + ["0x1001f55"] * 2)
    check.assertEqual([row["field"] for row in rows], [
        {"Comment": {"place": "Before"}}, {"Comment": {"place": "After"}}, {"Comment": {"place": "Function"}},
        "Bookmark", "Label", {"Comment": {"place": "Beside"}}, "Bookmark",
    ])
    check.assertEqual([row["change"] for row in rows], [
        {"Removed": {"source": dict(text="Inputs", group=None)}},
        {"Added": {"destination": dict(text="Result", group=None)}},
        {"Changed": {"source": dict(text="Euclid", group=None),
                     "destination": dict(text="Greatest common divisor", group=None)}},
        {"Changed": {"source": dict(text="Review", group="Math"), "destination": dict(text="Review", group="Arithmetic")}},
        {"Added": {"destination": dict(text="divisor", group=None)}},
        {"Removed": {"source": dict(text="Keep remainder", group=None)}},
        {"Added": {"destination": dict(text="Division", group="")}},
    ])
    cursor = ()
    for index in range(0, len(rows), 2):
        part = diff("--limit", "2", *cursor)
        more = str(index + 2) if index + 2 < len(rows) else None
        check.assertEqual(part, dict(page, rows=rows[index:index + 2], more=more))
        cursor = ("--after", part["more"])
    check.assertEqual(diff("--kind", "label", "--kind", "bookmark", "--from", "divisor", "--through", "divisor"),
                      dict(same=0, changed=1, removed=0, added=1, rows=rows[3:5], more=None))
    text = gut("--project", "later", "diff-notes", "earlier")
    check.assertIn('comment header  changed  "Euclid" -> "Greatest common divisor"', text)
    check.assertIn('"Review" in group "Math" -> "Review" in group "Arithmetic"', text)
    check.assertEqual(files(), before)
    print("Verified annotation values, filters, continuation and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-notes-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
