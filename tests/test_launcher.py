"""hooks/python.sh finds Python 3 on macOS, Linux and Windows (Git Bash). Each case runs it with a PATH that holds
only the stand-ins it names, so the machine's own interpreters cannot hide a failure."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT, posix_only

LAUNCHER = str(ROOT / "hooks" / "python.sh")
SH = shutil.which("sh") or "/bin/sh"
PRINT_MAJOR = "import sys; print('python', sys.version_info[0])"


@posix_only
class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.bin = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.bin)

    def stand_in(self, name, body):
        path = self.bin / name
        path.write_text("#!" + SH + "\n" + body + "\n", encoding="utf-8")
        path.chmod(0o755)

    def python(self, name):
        self.stand_in(name, f'exec "{sys.executable}" "$@"')

    def windows(self):
        self.stand_in("uname", "echo MINGW64_NT-10.0-26100")

    def run_launcher(self, *args):
        return subprocess.run(
            [SH, LAUNCHER, *args], capture_output=True, encoding="utf-8", env={"PATH": str(self.bin)}, check=False
        )

    def test_macos_and_linux_use_python3(self):
        self.python("python3")
        self.assertEqual(self.run_launcher("-c", PRINT_MAJOR).stdout.strip(), "python 3")

    def test_falls_back_to_python_when_python3_is_missing(self):
        self.python("python")
        self.assertEqual(self.run_launcher("-c", PRINT_MAJOR).stdout.strip(), "python 3")

    def test_windows_skips_the_store_stub(self):
        self.windows()
        self.stand_in(
            "python3",
            'echo "Python was not found; run without arguments to install from the Microsoft Store"; exit 9009',
        )
        self.python("python")
        self.assertEqual(self.run_launcher("-c", PRINT_MAJOR).stdout.strip(), "python 3")

    def test_windows_uses_the_py_launcher(self):
        self.windows()
        self.stand_in("py", f'[ "$1" = "-3" ] && shift; exec "{sys.executable}" "$@"')
        self.assertEqual(self.run_launcher("-c", PRINT_MAJOR).stdout.strip(), "python 3")

    def test_passes_every_argument_on(self):
        self.python("python3")
        result = self.run_launcher("-c", "import sys; print(sys.argv[1:])", "a b", "--flag")
        self.assertEqual(result.stdout.strip(), "['a b', '--flag']")

    def test_without_python_it_says_so(self):
        result = self.run_launcher("-c", PRINT_MAJOR)
        self.assertEqual(result.returncode, 1)
        self.assertIn("hone needs Python 3 on the PATH", result.stderr)


class RealLauncherTest(unittest.TestCase):
    """On every platform, with the machine's own Python: what the hooks and bin/hone actually do."""

    def run_launcher(self, code):
        return subprocess.run(
            [SH, Path(LAUNCHER).as_posix(), "-c", code],
            capture_output=True,
            encoding="utf-8",
            env=os.environ,
            check=False,
        )

    def test_runs_this_machines_python_3(self):
        result = self.run_launcher(PRINT_MAJOR)
        self.assertEqual(result.stdout.strip(), "python 3", result.stderr)

    def test_python_reads_and_writes_utf_8(self):
        result = self.run_launcher(
            "import codecs, locale, sys\n"
            "names = (sys.stdin.encoding, sys.stdout.encoding, locale.getpreferredencoding(False))\n"
            "print(sys.flags.utf8_mode, *(codecs.lookup(name).name for name in names))"
        )
        self.assertEqual(result.stdout.split(), ["1", "utf-8", "utf-8", "utf-8"], result.stderr)
