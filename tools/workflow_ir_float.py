"""Verify scalar floating-point operations from instruction lift through optimized SSA and C."""

import argparse
import json
import os
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

from check_argument_names import tokens

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def effects(function):
    """Read the actual evaluation order, independent of value IDs and table order."""
    check.assertIsNone(function["refusal"])
    ops = {op["value"]["id"]: op for op in function["operations"]}
    for block in function["blocks"]:
        for key in block["effects"]:
            op = ops[key]
            check.assertEqual(op["value"]["block"], block["id"])
            yield op["value"], [ops[i]["value"] for i in op["operands"]]


def verify_push(steps):
    sites = ["0x1001dc1", "0x1001dc6", "0x1001dce", "0x1001dd6"]
    chain = [(value, args) for value, args in steps if value["at"] in sites]
    check.assertEqual([(v["at"], v["op"], v["width"]) for v, _ in chain],
                      list(zip(sites, ("float_from_int", "load", "float_add", "store"), (8, 8, 8, 0))))
    for value, args in chain:
        check.assertIsNone(value["float_widths"])
        for arg in args:
            check.assertIsNone(arg["float_widths"])
    (convert, integer), (load, address), (add, operands), (_, stored) = chain
    check.assertEqual([(v["op"], v["width"]) for v in integer], [("zero_extend", 8)])
    check.assertEqual([v["number"] for v in address], [0x10008E8])
    check.assertEqual(operands, [load, convert])
    check.assertEqual(stored[1], add)


def linux(gut):
    # Find the right block even if other lowering changes renumber values.
    lifted = gut("ir", "push")["Ir"]
    match = re.search(r"^  v(\d+):8 = float_add v\d+ v\d+$", lifted["text"], re.M)
    check.assertIsNotNone(match, lifted["warnings"])
    uses = gut("ir-uses", "push", match[1])["IrUses"]
    check.assertIsNone(uses["definition"]["float_widths"])
    check.assertEqual([arg["value"]["at"] for arg in uses["inputs"]], ["0x1001dc6", "0x1001dc1"])
    block = gut("ir-block", "push", str(uses["definition"]["block"]))["IrBlock"]["page"]
    verify_push((op["definition"], [arg["value"] for arg in op["inputs"]])
                for op in block["operations"] if op["live"])
    row, = gut("dump", "0x10008e8", "--count", "8")["Table"]["table"]["rows"]
    check.assertEqual(bytes.fromhex(row["cells"][1]["text"]), struct.pack("<d", 4.5))

    names = ("push", "average_temperature")
    page = gut("export", "ir", *names)["IrExport"]["page"]
    check.assertEqual(page["stage"], "optimized-ssa")
    push, average = page["functions"]
    check.assertIsNone(push["float_result_bytes"])
    check.assertEqual(average["float_result_bytes"], 8)
    verify_push(effects(push))
    floating = [(v, args) for v, args in effects(average) if v["op"].startswith("float_")]
    check.assertCountEqual([(v["op"], v["at"], v["width"], [a["width"] for a in args]) for v, args in floating],
                           [("float_add", "0x1001e87", 8, [8, 8]), ("float_from_int", "0x1001ebd", 8, [4]),
                            ("float_div", "0x1001ec2", 8, [8, 8])])
    quotient, = [v["id"] for v, _ in floating if v["op"] == "float_div"]
    check.assertIn({"Return": {"value": quotient}}, [b["end"] for b in average["blocks"]])
    for function in (push, average):
        check.assertEqual(function["warnings"], [])
        check.assertFalse(any(op["value"]["op"] == "named" for op in function["operations"]))
        for op in function["operations"]:
            check.assertIsNone(op["value"]["float_widths"])
    source = gut("export", "c", *names)["Source"]["functions"]
    push_c, average_c = [f["body"]["Recovered"]["text"] for f in source]
    check.assertNotRegex(push_c["text"] + average_c["text"], r"\b(?:INT2FLOAT|FLOAT_ADD|FLOAT_DIV)\b")
    check.assertIn("double field_40;", push_c["text"])
    check.assertIn("(double)", push_c["text"])
    check.assertRegex(push_c["text"], r"->field_40 = [^;]* \+ [^;]+;")
    spans = tokens(push_c)
    check.assertIn(("4.5", "Number", "0x1001dc6", None), spans)
    check.assertIn(("+", "Punctuation", "0x1001dce", None), spans)
    check.assertIn("double average_temperature(", average_c["text"])
    check.assertIn("double field_40;", average_c["text"])
    check.assertIn("return 0.0;", average_c["text"])
    check.assertRegex(average_c["text"], r"return [^;]+ / [^;]+;")
    check.assertIn(("/", "Punctuation", "0x1001ec2", None), tokens(average_c))
    hidden = gut("decompile", "push", "--hide-casts")["Pseudocode"]["text"]["text"]
    check.assertIn("(double)", hidden)


def windows(gut):
    # UCOMISS tests both operands for NaN, even when both refer to the same register.
    single, wide = gut("export", "ir", "0x140007490", "0x140006900")["IrExport"]["page"]["functions"]
    tests = [(v, args) for v, args in effects(single) if v["at"] == "0x140007494"]
    check.assertEqual(single["warnings"], [])
    check.assertEqual([(v["op"], v["width"], [a["width"] for a in args]) for v, args in tests],
                      [("float_is_nan", 1, [4]), ("float_is_nan", 1, [4]),
                       ("float_equal", 1, [4, 4]), ("float_less", 1, [4, 4])])
    for value, _ in tests:
        check.assertIsNone(value["float_widths"])
    comparison = gut("decompile", "0x140007490")["Pseudocode"]["text"]["text"]
    check.assertIn("isnan(", comparison)
    check.assertNotRegex(comparison, r"FLOAT_(?:NAN|EQUAL|LESS)\(")
    # Check the whole x87 comparison, including the two separate NaN tests.
    extended = [(v["name"], v["op"], v["width"], [a["width"] for a in args], v["float_widths"])
                for v, args in effects(wide) if v["at"] == "0x14000693e" and v["op"] == "named"]
    check.assertCountEqual(extended, [
        ("FLOAT_NAN", "named", 1, [16], {"inputs": [10], "output": 1}),
        ("FLOAT_NAN", "named", 1, [16], {"inputs": [10], "output": 1}),
        ("FLOAT_EQUAL", "named", 1, [16, 16], {"inputs": [10, 10], "output": 1}),
        ("FLOAT_LESS", "named", 1, [16, 16], {"inputs": [10, 10], "output": 1}),
    ])
    check.assertIn(0x14000693E, [w["at"] for w in wide["warnings"] if "FLOAT_LESS" in w["what"]])
    # The source widths of widening conversions must survive independently of the x87 result.
    sources = set()
    for value, args in effects(wide):
        if value["name"] in ("FLOAT2FLOAT", "INT2FLOAT"):
            source, = args
            sources.add((value["name"], source["width"]))
            check.assertEqual(value["width"], 16)
            check.assertEqual(value["float_widths"], {"inputs": [source["width"]], "output": 10})
    check.assertTrue({("FLOAT2FLOAT", 4), ("FLOAT2FLOAT", 8), ("INT2FLOAT", 4)} <= sources, sources)


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return json.loads(subprocess.check_output([executable, "--json", *args], cwd=project, env=env, timeout=60))

    for sample, inspect in (("linux-x86_64/data_types-O0", linux), ("windows-x86_64/data_types-O0.exe", windows)):
        project = folder / Path(sample).parent
        project.mkdir()
        gut("open", ROOT / "samples/bin" / sample)
        inspect(gut)
    print("Verified scalar floating-point SSA, instruction origins, C output and extended precision fallbacks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-ir-float-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve(strict=True))
