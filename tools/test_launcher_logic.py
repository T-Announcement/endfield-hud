"""Compatibility entry point for the display and fallback ownership tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.test_public import Screens

if __name__ == "__main__":
    unittest.main()
