"""Compare gut dump with the bytes of a bundled ELF and an unmapped test trailer."""

import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/bin/linux-x86_64/control_flow-O0"
check = TestCase()


def tokens(cell, ink):
    """The CLI links each token to its first byte, even when the displayed text is wider."""
    data = cell["text"].encode("utf-8")
    end = 0
    result = []
    for span in cell["spans"]:
        start, stop = span["from"], span["to"]
        check.assertTrue(end <= start < stop <= len(data), span)
        check.assertFalse(data[end:start].strip())
        check.assertEqual(span["ink"], ink)
        result.append((span["at"], data[start:stop].decode("utf-8")))
        end = stop
    check.assertFalse(data[end:].strip())
    return result


def ascii_column(data):
    return "".join(chr(b) if 32 <= b < 127 else "." for b in data)


def check_formats(dump, file, start, group, order, *, edges=False):
    # Leave a partial group on each side of the signed limits in the edge cases.
    columns = 3 * group if edges else 64 - 64 % group
    sizes = (1, columns, 2) if edges else (45, columns, 82 - columns)
    args = [f"file:{start:#x}", "--columns", str(columns), "--offset", str(columns - sizes[0]), "--count", str(sum(sizes)),
            "--marks", "--group", str(group), "--order", order]
    formats = {"signed": (10, True), "hex": (16, False), "decimal": (10, False),
               "binary": (2, False), "octal": (8, False)}
    together = [row["cells"] for row in dump(*args, "--formats", ",".join(formats))]
    for column, (radix, signed) in enumerate(formats.values(), 1):
        selected = [[cells[0], cells[column], *cells[-2:]] for cells in together]
        check_numbers(selected, file, start, group, order, radix, signed, sizes)
        if edges:
            continue  # Exercise all five formats in a single process per width and byte order.
        rows = dump(*args, "--radix", str(radix), *(["--signed"] if signed else []))
        check.assertEqual(selected, [row["cells"] for row in rows])


def check_numbers(rows, file, start, group, order, radix, signed, sizes):
    check.assertEqual(len(rows), 3)
    for row, size, offset in zip(rows, sizes, (sizes[1] - sizes[0], 0, 0)):
        address, numbers, text, marks = row
        data = file[start:start + size]
        origins = [f"file:{i:#x}" for i in range(start, start + size)]
        check.assertEqual(tokens(address, "Address"), [(origins[0], origins[0])])
        check.assertEqual(text["text"], " " * offset + ascii_column(data))
        check.assertEqual(tokens(text, "Text"), list(zip(origins, ascii_column(data))))
        check.assertEqual(marks["text"], " " * offset + "F" * size)
        check.assertEqual(tokens(marks, "Keyword"), list(zip(origins, "F" * size)))
        expected = []
        for column in range(offset // group * group, offset + size, group):
            i = max(0, column - offset)
            part = data[i:column + group - offset]
            number = int.from_bytes(part, order, signed=signed)
            code = {2: "b", 8: "o", 10: "d", 16: "x"}[radix]
            digits = format(number, code)
            if radix != 10:
                digits = digits.zfill(len(format(256 ** len(part) - 1, code)))
            expected.append((origins[i], digits))
        check.assertEqual(tokens(numbers, "Number"), expected, (group, order, radix, signed))
        start += size


def hexfloat_cases():
    # Negative maximum finite values fill their slots. Check the smallest subnormal,
    # a special encoding and a fragment too, even when the fragment fits a smaller width.
    for group, largest, expected, exponent, special, label in [
        (2, 0xfbff, "-0x1.ffcp+15", -24, 0x8000, "-0x0p+0"),
        (4, 0xff7fffff, "-0x1.fffffep+127", -149, 0xff800000, "-inf"),
        (8, 0xffefffffffffffff, "-0x1.fffffffffffffp+1023", -1074, 0x7ff8000000000032, "nan"),
        (10, 0xfffe_ffffffffffffffff, "-0x1.fffffffffffffffep+16383", -16445, 0x4000 << 64, "invalid"),
        (16, (0xffff << 112) - 1, "-0x1." + "f" * 28 + "p+16383", -16494, 0x7fff << 112, "inf"),
    ]:
        for order in ["big", "little"]:
            fragment = bytes(range(1, group))
            raw = b"".join(n.to_bytes(group, order) for n in (largest, 1, special))
            values = [expected, f"0x1p{exponent}", label, "0x" + fragment.hex()]
            yield group, order, raw + (fragment if order == "big" else fragment[::-1]), values


def verify(folder, executable):
    # Append patterns outside the ELF mappings. Never change the tracked sample.
    data = SAMPLE.read_bytes()
    start = len(data)
    data += b"\xff" * 16 + (1 << 127).to_bytes(16, "little") + (1 << 127).to_bytes(16, "big")
    data += bytes(range(16)) + bytes(range(238, 256)) + b"\0\0"
    edges = []
    for group in (3, 5, 6, 7):
        limit = 1 << (8 * group - 1)
        for order in ("little", "big"):
            edges.append((len(data), group, order))
            data += b"\x80" + limit.to_bytes(group, order) + (limit - 1).to_bytes(group, order)
            data += b"\xff" * group + b"\x80\x01"
    floats = []
    for group, code, smallest in [(4, "f", "1e-45"), (8, "d", "5e-324")]:
        for order, prefix in [("little", "<"), ("big", ">")]:
            long_value = "-1.2345679e-20" if group == 4 else "-1.2345678912345678e-101"
            expected = ["1.5", "-0.0", "inf", "-inf", "NaN", long_value, smallest]
            floats.append((len(data), group, order, expected))
            data += struct.pack(f"{prefix}{len(expected)}{code}", *map(float, expected))
            data += (0x1234).to_bytes(group // 2, order)
    exact = []
    for group, order, raw, expected in hexfloat_cases():
        exact.append((len(data), group, order, len(raw), expected))
        data += raw
    data += bytes(-len(data) % 4)
    texts = []
    for encoding, order, codec in [
        ("utf8", "native", "utf-8"), ("utf16", "little", "utf-16-le"),
        ("utf16", "big", "utf-16-be"), ("utf32", "little", "utf-32-le"), ("utf32", "big", "utf-32-be"),
    ]:
        chars = "Á😀€"
        glyphs = "".join(c + "·" * (len(c.encode(codec)) - 1) for c in chars)
        texts.append((len(data), encoding, order, glyphs))
        data += chars.encode(codec).ljust(16, b"\0")
    source = folder / SAMPLE.name
    source.write_bytes(data)
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def journals():
        return {p.name: p.read_bytes() for p in folder.glob("*.gut/*.jsonl")}

    def gut(*args, reason=None, plain=False):
        flags = [] if plain else ["--json"]
        result = subprocess.run([executable, *flags, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        if args[0] == "dump":
            check.assertEqual(journals(), before)
        check.assertEqual(result.returncode, int(reason is not None), (args, result.stderr))
        if reason:
            check.assertFalse(result.stdout)
            check.assertEqual(json.loads(result.stderr)["reason"], reason)
            return
        return result.stdout.decode("utf-8-sig").splitlines() if plain else json.loads(result.stdout)

    def dump(place, *args):
        table = gut("dump", place, *args)["Table"]["table"]
        numbers = args[args.index("--formats") + 1].split(",") if "--formats" in args else ["values"]
        check.assertEqual(table["columns"], ["address", *numbers, "text"] + (["marks"] if "--marks" in args else []))
        check.assertIsNone(table["more"])
        return table["rows"]

    gut("open", source)
    gut("comment", "gcd", "Keep this note")
    gut("--suggest", "bookmark", "gcd", "Keep this suggestion")
    before = journals()
    check.assertEqual(set(before), {"journal.jsonl", "suggestions.jsonl"})
    check.assertTrue(all(before.values()))
    for group in (1, 2, 4, 8, 10, 16):
        for order in ("little", "big"):
            check_formats(dump, data, start - 45, group, order)
    for at, group, order in edges:
        check_formats(dump, data, at, group, order, edges=True)

    for at, group, order, expected in floats:
        rows = dump(f"file:{at:#x}", "--formats", "hex,float", "--group", str(group),
                    "--order", order, "--count", str(len(expected) * group + group // 2))
        actual = [token for row in rows for token in tokens(row["cells"][2], "Number")]
        partial = "0x1234" if group == 4 else "0x00001234"
        check.assertEqual(actual, [(f"file:{at+i*group:#x}", text) for i, text in enumerate([*expected, partial])])

    for at, group, order, count, expected in exact:
        rows = dump(f"file:{at:#x}", "--formats", "hex,hexfloat", "--group", str(group),
                    "--columns", str(2 * group), "--order", order, "--count", str(count))
        actual = [token for row in rows for token in tokens(row["cells"][2], "Number")]
        check.assertEqual(actual, [(f"file:{at+i*group:#x}", text) for i, text in enumerate(expected)])
        width = len(expected[0])
        for row, left, right in zip(rows, expected[::2], expected[1::2], strict=True):
            check.assertEqual(row["cells"][2]["text"], f"{left:>{width}} {right:>{width}}")

    for at, encoding, order, glyphs in texts:
        rows = dump(f"file:{at:#x}", "--columns", "3", "--count", str(len(glyphs)),
                    "--encoding", encoding, "--order", order)
        actual = [token for row in rows for token in tokens(row["cells"][2], "Text")]
        check.assertEqual(actual, [(f"file:{at+i:#x}", c) for i, c in enumerate(glyphs)])

    # The executable segment starts at 0x1001cd0 and maps file offset 0xcd0.
    row, = dump("gcd", "--count", "4", "--group", "4", "--order", "native")
    word = int.from_bytes(data[0xf40:0xf44], "little")
    check.assertEqual(tokens(row["cells"][1], "Number"), [("0x1001f40", f"{word:08x}")])
    for place, address, offset, labels, covers in [
        ("previous-padding(gcd)", 0x1001f3f, 0xf3f, "-CCC", [0x1001f38] + [0x1001f40] * 3),
        ("0x1000988", 0x1000988, 0x988, "DDDD", [0x1000988] * 4),
        ("next-undefined(gcd)", 0x10023b0, 0x13b0, "????", [None] * 4),
    ]:
        row, = dump(place, "--count", "4", "--marks")
        addr, values, text, marks = row["cells"]
        check.assertEqual(addr["text"], hex(address))
        check.assertEqual(values["text"], data[offset:offset+4].hex(" "))
        check.assertEqual(text["text"], ascii_column(data[offset:offset+4]))
        check.assertEqual(tokens(marks, "Keyword"), [(hex(address+i), mark) for i, mark in enumerate(labels)])
        check.assertEqual([s["about"] for s in marks["spans"]],
                          [{"Cover": {"at": hex(at)}} if at else None for at in covers])
    check.assertEqual(gut("dump", "file-offset(gcd)", "--count", "4", "--offset", "1",
                          "--group", "2", "--marks", plain=True), ["file:0xf40    55 8948 e5   UH..   FFFF"])
    check.assertEqual(gut("dump", "gcd", "--count", "4", "--group", "2", "--formats", "hex,signed",
                          "--marks", plain=True), ["0x1001f40  4855 e589   18517  -6775  UH..  CCCC"])
    check.assertEqual(len(dump("file:0x0", "--count", "4096", "--columns", "64")), 64)
    last, = dump(f"file:{len(data)-1:#x}")
    check.assertEqual(last["cells"][1]["text"], "00")
    gut("dump", f"file:{len(data):#x}", reason="NotFound")
    for args in ["--count 0", "--count 4097", "--columns 0", "--columns 65", "--offset 16",
                 "--group 3", "--group 9 --columns 18", "--group 4 --columns 6", "--radix 3", "--signed",
                 "--formats hex,", "--formats hex,hex", "--formats binary,unknown",
                 "--formats float --group 2", "--formats hex,decimal --signed", "--formats hexfloat",
                 "--formats hexfloat --group 10", "--formats float --group 10 --columns 20",
                 "--formats float --group 5 --columns 15", "--formats hexfloat --group 7 --columns 14",
                 "--formats hexfloat,hexfloat --group 2"]:
        gut("dump", "gcd", *args.split(), reason="BadInput")
    print("100 integer layouts, decimal and exact hexadecimal floats, Unicode, covers, bounds and read-only journals passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-dump-") as directory:
        verify(Path(directory).resolve(), args.gut.resolve(strict=True))
