"""Follow lifted values in both directions using IDs from the control flow sample's IR."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def block_of(text, line):
    """Read the block and its ordered predecessors from the header above a listing row."""
    header = text[:text.index(line)].rsplit("block ", 1)[1].splitlines()[0]
    block, after = header.split(", after")
    return int(block), list(map(int, after.split()))


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refusal=None):
        result = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(result.returncode, int(refusal is not None), (args, result.stderr))
        if refusal:
            check.assertFalse(result.stdout)
            check.assertEqual(json.loads(result.stderr)["reason"], refusal)
        return result.stdout.decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    def listing(place):
        ir = json.loads(gut("--json", "ir", place))["Ir"]
        check.assertEqual(ir["warnings"], [])
        check.assertEqual(ir["text"].splitlines(), gut("ir", place).splitlines())
        return ir

    def uses(place, value):
        answer = json.loads(gut("--json", "ir-uses", place, str(value)))["IrUses"]
        check.assertEqual(answer["warnings"], [])
        check.assertEqual(answer["definition"]["id"], int(str(value).removeprefix("v")))
        return answer

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    before = files()
    check.assertIn(folder / "control_flow-O0.gut/file", before)
    main, gcd, days = map(listing, ("main", "gcd", "days_in_month"))

    # An inline literal's ID comes from the JSON byte range, not the instruction using it.
    literal, = [c for c in main["constants"] if c["number"] == 84]
    call_line = main["text"].encode()[:literal["from"]].splitlines()[-1].decode()
    check.assertRegex(call_line, rf"^  v\d+:8 = call {gcd['at'][2:]} v\d+ $")
    value = uses("main", literal["value"])
    check.assertEqual(value, uses("0x1002267", f"v{literal['value']}"))
    check.assertEqual(value["at"], main["at"])
    check.assertEqual(value["inputs"], [])
    for field in ("number", "width", "at"):
        check.assertEqual(value["definition"][field], literal[field])
    check.assertEqual(value["definition"]["at"], "0x1002262")
    user, = value["users"]
    edge = user["Operand"]
    check.assertEqual(edge["index"], 1)
    call = uses("main", call_line.split(":")[0].strip())
    check.assertEqual(edge["value"], call["definition"])
    check.assertEqual(call["definition"]["target"], gcd["at"])
    check.assertEqual(call["definition"]["at"], "0x1002267")
    check.assertEqual(call["inputs"][1]["value"], value["definition"])
    check.assertIn("constant 0x54 @0x1002262", gut("ir-uses", "main", str(literal["value"])))

    mask = next(c for c in gcd["constants"] if c["number"] == 0xffffffff00000000)
    check.assertIsNone(uses("gcd", mask["value"])["definition"]["at"])
    stack = re.search(r"(v\d+):8 = input Input.StackPointer", gcd["text"])[1]
    check.assertEqual(uses("gcd", stack)["definition"]["location"], "Input.StackPointer")

    # The loop phi reads itself once. Traversal must stop at that direct edge.
    loop = re.search(r"(v\d+):8 = phi (v\d+) \1\b", gcd["text"])
    phi = uses("gcd", loop[1])
    block, predecessors = block_of(gcd["text"], loop[0])
    check.assertEqual(phi["definition"]["block"], block)
    check.assertEqual([e["predecessor"] for e in phi["inputs"]], predecessors)
    check.assertEqual(phi["inputs"][0]["value"]["id"], int(loop[2][1:]))
    check.assertEqual(phi["inputs"][1]["value"], phi["definition"])
    check.assertEqual(phi["users"].count({"Operand": phi["inputs"][1]}), 1)

    for word, kind, site in [("if", "Branch", "0x1001f4e"), ("return", "Return", None)]:
        row = re.search(rf"  {word} (v\d+)\b", gcd["text"])
        block, _ = block_of(gcd["text"], row[0])
        check.assertEqual(uses("gcd", row[1])["users"], [{kind: {"block": block, "at": site}}])

    # The switch index is also passed into the same phi by several distinct predecessors.
    switch = re.search(r"  switch (v\d+):", days["text"])
    block, _ = block_of(days["text"], switch[0])
    index = uses("days_in_month", switch[1])
    merge = re.search(rf"(v\d+):8 = phi (.*\b{switch[1]} {switch[1]}\b.*)", days["text"])
    join, predecessors = block_of(days["text"], merge[0])
    phi = uses("days_in_month", merge[1])
    check.assertEqual(phi["definition"]["block"], join)
    arguments = merge[2].split()
    check.assertEqual([e["value"]["id"] for e in phi["inputs"]], [int(a[1:]) for a in arguments])
    check.assertEqual([e["predecessor"] for e in phi["inputs"]], predecessors)
    expected = [{"Operand": {"index": i, "predecessor": predecessors[i], "value": phi["definition"]}}
                for i, arg in enumerate(arguments) if arg == switch[1]]
    check.assertGreater(len(expected), 1)
    check.assertEqual(index["users"], expected + [{"Switch": {"block": block, "at": "0x1001d81"}}])
    text = gut("ir-uses", "days_in_month", switch[1])
    check.assertIn(f"switch index @0x1001d81 in block {block}", text)
    check.assertEqual(text.count("from block "), len(expected))

    for invalid in ("v", "v+1", "0x1", "v4294967296"):
        gut("--json", "ir-uses", "gcd", invalid, refusal="BadInput")
    for place, value in (("gcd", "v1"), ("gcd", "4294967295"), ("puts", "0"), ("absent", "v0")):
        gut("--json", "ir-uses", place, value, refusal="NotFound")
    check.assertEqual(files(), before)
    print("Verified IR IDs, calls, literal origins, loop and switch phis, terminators, refusals and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-ir-uses-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
