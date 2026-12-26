"""Verify that a value preview and its individual readings agree at the same address."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/bin/linux-x86_64/control_flow-O0"
KINDS = ("guid", "uuid", "uleb128", "sleb128", "filetime", "unix32", "unix64", "mactime",
         "rgb565", "rgb24", "rgba32", "bgra32", "float16", "float32", "float64", "float80", "float128")
check = TestCase()


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refusal=None):
        run = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, int(refusal is not None), (args, run.stderr))
        if refusal:
            check.assertFalse(run.stdout)
            check.assertEqual(json.loads(run.stderr)["reason"], refusal)
            return
        return run.stdout.decode("utf-8-sig")

    def preview(place, *kinds):
        flags = [arg for kind in kinds for arg in ("--kind", kind)]
        result = json.loads(gut("--json", "preview-values", place, *flags))["Table"]["table"]
        check.assertEqual(result["columns"], ["address", "kind", "size", "bytes", "value", "issue"])
        check.assertIsNone(result["more"])
        rows = []
        for row in result["rows"]:
            cells = row["cells"]
            values = [cell["text"] for cell in cells]
            for col in (0, 3, 4):
                if values[col]:
                    check.assertEqual(cells[col]["spans"][0]["at"], values[0])
            if values[5]:
                check.assertEqual(cells[5]["spans"][0]["ink"], "Warning")
            rows.append(values)
        check.assertEqual([row[1] for row in rows], list(kinds or KINDS))
        return rows

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    data = SAMPLE.read_bytes()
    binary = folder / SAMPLE.name
    # All formats accept the first value. The next ten bytes overflow both LEB formats.
    binary.write_bytes(data + b"\x01" + bytes(15) + b"\x80" * 10)
    gut("open", binary)
    before = files()
    check.assertTrue(before)
    start = f"file:{len(data):#x}"
    for row in preview(start):
        kind = row[1]
        result = json.loads(gut("--json", "interpret", start, kind))["Interpret"]["result"]
        check.assertEqual(row, [start, kind, str(result["size"]), result["bytes"], result["value"], ""])

    address = "0x1001f40"
    selected = preview("gcd", "bgra32", "uleb128", "rgb24")
    check.assertEqual(selected, [
        [address, "bgra32", "4", "554889e5", "#894855E5", ""],
        [address, "uleb128", "1", "55", "85", ""],
        [address, "rgb24", "3", "554889", "#554889", ""],
    ])
    check.assertEqual(gut("preview-values", "gcd", "--kind", "rgb24").split(), selected[2][:-1])
    over = f"file:{len(data) + 16:#x}"
    first, second, color = preview(over, "uleb128", "sleb128", "rgb24")
    for error in (first, second):
        check.assertEqual(error[2:5], ["", "", ""])
        check.assertIn("overflows", error[5])
    check.assertEqual(color[2:], ["3", "808080", "#808080", ""])
    short, fixed = preview(f"file:{len(data) + 25:#x}", "uleb128", "float16")
    check.assertIn("Truncated", short[5])
    check.assertIn("needs 2 bytes", fixed[5])
    gut("--json", "preview-values", f"file:{len(data) + 26:#x}", refusal="NotFound")
    gut("--json", "preview-values", "gcd", "--kind", "guid", "--kind", "guid", refusal="BadInput")
    check.assertEqual(files(), before)
    print(f"Verified {len(KINDS)} formats against interpret, ordered previews, row errors and unchanged project files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    with TemporaryDirectory(prefix="gutted-preview-values-") as temp:
        verify(Path(temp).resolve(), executable)
