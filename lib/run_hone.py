"""Entry point of the hone command: bin/hone runs it with the Python 3 that hooks/python.sh finds.

A reader that stops early (`hone show … | head`) closes the pipe: the command ends quietly, as other commands do.
"""

import os
import sys

from hone.cli import main

try:
    main()
    sys.stdout.flush()
except BrokenPipeError:
    # Python flushes stdout once more at exit; point it at devnull so that flush cannot fail too.
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    sys.exit(1)
