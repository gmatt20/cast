import sys

from .commands import app
from .interactive import run_interactive


def main():
    if len(sys.argv) > 1:
        app()
    else:
        run_interactive()
