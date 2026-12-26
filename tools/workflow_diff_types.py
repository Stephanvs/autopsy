"""Compare saved local types and members after the imported headers are gone."""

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

EARLIER = """\
typedef unsigned Count;
typedef int Same;
enum State : signed char { Bad = -1, Ready = 1, Gone = 2 };
struct Packet { unsigned count; unsigned flags:3; char data[2]; };
union Payload { char bytes[8]; unsigned code; };
int process(Count count);
struct Legacy { int old; };
"""

LATER = """\
struct Fresh { int next; };
typedef int Same;
typedef int Count;
int process(Count total);
union Payload { char bytes[8]; int code; };
struct Packet { unsigned count; unsigned flags:4; char data[4]; };
enum State : signed char { Bad = -2, Ready = 1, New = 2 };
"""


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

    def diff(*options):
        return json.loads(gut("--json", "--project", "later", "diff-types", "earlier", *options))["DiffTypes"]["page"]

    for project, text in (("earlier", EARLIER), ("later", LATER)):
        sample = folder / project
        shutil.copyfile(ROOT / "samples/bin/linux-x86_64/control_flow-O0", sample)
        gut("open", sample)
        header = folder / "packet.h"
        header.write_text(text, encoding="utf-8")
        options = ("--suggest",) if project == "later" else ()
        gut("--project", project, *options, "import", "types", header.name)
        header.unlink()
    before = files()
    check.assertIn(folder / "earlier.gut/journal.jsonl", before)
    check.assertIn(folder / "later.gut/suggestions.jsonl", before)

    page = diff()
    rows = page["rows"]
    check.assertEqual(page, dict(types=dict(same=1, changed=5, removed=1, added=1),
                                 members=dict(same=3, changed=4, removed=2, added=2), rows=rows, more=None))
    check.assertEqual([(r["name"], r["member"], next(iter(r["change"]))) for r in rows], [
        ("Count", None, "Changed"), ("enum State", None, "Changed"), ("enum State", "Bad", "Changed"),
        ("enum State", "Gone", "Removed"), ("enum State", "New", "Added"), ("process", None, "Changed"),
        ("struct Fresh", None, "Added"), ("struct Fresh", "next", "Added"),
        ("struct Legacy", None, "Removed"), ("struct Legacy", "old", "Removed"),
        ("struct Packet", None, "Changed"), ("struct Packet", "data", "Changed"),
        ("struct Packet", "flags", "Changed"), ("union Payload", None, "Changed"), ("union Payload", "code", "Changed"),
    ])
    check.assertEqual(rows[2]["change"]["Changed"], dict(source={"Enumerator": dict(index=0, value="-1")},
                                                        destination={"Enumerator": dict(index=0, value="-2")}))
    for side, width, count in (("source", 3, 2), ("destination", 4, 4)):
        flags = rows[12]["change"]["Changed"][side]["Field"]
        check.assertEqual((flags["offset"], flags["bits"]), (4, dict(first=0, count=width)))
        check.assertEqual(rows[11]["change"]["Changed"][side]["Field"]["of"]["Array"]["count"], count)
    cursor = ()
    for i in range(0, len(rows), 4):
        more = str(i + 4) if i + 4 < len(rows) else None
        check.assertEqual(diff("--limit", "4", *cursor), dict(page, rows=rows[i:i + 4], more=more))
        cursor = ("--after", more)
    check.assertEqual(diff("--after", str(len(rows))), dict(page, rows=[], more=None))
    check.assertEqual(diff("--name", "PACK", "--ignore-case", "--kind", "union", "--kind", "struct"),
                      dict(types=dict(same=0, changed=1, removed=0, added=0),
                           members=dict(same=1, changed=2, removed=0, added=0), rows=rows[10:13], more=None))
    for options in [("--limit", "0"), ("--after", "+1"), ("--after", "16")]:
        gut("--json", "--project", "later", "diff-types", "earlier", *options, refused=True)
    text = gut("--project", "later", "diff-types", "earlier")
    check.assertIn("enum State.Bad  changed  #1 = -1 -> #1 = -2", text)
    check.assertIn("struct Packet.flags  changed  #2 +4 bit 0 : 3 uint32_t -> #2 +4 bit 0 : 4 uint32_t", text)
    check.assertEqual(files(), before)
    print("Verified saved types, member layout, signed enum values, pagination, filters and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-diff-types-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
