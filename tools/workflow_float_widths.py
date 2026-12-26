"""Verify floating-point storage widths in saved Linux and Windows projects."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(executable, folder, sample, native_size, native_name):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return json.loads(subprocess.check_output([executable, "--json", *args], cwd=folder, env=env, timeout=60))

    def rows(*args):
        table = gut(*args)["Table"]["table"]
        return [[cell["text"] for cell in row["cells"]] for row in table["rows"]]

    gut("open", ROOT / "samples/bin" / sample)
    header = folder / "floats.h"
    widths = {f"float{n * 8}": n for n in (2, 4, 8, 10, 16)}
    aliases = [f"typedef {name} Width_{name};" for name in widths]
    header.write_text("\n".join(aliases) + """
typedef long double Width_native;
typedef Width_float80 Width_pair[2];
#pragma pack(push, 1)
struct Readings {
    float16 h;
    float32 f;
    float64 d;
    float80 x[2];
    float128 q;
    long double native;
};
#pragma pack(pop)
""", encoding="utf-8")
    gut("import", "types", header.name)
    header.unlink()
    sizes = {f"Width_{name}": n for name, n in widths.items()}
    sizes.update(Width_native=native_size, Width_pair=20)
    found = rows("find-types", "--kind", "alias", "--name", "Width_")
    check.assertEqual({row[0]: int(row[2]) for row in found}, sizes)
    check.assertEqual(rows("show", "type", "Width_pair")[-1][:2], ["type", "Width_float80 [2]"])
    fields = rows("show", "type", "struct Readings")
    check.assertEqual([row[:2] for row in fields[1:]], [
        ["size", f"{50 + native_size} bytes"], ["+0", "float16 h"], ["+2", "float f"],
        ["+6", "double d"], ["+14", "float80 x[2]"], ["+34", "float128 q"],
        ["+50", f"{native_name} native"],
    ])
    record = rows("layout", "struct Readings")
    check.assertEqual(record[4:], [
        ["14", "20", "", "float80 [2]", "x"],
        ["34", "16", "", "float128", "q"],
        ["50", str(native_size), "", native_name, "native"],
    ])
    gut("undo")
    check.assertEqual(rows("find-types", "--name", "Width_"), [])
    gut("redo")
    check.assertEqual(rows("show", "type", "struct Readings"), fields)
    print(f"Verified five fixed float widths, ten-byte x87 stride and {native_size}-byte long double on {sample}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path)
    exe = parser.parse_args().gut.resolve(strict=True)
    for target, size, name in [("linux-x86_64/control_flow-O0", 16, "float128"),
                               ("windows-x86_64/control_flow-O0.exe", 8, "double")]:
        with TemporaryDirectory(prefix="gutted-float-widths-") as temp:
            verify(exe, Path(temp).resolve(), target, size, name)
