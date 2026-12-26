"""Compare IR block inspection with the full listing and individual value uses."""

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


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refusal=None):
        run = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, int(refusal is not None), (args, run.stderr))
        if refusal:
            check.assertFalse(run.stdout)
            check.assertEqual(json.loads(run.stderr)["reason"], refusal)
        return run.stdout.decode("utf-8-sig")

    def block(place, number):
        return json.loads(gut("--json", "ir-block", place, str(number)))["IrBlock"]["page"]

    def uses(place, value):
        return json.loads(gut("--json", "ir-uses", place, str(value)))["IrUses"]

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    before = files()
    check.assertIn(folder / "control_flow-O0.gut/file", before)
    gcd = json.loads(gut("--json", "ir", "gcd"))["Ir"]
    pages = {}
    for section in gcd["text"].partition("anywhere")[0].split("block ")[1:]:
        header, *body = section.splitlines()
        number, after = header.split(", after")
        page = block("gcd", number)
        pages[int(number)] = page
        check.assertEqual(page["at"], gcd["at"])
        check.assertEqual(page["warnings"], [])
        check.assertEqual(page["block"], int(number))
        check.assertEqual(page["predecessors"], list(map(int, after.split())))
        listing = [re.match(r"  v(\d+):(\d+) = (\w+)", line).groups() for line in body[:-1]]
        definitions = [op["definition"] for op in page["operations"]]
        check.assertEqual([(str(d["id"]), str(d["width"]), d["op"]) for d in definitions], listing)
        check.assertTrue(all(d["block"] == int(number) for d in definitions))
    check.assertEqual(len(pages), 5)
    for number, page in pages.items():
        check.assertCountEqual(page["successors"], [n for n, p in pages.items() if number in p["predecessors"]])
    check.assertEqual(pages[0]["terminator"], {"Jump": {"target": 1}})
    check.assertEqual(pages[2]["terminator"], {"Return": {"value": uses("gcd", 49)["definition"]}})

    loop = pages[4]
    check.assertEqual(block("0x1001f4e", "b4"), loop)
    check.assertEqual(loop["end_at"], "0x1001f4e")
    check.assertEqual(loop["terminator"], {"Branch": {"condition": uses("gcd", 27)["definition"], "yes": 2, "no": 3}})
    check.assertEqual(loop["successors"], [2, 3])
    check.assertEqual([op["definition"]["id"] for op in loop["operations"] if not op["live"]], [51])
    for op in loop["operations"]:
        value = op["definition"]
        if not op["live"]:
            gut("--json", "ir-uses", "gcd", str(value["id"]), refusal="NotFound")
            continue
        detail = uses("gcd", value["id"])
        check.assertEqual(value, detail["definition"])
        check.assertEqual(op["inputs"], detail["inputs"])
    phi = loop["operations"][0]
    check.assertEqual([edge["predecessor"] for edge in phi["inputs"]], [1, 3])
    check.assertEqual(phi["inputs"][1]["value"], phi["definition"])
    text = gut("ir-block", "gcd", "b4")
    check.assertIn("operand 1 from block 3: v14:8 = phi", text)
    check.assertIn("Terminator @0x1001f4e", text)
    check.assertIn("if v27 go to 2, else to 3", text)

    cases = block("days_in_month", 3)
    switch = cases["terminator"]["Switch"]
    check.assertEqual(cases["end_at"], "0x1001d81")
    listing = gut("ir", "days_in_month")
    row = re.search(r"  switch v(\d+): (.+), else to (\d+)", listing)
    check.assertEqual(switch["index"], uses("days_in_month", row[1])["definition"])
    check.assertEqual(switch["other"], int(row[3]))
    check.assertEqual(switch["cases"], [dict(number=int(n), target=int(t)) for n, t in re.findall(r"(\d+) to (\d+)", row[2])])
    check.assertEqual(cases["successors"], list(dict.fromkeys([c["target"] for c in switch["cases"]] + [switch["other"]])))

    main = block("main", 4)
    call, = [op for op in main["operations"] if op["definition"]["at"] == "0x1002267" and op["definition"]["op"] == "call"]
    check.assertEqual(call["definition"]["target"], gcd["at"])
    check.assertEqual(call["inputs"], uses("main", call["definition"]["id"])["inputs"])
    literal = call["inputs"][1]["value"]
    check.assertEqual((literal["number"], literal["at"]), (84, "0x1002262"))
    for invalid in ("b", "b+4", "v4", "0x4", "4294967296"):
        gut("--json", "ir-block", "gcd", invalid, refusal="BadInput")
    for place, number in (("gcd", "b5"), ("gcd", "4294967295"), ("puts", "0"), ("absent", "b0")):
        gut("--json", "ir-block", place, number, refusal="NotFound")
    check.assertEqual(files(), before)
    print("Verified IR block edges, operations, origins, phis, calls, switches, exits and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-ir-block-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
