"""Verify an optimized SSA export and its graph references against the control flow sample."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def graph(function):
    check.assertIsNone(function["refusal"])
    blocks = {b["id"]: b for b in function["blocks"]}
    operations = {op["value"]["id"]: op for op in function["operations"]}
    check.assertEqual(len(blocks), len(function["blocks"]))
    check.assertEqual(len(operations), len(function["operations"]))
    check.assertEqual(blocks[0]["predecessors"], [])
    floating = function["float_result_bytes"]
    check.assertIn(floating, (None, 4, 8))
    incoming = {bid: set() for bid in blocks}
    for op in operations.values():
        check.assertLessEqual(set(op["operands"]), operations.keys())
        if op["guarded_by"] is not None:
            check.assertIn(op["guarded_by"], blocks)
    for bid, block in blocks.items():
        for oid in block["phis"] + block["effects"]:
            check.assertEqual(operations[oid]["value"]["block"], bid)
        for oid in block["phis"]:
            check.assertEqual(operations[oid]["value"]["op"], "phi")
            check.assertEqual(len(operations[oid]["operands"]), len(block["predecessors"]))
        end = block["end"]
        if end == "Stop":
            continue
        kind, data = next(iter(end.items()))
        if kind == "Jump":
            incoming[data["to"]].add(bid)
        elif kind == "Branch":
            check.assertIn(data["condition"], operations)
            for target in (data["yes"], data["no"]):
                incoming[target].add(bid)
        elif kind == "Switch":
            check.assertIn(data["index"], operations)
            for case in data["cases"]:
                incoming[case["to"]].add(bid)
            incoming[data["other"]].add(bid)
        else:
            check.assertEqual(kind, "Return")
            if floating is not None:
                check.assertIn(data["value"], operations)
                check.assertEqual(operations[data["value"]]["value"]["width"], floating)
            if data["value"] is not None:
                check.assertIn(data["value"], operations)
    for bid, sources in incoming.items():
        check.assertCountEqual(blocks[bid]["predecessors"], sources)


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return json.loads(subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60))

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    gut("--json", "open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    before = files()
    check.assertTrue(before)
    command = ("export", "ir")
    chosen = gut(*command, "gcd", "gcd+0x15", "main")
    check.assertEqual(chosen, gut("--json", *command, "gcd", "main")["IrExport"]["page"])
    check.assertEqual(chosen["stage"], "optimized-ssa")
    gcd, main = chosen["functions"]
    check.assertEqual([gcd["name"], main["name"]], ["gcd", "main"])
    check.assertIn("rem", {op["value"]["op"] for op in gcd["operations"]})
    check.assertTrue(any(op["value"]["target"] == gcd["at"] for op in main["operations"]))
    callees = gut(*command, "main", "--callees")["functions"]
    expected = gut("--json", "export", "c", "main", "--callees")["Source"]["functions"]
    check.assertEqual([f["at"] for f in callees], [f["at"] for f in expected])
    check.assertEqual(callees[-1], main)
    check.assertIn(gcd, callees)

    whole = gut(*command)
    check.assertIsNone(whole["more"])
    for function in whole["functions"]:
        graph(function)
    rows = gut("--json", "list", "functions", "--limit", "1000")["Table"]["table"]["rows"]
    check.assertEqual([f["at"] for f in whole["functions"]], [r["cells"][0]["text"] for r in rows])
    cursor = ()
    for start in range(0, len(rows), 7):
        page = gut(*command, "--limit", "7", *cursor)
        batch = whole["functions"][start:start + 7]
        more = batch[-1]["at"] if start + 7 < len(rows) else None
        check.assertEqual(page, dict(whole, functions=batch, more=more))
        cursor = ("--after", batch[-1]["at"])
    check.assertEqual(gut(*command, *cursor)["functions"], [])
    check.assertEqual(files(), before)
    print(f"Verified {len(rows)} optimized SSA graphs, {len(callees)} functions with callees, paging and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-export-ir-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve(strict=True))
