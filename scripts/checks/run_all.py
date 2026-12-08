"""Run the packaged offline tests from any working directory."""

import sys
import unittest
from pathlib import Path


def main():
    checks_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(checks_dir.parents[1]))
    suite = unittest.defaultTestLoader.discover(str(checks_dir))
    if suite.countTestCases() == 0:
        sys.exit("No offline tests found.")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
