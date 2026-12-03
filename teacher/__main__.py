"""`python -m teacher` runs the same CLI as the installed `teacher` command."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
