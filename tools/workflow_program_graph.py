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

    def graph(*args):
        return json.loads(gut("program-graph", *args, "--format", "json"))

    def refused(limit, *args):
        command = [executable, "--json", "program-graph", *args, "--max-nodes", str(limit)]
        result = subprocess.run(command, cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(result.returncode, 1, (command, result.stderr))
        check.assertEqual(result.stdout, b"")
        problem = json.loads(result.stderr)
        check.assertEqual(problem["reason"], "BadInput")
        check.assertIn("--max-nodes", problem["message"])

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

    local = graph("--hide-imports", "--max-nodes", str(len(entries)))
    local_keys = {address[2:] for address in entries}
    check.assertEqual(local["nodes"], [node for node in whole["nodes"] if node["key"] in local_keys])
    check.assertEqual(calls(local), [edge for edge in expected if edge[1] in local_keys])
    check.assertEqual(len(local["edges"]), 12)
    check.assertEqual(graph("--max-nodes", "65536"), whole)
    refused(0)
    refused(65537)
    refused(len(entries))
    refused(len(entries) - 1, "--hide-imports")

    # A stub and its import may share a name. Select the external node by its address.
    puts, = [node for node in whole["nodes"] if node["kind"] == "external" and node["text"] == prefix + "puts"]
    external = "external:0x" + puts["key"].split(":")[1]
    fib, gcd, copy = [prefix + name for name in ("fibonacci", "gcd", "copy_twice")]
    selected = graph(fib, gcd, copy, external, fib + "+4")
    check.assertEqual([node["text"] for node in selected["nodes"]], [fib, gcd, copy, puts["text"]])
    keys = {node["key"] for node in selected["nodes"]}
    check.assertCountEqual(calls(selected), [edge for edge in expected if edge[0] in keys and edge[1] in keys])
    check.assertEqual([(edge["from"], edge["to"]) for edge in selected["edges"]], [(0, 0), (0, 0), (2, 3)])
    stub, = [node for node in local["nodes"] if node["kind"] == "thunk" and node["text"] == puts["text"]]
    selection = (external, copy, "0x" + stub["key"], fib, fib + "+4", "--hide-imports")
    hidden = graph(*selection, "--max-nodes", "3")
    check.assertEqual(hidden["nodes"], [selected["nodes"][2], stub, selected["nodes"][0]])
    check.assertEqual([(edge["from"], edge["to"]) for edge in hidden["edges"]], [(2, 2), (2, 2)])
    refused(2, *selection)
    empty = graph(external, "--hide-imports")
    check.assertEqual((empty["nodes"], empty["edges"]), ([], []))
    check.assertEqual(graph(gcd)["edges"], [])
    check.assertIn(b"digraph gutted", gut("program-graph", gcd))
    laid_out = json.loads(gut("program-graph", fib, gcd, "--format", "json", "--layout", "circle"))
    check.assertTrue(all("x" in node and "y" in node for node in laid_out["nodes"]))
    check.assertEqual(graph(), whole)
    print(f"{arch} verified {len(entries)} local functions, {len(expected)} call sites, hidden imports and node limits.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path)
    executable = parser.parse_args().gut.resolve(strict=True)
    for architecture, prefix in (("linux-x86_64", ""), ("macos-aarch64", "_")):
        with TemporaryDirectory(prefix="gutted-program-graph-") as directory:
            verify(Path(directory), executable, architecture, prefix)
