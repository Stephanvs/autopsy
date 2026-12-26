"""Check gut diff against both instruction listings of the control_flow builds."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
check = TestCase()


def listing(page):
    # Disassembly substitutes names for branch targets. Restore the raw operands
    # in reverse order so that byte offsets still refer to the original text.
    text = page["text"].encode()
    for span in reversed(page["spans"]):
        name = (span["about"] or {}).get("Name")
        if name and name["at"].startswith("0x") and not text.startswith(b":", span["to"]):
            target = int(name["at"], 16)
            text = text[:span["from"]] + f"0x{target:08x}".encode() + text[span["to"]:]
    result = []
    for line in text.decode().splitlines():
        if line.startswith("0x"):
            at, code, instruction = line.partition(";")[0].strip().split(maxsplit=2)
            result.append(dict(at=at, bytes=code, mnemonic=instruction.split()[0], text=instruction))
    return result


def verify(gut, arch, old, new, expected):
    source, destination = arch + "-O0", arch + "-O2"
    args = ("--project", destination, "diff", source, old, new)
    page = gut(*args)["Diff"]["page"]
    check.assertIsNone(page["more"])
    rows = page["rows"]
    counts = Counter()
    sides = {"source": [], "destination": []}
    for row in rows:
        (kind, pair), = row.items()
        counts[kind.lower()] += 1
        if kind in ("Same", "Changed"):
            a, b = pair["source"], pair["destination"]
            check.assertEqual(a["mnemonic"], b["mnemonic"])
            check.assertEqual(kind == "Same", (a["bytes"], a["text"]) == (b["bytes"], b["text"]))
        else:
            check.assertEqual(set(pair), {"Added": {"destination"}, "Removed": {"source"}}[kind])
        for side, instruction in pair.items():
            sides[side].append(instruction)
    check.assertEqual(counts, expected)
    for key, count in expected.items():
        check.assertEqual(page[key], count)
    for side, project, name in (("source", source, old), ("destination", destination, new)):
        body = listing(gut("--project", project, "disassemble", name, "--bytes")["Page"]["text"])
        check.assertEqual(sides[side], body)
        check.assertEqual(page[side], dict(at=body[0]["at"], name=name, stub=False))

    after = ()
    for start in range(0, len(rows), 5):
        part = gut(*args, "--limit", "5", *after)["Diff"]["page"]
        more = str(start + 5) if start + 5 < len(rows) else None
        check.assertEqual(part, dict(page, rows=rows[start:start + 5], more=more))
        after = ("--after", part["more"])
    error = gut(*args, "--after", str(len(rows) + 1), refused=True)
    check.assertEqual(error["reason"], "BadInput")
    print(arch, old, new, dict(counts))


def run(folder, executable):
    def gut(*args, refused=False):
        result = subprocess.run(
            [executable, "--json", *args], cwd=folder, capture_output=True, timeout=60,
            env={**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")},
        )
        check.assertEqual(result.returncode, int(refused), (args, result.stderr, result.stdout))
        if refused:
            check.assertEqual(result.stdout, b"")
            return json.loads(result.stderr)
        return json.loads(result.stdout)

    def journals():
        return {p: p.read_bytes() for p in folder.glob("*.gut/*.jsonl")}

    for arch, entry in (("linux-x86_64", "main"), ("macos-aarch64", "_main")):
        for opt in ("O0", "O2"):
            program = folder / f"{arch}-{opt}"
            shutil.copyfile(ROOT / "samples/bin" / arch / f"control_flow-{opt}", program)
            gut("open", program)
            gut("--project", program.name, "comment", entry, "Personal note")
            gut("--project", program.name, "--suggest", "bookmark", entry, "Unreviewed")
    before = journals()
    check.assertEqual(len(before), 8)
    verify(gut, "linux-x86_64", "gcd", "function_1001ad0", dict(same=5, changed=7, added=6, removed=6))
    verify(gut, "macos-aarch64", "_fibonacci", "_fibonacci", dict(same=4, changed=4, added=11, removed=19))

    # This function skips ten bytes between blocks at 0x1001b56.
    project, name = "linux-x86_64-O2", "function_1001b30"
    body = listing(gut("--project", project, "disassemble", name, "--bytes")["Page"]["text"])
    same = gut("--project", project, "diff", project, name, name)["Diff"]["page"]
    check.assertEqual(same["same"], 42)
    check.assertEqual(same["rows"], [{"Same": dict(source=i, destination=i)} for i in body])

    # The same relative jump bytes resolve to different addresses in these two stubs.
    stubs = gut("--project", "linux-x86_64-O2", "diff", "linux-x86_64-O0", "0x10023e0", "0x1002040")
    check.assertEqual(stubs["Diff"]["page"]["rows"], [{"Changed": {
        "source": dict(at="0x10023e0", bytes="ff25ca110000", mnemonic="JMP", text="JMP qword ptr [0x010035b0]"),
        "destination": dict(at="0x1002040", bytes="ff25ca110000", mnemonic="JMP", text="JMP qword ptr [0x01003210]"),
    }}])
    error = gut("--project", "macos-aarch64-O2", "diff", "linux-x86_64-O0", "gcd", "_fibonacci", refused=True)
    check.assertEqual(error["reason"], "BadInput")
    check.assertIn("processor", error["message"])
    incomplete = gut(
        "--project", "macos-aarch64-O2", "diff", "macos-aarch64-O0", "0x100001ff0", "_fibonacci", refused=True,
    )
    check.assertEqual(incomplete["reason"], "BadInput")
    check.assertIn("complete function", incomplete["message"])
    check.assertEqual(journals(), before)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    if not args.gut.is_file():
        parser.error(f"Cannot find {args.gut}")
    with TemporaryDirectory(prefix="gutted-diff-") as temp:
        run(Path(temp).resolve(), args.gut.resolve())


if __name__ == "__main__":
    main()
