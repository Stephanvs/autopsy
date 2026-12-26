"""Recompile the stripped control_flow main functions and compare them to the source.

Run with python tools/check_optimized.py PATH_TO_GUT and Clang on PATH.
Only main is under test. The original C supplies its helpers, and the two
lookup tables come from each sample's read-only data.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples/bin"
SOURCE = ROOT / "samples/src/control_flow.c"
check = TestCase()

# Keys are addresses in the checked-in stripped images. Both map the start
# of the file at 0x1000000. Each lookup table holds eight 32-bit integers.
FIXTURES = {
    "x86_64": ({0x1001BE0: "fibonacci", 0x1001C20: "copy_twice"}, (0x1000608, 0x1000628)),
    "aarch64": ({0x101094C: "countdown", 0x1010B5C: "fibonacci", 0x1010BA8: "copy_twice"},
                (0x1000620, 0x1000640)),
}
TABLE = re.compile(r"\((?:const\s+)?(?:int|int32_t)\s*\*\)\s*(0x[0-9a-fA-F]+)")


def recover(executable, folder, arch, checksums):
    project = folder / arch
    project.mkdir()
    helpers, addresses = FIXTURES[arch]
    sample = f"linux-{arch}/control_flow-O2"
    data = (SAMPLES / sample).read_bytes()
    check.assertEqual(hashlib.sha256(data).hexdigest(), checksums[sample], sample)
    (project / "control_flow-O2").write_bytes(data)

    def gut(*args):
        result = subprocess.run(
            [executable, "--json", *args], cwd=project, check=True, stdout=subprocess.PIPE, timeout=60,
            env={**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(project / "cache")},
        )
        return json.loads(result.stdout)

    gut("open", "control_flow-O2")
    for address, name in helpers.items():
        gut("rename", hex(address), name)
    function = gut("decompile", "main")["Pseudocode"]
    check.assertEqual(function["warnings"], [], sample)
    code = function["text"]["text"]
    check.assertEqual({int(s, 16) for s in TABLE.findall(code)}, set(addresses), sample)
    tables = {}
    declarations = []
    for address in addresses:
        name = f"table_{arch}_{address:x}"
        values = struct.unpack_from("<8i", data, address - 0x1000000)
        declarations.append(f"static const int {name}[] = {{{', '.join(map(str, values))}}};")
        tables[address] = name
    code = TABLE.sub(lambda m: tables[int(m[1], 16)], code)
    return "\n".join([*declarations, f"#define main recovered_{arch}", code, "#undef main"])


DRIVER = r"""
int main(int argc, char **argv) {
    for (int n = 0; n < argc; n++) {
        char *args[] = {"control_flow", n ? argv[n] : NULL, NULL};
        for (size_t i = 0; i < sizeof functions / sizeof *functions; i++) {
            puts("===sample===");
            int result = functions[i](n ? 2 : 1, args);
            printf("result=%d\n", result);
        }
    }
    return 0;
}
"""


def verify(folder, executable):
    checksums = {}
    for line in (SAMPLES / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        checksums[name] = digest
    names = ["original", *(f"recovered_{arch}" for arch in FIXTURES)]
    units = [
        "#include <stdint.h>\n#include <stdbool.h>\n#include <stddef.h>",
        "#define main original", SOURCE.read_text(encoding="utf-8"), "#undef main",
        *(recover(executable, folder, arch, checksums) for arch in FIXTURES),
        "static int (*const functions[])(int, char **) = {" + ", ".join(names) + "};",
        DRIVER,
    ]
    source = folder / "compare.c"
    source.write_text("\n".join(units), encoding="utf-8")
    runner = folder / ("compare.exe" if os.name == "nt" else "compare")
    # Cover every switch case and table index while keeping recursive Fibonacci cheap.
    inputs = ["default", *map(str, range(27))]
    width = len(names)
    for level in ("-O0", "-O2"):
        subprocess.run(["clang", "-std=c17", "-pedantic-errors", "-Werror", level, source, "-o", runner],
                       cwd=folder, timeout=60, check=True)
        result = subprocess.run([runner, *inputs[1:]], cwd=folder, text=True, stdout=subprocess.PIPE,
                                timeout=30, check=True)
        prefix, *runs = result.stdout.split("===sample===\n")
        check.assertEqual(prefix, "")
        check.assertEqual(len(runs), width * len(inputs))
        for index, value in enumerate(inputs):
            start = index * width
            for offset, arch in enumerate(FIXTURES, 1):
                check.assertEqual(runs[start], runs[start + offset], f"{arch} native {level}, input {value}")
        print(f"native {level}  {len(inputs) * len(FIXTURES)} optimized main comparisons passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    with TemporaryDirectory(prefix="gutted-optimized-") as directory:
        verify(Path(directory), parser.parse_args().gut.resolve(strict=True))
