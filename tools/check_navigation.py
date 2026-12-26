"""Verify that CLI views agree about calls, instruction addresses and graph edges."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return subprocess.check_output([executable, *args], cwd=folder, env=env, timeout=60).decode("utf-8-sig")

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    for kind, place in (("flow", "gcd"), ("callers", "fibonacci"), ("refs-from", "0x1001e43")):
        command = ("graph", kind, place, "--format")
        graph = json.loads(gut(*command, "json"))
        size = len(graph["nodes"])
        edges = Counter((e["from"], e["to"]) for e in graph["edges"])
        matrix = [list(map(int, row.split())) for row in gut(*command, "matrix").splitlines()]
        check.assertEqual(matrix, [[edges[i, j] for j in range(size)] for i in range(size)])
        header, *arcs = gut(*command, "dimacs").splitlines()
        check.assertEqual(header, f'p sp {size} {len(graph["edges"])}')
        check.assertEqual(Counter(arcs), Counter({f"a {i+1} {j+1} 1": n for (i, j), n in edges.items()}))
        if place == "fibonacci":
            check.assertEqual(matrix, [[2, 0], [1, 0]])
            check.assertIn("recursive", gut("call-tree", place))

    tree = ("--json", "call-tree", "puts", "--callers", "--depth", "2", "--limit", "2")
    rows, cursor = [], ()
    for _ in range(3):
        page = json.loads(gut(*tree, *cursor))["Table"]["table"]
        rows.extend(row["cells"] for row in page["rows"])
        cursor = ("--after", page["more"]) if page["more"] else ()
        if not cursor:
            break
    check.assertFalse(cursor)
    check.assertEqual([row[1]["text"] for row in rows], ["puts", "  countdown", "    main", "  copy_twice", "    main"])
    check.assertEqual([row[2]["text"] for row in rows], ["external", "", "leaf", "", "leaf"])
    for address, name, _ in rows:
        check.assertEqual(address["text"], name["spans"][0]["at"])

    sites = json.loads(gut("--json", "call-tree", "copy_twice", "--sites", "--hide", "free",
                           "--hide", "malloc"))["Table"]["table"]["rows"]
    check.assertEqual([row["cells"][3]["text"] for row in sites], ["", "0x100214f", "0x100216e", "0x1002177"])
    calls = json.loads(gut("--json", "calls", "snprintf"))["SourceMatches"]["table"]["rows"]
    check.assertEqual([row["cells"][3]["spans"][0]["about"]["Link"]["link"]["from"] for row in sites[1:3]],
                      [row["cells"][0]["text"] for row in calls])

    for style, address in (("function", "gcd+0x0015"), ("file", "file:0x0F55"), ("absolute", "0x1001F55")):
        page = json.loads(gut("--json", "disassemble", "gcd+0x15", "--count", "1",
                              "--address", style, "--address-width", "4", "--byte-group", "2",
                              "--byte-separator", ":", "--reverse-bytes", "--uppercase"))["Page"]["text"]
        check.assertTrue(page["text"].startswith(f"{address}  F875:F7 "), page["text"])
        span = page["spans"][0]
        check.assertEqual((span["at"], span["about"]["Cover"]["at"]), ("0x1001f55", "0x1001f40"))

    def bookmarks():
        return json.loads(gut("--json", "list", "bookmarks"))["Table"]["table"]["rows"]

    gut("bookmark", "gcd+0x15", "Remainder", "--group", "Arithmetic")
    gut("bookmark", "gcd", "Review parameters", "digits", "--group", "Functions")
    before = bookmarks()
    check.assertEqual(len(before), 3)
    check.assertIn("digits", gut("show", "next-bookmark(gcd, Functions)"))
    gut("remove", "bookmark", "gcd", "digits")
    check.assertEqual(bookmarks(), [before[1]])
    gut("undo")
    check.assertEqual(bookmarks(), before)
    gut("redo")
    check.assertEqual(bookmarks(), [before[1]])
    print("Verified graph exports, paged callers, three address formats and bookmark replay.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-navigation-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
