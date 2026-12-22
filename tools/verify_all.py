"""Run the public acceptance suite without launching any optional monitors."""
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.exit(subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                             cwd=Path(__file__).resolve().parents[1]))
