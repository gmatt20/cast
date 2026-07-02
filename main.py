import sys
from src.interactive import run_interactive
from src.commands import app


if __name__ == "__main__":
    if len(sys.argv) > 1:
        app()
    else:
        run_interactive()
