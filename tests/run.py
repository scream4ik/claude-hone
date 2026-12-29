"""Run the tests, several modules at a time: python3 tests/run.py [-j N] [MODULE ...]

Most of a test's time goes into starting processes (git, sh, Python), so the modules run side by side, each in a Python
process of its own. It runs what `python3 -m unittest discover -s tests` runs, and fails when a module fails, cannot be
imported or holds no test.
"""

import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

TESTS = Path(__file__).resolve().parent
# One module, in a process of its own. `support` comes first: it puts lib/ on the path, for this process only, so that a
# hone command a test starts still has to find lib/ itself.
ONE_MODULE = (
    "import sys, unittest; sys.path.insert(0, sys.argv[1]); import support; unittest.main(None, argv=sys.argv[1:])"
)


def run_module(name):
    """The exit code, the number of tests, the seconds and the output of the module NAME."""
    start = time.monotonic()
    done = subprocess.run(
        [sys.executable, "-c", ONE_MODULE, str(TESTS), "-v", name],
        cwd=TESTS.parent,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    ran = re.search(rb"^Ran (\d+) tests? in", done.stdout, re.MULTILINE)
    return done.returncode, int(ran[1]) if ran else 0, time.monotonic() - start, done.stdout


def main():
    parser = argparse.ArgumentParser(description="Run the tests, several modules at a time.")
    parser.add_argument("-j", "--jobs", type=int, default=min(4, os.cpu_count() or 1), help="modules at a time")
    parser.add_argument("modules", nargs="*", help="such as test_brief; every module when none is given")
    args = parser.parse_args()
    # The largest first, so that no long module is left to run alone at the end.
    files = sorted(TESTS.glob("test_*.py"), key=lambda file: -file.stat().st_size)
    names = args.modules or [file.stem for file in files]
    total, failed = 0, []
    with ThreadPoolExecutor(args.jobs) as pool:
        running = {pool.submit(run_module, name): name for name in names}
        for future in as_completed(running):
            name = running[future]
            code, ran, seconds, output = future.result()
            total += ran
            if code or not ran:
                failed.append(name)
                print(f"FAILED {name}", flush=True)
                sys.stdout.buffer.write(output + b"\n")
                sys.stdout.buffer.flush()
            else:
                print(f"ok {name}: {ran} tests in {seconds:.0f}s", flush=True)
    print(
        f"{total} tests in {len(names)} modules"
        + (f", FAILED: {', '.join(sorted(failed))}" if failed else ", all pass")
    )
    return 1 if failed or not names else 0


if __name__ == "__main__":
    sys.exit(main())
