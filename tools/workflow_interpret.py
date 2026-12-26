"""Verify read-only value decoding against a sample function and a known file trailer."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/bin/linux-x86_64/control_flow-O0"
check = TestCase()


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refusal=None):
        run = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, int(refusal is not None), (args, run.stderr))
        if refusal:
            check.assertFalse(run.stdout)
            error = json.loads(run.stderr)
            check.assertEqual(error["reason"], refusal)
            return error["message"]
        return run.stdout.decode("utf-8-sig")

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    def expect(place, kind, data, value, at=None):
        result = json.loads(gut("--json", "interpret", place, kind))["Interpret"]["result"]
        check.assertEqual(result, dict(at=at or place, kind=kind.capitalize(), bytes=data.hex(),
                                       size=len(data), value=value))
        return result

    data = SAMPLE.read_bytes()
    start = len(data)
    trailer = bytes.fromhex("e58e26 9bf159 875651d5deb19d01 ffffffff 000cbb3800000000")
    trailer += b"\x80" * 10
    source = folder / SAMPLE.name
    source.write_bytes(data + trailer)
    gut("open", source)
    before = files()
    check.assertTrue(before)

    row, = json.loads(gut("--json", "dump", "gcd", "--count", "16"))["Table"]["table"]["rows"]
    address, raw, _ = [cell["text"] for cell in row["cells"]]
    block = bytes.fromhex(raw)
    expect("gcd", "guid", block, str(UUID(bytes_le=block)), address)
    expect(address, "uuid", block, str(UUID(bytes=block)))

    def offset(i):
        return f"file:{start + i:#x}"

    expect(offset(0), "uleb128", trailer[:3], "624485")
    expect(offset(3), "sleb128", trailer[3:6], "-624485")
    check.assertEqual(gut("interpret", offset(3), "sleb128").splitlines(),
                      [f"{offset(3)}  sleb128  3 bytes  9bf159  -624485"])
    expect(offset(6), "filetime", trailer[6:14], "1970-01-01T00:00:00.1234567Z")
    expect(offset(14), "unix32", trailer[14:18], "1969-12-31T23:59:59Z")
    expect(offset(14), "mactime", trailer[14:18], "2040-02-06T06:28:15Z")
    expect(offset(22), "mactime", trailer[22:26], "1904-01-01T00:00:00Z")
    expect(offset(18), "unix64", trailer[18:26], "2000-02-29T00:00:00Z")
    for kind in ("uleb128", "sleb128"):
        check.assertIn("overflows", gut("--json", "interpret", offset(26), kind, refusal="BadInput"))
        check.assertIn("Truncated", gut("--json", "interpret", offset(27), kind, refusal="NotFound"))
    gut("--json", "interpret", offset(26), "uuid", refusal="NotFound")
    gut("--json", "interpret", "0xffffffffffffffff", "unix32", refusal="NotFound")
    check.assertEqual(files(), before)
    print(f"Verified GUID and UUID at gcd ({address}), both LEB128 formats, UTC times and read-only refusals.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    executable = parser.parse_args().gut.resolve(strict=True)
    with TemporaryDirectory(prefix="gutted-interpret-") as temp:
        verify(Path(temp).resolve(), executable)
