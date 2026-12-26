"""Cross-check recorded function discovery against project facts and cached HTML exports."""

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


def verify(folder, executable, arch, level):
    sample = ROOT / "samples/bin" / arch / f"control_flow-{level}"
    cache = folder / "cache"
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(cache)}

    def gut(*args, cached=True):
        settings = env if cached else {**env, "GUT_CACHE": ""}
        return subprocess.check_output([executable, *args], cwd=folder, env=settings, timeout=60).decode("utf-8-sig")

    def rows(*args):
        table = json.loads(gut("--json", *args))["Table"]["table"]
        check.assertIsNone(table["more"])
        return [[cell["text"] for cell in row["cells"]] for row in table["rows"]]

    def project_files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    # The first export must run the analysis itself. The next process can reuse its saved result.
    gut("open", sample, cached=False)
    before = project_files()
    check.assertTrue(before)
    check.assertFalse(cache.exists())
    command = ("export", "html", "--coverage", "--limit", "1")
    fresh = json.loads(gut("--json", *command))["Report"]["report"]
    check.assertTrue(list(cache.glob("*.cache")))
    cached = json.loads(gut("--json", *command))["Report"]["report"]
    coverage = fresh["coverage"]
    check.assertEqual(len(fresh["functions"]), 1)
    check.assertEqual(cached["coverage"], coverage)
    html = gut(*command)
    check.assertEqual(html.count(DATA), 1)
    embedded = json.loads(html.split(DATA, 1)[1].split("</script>", 1)[0])
    check.assertEqual(embedded["coverage"], coverage)

    trace = coverage["discovery"]
    check.assertIsNotNone(trace)
    check.assertIs(trace["truncated"], False)
    decisions = trace["decisions"]
    accepted = sum(item["accepted"] for item in decisions)
    summary = dict(accepted=accepted, rejected=len(decisions) - accepted, truncated=False)

    def discovery(*filters):
        return json.loads(gut("--json", "discovery", *filters))["Discovery"]["page"]

    check.assertEqual(discovery(), dict(summary, rows=decisions, more=None))
    for wanted in ("accepted", "rejected"):
        matching = [item for item in decisions if item["accepted"] == (wanted == "accepted")]
        check.assertEqual(discovery("--outcome", wanted), dict(summary, rows=matching, more=None))
    if len(decisions) > 1:
        page = discovery("--limit", "1")
        check.assertEqual(page, dict(summary, rows=decisions[:1], more="1"))
        check.assertEqual(discovery("--after", page["more"]), dict(summary, rows=decisions[1:], more=None))
        where = decisions[1]["at"]
        check.assertEqual(discovery("--from", where, "--through", where)["rows"], decisions[1:2])
        check.assertIn(decisions[1]["reason"], gut("discovery", "--from", where, "--through", where))
    addresses = [int(item["at"], 16) for item in decisions]
    check.assertEqual(addresses, sorted(set(addresses)))
    eligible = [(int(r["start"], 16), int(r["last"], 16)) for r in coverage["regions"] if not r["search_exclusion"]]
    functions = dict(rows("list", "functions", "--limit", "1000"))
    for item, address in zip(decisions, addresses):
        check.assertTrue(any(start <= address <= last for start, last in eligible), item)
        check.assertIsInstance(item["accepted"], bool)
        check.assertIn(" ", item["reason"])
        if item["accepted"]:
            check.assertIn(item["at"], functions)

    by_address = {item["at"]: item for item in decisions}
    if arch == "linux-x86_64" and level == "O0":
        check.assertEqual(decisions, [])
    elif arch == "linux-x86_64":
        at = "0x1001b60"
        check.assertFalse(by_address[at]["accepted"])
        check.assertIn("part of another function", by_address[at]["reason"])
        check.assertNotIn(at, functions)
        owners = [name for fact, name, _ in rows("show", at) if fact == "part of"]
        check.assertTrue(set(owners).intersection(functions.values()))
    elif arch == "macos-aarch64":
        # This helper is outside the one-function export. The report still covers the project.
        helper = next(r["start"] for r in coverage["regions"] if r["name"] == "__TEXT,__stub_helper")
        check.assertNotEqual(helper, fresh["functions"][0]["listing"]["at"])
        check.assertTrue(by_address[helper]["accepted"])
        check.assertIn("no earlier function was left open", by_address[helper]["reason"])
        check.assertIn(["function", "starts here", "leftover code"], rows("show", helper))
        gaps = {gap["start"] for region in coverage["regions"] for gap in region["gaps"]}
        check.assertTrue(any(item["at"] in gaps and not item["accepted"] for item in decisions))
    elif arch == "linux-arm":
        # An accepted mode check can belong to a function the loader already supplied.
        known = next(item for item in decisions if item["accepted"] and "already known" in item["reason"])
        check.assertIn("processor mode", known["reason"])
        facts = rows("show", known["at"])
        check.assertTrue(any(fact == "function" and author == "elf" for fact, _, author in facts))
        check.assertTrue(any(fact == "mode" for fact, _, _ in facts))

    check.assertEqual(project_files(), before)
    print(f"{arch} {level} verified {accepted} accepted and {len(decisions) - accepted} rejected trials across fresh and cached reports.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    for arch, level in (("linux-x86_64", "O0"), ("linux-x86_64", "O2"), ("macos-aarch64", "O2"), ("linux-arm", "O2")):
        with TemporaryDirectory(prefix="gutted-discovery-") as temp:
            verify(Path(temp).resolve(), executable, arch, level)
