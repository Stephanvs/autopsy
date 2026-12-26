"""Verify immediate searches against decoded operands and typed sample bytes."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(folder, executable, arch, prefix):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return json.loads(subprocess.check_output([executable, "--json", *args], cwd=folder, env=env, timeout=60))

    def immediate(query, *options):
        args = (*options, "--", query) if query.startswith("-") else (query, *options)
        table = gut("find", "immediate", *args)["Table"]["table"]
        check.assertEqual(table["columns"], ["address", "value or instruction"])
        rows = []
        for row in table["rows"]:
            address, line = row["cells"]
            check.assertEqual(address["spans"][0]["at"], address["text"])
            rows.append((address["text"], line["text"]))
        return rows, table["more"]

    sample = ROOT / "samples/bin" / arch / "control_flow-O0"
    gut("open", sample)
    scope = ("--function", prefix + "countdown")
    # Derive the expected rows from the original instruction search. Numbers in
    # register names and labels are not operands, even when the digits match.
    listing = gut("find", "instruction", "*", "--wildcard", *scope)["Table"]["table"]
    check.assertIsNone(listing["more"])
    decoded = []
    for row in listing["rows"]:
        address, line = row["cells"]
        text = line["text"].encode("utf-8")
        values = {int(text[s["from"]:s["to"]], 0) for s in line["spans"] if s["ink"] == "Number"}
        decoded.append(((address["text"], line["text"]), values))

    def matching(low, high):
        return [row for row, values in decoded if any(low <= value <= high for value in values)]

    positive = matching(4, 4)
    negative = matching(-4, -4)
    check.assertTrue(positive and matching(5, 5))
    check.assertEqual(len(negative), 2)
    check.assertEqual(immediate("4", *scope), (positive, None))
    check.assertEqual(immediate("-4", *scope), (negative, None))
    check.assertEqual(immediate("0x4..5", *scope), (matching(4, 5), None))
    check.assertEqual(immediate("-4..4", *scope), (matching(-4, 4), None))

    # In both countdowns the two negative displacements precede the positive operands.
    expected = negative + positive
    first, cursor = immediate("4", *scope, "--magnitude", "--limit", "1")
    check.assertEqual(first, expected[:1])
    check.assertEqual(cursor, first[0][0])
    rest, cursor = immediate("4", *scope, "--magnitude", "--after", cursor)
    check.assertEqual((first + rest, cursor), (expected, None))
    bounds = ("--from", negative[-1][0], "--through", positive[0][0])
    check.assertEqual(immediate("4", "--magnitude", *bounds), (expected[1:3], None))

    # Change only the disposable project. The ELF and Mach-O magic numbers are
    # independent of the disassembler, and both samples are little endian.
    header = "offset:0x0"
    with sample.open("rb") as binary:
        raw = binary.read(4)
    magic = hex(int.from_bytes(raw, "little"))
    gut("retype", header, "unsigned int")
    bounds = ("--from", header, "--through", header)
    line = gut("disassemble", header, "--count", "1")["Page"]["text"]["text"].splitlines()[-1]
    address, typed = line.split(maxsplit=1)
    check.assertEqual(typed, "uint32_t " + magic)
    check.assertEqual(immediate(magic, *bounds), ([(address, typed)], None))
    signed = int.from_bytes(raw, "little", signed=True)
    if signed < 0:
        gut("retype", header, "int")
        check.assertEqual(immediate(str(signed), *bounds), ([(address, f"int32_t {signed}")], None))
        check.assertEqual(immediate(magic, *bounds), ([], None))
    gut("retype", header, "float")
    check.assertEqual(immediate(magic, *bounds), ([], None))
    print(f"{arch} verified immediate values, signed ranges, magnitudes, pagination and integer data.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    for arch, prefix in (("linux-x86_64", ""), ("macos-aarch64", "_")):
        with TemporaryDirectory(prefix="gutted-immediate-") as directory:
            verify(Path(directory), executable, arch, prefix)
