"""Verify optional cast and literal display settings across CLI processes and exports."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

from check_argument_names import DATA, tokens

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(folder, executable, arch, prefix):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60).decode("utf-8-sig")

    def source(name, *options):
        return json.loads(gut("--json", "decompile", name, *options))["Pseudocode"]

    gut("open", ROOT / "samples/bin" / arch / "control_flow-O0")
    main, days, digits = (prefix + name for name in ("main", "days_in_month", "digits"))
    gut("comment", main, "π (int)84", "--position", "header")
    original = source(main)
    check.assertIn("((int64_t *)local_", original["text"]["text"])
    flags = ("--hide-casts", "--numbers", "octal", "--case-labels", "hex", "--integer-suffixes")
    result = source(main, *flags)
    check.assertEqual(result["warnings"], original["warnings"])
    text = result["text"]["text"]
    check.assertIn("/* π (int)84 */", text)
    check.assertNotIn("(int64_t *)", text)
    check.assertNotIn("(uint8_t *)", text)
    check.assertIn(f"int {main}(int a, char **b)", text)
    original_at = next(t[2] for t in tokens(original["text"]) if t[0] == "84")
    check.assertIsNotNone(original_at)
    check.assertIn(("0124ll", "Number", original_at, None), tokens(result["text"]))
    expected = tokens(original["text"])
    index = expected.index(("84", "Number", original_at, None))
    ordinal = sum(t[1] == "Number" for t in expected[:index + 1])
    expected[index] = ("0x54ll", "Number", original_at, None)
    edited = source(main, "--literal", f"{ordinal}=hex")
    check.assertEqual(tokens(edited["text"]), expected)
    check.assertIn("/* π (int)84 */", edited["text"]["text"])

    cases = source(days, *flags)
    check.assertIn("case 0xa: case 0xc:", cases["text"]["text"])
    check.assertIn("return 037;", cases["text"]["text"])
    check.assertIn("a /= 0b1010u;", gut("decompile", digits, "--numbers", "binary", "--integer-suffixes"))
    exported = json.loads(gut("--json", "export", "c", main, days, *flags))["Source"]["functions"]
    html = gut("export", "html", main, days, "--syntax", *flags)
    report = json.loads(html.split(DATA, 1)[1].split("</script>", 1)[0])
    for index, expected in enumerate((result, cases)):
        body = exported[index]["body"]
        check.assertEqual(body["Recovered"], {"text": expected["text"], "warnings": expected["warnings"]})
        check.assertEqual(report["functions"][index]["source"], body)
    nodes = json.loads(gut("--json", "tree", main))["SyntaxTree"]["nodes"]
    check.assertTrue(any(node["kind"] == "Cast" for node in nodes))
    check.assertEqual(report["functions"][0]["nodes"], nodes)
    check.assertEqual(source(main), original)
    print(f"{arch} verified cast visibility, integer and case formatting, linked exports and unchanged syntax")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    for architecture, prefix in (("linux-x86_64", ""), ("macos-aarch64", "_")):
        with TemporaryDirectory(prefix="gutted-style-") as temp:
            verify(Path(temp).resolve(), args.gut.resolve(), architecture, prefix)
