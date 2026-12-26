"""Compare saved references at the same addresses in two control flow builds."""

import argparse
import json
import os
from pathlib import Path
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

    earlier, later = "control_flow-O0", "control_flow-O2"
    for project in (earlier, later):
        gut("open", ROOT / "samples/bin/linux-x86_64" / project)
        gut("--project", project, "--suggest", "comment", "main", "Review")
    gut("--project", later, "rename", "main", "runner")
    before = files()
    command = ("--project", later, "diff-references", earlier)

    def diff(*options):
        return json.loads(gut("--json", *command, *options))["DiffReferences"]["page"]

    bounds = ("--from", "runner+0x63", "--through", "runner+0x74")
    page = diff(*bounds)
    rows = page["rows"]
    check.assertEqual(page, dict(same=0, changed=2, removed=2, added=1, rows=rows, more=None))
    check.assertEqual([row["from"] for row in rows], ["0x1001d23", "0x1001d28", "0x1001d29", "0x1001d32", "0x1001d34"])
    check.assertEqual([row["operand"] for row in rows], [0] * 5)
    check.assertEqual([row["change"] for row in rows], [
        {"Changed": {"source": dict(kind="Jump", to="0x1001d3f"), "destination": dict(kind="Call", to="0x1002040")}},
        {"Added": {"destination": dict(kind="Pointer", to="0x1000580")}},
        {"Removed": {"source": dict(kind="Jump", to="0x1001d34")}},
        {"Removed": {"source": dict(kind="Jump", to="0x1001d3f")}},
        {"Changed": {"source": dict(kind="Jump", to="0x1001d36"), "destination": dict(kind="Jump", to="0x1001e78")}},
    ])
    cursor = ()
    for start in range(0, len(rows), 2):
        part = diff(*bounds, "--limit", "2", *cursor)
        more = str(start + 2) if start + 2 < len(rows) else None
        check.assertEqual(part, dict(page, rows=rows[start:start + 2], more=more))
        cursor = ("--after", part["more"])
    check.assertEqual(diff(*bounds, "--kind", "call", "--kind", "pointer"),
                      dict(same=0, changed=1, removed=0, added=1, rows=rows[:2], more=None))
    check.assertEqual(diff(*bounds, "--after", "5"), dict(page, rows=[]))
    text = gut(*command, *bounds, "--limit", "1")
    check.assertIn("0x1001d23  operand 0  changed  jumps to 0x1001d3f -> calls 0x1002040", text)
    check.assertIn("Continue with --after 1", text)

    # Two distinct references from one operand give way to a single jump.
    multi = diff("--from", "runner+0x34", "--through", "runner+0x34")
    check.assertEqual([row["change"] for row in multi["rows"]], [
        {"Added": {"destination": dict(kind="Jump", to="0x1001d3e")}},
        {"Removed": {"source": dict(kind="Read", to="0x1003580")}},
        {"Removed": {"source": dict(kind="Call", to="external:0x1")}},
    ])
    check.assertEqual(files(), before)
    print("Verified reference kinds, targets, multiple links, pagination and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-diff-references-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
