"""Verify exact and duplicate data matches in the two Linux x86-64 control flow builds."""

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

    def gut(*args, refused=False):
        result = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(result.returncode, int(refused), (args, result.stderr))
        if refused:
            check.assertFalse(result.stdout)
            check.assertEqual(json.loads(result.stderr)["reason"], "BadInput")
        return result.stdout.decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    def strings(project):
        table = json.loads(gut("--json", "--project", project, "list", "strings"))["Table"]["table"]
        check.assertIsNone(table["more"])
        items = {}
        for row in table["rows"]:
            address, declaration, text = [c["text"] for c in row["cells"][:3]]
            check.assertNotIn(text, items)
            items[text] = (address, int(declaration.removeprefix("char [").removesuffix("]")))
        return items

    def dump(project, address, length):
        table = json.loads(gut("--json", "--project", project, "dump", address,
                               "--count", str(length), "--columns", "32"))["Table"]["table"]
        return bytes.fromhex(" ".join(row["cells"][1]["text"] for row in table["rows"]))

    earlier, later = "control_flow-O0", "control_flow-O2"
    command = ("--project", later, "match-data", earlier)

    def match(*options):
        return json.loads(gut("--json", *command, *options))["MatchData"]["page"]

    for project in (earlier, later):
        gut("open", ROOT / "samples/bin/linux-x86_64" / project)
    # Replace the five-byte "%s%s" strings with differently typed four-byte items.
    gut("--project", earlier, "retype", "0x1000988", "unsigned int")
    gut("--project", later, "--suggest", "retype", "0x100054f", "int")
    before = files()
    check.assertIn(folder / f"{earlier}.gut/journal.jsonl", before)
    check.assertIn(folder / f"{later}.gut/suggestions.jsonl", before)

    source, destination = strings(earlier), strings(later)
    pairs = [("0x1000988", "0x100054f", 4)]
    check.assertEqual(dump(earlier, "0x1000988", 4), b"%s%s")
    check.assertEqual(dump(later, "0x100054f", 4), b"%s%s")
    for text in source.keys() & destination.keys():
        old, length = source[text]
        new, size = destination[text]
        check.assertEqual(length, size)
        pairs.append((old, new, length))
    check.assertEqual(len(pairs), 24)
    unique = [{"Unique": dict(source=a, destination=b, length=n, confidence=dict(numerator=1, denominator=1))}
              for a, b, n in sorted(pairs, key=lambda pair: int(pair[0], 16))]

    # All fifteen pointer slots contain the same eight visible bytes.
    duplicates = []
    for project, side, addresses in [
        (earlier, "Source", [0x1003580, *range(0x10035a0, 0x10035d8, 8)]),
        (later, "Destination", [0x10031f0, *range(0x1003210, 0x1003240, 8)]),
    ]:
        for address in addresses:
            check.assertEqual(dump(project, hex(address), 8), bytes(8))
            duplicates.append({"Duplicate": dict(group="0x1003580", side=side, at=hex(address), length=8,
                              source_count=8, destination_count=7, confidence=dict(numerator=1, denominator=56))})

    rows = unique + duplicates
    expected = dict(minimum_length=1, unique=24, duplicate=1, rows=rows, more=None,
                    source=dict(total=43, incomplete=0, unmatched=11, too_short=0),
                    destination=dict(total=39, incomplete=0, unmatched=8, too_short=0))
    check.assertEqual(match(), expected)
    check.assertEqual(match("--unique"), dict(expected, rows=unique))
    check.assertEqual(match("--minimum-length", "9"), dict(
        expected, minimum_length=9, unique=13, duplicate=0, rows=[r for r in unique if r["Unique"]["length"] >= 9],
        source=dict(total=43, incomplete=0, unmatched=9, too_short=21),
        destination=dict(total=39, incomplete=0, unmatched=8, too_short=18)))
    cursor = ()
    for start in range(0, len(rows), 5):
        page = match("--limit", "5", *cursor)
        more = str(start + 5) if start + 5 < len(rows) else None
        check.assertEqual(page, dict(expected, rows=rows[start:start + 5], more=more))
        cursor = ("--after", page["more"])
    check.assertEqual(match("--after", str(len(rows))), dict(expected, rows=[]))
    for options in [("--minimum-length", "0"), ("--limit", "0"), ("--after", "+1"), ("--unique", "--after", "25")]:
        gut("--json", *command, *options, refused=True)
    text = gut(*command, "--limit", "25")
    check.assertIn("unique  0x1000988 -> 0x100054f  (4 bytes, confidence 1/1)", text)
    check.assertIn("duplicate 0x1003580  source  0x1003580", text)
    check.assertIn("confidence 1/56", text)
    check.assertIn("Continue with --after 25", text)
    check.assertEqual(files(), before)
    print("Verified 24 unique data pairs, one 8-by-7 group, filters, pagination and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-match-data-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
