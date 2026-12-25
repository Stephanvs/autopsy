"""Compare AArch64 Advanced SIMD operands with LLVM and run independent lane models."""

import argparse
from pathlib import Path
import random
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

LANGUAGE = "AARCH64:LE:64:v8A"
ROOT = Path(__file__).resolve().parents[1]
DEFINITIONS = ROOT / "library" / "Processors"


def run(*args):
    return subprocess.run(args, text=True, stdout=subprocess.PIPE, check=True, timeout=90).stdout


def assemble(folder, instructions):
    source = folder / "neon.s"
    obj = folder / "neon.o"
    source.write_text("\n".join(instructions) + "\n", encoding="ascii")
    run("clang", "--target=aarch64-linux-gnu", "-march=armv8.6-a+fp16+fp16fml+bf16+i8mm",
        "-c", source, "-o", obj)
    listing = run("llvm-objdump", "-d", "--mattr=+v8.6a,+fullfp16,+fp16fml,+bf16,+i8mm", obj)
    rows = []
    for line in listing.splitlines():
        match = re.match(r"\s*([0-9a-f]+):\s+([0-9a-f]{8})\s+(.+)", line)
        if match:
            if int(match[1], 16) != len(rows) * 4:
                raise ValueError(f"gap in llvm-objdump output at {line}")
            rows.append((bytes.fromhex(match[2])[::-1].hex(), match[3].split("//")[0].strip()))
    if len(rows) != len(instructions):
        raise ValueError(f"expected {len(instructions)} instructions, llvm-objdump showed {len(rows)}")
    return rows


def sample(seed, count, broad):
    rng = random.Random(seed)
    words = set()
    while len(words) < count:
        word = rng.getrandbits(32)
        if broad:
            word = (word & 0x61ffffff) | 0x0e000000
        elif rng.random() < 0.6:
            word = (word & 0x207ffbff) | 0x5f000400
        else:
            word = (word & 0x607ffbff) | 0x0f000400
        words.add(word)
    return [f".inst 0x{word:08x}" for word in sorted(words)]


def normalize(text):
    text = re.sub(r"[\s#]", "", text.lower())
    if text.startswith("fmov") and re.search(r",-?0x", text):
        target, bits = text.split(",")
        fmt = ">d" if ".2d" in target or target.startswith("fmovd") else ">f"
        size = struct.calcsize(fmt)
        raw = int(bits, 16) % (1 << (size * 8))
        value, = struct.unpack(fmt, raw.to_bytes(size, "big"))
        return f"{target},{value:.8f}"
    if re.match(r"[su]xtl", text):
        text = text[0] + "shll" + text[4:] + ",0"
    if text.startswith("movi") and ",-0x" in text:
        target, value = text.split(",")
        text = f"{target},{int(value, 16) % (1 << 64)}"
    return re.sub(r"0x[0-9a-f]+", lambda m: str(int(m[0], 16)), text)


def operands(folder, sleigh, rows):
    inputs = folder / "bytes.txt"
    inputs.write_text("".join(code + "\n" for code, _ in rows), encoding="ascii")
    result = run(sleigh, "decode", "--definitions", DEFINITIONS, "--brief", "--file", inputs, LANGUAGE)
    errors = 0
    for (code, expected), line in zip(rows, result.splitlines(), strict=True):
        received, text = line.split("\t", 1)
        if received != code or normalize(text) != normalize(expected):
            errors += 1
            if errors <= 25:
                print(f"{code}   LLVM {expected}   SLEIGH {text}")
    print(f"{len(rows)} operand comparisons, {errors} differences", flush=True)
    return errors


def pack(values, bits):
    mask = (1 << bits) - 1
    return sum((value & mask) << (bits * i) for i, value in enumerate(values))


def floats(values, fmt):
    return int.from_bytes(struct.pack(f"<{len(values)}{fmt}", *values), "little")


def shifts(rng):
    for bits, suffix in [(8, "b"), (16, "h"), (32, "s"), (64, "d")]:
        for width in (64, 128):
            count = width // bits
            arrangement = f"{count}{suffix}"
            registers = "d0,d1" if count == 1 else f"v0.{arrangement},v1.{arrangement}"
            sign = 1 << (bits - 1)
            for shift in sorted({1, bits // 2, bits - 1, bits}):
                half = 1 << (shift - 1)
                for edge in [half - 1, half, half + 1, sign, 2 * sign - 1]:
                    src = [edge] + [rng.getrandbits(bits) for _ in range(count - 1)]
                    dest = [rng.getrandbits(bits) for _ in range(128 // bits)]
                    for mode in ("s", "u"):
                        values = [(x ^ sign) - sign for x in src] if mode == "s" else src
                        result = [d + ((x + half) >> shift) for d, x in zip(dest, values)]
                        yield (f"{mode}rsra {registers},#{shift}",
                               [pack(dest, bits), pack(src, bits)], pack(result, bits))


def arithmetic(rng):
    # Dyadic fractions keep every product exact before rounding the final sum.
    def lanes(n):
        return [rng.randrange(-32, 33) / 4 for _ in range(n)]

    for count, suffix, fmt in [(4, "h", "e"), (8, "h", "e"), (2, "s", "f"),
                               (4, "s", "f"), (2, "d", "d")]:
        registers = ",".join(f"v{i}.{count}{suffix}" for i in range(3))
        for _ in range(12):
            d, x, y = (lanes(count) for _ in range(3))
            inputs = [floats(v, fmt) for v in (d, x, y)]
            pairs = x + y
            sums = [a + b for a, b in zip(pairs[::2], pairs[1::2])]
            yield f"faddp {registers}", inputs, floats(sums, fmt)
            for op, sign in [("fmla", 1), ("fmls", -1)]:
                result = [z + sign * a * b for z, a, b in zip(d, x, y)]
                yield f"{op} {registers}", inputs, floats(result, fmt)

    for count in (2, 4):
        for op, sign in [("fmlal", 1), ("fmlsl", -1)]:
            for high in (False, True):
                start = count if high else 0
                name = op + ("2" if high else "")
                for index in [None, *range(8)]:
                    d, x, y = lanes(count), lanes(8), lanes(8)
                    # A product with more than eleven significant bits detects rounding before widening.
                    x[start] = 1 + 2 ** -10
                    y[start if index is None else index] = 1 + 2 ** -10
                    rhs = y[start:] if index is None else [y[index]] * count
                    arg = f"v2.{count}h" if index is None else f"v2.h[{index}]"
                    result = [z + sign * a * b for z, a, b in zip(d, x[start:], rhs)]
                    yield (f"{name} v0.{count}s,v1.{count}h,{arg}",
                           [floats(d, "f"), floats(x, "e"), floats(y, "e")], floats(result, "f"))


def dots(rng):
    for count in (2, 4):
        for mode in ("s", "u"):
            for index in range(4):
                x, y = rng.randbytes(16), rng.randbytes(16)
                d = [rng.getrandbits(32) for _ in range(4)]
                fmt = "b" if mode == "s" else "B"
                group = struct.unpack_from("4" + fmt, y, 4 * index)
                result = []
                for i in range(count):
                    lane = struct.unpack_from("4" + fmt, x, 4 * i)
                    result.append(d[i] + sum(a * b for a, b in zip(lane, group)))
                yield (f"{mode}dot v0.{count}s,v1.{count * 4}b,v2.4b[{index}]",
                       [pack(d, 32), pack(x, 8), pack(y, 8)], pack(result, 32))


def indexed():
    for index in range(8):
        for op in ("bfmlalb", "bfmlalt"):
            yield f"{op} v0.4s,v1.8h,v2.h[{index}]"
    for count in (2, 4):
        for index in range(4):
            yield f"bfdot v0.{count}s,v1.{count * 2}h,v18.2h[{index}]"
            for op in ("usdot", "sudot"):
                yield f"{op} v0.{count}s,v1.{count * 4}b,v18.4b[{index}]"
    for n, fmt in [(4, "h"), (8, "h"), (4, "s")]:
        for index in range(n // 2):
            yield f"fcmla v0.{n}{fmt},v1.{n}{fmt},v18.{fmt}[{index}],#90"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sleigh", type=Path, help="path to the built sleigh executable")
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--samples", type=int, default=9000, help="encodings per sample family")
    args = parser.parse_args()
    if not 0 <= args.samples <= 100000:
        parser.error("--samples must be between 0 and 100000")
    sleigh = args.sleigh.resolve()
    rng = random.Random(args.seed)
    cases = [*shifts(rng), *arithmetic(rng), *dots(rng)]
    instructions = [asm for asm, _, _ in cases] + list(indexed())
    examples = len(instructions)
    for broad in (False, True):
        instructions.extend(sample(args.seed, args.samples, broad))

    with TemporaryDirectory() as temp:
        folder = Path(temp)
        rows = assemble(folder, instructions)
        # Discard only unallocated words from the random samples. Every assembled case must decode.
        valid = [row for i, row in enumerate(rows) if i < examples or row[1] != "<unknown>"]
        errors = operands(folder, sleigh, valid)
        tests = folder / "arithmetic.txt"
        with tests.open("w", encoding="ascii") as output:
            for (code, _), (_, regs, result) in zip(rows[:len(cases)], cases, strict=True):
                inputs = " ".join(f"q{i}={value:x}" for i, value in enumerate(regs))
                print(f"{LANGUAGE} | {code} | | {inputs} | q0={result:x}", file=output)

        ldefs = DEFINITIONS / "AARCH64/data/languages/AARCH64.ldefs"
        result = subprocess.run([sleigh, "test", ldefs, tests], timeout=90)
        return int(errors != 0 or result.returncode != 0)


if __name__ == "__main__":
    raise SystemExit(main())
