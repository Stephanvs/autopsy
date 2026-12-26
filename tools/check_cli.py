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
    modes.add_argument("--only", choices=CHECKS, nargs="+", action="extend", metavar="NAME",
                       help="run only these CLI workflows (repeatable, see --list)")
    parser.add_argument("--browser", type=Path, help="also test offline reports in this Chromium executable")
    parser.add_argument("--report-only", nargs="+", action="extend", metavar="NAME",
                        help="limit --browser to these probes (repeatable, see check_report.py --list)")
    args = parser.parse_args()
    if args.list:
        if args.report_only:
            parser.error("--report-only cannot be combined with --list")
        print(*CHECKS, sep="\n")
        return
    if args.report_only and not args.browser:
        parser.error("--report-only requires --browser")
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
        options = (args.browser.resolve(), "--jobs", str(min(3, args.jobs)))
        if args.report_only:
            from check_report import PROBES
            names = dict.fromkeys(args.report_only)
            for name in names:
                if name not in PROBES:
                    parser.error(f"unknown --report-only probe {name!r}, see check_report.py --list")
            options += ("--only", *names)
        checks["report"] = (TOOLS / "check_report.py", options)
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
