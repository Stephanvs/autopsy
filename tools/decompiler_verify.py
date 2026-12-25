"""Compile and execute the C emitted from machine-code bytes, with bounded subprocesses."""

import argparse
import json
import random
import re
import struct
import subprocess
import tempfile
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
EXTRA = {
    "mix_store": ("u32", [("p", "i32*"), ("count", "u32"), ("salt", "u32")]),
    "signed_quotient": ("i32", [("value", "i32"), ("divisor", "i32")]),
    "partial_wide": ("u64", [("a", "u64"), ("b", "u32")]),
    "alias_update": ("i32", [("a", "i32*"), ("b", "i32*"), ("n", "i32")]),
    "stack_escape": ("i32", [("n", "i32")]),
    "tail_alter": ("i32", [("p", "i32*")]),
    "tail_forward": ("i32", [("p", "i32*")]),
    "eight": ("i64", [(n, "i64") for n in "abcdefgh"]),
    "forward_eight": ("i64", [(n, "i64") for n in "abcdefgh"]),
    "wide_product": ("u64", [("a", "u64"), ("b", "u64")]),
    "carry_sum": ("u32", [("a", "u32"), ("b", "u32")]),
    "stack_escape_bits": ("i32", [("n", "i32")]),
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
        elif name in {"gcd", "carry_sum"}:
            args = [a, b]
        elif name == "in_box":
            args = [rng.randrange(-5, 15) & 0xFFFFFFFF, rng.randrange(-5, 15) & 0xFFFFFFFF, rng.randrange(0, 15)]
        elif name == "fibonacci":
            args = [i % 16]
        elif name == "first_pair_with_sum":
            values = [rng.randrange(-8, 24) for _ in range(12)]
            data = struct.pack("<12i", *values)
            args = [POINTER, rng.randrange(-2, 13) & 0xFFFFFFFF, rng.randrange(-8, 40) & 0xFFFFFFFF]
        elif name == "checksum":
            data = bytes(rng.getrandbits(8) for _ in range(64))
            args = [POINTER, i % 65]
        elif name == "mix_store":
            data = bytes(rng.getrandbits(8) for _ in range(64))
            args = [POINTER, i % 17, b]
        elif name == "signed_quotient":
            args = [rng.randrange(-100000, 100000) & 0xFFFFFFFF, rng.choice([-97, -3, -1, 1, 2, 19, 65536]) & 0xFFFFFFFF]
        elif name == "partial_wide":
            args = [rng.getrandbits(64), b]
        elif name == "alias_update":
            data = struct.pack("<ii", rng.randrange(-1000, 1000), rng.randrange(-1000, 1000))
            args = [POINTER, POINTER + 4 * (i % 2), rng.randrange(-1000, 1000) & 0xFFFFFFFF]
        elif name in {"stack_escape", "stack_escape_bits"}:
            args = [rng.randrange(-1000, 1000) & 0xFFFFFFFF]
        elif name in {"tail_alter", "tail_forward"}:
            data = struct.pack("<i", rng.randrange(-1000, 1000))
            args = [POINTER]
        elif name in {"eight", "forward_eight"}:
            args = [rng.randrange(-1000, 1000) & 0xFFFFFFFFFFFFFFFF for _ in range(8)]
        elif name == "wide_product":
            args = [rng.getrandbits(64), rng.getrandbits(64)]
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
        length = signed(length)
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
    if name == "mix_store":
        return sum(struct.unpack("<16I", expected_data(name, args, data))[:args[1]]) & 0xFFFFFFFF
    if name == "signed_quotient":
        value, divisor = map(signed, args)
        quotient = abs(value) // abs(divisor) * (-1 if (value < 0) != (divisor < 0) else 1)
        return quotient + value - quotient * divisor
    if name == "partial_wide":
        return (args[0] & ~0xFF00) | ((args[1] & 255) << 8)
    if name == "alias_update":
        return struct.unpack_from("<i", expected_data(name, args, data), 0)[0]
    if name in {"stack_escape", "stack_escape_bits"}:
        return signed(args[0]) * 7 + 1
    if name == "tail_alter":
        return 17
    if name == "tail_forward":
        return struct.unpack_from("<i", expected_data(name, args, data))[0]
    if name in {"eight", "forward_eight"}:
        a, b, c, d, e, f, g, h = [n if n < 1 << 63 else n - (1 << 64) for n in args]
        return a - b + c * d - e + f - g * h
    if name == "wide_product":
        return (args[0] * args[1]) >> 64
    if name == "carry_sum":
        return 7 if ((args[0] + args[1]) & 0xFFFFFFFF) < args[0] else 9
    raise ValueError(name)


def expected_data(name, args, data):
    data = bytearray(data)
    if name == "mix_store":
        for i in range(args[1]):
            value = struct.unpack_from("<I", data, 4 * i)[0]
            struct.pack_into("<I", data, 4 * i, ((value + args[2]) ^ (value >> 3)) & 0xFFFFFFFF)
    elif name == "alias_update":
        struct.pack_into("<I", data, 0, args[2])
        at = args[1] - POINTER
        struct.pack_into("<i", data, at, struct.unpack_from("<i", data, at)[0] + 3)
    elif name in {"tail_alter", "tail_forward"}:
        struct.pack_into("<i", data, 0, struct.unpack_from("<i", data, 0)[0] * 7 + 1)
    return bytes(data)


def driver(job):
    name = job["name"]
    external = "void alter(int32_t *p) { *p = *p * 7 + 1; }" if name in {"stack_escape", "tail_alter", "tail_forward"} else ""
    if name == "tail_forward":
        external += "int32_t increment_read(int32_t *p) { alter(p); return *p; }"
    if name == "forward_eight":
        external += "int64_t eight(int64_t a,int64_t b,int64_t c,int64_t d,int64_t e,int64_t f,int64_t g,int64_t h) { return a-b+c*d-e+f-g*h; }"
    if name == "stack_escape_bits":
        external += "void alter_bits(uint64_t bits) { int32_t *p=(int32_t *)(uintptr_t)bits; *p=*p*7+1; }"
    out = ["\n#include <stdio.h>\n" + external + "\nint main(void) { unsigned char data[4096];"]
    for c in job["cases"]:
        out.append("{")
        for i, byte in enumerate(c["data"]):
            out.append(f"data[{i}] = {byte};")
        arguments = []
        for p, arg in zip(job["parameters"], c["arguments"]):
            arguments.append(f"(void *)(data + {arg - POINTER})" if p["of"].endswith("*") or p["of"] == "ptr" else f"UINT64_C({arg})")
        width = 64 if job["result"] in {"u64", "i64"} else 32
        out.append(f'printf("%llu", (unsigned long long)(uint{width}_t){name}({", ".join(arguments)}));')
        out.append(f'for (unsigned k = 0; k < {len(c["data"])}; ++k) printf(" %02x", data[k]); puts("");')
        out.append("}")
    out.append("return 0; }\n")
    return "\n".join(out)


def code_metrics(code):
    code = re.sub(r"/\*.*?\*/|//[^\n]*", "", code, flags=re.S)
    return {"lines": len([line for line in code.splitlines() if line.strip()]),
            "gotos": len(re.findall(r"\bgoto\b", code)),
            "casts": len(re.findall(r"\((?:u?int(?:8|16|32|64)_t|u128|i128|uintptr_t)\)", code))}


def function_source(text, name):
    match = re.search(r"\b" + re.escape(name) + r"\s*\(", text)
    if not match:
        return ""
    start = text.rfind("\n", 0, match.start()) + 1
    begin = text.index("{", match.end())
    end, depth = begin + 1, 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def readability(job, witness, oracle):
    name = job["name"]
    filename = "crackme.c" if name == "checksum" else "control_flow.c"
    source = (ROOT / "tools/decompiler_cases.c" if name in EXTRA else ROOT / "samples/src" / filename).read_text()
    result = {"source": code_metrics(function_source(source, name)), "emitted": code_metrics(function_source(witness, name)), "ghidra": None}
    build = job.get("oracle_build")
    if oracle and build in {"linux-x86_64/control_flow-O0", "linux-x86_64/control_flow-O2", "linux-aarch64/control_flow-O2"}:
        text = (oracle / build / "decompiled.c").read_text()
        starts = list(re.finditer(r"(?m)^// ([0-9a-fA-F]+) [^\n]*", text))
        for i, marker in enumerate(starts):
            if int(marker[1], 16) == job["entry"]:
                end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
                result["ghidra"] = code_metrics(text[marker.start():end])
                break
    return result


def verify(job, exe, clang, stage="source", export=False, oracle=None, c_opt=1):
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", f'{job.get("build", job["language"].split(":")[0])}-{job["name"]}-{job["entry"]:x}{"-" + stage if stage != "source" else ""}{"-O" + str(c_opt) if c_opt != 1 else ""}')
    if not job["cases"]:
        raise ValueError("a differential run requires inputs")
    job_file = OUT / f"{stem}.json"
    c_file = OUT / f"{stem}.c"
    answers_file = OUT / f"{stem}-answers.json"
    job_file.write_text(json.dumps(job))
    with c_file.open("w") as output:
        process = run([str(exe), str(job_file), "--answers", str(answers_file), "--stage", stage], stdout=output, stderr=subprocess.PIPE, text=True)
    metrics = process.stderr.strip()
    witness = c_file.read_text()
    if export and stage == "source" and job.get("build") in {"linux-x86_64-control_flow-O2", "linux-aarch64-control_flow-O2"} and job["name"] in {"classify", "first_pair_with_sum"}:
        directory = ROOT / "tools" / "decompiler_examples"
        directory.mkdir(exist_ok=True)
        (directory / f'{job["language"].split(":")[0].lower()}-{job["name"]}.c').write_text(witness)
    c_file.write_text(witness + driver(job))
    executable = OUT / f"{stem}.exe"
    run([clang, "-w", "-O" + str(c_opt), str(c_file), "-o", str(executable)], capture_output=True, text=True)
    got = [(int(parts[0]), bytes(int(x, 16) for x in parts[1:]))
           for line in run([str(executable)], capture_output=True, text=True).stdout.splitlines() if (parts := line.split())]
    originals = json.loads(answers_file.read_text())
    wrong = []
    for i, (c, (emitted, memory), original) in enumerate(zip(job["cases"], got, originals, strict=True)):
        mask = 0xFFFFFFFFFFFFFFFF if job["result"] in {"u64", "i64"} else 0xFFFFFFFF
        expected = reference(job["name"], c["arguments"], c["data"]) & mask
        expected_memory = expected_data(job["name"], c["arguments"], c["data"])
        value = original["value"]
        if isinstance(value, dict):
            value = value.get("Some", value.get("value"))
        if emitted != expected or value is None or value & mask != expected or original["stop"] != "Stop.Finished" or bytes(original["data"]) != expected_memory or memory != expected_memory:
            wrong.append({"case": i, "C": emitted, "machine": value, "expected": expected, "stop": original["stop"]})
    match = re.fullmatch(r"(\d+) instructions, (\d+) ops, (\d+) blocks, (\d+) storage, (\d+) C bytes; lift (\d+) us, emit (\d+) us; (\d+) allocations, (\d+) allocated bytes", metrics)
    if match is None:
        raise ValueError(f"missing measurements: {metrics}")
    measured = dict(zip(["instructions", "operations", "blocks", "storage", "C_bytes", "lift_us", "later_us", "allocations", "allocated_bytes"], map(int, match.groups())))
    return {"function": stem, "stage": stage, "C_optimization": c_opt, "inputs": len(got), "failures": wrong[:5], "failed_count": len(wrong), "metrics": measured, "readability": readability(job, witness, oracle)}


def job_for(path, build, language, name, entry, size, count):
    result, params = (FUNCTIONS | EXTRA)[name]
    return {"build": build, "language": language, "entry": entry, "bytes": elf_bytes(path, entry, size).hex(),
            "name": name, "result": result, "parameters": [{"name": p, "of": t} for p, t in params],
            "cases": cases(name, count)}


def existing_jobs(count):
    builds = [
        ("linux-x86_64/control_flow-O2", "x86:LE:64:default", {
            "classify": (0x1001960, 0x22), "gcd": (0x1001AD0, 0x30), "digits": (0x1001B00, 0x30),
            "first_pair_with_sum": (0x1001B30, 0x80), "in_box": (0x1001BB0, 0x30), "fibonacci": (0x1001BE0, 0x40)}),
        ("linux-x86_64/control_flow-O0", "x86:LE:64:default", {
            "classify": (0x1001D00, 0x50), "gcd": (0x1001F40, 0x30), "digits": (0x1001F70, 0x40),
            "first_pair_with_sum": (0x1001FB0, 0xA0), "in_box": (0x1002050, 0x50), "fibonacci": (0x10020A0, 0x60)}),
        ("linux-aarch64/control_flow-O2", "AARCH64:LE:64:v8A", {
            "classify": (0x10108D0, 0x24), "gcd": (0x1010A64, 0x20), "digits": (0x1010A84, 0x28),
            "first_pair_with_sum": (0x1010AAC, 0x84), "in_box": (0x1010B30, 0x2C), "fibonacci": (0x1010B5C, 0x4C)}),
    ]
    return [dict(job_for(ROOT / "samples/bin" / build, build.replace("/", "-"), language, name, entry, size, count), oracle_build=build)
            for build, language, functions in builds for name, (entry, size) in functions.items()]


def elf_symbols(path):
    data = path.read_bytes()
    offset = struct.unpack_from("<Q", data, 40)[0]
    stride, count = struct.unpack_from("<HH", data, 58)
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, offset + i * stride) for i in range(count)]
    found = {}
    for section in sections:
        if section[1] != 2:
            continue
        strings = sections[section[6]]
        names = data[strings[4]:strings[4] + strings[5]]
        for at in range(section[4], section[4] + section[5], section[9]):
            name, info, _, _, value, size = struct.unpack_from("<IBBHQQ", data, at)
            if info & 15 == 2 and size:
                name = names[name:names.index(b"\0", name)].decode()
                found[name] = (value, size)
    return found


def retained_source():
    out = ["typedef unsigned int uint32_t; typedef unsigned char uint8_t; typedef unsigned long size_t;"]
    for name in FUNCTIONS:
        source = (ROOT / "samples/src" / ("crackme.c" if name == "checksum" else "control_flow.c")).read_text()
        match = re.search(r"(?m)^((?:static )?(?:int|unsigned|uint32_t) " + name + r"\([^\n]*\)\s*\{)", source)
        if not match:
            raise ValueError(f"missing source for {name}")
        end = match.end()
        depth = 1
        while depth:
            depth += (source[end] == "{") - (source[end] == "}")
            end += 1
        out.append("__attribute__((noinline, used)) " + source[match.start():end].removeprefix("static "))
    return "\n".join(out)


def retained_jobs(count, clang, extra=False):
    temporary = tempfile.TemporaryDirectory(prefix="fixtures-", dir=OUT)
    directory = Path(temporary.name)
    source = directory / ("extra.c" if extra else "retained.c")
    source.write_text((ROOT / "tools/decompiler_cases.c").read_text() if extra else retained_source())
    jobs = []
    for arch, language in [("x86_64", "x86:LE:64:default"), ("aarch64", "AARCH64:LE:64:v8A")]:
        for level in ["O0", "O2"]:
            build = f'{"extra" if extra else "retained"}-{arch}-{level}'
            image = directory / build
            run([clang, "--target=" + arch + "-unknown-linux-gnu", "-" + level, "-nostdlib", "-static", "-fuse-ld=lld",
                 "-fno-inline", "-fno-stack-protector", "-fno-builtin", "-fno-vectorize", "-fno-slp-vectorize", "-g0", "-Wl,-Ttext=0x400000", "-Wl,-e," + ("mix_store" if extra else "classify"),
                 str(source), "-o", str(image)], capture_output=True, text=True)
            symbols = elf_symbols(image)
            for name in EXTRA if extra else FUNCTIONS:
                entry, size = symbols[name]
                job = job_for(image, build, language, name, entry, size, count)
                callees = ["alter"] if name in {"stack_escape", "tail_alter"} else ["increment_read", "alter"] if name == "tail_forward" else ["eight"] if name == "forward_eight" else ["alter_bits"] if name == "stack_escape_bits" else []
                job["calls"] = []
                for callee in callees:
                    address, size = symbols[callee]
                    result, params = ("void", [("p", "i32*")]) if callee == "alter" else ("i32", [("p", "i32*")]) if callee == "increment_read" else ("void", [("bits", "u64")]) if callee == "alter_bits" else EXTRA[callee]
                    job["calls"].append({"address": address, "name": callee, "result": result, "parameters": [{"name": p, "of": t} for p, t in params],
                                         "bytes": elf_bytes(image, address, size).hex()})
                jobs.append(job)
    temporary.cleanup()
    return jobs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, action="append", default=[])
    parser.add_argument("--exe", type=Path, default=ROOT / "build" / "decompiler.exe")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--count", type=int, default=64)
    parser.add_argument("--retained", action="store_true")
    parser.add_argument("--extra", action="store_true")
    parser.add_argument("--raw", action="store_true")
    parser.add_argument("--stage", choices=["lifted", "frame", "values", "source"], default="source")
    parser.add_argument("--filter", default="")
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--stress-names", action="store_true")
    parser.add_argument("--oracle", type=Path)
    parser.add_argument("--c-opt", type=int, choices=[0, 1, 2], default=1)
    parser.add_argument("--all-stages", action="store_true")
    options = parser.parse_args()
    if not 1 <= options.count <= 4096:
        parser.error("--count must be in 1..4096")
    if options.raw:
        options.stage = "lifted"
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [json.loads(p.read_text()) for p in options.job]
    if not jobs:
        jobs = retained_jobs(options.count, options.clang, options.extra) if options.retained or options.extra else existing_jobs(options.count)
    jobs = [job for job in jobs if options.filter in job.get("build", "") + job["name"]]
    if options.stress_names:
        for job in jobs:
            callees = [call["name"] for call in job.get("calls", [])]
            names = [*callees, job["name"], "v0", "next_0_1", "frame", "if", "ld", "uint64_t", "arg_0", ""]
            for i, p in enumerate(job["parameters"]):
                p["name"] = names[i % len(names)]
    if not jobs:
        raise ValueError("no functions selected")
    suite = "extra" if options.extra else "retained" if options.retained else "samples"
    failed = False
    stages = ["lifted", "frame", "values", "source"] if options.all_stages else [options.stage]
    for stage in stages:
        reports = []
        for job in jobs:
            try:
                report = verify(job, options.exe, options.clang, stage, options.export, options.oracle, options.c_opt)
            except subprocess.CalledProcessError as error:
                report = {"name": job["name"], "failed": str(error), "stderr": error.stderr}
            reports.append(report)
            print(json.dumps(report), flush=True)
        (OUT / f'report-{suite}-{stage}{"-O" + str(options.c_opt) if options.c_opt != 1 else ""}{"-names" if options.stress_names else ""}.json').write_text(json.dumps(reports, indent=2))
        failed = failed or any(r.get("failed") or r.get("failed_count") for r in reports)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
