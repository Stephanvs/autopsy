"""Check a nested record in two byte orders after reloading the same header."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(executable, folder, sample, big):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refusal=None):
        run = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(run.returncode, int(refusal is not None), (args, run.stderr))
        if refusal:
            check.assertFalse(run.stdout)
            check.assertEqual(json.loads(run.stderr)["reason"], refusal)
        return run.stdout.decode("utf-8-sig")

    def layout(name, *options):
        page = json.loads(gut("--json", "layout", name, *options))["Table"]["table"]
        check.assertEqual(page["columns"], ["offset", "bytes", "bits", "type", "member"])
        check.assertIsNone(page["more"])
        return [[cell["text"] for cell in row["cells"]] for row in page["rows"]]

    def files():
        return {p: p.read_bytes() for p in folder.glob("*.gut/**/*") if p.is_file()}

    gut("open", ROOT / "samples/bin" / sample)
    header = folder / "message.h"
    header.write_text("""
typedef struct Pair { uint16_t key; char tag; } Pair;
union Data { uint32_t raw; Pair pair; uint16_t small; };
typedef struct Message { char kind; union Data data; uint24_t counts[2]; } Message;
struct Flags { unsigned first:3; unsigned next:6; char after; };
typedef Message *Link;
""", encoding="utf-8")
    gut("import", "types", header.name)
    header.unlink()
    before = files()
    check.assertTrue(before)
    nested = layout("Message")
    check.assertEqual(nested, [
        ["0", "16", "", "struct Message", ""],
        ["0", "1", "", "char", "kind"],
        ["1", "3", "", "padding", ""],
        ["4", "4", "", "union Data", "data"],
        ["4", "4", "", "uint32_t", "data.raw"],
        ["4", "4", "", "Pair", "data.pair"],
        ["4", "2", "", "uint16_t", "data.pair.key"],
        ["6", "1", "", "char", "data.pair.tag"],
        ["7", "1", "", "padding", "data.pair"],
        ["4", "2", "", "uint16_t", "data.small"],
        ["8", "6", "", "uint24_t [2]", "counts"],
        ["14", "2", "", "padding", ""],
    ])
    check.assertEqual(layout("struct Message", "--depth", "0"), nested[:4] + nested[-2:])
    check.assertEqual(layout("Message", "--depth", "1"), nested[:6] + nested[-3:])
    check.assertIn("data.pair.key", gut("layout", "Message"))
    hex_rows = layout("Message", "--hex")
    for row, source in zip(hex_rows, nested, strict=True):
        check.assertEqual(row, [hex(int(n)) for n in source[:2]] + source[2:])
    flags = layout("struct Flags")
    check.assertEqual([row[:3] for row in flags[1:]], [
        ["0", "1", "5:3" if big else "0:3"], ["0", "2", "7:6" if big else "3:6"],
        ["2", "1", ""], ["3", "1", ""],
    ])
    gut("--json", "layout", "Message", "--depth", "17", refusal="BadInput")
    gut("--json", "layout", "Link", refusal="BadInput")
    check.assertEqual(files(), before)
    gut("undo")
    gut("--json", "layout", "Message", refusal="NotFound")
    gut("redo")
    check.assertEqual(layout("Message"), nested)
    print(f"Verified nested offsets, union overlaps, padding, bit positions and reload on {sample}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path)
    exe = parser.parse_args().gut.resolve(strict=True)
    for target, big in [("linux-x86_64/control_flow-O0", False), ("linux-mips/control_flow-O2", True)]:
        with TemporaryDirectory(prefix="gutted-layout-") as temp:
            verify(exe, Path(temp).resolve(), target, big)
