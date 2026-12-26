"""Check gut compare against the instruction listings of the control_flow samples."""

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
ARCHES = ("linux-x86_64", "macos-aarch64")
SIDES = ("Source", "Destination")
check = TestCase()


def instructions(page):
    # Each instruction has address, raw bytes and mnemonic spans. A gap between
    # blocks contributes no spans. Reject the whole body on a data or unknown line.
    text = page["text"].encode()
    spans = page["spans"]
    code = bytearray()
    names = []
    for i, span in enumerate(spans):
        if span["ink"] != "Address" or "Cover" not in (span["about"] or {}):
            continue
        fields = spans[i + 1:i + 3]
        if [field["ink"] for field in fields] != ["Number", "Keyword"]:
            return None
        raw, name = (text[s["from"]:s["to"]] for s in fields)
        if not name or name == b"UNKNOWN":
            return None
        code.extend(bytes.fromhex(raw.decode()))
        names.append(name)
    if names:
        return {"bytes": bytes(code), "mnemonics": tuple(names)}


def read_project(gut, sample):
    gut("open", sample)
    prefix = ("--project", sample.name + ".gut")

    def table(kind):
        result = gut(*prefix, "list", kind)["Table"]["table"]
        check.assertIsNone(result["more"], f"partial {kind} list for {sample}")
        return [tuple(cell["text"] for cell in row["cells"]) for row in result["rows"]]

    first = table("functions")[0][0]
    gut(*prefix, "rename", first, "first_" + sample.name[-2:])
    gut(*prefix, "--suggest", "comment", first, "Keep this suggestion")
    # On these samples flow problems are reported at the affected entry, even
    # when disassembly still prints a readable prefix.
    failed = {at for at, author, *_ in table("problems") if author == "flow"}
    bodies = []
    for at, name in table("functions"):
        body = None
        if at not in failed:
            body = instructions(gut(*prefix, "disassemble", at, "--bytes")["Page"]["text"])
        details = gut(*prefix, "show", at)["Table"]["table"]["rows"]
        stub = any(row["cells"][0]["text"] == "only jumps to" for row in details)
        bodies.append((dict(at=at, name=name, stub=stub), body))
    return bodies


def expected(bodies, by, minimum=1, bounds=(None, None)):
    def index(functions):
        groups = defaultdict(list)
        for function, body in functions:
            if body is not None and len(body[by]) >= minimum:
                groups[body[by]].append(function)
        return groups

    source, destination = map(index, bodies)
    scope = dict(source=bounds[0], destination=bounds[1], minimum_length=minimum)
    summary = dict(by=by.title(), unique=0, ambiguous=0, scope=scope)
    matches, unmatched = [], []
    for side, functions, other in zip(SIDES, bodies, (destination, source)):
        alone = [f for f, body in functions if body is not None and len(body[by]) >= minimum and body[by] not in other]
        incomplete = sum(body is None for _, body in functions)
        short = sum(body is not None and len(body[by]) < minimum for _, body in functions)
        summary[side.lower()] = dict(total=len(functions), incomplete=incomplete, unmatched=len(alone), too_short=short)
        unmatched.extend({"Unmatched": dict(side=side, function=f)} for f in alone)

    # list functions gives address order. The first source entry names the group.
    for key, old in source.items():
        new = destination.get(key)
        if not new:
            continue
        if len(old) == len(new) == 1:
            summary["unique"] += 1
            matches.append({"Unique": dict(source=old[0], destination=new[0], length=len(key))})
        else:
            summary["ambiguous"] += 1
            for side, members in zip(SIDES, (old, new)):
                for f in members:
                    candidate = dict(group=old[0]["at"], side=side, function=f, length=len(key))
                    matches.append({"Candidate": candidate})
    return summary, matches, unmatched


def verify(gut, source, destination, bodies, by):
    def compare(*args):
        return gut("--project", destination, "compare", source, *args)["Comparison"]["page"]

    summary, matches, unmatched = expected(bodies, by)
    check.assertGreater(summary["unique" if by == "bytes" else "ambiguous"], 0)
    if by == "bytes":
        check.assertEqual(compare(), dict(summary, rows=matches, more=None))
    for flags, rows in [((), matches), (("--unmatched",), unmatched), (("--unique",), [r for r in matches if "Unique" in r])]:
        options = ("--by", by, *flags)
        check.assertEqual(compare(*options), dict(summary, rows=rows, more=None))
        # Five rows split even the smallest duplicate group in these samples.
        after = ()
        for start in range(0, len(rows), 5):
            page = compare(*options, "--limit", "5", *after)
            more = str(start + 5) if start + 5 < len(rows) else None
            check.assertEqual(page, dict(summary, rows=rows[start:start + 5], more=more))
            if more is not None:
                after = ("--after", page["more"])
    selected = [bodies[0][:-2], bodies[1][1:]]
    bounds = [dict(first=items[0][0]["at"], last=items[-1][0]["at"]) for items in selected]
    minimum = 7 if by == "bytes" else 2
    scoped, pairs, missing = expected(selected, by, minimum, bounds)
    limits = ("--source-from", "first_O0", "--source-through", bounds[0]["last"],
              "--destination-from", bounds[1]["first"], "--destination-through", bounds[1]["last"],
              "--minimum-length", str(minimum), "--by", by)
    check.assertEqual(compare(*limits), dict(scoped, rows=pairs, more=None))
    check.assertEqual(compare(*limits, "--unmatched"), dict(scoped, rows=missing, more=None))
    print(f"{by}  unique pairs={summary['unique']}  ambiguous groups={summary['ambiguous']}  "
          f"unmatched={len(unmatched)}")


def run(folder, executable, arch):
    def gut(*args):
        result = subprocess.run(
            [executable, "--json", *args], cwd=folder, capture_output=True, timeout=60,
            env={**os.environ, "GUT_LIBRARY": str(ROOT / "library"), "GUT_CACHE": str(folder / "cache")},
        )
        if result.returncode:
            raise RuntimeError(f"{arch} {args} failed: {result.stderr.decode(errors='replace')}")
        return json.loads(result.stdout)

    def journals():
        return {path: path.read_bytes() for path in folder.glob("*.gut/*.jsonl")}

    print(arch)
    samples = [ROOT / "samples/bin" / arch / f"control_flow-{opt}" for opt in ("O0", "O2")]
    bodies = [read_project(gut, sample) for sample in samples]
    projects = [sample.name + ".gut" for sample in samples]
    before = journals()
    check.assertEqual(len(before), 4)
    for by in ("bytes", "mnemonics"):
        verify(gut, *projects, bodies, by)
        check.assertEqual(journals(), before)
    if arch == "linux-x86_64":
        # O2 has a noncontiguous function with no O0 match. Check its byte length.
        summary, rows, _ = expected([bodies[1], bodies[1]], "bytes")
        page = gut("--project", projects[1], "compare", projects[1])["Comparison"]["page"]
        check.assertEqual(page, dict(summary, rows=rows, more=None))
        check.assertEqual(journals(), before)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, help="path to the built gut executable")
    parser.add_argument("--arch", choices=ARCHES, help="check only this pair of samples")
    args = parser.parse_args()
    if not args.gut.is_file():
        parser.error(f"Cannot find {args.gut}")
    for arch in (args.arch,) if args.arch else ARCHES:
        with TemporaryDirectory(prefix="gutted-compare-") as temp:
            run(Path(temp).resolve(), args.gut.resolve(), arch)


if __name__ == "__main__":
    main()
