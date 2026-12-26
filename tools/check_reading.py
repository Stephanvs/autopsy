"""Verify syntax trees, comment history and formatted source across independent CLI calls."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

from check_argument_names import DATA, tokens

ROOT = Path(__file__).resolve().parents[1]
ENTRY = "0x1001f40"
DIVIDE = "0x1001f55"
check = TestCase()


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        proc = subprocess.run([executable, *args], cwd=folder, capture_output=True, timeout=60, env=env)
        check.assertEqual(proc.returncode, 0, (args, proc.stderr))
        return proc.stdout.decode("utf-8-sig")

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    tree = json.loads(gut("--json", "tree", "gcd"))["SyntaxTree"]
    check.assertEqual((tree["at"], tree["warnings"]), (ENTRY, []))
    nodes = tree["nodes"]
    check.assertEqual((nodes[0]["kind"], nodes[0]["detail"]), ("Function", "gcd"))
    check.assertEqual([(n["at"], n["type_name"]) for n in nodes
                       if n["kind"] == "Binary" and n["detail"] == "%"], [(DIVIDE, "unsigned")])

    calls = json.loads(gut("--json", "calls", "snprintf", "--limit", "1"))["SourceMatches"]
    first_call = calls["table"]["rows"][0]["cells"]
    check.assertEqual([c["text"] for c in first_call[:3]], ["0x100214f", "copy_twice", "snprintf"])
    check.assertIn('"%s"', first_call[3]["text"])
    cursor = calls["table"]["more"]
    rest = json.loads(gut("--json", "calls", "snprintf", "--after", cursor))["SourceMatches"]
    check.assertIsNone(rest["table"]["more"])
    second_call = rest["table"]["rows"][0]["cells"][3]
    check.assertIn('"%s%s"', second_call["text"])
    check.assertEqual(second_call["spans"][0]["at"], "0x100216e")

    gut("comment", "gcd+0x15", "Reste π", "--position", "before")
    gut("comment", "gcd+0x15", "a modulo b", "--position", "before", "--append")
    first, extra = "Euclide 東京", "Deux entrées"
    gut("comment", "gcd", first, "--position", "header")
    gut("comment", "gcd", extra, "--position", "header", "--append")
    gut("undo")
    earlier = gut("decompile", "gcd")
    check.assertIn(f"/* {first} */\nunsigned gcd(", earlier)
    check.assertNotIn(extra, earlier)
    gut("redo")
    current = gut("decompile", "gcd").rstrip("\r\n")
    report_row = json.loads(gut("--json", "diagnose", "gcd"))["Table"]["table"]["rows"][0]
    check.assertEqual([c["text"] for c in report_row["cells"]], [
        ENTRY, "gcd", "18", str(len(current.splitlines())), str(len(current.encode("utf-8"))), "ok", "",
    ])
    history = json.loads(gut("--json", "comment-history", "gcd", "--position", "header"))["Table"]["table"]
    rows = [[cell["text"] for cell in row["cells"]] for row in history["rows"]]
    check.assertEqual([row[:2] for row in rows], [[ENTRY, "header"]] * 4)
    both = f"{first}\n{extra}"
    check.assertEqual([row[6:] for row in rows], [
        ["set", "", first], ["set", first, both], ["undo", both, first], ["redo", first, both],
    ])

    style = ("--indent", "2", "--width", "24", "--single-line-prototype", "--show-convention",
             "--braces", "function=next", "--numbers", "hex", "--line-comments")
    result = json.loads(gut("--json", "decompile", "gcd", *style))["Pseudocode"]
    source = result["text"]
    check.assertEqual(result["warnings"], [])
    check.assertTrue(source["text"].startswith(
        f"// {first}\n// {extra}\nunsigned /* __stdcall */ gcd(unsigned a, unsigned b)\n"
        "{\n  while (b != 0x0) {\n    // Reste π\n    // a modulo b\n"
    ), source["text"])
    check.assertTrue(all(len(line) <= 24 for line in source["text"].splitlines()[3:]), source["text"])
    spans = tokens(source)
    check.assertIn(("%", "Punctuation", DIVIDE, None), spans)
    for label, at, place in [(first, ENTRY, "Function"), (extra, ENTRY, "Function"),
                             ("Reste π", DIVIDE, "Before"), ("a modulo b", DIVIDE, "Before")]:
        owner = {"Comment": {"remark": {"at": at, "place": place}}}
        check.assertIn((f"// {label}", "Comment", at, owner), spans)

    check.assertIn(source["text"], gut("export", "c", "gcd", *style))
    html = gut("export", "html", "gcd", "--syntax", *style)
    report = json.loads(html.split(DATA, 1)[1].split("</script>", 1)[0])
    check.assertTrue(report["syntax"])
    check.assertEqual(report["functions"][0]["nodes"], nodes)
    check.assertEqual(report["functions"][0]["source"]["Recovered"]["text"], source)
    print(f"gcd: {len(nodes)} syntax nodes, {len(rows)} header edits, {len(spans)} linked tokens")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    if not args.gut.is_file():
        parser.error(f"Cannot find {args.gut}")
    with TemporaryDirectory(prefix="gutted-reading-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())


if __name__ == "__main__":
    main()
