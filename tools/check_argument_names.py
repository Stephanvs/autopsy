"""Verify optional argument comments, source links and undo in the CLI and both exports."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
DATA = '<script id="data" type="application/json">'
NAMES = "--argument-names"
check = TestCase()


def tokens(source):
    text = source["text"].encode()
    end = 0
    result = []
    for span in source["spans"]:
        start, stop = span["from"], span["to"]
        check.assertTrue(end <= start < stop <= len(text), span)
        result.append((text[start:stop].decode(), span["ink"], span["at"], span["about"]))
        end = stop
    return result


def verify(folder, executable, arch, main, gcd, variable, entry, call, constant):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        proc = subprocess.run([executable, *args], cwd=folder, capture_output=True, timeout=60, env=env)
        check.assertEqual(proc.returncode, 0, (args, proc.stderr))
        return proc.stdout.decode("utf-8-sig")

    def sources(*options):
        decompile = ("decompile", main, *options)
        c = ("export", "c", main, *options)
        html = ("export", "html", main, *options)
        source = json.loads(gut("--json", *decompile))["Pseudocode"]["text"]
        check.assertIn(source["text"], gut(*decompile))
        check.assertIn(source["text"], gut(*c))
        body = json.loads(gut("--json", *c))["Source"]["functions"][0]["body"]
        check.assertEqual(body["Recovered"]["text"], source)
        report = json.loads(gut("--json", *html))["Report"]["report"]
        embedded = gut(*html).split(DATA, 1)[1].split("</script>", 1)[0]
        check.assertEqual(json.loads(embedded), report)
        check.assertEqual(report["functions"][0]["source"]["Recovered"]["text"], source)
        spans = tokens(source)
        check.assertEqual([s for s in spans if s[0] == gcd], [(gcd, "Name", call, {"Name": {"at": entry}})])
        check.assertEqual([s for s in spans if s[0] == "84"], [("84", "Number", constant, None)])
        return source["text"], spans

    gut("open", ROOT / "samples/bin" / arch / "control_flow-O0")
    gut("comment", main, "東京 → 🦀")  # Span offsets count bytes, including this comment.
    original = sources()
    plain = f"{gcd}({variable}, 84)"
    named = f"{gcd}(/* dividend */ {variable}, /* divisor */ 84)"
    check.assertIn(plain, original[0])
    gut("retype", gcd, f"unsigned {gcd}(unsigned dividend, unsigned divisor)")
    default, unlabelled = sources()
    check.assertEqual(default, original[0])
    text, spans = sources(NAMES)
    check.assertEqual(text, default.replace(plain, named))
    owner = {"Prototype": {"at": entry}}
    labels = [span for span in spans if span[3] == owner]
    check.assertEqual(labels, [
        ("/* dividend */", "Comment", call, owner),
        ("/* divisor */", "Comment", call, owner),
    ])
    check.assertEqual([span for span in spans if span[3] != owner], unlabelled)
    gut("undo")
    check.assertEqual(sources(NAMES), original)

    gut("retype", gcd, f"unsigned {gcd}(unsigned dividend, unsigned)")
    partial = f"{gcd}(/* dividend */ {variable}, 84)"
    check.assertIn(partial, gut("decompile", main, NAMES))
    if main == "main":
        gut("retype", "printf", "int printf(const char *format, ...)")
        nested = 'printf(/* format */ "gcd: %u\\n", ' + partial + ');'
        check.assertIn(nested, gut("decompile", main, NAMES))
    print(arch, named)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    if not args.gut.is_file():
        parser.error(f"Cannot find {args.gut}")
    for case in [
        ("linux-x86_64", "main", "gcd", "v2", "0x1001f40", "0x1002267", "0x1002262"),
        ("macos-aarch64", "_main", "_gcd", "v1", "0x100001940", "0x100001dac", "0x100001da8"),
    ]:
        with TemporaryDirectory(prefix="gutted-arguments-") as temp:
            verify(Path(temp).resolve(), args.gut.resolve(), *case)


if __name__ == "__main__":
    main()
