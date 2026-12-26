"""Verify function entry claims against project facts, discovery decisions and offline reports."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
DATA = '<script id="data" type="application/json">'
check = TestCase()


def verify(folder, executable, sample, place):
    cache = folder / "cache"
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(cache)}

    def gut(*args, cached=True, refusal=None):
        settings = env if cached else {**env, "GUT_CACHE": ""}
        run = subprocess.run([executable, *args], cwd=folder, env=settings, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, int(refusal is not None), (args, run.stderr))
        if refusal:
            check.assertFalse(run.stdout)
            check.assertEqual(json.loads(run.stderr)["reason"], refusal)
        return run.stdout.decode("utf-8-sig")

    def evidence(entry, *options, cached=True):
        return json.loads(gut("--json", "entry-evidence", entry, *options, cached=cached))["EntryEvidence"]["page"]

    def check_reports(*pages, check_plain=False):
        addresses = [page["at"] for page in pages]
        command = ("export", "html", *addresses)
        if check_plain:
            plain = json.loads(gut("--json", *command))["Report"]["report"]
            check.assertIsNone(plain.get("coverage"))
            check.assertEqual([item["listing"]["at"] for item in plain["functions"]], addresses)
            for item in plain["functions"]:
                check.assertIsNone(item.get("evidence"))

        # Reopening a cached project must give the same evidence as fresh analysis.
        command += ("--coverage",)
        fresh = json.loads(gut("--json", *command, cached=False))["Report"]["report"]
        cached = json.loads(gut("--json", *command))["Report"]["report"]
        for report in (fresh, cached):
            check.assertIsNotNone(report["coverage"])
            check.assertEqual([item["listing"]["at"] for item in report["functions"]], addresses)
            check.assertEqual([item.get("evidence") for item in report["functions"]], list(pages))

        html = gut(*command)
        check.assertEqual(html.count(DATA), 1)
        embedded = json.loads(html.split(DATA, 1)[1].split("</script>", 1)[0])
        check.assertEqual(embedded, cached)

    def table(*args):
        result = json.loads(gut("--json", *args))["Table"]["table"]
        check.assertIsNone(result["more"])
        return [row["cells"] for row in result["rows"]]

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    def cached_files():
        return {p: p.read_bytes() for p in cache.glob("*.cache")}

    gut("open", ROOT / "samples/bin" / sample, cached=False)
    before = files()
    check.assertTrue(before)
    check.assertFalse(cache.exists())
    page = evidence(place, "--limit", "20")
    packed = cached_files()
    check.assertTrue(packed)
    check.assertEqual(evidence(place), page)
    check.assertEqual(evidence(place, cached=False), page)
    check.assertEqual(cached_files(), packed)

    functions = {name["text"]: at["text"] for at, name in table("list", "functions")}
    discovery = json.loads(gut("--json", "discovery"))["Discovery"]["page"]
    check.assertIsNone(discovery["more"])
    trials = {trial["at"]: trial for trial in discovery["rows"]}

    def compare(result, at, author, claim):
        visible = [by["text"] for key, _, by in table("show", at) if key["text"] == "function"]
        check.assertEqual(visible, [author])
        rows = []
        for source, owner, use, _ in table("references", at):
            link = source["spans"][0]["about"]["Link"]["link"]
            kind = {"calls": "Call", "points to": "Pointer"}.get(use["text"])
            if not kind or link["to"] != at:
                continue
            # The samples' direct calls come from flow, and startup pointers from constants.
            rows.append({"from": link["from"], "operand": link["operand"], "kind": kind,
                         "author": "flow" if kind == "Call" else "constants",
                         "unit": {"Function": {"at": functions[owner["text"]]}}, "claims_entry": claim})
        check.assertEqual(result, dict(at=at, author=author, decision=trials.get(at),
                                       trace_truncated=discovery["truncated"], total=len(rows),
                                       claims=len(rows) if claim else 0, rows=rows, more=None))

    if place == "gcd":
        compare(page, "0x1001f40", "elf", False)
        check_reports(page, check_plain=True)
        check.assertEqual([row["from"] for row in page["rows"]], ["0x1002267"])
        text = gut("entry-evidence", place)
        check.assertIn("Function 0x1001f40 recorded by elf", text)
        check.assertIn("0x1002267  call  operand 0  flow  function 0x10021a0  reference only", text)
        gut("--json", "entry-evidence", "gcd+1", refusal="NotFound")
        for bad in [("--limit", "0"), ("--limit", "1001"), ("--after", "2"), ("--after", "bad")]:
            gut("--json", "entry-evidence", place, *bad, refusal="BadInput")
        check.assertEqual(files(), before)

        # Removing the caller withdraws the reference. The ELF entry itself survives.
        gut("remove", "function", "main")
        changed = files()
        check.assertNotEqual(changed, before)
        removed = evidence(place, "--limit", "20")
        check.assertEqual(removed, dict(page, rows=[], total=0))
        check_reports(removed)
        check.assertEqual(table("references", place), [])
        check.assertEqual(files(), changed)
        gut("undo")
        before = files()
        restored = evidence(place, "--limit", "20")
        check.assertEqual(restored, page)
        check_reports(restored)
        check.assertEqual(evidence(place, cached=False), page)
    elif place == "main":
        compare(page, "0x1001cc0", "constants", True)
        check.assertEqual([(r["from"], r["kind"]) for r in page["rows"]], [("0x100194d", "Pointer")])
        check.assertIn("also claimed entry", gut("entry-evidence", place))
        # The optimized build includes a tail jump to puts as well as direct calls.
        stub = "0x1002040"
        calls = evidence(stub, "--limit", "20")
        compare(calls, stub, "flow", True)
        check_reports(page, calls, check_plain=True)
        check.assertEqual(calls["claims"], 13)
        check.assertNotIn("0x1001a46", [r["from"] for r in calls["rows"]])
        cursor = ()
        for start in range(0, calls["total"], 4):
            part = evidence(stub, "--limit", "4", *cursor)
            more = str(start + 4) if start + 4 < calls["total"] else None
            check.assertEqual(part, dict(calls, rows=calls["rows"][start:start + 4], more=more))
            cursor = ("--after", part["more"])
        check.assertEqual(evidence(stub, "--after", "13"), dict(calls, rows=[]))
        check.assertIn("Continue with --after 4", gut("entry-evidence", stub, "--limit", "4"))
        check.assertFalse(trials["0x1001b60"]["accepted"])
        gut("--json", "entry-evidence", "0x1001b60", refusal="NotFound")
    else:
        compare(page, "0x100001aec", "leftover code", False)
        check_reports(page, check_plain=True)
        check.assertEqual(page["total"], 0)
        check.assertTrue(page["decision"]["accepted"])
        check.assertIn(page["decision"]["reason"], gut("entry-evidence", place))
    check.assertEqual(files(), before)
    print(f"{sample} verified entry sources, recorded decisions, offline reports and read-only project access.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    for sample, place in [("linux-x86_64/control_flow-O0", "gcd"), ("linux-x86_64/control_flow-O2", "main"),
                          ("macos-aarch64/control_flow-O2", "function_100001aec")]:
        with TemporaryDirectory(prefix="gutted-entry-evidence-") as temp:
            verify(Path(temp).resolve(), executable, sample, place)
