import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

loader = unittest.TestLoader()
suite = loader.discover(
    start_dir=str(Path(__file__).resolve().parent / "unit"),
    pattern="test_*.py",
)

runner = unittest.TextTestRunner(verbosity=2)
result = runner.run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
