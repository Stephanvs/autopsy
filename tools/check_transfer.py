"""Verify reviewed annotation transfers across fresh gut processes and projects."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples/bin/linux-x86_64"
SOURCE = "earlier.gut"
DESTINATION = "later.gut"
OPTIMIZED = "control_flow-O2.gut"
GCD = "0x1001f40"
DIGITS = "0x1001f70"
STUB = "0x10023e0"
check = TestCase()


class Projects:
    def __init__(self, folder, executable):
        self.folder = folder
        self.executable = executable
        self.env = {**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")}
        for project in (SOURCE, DESTINATION):
            program = folder / Path(project).stem
            shutil.copyfile(SAMPLES / "control_flow-O0", program)
            self.gut("open", program)
        self.gut("open", SAMPLES / "control_flow-O2")

    def gut(self, *args, refused=False):
        result = subprocess.run(
            [self.executable, "--json", *args], cwd=self.folder, capture_output=True, timeout=60, env=self.env,
        )
        check.assertEqual(result.returncode, int(refused), (args, result.stderr, result.stdout))
        if refused:
            check.assertEqual(result.stdout, b"")
            check.assertIn(json.loads(result.stderr)["reason"], ("BadInput", "NotFound", "Ambiguous"))
        else:
            return json.loads(result.stdout)

    def journals(self):
        return {p.relative_to(self.folder): p.read_bytes() for p in self.folder.glob("*.gut/*.jsonl")}

    def annotations(self, project, place):
        table = self.gut("--project", project, "show", place)["Table"]["table"]
        rows = [tuple(cell["text"] for cell in row["cells"]) for row in table["rows"]]
        return {key: (text, author) for key, text, author in rows if key in ("name", "comment", "bookmark", "group")}

    def transfer(self, kind, place, *, target=DESTINATION, suggest=False, token=None, request_id=None, refused=False):
        args = ["--project", target]
        if suggest:
            args.append("--suggest")
        if request_id:
            args.extend(["--id", request_id])
        args.extend(["transfer", SOURCE, kind, place])
        if token is not None:
            args.extend(["--apply", token])
        before = self.journals()
        answer = self.gut(*args, refused=refused)
        if refused or token is None:
            check.assertEqual(self.journals(), before)
        if refused:
            return
        if token is None:
            preview = answer["Transfer"]["preview"]
            check.assertIsInstance(preview["token"], str)
            check.assertTrue(preview["token"])
            return preview

        # A retry returns the original answer even though the old preview is now stale.
        after = self.journals()
        if request_id:
            check.assertEqual(self.gut(*args), answer)
            check.assertEqual(self.journals(), after)
        changed = Path(target) / ("suggestions.jsonl" if suggest else "journal.jsonl")
        old = before.pop(changed, b"")
        new = after.pop(changed)
        check.assertEqual(after, before)
        check.assertTrue(new.startswith(old))
        check.assertEqual(len(new.splitlines()), len(old.splitlines()) + 1)


def verify_review(p):
    p.transfer("name", GCD, refused=True)  # Only the ELF symbol exists.
    p.gut("--project", SOURCE, "rename", "gcd", "common_divisor")
    p.gut("--project", SOURCE, "comment", GCD, "Use unsigned inputs")
    p.gut("--project", SOURCE, "bookmark", GCD, "Check the remainder", "--group", "Arithmetic")
    p.gut("--project", DESTINATION, "comment", GCD, "Local note")
    p.gut("--project", DESTINATION, "bookmark", GCD, "Revisit", "--group", "Pending")
    p.gut("--project", DESTINATION, "comment", "main", "Unrelated work")
    unrelated = p.annotations(DESTINATION, "main")
    original = p.annotations(SOURCE, GCD)
    check.assertEqual(original, {
        "name": ("common_divisor", "person"),
        "comment": ("Use unsigned inputs", "person"),
        "bookmark": ("Check the remainder", "person"),
        "group": ("Arithmetic", "person"),
    })
    for kind, fields in [("name", ["name"]), ("comment", ["comment"]), ("bookmark", ["bookmark", "group"])]:
        before = p.annotations(DESTINATION, GCD)
        preview = p.transfer(kind, "common_divisor")
        check.assertEqual(preview["source"], dict(at=GCD, name="common_divisor", stub=False))
        check.assertEqual(preview["destination"], dict(at=GCD, name=before["name"][0], stub=False))
        check.assertEqual(p.annotations(DESTINATION, GCD), before)
        expected = before | {field: original[field] for field in fields}
        check.assertNotEqual(expected, before)
        token = preview["token"]
        p.transfer(kind, "common_divisor", token=token + "x", refused=True)
        p.transfer(kind, "common_divisor", token=token, request_id="copy-" + kind)
        check.assertEqual(p.annotations(DESTINATION, GCD), expected)
        p.gut("--project", DESTINATION, "undo")
        check.assertEqual(p.annotations(DESTINATION, GCD), before)
        p.gut("--project", DESTINATION, "redo")
        check.assertEqual(p.annotations(DESTINATION, GCD), expected)
        check.assertEqual(p.annotations(DESTINATION, "main"), unrelated)
        check.assertEqual(p.annotations(SOURCE, GCD), original)
    print("Name, comment and grouped bookmark previews, retries, undo and redo passed.")


def verify_stale_and_refused(p):
    p.gut("--project", SOURCE, "comment", GCD, "Revision one")
    token = p.transfer("comment", GCD)["token"]
    p.gut("--project", SOURCE, "comment", GCD, "Revision two")
    p.transfer("comment", GCD, token=token, refused=True)
    token = p.transfer("comment", GCD)["token"]
    p.gut("--project", DESTINATION, "comment", GCD, "Edited after review")
    p.transfer("comment", GCD, token=token, refused=True)
    check.assertEqual(p.annotations(DESTINATION, GCD)["comment"], ("Edited after review", "person"))
    p.transfer("comment", GCD, target=SOURCE, refused=True)
    p.transfer("comment", GCD, target=OPTIMIZED, refused=True)
    p.gut("--project", SOURCE, "comment", "common_divisor+0x16", "Inside an instruction")
    p.transfer("comment", "common_divisor+0x16", refused=True)
    # These identical instructions jump to different imports in O0 and O2.
    p.gut("--project", SOURCE, "comment", STUB, "Entry for snprintf")
    p.transfer("comment", STUB, target=OPTIMIZED, refused=True)
    print("Stale, same-project, unmatched, mid-instruction and thunk refusals passed.")


def verify_relocation(p):
    source, destination = "0x10023a0", "0x1002020"
    p.gut("--project", SOURCE, "comment", source, "Runtime cleanup")
    before = p.annotations(OPTIMIZED, destination)
    preview = p.transfer("comment", source, target=OPTIMIZED)
    check.assertEqual(preview["source"]["at"], source)
    check.assertEqual(preview["destination"]["at"], destination)
    check.assertIsNone(preview["instruction"])
    p.transfer("comment", source, target=OPTIMIZED, token=preview["token"], request_id="relocated")
    check.assertEqual(p.annotations(OPTIMIZED, destination), before | {"comment": ("Runtime cleanup", "person")})
    p.gut("--project", OPTIMIZED, "undo")
    check.assertEqual(p.annotations(OPTIMIZED, destination), before)
    print("Transfer to a relocated function in the optimized build passed.")


def verify_interior(p):
    source, destination = "0x10023a4", "0x1002024"
    p.gut("--project", SOURCE, "comment", source, "Restore the frame pointer")
    p.gut("--project", SOURCE, "bookmark", source, "Epilogue", "--group", "Cleanup")
    p.gut("--project", OPTIMIZED, "comment", destination, "Old note")
    entry = p.annotations(OPTIMIZED, "0x1002020")
    original = p.annotations(SOURCE, source)
    for kind, fields in [("comment", ["comment"]), ("bookmark", ["bookmark", "group"])]:
        before = p.annotations(OPTIMIZED, destination)
        preview = p.transfer(kind, source, target=OPTIMIZED)
        check.assertEqual(preview["source"]["at"], "0x10023a0")
        check.assertEqual(preview["destination"]["at"], "0x1002020")
        for side, at in (("source", source), ("destination", destination)):
            check.assertEqual(preview["instruction"][side], dict(at=at, bytes="5d", mnemonic="POP", text="POP RBP"))
        p.transfer(kind, source, target=OPTIMIZED, token=preview["token"], request_id="inside-" + kind)
        expected = before | {field: original[field] for field in fields}
        check.assertEqual(p.annotations(OPTIMIZED, destination), expected)
        check.assertEqual(p.annotations(OPTIMIZED, "0x1002020"), entry)
        check.assertEqual(p.annotations(SOURCE, source), original)
        p.gut("--project", OPTIMIZED, "undo")
        check.assertEqual(p.annotations(OPTIMIZED, destination), before)
        p.gut("--project", OPTIMIZED, "redo")
        check.assertEqual(p.annotations(OPTIMIZED, destination), expected)
    print("Interior annotation transfers followed the relocated POP instruction.")


def verify_suggestions(p):
    p.gut("--project", SOURCE, "--suggest", "comment", DIGITS, "Unreviewed source")
    p.transfer("comment", DIGITS, refused=True)
    p.gut("--project", SOURCE, "accept", DIGITS)
    before = p.annotations(DESTINATION, DIGITS)
    preview = p.transfer("comment", DIGITS, suggest=True)
    check.assertEqual(preview["source"]["at"], DIGITS)
    check.assertEqual(preview["destination"]["at"], DIGITS)
    token = preview["token"]
    p.transfer("comment", DIGITS, token=token, refused=True)
    p.transfer("comment", DIGITS, suggest=True, token=token, request_id="copy-suggestion")
    expected = before | {"comment": ("Unreviewed source", "assistant")}
    check.assertEqual(p.annotations(DESTINATION, DIGITS), expected)
    p.gut("--project", DESTINATION, "--suggest", "undo")
    check.assertEqual(p.annotations(DESTINATION, DIGITS), before)
    p.gut("--project", DESTINATION, "--suggest", "redo")
    check.assertEqual(p.annotations(DESTINATION, DIGITS), expected)
    print("Source authorship, role-bound previews and independent suggestion history passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    args = parser.parse_args()
    if not args.gut.is_file():
        parser.error(f"Cannot find {args.gut}")
    with TemporaryDirectory(prefix="gutted-transfer-") as temp:
        projects = Projects(Path(temp).resolve(), args.gut.resolve())
        verify_review(projects)
        verify_stale_and_refused(projects)
        verify_relocation(projects)
        verify_interior(projects)
        verify_suggestions(projects)


if __name__ == "__main__":
    main()
