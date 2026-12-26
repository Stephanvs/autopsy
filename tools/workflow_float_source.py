"""Compile recovered floating-point C and compare list averages to the bundled source."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = {
    "linux-x86_64/data_types-O0": "average_temperature",
    "macos-aarch64/data_types-O0": "0x10000184c",
    "windows-x86_64/data_types-O0.exe": "0x140001150",
    "windows-x86_64/data_types-O2.exe": "0x1400010d0",
    "linux-x86_64/data_types-O2": "0x10019d0",
    "linux-aarch64/data_types-O2": "0x1010968",
}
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

ORIGINAL = r"""
#define main sample_main
#define average_temperature original_average
#include "data_types.c"
#undef average_temperature
#undef main
static void compare(const char *sample, struct specimen *source, double actual, int start, int count) {
    double expected = original_average(source);
    if (memcmp(&actual, &expected, sizeof actual)) {
        fprintf(stderr, "%s, %d nodes from %d gave %.17g, expected %.17g\n", sample, count, start, actual, expected);
        exit(1);
    }
}
"""

DRIVER = """
    static const double values[] = {
        5.5, 6.5, 7.5, -20.0, 0.125, -0.375, 0.0, 4294967299.5,
        1e20, -1e20, 1.0, -0.0
    };
    enum { length = sizeof values / sizeof values[0] };
    struct specimen source[length] = {0};
    struct record_1 recovered[length] = {0};
    compare(sample, NULL, average(NULL), 0, 0);
    for (int start = 0; start < length; ++start) {
        for (int i = start; i < length; ++i) {
            source[i].temperature = values[i];
            recovered[i].field_40 = values[i];
            source[i].next = i > start ? &source[i - 1] : NULL;
            recovered[i].field_48 = i > start ? &recovered[i - 1] : NULL;
            compare(sample, &source[i], average(&recovered[i]), start, i - start + 1);
        }
    }
"""


def recover(folder, executable, sample, address, digest):
    folder.mkdir()
    data = (ROOT / "samples/bin" / sample).read_bytes()
    check.assertEqual(hashlib.sha256(data).hexdigest(), digest, sample)
    binary = folder / Path(sample).name
    binary.write_bytes(data)
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args):
        return json.loads(subprocess.check_output([executable, "--json", *args], cwd=folder, env=env, timeout=60))

    def body(place):
        function, = gut("export", "c", place)["Source"]["functions"]
        recovered = function["body"]["Recovered"]
        check.assertEqual(recovered["warnings"], [], sample)
        check.assertIn("double field_40;", recovered["text"]["text"], sample)
        return recovered["text"]["text"]

    gut("open", binary)
    return body(address), body("push") if sample == "linux-x86_64/data_types-O0" else None


def verify(folder, executable):
    sums = (ROOT / "samples/bin/SHA256SUMS").read_text(encoding="utf-8").splitlines()
    digests = {name: digest for digest, name in (line.split() for line in sums)}
    units = [HEADERS, ORIGINAL]
    calls = []
    for i, (sample, address) in enumerate(FIXTURES.items()):
        average, push = recover(folder / f"project_{i}", executable, sample, address, digests[sample])
        if push is not None:
            check.assertIn("4.5", push)
            # Keep push separate for syntax checks. Its global increment uses an absolute address.
            (folder / "push.c").write_text("\n".join([HEADERS, push, LAYOUT]), encoding="utf-8")
        signature = re.search(r"^double (\w+)\(struct record_1 \*\w+\)", average, re.M)
        check.assertIsNotNone(signature, (sample, average))
        # Each export defines its own record. Scope its tag to the unmodified body and driver.
        units.extend([f"#define record_1 sample_record_{i}", average, LAYOUT,
                      f"static void verify_{i}(void) {{", f'    const char *sample = "{sample}";',
                      f"    double (*average)(struct record_1 *) = {signature[1]};", DRIVER,
                      "}", "#undef record_1"])
        calls.append(f"    verify_{i}();")
    units.extend(["int main(void) {", *calls, "    return 0;", "}"])

    compiler = shutil.which("clang") or shutil.which("gcc")
    if not compiler:
        print("Verified recovered double fields and return type. Native comparison skipped without Clang or GCC.")
        return
    flags = [compiler, "-std=c17", "-Werror", "-fwrapv"]
    subprocess.run([*flags, "-fsyntax-only", "push.c"], cwd=folder, check=True, timeout=60)
    shutil.copyfile(ROOT / "samples/src/data_types.c", folder / "data_types.c")
    (folder / "average.c").write_text("\n".join(units), encoding="utf-8")
    runner = folder / ("compare.exe" if os.name == "nt" else "compare")
    for level in ("-O0", "-O2"):
        subprocess.run([*flags, level, "average.c", "-o", runner], cwd=folder, check=True, timeout=60)
        subprocess.run([runner], cwd=folder, check=True, timeout=10)
    print(f"Type-checked push and matched {len(FIXTURES)} recovered list averages to the original C at -O0 and -O2.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-float-source-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve(strict=True))
