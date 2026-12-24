"""Compile and execute the C emitted from machine-code bytes, with bounded subprocesses."""

import argparse
import json
import random
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "decompiler"
FUNCTIONS = {
    "classify": ("i32", [("n", "i32")]),
    "gcd": ("u32", [("a", "u32"), ("b", "u32")]),
    "digits": ("i32", [("n", "u32")]),
    "first_pair_with_sum": ("i32", [("values", "i32*"), ("length", "i32"), ("sum", "i32")]),
    "in_box": ("i32", [("x", "i32"), ("y", "i32"), ("size", "i32")]),
    "fibonacci": ("u32", [("n", "u32")]),
    "checksum": ("u32", [("text", "u8*"), ("length", "u64")]),
}
POINTER = 0x60000000


def run(command, **kwargs):
    return subprocess.run(command, cwd=ROOT, timeout=110, check=True, **kwargs)


def elf_bytes(path, address, length):
    data = path.read_bytes()
    if data[:6] != b"\x7fELF\x02\x01":
        raise ValueError("requires a little-endian ELF64 image")
    offset = struct.unpack_from("<Q", data, 32)[0]
    stride, count = struct.unpack_from("<HH", data, 54)
    for i in range(count):
        kind, _, pos, virtual, _, size, _, _ = struct.unpack_from("<IIQQQQQQ", data, offset + i * stride)
        if kind == 1 and virtual <= address and address + length <= virtual + size:
            return data[pos + address - virtual:pos + address - virtual + length]
    raise ValueError(f"address {address:x} outside file-backed segment")


def cases(name, count):
    rng = random.Random(54051)
    result = []
    edges = [0, 1, 2, 9, 10, 11, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF]
    for i in range(count):
        a = edges[i] if i < len(edges) else rng.getrandbits(32)
        b = edges[i % len(edges)] if i < 2 * len(edges) else rng.getrandbits(32)
        data = b""
        if name in {"classify", "digits"}:
            args = [a]
        elif name == "gcd":
            args = [a, b]
        elif name == "in_box":
            args = [rng.randrange(-5, 15) & 0xFFFFFFFF, rng.randrange(-5, 15) & 0xFFFFFFFF, rng.randrange(0, 15)]
        elif name == "fibonacci":
            args = [i % 16]
        elif name == "first_pair_with_sum":
            values = [rng.randrange(-8, 24) for _ in range(12)]
            data = struct.pack("<12i", *values)
            args = [POINTER, rng.randrange(0, 13), rng.randrange(-8, 40) & 0xFFFFFFFF]
        elif name == "checksum":
            data = bytes(rng.getrandbits(8) for _ in range(64))
            args = [POINTER, i % 65]
        else:
            raise ValueError(name)
        result.append({"arguments": args, "data": list(data)})
    return result


def reference(name, args, data):
    def signed(n):
        return (n & 0x7FFFFFFF) - (n & 0x80000000)
    if name == "classify":
        n = signed(args[0])
        return -1 if n < 0 else 0 if n == 0 else 1 if n < 10 else 2
    if name == "gcd":
        a, b = args
        while b:
            a, b = b, a % b
        return a
    if name == "digits":
        return len(str(args[0]))
    if name == "in_box":
        x, y, size = map(signed, args)
        return int(0 <= x < size and 0 <= y < size)
    if name == "fibonacci":
        a, b = 0, 1
        for _ in range(args[0]):
            a, b = b, a + b
        return a
    if name == "first_pair_with_sum":
        _, length, target = args
        target = signed(target)
        values = struct.unpack("<12i", bytes(data))
        for i in range(length):
            if values[i] > target:
                continue
            for j in range(i + 1, length):
                if values[j] == 0:
                    break
                if values[i] + values[j] == target:
                    return i * length + j
        return -1
    if name == "checksum":
        h = 0x811C9DC5
        for value in data[:args[1]]:
            h = ((h ^ value) * 0x01000193) & 0xFFFFFFFF
        return h
    raise ValueError(name)


def driver(job):
    name = job["name"]
    out = ["\n#include <stdio.h>\nint main(void) { unsigned char data[4096];"]
    for c in job["cases"]:
        out.append("{")
        for i, byte in enumerate(c["data"]):
            out.append(f"data[{i}] = {byte};")
        arguments = []
        for p, arg in zip(job["parameters"], c["arguments"]):
            arguments.append("(void *)data" if p["of"].endswith("*") or p["of"] == "ptr" else f"UINT64_C({arg})")
        out.append(f'printf("%u\\n", (unsigned){name}({", ".join(arguments)}));')
        out.append("}")
    out.append("return 0; }\n")
    return "\n".join(out)


def verify(job, exe, clang):
    stem = f'{job["language"].split(":")[0]}-{job["name"]}-{job["entry"]:x}'
    job_file = OUT / f"{stem}.json"
    c_file = OUT / f"{stem}.c"
    answers_file = OUT / f"{stem}-answers.json"
    job_file.write_text(json.dumps(job))
    with c_file.open("w") as output:
        process = run([str(exe), str(job_file), "--answers", str(answers_file)], stdout=output, stderr=subprocess.PIPE, text=True)
    metrics = process.stderr.strip()
    witness = c_file.read_text()
    c_file.write_text(witness + driver(job))
    executable = OUT / f"{stem}.exe"
    run([clang, "-w", "-O1", str(c_file), "-o", str(executable)], capture_output=True, text=True)
    got = [int(x) for x in run([str(executable)], capture_output=True, text=True).stdout.splitlines()]
    oracle = json.loads(answers_file.read_text())
    wrong = []
    for i, (c, emitted, original) in enumerate(zip(job["cases"], got, oracle, strict=True)):
        expected = reference(job["name"], c["arguments"], c["data"]) & 0xFFFFFFFF
        value = original["value"]
        if isinstance(value, dict):
            value = value.get("Some", value.get("value"))
        if emitted != expected or value is None or value & 0xFFFFFFFF != expected or original["stop"] != "Stop.Finished" or original["data"] != c["data"]:
            wrong.append({"case": i, "C": emitted, "machine": value, "expected": expected, "stop": original["stop"]})
    return {"function": stem, "inputs": len(got), "failures": wrong[:5], "failed_count": len(wrong), "metrics": metrics}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, action="append", default=[])
    parser.add_argument("--exe", type=Path, default=ROOT / "build" / "decompiler.exe")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--count", type=int, default=64)
    options = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [json.loads(p.read_text()) for p in options.job]
    if not jobs:
        names = {"classify": (0x1001960, 0x22), "gcd": (0x1001AD0, 0x30), "digits": (0x1001B00, 0x30),
                 "first_pair_with_sum": (0x1001B30, 0x80), "in_box": (0x1001BB0, 0x30), "fibonacci": (0x1001BE0, 0x40)}
        for name, (entry, size) in names.items():
            result, params = FUNCTIONS[name]
            jobs.append({"language": "x86:LE:64:default", "entry": entry,
                         "bytes": elf_bytes(ROOT / "samples/bin/linux-x86_64/control_flow-O2", entry, size).hex(),
                         "name": name, "result": result, "parameters": [{"name": p, "of": t} for p, t in params],
                         "cases": cases(name, options.count)})
    reports = []
    for job in jobs:
        try:
            report = verify(job, options.exe, options.clang)
        except subprocess.CalledProcessError as error:
            report = {"name": job["name"], "failed": str(error), "stderr": error.stderr}
        reports.append(report)
        print(json.dumps(report), flush=True)
    (OUT / "report.json").write_text(json.dumps(reports, indent=2))
    return int(any(r.get("failed") or r.get("failed_count") for r in reports))


if __name__ == "__main__":
    raise SystemExit(main())
