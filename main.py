import sys

from src.commands import app
from src.interactive import run_interactive

if __name__ == "__main__":
    if len(sys.argv) > 1:
        app()
    else:
        run_interactive()
