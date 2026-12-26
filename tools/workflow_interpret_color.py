"""Verify color interpretation on little- and big-endian ELF samples."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(folder, executable, sample, rgb565):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refused=False):
        run = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, int(refused), (args, run.stderr))
        if refused:
            check.assertFalse(run.stdout)
            return json.loads(run.stderr)
        return run.stdout.decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    source = ROOT / "samples/bin" / sample
    gut("open", source)
    before = files()
    check.assertTrue(before)

    # Both files start with 7f 45 4c 46. Only the packed word changes with the target.
    for kind, raw, value in [
        ("rgb565", "7f45", rgb565),
        ("rgb24", "7f454c", "#7F454C"),
        ("rgba32", "7f454c46", "#7F454C46"),
        ("bgra32", "7f454c46", "#4C457F46"),
    ]:
        width = len(raw) // 2
        result = json.loads(gut("--json", "interpret", "file:0x0", kind))["Interpret"]["result"]
        check.assertEqual(result, dict(at="file:0x0", kind=kind.capitalize(), size=width, bytes=raw, value=value))
        short = f"file:{source.stat().st_size - width + 1:#x}"
        error = gut("--json", "interpret", short, kind, refused=True)
        check.assertEqual(error["reason"], "NotFound")
        check.assertIn(f"needs {width} bytes", error["message"])

    if source.parent.name == "linux-x86_64":
        check.assertEqual(gut("interpret", "gcd", "bgra32").split()[1:],
                          ["bgra32", "4", "bytes", "554889e5", "#894855E5"])
    check.assertEqual(files(), before)
    print(f"Verified read-only RGB565, RGB24, RGBA32 and BGRA32 reads and truncation on {sample}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    for sample, rgb565 in [("linux-x86_64/control_flow-O0", "#42AEFF"), ("linux-mips/control_flow-O2", "#7BEB29")]:
        with TemporaryDirectory(prefix="gutted-interpret-color-") as temp:
            verify(Path(temp).resolve(), executable, sample, rgb565)
