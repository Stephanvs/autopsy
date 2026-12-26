"""Verify symbol filters, reference counts and pagination across CLI invocations."""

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

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60).decode("utf-8-sig")

    def table(*args):
        return json.loads(gut("--json", *args))["Table"]["table"]

    def symbols(*args):
        page = table("symbols", *args)
        values = [dict(zip(page["columns"], (cell["text"] for cell in row["cells"]), strict=True))
                  for row in page["rows"]]
        return values, page["more"]

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    listed = table("list", "names")
    check.assertEqual(listed["columns"], ["address", "name"])
    primary, more = symbols("--property", "primary")
    check.assertIsNone(more)
    check.assertEqual([[r["address"], r["name"]] for r in primary],
                      [[c["text"] for c in r["cells"]] for r in listed["rows"]])
    check.assertEqual(int(gut("symbols", "--property", "primary", "--count")), len(primary))
    check.assertEqual([r["name"] for r in symbols("--property", "entry")[0]], ["_start", "entry"])

    imports, _ = symbols("--kind", "import", "--origin", "elf", "--name", "p", "--match", "prefix")
    check.assertEqual([r["name"] for r in imports], ["puts", "printf"])
    for row in imports:
        check.assertEqual(row["scope"], "libc.so.6")
        check.assertEqual(int(row["references"]), len(table("references", row["name"])["rows"]))

    gut("rename", "gcd", "math::divisor")
    renamed, _ = symbols("--name", "DIVISOR", "--ignore-case", "--kind", "function", "--origin", "person")
    check.assertEqual([(r["address"], r["name"], r["scope"], r["binding"]) for r in renamed],
                      [("0x1001f40", "math::divisor", "math", "primary")])
    aliases, _ = symbols("--property", "alias", "--origin", "loader", "--name", "gcd", "--match", "exact")
    check.assertEqual([(r["address"], r["references"]) for r in aliases], [("0x1001f40", renamed[0]["references"])])

    args = ("--sort", "references", "--descending", "--property", "referenced")
    expected, _ = symbols(*args)
    counts = [int(row["references"]) for row in expected]
    check.assertEqual(counts, sorted(counts, reverse=True))
    check.assertGreater(min(counts), 0)
    check.assertEqual(int(gut("symbols", *args, "--count")), len(expected))
    first, cursor = symbols(*args, "--limit", "1")
    check.assertEqual(cursor, "1")
    rest, cursor = symbols(*args, "--after", cursor)
    check.assertIsNone(cursor)
    check.assertEqual(first + rest, expected)
    for key in ("name", "kind", "origin"):
        rows, _ = symbols("--sort", key)
        check.assertEqual([r[key] for r in rows], sorted(r[key] for r in rows))
    print("Verified symbol filters, aliases after a rename, reference counts and sorted pages.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-symbols-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
