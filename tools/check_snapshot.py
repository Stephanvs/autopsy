"""Run Blood tests against an isolated archive of a trusted local commit."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory, TemporaryFile

ROOT = Path(__file__).resolve().parents[1]


def safe_component(part):
    if not part or part.endswith((".", " ")) or ":" in part or "\\" in part:
        return False
    if part.casefold() in (".git", ".blood", "__pycache__"):
        return False
    if os.name == "nt":
        return not (os.path.isreserved(part) if hasattr(os.path, "isreserved") else Path(part).is_reserved())
    return True


def unpack(archive, folder):
    """Write regular files only, with no links, device nodes or path rewriting."""
    for member in archive:
        parts = member.name.split("/")
        if parts[0].casefold() == "build" or not all(map(safe_component, parts)):
            raise ValueError(f"Unsafe snapshot path {member.name!r}")
        if member.isdir():
            continue
        if not member.isfile():
            raise ValueError(f"Not a regular file {member.name!r}")
        target = folder.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.extractfile(member) as source, target.open("xb") as output:
            shutil.copyfileobj(source, output)
        if member.mode & 0o111:
            target.chmod(0o755)


def snapshot(root, commit, folder):
    with TemporaryFile() as data:
        subprocess.run(["git", "archive", "--format=tar", commit], cwd=root, stdout=data, check=True)
        data.seek(0)
        with tarfile.open(fileobj=data, mode="r:") as archive:
            unpack(archive, folder)


def run_suite(folder, commit, blood, commands):
    lock = folder / "package.lock"
    pinned = lock.read_bytes()
    # A fresh Blood store has no accepted head for --frozen test. Check the
    # committed lock before running any tests and again before reporting success.
    for command in [[blood, "pkg", "fetch"], *commands]:
        stage = f"blood {command[1]}" if command[0] == blood else "CLI workflows"
        print(f"Running {stage} on {commit}", flush=True)
        subprocess.run(command, cwd=folder, check=True)
        if lock.read_bytes() != pinned:
            raise ValueError(f"{stage} changed package.lock")


def check(root, revision, test_args, workflows=None):
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", revision + "^{commit}"],
        cwd=root, text=True,
    ).strip()
    print(f"Testing commit {commit}", flush=True)
    executable = shutil.which("blood")
    if not executable:
        raise FileNotFoundError("Cannot find blood on PATH")
    blood = Path(executable).absolute()
    with TemporaryDirectory(prefix="gut-test-") as temp:
        folder = Path(temp).resolve() / "native"
        snapshot(root, commit, folder)
        native = [[blood, "test", *test_args]]
        if workflows is None:
            run_suite(folder, commit, blood, native)
        else:
            # Copy only the tracked files, before either compiler can create a store.
            cli = folder.with_name("workflows")
            shutil.copytree(folder, cli)
            (cli / "build").mkdir()
            commands = [
                [blood, "check"], [blood, "lint"],
                [blood, "build", "gutted.cli.main", "-o", "build/gut.exe"],
                [sys.executable, "-B", "tools/check_cli.py", "build/gut.exe", *workflows],
            ]
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks = [pool.submit(run_suite, folder, commit, blood, native),
                         pool.submit(run_suite, cli, commit, blood, commands)]
                for task in as_completed(tasks):
                    task.result()
    print(f"Passed snapshot check for {commit}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, epilog='Example: %(prog)s --rev HEAD -- -k "call site snippets"')
    parser.add_argument("--rev", default="HEAD", help="local commit to archive (default HEAD)")
    parser.add_argument("--workflows", action="store_true", help="also check, lint, build and test the CLI in parallel")
    parser.add_argument("--browser", type=Path, help="Chromium executable for offline report checks")
    parser.add_argument("--jobs", type=int, help="maximum concurrent CLI workflows")
    parser.add_argument("--only", metavar="NAME", nargs="+", action="extend", help="select CLI workflows (repeatable)")
    parser.add_argument("tests", nargs=argparse.REMAINDER, help="pass test options after --")
    args = parser.parse_args(argv)
    if args.tests and args.tests[0] != "--":
        parser.error("put blood test arguments after --")
    if not args.workflows and (args.browser or args.jobs is not None or args.only):
        parser.error("--browser, --jobs and --only require --workflows")
    options = []
    if args.browser:
        if not args.browser.is_file():
            parser.error(f"Cannot find {args.browser}")
        options += ["--browser", str(args.browser.resolve())]
    if args.jobs is not None:
        if args.jobs < 1:
            parser.error("--jobs must be positive")
        options += ["--jobs", str(args.jobs)]
    if args.only:
        options += ["--only", *args.only]
    try:
        check(ROOT, args.rev, args.tests[1:], options if args.workflows else None)
    except subprocess.CalledProcessError as error:
        print(f"Snapshot check failed, {error}", file=sys.stderr)
        return error.returncode
    except (OSError, ValueError, tarfile.TarError) as error:
        print(f"Snapshot check failed, {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
