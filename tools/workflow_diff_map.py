"""Compare saved memory maps against the regions listed by each control flow project."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def expected(source, destination):
    """Partition this sample's memory at the union of both sets of boundaries."""
    bounds = sorted({point for start, last in [*source, *destination] for point in (start, last + 1)})
    page = dict(same=0, changed=0, removed=0, added=0, rows=[], more=None)
    for first, end in zip(bounds, bounds[1:]):
        sides = {}
        for side, regions in (("source", source), ("destination", destination)):
            for (start, last), region in regions.items():
                if start <= first <= last:
                    sides[side] = region
        if not sides:
            continue
        if sides.get("source") == sides.get("destination"):
            page["same"] += 1
            continue
        if "source" not in sides:
            kind = "Added"
        elif "destination" not in sides:
            kind = "Removed"
        else:
            kind = "Changed"
        page[kind.lower()] += 1
        page["rows"].append(dict(start=hex(first), last=hex(end - 1), change={kind: sides}))
    return page


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60).decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    def regions(project):
        table = json.loads(gut("--json", "--project", project, "list", "regions"))["Table"]["table"]
        check.assertIsNone(table["more"])
        result = {}
        for row in table["rows"]:
            start, last, rights, name = (cell["text"] for cell in row["cells"])
            access = dict(read="r" in rights, write="w" in rights, execute="x" in rights)
            result[int(start, 16), int(last, 16)] = dict(start=start, last=last, name=name, access=access)
        return result

    earlier, later = "control_flow-O0", "control_flow-O2"
    for project in (earlier, later):
        gut("open", ROOT / "samples/bin/linux-x86_64" / project)
    gut("--project", earlier, "--suggest", "comment", "gcd", "Original")
    gut("--project", later, "rename", "main", "review_start")
    before = files()
    source, destination = regions(earlier), regions(later)
    command = ("--project", later, "diff-map")

    def diff(*options):
        return json.loads(gut("--json", *command, *options))["DiffMap"]["page"]

    page = expected(source, destination)
    rows = page["rows"]
    check.assertTrue(page["changed"] and page["removed"] and page["added"])
    check.assertEqual(diff(earlier), page)
    check.assertEqual(diff(later + ".gut"), expected(destination, destination))
    cursor = ()
    for index in range(0, len(rows), 16):
        part = diff(earlier, "--limit", "16", *cursor)
        more = str(index + 16) if index + 16 < len(rows) else None
        check.assertEqual(part, dict(page, rows=rows[index:index + 16], more=more))
        cursor = ("--after", part["more"])

    one = diff(earlier, "--from", "review_start", "--through", "review_start")
    # The optimized main is sixteen bytes before the older project's .text.
    block = destination[0x1001930, 0x1002025]
    row = dict(start="0x1001cc0", last="0x1001cc0", change={"Added": {"destination": block}})
    check.assertEqual(one, dict(same=0, changed=0, removed=0, added=1, rows=[row], more=None))
    text = gut(*command, earlier, "--limit", "1")
    check.assertIn('0x1000000..=0x100026f  changed  0x1000000..=0x10002a7 r-- "segment 2" -> ', text)
    check.assertIn("Continue with --after 1", text)
    check.assertEqual(files(), before)
    print(f"Verified {len(rows)} disjoint memory map differences, bounds, paging and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-diff-map-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
