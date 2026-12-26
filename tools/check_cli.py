"""Run independent sample workflows against one build, with separate projects and caches."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from check_compare import ARCHES

TOOLS = Path(__file__).resolve().parent
CHECKS = {name: TOOLS / f"check_{name}.py" for name in
          ("compare", "transfer", "prototype", "dump", "argument_names", "diff", "reading", "navigation")}
for path in sorted(TOOLS.glob("workflow_*.py")):
    name = path.stem.removeprefix("workflow_")
    if not name.isidentifier() or name in CHECKS or name == "report":
        raise ValueError(f"Invalid or duplicate CLI workflow name: {path.name}")
    CHECKS[name] = path


def run(script, executable, options):
    start = perf_counter()
    result = subprocess.run(
        [sys.executable, "-B", script, executable, *options],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    return result.returncode, result.stdout, perf_counter() - start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gut", type=Path, nargs="?", help="path to the built gut executable")
    parser.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 1),
                        help="maximum concurrent checks (default up to 6)")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list", action="store_true", help="list CLI workflows and exit")
    modes.add_argument("--only", choices=CHECKS, nargs="+", help="run a subset of the CLI checks")
    parser.add_argument("--browser", type=Path, help="also test offline reports in this Chromium executable")
    args = parser.parse_args()
    if args.list:
        print(*CHECKS, sep="\n")
        return
    if not args.gut:
        parser.error("gut is required unless you use --list")
    for path in (args.gut, args.browser):
        if path and not path.is_file():
            parser.error(f"Cannot find {path}")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    checks = {}
    # Give the longest suite a head start so it can overlap the shorter CLI checks.
    if args.browser:
        checks["report"] = (TOOLS / "check_report.py", (args.browser.resolve(), "--jobs", str(min(3, args.jobs))))
    for name in dict.fromkeys(args.only or CHECKS):
        if name == "compare":
            for arch in ARCHES:
                checks[f"{name}/{arch}"] = (CHECKS[name], ("--arch", arch))
        else:
            checks[name] = (CHECKS[name], ())
    start = perf_counter()
    failures = []
    with ThreadPoolExecutor(max_workers=min(args.jobs, len(checks))) as pool:
        pending = {pool.submit(run, script, args.gut.resolve(), options): key
                   for key, (script, options) in checks.items()}
        for task in as_completed(pending):
            name = pending[task]
            status, log, elapsed = task.result()
            print(f"[{name}] {'FAILED' if status else 'passed'} in {elapsed:.1f}s", flush=True)
            print(log, end="", flush=True)
            if status:
                failures.append(name)
    print(f"{len(checks) - len(failures)}/{len(checks)} checks passed in {perf_counter() - start:.1f}s")
    if failures:
        sys.exit("Failed checks: " + ", ".join(sorted(failures)))


if __name__ == "__main__":
    main()
