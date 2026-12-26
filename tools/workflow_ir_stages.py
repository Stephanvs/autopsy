"""Follow a branch through every rewrite stage and compare optimized IR with the SSA export."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
STAGES = "lift simplify stack cases calls narrow choices loops counters signs optimized".split()
check = TestCase()


def verify_export(gut, listing, graph):
    check.assertIsNone(graph["refusal"])
    blocks = {b["id"]: b for b in graph["blocks"]}
    values = {op["value"]["id"]: op["value"] for op in graph["operations"]}
    check.assertCountEqual(map(int, re.findall(r"^block (\d+),", listing["text"], re.M)), blocks)
    ids = set(map(int, re.findall(r"^  v(\d+):", listing["text"], re.M)))
    check.assertEqual(ids | {c["value"] for c in listing["constants"]}, values.keys())

    definitions = {}
    users = {v: [] for v in values}
    for op in graph["operations"]:
        value = op["value"]
        number = value["id"]
        preds = blocks[value["block"]]["predecessors"] if value["op"] == "phi" else None
        inputs = []
        for i, v in enumerate(op["operands"]):
            slot = dict(index=i, predecessor=preds[i] if preds is not None else None)
            inputs.append(dict(slot, value=values[v]))
            users[v].append({"Operand": dict(slot, value=value)})
        definitions[number] = dict(definition=value, inputs=inputs, live=True)

    for number, block in blocks.items():
        page = gut("ir-block", "gcd", f"b{number}", "--stage", "optimized")["IrBlock"]["page"]
        check.assertEqual(page["block"], number)
        check.assertEqual(page["predecessors"], block["predecessors"])
        check.assertCountEqual(page["successors"], [b for b in blocks if number in blocks[b]["predecessors"]])
        check.assertEqual(page["end_at"], block["end_at"])
        live = [op for op in page["operations"] if op["live"]]
        check.assertEqual(live, [definitions[v] for v in block["phis"] + block["effects"]])
        kind, end = next(iter(block["end"].items()))
        if kind == "Jump":
            expected = {"target": end["to"]}
        elif kind == "Branch":
            expected = dict(end, condition=values[end["condition"]])
            users[end["condition"]].append({kind: dict(block=number, at=block["end_at"])})
        else:
            check.assertEqual(kind, "Return")
            expected = {"value": values[end["value"]]}
            users[end["value"]].append({kind: dict(block=number, at=block["end_at"])})
        check.assertEqual(page["terminator"], {kind: expected})

    for number, value in values.items():
        uses = gut("ir-uses", "gcd", f"v{number}", "--stage", "optimized")["IrUses"]
        check.assertEqual(uses["definition"], value)
        check.assertEqual(uses["inputs"], definitions[number]["inputs"])
        check.assertCountEqual(uses["users"], users[number])


def verify_stages(gut):
    for args in (("ir", "gcd"), ("ir-uses", "gcd", "v14"), ("ir-block", "gcd", "b4")):
        check.assertEqual(gut(*args), gut(*args, "--stage", "lift"))
        error = gut(*args, "--stage", "bogus", status=2)
        check.assertIn("bogus", error)
        check.assertIn("--stage", error)
        rejected = json.loads(gut(args[0], "puts", *args[2:], "--stage", "optimized", status=1))
        check.assertEqual(rejected["reason"], "NotFound")
        check.assertIn("imports puts", rejected["message"])

    graph, = gut("export", "ir", "gcd")["IrExport"]["page"]["functions"]
    listings = {}
    for stage in STAGES:
        ir = gut("ir", "gcd", "--stage", stage)["Ir"]
        listings[stage] = ir
        # A rewrite can renumber both the condition and its block.
        branch = re.search(r"  if v(\d+) go to (\d+), else to (\d+)", ir["text"])
        check.assertIsNotNone(branch, stage)
        value, yes, no = map(int, branch.groups())
        block = int(ir["text"][:branch.start()].rsplit("block ", 1)[1].split(",")[0])
        uses = gut("ir-uses", "gcd", f"v{value}", "--stage", stage)["IrUses"]
        page = gut("ir-block", "gcd", f"b{block}", "--stage", stage)["IrBlock"]["page"]
        for reply in (ir, uses, page):
            check.assertEqual(reply["stage"], stage.capitalize())
            check.assertEqual(reply["at"], graph["at"])
            check.assertEqual(reply["warnings"], graph["warnings"])
        check.assertEqual(uses["definition"]["id"], value)
        check.assertEqual(page["block"], block)
        check.assertEqual(page["terminator"], {"Branch": dict(condition=uses["definition"], yes=yes, no=no)})
        check.assertIn({"Branch": dict(block=block, at=page["end_at"])}, uses["users"])
    check.assertIn(" = load ", listings["lift"]["text"])
    check.assertNotIn(" = load ", listings["stack"]["text"])
    verify_export(gut, listings["optimized"], graph)


def verify_diagnostics(gut):
    # x87 inputs occupy sixteen-byte IR values even when the result is a one-byte predicate.
    name = "0x140006900"
    expected = {
        "FLOAT_ABS": ("0x140006936", 16, {"inputs": [10], "output": 10}),
        "FLOAT_LESS": ("0x14000693e", 1, {"inputs": [10, 10], "output": 1}),
    }
    function, = gut("export", "ir", name)["IrExport"]["page"]["functions"]
    exported = {op["value"]["id"]: op for op in function["operations"]}
    warnings = function["warnings"]
    for op, (at, _, _) in expected.items():
        check.assertIn(int(at, 16), [w["at"] for w in warnings if op in w["what"]])
    check.assertCountEqual(gut("ir", name)["Ir"]["warnings"], warnings)
    for stage in STAGES:
        ir = gut("ir", name, "--stage", stage)["Ir"]
        check.assertCountEqual(ir["warnings"], warnings, stage)
        # Find IDs anew after every rewrite. Both the block and its values can move.
        ids = re.findall(r"^  v(\d+):\d+ = named (FLOAT_ABS|FLOAT_LESS)\b", ir["text"], re.M)
        check.assertCountEqual([op for _, op in ids], expected, stage)
        blocks = {}
        for number, op in ids:
            at, width, original = expected[op]
            query = ("ir-uses", name, number, "--stage", stage)
            uses = gut(*query)["IrUses"]
            check.assertCountEqual(uses["warnings"], warnings, stage)
            value = uses["definition"]
            check.assertEqual((value["id"], value["op"], value["name"], value["at"], value["width"]),
                              (int(number), "named", op, at, width), stage)
            check.assertEqual(value["float_widths"], original, stage)
            inputs = [arg["value"] for arg in uses["inputs"]]
            check.assertEqual([arg["width"] for arg in inputs], [16] * len(original["inputs"]), stage)
            signature = "[p-code bytes 10 -> 10]" if op == "FLOAT_ABS" else "[p-code bytes 10, 10 -> 1]"
            prefix = f"v{number}:{width} = named {op}"
            operands = " ".join(f"v{arg['id']}" for arg in inputs)
            check.assertIn(f"  {prefix} {operands} {signature}\n", ir["text"], stage)
            block = value["block"]
            if block not in blocks:
                page = gut("ir-block", name, str(block), "--stage", stage)["IrBlock"]["page"]
                check.assertCountEqual(page["warnings"], warnings, stage)
                blocks[block] = {row["definition"]["id"]: row for row in page["operations"] if row["live"]}
            row = blocks[block][value["id"]]
            check.assertEqual(row["definition"], value, stage)
            check.assertEqual(row["inputs"], uses["inputs"], stage)
            if stage == "optimized":
                record = exported[value["id"]]
                check.assertEqual(record["value"], value)
                check.assertEqual([exported[key]["value"] for key in record["operands"]], inputs)
                line = f"{prefix} {signature} @{at} in block {block}"
                check.assertIn(line, gut(*query, plain=True))
                check.assertIn(line, gut("ir-block", name, str(block), "--stage", stage, plain=True))


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, status=0, plain=False):
        flags = [] if plain else ["--json"]
        run = subprocess.run([executable, *flags, *args], cwd=project, env=env, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, status, (args, run.stderr))
        if status:
            check.assertFalse(run.stdout)
            return run.stderr.decode("utf-8-sig")
        return run.stdout.decode("utf-8-sig") if plain else json.loads(run.stdout)

    def files():
        return {p: p.read_bytes() for p in project.glob("*.gut/**/*") if p.is_file()}

    for arch, sample, inspect in (("linux-x86_64", "control_flow-O0", verify_stages),
                                  ("windows-x86_64", "data_types-O0.exe", verify_diagnostics)):
        project = folder / sample
        project.mkdir()
        gut("open", ROOT / "samples/bin" / arch / sample)
        before = files()
        check.assertIn(project / f"{sample}.gut/file", before)
        inspect(gut)
        check.assertEqual(files(), before)
    print(f"Verified {len(STAGES)} IR stages, default lift, optimized SSA, diagnostics and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-ir-stages-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve(strict=True))
