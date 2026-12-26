"""Verify fuzzy symbol scores and paging against two saved control_flow builds."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def pair(kind, source, destination, *, suffix=""):
    def grams(name):
        return {name[i:i + 3] for i in range(len(name) - 2)}

    old, new = grams(source[1]), grams(destination[1])
    return dict(kind=kind, source=dict(at=source[0], name=source[1], primary=True),
                destination=dict(at=destination[0], name=destination[1] + suffix, primary=True),
                score=dict(numerator=2 * len(old & new), denominator=len(old) + len(new)))


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refused=False):
        result = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(result.returncode, int(refused), (args, result.stderr))
        if refused:
            check.assertFalse(result.stdout)
            check.assertEqual(json.loads(result.stderr)["reason"], "BadInput")
        return result.stdout.decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    earlier, later = "control_flow-O0", "control_flow-O2"
    command = ("--project", later, "similar-symbols", earlier)

    def matches(*options):
        return json.loads(gut("--json", *command, *options))["SimilarSymbols"]["page"]

    for project in (earlier, later):
        gut("open", ROOT / "samples/bin/linux-x86_64" / project)
    printf, snprintf = ("external:0x7", "printf"), ("external:0x4", "snprintf")
    imports = [pair("Import", printf, snprintf), pair("Import", snprintf, printf)]
    check.assertEqual(matches(), dict(minimum_score=60, total=2, rows=imports, more=None))

    for name in ("gcd", "classify"):
        gut("--project", earlier, "rename", name, "read_field")
    gut("--project", later, "rename", "0x1001ad0", "read_fields_01001ad0")
    old, new = ("0x1000988", "fmt::pair@8"), ("0x100054f", "fmt::pair@9")
    for project, symbol in [(earlier, old), (later, new)]:
        gut("--project", project, "--suggest", "rename", *symbol)
    before = files()
    functions = [pair("Function", (at, "read_field"), ("0x1001ad0", "read_fields"), suffix="_01001ad0")
                 for at in ("0x1001d00", "0x1001f40")]
    rows = [*functions, pair("Data", old, new), *imports]
    for minimum, total in [(60, 5), (80, 5), (81, 3), (89, 2), (95, 0), (100, 0)]:
        options = ("--minimum-score", str(minimum))
        page = dict(minimum_score=minimum, total=total, rows=rows[:total], more=None)
        check.assertEqual(matches(*options), page)
        check.assertEqual(matches(*options, "--after", str(total)), dict(page, rows=[]))

    cursor = ()
    for index, row in enumerate(rows):
        page = matches("--limit", "1", *cursor)
        more = str(index + 1) if index + 1 < len(rows) else None
        check.assertEqual(page, dict(minimum_score=60, total=5, rows=[row], more=more))
        cursor = ("--after", page["more"])
    text = gut(*command, "--limit", "1")
    check.assertIn("5 similar symbol pairs at 60%", text)
    check.assertIn("0x1001d00 read_field -> 0x1001ad0 read_fields_01001ad0  (score 16/17)", text)
    check.assertIn("Continue with --after 1", text)
    for options in [("--minimum-score", "0"), ("--minimum-score", "101"), ("--after", "6"),
                    ("--after", "+1"), ("--limit", "0"), ("--limit", "1001")]:
        gut("--json", *command, *options, refused=True)
    check.assertEqual(files(), before)
    print("Verified 5 similar symbol pairs, thresholds, tie ordering and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-similar-symbols-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
