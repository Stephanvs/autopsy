"""Verify symbolic flag expressions against a header imported into a sample project."""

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

    def gut(*args, refusal=None):
        run = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, int(refusal is not None), (args, run.stderr))
        if refusal:
            check.assertFalse(run.stdout)
            check.assertEqual(json.loads(run.stderr)["reason"], refusal)
        return run.stdout.decode("utf-8-sig")

    def read(name, value):
        args = ("--", value) if value.startswith("-") else (value,)
        page = json.loads(gut("--json", "enum-value", name, *args))["Table"]["table"]
        check.assertEqual(page["columns"], ["enum", "bytes", "value", "bits", "expression"])
        check.assertIsNone(page["more"])
        row, = page["rows"]
        return [cell["text"] for cell in row["cells"]]

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    header = folder / "access.h"
    header.write_text("""\
enum Access : unsigned char { None = 0, Read = 1, Fetch = 1, Write = 2, Both = 3, Execute = 4 };
typedef enum Access Mode;
enum Status : signed char { Bad = -1, Low = -128, Good = 1 };
enum Masks : unsigned char { A = 1, AB = 3, BC = 6, D = 8 };
typedef int Counter;
""", encoding="utf-8")
    gut("import", "types", header.name)
    before = files()
    check.assertTrue(before)
    check.assertEqual(read("Access", "0"), ["enum Access", "1", "0", "0x0", "None"])
    check.assertEqual(read("enum Access", "1")[-1], "Read")
    check.assertEqual(read("Mode", "3")[-1], "Both")
    check.assertEqual(read("Mode", "0x85"), ["enum Access", "1", "133", "0x85", "Read | Execute | 0x80"])
    check.assertIn("Read | Execute | 0x80", gut("enum-value", "Mode", "133"))
    # A and BC cover all three low bits. Prefer A over the redundant overlap in AB.
    check.assertEqual(read("Masks", "0x8f")[-1], "A | BC | D | 0x80")
    check.assertEqual(read("Masks", "0x8b")[-1], "AB | D | 0x80")
    check.assertEqual(read("Status", "0xff"), ["enum Status", "1", "-1", "0xff", "Bad"])
    check.assertEqual(read("Status", "-128"), read("Status", "0x80"))
    for name, value in [("Mode", "0x100"), ("Mode", "-1"), ("Status", "128"), ("Counter", "1")]:
        gut("--json", "enum-value", name, "--", value, refusal="BadInput")
    check.assertEqual(files(), before)
    gut("undo")
    gut("--json", "enum-value", "Mode", "1", refusal="NotFound")
    gut("redo")
    check.assertEqual(read("Mode", "1")[-1], "Read")
    print("Verified exact enum matches, flag combinations, signed ranges, unknown bits and replay.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-enum-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve(strict=True))
