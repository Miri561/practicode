"""Entry point for hosts: `python main.py` (works without installing the package)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent / "src"))

from keyboard_fixer.interface.server import main  # noqa: E402

if __name__ == "__main__":
    main()
