"""Check exact and duplicate symbol matches across saved control_flow builds."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def group(kind, name, old=1, new=1):
    return dict(kind=kind, name=name, source_count=old, destination_count=new,
                confidence=dict(numerator=1, denominator=old * new))


def pair(kind, name, old, new, *, alias=False, spelling=None):
    return {"Unique": dict(group=group(kind, name),
                           source=dict(at=old, name=name, primary=not alias),
                           destination=dict(at=new, name=spelling or name, primary=True))}


def candidates(name, old, new):
    shared = group("Function", name, len(old), len(new))
    return [{"Candidate": dict(group=shared, side=side, symbol=dict(at=at, name=name, primary=True))}
            for side, addresses in (("Source", old), ("Destination", new)) for at in addresses]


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
    command = ("--project", later, "match-symbols", earlier)

    def matches(*options):
        return json.loads(gut("--json", *command, *options))["SymbolMatches"]["page"]

    for project in (earlier, later):
        gut("open", ROOT / "samples/bin/linux-x86_64" / project)
    before = files()
    # O2 has a generated main and entry. Its unnamed stubs borrow import names for display.
    imports = [pair("Import", name, f"external:0x{i}", f"external:0x{i}") for i, name in
               [(1, "__libc_start_main"), (5, "free"), (3, "malloc"), (7, "printf"), (2, "puts"), (4, "snprintf")]]
    check.assertEqual(matches(), dict(unique=6, ambiguous=0, rows=imports, more=None))
    check.assertEqual(files(), before)

    # The original name of gcd stays visible as an alias. The strings are at different addresses.
    gut("--project", earlier, "rename", "gcd", "divisor")
    gut("--project", later, "rename", "0x1001ad0", "gcd_01001AD0")
    for project, address in [(earlier, "0x1000988"), (later, "0x100054f")]:
        gut("--project", project, "--suggest", "rename", address, "fmt::pair@8")
    for place in ("classify", "days_in_month"):
        gut("--project", earlier, "rename", place, "dispatch")
    gut("--project", later, "rename", "0x1001960", "dispatch")
    single = candidates("dispatch", ["0x1001d00", "0x1001d50"], ["0x1001960"])
    check.assertEqual(matches()["rows"][1:4], single)
    gut("--project", later, "rename", "0x1001990", "dispatch")
    before = files()
    check.assertEqual(len(list(folder.glob("*.gut/*.jsonl"))), 4)

    duplicate = candidates("dispatch", ["0x1001d00", "0x1001d50"], ["0x1001960", "0x1001990"])
    data = pair("Data", "fmt::pair@8", "0x1000988", "0x100054f")
    function = pair("Function", "gcd", "0x1001f40", "0x1001ad0", alias=True, spelling="gcd_01001AD0")
    rows = [imports[0], *duplicate, data, imports[1], function, *imports[2:]]
    for flags, selected in [((), rows), (("--unique",), [r for r in rows if "Unique" in r])]:
        page = dict(unique=8, ambiguous=1, rows=selected, more=None)
        check.assertEqual(matches(*flags), page)
        cursor = ()
        for start in range(0, len(selected), 3):
            more = str(start + 3) if start + 3 < len(selected) else None
            part = matches(*flags, "--limit", "3", *cursor)
            check.assertEqual(part, dict(page, rows=selected[start:start + 3], more=more))
            cursor = ("--after", part["more"])
        check.assertEqual(matches(*flags, "--after", str(len(selected))), dict(page, rows=[]))

    text = gut(*command, "--limit", "3")
    check.assertIn("8 unique pairs and 1 ambiguous group", text)
    check.assertIn("2 source, 2 destination, confidence 1/4", text)
    check.assertIn("Continue with --after 3", text)
    check.assertIn("0x1001f40 [alias] -> 0x1001ad0 gcd_01001AD0", gut(*command, "--unique"))
    for options in [("--limit", "0"), ("--after", "+1"), ("--after", "13"), ("--unique", "--after", "9")]:
        gut("--json", *command, *options, refused=True)
    check.assertEqual(files(), before)
    print("Verified 8 unique symbol pairs, duplicate confidence, pagination and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-match-symbols-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
