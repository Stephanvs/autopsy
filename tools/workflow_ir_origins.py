"""Check lifted IR constants against the instructions in the control flow sample."""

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

    def gut(*args, refused=False):
        result = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(result.returncode, int(refused), (args, result.stderr))
        if refused:
            check.assertFalse(result.stdout)
            check.assertEqual(json.loads(result.stderr)["reason"], "NotFound")
        return result.stdout.decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*") if p.is_file()}

    def listing(name, inside):
        instructions = dict(re.findall(r"^(0x[0-9a-f]+)  (.*)$", gut("disassemble", name), re.MULTILINE))
        plain = json.loads(gut("--json", "ir", name))["Ir"]
        marked = json.loads(gut("--json", "ir", inside, "--constant-origins"))["Ir"]
        check.assertEqual(marked["at"], plain["at"])
        check.assertEqual(marked["at"], next(iter(instructions)))
        check.assertEqual(plain["warnings"], [])
        check.assertEqual(marked["warnings"], [])
        check.assertEqual(gut("ir", name).splitlines(), plain["text"].splitlines())
        check.assertEqual(gut("ir", name, "--constant-origins").splitlines(), marked["text"].splitlines())
        check.assertEqual(re.sub(r"@(?:0x[0-9a-f]+|\?)", "", marked["text"]), plain["text"])
        for answer, pattern in [(plain, rb"(0x[0-9a-f]+)"), (marked, rb"(0x[0-9a-f]+)@([?]|0x[0-9a-f]+)")]:
            literals = list(re.finditer(pattern, answer["text"].encode()))
            check.assertEqual(len(literals), len(answer["constants"]))
            for match, constant in zip(literals, answer["constants"]):
                check.assertEqual(match.span(1), (constant["from"], constant["to"]))
                check.assertEqual(match[1].decode(), hex(constant["number"]))
                if constant["at"] is not None:
                    check.assertIn(constant["at"], instructions)
                if answer is marked:
                    check.assertEqual(match[2].decode(), constant["at"] or "?")
        for key in ("value", "number", "width", "at"):
            check.assertEqual([c[key] for c in plain["constants"]], [c[key] for c in marked["constants"]])
        return marked, instructions

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    before = files()
    check.assertIn(folder / "control_flow-O0.gut/file", before)

    main, code = listing("main", "0x1002267")
    check.assertIn("MOV ESI,0x54", code["0x1002262"])
    check.assertIn("CALL gcd", code["0x1002267"])
    check.assertRegex(main["text"], r"call 1001f40 v\d+ 0x54@0x1002262 ")
    check.assertEqual([c["at"] for c in main["constants"] if c["number"] == 84], ["0x1002262"])
    check.assertIn("0xffffffff00000000@?", main["text"])

    days, code = listing("days_in_month", "days_in_month+0x33")
    expected = {at for at, text in code.items() if text.startswith("MOV ") and ",0x1f" in text}
    check.assertEqual(len(expected), 7)
    repeated = [c for c in days["constants"] if c["number"] == 31]
    check.assertCountEqual([c["at"] for c in repeated], expected)
    check.assertEqual(len({c["value"] for c in repeated}), 7)
    check.assertTrue(all(c["width"] == 4 for c in repeated))
    gut("--json", "ir", "puts", refused=True)
    gut("--json", "ir", "absent", "--constant-origins", refused=True)
    check.assertEqual(files(), before)
    print("Verified IR constant origins, repeated literals, synthesized values, byte ranges and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-ir-origins-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
