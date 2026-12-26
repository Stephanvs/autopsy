"""Check odd-width C integer declarations in saved projects of both byte orders."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(executable, folder, sample):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return json.loads(subprocess.check_output([executable, "--json", *args], cwd=folder, env=env, timeout=60))

    def rows(*args):
        table = gut(*args)["Table"]["table"]
        return [[cell["text"] for cell in row["cells"]] for row in table["rows"]]

    gut("open", ROOT / "samples/bin" / sample)
    header = folder / "wire.h"
    names = {f"{sign}int{width * 8}_t": width for width in (3, 5, 6, 7) for sign in ("", "u")}
    aliases = [f"typedef {name} Wide_{name};" for name in names]
    header.write_text("\n".join(aliases) + """
#pragma pack(push, 1)
struct Wire { int24_t tag; uint48_t time; uint40_t values[2]; int56_t tail; };
#pragma pack(pop)
enum Delta : int24_t { Minimum = (int24_t)0x800000, Lost = -1 };
""", encoding="utf-8")
    gut("import", "types", header.name)
    header.unlink()
    found = rows("find-types", "--kind", "alias", "--name", "Wide_")
    check.assertEqual({row[0]: int(row[2]) for row in found}, {"Wide_" + k: v for k, v in names.items()})
    wire = rows("show", "type", "struct Wire")
    check.assertEqual([row[:2] for row in wire[1:]], [
        ["size", "26 bytes"], ["+0", "int24_t tag"], ["+3", "uint48_t time"],
        ["+9", "uint40_t values[2]"], ["+19", "int56_t tail"],
    ])
    check.assertIn(["enum Delta", "enum", "3", "Minimum = -8388608", "person"],
                   rows("find-types", "--value", "-8388608"))
    gut("undo")
    check.assertEqual(rows("find-types", "--name", "Wide_"), [])
    gut("redo")
    check.assertEqual(rows("show", "type", "struct Wire"), wire)
    print(f"Verified eight nonstandard integers, packed array strides and enum signs on {sample}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path)
    exe = parser.parse_args().gut.resolve(strict=True)
    for target in ("linux-x86_64/control_flow-O0", "linux-mips/control_flow-O2"):
        with TemporaryDirectory(prefix="gutted-odd-ints-") as temp:
            verify(exe, Path(temp).resolve(), target)
