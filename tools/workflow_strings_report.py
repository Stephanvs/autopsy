"""Verify redirected string reports, selection totals and JSON on both sample architectures."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(folder, executable, arch, needle):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60).decode("utf-8-sig")

    def table(*args):
        page = json.loads(gut("--json", *args))["Table"]["table"]
        check.assertIsNone(page["more"])
        return page["columns"], [[c["text"] for c in row["cells"]] for row in page["rows"]]

    def project_files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    gut("open", ROOT / "samples/bin" / arch / "control_flow-O0")
    before = project_files()
    check.assertTrue(before)
    _, listed = table("list", "strings")
    expected = [[row[0], row[2]] for row in listed]
    check.assertGreater(len(expected), 2)
    columns, rows = table("strings-report")
    check.assertEqual(columns, ["address", "text"])
    check.assertEqual(rows, expected + [["Total", str(len(expected))]])
    check.assertEqual(int(gut("strings-report", "--count")), len(expected))

    output = folder / "strings.txt"
    with output.open("wb") as stream:
        subprocess.run([executable, "strings-report"], cwd=folder, env=env, stdout=stream, check=True, timeout=60)
    saved = output.read_text(encoding="utf-8-sig").splitlines()
    check.assertEqual([line.split(maxsplit=1) for line in saved], rows)

    selected = expected[1:3]
    bounds = ("--from", selected[0][0], "--through", selected[-1][0])
    check.assertEqual(table("strings-report", *bounds)[1], selected + [["Total", "2"]])
    matching = [row for row in expected if needle in row[1]]
    check.assertTrue(matching)
    check.assertEqual(table("strings-report", "--matching", needle)[1], matching + [["Total", str(len(matching))]])
    check.assertEqual(table("strings-report", "--matching", needle, "--count"), (["count"], [[str(len(matching))]]))
    check.assertEqual(gut("strings-report", "--matching", "absent literal 9dd0").strip(), "Total  0")
    check.assertEqual(project_files(), before)
    print(f"{arch} verified {len(expected)} definitions, saved text, JSON, range and filter totals.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    for arch, needle in (("linux-x86_64", "%s%s"), ("macos-aarch64", "printf")):
        with TemporaryDirectory(prefix="gutted-strings-") as temp:
            verify(Path(temp), executable, arch, needle)
