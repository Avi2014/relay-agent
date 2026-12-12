"""Executed inside a fresh sandbox checkout. Never evaluates user or model code."""
import unittest
from collections_app import dashboard


class Totals(unittest.TestCase):
    def test_north(self):
        self.assertEqual(dashboard("north")["total"], 500)

    def test_south(self):
        # Two genuine payments have equal amounts. DISTINCT amount would lose one.
        self.assertEqual(dashboard("south")["total"], 600)

    def test_empty(self):
        self.assertEqual(dashboard("empty")["total"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
