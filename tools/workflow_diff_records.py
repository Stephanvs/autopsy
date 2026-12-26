"""Verify saved record differences against the five project listings on two ELF builds."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
KINDS = ("Import", "Export", "Relocation", "Problem", "Property")
check = TestCase()


def records(listing):
    """Reconstruct the records for these samples from the independent list commands."""
    # Each key holds the address and any extra identity needed at that address.
    # Properties are global, so only their names participate in matching.
    values = {kind: {} for kind in KINDS}
    symbols = {}
    for at, name, origin in listing("imports"):
        library, version = origin.split()
        symbols[name] = at
        values["Import"][at, ""] = dict(name=name, origin=dict(library=library, version=version, ordinal=None))
    for at, name in listing("exports"):
        values["Export"][at, ""] = dict(name=name)
    for at, data, target in listing("fixups"):
        # All the relocation targets in these two builds are named imports.
        values["Relocation"][at, ""] = dict(bytes=data, to=symbols[target])
    for at, author, cause, subject in listing("problems"):
        check.assertEqual(cause, "unreadable")
        problem = dict(cause="Unreadable", subject=subject)
        values["Problem"][at, (author, cause, subject)] = dict(author=author, problem=problem)
    for name, value, _ in listing("properties"):
        values["Property"][None, name] = dict(name=name, value=value)
    return values


def address(at):
    space, _, offset = (at or "0x0").rpartition(":")
    return space, int(offset, 16)


def expected(source, destination, kinds=KINDS, space=None, first=0, last=2**64 - 1):
    page = dict(same=0, changed=0, removed=0, added=0, rows=[], more=None)
    for kind in kinds:
        left, right = source[kind], destination[kind]
        for key in sorted(left.keys() | right.keys(), key=lambda key: (address(key[0]), key[1])):
            at = key[0]
            where, offset = address(at)
            if space is not None and (at is None or where != space or not first <= offset <= last):
                continue
            if left.get(key) == right.get(key):
                page["same"] += 1
                continue
            change = "added" if key not in left else "removed" if key not in right else "changed"
            page[change] += 1
            page["rows"].append(dict(kind=kind, at=at, source={kind: left[key]} if key in left else None,
                                     destination={kind: right[key]} if key in right else None))
    return page


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refused=False):
        run = subprocess.run([executable, "--json", *args], cwd=folder, env=env, timeout=60, capture_output=True)
        check.assertEqual(run.returncode, int(refused), (args, run.stderr, run.stdout))
        return json.loads(run.stderr if refused else run.stdout)

    def listing(project, name):
        table = gut("--project", project, "list", name, "--limit", "1000")["Table"]["table"]
        check.assertIsNone(table["more"])
        return [[cell["text"] for cell in row["cells"]] for row in table["rows"]]

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    earlier, later = "control_flow-O0", "control_flow-O2"
    for project in (earlier, later):
        gut("open", ROOT / "samples/bin/linux-x86_64" / project)
        gut("--project", project, "--suggest", "bookmark", "main", "Pending")
        gut("--project", project, "comment", "main", "Review")
        if project == later:
            gut("--project", project, "rename", "main", "review_start")
        # The disposable journals share an unreadable line 3. Lines 2 and 4
        # give distinct problems at that same address on opposite sides.
        with (folder / (project + ".gut") / "journal.jsonl").open("ab") as journal:
            journal.write(b"bad line\nbad line\n")
    before = files()
    source = records(lambda name: listing(earlier, name))
    destination = records(lambda name: listing(later, name))
    command = ("--project", later, "diff-records")

    selected = tuple(token for kind in KINDS for token in ("--kind", kind.lower()))

    def diff(*options):
        kinds = () if "--kind" in options else selected
        return gut(*command, earlier, *kinds, *options)["DiffRecords"]["page"]

    page = expected(source, destination)
    rows = page["rows"]
    check.assertEqual([page[key] for key in ("same", "changed", "removed", "added")], [13, 2, 26, 9])
    check.assertEqual(diff("--limit", "1000"), page)
    # All records use one cursor. Check a page that crosses into the name rows.
    by_name = diff("--kind", "name")
    modes = diff("--kind", "mode")
    combined = gut(*command, earlier)["DiffRecords"]["page"]
    check.assertEqual(combined["rows"], rows + by_name["rows"] + modes["rows"])
    for key in ("same", "changed", "removed", "added"):
        check.assertEqual(combined[key], page[key] + by_name[key] + modes[key])
    boundary = gut(*command, earlier, "--limit", "2", "--after", str(len(rows) - 1))["DiffRecords"]["page"]
    check.assertEqual(boundary["rows"], [rows[-1], by_name["rows"][0]])
    check.assertEqual(boundary["more"], str(len(rows) + 1))
    reverse = gut("--project", earlier, "diff-records", later, *selected, "--limit", "1000")
    check.assertEqual(reverse["DiffRecords"]["page"], expected(destination, source))
    check.assertEqual(gut(*command, later + ".gut", *selected)["DiffRecords"]["page"], expected(destination, destination))
    cursor = ()
    for start in range(0, len(rows), 9):
        part = diff("--limit", "9", *cursor)
        more = str(start + 9) if start + 9 < len(rows) else None
        check.assertEqual(part, dict(page, rows=rows[start:start + 9], more=more))
        cursor = ("--after", part["more"])
    check.assertEqual(diff("--after", str(len(rows))), dict(page, rows=[]))

    for kind in KINDS:
        check.assertEqual(diff("--kind", kind.lower()), expected(source, destination, [kind]))
    problems = expected(source, destination, ["Problem"])
    check.assertEqual(diff("--kind", "problem", "--limit", "1"), dict(problems, rows=problems["rows"][:1], more="1"))
    check.assertEqual(diff("--kind", "problem", "--after", "1"), dict(problems, rows=problems["rows"][1:]))
    check.assertEqual(diff("--kind", "property", "--kind", "import", "--kind", "property"),
                      expected(source, destination, ["Import", "Property"]))
    check.assertEqual(diff("--through", "review_start+0x10"), expected(source, destination, space="", last=0x1001cd0))
    check.assertEqual(diff("--from", "external:0x6"), expected(source, destination, space="external", first=6))
    check.assertEqual(diff("--from", "0x10031f0", "--through", "0x1003580", "--kind", "relocation"),
                      expected(source, destination, ["Relocation"], space="", first=0x10031f0, last=0x1003580))
    for bad in [("--limit", "0"), ("--limit", "1001"), ("--after", str(len(rows) + 1)),
                ("--from", "0x20", "--through", "0x10"), ("--from", "0x0", "--through", "external:0x1")]:
        check.assertEqual(gut(*command, earlier, *selected, *bad, refused=True)["reason"], "BadInput")

    text = subprocess.check_output([executable, *command, earlier, *selected, "--limit", "1"],
                                   cwd=folder, env=env, timeout=60).decode("utf-8-sig")
    check.assertIn("13 unchanged, 2 changed, 26 removed, 9 added", text)
    check.assertIn('external:0x6  changed  "atoi" library "libc.so.6" version "GLIBC_2.2.5" -> "strtol"', text)
    check.assertIn("Continue with --after 1", text)
    check.assertEqual(files(), before)
    print(f"Verified {len(rows)} record differences, all five kinds, bounds, cursors and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-diff-records-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
