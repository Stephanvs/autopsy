"""Verify name differences against the symbol tables of two copies of one ELF file."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/bin/linux-x86_64/control_flow-O0"
check = TestCase()


def names(table):
    """Primary names match by address. Each alias also needs its own spelling."""
    check.assertIsNone(table["more"])
    result = {}
    for row in table["rows"]:
        symbol = dict(zip(table["columns"], (cell["text"] for cell in row["cells"]), strict=True))
        check.assertIn(symbol["binding"], ("primary", "alias"))
        primary = symbol["binding"] == "primary"
        # This ELF's exports include both functions and data. Visibility identifies the stored role.
        role = "Export" if symbol["visibility"] == "export" else symbol["kind"].capitalize()
        check.assertIn(role, ("Label", "Function", "Import", "Export", "Section"))
        key = symbol["address"], "" if primary else symbol["name"]
        check.assertNotIn(key, result)
        result[key] = dict(Name=dict(name=symbol["name"], role=role, author=symbol["origin"], primary=primary))
    return result


def address(at):
    space, _, offset = at.rpartition(":")
    return space, int(offset, 16)


def expected(source, destination, space=None, first=0, last=2**64 - 1):
    page = dict(same=0, changed=0, removed=0, added=0, rows=[], more=None)
    for key in sorted(source.keys() | destination.keys(), key=lambda key: (address(key[0]), key[1])):
        at = key[0]
        where, offset = address(at)
        if space is not None and (where != space or not first <= offset <= last):
            continue
        left, right = source.get(key), destination.get(key)
        if left == right:
            page["same"] += 1
            continue
        page["added" if left is None else "removed" if right is None else "changed"] += 1
        page["rows"].append(dict(kind="Name", at=at, source=left, destination=right))
    return page


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        run = subprocess.run([executable, "--json", *args], cwd=folder, env=env, timeout=60, capture_output=True)
        check.assertEqual(run.returncode, 0, (args, run.stderr))
        return json.loads(run.stdout)

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    def symbols(project):
        return names(gut("--project", project, "symbols", "--limit", "1000")["Table"]["table"])

    def diff(*options, source="earlier", destination="later"):
        answer = gut("--project", destination, "diff-records", source, "--kind", "name", *options)
        return answer["DiffRecords"]["page"]

    for project in ("earlier", "later"):
        sample = folder / project
        shutil.copyfile(SAMPLE, sample)
        gut("open", sample)
    edit = ("--project", "later")
    gut(*edit, "rename", "_start", "program::start")
    gut(*edit, "--suggest", "rename", "classify", "classify")
    gut(*edit, "remove", "name", "countdown")
    gut(*edit, "--suggest", "rename", "gcd", "suggested_gcd")
    gut(*edit, "rename", "gcd", "math::divisor")
    gut(*edit, "rename", "gcd+0x15", "math::step")
    gut(*edit, "--suggest", "rename", "main", "pending::entry")
    gut(*edit, "rename", "external:0x2", "io::write_line")
    before = files()
    check.assertIn(folder / "later.gut/journal.jsonl", before)
    check.assertIn(folder / "later.gut/suggestions.jsonl", before)
    source, destination = symbols("earlier"), symbols("later")
    page = expected(source, destination)
    rows = page["rows"]
    check.assertEqual([page[key] for key in ("same", "changed", "removed", "added")], [20, 5, 1, 6])
    check.assertEqual([destination["0x1001f40", alias]["Name"]["author"]
                       for alias in ("", "gcd", "suggested_gcd")], ["person", "elf", "assistant"])
    check.assertEqual(destination["0x1001f40", ""]["Name"]["name"], "math::divisor")
    check.assertNotIn(("0x1001f55", ""), source)  # Only an address-derived display name before the edit.
    check.assertNotIn(("0x1001e10", ""), destination)
    check.assertEqual(diff(), page)
    check.assertEqual(diff(source="later", destination="earlier"), expected(destination, source))
    check.assertEqual(diff(source="later.gut"), expected(destination, destination))
    check.assertEqual(diff("--from", "math::divisor", "--through", "math::divisor", "--kind", "name"),
                      expected(source, destination, "", 0x1001f40, 0x1001f40))
    check.assertEqual(diff("--through", "math::step"), expected(source, destination, "", last=0x1001f55))
    check.assertEqual(diff("--from", "external:0x2"), expected(source, destination, "external", first=2))

    # Split the primary and aliases at gcd across two pages.
    cursor = ()
    for start in range(0, len(rows), 5):
        part = diff("--limit", "5", *cursor)
        more = str(start + 5) if start + 5 < len(rows) else None
        check.assertEqual(part, dict(page, rows=rows[start:start + 5], more=more))
        cursor = ("--after", part["more"])
    check.assertEqual(diff("--after", str(len(rows))), dict(page, rows=[]))
    check.assertEqual(files(), before)
    print(f"Verified {len(rows)} name differences, ownership, aliases, range filters, paging and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-diff-names-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
