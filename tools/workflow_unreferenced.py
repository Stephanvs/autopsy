"""Compare unreferenced entries with individual reference queries on a stripped sample."""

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
        return json.loads(subprocess.check_output([executable, "--json", *args], cwd=folder, env=env, timeout=60))

    def listed(kind, *flags):
        table = gut("list", kind, *flags)["Table"]["table"]
        check.assertEqual(table["columns"], ["address", "name"])
        return [(row["cells"][0]["text"], row["cells"][1]["text"]) for row in table["rows"]], table["more"]

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O2")
    functions, cursor = listed("functions")
    check.assertIsNone(cursor)
    expected = [(at, name) for at, name in functions
                if not gut("references", at, "--limit", "1")["Table"]["table"]["rows"]]
    check.assertLess(len(expected), len(functions))
    check.assertIn(("0x1001930", "entry"), expected)
    check.assertEqual(listed("unreferenced"), (expected, None))

    generated = [(at, name) for at, name in expected if name.startswith("function_")]
    check.assertGreater(len(generated), 2)
    flags = ("--matching", "function_")
    first, cursor = listed("unreferenced", *flags, "--limit", "2")
    check.assertEqual(first, generated[:2])
    check.assertEqual(cursor, first[-1][0])
    rest, cursor = listed("unreferenced", *flags, "--after", cursor)
    check.assertEqual((first + rest, cursor), (generated, None))

    at, name = generated[0]
    gut("rename", at, "reviewed_helper")
    check.assertEqual(listed("unreferenced", "--matching", at), ([(at, "reviewed_helper")], None))
    check.assertEqual(listed("unreferenced", "--matching", name), ([], None))
    check.assertEqual(listed("unreferenced", *flags), (generated[1:], None))
    print(f"Verified {len(expected)} entries without incoming references, generated names, filters and pagination.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    with TemporaryDirectory(prefix="gutted-unreferenced-") as directory:
        verify(Path(directory), executable)
