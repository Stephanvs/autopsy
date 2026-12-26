"""Compare offline call trees with CLI call sites on both sample architectures."""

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

    gut("open", ROOT / "samples/bin" / arch / "control_flow-O0")
    names = [prefix + name for name in ("main", "fibonacci", "copy_twice")]
    sites = {}
    for name in names:
        rows = gut("call-tree", name, "--sites", "--depth", "1")["Table"]["table"]["rows"]
        owner = rows[0]["cells"][0]["spans"][0]["at"]
        sites[owner] = [(row["cells"][3]["spans"][0]["at"], row["cells"][0]["spans"][0]["at"])
                        for row in rows[1:]]
    for selection in (names, [names[0], "--callees"]):
        report = gut("export", "html", *selection)["Report"]["report"]
        targets = {entry["listing"]["at"] for entry in report["functions"]}
        targets.update(symbol["at"] for symbol in report["imports"])
        check.assertTrue(sites.keys() <= targets)
        for owner, edges in sites.items():
            actual = [(edge["site"], edge["target"]) for edge in report["calls"] if edge["function"] == owner]
            expected = [(site, target) for site, target in edges if target in targets]
            check.assertTrue(expected)
            check.assertCountEqual(actual, expected)
    print(f"{arch} selected and expanded reports agree with CLI call sites.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path)
    executable = parser.parse_args().gut.resolve(strict=True)
    for arch, prefix in (("linux-x86_64", ""), ("macos-aarch64", "_")):
        with TemporaryDirectory(prefix="gutted-calls-") as directory:
            verify(Path(directory), executable, arch, prefix)
