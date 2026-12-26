"""Verify optimized SSA against the function list for every supported 64-bit sample build."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

from workflow_export_ir import graph

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def samples():
    # Name the expected builds so a missing fixture cannot silently reduce coverage.
    for target, levels in [
        ("linux-x86_64", ("O0", "O2")), ("linux-aarch64", ("O2",)),
        ("macos-aarch64", ("O0", "O2")), ("macos-x86_64", ("O2",)),
        ("windows-x86_64", ("O0", "O2")),
    ]:
        suffix = ".exe" if target.startswith("windows-") else ""
        for program in ("control_flow", "data_types"):
            for level in levels:
                yield f"{target}/{program}-{level}{suffix}"


def slot_width(size):
    """The lifter rounds each source width up to a power of two and caps it at 16 bytes."""
    check.assertIs(type(size), int)
    check.assertGreater(size, 0)
    return 1 << (min(size, 16) - 1).bit_length()


def verify_graph(function):
    graph(function)
    # Check the reverse direction too. Every value naming a block must occur there.
    homes = {oid: block["id"] for block in function["blocks"] for oid in block["phis"] + block["effects"]}
    slots = {op["value"]["id"]: op["value"]["width"] for op in function["operations"]}
    signatures = Counter()
    for op in function["operations"]:
        value = op["value"]
        check.assertEqual(value["block"], homes.get(value["id"]), value["id"])
        # A processor-defined operation can share a name with a floating-point opcode.
        widths = value["float_widths"]
        if widths is None:
            continue
        check.assertEqual(value["op"], "named", value["id"])
        check.assertIsInstance(widths, dict)
        inputs, output = widths["inputs"], widths["output"]
        check.assertIsInstance(inputs, list)
        check.assertIn(len(inputs), (1, 2), value["id"])
        check.assertEqual([slot_width(n) for n in inputs], [slots[i] for i in op["operands"]], value["id"])
        check.assertEqual(slot_width(output), value["width"], value["id"])
        signatures[tuple(inputs), output] += 1
    return signatures


def verify(executable, sample):
    with TemporaryDirectory(prefix="gutted-ir-corpus-") as temp:
        folder = Path(temp).resolve()
        env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

        def gut(*args):
            return json.loads(subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60))

        gut("--json", "open", ROOT / "samples/bin" / sample)
        table = gut("--json", "list", "functions", "--limit", "1000")["Table"]["table"]
        check.assertIsNone(table["more"], sample)
        expected = [row["cells"][0]["text"] for row in table["rows"]]
        check.assertTrue(expected, sample)
        check.assertEqual(len(expected), len(set(expected)), sample)

        counts = Counter(samples=1)
        warnings = []
        cursor = ()
        while True:
            page = gut("export", "ir", *cursor)
            check.assertEqual(page["stage"], "optimized-ssa", sample)
            functions = page["functions"]
            check.assertTrue(functions, sample)
            start = counts["graphs"]
            check.assertEqual([f["at"] for f in functions], expected[start:start + len(functions)], sample)
            for function in functions:
                try:
                    counts.update(verify_graph(function))
                except (AssertionError, KeyError) as error:
                    raise AssertionError(f"{sample} {function['name']} at {function['at']}") from error
                counts["graphs"] += 1
                counts["blocks"] += len(function["blocks"])
                counts["operations"] += len(function["operations"])
                counts["warned"] += bool(function["warnings"])
                for warning in function["warnings"]:
                    reason = warning["what"].removeprefix("C has nothing for ").removesuffix(", so it is a call here")
                    warnings.append((reason, f"{sample} {function['name']} at {warning['at']:#x}"))
            if page["more"] is None:
                break
            check.assertEqual(page["more"], functions[-1]["at"], sample)
            cursor = ("--after", page["more"])
        check.assertEqual(counts["graphs"], len(expected), sample)
        return counts, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    totals = Counter()
    reasons = Counter()
    examples = {}
    with ThreadPoolExecutor(max_workers=min(3, os.cpu_count() or 1)) as pool:
        for counts, warnings in pool.map(partial(verify, executable), samples()):
            totals.update(counts)
            for reason, site in warnings:
                reasons[reason] += 1
                examples.setdefault(reason, site)
    print(f"Verified {totals['graphs']} optimized SSA graphs across {totals['samples']} builds "
          f"({totals['blocks']} blocks, {totals['operations']} operations).")
    print(f"{sum(reasons.values())} warnings in {totals['warned']} functions.")
    for reason, count in reasons.most_common(3):
        print(f"  {count} {reason} warnings, including {examples[reason]}")
    # Warnings are deduplicated by name within a function. Count live operations individually.
    signatures = Counter({key: count for key, count in totals.items() if isinstance(key, tuple)})
    print(f"{sum(signatures.values())} floating-point fallback operations by source width in bytes (inputs -> output).")
    for (inputs, output), count in signatures.most_common():
        print(f"  {count:5}  {', '.join(map(str, inputs))} -> {output}")


if __name__ == "__main__":
    main()
