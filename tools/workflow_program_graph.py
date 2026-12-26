"""Compare whole and induced call graphs with the function list and individual call graphs."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def calls(graph):
    keys = [node["key"] for node in graph["nodes"]]
    check.assertEqual(len(keys), len(set(keys)))
    check.assertTrue(all(edge["kind"] == "call" for edge in graph["edges"]))
    return [(keys[edge["from"]], keys[edge["to"]], edge["key"]) for edge in graph["edges"]]


def verify(folder, executable, arch, prefix):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60)

    def graph(*functions):
        return json.loads(gut("program-graph", *functions, "--format", "json"))

    gut("open", ROOT / "samples/bin" / arch / "control_flow-O0")
    whole = graph()
    table = json.loads(gut("--json", "list", "functions"))["Table"]["table"]
    check.assertIsNone(table["more"])
    entries = [row["cells"][0]["text"] for row in table["rows"]]
    check.assertEqual(["0x" + node["key"] for node in whole["nodes"] if node["kind"] != "external"], entries)
    expected = []
    for entry in entries:
        expected.extend(calls(json.loads(gut("graph", "calls", entry, "--format", "json"))))
    check.assertEqual(calls(whole), expected)
    check.assertEqual(len(expected), len(set(expected)))

    # A stub and its import may share a name. Select the external node by its address.
    puts, = [node for node in whole["nodes"] if node["kind"] == "external" and node["text"] == prefix + "puts"]
    external = "external:0x" + puts["key"].split(":")[1]
    fib, gcd, copy = [prefix + name for name in ("fibonacci", "gcd", "copy_twice")]
    selected = graph(fib, gcd, copy, external, fib + "+4")
    check.assertEqual([node["text"] for node in selected["nodes"]], [fib, gcd, copy, puts["text"]])
    keys = {node["key"] for node in selected["nodes"]}
    check.assertCountEqual(calls(selected), [edge for edge in expected if edge[0] in keys and edge[1] in keys])
    check.assertEqual([(edge["from"], edge["to"]) for edge in selected["edges"]], [(0, 0), (0, 0), (2, 3)])
    check.assertEqual(graph(gcd)["edges"], [])
    check.assertIn(b"digraph gutted", gut("program-graph", gcd))
    laid_out = json.loads(gut("program-graph", fib, gcd, "--format", "json", "--layout", "circle"))
    check.assertTrue(all("x" in node and "y" in node for node in laid_out["nodes"]))
    check.assertEqual(graph(), whole)
    print(f"{arch} verified {len(entries)} local functions, {len(expected)} call sites and an induced graph.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path)
    executable = parser.parse_args().gut.resolve(strict=True)
    for architecture, prefix in (("linux-x86_64", ""), ("macos-aarch64", "_")):
        with TemporaryDirectory(prefix="gutted-program-graph-") as directory:
            verify(Path(directory), executable, architecture, prefix)
