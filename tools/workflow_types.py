"""Search imported C declarations across CLI calls, undo and replay."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def verify(folder, executable):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def gut(*args, refused=False):
        result = subprocess.run([executable, *args], cwd=folder, env=env, capture_output=True, timeout=60)
        check.assertEqual(result.returncode, int(refused), (args, result.stderr))
        if refused:
            check.assertFalse(result.stdout)
            check.assertEqual(json.loads(result.stderr)["reason"], "BadInput")
        return result.stdout.decode("utf-8-sig")

    def search(*args):
        table = json.loads(gut("--json", "find-types", *args))["Table"]["table"]
        check.assertEqual(table["columns"], ["name", "kind", "bytes", "match", "author"])
        return [[cell["text"] for cell in row["cells"]] for row in table["rows"]], table["more"]

    gut("open", ROOT / "samples/bin/linux-x86_64/control_flow-O0")
    header = folder / "packet.h"
    header.write_text("""\
typedef struct Packet { unsigned count; const char *data; } Packet;
struct PacketId { unsigned data; unsigned tag; };
enum PacketState : signed char { BadPacket = -1, Ready = 4 };
int sendPacket(const Packet *payload);
""", encoding="utf-8")
    gut("import", "types", header.name)
    header.unlink()

    by_name = ("--name", "packet", "--ignore-case", "--kind", "alias", "--kind", "struct")
    first, cursor = search(*by_name, "--limit", "1")
    check.assertEqual(first, [["Packet", "alias", "16", "", "person"]])
    check.assertTrue(cursor)
    rest, end = search(*by_name, "--after", cursor, "--limit", "2")
    check.assertEqual(rest, [["struct Packet", "struct", "16", "", "person"],
                             ["struct PacketId", "struct", "8", "", "person"]])
    check.assertIsNone(end)
    fields = (*by_name, "--size", "8", "--size", "16..32", "--offset", "0", "--offset", "0x8", "--member", "data")
    check.assertEqual(search(*fields), ([["struct Packet", "struct", "16", "+8 data", "person"]], None))
    check.assertIn("+8 data", gut("find-types", *fields))
    check.assertEqual(search("--kind", "function", "--member", "payload"),
                      ([["sendPacket", "function", "?", "payload", "person"]], None))
    check.assertEqual(search("--member", "BadPacket", "--value", "-1"),
                      ([["enum PacketState", "enum", "1", "BadPacket = -1", "person"]], None))
    for args in [("--size", "8..2"), ("--offset", "0", "--value", "1"), ("--after", "no"), ("--limit", "0")]:
        gut("--json", "find-types", *args, refused=True)
    gut("undo")
    check.assertEqual(search(*by_name), ([], None))
    gut("redo")
    check.assertEqual(search(*by_name), (first + rest, None))
    print("Verified type search filters, pagination, errors and header replay.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gutted-types-") as temp:
        verify(Path(temp).resolve(), args.gut.resolve())
