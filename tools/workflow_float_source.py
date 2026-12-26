"""Compile recovered floating-point C and compare list averages to the bundled source."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = "linux-x86_64/data_types-O0"
check = TestCase()

HEADERS = """\
#define _CRT_SECURE_NO_WARNINGS
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
"""

LAYOUT = """\
_Static_assert(offsetof(struct record_1, field_40) == 40, "temperature offset");
_Static_assert(_Generic(((struct record_1 *)0)->field_40, double: 1, default: 0), "temperature type");
_Static_assert(offsetof(struct record_1, field_48) == 48, "next offset");
"""

ORIGINAL = """\
#define main sample_main
#define average_temperature original_average
#include "data_types.c"
#undef average_temperature
#undef main
"""

DRIVER = r"""
static void compare(struct specimen *source, struct record_1 *recovered, int start, int count) {
    double expected = original_average(source);
    double actual = average_temperature(recovered);
    if (memcmp(&actual, &expected, sizeof actual)) {
        fprintf(stderr, "%d nodes from %d gave %.17g, expected %.17g\n", count, start, actual, expected);
        exit(1);
    }
}

int main(void) {
    static const double values[] = {
        5.5, 6.5, 7.5, -20.0, 0.125, -0.375, 0.0, 4294967299.5,
        1e20, -1e20, 1.0, -0.0
    };
    enum { length = sizeof values / sizeof values[0] };
    struct specimen source[length] = {0};
    struct record_1 recovered[length] = {0};
    compare(NULL, NULL, 0, 0);
    for (int start = 0; start < length; ++start) {
        for (int i = start; i < length; ++i) {
            source[i].temperature = values[i];
            recovered[i].field_40 = values[i];
            source[i].next = i > start ? &source[i - 1] : NULL;
            recovered[i].field_48 = i > start ? &recovered[i - 1] : NULL;
            compare(&source[i], &recovered[i], start, i - start + 1);
        }
    }
    return 0;
}
"""


def verify(folder, executable):
    samples = ROOT / "samples/bin"
    data = (samples / SAMPLE).read_bytes()
    sums = (samples / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    expected = next(line.split()[0] for line in sums if line.split()[-1] == SAMPLE)
    check.assertEqual(hashlib.sha256(data).hexdigest(), expected, SAMPLE)
    binary = folder / "data_types-O0"
    binary.write_bytes(data)
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return json.loads(subprocess.check_output([executable, "--json", *args], cwd=folder, env=env, timeout=60))

    gut("open", binary)
    source = gut("export", "c", "push", "average_temperature")["Source"]["functions"]
    bodies = [f["body"]["Recovered"] for f in source]
    for body in bodies:
        check.assertEqual(body["warnings"], [])
        check.assertIn("double field_40;", body["text"]["text"])
    push, average = [body["text"]["text"] for body in bodies]
    check.assertIn("4.5", push)
    check.assertIn("double average_temperature(", average)

    compiler = shutil.which("clang") or shutil.which("gcc")
    if not compiler:
        print("Verified recovered double fields and return type. Native comparison skipped without Clang or GCC.")
        return
    flags = [compiler, "-std=c17", "-Werror", "-fwrapv"]
    # Each function declares its own record_1. Never execute push's absolute global increment.
    (folder / "push.c").write_text("\n".join([HEADERS, push, LAYOUT]), encoding="utf-8")
    subprocess.run([*flags, "-fsyntax-only", "push.c"], cwd=folder, check=True, timeout=60)
    shutil.copyfile(ROOT / "samples/src/data_types.c", folder / "data_types.c")
    unit = "\n".join([HEADERS, ORIGINAL, average, LAYOUT, DRIVER])
    (folder / "average.c").write_text(unit, encoding="utf-8")
    runner = folder / ("compare.exe" if os.name == "nt" else "compare")
    for level in ("-O0", "-O2"):
        subprocess.run([*flags, level, "average.c", "-o", runner], cwd=folder, check=True, timeout=60)
        subprocess.run([runner], cwd=folder, check=True, timeout=10)
    print("Type-checked push and matched recovered list averages to the original C at -O0 and -O2.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-float-source-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve(strict=True))
