"""Check executable coverage against independent byte searches in two sample projects."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def figures(size, instructions, data, padding, minimum):
    covered = instructions + data
    tenths = covered * 1000 // size
    return dict(bytes=str(size), instructions=str(instructions), data=str(data), padding=str(padding),
                unmarked=str(size - covered - padding), covered=str(covered),
                percent=f"{tenths // 10}.{tenths % 10}%", below_minimum=covered * 100 < minimum * size)


def verify(folder, executable, arch):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60).decode("utf-8-sig")

    def project_files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    def coverage(*args):
        return json.loads(gut("--json", "check-coverage", *args))["CoverageCheck"]["check"]

    def rows(*args):
        cursor = ()
        while True:
            page = json.loads(gut("--json", *args, *cursor))["Table"]["table"]
            for row in page["rows"]:
                yield [cell["text"] for cell in row["cells"]]
            if page["more"] is None:
                return
            cursor = ("--after", page["more"])

    gut("open", ROOT / "samples/bin" / arch / "control_flow-O0")
    before = project_files()
    check.assertTrue(before)
    regions = [(start, last, name) for start, last, access, name in rows("list", "regions") if "x" in access]
    check.assertGreater(len(regions), 1)
    bounds = ("--from", regions[0][0], "--through", regions[-1][1])
    marked = [{int(at, 16) for at, _ in rows("find", "bytes", "?", "--item", kind, *bounds)}
              for kind in ("code", "data", "padding")]
    counts = []
    for start, last, name in regions:
        addresses = set(range(int(start, 16), int(last, 16) + 1))
        counts.append((len(addresses), *(len(addresses & group) for group in marked)))
    totals = [sum(column) for column in zip(*counts)]
    if arch == "macos-aarch64":
        check.assertGreater(totals[2], 0)
    for minimum in (0, 90, 100):
        options = ("--minimum", str(minimum))
        result = coverage(*options)
        expected = [dict(name=name, start=start, last=last, counts=figures(*values, minimum))
                    for (start, last, name), values in zip(regions, counts)]
        total = figures(*totals, minimum)
        check.assertEqual(result, dict(minimum=minimum, total=total, regions=expected, region_count=len(expected), more=None))
        lines = gut("check-coverage", *options).splitlines()
        check.assertIn("Padding counts as uncovered", lines[0])
        check.assertEqual(len(lines), len(regions) + 2)
        for line, values in zip(lines[1:], [total, *(row["counts"] for row in expected)]):
            check.assertIn(f"{values['covered']}/{values['bytes']} bytes ({values['percent']})", line)
            check.assertEqual("WARNING" in line, values["below_minimum"])
        if minimum == 90:
            check.assertEqual(coverage(), result)
            check.assertEqual(coverage("--limit", "1"), dict(result, regions=expected[:1], more="1"))
            check.assertEqual(coverage("--after", "1"), dict(result, regions=expected[1:]))
    invalid = subprocess.run([executable, "check-coverage", "--minimum", "101"], cwd=folder,
                             env=env, capture_output=True, timeout=60)
    check.assertNotEqual(invalid.returncode, 0)
    check.assertIn(b"--minimum", invalid.stderr)
    check.assertEqual(project_files(), before)
    print(f"{arch} verified {totals[0]} executable bytes in {len(regions)} regions, warnings, paging and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    for arch in ("linux-x86_64", "macos-aarch64"):
        with TemporaryDirectory(prefix="gutted-check-coverage-") as temp:
            verify(Path(temp), executable, arch)
