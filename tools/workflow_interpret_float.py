"""Verify exact scalar floating-point reads on little- and big-endian ELF projects."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()

# Raw integer encodings preserve payloads and significand bits beyond binary64.
VECTORS = {
    16: [(0xC280, "-0x1.ap+1"), (1, "0x1p-24")],
    32: [(0x80000000, "-0x0p+0"), (0x7F800000, "inf")],
    64: [(0xFFF0000000000000, "-inf"), (0x7FF8000000000042, "nan")],
    80: [
        (0x3FFF_8000000000000001, "0x1.0000000000000002p+0"),
        (1, "0x1p-16445"),
        (1 << 63, "0x1p-16382"),  # Explicit integer bit with a zero exponent.
        (0x4000_4000000000000000, "invalid"),
    ],
    128: [
        ((0xBFFF << 112) | 1, "-0x1." + "0" * 27 + "1p+0"),
        (1, "0x1p-16494"),
        ((0x7FFF << 112) - 1, "0x1." + "f" * 28 + "p+16383"),
        ((0xFFFF << 112) | 42, "-nan"),
    ],
}


def verify(folder, executable, sample, endian):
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

    def expect(place, kind, raw, value, text=False):
        result = json.loads(gut("--json", "interpret", place, kind))["Interpret"]["result"]
        check.assertEqual(result, dict(at=place, kind=kind.capitalize(), size=len(raw), bytes=raw.hex(), value=value))
        if text:
            check.assertEqual(gut("interpret", place, kind).splitlines(),
                              [f"{place}  {kind}  {len(raw)} bytes  {raw.hex()}  {value}"])

    source = ROOT / "samples/bin" / sample
    data = bytearray(source.read_bytes())
    cases = []
    for bits, vectors in VECTORS.items():
        for i, (encoding, value) in enumerate(vectors):
            raw = encoding.to_bytes(bits // 8, endian)
            cases.append((f"file:{len(data):#x}", f"float{bits}", raw, value, i == 0))
            data.extend(raw)
    binary = folder / source.name
    binary.write_bytes(data)
    gut("open", binary)
    before = files()
    check.assertTrue(before)

    if endian == "little":
        # push adds the constant 4.5 from the read-only pool.
        expect("0x10008e8", "float64", bytes.fromhex("0000000000001240"), "0x1.2p+2", text=True)
    else:
        # The first word of WEIGHTS is one, also the least binary32 subnormal.
        expect("0x1040c", "float32", bytes.fromhex("00000001"), "0x1p-149", text=True)
    for case in cases:
        expect(*case)
    for bits in VECTORS:
        width = bits // 8
        short = f"file:{len(data) - width + 1:#x}"
        error = gut("--json", "interpret", short, f"float{bits}", refused=True)
        check.assertEqual(error["reason"], "NotFound")
        check.assertIn(f"needs {width} bytes", error["message"])
    check.assertEqual(files(), before)
    print(f"Verified five floating-point formats, exact values, short reads and unchanged project files on {sample}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    for sample, endian in [("linux-x86_64/data_types-O0", "little"), ("linux-mips/data_types-O2", "big")]:
        with TemporaryDirectory(prefix="gutted-interpret-float-") as temp:
            verify(Path(temp).resolve(), executable, sample, endian)
