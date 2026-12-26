"""Verify reviewed prototypes, caller updates and undo across fresh gut processes."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples/bin"
INT = {"Integer": {"size": 4, "signed": True}}
UINT = {"Integer": {"size": 4, "signed": False}}
INT64 = {"Integer": {"size": 8, "signed": True}}
INT_PTR = {"Pointer": {"to": INT}}
CHAR_PTR = {"Pointer": {"to": {"Character": {"size": 1}}}}
check = TestCase()


def check_void_body(name, body):
    check.assertEqual(body["warnings"], [])
    text = body["text"]["text"]
    check.assertIn(f"void {name}(", text)
    check.assertNotRegex(text, r"\breturn\b(?!\s*;)")
    if name == "countdown":
        calls = [line.strip() for line in text.splitlines() if "puts(" in line]
        words = ("zero", "one", "two", "three", "four", "five", "too far")
        check.assertCountEqual(calls, [f'puts("{word}");' for word in words])
    else:
        stores = [line.strip() for line in text.splitlines() if line.strip().startswith("*")]
        check.assertEqual(stores, ["*b = (int)(a / 3600);", "*c = (int)(a / 60 % 60);", "*d = (int)(a % 60);"])


def verify(folder, executable, sample, name, at, declaration, result, parameters, suggest=False):
    env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}

    def journals():
        return {p.name: p.read_bytes() for p in folder.glob("*.gut/*.jsonl")}

    def gut(*args, refused=None):
        before = journals()
        proc = subprocess.run([executable, "--json", *args], cwd=folder, capture_output=True, timeout=60, env=env)
        check.assertEqual(proc.returncode, int(refused is not None), (args, proc.stderr, proc.stdout))
        if refused or ("prototype" in args and "--apply" not in args):
            check.assertEqual(journals(), before)
        if refused:
            check.assertEqual(proc.stdout, b"")
            check.assertEqual(json.loads(proc.stderr)["reason"], refused)
            return
        return json.loads(proc.stdout)

    def show():
        rows = gut("show", at)["Table"]["table"]["rows"]
        facts = [tuple(c["text"] for c in r["cells"]) for r in rows]
        return [row for row in facts if row[0] in ("name", "prototype", "comment")]

    def check_caller(applied):
        if name == "first_pair_with_sum":
            text = gut("decompile", "main")["Pseudocode"]["text"]["text"]
            cast = "(int *)" if applied else ""
            check.assertIn(f"first_pair_with_sum({cast}local_40, 6,", text)
            check.assertIn("stack_chk_fail();", text)
        if name == "_copy_twice":
            caller = gut("decompile", "_main")["Pseudocode"]
            text = caller["text"]["text"]
            check.assertIn('_copy_twice("cut ")', text)
            if sample.endswith("-O0"):
                check.assertEqual(caller["warnings"], [])
                check.assertIn("stack_chk_fail();", text)
                check.assertEqual(gut("prototype", "_main")["Prototype"]["preview"]["prototype"]["result"], INT)

    gut("open", SAMPLES / sample)
    flags = ("--suggest",) if suggest else ()
    other_role = () if suggest else ("--suggest",)
    options = ("--void-result",) if result == "Void" else ()
    command = (*flags, "prototype", name, *options)
    stale = gut(*command)["Prototype"]["preview"]["token"]
    gut("comment", at, "Keep this note")
    original = show()
    check.assertIn(("comment", "Keep this note", "person"), original)
    gut(*command, "--apply", stale, refused="BadInput")
    preview = gut(*command)["Prototype"]["preview"]
    check.assertEqual(preview["at"], at)
    check.assertEqual(preview["declaration"], declaration)
    check.assertEqual(preview["suggestion"], suggest)
    check.assertEqual(preview["prototype"], dict(
        result=result, parameters=[dict(name=n, of=t) for n, t in zip("abcd", parameters)],
        variadic=False, convention="",
    ))
    token = preview["token"]
    check.assertTrue(token and token != stale)
    gut(*other_role, "prototype", name, *options, "--apply", token, refused="BadInput")
    if result == "Void":
        inferred = gut("prototype", name)["Prototype"]["preview"]
        check.assertEqual(preview["prototype"], dict(inferred["prototype"], result="Void"))
        if inferred["prototype"]["result"] != "Void":
            check.assertNotEqual(token, inferred["token"])
            gut("prototype", name, "--apply", token, refused="BadInput")
            gut(*command, "--apply", inferred["token"], refused="BadInput")
        original_body = gut("decompile", name)["Pseudocode"]
    if name == "first_pair_with_sum":
        check.assertEqual(gut("prototype", name + "+1")["Prototype"]["preview"], preview)
        gut("prototype", "0x10023c0", refused="BadInput")  # puts stub
        gut("prototype", "0x10023b0", refused="NotFound")  # outside a function
        gut("prototype", "main", refused="CannotDecompile")  # decompilation has warnings
    if sample == "macos-aarch64/control_flow-O0":
        gut("prototype", "0x100001ff0", refused="BadInput")  # incomplete flow
    check_caller(False)

    before = journals()
    apply = ("--id", "save-signature", *command, "--apply", token)
    done = gut(*apply)
    after = journals()
    check.assertEqual(gut(*apply), done)
    check.assertEqual(journals(), after)
    changed = "suggestions.jsonl" if suggest else "journal.jsonl"
    old = before.pop(changed, b"")
    new = after.pop(changed)
    check.assertEqual(after, before)
    check.assertTrue(new.startswith(old))
    edits = json.loads(new[len(old):])["act"]["Did"]["edits"]
    fact = {"Prototype": dict(at=at, prototype=preview["prototype"])}
    check.assertEqual(edits, [{"Say": {"fact": fact}}])
    saved = original + [("prototype", declaration, "assistant" if suggest else "person")]
    check.assertCountEqual(show(), saved)
    gut(*command, refused="BadInput")
    check_caller(True)
    if result == "Void":
        corrected_body = gut("decompile", name)["Pseudocode"]
        check_void_body(name, corrected_body)
    gut(*flags, "undo")
    check.assertEqual(show(), original)
    gut(*command, "--apply", token, refused="BadInput")
    check_caller(False)
    if result == "Void":
        check.assertEqual(gut("decompile", name)["Pseudocode"], original_body)
    gut(*flags, "redo")
    check.assertCountEqual(show(), saved)
    check_caller(True)
    if result == "Void":
        check.assertEqual(gut("decompile", name)["Pseudocode"], corrected_body)
    print(sample, declaration)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    if not args.gut.is_file():
        parser.error(f"Cannot find {args.gut}")
    cases = [
        ("linux-x86_64/control_flow-O0", "first_pair_with_sum", "0x1001fb0",
         "int32_t first_pair_with_sum(int32_t *a, int32_t b, int32_t c)", INT, [INT_PTR, INT, INT]),
        ("linux-x86_64/control_flow-O2", "function_1001ad0", "0x1001ad0",
         "uint32_t function_1001ad0(uint32_t a, uint32_t b)", UINT, [UINT, UINT], True),
        ("macos-aarch64/control_flow-O0", "_copy_twice", "0x100001bd4", "int32_t _copy_twice(char *a)", INT, [CHAR_PTR]),
        ("macos-aarch64/control_flow-O2", "_copy_twice", "0x10000170c", "int32_t _copy_twice(char *a)", INT, [CHAR_PTR]),
        ("linux-x86_64/control_flow-O0", "countdown", "0x1001e10", "void countdown(int32_t a)", "Void", [INT]),
        ("linux-x86_64/data_types-O0", "split_seconds", "0x10020c0",
         "void split_seconds(int64_t a, int32_t *b, int32_t *c, int32_t *d)", "Void", [INT64, INT_PTR, INT_PTR, INT_PTR]),
    ]
    for case in cases:
        with TemporaryDirectory(prefix="gutted-prototype-") as temp:
            verify(Path(temp).resolve(), args.gut.resolve(), *case)


if __name__ == "__main__":
    main()
