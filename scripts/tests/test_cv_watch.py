import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cv_watch import has_changed


class HasChangedTests(unittest.TestCase):
    def test_a_newer_modification_time_is_a_change(self):
        self.assertTrue(has_changed(100.0, 101.0))

    def test_the_same_modification_time_is_not_a_change(self):
        self.assertFalse(has_changed(100.0, 100.0))

    def test_an_older_modification_time_is_still_a_change(self):
        self.assertTrue(has_changed(100.0, 99.0))


if __name__ == "__main__":
    unittest.main()
